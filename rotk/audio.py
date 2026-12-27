"""Voices, music and film sound of a level file.

The shdr resource describes them, the sound itself is in the stream area at the end of
the file.  shdr, all numbers little-endian u32 unless noted:

    +44 offset of the list of stream groups, +48 offset R of the groups
    +74 offset T of the programs, +7C number of programs, +80 their offsets from T
    program    8 bytes, then patches of 2C bytes.  Of the first patch: u8 +5 step,
               u8 +8 is 0 for streams, u8 +10 group, u32 +36 offset of the group from R
    group      u16 count, u16, then records of 18 bytes: u32 rate, u32 0, u32 offset in the
               stream area (FFFFFFFF = none), u32 bytes, u16 bytes used of the last unit
               (0 = all), u16 units per channel, i16 unit to repeat from (-1 = none), u16 channels

Every stream gets the number the subtitles use, 02PPIISS: PP = program + 1 and
II * step + SS = place in the group.  Sound is Microsoft IMA ADPCM in mono blocks of
512 bytes (1017 samples); the channels take turns in units of 16384 bytes.

Short sounds are kept in memory: the samp resource has them one after another as 16-bit
samples, each at a multiple of 64.  In shdr +14 is the size of samp, +18 the number of sounds
and +1C the offset of their records of 32 bytes: u32 offset, u32 1 if repeated, u32 bytes,
u32 offset to repeat from, u16 channels, u16 1, u16 bits, u16 rate, u32 0, u32 0.
"""
import struct
from dataclasses import dataclass

import numpy as np

UNIT, BLOCK, PER_BLOCK = 0x4000, 512, 1017
RECORD = struct.Struct("<IIIIHHhH")
SAMPLE = struct.Struct("<IIIIHHHHII")
NONE = 0xFFFFFFFF
STEP = np.array([
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107,
    118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963,
    1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894,
    6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794,
    32767], np.int32)
ADJUST = np.array([-1, -1, -1, -1, 2, 4, 6, 8] * 2, np.int32)


class AudioError(Exception):
    pass


# ---- IMA ADPCM: the blocks do not depend on each other, so all are done at once ----


def _tables():
    """[16 * step index + code] -> change of the sample, 16 * next step index"""
    s, code = STEP[:, None], np.arange(16)[None]
    d = (s >> 3) + np.where(code & 4, s, 0) + np.where(code & 2, s >> 1, 0) + np.where(code & 1, s >> 2, 0)
    after = np.clip(np.arange(len(STEP))[:, None] + ADJUST[None], 0, 88) * 16
    return np.where(code & 8, -d, d).astype(np.int32).ravel(), after.astype(np.int32).ravel()


CHANGE, AFTER = _tables()


def decode(data):
    """Mono blocks -> int16 samples."""
    r = np.frombuffer(data, np.uint8).reshape(-1, BLOCK)
    p = r[:, :2].copy().view("<i2")[:, 0].astype(np.int32)
    index = np.minimum(r[:, 2], 88).astype(np.int32) * 16
    codes = np.empty((PER_BLOCK - 1, len(r)), np.uint8)
    codes[0::2], codes[1::2] = r[:, 4:].T & 15, r[:, 4:].T >> 4
    out = np.empty((PER_BLOCK, len(r)), np.int16)
    out[0] = p
    for i in range(PER_BLOCK - 1):
        k = index + codes[i]
        p = np.clip(p + CHANGE[k], -32768, 32767)
        index = AFTER[k]
        out[i + 1] = p
    return out.T.ravel()


def _next(p, index, code):
    s = STEP[index]
    d = (s >> 3) + np.where(code & 4, s, 0) + np.where(code & 2, s >> 1, 0) + np.where(code & 1, s >> 2, 0)
    return np.clip(np.where(code & 8, p - d, p + d), -32768, 32767), np.clip(index + ADJUST[code], 0, 88)


def encode(samples):
    """int16 samples -> mono blocks; each block tries a few first step sizes and keeps the best."""
    x = np.asarray(samples, np.int32)
    x = np.pad(x, (0, -len(x) % PER_BLOCK)).reshape(-1, PER_BLOCK)
    guess = np.searchsorted(STEP, np.abs(np.diff(x[:, :9], axis=1)).max(1))
    tries = [np.clip(guess + d, 0, 88) for d in (-6, 0, 6)]
    many, first = np.tile(x, (len(tries), 1)), np.concatenate(tries)
    p, index, error = many[:, 0], first, np.zeros(len(many), np.int64)
    codes = np.empty((len(many), PER_BLOCK - 1), np.uint8)
    for i in range(PER_BLOCK - 1):
        want = many[:, i + 1]
        diff, s = want - p, STEP[index]
        left, code = np.abs(diff), np.where(diff < 0, 8, 0)
        for bit, part in ((4, s), (2, s >> 1), (1, s >> 2)):
            hit = left >= part
            code, left = code + np.where(hit, bit, 0), left - np.where(hit, part, 0)
        codes[:, i] = code
        p, index = _next(p, index, code)
        error += (want - p).astype(np.int64) ** 2
    best = error.reshape(len(tries), -1).argmin(0)
    rows = best * len(x) + np.arange(len(x))
    out = np.zeros((len(x), BLOCK), np.uint8)
    out[:, :2] = x[:, 0].astype("<i2").view(np.uint8).reshape(-1, 2)
    out[:, 2] = first[rows]
    out[:, 4:] = codes[rows, 0::2] | codes[rows, 1::2] << 4
    return out.tobytes()


# ---- the streams of one level ------------------------------------------------


@dataclass
class Stream:
    at: int  # of its record in shdr
    rate: int
    offset: int
    size: int
    last: int
    units: int
    loop: int
    channels: int

    @property
    def seconds(self):
        used = self.units * UNIT - (UNIT - self.last if self.last else 0)
        return used // BLOCK * PER_BLOCK / self.rate


class Audio:
    def __init__(self, scw):
        self.scw, self.streams, self.changed = scw, {}, {}
        found = scw.find("shdr")
        self.shdr = found[0] if found else None
        for shdr in found[:1]:
            self._read(shdr.data, shdr.id)

    def _read(self, b, bank):
        def u32(at):
            return struct.unpack_from("<I", b, at)[0]

        groups, records, programs, count = u32(0x44), u32(0x48), u32(0x74), u32(0x7C)
        for n in range(count):
            patch = programs + u32(0x80 + 4 * n) + 8
            step, group, at = b[patch + 5], b[patch + 10], u32(patch + 36)
            if b[patch + 8] or b[patch + 2] or not step or groups + 4 * group >= records or u32(groups + 4 * group) != at:
                continue  # plays samples from memory
            for i in range(struct.unpack_from("<H", b, records + at)[0]):
                place = records + at + 4 + RECORD.size * i
                rate, _, offset, size, last, units, loop, channels = RECORD.unpack_from(b, place)
                if rate and offset != NONE:
                    id = bank << 24 | (n + 1) << 16 | i // step << 8 | i % step
                    self.streams[id] = Stream(place, rate, offset, size, last, units, loop, channels)

    def music_program(self):
        """First half of the numbers of the music and film streams, which the scripts call bank 4."""
        b = self.shdr.data if self.shdr else bytes(0x80)
        programs, count = struct.unpack_from("<I", b, 0x74)[0], struct.unpack_from("<I", b, 0x7C)[0]
        for n in range(count):
            at = programs + struct.unpack_from("<I", b, 0x80 + 4 * n)[0]
            if b[at:at + 10] == bytes.fromhex("05010004000000400201"):
                return self.shdr.id << 8 | n + 1
        return None

    def get(self, id):
        """int16 samples, one row per channel."""
        return np.stack([decode(raw) for raw in self._raw(id)])

    def _raw(self, id):
        """The blocks of each channel."""
        s = self._stream(id)
        if s.size != s.units * s.channels * UNIT or s.offset + s.size > len(self.scw.stream):
            raise AudioError(f"{id:08x}: unknown kind of stream")
        units = np.frombuffer(self.scw.stream[s.offset:s.offset + s.size], np.uint8).reshape(s.units, s.channels, UNIT)
        used = s.units * UNIT - (UNIT - s.last if s.last else 0)
        return [units[:, c].reshape(-1)[:used].tobytes() for c in range(s.channels)]

    def set(self, id, samples):
        """Any length; the sample rate and the number of channels stay as they are."""
        s = self._stream(id)
        if samples.shape[0] != s.channels or not samples.shape[1]:
            raise AudioError(f"{id:08x}: needs {s.channels} channel(s)")
        self.changed[id] = [encode(row) for row in samples]
        for c, (raw, old) in enumerate(zip(self._raw(id), self.get(id))):  # equal blocks keep their bytes
            n = min(len(old), samples.shape[1]) // PER_BLOCK
            same = (samples[c, :n * PER_BLOCK] == old[:n * PER_BLOCK]).reshape(n, PER_BLOCK).all(1)
            new = np.frombuffer(self.changed[id][c], np.uint8).reshape(-1, BLOCK).copy()
            new[:n][same] = np.frombuffer(raw, np.uint8).reshape(-1, BLOCK)[:n][same]
            self.changed[id][c] = new.tobytes()

    def _stream(self, id):
        if id not in self.streams:
            raise AudioError(f"no stream {id:08x}")
        return self.streams[id]

    def store(self):
        """Writes the changes into the container."""
        if not self.changed:
            return
        header, old, out, moved = bytearray(self.shdr.data), self.scw.stream, [], {}
        position = 0
        for id, s in sorted(self.streams.items(), key=lambda item: item[1].offset):
            if id in self.changed:
                parts = self.changed[id]
                units, last = -(-len(parts[0]) // UNIT), len(parts[0]) % UNIT
                parts = [np.frombuffer(p.ljust(units * UNIT, b"\0"), np.uint8).reshape(units, 1, UNIT) for p in parts]
                body, loop = np.concatenate(parts, 1).tobytes(), s.loop if s.loop < units else -1
                RECORD.pack_into(header, s.at, s.rate, 0, position, len(body), last, units, loop, s.channels)
            else:
                if s.offset in moved:  # two numbers for the same sound
                    struct.pack_into("<I", header, s.at + 8, moved[s.offset])
                    continue
                body, moved[s.offset] = old[s.offset:s.offset + s.size], position
                struct.pack_into("<I", header, s.at + 8, position)
            out.append(body)
            position += len(body)
        out.append(bytes(-position % 0x10000))
        self.shdr.data, self.scw.stream = bytes(header), b"".join(out)
        self.changed = {}


class Samples:
    """The short sounds of a container, numbered from 0."""

    def __init__(self, scw):
        shdr, samp = scw.find("shdr"), scw.find("samp")
        self.shdr, self.samp = (shdr[0], samp[0]) if shdr and samp else (None, None)
        self.records, self.sounds, self.changed = [], [], False
        if self.shdr:
            count, self.at = struct.unpack_from("<II", self.shdr.data, 0x18)
            self.records = [list(SAMPLE.unpack_from(self.shdr.data, self.at + SAMPLE.size * i)) for i in range(count)]
            self.sounds = [self.samp.data[r[0]:r[0] + r[2]] for r in self.records]

    def __len__(self):
        return len(self.records)

    def rate(self, i):
        return self.records[i][7]

    def channels(self, i):
        return self.records[i][4]

    def get(self, i):
        if self.records[i][6] != 16:
            raise AudioError(f"sample {i}: unknown kind of sound")
        return np.frombuffer(self.sounds[i], "<i2").reshape(-1, self.channels(i)).T

    def set(self, i, samples):
        """Any length; a repeated sound is then repeated from its beginning if the old place is outside."""
        self.sounds[i], self.changed = samples.T.astype("<i2").tobytes(), True

    def store(self):
        if not self.changed:
            return
        header, out = bytearray(self.shdr.data), bytearray()
        for i, (r, sound) in enumerate(zip(self.records, self.sounds)):
            repeat = r[3] - r[0] if r[1] and r[3] - r[0] < len(sound) else 0
            r[0], r[2], r[3] = len(out), len(sound), len(out) + repeat if r[1] else 0
            SAMPLE.pack_into(header, self.at + SAMPLE.size * i, *r)
            out += sound + bytes(-len(sound) % 64)
        struct.pack_into("<I", header, 0x14, len(out))
        self.shdr.data, self.samp.data, self.changed = bytes(header), bytes(out), False


# ---- sound files -------------------------------------------------------------


def write_wav(path, samples, rate):
    import wave

    with wave.open(str(path), "wb") as w:
        w.setnchannels(samples.shape[0])
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(samples.T.astype("<i2").tobytes())


def read_file(path, rate, channels):
    """Samples of any sound file, converted by ffmpeg."""
    import subprocess

    command = ["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", str(channels), "-ar", str(rate), "-"]
    try:
        done = subprocess.run(command, capture_output=True, stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        raise AudioError("ffmpeg is needed to read sound files") from None
    if done.returncode or not done.stdout:
        raise AudioError(f"{path}: {done.stderr.decode('utf-8', 'replace').strip() or 'no sound'}")
    return np.frombuffer(done.stdout, "<i2").reshape(-1, channels).T


def loudness(samples, rate):
    """RMS of the loud (spoken) parts."""
    step = rate // 100
    x = samples[:, :samples.shape[1] // step * step].astype(np.float32)
    if not x.shape[1]:
        return 0.0
    parts = np.sqrt((x.reshape(x.shape[0], -1, step) ** 2).mean((0, 2)))
    return float(np.sqrt((parts[parts >= parts.max() / 8] ** 2).mean()))


def overlay(original, voices, rate, level=0.3, fade=(0.2, 0.45), join=0.7):
    """Voice-over: `voices` is a list of (seconds, samples) in order.

    Below a voice the original is turned down to `level` times the loudness of the voice;
    it stays down in pauses shorter than `join` seconds.  All other parts are not changed.
    """
    length = max([original.shape[1]] + [int(t * rate) + v.shape[1] for t, v in voices])
    out = np.zeros((original.shape[0], length), np.float32)
    out[:, :original.shape[1]] = original
    groups = []
    for t, v in voices:
        a, b = int(t * rate), int(t * rate) + v.shape[1]
        below = loudness(out[:, a:b], rate)
        gain = min(1.0, level * loudness(v, rate) / below) if below else 1.0
        if groups and a - groups[-1][1] < join * rate:
            groups[-1] = [groups[-1][0], max(b, groups[-1][1]), min(gain, groups[-1][2])]
        else:
            groups.append([a, b, gain])
    gains, down, up = np.ones(length, np.float32), int(fade[0] * rate), int(fade[1] * rate)
    for a, b, gain in groups:
        curve = np.concatenate([np.geomspace(1, max(gain, 1e-3), down), np.full(b - a, gain),
                                np.geomspace(max(gain, 1e-3), 1, up)])
        lo, hi = max(a - down, 0), min(b + up, length)
        gains[lo:hi] = np.minimum(gains[lo:hi], curve[lo - a + down:hi - a + down])
    out *= gains
    for t, v in voices:
        a = int(t * rate)
        mixed = out[:, a:a + v.shape[1]] + v
        over = np.abs(mixed) > 26000  # soft limit
        mixed[over] = np.sign(mixed[over]) * (26000 + 6000 * np.tanh((np.abs(mixed[over]) - 26000) / 6000))
        out[:, a:a + v.shape[1]] = mixed
    return np.clip(np.rint(out), -32768, 32767).astype(np.int16)
