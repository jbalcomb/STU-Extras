"""Where IDA's addresses are in the EXE file, and what a function's code is there, for Borland C++ 3.1 MZ EXEs
with VROOMM overlays (MAGIC.EXE, WIZARDS.EXE).

IDA's bytes are not the file's: IDA applies the relocations (the MZ table for the load image, each overlay's own
fixup list for overlay code) with its own load base and segment paragraphs, and it rewrites every overlay stub entry
(file: INT 3Fh, dw offset, db 0) as a far jump to its own paragraph for the overlay. So comparing two releases'
databases flags code that is identical in the files: a dropped relocation, or a stub whose overlay IDA placed
elsewhere. This module reads the files instead.

Layout (checked on MoM 1.31 and 1.60.00 WIZARDS.EXE):
  - load image: file offset = header size + (linear - 0x10000); IDA loads it at paragraph 0x1000;
  - stub segment stubNNN (in the load image) starts with a 0x20-byte header: CD 3F, dw, dd fileoff, dw codesize,
    dw relsize, dw nentries, ...;
  - overlay ovrNNN: its code is at file offset (end of load image) + 0x10 (the 'FBOV' header) + fileoff, codesize
    bytes, followed by relsize bytes of fixups: word offsets inside the overlay code.
Powered by Claude."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, FrozenSet, List, Optional, Sequence, Tuple

from release_name_sync.plan import Segment

LOAD_BASE = 0x10000
FBOV_HEADER = 0x10
STUB_HEADER = 0x20


class ExeLayout:
    """One EXE file with IDA's segment table for it. Powered by Claude."""

    def __init__(self, exe: Path, segments: Sequence[Segment]):
        self.path = Path(exe)
        self.data = self.path.read_bytes()
        b = self.data
        self.header = int.from_bytes(b[8:10], "little") * 16
        pages, last = int.from_bytes(b[4:6], "little"), int.from_bytes(b[2:4], "little")
        self.image_end = (pages - 1) * 512 + (last or 512)            # file offset where the load image ends
        count, table = int.from_bytes(b[6:8], "little"), int.from_bytes(b[0x18:0x1A], "little")
        self.relocs = set()                                           # load-image offsets of relocated words
        for i in range(count):
            off = int.from_bytes(b[table + 4 * i:table + 4 * i + 2], "little")
            seg = int.from_bytes(b[table + 4 * i + 2:table + 4 * i + 4], "little")
            self.relocs.add(seg * 16 + off)
        self.segments = sorted(segments, key=lambda s: s.start)
        self.overlays: Dict[str, Tuple[int, int, FrozenSet[int]]] = {}   # ovr name -> (file base, size, fixups)
        by_name = {s.name: s for s in self.segments}
        for s in self.segments:
            if not s.name.startswith("stub"):
                continue
            ovr = by_name.get("ovr" + s.name[4:])
            if ovr is None:
                continue
            h = b[self.image_offset(s.start):][:STUB_HEADER]
            fileoff = int.from_bytes(h[4:8], "little")
            size, relsize = int.from_bytes(h[8:10], "little"), int.from_bytes(h[10:12], "little")
            base = self.image_end + FBOV_HEADER + fileoff
            fix = frozenset(int.from_bytes(b[base + size + 2 * i:base + size + 2 * i + 2], "little")
                            for i in range(relsize // 2))
            self.overlays[ovr.name] = (base, size, fix)

    def image_offset(self, ea: int) -> int:
        """File offset of a load-image address. Powered by Claude."""
        return self.header + ea - LOAD_BASE

    def segment(self, ea: int) -> Optional[Segment]:
        """IDA segment holding ea. Powered by Claude."""
        for s in self.segments:
            if s.start <= ea < s.end:
                return s
        return None

    def file_offset(self, ea: int) -> Optional[int]:
        """File offset of IDA address ea, or None. Powered by Claude."""
        s = self.segment(ea)
        if s is None:
            return None
        if s.name in self.overlays:
            base, size, _ = self.overlays[s.name]
            return base + ea - s.start if ea - s.start < size else None
        off = self.image_offset(ea)
        return off if off < self.image_end else None

    def overlay_file_base(self, name: str) -> Optional[int]:
        """File offset where overlay `name`'s code starts. Powered by Claude."""
        o = self.overlays.get(name)
        return o[0] if o else None

    def code(self, ranges: Sequence[Tuple[int, int]]) -> Optional[bytes]:
        """File bytes of IDA ranges [(start, end)], or None when one cannot be placed. Powered by Claude."""
        out = bytearray()
        for a, e in ranges:
            fa, fe = self.file_offset(a), self.file_offset(e - 1)
            if fa is None or fe is None or fe - fa != e - 1 - a:
                return None
            out += self.data[fa:fe + 1]
        return bytes(out)

    def relocations(self, ranges: Sequence[Tuple[int, int]]) -> FrozenSet[int]:
        """Positions (in the concatenated range bytes) of the relocated words' first bytes. Powered by Claude."""
        out, pos = set(), 0
        for a, e in ranges:
            s = self.segment(a)
            if s is not None and s.name in self.overlays:
                fix = self.overlays[s.name][2]
                out |= {pos + f - (a - s.start) for f in fix if a - s.start <= f < e - s.start}
            else:
                lo = a - LOAD_BASE
                out |= {pos + r - lo for r in self.relocs if lo <= r < lo + (e - a)}
            pos += e - a
        return frozenset(out)


def compare(old: ExeLayout, old_ranges: Sequence[Tuple[int, int]], new: ExeLayout,
            new_ranges: Sequence[Tuple[int, int]]) -> Optional[str]:
    """None when the file bytes and the relocated positions are the same; "code" when the file bytes differ;
    "relocations" when only the relocations differ (same file bytes, but the loaded code differs: a word that was
    relocated is not, or the other way round). Powered by Claude."""
    a, b = old.code(old_ranges), new.code(new_ranges)
    if a is None or b is None or a != b:
        return "code"
    if old.relocations(old_ranges) != new.relocations(new_ranges):
        return "relocations"
    return None
