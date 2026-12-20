#!/usr/bin/env python3
"""Star Lords (May 1993, Microsoft C, NE) routines paired with MoO1 1.3's (Borland C++ 3.1): the release map for
IDA55_SL.

Nothing can byte-match across the two compilers, so the pairing uses what survives a recompile:
  1. strings: a string in the data segment that one routine references on each side, and no other routine does.
     A routine pairs when two thirds of its unique strings point at one MoO1 routine (ties left unpaired), and
     those are two or more strings or one LBX file name (SimTex_Styles, 2026-12-19).
  2. call-target: the call lists of two paired routines (high fan-in helpers left out) are aligned, with pairs
     already made as fixed points; an unpaired run of the same length on both sides pairs position by position
     (sizes within a factor of 2.5). Repeated until nothing new pairs.
  3. shape: one unpaired routine on each side between two consecutive pairs (in address order on both sides),
     sizes within a factor of 1.6 and call counts within 2.

Inputs: the fresh exports (out/release-name-sync/IDA55_SL/<EXE>/fresh-export/) and the official 1.3 exports
(J:\\STU_DASM\\IDA55_MOO1130_official\\<EXE>.idb.ida55-functions.json); strings come from the EXE files.
Addresses: Star Lords as its fresh IDB loads the NE segments (IDA linear, cseg01 at 0); MoO1 as the ledger's
ref_addr (the official 1.3 IDB, load image at 10000).

Writes J:\\STU_DASM\\IDA55_SL\\<SL EXE>.moo1-map.tsv (one row per Star Lords routine) and summary.txt. Writes nothing
else.
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

HERE = Path(__file__).resolve().parent
SL_DIR = Path(r"J:\STU_DASM\IDA55_SL")
SL_EXPORT = HERE / "out" / "release-name-sync" / "IDA55_SL"
MOO1_DIR = Path(r"J:\STU_DASM\IDA55_MOO1130_official")
OUT = SL_DIR                                     # next to the IDBs, as the other releases' maps
SL_EXES = ("VORTEX", "STARLORD")
MOO1_EXES = ("ORION", "STARMAP")
NE_OFFSET = 0x1076
MIN_STRING = 4
IMM_OPCODES = set(range(0xB8, 0xC0)) | {0x68}      # mov r16, imm16; push imm16


@dataclass
class Fn:
    exe: str
    start: int
    end: int
    seg: str
    ea: str
    name: str
    code: bytes
    strings: Set[str] = field(default_factory=set)
    calls: List[int] = field(default_factory=list)  # callee starts, in order, first occurrence only


@dataclass
class Side:
    fns: Dict[int, Fn]                              # by start
    order: List[int]                                # starts in address order

    def at(self, linear: int) -> Optional[Fn]:
        return self.fns.get(linear)


def load_export(path: Path, exe: str) -> Tuple[Dict[int, Fn], List[dict]]:
    """Functions with their bytes, keyed by linear start."""
    data = json.loads(path.read_text(encoding="utf-8"))
    fns = {}
    for f in data["functions"]:
        start = int(f["start_linear"], 16)
        fns[start] = Fn(exe, start, int(f["end_linear"], 16), f["segment"], f["start_ea"], f["name"],
                        bytes.fromhex(f.get("bytes_hex") or ""))
    return fns, data["segments"]


def strings_at(data: bytes) -> Dict[int, str]:
    """String starts (offset 0 or after a NUL), printable, NUL-terminated, at least MIN_STRING long."""
    out = {}
    i = 0
    while i < len(data):
        if (i == 0 or data[i - 1] == 0) and 32 <= data[i] < 127:
            j = i
            while j < len(data) and (32 <= data[j] < 127 or data[j] in (9, 10, 13)):
                j += 1
            if j < len(data) and data[j] == 0 and j - i >= MIN_STRING:
                out[i] = data[i:j].decode("latin1")
            i = j + 1
        else:
            i += 1
    return out


def moo1_dseg(exe: str, segs: List[dict]) -> Dict[int, str]:
    """MoO1: the strings of dseg, by DS offset (DS = dseg's paragraph)."""
    raw = (MOO1_DIR / f"{exe}.EXE").read_bytes()
    header = struct.unpack_from("<H", raw, 8)[0] * 16
    seg = next(s for s in segs if s["name"] == "dseg")
    start, end = int(seg["start_linear"], 16), int(seg["end_linear"], 16)
    return strings_at(raw[start - 0x10000 + header: end - 0x10000 + header])


def sl_dseg(exe: str) -> Dict[int, str]:
    """Star Lords: the strings of the NE auto data segment, by DS offset."""
    raw = (SL_DIR / f"{exe}.EXE").read_bytes()
    autods, nseg = struct.unpack_from("<H", raw, NE_OFFSET + 0x0E)[0], struct.unpack_from("<H", raw, NE_OFFSET + 0x1C)[0]
    segtab = struct.unpack_from("<H", raw, NE_OFFSET + 0x22)[0]
    shift = struct.unpack_from("<H", raw, NE_OFFSET + 0x32)[0]
    if not 1 <= autods <= nseg:
        raise SystemExit(f"HALT: {exe}: no auto data segment in the NE header")
    off, length, _flags, _min = struct.unpack_from("<HHHH", raw, NE_OFFSET + segtab + 8 * (autods - 1))
    return strings_at(raw[off << shift: (off << shift) + (length or 0x10000)])


def check_frame(exe: str, segs: List[dict]) -> None:
    """Star Lords: IDA's segments must sit where the NE segment table says, in order, from linear 0."""
    raw = (SL_DIR / f"{exe}.EXE").read_bytes()
    nseg = struct.unpack_from("<H", raw, NE_OFFSET + 0x1C)[0]
    if len(segs) != nseg or int(segs[0]["start_linear"], 16) != 0:
        raise SystemExit(f"HALT: {exe}: {len(segs)} IDA segments for {nseg} NE segments, or the first is not at 0")


def resolve(side: Side, target: int) -> Optional[int]:
    """A call target's routine start: an exact routine start, through one jmp far (EA) stub."""
    fn = side.at(target)
    if fn is None:
        return None
    if len(fn.code) == 5 and fn.code[0] == 0xEA:
        off, seg = struct.unpack_from("<HH", fn.code, 1)
        inner = side.at(seg * 16 + off)
        return inner.start if inner else fn.start
    return fn.start


def scan(side: Side, ds_strings: Dict[int, str], seg_base: Dict[str, int]) -> None:
    """Fill each routine's string references and call list from its bytes."""
    for fn in side.fns.values():
        code, base = fn.code, seg_base[fn.seg]
        seen: Set[int] = set()
        for i, op in enumerate(code):
            if op in IMM_OPCODES and i + 2 < len(code):
                s = ds_strings.get(struct.unpack_from("<H", code, i + 1)[0])
                if s:
                    fn.strings.add(s)
            target = None
            if op == 0xE8 and i + 2 < len(code):
                rel = struct.unpack_from("<h", code, i + 1)[0]
                target = base + ((fn.start - base + i + 3 + rel) & 0xFFFF)
            elif op == 0x9A and i + 4 < len(code):
                off, seg = struct.unpack_from("<HH", code, i + 1)
                target = seg * 16 + off
            if target is not None:
                callee = resolve(side, target)
                if callee is not None and callee != fn.start and callee not in seen:
                    seen.add(callee)
                    fn.calls.append(callee)


def load_side(exes, export_path, dseg_fn, check=None) -> Dict[str, Side]:
    sides = {}
    for exe in exes:
        fns, segs = load_export(export_path(exe), exe)
        if check:
            check(exe, segs)
        side = Side(fns, sorted(fns))
        scan(side, dseg_fn(exe, segs), {s["name"]: int(s["start_linear"], 16) for s in segs})
        sides[exe] = side
    return sides


def ratio(a: int, b: int) -> float:
    return min(a, b) / max(a, b) if a and b else 0.0


def similarity(a: Fn, b: Fn) -> float:
    """Shape similarity, 0-1: size, call count and shared strings (code bytes can't be compared across compilers)."""
    parts = [ratio(len(a.code), len(b.code)), ratio(len(a.calls) + 1, len(b.calls) + 1)]
    if a.strings or b.strings:
        parts.append(len(a.strings & b.strings) / len(a.strings | b.strings))
    return round(sum(parts) / len(parts), 2)


class Pairing:
    def __init__(self, sl: Dict[str, Side], moo1: Dict[str, Side]):
        self.sl, self.moo1 = sl, moo1
        self.pair: Dict[Tuple[str, int], Tuple[str, int]] = {}
        self.back: Dict[Tuple[str, int], Tuple[str, int]] = {}
        self.how: Dict[Tuple[str, int], str] = {}
        self.evidence: Dict[Tuple[str, int], str] = {}

    def fn(self, key, sides) -> Fn:
        return sides[key[0]].fns[key[1]]

    def add(self, a, b, how, evidence) -> bool:
        if a in self.pair or b in self.back:
            return False
        self.pair[a], self.back[b], self.how[a], self.evidence[a] = b, a, how, evidence
        return True

    def by_strings(self) -> None:
        def index(sides):
            idx = defaultdict(set)
            for exe, side in sides.items():
                for fn in side.fns.values():
                    for s in fn.strings:
                        idx[s].add((exe, fn.start))
            return {s: next(iter(k)) for s, k in idx.items() if len(k) == 1}
        sl_u, mo_u = index(self.sl), index(self.moo1)
        votes = defaultdict(Counter)
        for s, a in sl_u.items():
            if s in mo_u:
                votes[a][mo_u[s]] += 1
        best = {}
        for a, c in votes.items():
            (b, n), total = c.most_common(1)[0], sum(c.values())
            if n * 3 >= total * 2:                  # two thirds of a routine's unique strings agree
                best[a] = (b, n, total)
        claims = defaultdict(list)
        for a, (b, n, total) in best.items():
            claims[b].append((n, a))
        for b, cands in claims.items():
            cands.sort(reverse=True)
            if len(cands) > 1 and cands[0][0] == cands[1][0]:
                continue
            n, a = cands[0]
            shared = sorted(s for s, k in sl_u.items() if k == a and mo_u.get(s) == b)
            total = best[a][2]
            if len(shared) < 2 and not any(s.upper().endswith(".LBX") for s in shared):
                continue                            # one ordinary string waits for call-target or shape
            self.add(a, b, "strings", f"{n} of {total} unique string(s): " + " | ".join(repr(s[:40]) for s in shared[:3]))

    def helpers(self, sides) -> Set[Tuple[str, int]]:
        """Callees with a fan-in of at least 4 % of their EXE's routines (and 20): runtime and compiler helpers
        (MS C's __chkstk is in nearly every Star Lords routine, Borland has none), left out of call lists."""
        out = set()
        for exe, side in sides.items():
            fan = Counter(c for fn in side.fns.values() for c in fn.calls)
            limit = max(20, len(side.fns) * 0.04)
            out |= {(exe, c) for c, n in fan.items() if n >= limit}
        return out

    def by_calls(self) -> int:
        if not hasattr(self, "_helpers"):
            self._helpers = self.helpers(self.sl) | self.helpers(self.moo1)
        added = 0
        for a, b in list(self.pair.items()):
            fa, fb = self.fn(a, self.sl), self.fn(b, self.moo1)
            ca = [c for c in fa.calls if (a[0], c) not in self._helpers]
            cb = [c for c in fb.calls if (b[0], c) not in self._helpers]
            if not ca or not cb:
                continue
            tok_a = [self.pair.get((a[0], c), ("sl", a[0], c)) for c in ca]
            tok_b = [(b[0], c) for c in cb]
            for op, i1, i2, j1, j2 in SequenceMatcher(None, tok_a, tok_b, autojunk=False).get_opcodes():
                if op != "replace" or i2 - i1 != j2 - j1:
                    continue
                for i, j in zip(range(i1, i2), range(j1, j2)):
                    ka, kb = (a[0], ca[i]), (b[0], cb[j])
                    ga, gb = self.fn(ka, self.sl), self.fn(kb, self.moo1)
                    if ka in self.pair or kb in self.back or ratio(len(ga.code), len(gb.code)) < 0.4:
                        continue
                    if self.add(ka, kb, "call-target", f"call {i + 1} of {len(ca)} in {fa.ea} = {fb.name}'s call {j + 1}"):
                        added += 1
        return added

    def by_shape(self) -> int:
        added = 0
        for sl_exe, sl_side in self.sl.items():
            anchors = [(s, self.pair[(sl_exe, s)]) for s in sl_side.order if (sl_exe, s) in self.pair]
            for (s0, m0), (s1, m1) in zip(anchors, anchors[1:]):
                if m0[0] != m1[0] or not m0[1] < m1[1]:
                    continue
                mside = self.moo1[m0[0]]
                gap_s = [s for s in sl_side.order if s0 < s < s1 and (sl_exe, s) not in self.pair]
                gap_m = [m for m in mside.order if m0[1] < m < m1[1] and (m0[0], m) not in self.back]
                if len(gap_s) != 1 or len(gap_m) != 1:
                    continue
                fa, fb = sl_side.fns[gap_s[0]], mside.fns[gap_m[0]]
                if ratio(len(fa.code), len(fb.code)) >= 1 / 1.6 and abs(len(fa.calls) - len(fb.calls)) <= 2:
                    if self.add((sl_exe, fa.start), (m0[0], fb.start), "shape",
                                f"only routine between {sl_side.fns[s0].ea} and {sl_side.fns[s1].ea}"):
                        added += 1
        return added


def write(p: Pairing) -> str:
    OUT.mkdir(parents=True, exist_ok=True)
    lines = []
    exe_votes = Counter()
    for sl_exe, side in p.sl.items():
        rows = ["sl_exe\tsl_addr\tsl_ea\tsl_size\tmoo1_exe\tmoo1_ref_addr\tmoo1_name\thow\tcode\tsimilarity\tevidence"]
        hows = Counter()
        for s in side.order:
            fa = side.fns[s]
            b = p.pair.get((sl_exe, s))
            if b is None:
                rows.append(f"{sl_exe}\t{s:05X}\t{fa.ea}\t{len(fa.code)}\t\t\t\t\t\t\t")
                hows["unpaired"] += 1
                continue
            fb = p.fn(b, p.moo1)
            sim = similarity(fa, fb)
            code = "similar" if sim >= 0.7 else "changed"
            rows.append(f"{sl_exe}\t{s:05X}\t{fa.ea}\t{len(fa.code)}\t{b[0]}\t{b[1]:05X}\t{fb.name}\t"
                        f"{p.how[(sl_exe, s)]}\t{code}\t{sim:.2f}\t{p.evidence[(sl_exe, s)]}")
            hows[p.how[(sl_exe, s)]] += 1
            exe_votes[(sl_exe, b[0])] += 1
        (OUT / f"{sl_exe}.moo1-map.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
        paired = len(side.order) - hows["unpaired"]
        lines.append(f"{sl_exe}: {len(side.order)} routines, {paired} paired ({100 * paired / len(side.order):.0f} %): "
                     + ", ".join(f"{k} {v}" for k, v in sorted(hows.items())))
    lines.append("pairs by EXE: " + ", ".join(f"{a} -> {b} {n}" for (a, b), n in sorted(exe_votes.items())))
    text = "\n".join(lines) + "\n"
    (OUT / "summary.txt").write_text(text, encoding="utf-8")
    return text


def main(argv=None) -> int:
    argparse.ArgumentParser(description=__doc__.split("\n")[0]).parse_args(argv)
    sl = load_side(SL_EXES, lambda e: SL_EXPORT / e / "fresh-export" / f"{e}.idb.ida55-functions.json",
                   lambda e, segs: sl_dseg(e), check_frame)
    moo1 = load_side(MOO1_EXES, lambda e: MOO1_DIR / f"{e}.idb.ida55-functions.json", moo1_dseg)
    p = Pairing(sl, moo1)
    p.by_strings()
    while p.by_calls() or p.by_shape():
        pass
    print(write(p), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
