"""Patch ROTK.exe: a page of glyphs for every text language, and sharp fonts.

The code is ours (tools/textpatch.asm); no game code is shipped.  The patch adds
one section and redirects a few places of the text renderer to it.  Languages
that are not in the table keep the original text behaviour.
"""
import json
import os
import re
import struct

SECTION = b".rotk\0\0\0"
SIZE = 0x1000
ORIGINAL_SETS = ((480, 0x10), (768, 0x20))  # the two font sizes the game comes with
IMAGE_BASE = 0x400000


# Frames per second of the times of the film subtitles.  With one text language and English sound the game takes itself for
# the American version and counts 30, so the subtitles run ahead; the films of this edition are timed for 25.
FILM_RATE = 0x50B9DD, bytes.fromhex("c74424140000f041"), bytes.fromhex("c74424140000c841")
# "has the game only English text?"; then the main menu gets the entry "Trailer" (original, always no)
TRAILER = 0x4E4750, bytes.fromhex("8b0dfc668e"), bytes.fromhex("33c0c39090")
# the main menu asks that; the entry opens the language screen instead when there are several (see langscreen.py)
ENTRY = 0x4EEF11, bytes.fromhex("e83a58ffff"), bytes.fromhex("b001909090")
# the language screen hides its buttons from the number of languages + 1 to 5; langscreen.py adds three more
LANGUAGE_BUTTONS = (0x4EE00A, "83f805", "83f808"), (0x4EE035, "83fe06", "83fe09")
# where the subtitles take entry 13 (yellow) of the text palette
COLOR_AT, COLOR_ORIGINAL = 0x4E4F0C, bytes.fromhex("a150668e008a88340800008b4424108b1528d656005650680000003f888af4000000")


class ExeError(Exception):
    pass


def _color_code(color):
    """The same calls with a colour of our own: "#RRGGBB", stored halved (0x80 is full brightness)."""
    if not re.fullmatch("#[0-9A-Fa-f]{6}", color):
        raise ExeError(f"a colour looks like #F0DC9C, not {color}")
    r, g, b = (round(v * 128 / 255) for v in bytes.fromhex(color[1:]))
    # mov eax,[esp+10h]; mov edx,[56d628h]; push esi; push eax; push 0.5
    # mov byte [edx+0f4h],12h (the free colour); mov dword [edx+0ach],colour
    return bytes.fromhex("8b4424108b1528d656005650680000003fc682f400000012c782ac000000") + bytes((r, g, b, 0x80))


def _spec():
    with open(os.path.join(os.path.dirname(__file__), "textpatch.json")) as f:
        return json.load(f)


def _sections(exe):
    pe = struct.unpack_from("<I", exe, 0x3C)[0]
    if exe[pe:pe + 4] != b"PE\0\0":
        raise ExeError("not a Windows executable")
    count, opt = struct.unpack_from("<H", exe, pe + 6)[0], struct.unpack_from("<H", exe, pe + 20)[0]
    return pe, count, pe + 24 + opt


def is_patched(exe):
    _, count, table = _sections(exe)
    return any(exe[table + 40 * i:table + 40 * i + 8] == SECTION for i in range(count))


def _body(spec, languages, sets, strikes):
    """Contents of the added section: languages, font sets, work space, text sizes, code."""
    langs = b"".join(tag.encode("ascii") + b"\0" + bytes((page, rtl, title, 0)) for tag, page, rtl, title in languages)
    heights = b"".join(struct.pack("<II", *s) for s in sorted(sets))
    if len(langs) + 4 > spec["main"] - spec["langs"] or len(heights) + 8 > 0x70 or not sets:
        raise ExeError("too many languages or font sets")
    if len(strikes) != 4 or not all(0 < len(s) <= 8 and list(s) == sorted(s, reverse=True) for s in strikes):
        raise ExeError("bad list of text sizes")
    sizes = b"".join(struct.pack("<8f", *s, *(0,) * (8 - len(s))) for s in strikes)
    body = bytearray(SIZE)
    for at, part in ((spec["langs"], langs), (spec["sets"], heights), (spec["strikes"], sizes),
                     (spec["title"], b"title0"), (spec["main"], b"main0"),
                     (spec["rotkfix"], b"ROTKFix.dll"),
                     (spec["code_at"], bytes.fromhex(spec["code"]))):
        body[at:at + len(part)] = part
    if len(body) != SIZE:
        raise ExeError("the patch does not fit its section")
    return bytes(body)


def patch(exe, languages, sets=ORIGINAL_SETS, strikes=((1,),) * 4, subtitle_color=None, trailer=True):
    """Returns the patched file.

    languages: (tag, page, right_to_left, number of the title picture); sets: (screen height the fonts
    were drawn for, bit in the font resource ids) pairs; strikes: for each of the
    four fonts the text sizes it has pictures for, largest first; subtitle_color: "#RRGGBB" instead of yellow.
    trailer: False hides the entry of the main menu that the game shows when it has one language.
    """
    spec, exe = _spec(), bytearray(exe)
    pe, count, table = _sections(exe)
    rva = spec["section_va"] - IMAGE_BASE
    body = _body(spec, languages, sets, strikes)
    if is_patched(exe):  # only refresh our own section
        at = next(table + 40 * i for i in range(count) if exe[table + 40 * i:table + 40 * i + 8] == SECTION)
        size, start = struct.unpack_from("<II", exe, at + 16)
        if size != SIZE or start + size != len(exe):
            raise ExeError("the file was patched by another version; start from the original ROTK.exe")
        exe[start:start + size] = body
    else:
        if struct.unpack_from("<I", exe, pe + 0x50)[0] != rva or len(exe) % 0x1000:
            raise ExeError("unsupported ROTK.exe (a protected or different build)")
        header = table + 40 * count
        exe[header:header + 40] = SECTION + struct.pack(
            "<IIIIIIHHI", SIZE, rva, SIZE, len(exe), 0, 0, 0, 0, 0xE0000020)
        struct.pack_into("<H", exe, pe + 6, count + 1)
        struct.pack_into("<I", exe, pe + 0x50, rva + SIZE)
        exe += body
    changes = [(p["va"], bytes.fromhex(p["original"]), bytes.fromhex(p["new"])) for p in spec["patches"]]
    for va, five, eight in LANGUAGE_BUTTONS:
        at, both = va - IMAGE_BASE, (bytes.fromhex(five), bytes.fromhex(eight))
        if exe[at:at + 3] not in both:
            raise ExeError(f"unexpected code at 0x{va:x}; this is not the supported ROTK.exe")
        exe[at:at + 3] = both[len(languages) > 5]
    for h in spec["hooks"]:
        orig = bytes.fromhex(h["original"])
        jump = b"\xE9" + struct.pack("<i", h["target"] - h["va"] - 5) + b"\x90" * (len(orig) - 5)
        changes.append((h["va"], orig, jump))
    at = FILM_RATE[0] - IMAGE_BASE
    if exe[at:at + 8] not in FILM_RATE[1:]:
        raise ExeError(f"unexpected code at 0x{FILM_RATE[0]:x}; this is not the supported ROTK.exe")
    exe[at:at + 8] = FILM_RATE[2]
    show, hide = TRAILER[1:]
    at = TRAILER[0] - IMAGE_BASE
    if exe[at:at + 5] not in (show, hide):
        raise ExeError(f"unexpected code at 0x{TRAILER[0]:x}; this is not the supported ROTK.exe")
    exe[at:at + 5] = show if trailer else hide
    at = ENTRY[0] - IMAGE_BASE
    if exe[at:at + 5] not in ENTRY[1:]:
        raise ExeError(f"unexpected code at 0x{ENTRY[0]:x}; this is not the supported ROTK.exe")
    exe[at:at + 5] = ENTRY[1 + (len(languages) > 1)]
    at, new = COLOR_AT - IMAGE_BASE, _color_code(subtitle_color) if subtitle_color else COLOR_ORIGINAL
    if exe[at:at + 30] not in (COLOR_ORIGINAL[:30], _color_code("#000000")[:30]):
        raise ExeError(f"unexpected code at 0x{COLOR_AT:x}; this is not the supported ROTK.exe")
    exe[at:at + len(new)] = new
    for va, orig, new in changes:
        at, n = va - IMAGE_BASE, len(new)
        if exe[at:at + len(orig)] != orig and exe[at:at + n] != new:
            raise ExeError(f"unexpected code at 0x{va:x}; this is not the supported ROTK.exe")
        exe[at:at + n] = new
    return bytes(exe)
