"""Sudeki .baf archive reader and writer.

Layout, as read by SUDEKI.exe (reader at VA 0x5bde70):

* Data blocks, each starting on a 0x800 boundary, zero padded.
* Index of 256 hash buckets in bucket order. Each bucket is ``u32 count``
  followed by ``count`` records of ``(u32 offset, u32 size, u32 hash)``.
  The bucket is ``hash & 0xff``; records are sorted by hash because the
  engine binary-searches them.
* 12-byte header at ``filesize - 0x80c``: ``'baf' + u8 version``,
  ``u32 index_size``, ``u32 entry_count``. The index ends at this header.
* Three u32 values follow (aligned end of data, a flag, an unverified value),
  then filler up to the end. The engine does not read them; the writer keeps
  the original values and filler byte.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field

ALIGN = 0x800
TAIL = 0x80C


def name_hash(name: str) -> int:
    """Hash of an entry name (version 2-4 archives, VA 0x43a4a0)."""
    h = 0
    for i, c in enumerate(name.upper().encode("latin-1")):
        h = (h * c if i & 1 else h + c) & 0xFFFFFFFF
    return h


@dataclass
class Entry:
    hash: int
    data: bytes


@dataclass
class Baf:
    version: int
    entries: list[Entry]  # in on-disk data order
    flag: int = 1
    check: int = 0
    filler: int = 0x69
    _index: dict[int, int] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        self._reindex()

    def _reindex(self) -> None:
        self._index = {e.hash: i for i, e in enumerate(self.entries)}
        if len(self._index) != len(self.entries):
            raise ValueError("duplicate hash in archive")

    def get(self, key: str | int) -> bytes:
        h = key if isinstance(key, int) else name_hash(key)
        return self.entries[self._index[h]].data

    def has(self, key: str | int) -> bool:
        h = key if isinstance(key, int) else name_hash(key)
        return h in self._index

    def put(self, key: str | int, data: bytes) -> None:
        """Replace an entry in place, or append a new one."""
        h = key if isinstance(key, int) else name_hash(key)
        if h in self._index:
            self.entries[self._index[h]].data = bytes(data)
        else:
            self.entries.append(Entry(h, bytes(data)))
            self._reindex()

    @classmethod
    def parse(cls, buf: bytes) -> "Baf":
        f = len(buf) - TAIL
        magic, isz, count = struct.unpack_from("<4sII", buf, f)
        if magic[:3] != b"baf":
            raise ValueError("not a baf archive")
        _end, flag, check = struct.unpack_from("<III", buf, f + 12)
        filler = buf[-1]
        o = f - isz
        recs = []
        for _bucket in range(256):
            (n,) = struct.unpack_from("<I", buf, o)
            o += 4
            for _ in range(n):
                recs.append(struct.unpack_from("<III", buf, o))
                o += 12
        if o != f or len(recs) != count:
            raise ValueError("index size mismatch")
        recs.sort(key=lambda r: r[0])
        entries = [Entry(h, bytes(buf[off:off + size])) for off, size, h in recs]
        return cls(magic[3], entries, flag, check, filler)

    def build(self) -> bytes:
        out = bytearray()
        recs = []
        for e in self.entries:
            off = len(out)
            out += e.data
            out += b"\0" * (-len(out) % ALIGN)
            recs.append((off, len(e.data), e.hash))
        buckets: list[list[tuple[int, int, int]]] = [[] for _ in range(256)]
        for r in recs:
            buckets[r[2] & 0xFF].append(r)
        index = bytearray()
        for b in buckets:
            b.sort(key=lambda r: r[2])
            index += struct.pack("<I", len(b))
            for r in b:
                index += struct.pack("<III", *r)
        # the header ends on an aligned boundary; the original packer
        # leaves one more spare block before it
        end = len(out) + len(index) + 12
        end += -end % ALIGN + ALIGN
        out += b"\0" * (end - 12 - len(index) - len(out))
        out += index
        out += struct.pack("<4sII", b"baf" + bytes([self.version]), len(index), len(recs))
        out += struct.pack("<III", end, self.flag, self.check)
        out += bytes([self.filler]) * (end + ALIGN - len(out))
        return bytes(out)
