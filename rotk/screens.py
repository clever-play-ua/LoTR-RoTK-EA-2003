"""Changes on the menu and battle screens: size, colour and place of texts and pictures.

The screens are one resource, see langscreen.py; every level has its own, with the battle screen "game".  An
element has +40h x and +44h y (parts of the screen, from its parent), +78h red, green, blue and +84h opacity
(0.5 is full).  A text ("Text" or "SequenceText") has +9Ch size, a picture ("Image") +10h width and +24h height of
the whole texture.  localization/menu/screens.json lists the changes of the menu, hud.json those of the battle.
"""
import re
import struct

PLACES = {"x": 0x40, "y": 0x44, "opacity": 0x84, "size": 0x9C, "width": 0x10, "height": 0x24}
COLOR = 0x78


class LookError(Exception):
    pass


def apply(data, changes):
    """changes: [{"elements": names, "if": {field: old value}, "set": {field: value, "color": "#RRGGBB"}}]
    A name is that of a text, or parent/name of a text or picture."""
    out = bytearray(data)

    def name(o):
        return data[o:data.find(b"\0", o)].decode("latin1")

    records = [struct.unpack_from("<3I", data, at) for at in range(8, struct.unpack_from("<I", data, 4)[0] - 12, 12)]
    names, elements = {body: name(element) for element, _, body in records}, []
    for element, kind, body in records:
        parent = names.get(struct.unpack_from("<I", data, body)[0], "")
        if name(kind) in ("Text", "SequenceText"):
            elements.append(((name(element), f"{parent}/{name(element)}"), body))
        elif name(kind) == "Image":
            elements.append(((f"{parent}/{name(element)}",), body))
    for change in changes:
        found = set()
        for own, body in elements:
            wanted = [n for n in own if n in change["elements"]]
            if wanted and all(abs(struct.unpack_from("<f", data, body + PLACES[k])[0] - v) < 0.001
                              for k, v in change.get("if", {}).items()):
                found.update(wanted)
                for field, value in change["set"].items():
                    if field == "color":
                        if not re.fullmatch("#[0-9A-Fa-f]{6}", value):
                            raise LookError(f"a colour looks like #C4D2E0, not {value}")
                        struct.pack_into("<3f", out, body + COLOR, *(v / 510 for v in bytes.fromhex(value[1:])))
                    else:
                        struct.pack_into("<f", out, body + PLACES[field], value)
        missing = set(change["elements"]) - found
        if missing:
            raise LookError(f"no such element on the screens: {', '.join(sorted(missing))}")
    return bytes(out)
