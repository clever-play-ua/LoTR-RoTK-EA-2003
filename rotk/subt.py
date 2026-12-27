"""subT / subF resources: localized strings.

u32 block count, then one block per language:

    u32 entries, u32 blob size, char tag[4], 12 zero bytes, u32 01020304h, u32 10203040h
    entries x (u32 key, u32 offset of the text in the blob), blob

GlobScen keys are names stored in the blob (the u32 is their offset) and must be
in strcmp order, because the game does a binary search.  Level files use numeric
ids: 02ppiiss voice line (program, index, sub-line), 200000nn film subtitles,
300000nn other subtitles.
"""
import struct
from dataclasses import dataclass, field

_MAGIC = struct.pack("<II", 0x01020304, 0x10203040)


@dataclass
class Block:
    tag: str
    texts: dict = field(default_factory=dict)  # bytes name or int id -> bytes


def is_text(data):
    """False for the audio:/text: language list, which is also stored as subT."""
    return len(data) > 36 and data[28:36] == _MAGIC


def parse(data):
    blocks, p = [], 4
    for _ in range(struct.unpack_from("<I", data)[0]):
        count, size = struct.unpack_from("<II", data, p)
        table = [struct.unpack_from("<II", data, p + 32 + 8 * i) for i in range(count)]
        start = p + 32 + 8 * count
        named = all(k < len(data) for k, _ in table)  # ids are much larger

        def text(o):  # the last block of the Russian files is longer than its blob size
            end = data.find(b"\0", start + o)
            return data[start + o:end if end >= 0 else len(data)]

        tag = data[p + 8:p + 12].rstrip(b"\0").decode("ascii")
        blocks.append(Block(tag, {text(k) if named else k: text(v) for k, v in table}))
        p += 32 + 8 * count + size
    return blocks


def build(blocks):
    out = bytearray(struct.pack("<I", len(blocks)))
    for b in blocks:
        blob, table = bytearray(), []
        for key in sorted(b.texts):
            if isinstance(key, bytes):
                table.append((len(blob), len(blob) + len(key) + 1))
                blob += key + b"\0"
            else:
                table.append((key, len(blob)))
            blob += b.texts[key] + b"\0"
        blob += b"\0" * (-len(blob) % 4)
        out += struct.pack("<II4s12x", len(table), len(blob), b.tag.encode("ascii")) + _MAGIC
        for row in table:
            out += struct.pack("<II", *row)
        out += blob
    return bytes(out)
