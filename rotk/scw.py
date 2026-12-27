"""Reader / writer for the .scw containers.

A file is a run of chunks: 4-byte tag (stored reversed), u32 length (header
included), body.  The game reads the file in 64 KB blocks and walks the chunks
of each block, so a chunk never crosses a block border; FILL skips to the next
block.  Resources are carried by SHOC and SONO chunks, whose sub-tag at +16 is

    SHDR  starts a resource: type at +24, id at +28, unpacked size at +32
    SDAT  raw data from +64
    Rdat  packed data: u32 unpacked size at +64, packed bytes from +68

Level files open with a STOC chunk, the table of the segments below, and end
with the audio stream area, which is not chunked and starts where the last
segment ends.  Offsets into that area are relative to its start.
"""
import struct
from dataclasses import dataclass, field

BLOCK = 0x10000
MAX_CHUNK = 0x2000
HEAD = 64  # SDAT / Rdat header size
# Fixed bytes the original packer left in every data chunk header.
_JUNK = bytes.fromhex("0000000080fc12000850400018b04a0004000000b0fd1200")
_JUNK2 = bytes.fromhex("0900000074fe1200a1334000b4fe1200")


class ScwError(Exception):
    pass


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def unpack_rdat(src, size):
    """Unpack one Rdat payload to exactly `size` bytes."""
    out = bytearray()
    p = 0
    while len(out) < size:
        c = src[p] << 8 | src[p + 1]
        p += 2
        k = (c >> 12) & 7
        if c & 0x8800 == 0x8800:
            if k == 0:  # literal run
                n = c & 0x7FF
                out += src[p:p + n]
                p += n
            else:  # one byte repeated
                n = (c & 0xFF) + 3
                out += bytes((out[-(((c >> 5) & 0x38) | k)],)) * n
            continue
        n = k
        if k == 7:
            n += src[p]
            p += 1
        n += 3
        s = len(out) - (c & 0xFFF)
        if s < 0:
            raise ScwError("Rdat: reference before the start of the data")
        if c & 0x8000:  # mirrored copy
            s += 2
            for i in range(n):
                out.append(out[s - i])
        elif s + n <= len(out):
            out += out[s:s + n]
        else:
            for i in range(n):
                out.append(out[s + i])
    if len(out) != size:
        raise ScwError(f"Rdat: got {len(out)} bytes, expected {size}")
    return bytes(out)


@dataclass
class Chunk:
    tag: bytes
    raw: bytes


@dataclass
class Resource:
    """One resource; `chunks` are its original data chunks until `data` is set."""
    wrap: bytes
    shdr: bytes
    chunks: list = field(default_factory=list)
    changed: bool = False
    _data: bytes = None

    @property
    def ext(self):
        return self.shdr[24:28][::-1].decode("latin1").strip("\0 ")

    @property
    def id(self):
        return u32(self.shdr, 28)

    @property
    def size(self):
        return u32(self.shdr, 32)

    @property
    def packed(self):
        return any(c.raw[16:20] == b"tadR" for c in self.chunks)

    @property
    def data(self):
        if self._data is None:
            parts = []
            for c in self.chunks:
                r = c.raw
                parts.append(unpack_rdat(r[68:], u32(r, 64)) if r[16:20] == b"tadR" else r[HEAD:])
            self._data = b"".join(parts)[:self.size]
        return self._data

    @data.setter
    def data(self, value):
        """Replace the contents; written back unpacked, which the game accepts everywhere."""
        value = bytes(value)
        if value == self.data:
            return
        self._data, self.changed = value, True
        self.shdr = self.shdr[:32] + struct.pack("<I", len(value)) + self.shdr[36:]
        padded = value + b"\0" * (-len(value) % 4)
        head = b"\0" * 8 + b"TADS" + _JUNK + self.shdr[24:28] + _JUNK2
        step = MAX_CHUNK - HEAD
        self.chunks = []
        for p in range(0, len(padded), step):
            part = padded[p:p + step]
            self.chunks.append(Chunk(self.wrap, self.wrap[::-1] + struct.pack("<I", HEAD + len(part)) + head + part))


def new_resource(like, id, data):
    """A resource of the same type as `like` with another id and contents."""
    shdr = like.shdr[:28] + struct.pack("<I", id) + like.shdr[32:]
    res = Resource(like.wrap, shdr, changed=True, _data=b"")
    res.data = data
    return res


@dataclass
class Segment:
    """`items` holds Chunk and Resource objects in file order; `raw` the original bytes."""
    name: str
    kind: int
    raw: memoryview
    items: list
    changed: bool = False  # set after adding or removing items

    @property
    def resources(self):
        return [i for i in self.items if isinstance(i, Resource)]


class Scw:
    def __init__(self, data):
        self.data = data = bytes(data)
        self.toc = None
        self.segments = []
        self.stream = memoryview(b"")
        if data[:4] == b"COTS":
            self.toc = data[:u32(data, 4)]
            end = 0
            for i in range(u32(data, 0x28)):
                name_at, start, size, kind = struct.unpack_from("<4I", data, 0x2C + 16 * i)
                name = data[name_at:data.index(b"\0", name_at)].decode("latin1")
                if start != (end or BLOCK) or size % BLOCK:
                    raise ScwError(f"unexpected segment layout at {name!r}")
                end = start + size
                self.segments.append(self._parse(name, kind, start, end))
            self.stream = memoryview(data)[end:]
        elif data[:4] in (b"LRTC", b"RVWS"):
            self.segments.append(self._parse("", 0, 0, len(data)))
        else:
            raise ScwError("not a .scw container")

    @classmethod
    def load(cls, path):
        with open(path, "rb") as f:
            return cls(f.read())

    @property
    def stream_base(self):
        return len(self.data) - len(self.stream)

    @property
    def resources(self):
        return [r for s in self.segments for r in s.resources]

    def find(self, ext):
        return [r for r in self.resources if r.ext == ext]

    def _parse(self, name, kind, start, end):
        d, p, items, current = self.data, start, [], {}
        while p + 4 <= end:
            tag = d[p:p + 4][::-1]
            if tag == b"FILL":
                p = (p // BLOCK + 1) * BLOCK
                continue
            size = u32(d, p + 4)
            if size < 8 or p % BLOCK + size > BLOCK:
                if not any(d[p:end]):
                    break
                raise ScwError(f"bad chunk {tag!r} at 0x{p:x}")
            raw = d[p:p + size]
            p += size
            if tag == b"PADD":
                continue
            if tag in (b"SHOC", b"SONO"):
                sub = raw[16:20]
                if sub == b"RDHS":
                    current[tag] = Resource(tag, raw)
                    items.append(current[tag])
                    continue
                if sub in (b"TADS", b"tadR"):
                    current[tag].chunks.append(Chunk(tag, raw))
                    continue
            items.append(Chunk(tag, raw))
        return Segment(name, kind, memoryview(d)[start:end], items)

    @staticmethod
    def _layout(seg):
        out = bytearray()

        def put(raw, align):
            pad = -len(out) % 64 if align else 0
            if 0 < pad < 8:
                pad += 64
            if len(out) % BLOCK + pad + len(raw) > BLOCK:
                fill()
                pad = 0
            if pad:
                out.extend(b"DDAP" + struct.pack("<I", pad) + b"\0" * (pad - 8))
            out.extend(raw)

        def fill():
            # with 4 bytes left only the tag itself fits, as in the original files
            room = -len(out) % BLOCK
            out.extend((b"LLIF" + struct.pack("<I", room)).ljust(room, b"\0")[:room])

        for item in seg.items:
            if isinstance(item, Resource):
                put(item.shdr, item.wrap == b"SONO")
                for c in item.chunks:
                    put(c.raw, item.wrap == b"SONO")
            else:
                put(item.raw, False)
        fill()
        return bytes(out)

    def build(self, relayout=False):
        """Serialise; segments without changes keep their original bytes."""
        bodies = []
        for s in self.segments:
            dirty = relayout or s.changed or any(r.changed for r in s.resources)
            bodies.append(self._layout(s) if dirty else bytes(s.raw))
        if self.toc is None:
            return bodies[0]
        head = bytearray(self.data[:BLOCK])
        pos = BLOCK
        for i, body in enumerate(bodies):
            struct.pack_into("<II", head, 0x2C + 16 * i + 4, pos, len(body))
            pos += len(body)
        return b"".join([bytes(head), *bodies, bytes(self.stream)])
