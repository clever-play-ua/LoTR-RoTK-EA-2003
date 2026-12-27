"""Game fonts: reading them and drawing new ones from TrueType / OpenType files.

A `font` resource (FNTS) is a 4-bit picture of all glyphs and a table of

    u16 code, u8 width, u8 height, u16 x, u16 y, u8 advance, s8 x offset, s8 y offset, u8 0

sorted by code (size index << 13 | page << 8 | byte, see text.py).  The y offset counts from the top
of the line.  The resource id is <bit of the size set> | <slot>, and the slots are

    0  body text          1  small text of the menus
    2  headings           3  smallest text

ROTK Fix paints controller buttons into the unused rows between the glyphs and the
next power of two of the picture height, so some rows are left for them.
"""
import struct
import unicodedata
from dataclasses import dataclass
from string import ascii_letters

import numpy as np
from PIL import Image, ImageDraw, ImageFont, features

from . import text

HEADER = struct.Struct("<4sIHHI3sBIII")
GLYPH = struct.Struct("<HBBHHBbbB")
ICONS, ICON_MAX = 16, 48  # button pictures of ROTK Fix: count, largest height


class FontError(Exception):
    pass


@dataclass
class Slot:
    """Metrics in pixels on a 1024x768 screen: height of the line, of the baseline, of capitals.

    The game shows each font in a few sizes; `strikes` are those factors.  Every one gets
    its own pictures, so that text is never resized on the screen.  Korean has too many
    syllables for that.  `korean` are the sizes for syllables of short texts, of those that occur
    only in long texts, and only in subtitles; for another size the game scales the nearest one.
    """
    line: float
    base: float
    cap: float
    strikes: tuple
    korean: tuple
    ornaments: bool = False  # `£` and `¥` are the swashes around the names of the upgrades


# Line, baseline and capitals are those of the original fonts, so all layouts stay in place.
SLOTS = {
    0: Slot(50, 37, 34, (0.9, 0.7128, 0.675, 0.63, 0.594),
            ((0.7128, 0.675, 0.63, 0.594), (0.7128, 0.675, 0.63), (0.7128,)), True),
    1: Slot(32, 22, 21, (1.8, 1.35, 1.26, 0.9, 0.81, 0.72), ((1.35, 0.9, 0.81, 0.72), (0.9, 0.81), (0.9,))),
    2: Slot(61, 42, 41, (0.9, 0.675, 0.45), ((0.9, 0.675, 0.45), (0.45,), (0.45,))),
    3: Slot(24, 19, 17, (1.08, 0.9), ((1.08, 0.9), (0.9,), (0.9,)), True),
}
SHORT, LONG, SPEECH = range(3)  # places in Slot.korean
# Screen heights that get their own pictures -> bit in the resource id (80h has another meaning).
_BITS = [1 << b for b in (4, 5, 6, *range(8, 20))]
HEIGHTS = (480, 600, 720, 768, 900, 1024, 1080, 1200, 1440, 1600, 2160)


def sets(heights=HEIGHTS):
    return list(zip(sorted(heights), _BITS))


# ---- drawing ----------------------------------------------------------------


class Face:
    """A font file scaled by the height of its capitals (or of `sample`)."""

    def __init__(self, path, sample="H", scale=1.0, index=0):
        self.path, self.sample, self.scale, self.index = path, sample, scale, index
        self._sizes = {}
        big = ImageFont.truetype(path, 1000, index=index)
        box = big.getbbox(sample, anchor="ls")
        self.em = 1000 / -box[1]  # font size for capitals of height 1
        from fontTools.ttLib import TTFont
        with TTFont(path, fontNumber=index, lazy=True) as f:
            self.chars = set(f.getBestCmap())

    def __contains__(self, char):
        return ord(char) in self.chars

    def at(self, cap):
        size = cap * self.em * self.scale
        if size not in self._sizes:
            self._sizes[size] = ImageFont.truetype(self.path, size, index=self.index,
                                                   layout_engine=ImageFont.Layout.BASIC)
        return self._sizes[size]

    def ink(self, string, cap):
        """(image, left, top) of a string laid out by the rules of the font."""
        if not features.check("raqm"):
            raise FontError("Thai and Vietnamese need Pillow with raqm")
        size = cap * self.em * self.scale
        font = ImageFont.truetype(self.path, size, index=self.index, layout_engine=ImageFont.Layout.RAQM)
        mask, (left, top) = font.getmask2(string, mode="L", anchor="ls")
        return np.frombuffer(bytes(mask), np.uint8).reshape(mask.size[::-1]).astype(int), left, -top


def _crop(a, left, top):
    rows, columns = np.flatnonzero((a > 40).any(1)), np.flatnonzero((a > 40).any(0))
    if not len(rows):
        raise FontError("a mark has no picture")
    return a[rows[0]:rows[-1] + 1, columns[0]:columns[-1] + 1], left + columns[0], top - rows[0]


def _added(face, before, after, cap):
    """(image, left, top) of what the string `after` has more than `before`."""
    (new, x, y), (old, x0, y0) = face.ink(after, cap), face.ink(before, cap)
    left, right = min(x, x0), max(x + new.shape[1], x0 + old.shape[1])
    top, bottom = max(y, y0), min(y - new.shape[0], y0 - old.shape[0])
    out = np.zeros((top - bottom, right - left), int)
    out[top - y:top - y + new.shape[0], x - left:x - left + new.shape[1]] = new
    out[top - y0:top - y0 + old.shape[0], x0 - left:x0 - left + old.shape[1]] -= old
    return _crop(out.clip(0, 255), left, top)


@dataclass
class Glyph:
    image: Image.Image  # None for blanks
    left: int
    top: int  # above the baseline
    advance: float


def _picture(a, left, top, advance):
    return Glyph(Image.fromarray(a.astype(np.uint8)), int(left), int(top), advance)


THAI_AFTER = {"left": "ปิ", "low left": "ป", "low": "ก"}  # where a tone mark of that kind stands


def _thai(face, char, cap):
    """Marks at the place that the rules of the font give them, see text.shape_thai."""
    kind, char = text.THAI_VARIANTS.get(char, ("", char))
    if kind == "bare":  # the letter without its lower part
        a, left, top = face.ink(char, cap)
        return _picture(*_crop(a[:max(top, 1)], left, top), face.at(cap).getlength(char))
    if char in "่้๊๋์":
        before = THAI_AFTER.get(kind, "กิ")
    elif char in "ฺุู":
        before = "ฎ" if kind else "ก"
    else:
        before = "ป" if kind else "ก"
    a, left, top = _added(face, before, before + char, cap)
    return _picture(a, left - round(face.at(cap).getlength(before[0])), top, 0)


def _composed(faces, char, cap):
    """An accented Latin letter that the font of the plain letter lacks: that letter with the
    accents of the first font that has the whole letter.  None if there is no need for it."""
    parts = unicodedata.normalize("NFD", char)
    if len(parts) < 2 or parts[0] not in ascii_letters:
        return None
    face = next((f for f in faces if parts[0] in f), None)
    other = next((f for f in faces if char in f), None)
    if face is other or not face or not other:
        return None
    below = [m for m in parts[1:] if m == "\u0323"]
    marks = [m for m in parts[1:] if m not in below]
    base = parts[0]
    while marks and unicodedata.normalize("NFC", base + marks[0]) in face:
        base = unicodedata.normalize("NFC", base + marks.pop(0))
    if base == "i" and marks and "ı" in face:
        base = "ı"
    a, left, top = _crop(*face.ink(base, cap))
    plain = parts[0]
    for mark in marks + below:
        whole = unicodedata.normalize("NFC", plain + mark)
        old = _crop(*other.ink("ı" if plain == "i" and mark not in below else plain, cap))
        b, x, y = _crop(*other.ink(whole, cap))
        if mark == "\u031b":  # the horn touches the letter
            b, x, y = _added(other, plain, whole, cap)
            x += left + a.shape[1] - old[1] - old[0].shape[1]
            y += top - old[2]
        elif mark in below:
            cut = old[2] - old[0].shape[0]  # the bottom of the letter
            if (b[y - cut + 1:] > 40).any():
                b, x, y = _crop(b[y - cut + 1:], x, cut - 1)
                x = left + (a.shape[1] - b.shape[1]) // 2
            else:  # beside the tail of y
                b, x, y = _added(other, plain, whole, cap)
                x += left + a.shape[1] - old[1] - old[0].shape[1]
        else:
            b, x, y = _crop(b[:y - old[2] - 1], x, y) if y - old[2] > 2 else (b[:1], x, y)
            gap = max(1, y - b.shape[0] - old[2])
            x, y = left + (a.shape[1] - b.shape[1] + 1) // 2, top + gap + b.shape[0]
        a, left, top = _merge((a, left, top), (b, x, y))
    return _picture(a, left, top, face.at(cap).getlength(base))


def _merge(one, two):
    left, top = min(one[1], two[1]), max(one[2], two[2])
    right = max(p[1] + p[0].shape[1] for p in (one, two))
    bottom = min(p[2] - p[0].shape[0] for p in (one, two))
    out = np.zeros((top - bottom, right - left), int)
    for a, x, y in (one, two):
        part = out[top - y:top - y + a.shape[0], x - left:x - left + a.shape[1]]
        np.maximum(part, a, out=part)
    return out, left, top


def draw(faces, char, cap):
    kind = text.THAI_VARIANTS.get(char, ("", char))
    if kind[0] or char in "ัิีึืฺุู็่้๊๋์ํ":
        face = next((f for f in faces if kind[1] in f), None)
        return face and _thai(face, char, cap)
    glyph = _composed(faces, char, cap)
    if glyph:
        return glyph
    for face in faces:
        if char in face:
            break
    else:
        return None
    font = face.at(cap)
    mask, (left, top) = font.getmask2(char, mode="L", anchor="ls")
    glyph = Glyph(None, 0, 0, font.getlength(char))
    if mask.size[0] and mask.size[1]:
        image = Image.frombytes("L", mask.size, bytes(mask))
        box = image.point(lambda v: 255 * (v > 8)).getbbox()
        if box:
            glyph.image, glyph.left, glyph.top = image.crop(box), left + box[0], -(top + box[1])
    return glyph


def _ornament(char, unit):
    """Swash over the start (`£`) or under the end (`¥`) of a title; `unit` = line height / 50.
    Returns the glyph and its distance from the top of the line."""
    sharp = 8
    width, height = min(255, round(167 * unit)), max(2, round(16 * unit))
    image = Image.new("L", (width * sharp, height * sharp))
    pen = ImageDraw.Draw(image)
    points = [(width / unit + 3, 3.0, 5.0), (80, 2.7, 4.2), (30, 2.7, 3.2), (19, 3.6, 3.0), (10, 6.0, 3.0),
              (4.6, 9.2, 3.2), (3.2, 11.6, 3.0), (4.6, 13.6, 2.6), (8.5, 14.2, 2.0)]
    points = [tuple(v * unit * sharp for v in p) for p in points]
    points = [points[0]] + points + [points[-1]]
    for p0, p1, p2, p3 in zip(points, points[1:], points[2:], points[3:]):  # Catmull-Rom curve
        steps = max(2, int(abs(p2[0] - p1[0]) + abs(p2[1] - p1[1])))
        straight = p2[0] > 25 * unit * sharp
        for i in range(steps + 1):
            t = i / steps
            x, y, d = (a + (b - a) * t if straight else
                       (2 * a + (b - z) * t + (2 * z - 5 * a + 4 * b - c) * t * t + (3 * a - z - 3 * b + c) * t ** 3) / 2
                       for z, a, b, c in zip(p0, p1, p2, p3))
            pen.ellipse((x - d / 2, y - d / 2, x + d / 2, y + d / 2), fill=255)
    image = image.resize((width, height), Image.BOX)
    left = char == "£"
    if not left:
        image = image.rotate(180)
    return Glyph(image, max(-128, round(-68 * unit)), 0, (24 if left else 27) * unit), round((20 if left else 10) * unit)


def _quantize(image):
    return bytes((v * 15 + 127) // 255 for v in image.tobytes())


def _pack(sizes, width):
    """Shelf packing.  {code: (w, h)} -> ({code: (x, y)}, height)"""
    places, x, y, shelf = {}, 1, 1, 0
    for code, (w, h) in sorted(sizes.items(), key=lambda i: (-i[1][1], i[0])):
        if x + w + 1 > width:
            x, y, shelf = 1, y + shelf + 2, 0
        places[code] = (x, y)
        x, shelf = x + w + 2, max(shelf, h)
    return places, y + shelf + 1


def _power(n):
    return 1 << (n - 1).bit_length()


def _arrange(sizes, cap):
    """Choose the picture size, leaving rows for the button pictures."""
    icon = min(ICON_MAX, int(cap * 1.3) + 1)
    best = None
    for width in (256, 512, 1024, 2048, 4096):
        if max(w for w, _ in sizes.values()) + 2 > width:
            continue
        places, height = _pack(sizes, width)
        rows = -(-ICONS * (2 * icon + 2) // (width - 2 * icon))  # the widest pictures are twice as wide as high
        full = _power(height)
        if full - height < rows * (icon + 2) + 2:
            height, full = full + 1, 2 * full
        if full <= 4096 and (best is None or width * full < best[0]):
            best = width * full, width, height, places
    if best is None:
        raise FontError("too many glyphs for one font")
    return best[1:]


def build(faces, codes, slot, screen_height, kinds={}):
    """FNTS resource with the glyphs `codes` = {code: character}; `slot` is a Slot.
    `kinds` = {code: SHORT, LONG or SPEECH} for Korean syllables."""
    glyphs, missing = {}, []  # glyphs: code -> (Glyph, baseline)
    for index, strike in enumerate(slot.strikes):
        k = strike * screen_height / 768
        # whole pixels for the baseline and the capitals keep horizontal strokes sharp
        base, cap = round(slot.base * k), max(5, round(slot.cap * k))
        if not index:
            line, largest = round(slot.line * k), cap
        for code, char in codes.items():
            if code in kinds and strike not in slot.korean[kinds[code]]:
                continue
            if char in text.ORNAMENTS and slot.ornaments:
                glyphs[index << 13 | code] = _ornament(char, slot.line * k / 50)
                continue
            g = draw(faces, char, cap)
            if g is not None:
                glyphs[index << 13 | code] = g, base
            elif char not in missing:
                missing.append(char)
    sizes, shared = {}, {}
    for code, (g, _) in glyphs.items():  # the same letter on two pages is stored once
        if g.image is not None:
            first = shared.setdefault((code >> 13, codes[code & 0x1FFF]), code)
            sizes[first] = g.image.size
    width, height, places = _arrange(sizes, largest)
    pixels = bytearray(width * height)
    for code, (x, y) in places.items():
        w, h = sizes[code]
        src = _quantize(glyphs[code][0].image)
        for row in range(h):
            at = (y + row) * width + x
            pixels[at:at + w] = src[row * w:row * w + w]
    table = bytearray()
    for code in sorted(glyphs):
        g, base = glyphs[code]
        w = h = x = y = 0
        if g.image is not None:
            (w, h), (x, y) = g.image.size, places[shared[code >> 13, codes[code & 0x1FFF]]]
        entry = (code, w, h, x, y, round(g.advance), g.left, min(127, base - g.top) if h else 0, 0)
        try:
            table += GLYPH.pack(*entry)
        except struct.error:
            raise FontError(f"{codes[code & 0x1FFF]!r} is too large at {screen_height} lines: {entry}")
    shape_at = 32 + len(table) + (-len(table) % 16)
    kern_at = shape_at + 16 + width * height // 2
    out = bytearray(HEADER.pack(b"FNTS", kern_at, 200, len(glyphs), 9, b"\0\0\0", line, 32, kern_at, shape_at))
    out += table.ljust(shape_at - 32, b"\0")
    out += struct.pack("<IHH8x", 0x7A, width, height)
    out += bytes(a | b << 4 for a, b in zip(pixels[::2], pixels[1::2])) + bytes(4)  # no kerning pairs
    return bytes(out), missing


# ---- reading ----------------------------------------------------------------


@dataclass
class Font:
    line: int
    glyphs: dict  # code -> (w, h, x, y, advance, x offset, y offset)
    image: Image.Image


def parse(data):
    magic, _, _, count, _, _, line, table, _, shape = HEADER.unpack_from(data)
    if magic != b"FNTS":
        raise FontError("not a font")
    glyphs = {}
    for i in range(count):
        code, *rest = GLYPH.unpack_from(data, table + 12 * i)
        glyphs[code] = tuple(rest[:7])
    width, height = struct.unpack_from("<HH", data, shape + 4)
    raw = data[shape + 16:shape + 16 + width * height // 2]
    pixels = bytes(v for b in raw for v in ((b & 15) * 17, (b >> 4) * 17))
    return Font(line, glyphs, Image.frombytes("L", (width, height), pixels))


def codes_for(tags, base="cp1252"):
    """{code: character} for the text languages `tags`: ASCII, everything the pages of these
    languages contain, and code page `base` if one of them still uses the original page."""
    old = any(t not in text.LANGUAGES for t in tags)
    # the game shows character A7h for anything it does not know
    result = {b: bytes((b,)).decode(base, "ignore") for b in range(0x20, 0x100) if b < 0x7F or b == 0xA7 or old}
    for page in {text.LANGUAGES[t][0] for t in tags if t in text.LANGUAGES}:
        for p in text.KOR if page == text.KOR[0] else (page,):
            for i, c in enumerate(text.pages()[p]):
                if c:
                    result[p << 8 | 0x80 + i] = c
    result.update((ord(c), c) for c in text.ORNAMENTS)
    return {code: c for code, c in result.items() if c and c not in "\x7f\xad\x98"}
