"""The language screen: three more buttons (the original has five) and an entry of the main menu that opens it.

The screens of the menu are one resource ("igc" 0Ah of fro03.scw) with four sections:

    HDR  its end, then records (name, class, data) of 12 bytes; all are offsets from the start of the resource
    BOD  data of the elements: +0 the parent, +4 the list of children, +40h x, +44h y
    DAT  names and lists (count, offsets); the list of a button is followed by its action, +30h is the number
         of the language as a float
    REP  the places of all offsets; the game turns them into addresses

HDR cannot grow without moving everything, so the new buttons take the nine records of a debug window
("restart?" of the debug menu). Their data goes to the end of DAT and their offsets into REP.
"""
import struct

SCREEN, SPARE, COUNT = "LangCheckScreen", "pageSODrestartdbgsure", 8
LEVEL, ORIGINAL = "fro03", 5
# The entry "Trailer" of the main menu, unused here.  +8Ch of a button is its action: 'rpn!', the size, then
# groups of 1, float; the last three are the kind of event, the command and its number.
ENTRY, ENTRY_TEXT, EVENT = "PlayTrailer", "mainMenuPlayTrailer", 0x34
PLAY_FILM, OPEN_LANGUAGES = (1400, 36, 1001), (2000, 11, 20)
BUTTON, TEXT, ACTION, NUMBER, STEP = 0xA0, 0xC0, 0x5C, 0x30, 0.05


class ScreenError(Exception):
    pass


def add_entry(data):
    """The resource with the entry of the main menu opening the language screen."""
    def u32(o):
        return struct.unpack_from("<I", data, o)[0]

    for o in range(8, u32(4) - 12, 12):
        at = u32(o)
        if data[at:data.find(b"\0", at)] == ENTRY.encode():
            at = u32(u32(o + 8) + 0x8C) + EVENT
            places = [at + 4 + 8 * i for i in range(3)]
            if data[at - EVENT:at - EVENT + 4] != b"rpn!" or tuple(struct.unpack_from("<f", data, p)[0] for p in places) != PLAY_FILM:
                break
            out = bytearray(data)
            for p, v in zip(places, OPEN_LANGUAGES):
                struct.pack_into("<f", out, p, v)
            return bytes(out)
    raise ScreenError("the main menu is not the expected one")


def extend(data):
    """The resource with buttons for eight languages."""
    starts, at = [], 0
    for tag in (b"HDR\0", b"BOD\0", b"DAT\0", b"REP\0"):
        if data[at:at + 4] != tag:
            raise ScreenError("unknown format of the menu screens")
        starts.append(at)
        at += struct.unpack_from("<I", data, at + 4)[0] + (8 if at else 0)
    dat, rep = starts[2:]
    if at != len(data):
        raise ScreenError("unknown format of the menu screens")
    out = bytearray(data[:rep])
    places = list(struct.unpack_from(f"<{(at - rep - 8) // 4}I", data, rep + 8))
    known = set(places)

    def u32(o):
        return struct.unpack_from("<I", out, o)[0]

    def put(o, v):
        struct.pack_into("<I", out, o, v)

    def append(raw):  # matrices need 16
        out.extend(b"X" * (-len(out) % 16))
        out.extend(raw)
        return len(out) - len(raw)

    def copy(o, size):  # together with its places in REP
        new = append(out[o:o + size])
        places.extend(new + i for i in range(0, size, 4) if o + i in known)
        return new

    def name(o):
        return bytes(out[o:out.find(b"\0", o)]).decode("latin1")

    records = {}
    for o in range(8, u32(4) - 12, 12):  # the last one is only filling
        records.setdefault(name(u32(o)), o)
    nine = [records[SPARE] + 12 * i for i in range(9)]
    page = u32(nine[0] + 8)

    def top(o):
        while o and o != page:
            o = u32(o)
        return o

    if any(top(u32(o + 8)) != page for o in nine) or top(u32(nine[8] + 12 + 8)) == page:
        raise ScreenError("the window for the new buttons is not the expected one")
    parts = [records[n] for n in ("Lang5", "Lang5Text", "Lang5Text1")]
    screen, fifth = u32(records[SCREEN] + 8), [u32(p + 8) for p in parts]
    action, listing = u32(fifth[0] + 4), u32(screen + 4)
    children = [u32(listing + 4 + 4 * i) for i in range(u32(listing))]
    if u32(action) != 2 or struct.unpack_from("<f", out, action + NUMBER)[0] != 4 or children[-1] != fifth[0]:
        raise ScreenError("the language screen is not the expected one")
    for k in range(ORIGINAL, COUNT):
        button, act = copy(fifth[0], BUTTON), copy(action, ACTION)
        new = [button] + [copy(o, TEXT) for o in fifth[1:]]
        for o in new[1:]:
            put(o, button)
            y, = struct.unpack_from("<f", out, o + 0x44)
            struct.pack_into("<f", out, o + 0x44, y + STEP * (k - 4))
        put(act + 4, new[1])
        put(act + 8, new[2])
        struct.pack_into("<f", out, act + NUMBER, k)
        put(button + 4, act)
        put(button + 0x8C, act + 12)
        for i, tail in enumerate(("", "Text", "Text1")):
            at = nine[3 * (k - ORIGINAL) + i]
            put(at, append(f"Lang{k + 1}{tail}\0".encode()))
            put(at + 4, u32(parts[i] + 4))
            put(at + 8, new[i])
        children.append(button)
    listing = append(struct.pack(f"<{len(children) + 1}I", len(children), *children))
    places.extend(listing + 4 + 4 * i for i in range(len(children)))
    put(screen + 4, listing)
    put(dat + 4, len(out) - dat - 8)
    return bytes(out) + b"REP\0" + struct.pack(f"<{len(places) + 1}I", 4 * len(places), *places)
