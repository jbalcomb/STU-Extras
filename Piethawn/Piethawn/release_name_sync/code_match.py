"""Match 1.31's functions to an earlier release's by code (group 2: 1.00, 1.01, 1.10, 1.20, 1.30, where code moved).

Each function's code is read from the EXE file (exe_layout.ExeLayout), disassembled as 16-bit x86 (capstone), and
turned into two signatures:
  loose  - opcodes and registers only: every immediate, displacement, branch / call target, far pointer and relocated
           word is masked. Used to match.
  strict - only what moves with the code is masked: relocated words, near call / jump targets (E8 / E9), far pointers
           (9A / EA), absolute memory addresses ([disp16] with no register). Stack offsets, short branches and
           immediates are kept. Used for the status.

Matching (1.31 functions R, release functions T, both in address order):
  1. unique: a loose signature (at least MIN_UNIQUE bytes) that occurs once in R and once in T pairs them, wherever
     they are;
  2. in order: the unique pairs whose order agrees on both sides (longest increasing run) cut R and T into gaps; in
     each gap the same is done with signatures unique inside the gap, and what is left is aligned in order by
     similarity of the loose signatures (>= MIN_SIMILARITY);
  3. overlay stub entries (stubNNN, INT 3Fh) are matched by their target: the release stub entry that jumps to where
     the 1.31 entry's target function went.
Status of a matched pair: "same" (strict signatures equal), "operands-differ" (loose equal: same instructions, other
constants), "changed" (similar code; with the similarity).
"""

from __future__ import annotations

import bisect
import difflib
from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from release_name_sync.exe_layout import ExeLayout
from release_name_sync.plan import Function, Segment, code

MIN_UNIQUE = 8          # bytes of loose signature for a match anywhere in the program
MIN_SIMILARITY = 0.6    # in-order match of code that changed
MAX_DP_CELLS = 250_000  # larger gaps are not aligned by similarity
MASK = 0x100            # a masked byte (signatures are tuples of ints, so a mask never equals a real byte)


@dataclass
class Sig:
    """One function's signatures and where its code came from."""
    loose: Tuple[int, ...]
    strict: Tuple[int, ...]
    stub_target: Optional[Tuple[str, int]] = None   # (ovrNNN, offset) for an overlay stub entry


def _disassembler():
    """capstone, 16-bit, with operand details."""
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_16)
    md.detail = True
    return md


_MD = None
_CALLS: Dict[tuple, List[int]] = {}


def signatures(data: bytes, relocated: Sequence[int]) -> Sig:
    """Loose and strict signatures of code bytes; relocated: positions of relocated words."""
    global _MD
    if _MD is None:
        _MD = _disassembler()
    loose, strict = list(data), list(data)
    pos = 0
    for insn in _MD.disasm(data, 0):
        a, n = insn.address, insn.size
        op = data[a]
        opcode_at = a
        while data[opcode_at] in (0x26, 0x2E, 0x36, 0x3E, 0xF2, 0xF3, 0xF0) and opcode_at < a + n - 1:
            opcode_at += 1                                       # prefixes
        op = data[opcode_at]
        ds = insn.disp_offset
        imm, imm_size = insn.imm_offset, insn.imm_size
        if imm:
            for k in range(a + imm, min(a + n, a + imm + max(imm_size, 1))):
                loose[k] = MASK
        if op in (0x9A, 0xEA):                                    # far pointer
            for k in range(opcode_at + 1, a + n):
                loose[k] = strict[k] = MASK
        elif op in (0xE8, 0xE9):                                  # near call / jump: target moves with the code
            for k in range(opcode_at + 1, a + n):
                loose[k] = strict[k] = MASK
        elif op in (0xEB,) or 0x70 <= op <= 0x7F or op in (0xE0, 0xE1, 0xE2, 0xE3):
            loose[a + n - 1] = MASK                               # short branch
        if ds:
            dsize = insn.disp_size or 0
            absolute = _absolute(data, opcode_at, a + n)
            for k in range(a + ds, min(a + n, a + ds + dsize)):
                loose[k] = MASK
                if absolute:
                    strict[k] = MASK
        pos = a + n
    for r in relocated:
        for k in (r, r + 1):
            if 0 <= k < len(data):
                loose[k] = strict[k] = MASK
    # bytes capstone could not decode (data in code) stay as they are
    return Sig(tuple(loose), tuple(strict))


def _absolute(data: bytes, opcode_at: int, end: int) -> bool:
    """The instruction's memory operand is [disp16] (no base or index register): a global's address, or the moffs
    forms A0-A3."""
    op = data[opcode_at]
    if 0xA0 <= op <= 0xA3:
        return True
    k = opcode_at + 1
    if op == 0x0F:
        k += 1
    if k >= end:
        return False
    modrm = data[k]
    return (modrm >> 6) == 0 and (modrm & 7) == 6


def function_ranges(f: Function) -> List[Tuple[int, int]]:
    """Chunk ranges of a function."""
    return [(a, b) for a, b, _ in f.chunks]


def sig_of(f: Function, layout: ExeLayout) -> Sig:
    """Signatures from the EXE file; IDA's bytes when the file cannot be placed (then no relocation masks).
    An overlay stub entry gets its target."""
    ranges = function_ranges(f)
    data = layout.code(ranges)
    if data is None:
        return signatures(code(f), ())
    s = signatures(data, sorted(layout.relocations(ranges)))
    seg = layout.segment(f.start)
    if seg is not None and seg.name.startswith("stub") and len(data) >= 5 and data[0] == 0xCD and data[1] == 0x3F:
        s.stub_target = ("ovr" + seg.name[4:], int.from_bytes(data[2:4], "little"))
    return s


def _lis(pairs: Sequence[Tuple[int, int]]) -> List[Tuple[int, int]]:
    """Longest run of (i, j) pairs, sorted by i, whose j increase too."""
    pairs = sorted(pairs)
    tails, tail_idx, prev = [], [], [-1] * len(pairs)
    for k, (_, j) in enumerate(pairs):
        p = bisect.bisect_left(tails, j)
        if p == len(tails):
            tails.append(j)
            tail_idx.append(k)
        else:
            tails[p] = j
            tail_idx[p] = k
        prev[k] = tail_idx[p - 1] if p else -1
    out, k = [], tail_idx[-1] if tail_idx else -1
    while k >= 0:
        out.append(pairs[k])
        k = prev[k]
    return out[::-1]


def _unique_pairs(ri: Sequence[int], tj: Sequence[int], rs: Sequence[Sig], ts: Sequence[Sig],
                  min_len: int) -> List[Tuple[int, int]]:
    """(i, j) whose loose signatures are equal and occur once among ri and once among tj."""
    a: Dict[tuple, List[int]] = {}
    b: Dict[tuple, List[int]] = {}
    for i in ri:
        if len(rs[i].loose) >= min_len:
            a.setdefault(rs[i].loose, []).append(i)
    for j in tj:
        if len(ts[j].loose) >= min_len:
            b.setdefault(ts[j].loose, []).append(j)
    return [(v[0], b[k][0]) for k, v in a.items() if len(v) == 1 and len(b.get(k, ())) == 1]


def _similar(x: Sig, y: Sig) -> float:
    """Similarity of loose signatures (0 when clearly apart)."""
    lx, ly = len(x.loose), len(y.loose)
    if not lx or not ly or min(lx, ly) < MIN_SIMILARITY * max(lx, ly) * 0.5:
        return 0.0
    sm = difflib.SequenceMatcher(None, x.loose, y.loose, autojunk=False)
    if sm.real_quick_ratio() < MIN_SIMILARITY or sm.quick_ratio() < MIN_SIMILARITY:
        return 0.0
    return sm.ratio()


def _align(ri: Sequence[int], tj: Sequence[int], rs: Sequence[Sig], ts: Sequence[Sig]) -> List[Tuple[int, int, float]]:
    """In-order alignment maximising total similarity (pairs >= MIN_SIMILARITY)."""
    n, m = len(ri), len(tj)
    if not n or not m or n * m > MAX_DP_CELLS:
        return []
    sim = {}
    for x in range(n):
        for y in range(m):
            r = _similar(rs[ri[x]], ts[tj[y]])
            if r >= MIN_SIMILARITY:
                sim[x, y] = r
    if not sim:
        return []
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    take = [[0] * (m + 1) for _ in range(n + 1)]
    for x in range(n - 1, -1, -1):
        for y in range(m - 1, -1, -1):
            best[x][y], take[x][y] = ((best[x + 1][y], 0) if best[x + 1][y] >= best[x][y + 1] else (best[x][y + 1], 1))
            s = sim.get((x, y))
            if s is not None and s + best[x + 1][y + 1] > best[x][y]:
                best[x][y], take[x][y] = s + best[x + 1][y + 1], 2
    out, x, y = [], 0, 0
    while x < n and y < m:
        t = take[x][y]
        if t == 2:
            out.append((ri[x], tj[y], sim[x, y]))
            x, y = x + 1, y + 1
        elif t == 0:
            x += 1
        else:
            y += 1
    return out


FOUND_SIMILARITY = 0.8   # a function found in a gap at its expected place, code not identical
FOUND_SHIFT = 16         # bytes either side of the expected place searched for the best fit
FOUND_SHIFT_WIDE = 96    # ... and for a place that opens with the function's own first three bytes


def _search_gaps(R, rs, T, ts, code_r, pairs, taken, ref_layout: ExeLayout, rel_layout: ExeLayout) -> None:
    """1.31 functions IDA did not create in the release (unreferenced code): look for their code in the release's
    file between the release functions their matched 1.31 neighbours went to (same segment on both sides). First near
    the expected places (the same distance from the previous neighbour, and from the next): a place that opens with
    1.31's first three bytes within FOUND_SHIFT_WIDE, else the best place within FOUND_SHIFT (for a function that
    opens with a frame, only an equal one); then anywhere in the gap. The loose signature must be equal, or near an
    expected place similar (>= FOUND_SIMILARITY), compared up to the gap's end, the next IDA function or the next
    frame opening. New release functions are appended to T.
    Functions with tails are not searched."""
    order = sorted(code_r, key=lambda i: R[i].start)
    t_starts = sorted(f.start for f in T)
    # equal code first, then similar: a similar fit must not take the place of an equal one that follows it (MoO1
    # beta ORION 01B41B: Mem_Zero equal, the routine before it 0.84 there)
    for exact_only, (k, i) in [(x, ki) for x in (True, False) for ki in enumerate(order)]:
        if i in pairs or len(R[i].chunks) != 1:
            continue
        rseg = ref_layout.segment(R[i].start)
        prev = next((order[q] for q in range(k - 1, -1, -1) if order[q] in pairs), None)
        nxt = next((order[q] for q in range(k + 1, len(order)) if order[q] in pairs), None)
        if prev is not None and ref_layout.segment(R[prev].start) != rseg:
            prev = None
        if nxt is not None and ref_layout.segment(R[nxt].start) != rseg:
            nxt = None
        if prev is None and nxt is None:
            continue
        tp = T[pairs[prev][0]] if prev is not None else None
        tn = T[pairs[nxt][0]] if nxt is not None else None
        tseg = rel_layout.segment((tp or tn).start)
        if tp is not None and tn is not None and (rel_layout.segment(tn.start) != tseg or tn.start <= tp.start):
            continue
        lo = tp.chunks[0][1] if tp is not None else tseg.start
        hi = tn.start if tn is not None else tseg.end
        size = R[i].end - R[i].start
        if hi - lo < max(min(size, 8), size * 3 // 4):            # a release function can be a quarter shorter
            continue                                              # (1.10's Cast_Spell_Of_Mastery: 441 of 503)
        expected = (tp.chunks[0][1] + R[i].start - R[prev].chunks[0][1]) if tp is not None else hi - (R[nxt].start - R[i].start)
        region = rel_layout.code([(lo, hi)])
        if region is None:
            continue
        want = rs[i].loose
        first = ref_layout.code([(R[i].start, R[i].start + 1)])

        def at(a):
            """Signatures of the release's bytes at a."""
            return signatures(region[a - lo:a - lo + size], sorted(rel_layout.relocations([(a, a + size)])))

        found = None
        # the expected place is only as good as the neighbour's size: a byte or two of change before it shifts the
        # function, and a shifted signature still scores above FOUND_SIMILARITY (MoM 1.00's Reset_Paragraph_
        # Exclusions one byte late, Play_Mastery_Start_Flic on a label mid-instruction). So it is reckoned from both
        # neighbours (a function 1.3 has between the previous neighbour and this one, and the release lacks, moves
        # the place reckoned from the previous one: MoO1 beta Pic_Add_Rect), and around each a place that opens as
        # the reference function does (its first three bytes) is taken within FOUND_SHIFT_WIDE, else the best place
        # within FOUND_SHIFT, the nearest of equals; the highest similarity wins
        places = [expected]
        if tp is not None and tn is not None:
            places.append(hi - (R[nxt].start - R[i].start))
        head3 = ref_layout.code([(R[i].start, R[i].start + 3)])
        best = None

        def extents(a):
            """How far the release's function at a can reach: 1.31's size, but not past the gap's end or the next
            function IDA has; for a framed function also up to the next frame opening, 55 8B EC (1.00's
            Near_Alloc_Reset is 8 bytes shorter than 1.3's, and 1.3's size would run into Near_Alloc, which follows
            it). Both are tried and the better score is kept, as a routine can hold 55 8B EC itself (DP_play_VOC_
            file's inline frame at +10)."""
            k = bisect.bisect_right(t_starts, a)
            n = min(size, hi - a, (t_starts[k] if k < len(t_starts) else hi) - a)
            out = [n]
            if head3 is not None and bytes(head3) == b"\x55\x8b\xec":
                nxt = bytes(region[a - lo + 3:a - lo + n]).find(b"\x55\x8b\xec")
                if nxt >= 0:
                    out.append(nxt + 3)
            return out

        def score(a, n=size):
            s = signatures(region[a - lo:a - lo + n], sorted(rel_layout.relocations([(a, a + n)]))) if n != size else at(a)
            return s, 1.0 if s.loose == want else difflib.SequenceMatcher(None, want, s.loose, autojunk=False).ratio()

        for e in dict.fromkeys(places):
            if head3 is not None and len(head3) == 3:
                for d in sorted(range(-FOUND_SHIFT_WIDE, FOUND_SHIFT_WIDE + 1), key=abs):
                    a = e + d
                    # the release's function may be a little shorter than 1.31's (1.00's Diplomacy_Choose_Other_
                    # Wizard, 3 bytes): a place that opens right is compared up to the gap's end
                    if not lo <= a <= hi - min(size, 8) or bytes(region[a - lo:a - lo + 3]) != bytes(head3):
                        continue
                    for n in extents(a):
                        s, r = score(a, n)
                        if r >= FOUND_SIMILARITY and (best is None or r > best[2]):
                            best = (a, s, r, n)
        # a reference function that opens with a frame (55 8B EC) is not taken at a place that does not, unless the
        # code there is equal (1.00's Remove_Item: 0.80 at a place inside another routine)
        framed = head3 is not None and bytes(head3) == b"\x55\x8b\xec"
        if best is None:
            for e in dict.fromkeys(places):
                for d in sorted(range(-FOUND_SHIFT, FOUND_SHIFT + 1), key=abs):
                    a = e + d
                    if not lo <= a <= hi - size:
                        continue
                    s, r = score(a)
                    if framed and r < 1.0:
                        continue
                    if best is None or r > best[2]:
                        best = (a, s, r, size)
                    if r == 1.0:
                        break
        if best is not None and best[2] >= FOUND_SIMILARITY:
            found = best
        if found is not None and found[2] < 1.0:                  # an equal place anywhere in the gap beats it
            found_near = found
            found = None
        else:
            found_near = None
        if found is None and size >= MIN_UNIQUE:                  # elsewhere in the gap: only when it is there once
            hits = []
            for a in range(lo, hi - size + 1):
                if first is not None and want[0] != MASK and region[a - lo] != first[0]:
                    continue
                s = at(a)
                if s.loose == want:
                    hits.append((a, s, 1.0, size))
                    if len(hits) > 1:
                        break
            if len(hits) == 1:
                found = hits[0]
        if found is None:
            found = found_near
        if found is None or (exact_only and found[2] < 1.0):
            continue
        a, s, r, n = found
        if any(f.start < a + n and a < f.end for j, f in enumerate(T) if j in taken):
            continue                                              # would overlap a matched function
        ida = bytearray(region[a - lo:a - lo + n])                # as IDA has them: relocated words + 0x1000
        for p in rel_layout.relocations([(a, a + n)]):
            if p + 1 < len(ida):
                ida[p:p + 2] = ((int.from_bytes(ida[p:p + 2], "little") + 0x1000) & 0xFFFF).to_bytes(2, "little")
        same = [j for j, f in enumerate(T) if f.start == a and j not in taken]
        if same:                                                  # IDA has a function there the pass left over
            pairs[i] = (same[0], "found-in-gap", r)
            taken.add(same[0])
            continue
        T.append(Function(a, a + n, f"sub_{a:X}", ((a, a + n, bytes(ida).hex().upper()),)))
        ts.append(s)
        pairs[i] = (len(T) - 1, "found-in-gap", r)
        taken.add(len(T) - 1)


def _follow_calls(R, rs, T, ts, pairs, taken, ref_layout: ExeLayout, rel_layout: ExeLayout) -> None:
    """A matched pair that makes the same number of calls: its k-th call in 1.31 and in the release go to the same
    function. An unmatched 1.31 callee whose every such call points at one release address is matched there, when
    the code there is alike (loose similarity >= MIN_SIMILARITY; IDA's function when it has one, else the 1.31 size
    from the file). Stub entries are left to the stub pass."""
    r_at = {f.start: i for i, f in enumerate(R)}
    t_at = {f.start: j for j, f in enumerate(T)}

    def through_stub(fns, sigs, layout):
        """stub entry start -> the overlay address it loads and jumps to."""
        seg_start = {s.name: s.start for s in layout.segments}
        return {f.start: seg_start[s.stub_target[0]] + s.stub_target[1] for f, s in zip(fns, sigs)
                if s.stub_target and s.stub_target[0] in seg_start}

    r_stub, t_stub = through_stub(R, rs, ref_layout), through_stub(T, ts, rel_layout)
    votes: Dict[int, set] = {}
    for i, (j, _, _) in list(pairs.items()):
        if rs[i].stub_target:
            continue
        cr = [r_stub.get(a, a) for a in call_targets(R[i], ref_layout)]
        ct = [t_stub.get(b, b) for b in call_targets(T[j], rel_layout)]
        if len(cr) != len(ct):
            continue
        for a, b in zip(cr, ct):
            k = r_at.get(a)
            if k is not None and k not in pairs and not rs[k].stub_target:
                votes.setdefault(k, set()).add(b)
    claimed = Counter(next(iter(v)) for v in votes.values() if len(v) == 1)
    for k, v in sorted(votes.items()):
        if len(v) != 1:
            continue
        b = next(iter(v))
        if claimed[b] != 1:
            continue
        j = t_at.get(b)
        if j is not None:
            if j in taken or ts[j].stub_target:
                continue
            r = _similar(rs[k], ts[j]) if rs[k].loose != ts[j].loose else 1.0
            if r < MIN_SIMILARITY:
                continue
        else:
            if len(R[k].chunks) != 1:
                continue
            size = R[k].end - R[k].start
            data = rel_layout.code([(b, b + size)])
            if data is None or any(f.start < b + size and b < f.end for jj, f in enumerate(T) if jj in taken):
                continue
            relocs = sorted(rel_layout.relocations([(b, b + size)]))
            s = signatures(data, relocs)
            r = 1.0 if s.loose == rs[k].loose else difflib.SequenceMatcher(None, rs[k].loose, s.loose,
                                                                            autojunk=False).ratio()
            if r < FOUND_SIMILARITY:
                continue
            ida = bytearray(data)
            for p in relocs:
                if p + 1 < len(ida):
                    ida[p:p + 2] = ((int.from_bytes(ida[p:p + 2], "little") + 0x1000) & 0xFFFF).to_bytes(2, "little")
            T.append(Function(b, b + size, f"sub_{b:X}", ((b, b + size, bytes(ida).hex().upper()),)))
            ts.append(s)
            j = len(T) - 1
            t_at[b] = j
        pairs[k] = (j, "call-target", r)
        taken.add(j)


@dataclass
class Match:
    """1.31 function -> release function."""
    ref: Function
    rel: Function
    how: str              # unique, in-gap, similar, stub-target
    status: str           # same, operands-differ, changed
    similarity: float
    calls: Tuple[int, int] = (0, 0)   # (call targets that went where the matching says, calls in the longer one)


def call_targets(f: Function, layout: ExeLayout) -> List[int]:
    """Linear addresses the function calls, in order (E8 near and 9A far calls), from IDA's bytes (IDA has applied
    the relocations, so a far pointer is IDA's own segment:offset)."""
    global _MD
    if _MD is None:
        _MD = _disassembler()
    key = (id(layout), f.chunks)
    if key in _CALLS:
        return _CALLS[key]
    out = _CALLS[key] = []
    for cs, ce, hexdata in f.chunks:
        data = bytes.fromhex(hexdata)
        seg = layout.segment(cs)
        base = seg.start if seg else cs
        for insn in _MD.disasm(data, cs):
            p = insn.address - cs
            op = data[p]
            if op == 0xE8 and insn.size == 3:
                rel = int.from_bytes(data[p + 1:p + 3], "little", signed=True)
                out.append(base + ((insn.address - base + 3 + rel) & 0xFFFF))
            elif op == 0x9A and insn.size == 5:
                off = int.from_bytes(data[p + 1:p + 3], "little")
                sg = int.from_bytes(data[p + 3:p + 5], "little")
                out.append(sg * 16 + off)
    return out


@dataclass
class CodeMatch:
    """The result for one EXE."""
    matches: Dict[int, Match] = field(default_factory=dict)      # 1.31 start -> Match
    unmatched_ref: List[Function] = field(default_factory=list)
    unmatched_rel: List[Function] = field(default_factory=list)


def match(ref_fns: Sequence[Function], ref_layout: ExeLayout, rel_fns: Sequence[Function],
          rel_layout: ExeLayout) -> CodeMatch:
    """Match 1.31's functions (ref) to a release's (rel) by code."""
    R, T = sorted(ref_fns, key=lambda f: f.start), sorted(rel_fns, key=lambda f: f.start)
    rs, ts = [sig_of(f, ref_layout) for f in R], [sig_of(f, rel_layout) for f in T]
    pairs: Dict[int, Tuple[int, str, float]] = {}                 # i -> (j, how, similarity)
    taken = set()
    stub_r = [i for i in range(len(R)) if rs[i].stub_target]
    stub_t = [j for j in range(len(T)) if ts[j].stub_target]
    code_r = [i for i in range(len(R)) if not rs[i].stub_target]
    code_t = [j for j in range(len(T)) if not ts[j].stub_target]

    for i, j in _unique_pairs(code_r, code_t, rs, ts, MIN_UNIQUE):     # 1. anywhere
        pairs[i] = (j, "unique", 1.0)
        taken.add(j)

    def gaps(ri: List[int], tj: List[int], depth: int) -> None:
        """2. inside the in-order anchors."""
        anchors = _lis([(i, pairs[i][0]) for i in ri if i in pairs and pairs[i][0] in set(tj)])
        cuts = [(-1, -1)] + anchors + [(10 ** 9, 10 ** 9)]
        for (i0, j0), (i1, j1) in zip(cuts, cuts[1:]):
            gr = [i for i in ri if i0 < i < i1 and i not in pairs]
            gt = [j for j in tj if j0 < j < j1 and j not in taken]
            if not gr or not gt:
                continue
            inner = _unique_pairs(gr, gt, rs, ts, 1)
            inner = _lis(inner)
            if inner and depth < 8:
                for i, j in inner:
                    pairs[i] = (j, "in-gap", 1.0)
                    taken.add(j)
                gaps(gr, gt, depth + 1)
                continue
            for i, j, s in _align(gr, gt, rs, ts):
                pairs[i] = (j, "similar", s)
                taken.add(j)

    gaps(code_r, code_t, 0)
    T, ts = list(T), list(ts)
    for _ in range(4):
        before = len(pairs)
        _search_gaps(R, rs, T, ts, code_r, pairs, taken, ref_layout, rel_layout)
        _follow_calls(R, rs, T, ts, pairs, taken, ref_layout, rel_layout)
        if len(pairs) == before:
            break

    # 3. stub entries by target
    ovr_start_r = {s.name: s.start for s in ref_layout.segments}
    ovr_start_t = {s.name: s.start for s in rel_layout.segments}
    r_index = {f.start: i for i, f in enumerate(R)}
    t_by_target = {}
    for j in stub_t:
        seg, off = ts[j].stub_target
        if seg in ovr_start_t:
            t_by_target.setdefault(ovr_start_t[seg] + off, []).append(j)
    for i in stub_r:
        seg, off = rs[i].stub_target
        tgt = r_index.get(ovr_start_r.get(seg, -1) + off)
        if tgt is None or tgt not in pairs:
            continue
        cands = [j for j in t_by_target.get(T[pairs[tgt][0]].start, []) if j not in taken]
        if len(cands) == 1:
            pairs[i] = (cands[0], "stub-target", 1.0)
            taken.add(cands[0])

    out = CodeMatch()
    where = {R[i].start: T[j].start for i, (j, _, _) in pairs.items()}
    for i, (j, how, s) in sorted(pairs.items()):
        if rs[i].strict == ts[j].strict:
            status = "same"
        elif rs[i].loose == ts[j].loose:
            status = "operands-differ"
        else:
            status = "changed"
        if how in ("unique", "in-gap", "stub-target") and status == "changed":
            s = difflib.SequenceMatcher(None, rs[i].loose, ts[j].loose, autojunk=False).ratio()
        cr, ct = call_targets(R[i], ref_layout), call_targets(T[j], rel_layout)
        agree = sum((Counter(where.get(a, -1) for a in cr) & Counter(ct)).values())
        out.matches[R[i].start] = Match(R[i], T[j], how, status, s, (agree, max(len(cr), len(ct))))
    out.unmatched_ref = [R[i] for i in range(len(R)) if i not in pairs]
    out.unmatched_rel = [T[j] for j in range(len(T)) if j not in taken]
    return out
