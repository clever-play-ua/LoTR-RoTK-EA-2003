"""Voice-over: recordings named after the subtitles are mixed over the original sound.

    voice_uk/hel01/02100000.mp3     over (or instead of) the voice line hel01/02100000
    voice_uk/hel01/20000003.mp3     over the sound of the film with the subtitle hel01/20000003

Names like those of the export, 000_Gandalf__hel01_20000002.mp3 in any folder, work too.
A recording is also used for all other voice lines of the level with the same text.

VidS resources say when a film subtitle appears: 16 bytes name of the film, u16, u16,
u16 n, u16, u16, u16 last frame, then n records of 44 bytes: u16 frame (25 per second),
u16 type (6 = subtitle), f32, u32, u32 id of the subtitle.  The script (SNPR) has the name
of the film as "#NAME" and near it "4,N,volume": N is the place in the music program.
The films at the end of a level are not named that way and their sound starts with the last
scene of the level: FILMS.
"""
import re
import struct
from pathlib import Path

import numpy as np

from . import audio

SOUNDS = (".wav", ".mp3", ".ogg", ".flac", ".m4a", ".opus")
FRAMES = 25  # per second
LOUDNESS = 32768 * 10 ** (-15 / 20)  # of the voice over a film
GAP = 0.08  # seconds between two film lines at least
FILMS = {  # stream, second of the stream at which the film starts (measured by the speech)
    "bla01/gatefmv2": (0x020B0000, 15.9),
    "cra01/endfmv1": (0x02040000, 13.6),
    "hel01/helmfmv2": (0x02070000, 10.1),
    "min04/mtydfmv2": (0x02030000, 13.1),
    "osg01/osgifmv2": (0x02090000, 13.9),
    "pat01/pat1fmv2": (0x020C0300, 3.5),
}
DELAY = 0.2  # a voice line starts this much after the original


def films(scw):
    """{film: [(seconds, subtitle id)]}"""
    result = {}
    for r in scw.find("VidS"):
        d, lines = r.data, []
        for i in range(struct.unpack_from("<H", d, 20)[0]):
            frame, kind = struct.unpack_from("<HH", d, 28 + 44 * i)
            if kind == 6:
                lines.append((frame / FRAMES, struct.unpack_from("<I", d, 40 + 44 * i)[0]))
        result[d[:16].split(b"\0")[0].decode("latin1").lower()] = lines
    return result


def film_streams(scw, sound, level):
    """{film: (stream id, second of the stream at which the film starts)}"""
    music, result = sound.music_program(), {}
    for r in scw.find("RPNS") if music else ():
        plays = [(m.start(), int(m[1])) for m in re.finditer(rb"\b4,(\d+),\d+\0", r.data)]
        for m in re.finditer(rb"#([A-Z0-9]+)\0", r.data):
            near = min(plays, key=lambda p: abs(p[0] - m.start()), default=None)
            if near and abs(near[0] - m.start()) < 0x500:
                result.setdefault(m[1].decode().lower(), (music << 16 | near[1] << 8, 0))
    result.update({k.split("/")[1]: v for k, v in FILMS.items() if k.split("/")[0] == level})
    return {film: found for film, found in result.items() if found[0] in sound.streams}


def prepare(samples, rate, target):
    """Without the silence around it and with the wanted loudness."""
    x, step = samples.astype(np.float32), rate // 100
    parts = np.sqrt((x[:, :x.shape[1] // step * step].reshape(x.shape[0], -1, step) ** 2).mean((0, 2)))
    loud = np.flatnonzero(parts > max(parts.max() / 40, 30))
    if not len(loud):
        return x[:, :0]
    x = x[:, max(loud[0] - 3, 0) * step:(loud[-1] + 12) * step]
    return x * (target / audio.loudness(x, rate))


def recordings(folder, level):
    """{id: file}: <level>/<id>.mp3, or <any name>_<level>_<id>.mp3 in any folder (see voicenames.py)."""
    result = {}
    for path in sorted(Path(folder).rglob("*")):
        name = re.fullmatch("(?:.*_)?([a-z]{3}[0-9]{2})_([0-9a-f]{8})|([0-9a-f]{8})", path.stem.lower())
        if path.suffix.lower() in SOUNDS and name and (name[1] or path.parent.name.lower()) == level:
            result[int(name[2] or name[3], 16)] = path
    return result


def replace(scw, folder, warn=print):
    """Puts sound files in the place of streams (ID.wav) and short sounds (sample_N.wav), see audio.py."""
    folder, sound, samples = Path(folder), audio.Audio(scw), audio.Samples(scw)
    for path in sorted(folder.iterdir()):
        name = re.fullmatch("sample_([0-9]+)|([0-9a-f]{8})", path.stem.lower())
        if path.suffix.lower() not in SOUNDS or not name:
            continue
        if name[1] and int(name[1]) < len(samples):
            i = int(name[1])
            samples.set(i, audio.read_file(path, samples.rate(i), samples.channels(i)))
        elif name[2] and int(name[2], 16) in sound.streams:
            stream = sound.streams[int(name[2], 16)]
            sound.set(int(name[2], 16), audio.read_file(path, stream.rate, stream.channels))
        else:
            warn(f"{folder.name}/{path.name}: no such sound")
    sound.store()
    samples.store()


def apply(scw, name, files, texts, level=0.3, warn=print):
    """Mixes the recordings (id -> file) of the level `name` into the container; texts: subtitle id -> text."""
    files, sound = dict(files), audio.Audio(scw)
    known = {re.sub("[+~]", "", texts[id]): path for id, path in files.items() if id >> 24 == 2 and texts.get(id)}
    for id, stream in sound.streams.items():
        path = files.pop(id, None) or known.get(re.sub("[+~]", "", texts.get(id) or "\0"))
        if path:
            old = sound.get(id)
            line = audio.read_file(path, stream.rate, stream.channels)
            line = prepare(line, stream.rate, max(audio.loudness(old, stream.rate), LOUDNESS / 3))
            sound.set(id, audio.overlay(old, [(DELAY, line)], stream.rate, level) if level else line.astype(np.int16))
    where = film_streams(scw, sound, name)
    for film, lines in films(scw).items():
        if not any(id in files for _, id in lines):
            continue
        if film not in where:
            warn(f"{name}: the sound of {film} is not known")
            continue
        id, begin = where[film]
        stream, voices, free = sound.streams[id], [], 0
        for i, (time, line_id) in enumerate(lines):
            if line_id not in files:
                continue
            line = prepare(audio.read_file(files.pop(line_id), stream.rate, stream.channels), stream.rate, LOUDNESS)
            start = max(begin + time, free)
            if start > begin + time + 0.7:
                warn(f"{name}/{line_id:08x}: starts {start - begin - time:.1f} s late, the line before is too long")
            voices.append((start, line))
            free = start + line.shape[1] / stream.rate + GAP
        sound.set(id, audio.overlay(sound.get(id), voices, stream.rate, level or 0.3))
    for id in files:
        warn(f"{name}/{id:08x}: no such voice line or film subtitle")
    sound.store()
