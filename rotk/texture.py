"""Texture sets of the game: every resource whose type starts with "txf".

    "TXW " u32 528, "HEAD" u32 8, u16 0, u16 count, u32 0
    "TXHE" u32 count*80, then count entries of 80 bytes
    "CLHE" u32 0
    "TXDA" u32 length, the pictures one after another, zeros up to 16 bytes
    "CLDA" u32 0

An entry: +0 name (8 characters, zeros), +8 four mip levels of 12 bytes: u32 offset in
the pictures, u16 size / 16, u16 FFFF, u16 0, u16 width / 64 (at least 1), all zero if
unused; +56 u16 width, u16 height, +60 u8 format, +61 u8 number of mip levels,
+63 u8 log2 width, +64 u8 log2 height, +72 u32 index.  Sizes are powers of two.
With our patch of ROTK.exe a level may have more than 1 MB: the u16 after the size is
then its upper half.
"""
import io
import struct
from dataclasses import dataclass

from PIL import Image

ENTRY = 80
FORMATS = {1: b"DXT1", 2: b"DXT3", 3: b"DXT5"}


class TextureError(Exception):
    pass


@dataclass
class Texture:
    entry: bytes
    data: bytes

    @property
    def name(self):
        return self.entry[:8].split(b"\0")[0].decode("latin1")

    @property
    def size(self):
        return struct.unpack_from("<HH", self.entry, 56)

    @property
    def format(self):
        return FORMATS[self.entry[60]].decode()

    @property
    def levels(self):
        return self.entry[61]

    def image(self):
        (w, h), n = self.size, _bytes(*self.size, self.entry[60])
        head = struct.pack("<4s7I44x", b"DDS ", 124, 0x81007, h, w, n, 0, 0)
        head += struct.pack("<2I4s5I5I", 32, 4, FORMATS[self.entry[60]], *(0,) * 5, 0x1000, *(0,) * 4)
        return Image.open(io.BytesIO(head + self.data[:n])).convert("RGBA")

    def replace(self, image):
        """Another picture; its size may differ from the original.  The format stays, only a picture with
        transparent parts turns DXT1 into DXT3."""
        w, h = image.size
        if any(v & (v - 1) or not 4 <= v <= 4096 for v in (w, h)):
            raise TextureError(f"{self.name}: width and height must be 4, 8, 16 ... 4096, not {w}x{h}")
        data, entry, at = [], bytearray(self.entry), 0
        if entry[60] == 1 and "A" in image.getbands() and image.getchannel("A").getextrema()[0] < 255:
            entry[60] = 2
        entry[8:56] = bytes(48)
        for level in range(self.levels):
            size = max(w >> level, 1), max(h >> level, 1)
            part = encode(image if level == 0 else image.resize(size, Image.BOX), entry[60])
            data.append(part + bytes(-len(part) % 16))
            low, high = len(data[-1]) // 16 & 0xFFFF, len(data[-1]) >> 20
            struct.pack_into("<IHHHH", entry, 8 + 12 * level, at, low, high or 0xFFFF, 0, max(size[0] // 64, 1))
            at += len(data[-1])
        struct.pack_into("<HH", entry, 56, w, h)
        entry[63], entry[64] = w.bit_length() - 1, h.bit_length() - 1
        self.entry, self.data = bytes(entry), b"".join(data)


def _bytes(w, h, kind):
    return max(w // 4, 1) * max(h // 4, 1) * (8 if kind == 1 else 16)


def is_set(data):
    return data[:4] == b"TXW " and data[24:28] == b"TXHE"


def parse(data):
    if not is_set(data):
        raise TextureError("not a texture set")
    count, at = struct.unpack_from("<H", data, 18)[0], 32
    entries = [data[at + ENTRY * i:at + ENTRY * (i + 1)] for i in range(count)]
    at += ENTRY * count
    if data[at:at + 12] != b"CLHE\0\0\0\0TXDA":
        raise TextureError("unknown kind of texture set")
    size, at = struct.unpack_from("<I", data, at + 12)[0], at + 16
    starts = [struct.unpack_from("<I", e, 8)[0] for e in entries] + [size]
    if starts != sorted(starts) or starts[0]:
        raise TextureError("unknown order of the pictures")
    w, h = struct.unpack_from("<HH", entries[-1], 56) if entries else (0, 0)
    last = sum(_bytes(max(w >> i, 1), max(h >> i, 1), entries[-1][60]) for i in range(entries[-1][61]))
    starts[-1] = min(size, starts[-2] + last)
    return [Texture(e, data[at + a:at + b]) for e, a, b in zip(entries, starts, starts[1:])]


def build(textures):
    pictures, entries = b"", []
    for t in textures:
        entry = bytearray(t.entry)
        move = len(pictures) - struct.unpack_from("<I", entry, 8)[0]
        for level in range(t.levels):
            struct.pack_into("<I", entry, 8 + 12 * level, struct.unpack_from("<I", entry, 8 + 12 * level)[0] + move)
        entries.append(bytes(entry))
        pictures += t.data
    out = b"TXW " + struct.pack("<I4sIHHI", 528, b"HEAD", 8, 0, len(textures), 0)
    out += b"TXHE" + struct.pack("<I", ENTRY * len(textures)) + b"".join(entries)
    pictures += bytes(-(len(out) + 16 + len(pictures) + 8) % 16)
    return out + b"CLHE\0\0\0\0TXDA" + struct.pack("<I", len(pictures)) + pictures + b"CLDA\0\0\0\0"


# ---- encoder ----------------------------------------------------------------


def encode(image, kind):
    """DXT1 (opaque), DXT3 or DXT5 data of an image."""
    import numpy as np

    pixels = np.asarray(image.convert("RGBA")).astype(np.float32)
    h, w = pixels.shape[:2]
    pixels = np.pad(pixels, ((0, -h % 4), (0, -w % 4), (0, 0)), "edge")
    h, w = pixels.shape[:2]
    blocks = pixels.reshape(h // 4, 4, w // 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 4)
    color = _encode_color(np, blocks[..., :3])
    if kind == 1:
        return color.tobytes()
    alpha = (_encode_alpha3 if kind == 2 else _encode_alpha5)(np, blocks[..., 3])
    return np.hstack([alpha, color]).tobytes()


def _encode_color(np, c):
    """Ends along the main axis of the colours of a block, then improved by least squares."""
    mean = c.mean(1, keepdims=True)
    d = c - mean
    axis = np.linalg.eigh(np.einsum("nij,nik->njk", d, d))[1][:, :, 2]
    t = np.einsum("nij,nj->ni", d, axis)
    a = mean[:, 0] + axis * t.max(1, keepdims=True)
    b = mean[:, 0] + axis * t.min(1, keepdims=True)
    best = None
    weights = np.array([1, 0, 2 / 3, 1 / 3], np.float32)
    for _ in range(4):
        qa, qb = _to565(np, a), _to565(np, b)
        qa, qb = np.maximum(qa, qb), np.minimum(qa, qb)
        pa, pb = _from565(np, qa), _from565(np, qb)
        palette = pa[:, None] * weights[None, :, None] + pb[:, None] * (1 - weights)[None, :, None]
        error = ((c[:, :, None] - palette[:, None]) ** 2).sum(3)
        index = error.argmin(2)
        index[qa == qb] = 0  # equal ends would switch to the mode with transparency
        total = np.take_along_axis(error, index[..., None], 2)[..., 0].sum(1)
        if best is None:
            best = [qa, qb, index, total]
        else:
            better = total < best[3]
            for i, new in enumerate((qa, qb, index, total)):
                best[i][better] = new[better]
        u = weights[index]
        v = 1 - u
        uu, vv, uv = (u * u).sum(1), (v * v).sum(1), (u * v).sum(1)
        det = uu * vv - uv * uv
        ok = det > 1e-3
        det = np.where(ok, det, 1)[:, None]
        cu, cv = np.einsum("ni,nij->nj", u, c), np.einsum("ni,nij->nj", v, c)
        a = np.where(ok[:, None], (cu * vv[:, None] - cv * uv[:, None]) / det, pa)
        b = np.where(ok[:, None], (cv * uu[:, None] - cu * uv[:, None]) / det, pb)
    qa, qb, index, _ = best
    bits = (index.astype(np.uint32) << (2 * np.arange(16, dtype=np.uint32))).sum(1).astype("<u4")
    out = np.zeros((len(c), 8), np.uint8)
    out[:, 0:2] = qa.astype("<u2").view(np.uint8).reshape(-1, 2)
    out[:, 2:4] = qb.astype("<u2").view(np.uint8).reshape(-1, 2)
    out[:, 4:8] = bits.view(np.uint8).reshape(-1, 4)
    return out


def _to565(np, c):
    c = np.clip(c, 0, 255)
    r, g, b = (np.rint(c[:, i] * m / 255).astype(np.uint16) for i, m in enumerate((31, 63, 31)))
    return r << 11 | g << 5 | b


def _from565(np, q):
    r, g, b = q >> 11, q >> 5 & 63, q & 31
    return np.stack([r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2], 1).astype(np.float32)


def _encode_alpha3(np, a):
    v = np.rint(a / 17).astype(np.uint8)
    return v[:, 0::2] | v[:, 1::2] << 4


def _encode_alpha5(np, a):
    hi, lo = a.max(1), a.min(1)
    span = np.where(hi > lo, hi - lo, 1)[:, None]
    step = np.rint((hi[:, None] - a) * 7 / span).astype(np.uint64)  # 0 = hi ... 7 = lo
    code = np.where(step == 0, 0, np.where(step == 7, 1, step + 1)).astype(np.uint64)
    code[hi == lo] = 0
    bits = np.zeros(len(a), np.uint64)
    for i in range(16):
        bits |= code[:, i] << np.uint64(3 * i)
    out = np.zeros((len(a), 8), np.uint8)
    out[:, 0], out[:, 1] = hi.astype(np.uint8), lo.astype(np.uint8)
    out[:, 2:] = bits.astype("<u8").view(np.uint8).reshape(-1, 8)[:, :6]
    return out
