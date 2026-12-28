"""Find a compiler's library code in an EXE that has no linker map, by the code itself.

Each object module of the libraries (omf_obj.py) is a pattern: its CODE segment's bytes, with the bytes the linker
patches (fixups) masked. The linker copies a module's code segment into the EXE whole, so a module is placed where
its masked bytes match the EXE's load image exactly:
  1. every module is searched for (an anchor of its longest unmasked run, then the full masked compare);
  2. modules found once with at least UNIQUE_MIN unmasked bytes, largest first, are placed; a match overlapping a
     placed one is dropped;
  3. a module found several times (short routines) is placed where it touches a placed module (within the linker's
     alignment padding), if exactly one of its matches does, again largest first; repeated until nothing changes.
Each public of a placed module (static ones too) then has its file offset.
"""

from __future__ import annotations

import bisect
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

from library_names import omf_obj

MIN_FIXED = 1          # a pattern needs this many unmasked bytes to be searched for at all
UNIQUE_MIN = 24        # ... and this many to be placed on a single match alone; shorter ones only next to placed code
                       # (a short stub, push-args-and-call, also occurs in game code: MATHM's atof matched SimTex's
                       # EMS_Cache_LBX_File_Optional)
ADJACENT_MIN = 8       # a pattern with fixups and fewer fixed bytes than this is placed only between placed code on
                       # both sides, not next to it on one (READU, jmp with a 2-byte fixup, matched a jump table
                       # just before MoO1 ORION's overlay manager); one with no fixups (OVRHP's lone retf) is exact
PAD = 16               # the most alignment padding the linker puts between two modules' code


@dataclass
class Placed:
    """A module's code segment found in the EXE."""
    module: omf_obj.ObjModule
    seg: int
    start: int          # file offset
    length: int
    how: str            # unique / adjacent
    twins: list = None  # (module, segment index) of modules with exactly the same code

    def __post_init__(self):
        if self.twins is None:
            self.twins = []

    @property
    def end(self) -> int:
        return self.start + self.length


@dataclass
class Hit:
    """One public of a placed module."""
    file_offset: int
    name: str
    local: bool
    module: str
    library: str
    how: str


def load_image(exe: bytes) -> Tuple[int, int]:
    """(start, end) file offsets of an MZ EXE's load image."""
    pages = int.from_bytes(exe[4:6], "little")
    last = int.from_bytes(exe[2:4], "little")
    size = pages * 512 - (512 - last if last else 0)
    return int.from_bytes(exe[8:10], "little") * 16, min(size, len(exe))


def _anchor(data: bytes, mask: bytes) -> Tuple[int, int]:
    """(offset, length) of the longest run of unmasked bytes."""
    best, run_start, best_at = 0, None, 0
    for i, m in enumerate(bytes(mask) + b"\x01"):
        if not m and run_start is None:
            run_start = i
        elif m and run_start is not None:
            if i - run_start > best:
                best, best_at = i - run_start, run_start
            run_start = None
    return best_at, best


def find_all(exe: bytes, lo: int, hi: int, data: bytes, mask: bytes) -> List[int]:
    """Every file offset in [lo, hi) where the masked pattern matches."""
    at, n = _anchor(data, mask)
    if n == 0:
        return []
    key = bytes(data[at:at + n])
    fixed = [i for i, m in enumerate(mask) if not m]
    out, i = [], exe.find(key, lo + at, hi)
    while i != -1:
        start = i - at
        if start + len(data) <= hi and all(exe[start + k] == data[k] for k in fixed):
            out.append(start)
        i = exe.find(key, i + 1, hi)
    return out


def match(exe: bytes, modules: Sequence[omf_obj.ObjModule], lo: int = None, hi: int = None,
          unique_min: int = UNIQUE_MIN) -> List[Placed]:
    """Place the modules' code segments in the EXE (see the module doc)."""
    if lo is None:
        lo, hi = load_image(exe)
    cands: List[Tuple[omf_obj.ObjModule, int, omf_obj.Segment, List[int]]] = []
    for m in modules:
        for si, s in m.code_segments():
            if len(s.mask) - sum(s.mask) < MIN_FIXED:
                continue
            found = find_all(exe, lo, hi, bytes(s.data), bytes(s.mask))
            if found:
                cands.append((m, si, s, found))
    placed: List[Placed] = []
    starts: List[int] = []

    def free(a: int, b: int) -> bool:
        k = bisect.bisect_right(starts, a)
        if k and placed_by_start[starts[k - 1]].end > a:
            return False
        return not (k < len(starts) and starts[k] < b)

    def put(m, si, s, at, how):
        p = Placed(m, si, at, len(s.data), how)
        bisect.insort(starts, at)
        placed_by_start[at] = p
        placed.append(p)

    placed_by_start: Dict[int, Placed] = {}
    done = set()
    for m, si, s, found in sorted(cands, key=lambda c: -(len(c[2].mask) - sum(c[2].mask))):
        if len(s.mask) - sum(s.mask) >= unique_min and len(found) == 1 and free(found[0], found[0] + len(s.data)):
            put(m, si, s, found[0], "unique")
            done.add((id(m), si))
    # largest first here too: a 2-byte exact pattern (MS C's _disable, cli/retf) must not take the tail of an
    # 11-byte one (__aFlshl ends in loop/retf) before the longer one is tried next to the same placed code
    by_size = sorted(cands, key=lambda c: -(len(c[2].mask) - sum(c[2].mask)))
    changed = True
    while changed:
        changed = False
        for m, si, s, found in by_size:
            if (id(m), si) in done:
                continue
            # short and partly fixups (READU: jmp ????): any such instruction would do, so it needs both neighbours
            short = len(s.mask) - sum(s.mask) < ADJACENT_MIN and sum(s.mask) > 0
            ok = []
            for at in found:
                if not free(at, at + len(s.data)):
                    continue
                k = bisect.bisect_right(starts, at)
                before = placed_by_start[starts[k - 1]] if k else None
                after = placed_by_start[starts[k]] if k < len(starts) else None
                near_before = bool(before) and 0 <= at - before.end < PAD
                near_after = bool(after) and 0 <= after.start - (at + len(s.data)) < PAD
                if (near_before and near_after) if short else (near_before or near_after):
                    ok.append(at)
            if len(ok) == 1:
                put(m, si, s, ok[0], "adjacent")
                done.add((id(m), si))
                changed = True
    # a module whose code is byte for byte another placed module's (CM.LIB's REMOVE and UNLINK) cannot be told
    # apart from it: it is listed at the same place as a twin, and its publics are aliases there
    for m, si, s, found in cands:
        if (id(m), si) in done:
            continue
        for at in found:
            p = placed_by_start.get(at)
            seg = p.module.segments[p.seg] if p else None
            if p and seg.data == s.data and seg.mask == s.mask:
                p.twins.append((m, si))
                done.add((id(m), si))
                break
    return sorted(placed, key=lambda p: p.start)


def hits(placed: Sequence[Placed]) -> List[Hit]:
    """The publics of the placed modules (and of their twins, how "twin"), by file offset."""
    out = []
    for p in placed:
        for mod, si, how in [(p.module, p.seg, p.how)] + [(m, s, "twin") for m, s in p.twins]:
            for name, seg, off, local in mod.publics:
                if seg == si:
                    out.append(Hit(p.start + off, name, local, mod.name, mod.library, how))
    return sorted(out, key=lambda h: (h.file_offset, h.how == "twin", h.name))


def modules(paths: Sequence[Path]) -> List[omf_obj.ObjModule]:
    """Every module of the given libraries and object files."""
    out = []
    for p in paths:
        out += omf_obj.read_modules(Path(p))
    return out
