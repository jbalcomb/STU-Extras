"""Place the functions the MoM release maps left unplaced (status new-in-release) by where they sit.

The release maps (run_release_maps.py, out/release-maps/<EXE>.<release>.map.tsv) place a release's functions on
MoM 1.31 by address or by code. A function whose code changed too much is left "new-in-release", and the 1.31
routine it is a copy of is left "not-found". This pairs them:

  - gap: a run of unplaced functions between two placed ones of one segment, where the 1.31 functions between
    the two anchors' 1.31 partners that this release has not claimed are as many as the run. Paired in order, each
    pair's sizes within a factor of 2. A run at a segment's start or end is anchored by the segment's edge, on the
    1.31 segment its placed functions map to.
  - gap-calls: in a gap whose counts differ, a pair whose calls to placed routines agree (at least 2 shared, a
    Jaccard of 0.5), each the other's one best, in order; refused when another unclaimed 1.31 routine of the gap
    has the same callee set, a Jaccard within 0.1, or a byte similarity within 0.1 (twins: Clipped_Print_Far /
    Print_Far).
  - stub-target: an overlay stub (a 5-byte jmp far) whose target is placed: the 1.31 stub of that target.

Passes repeat until nothing new is placed (a stub placed gives no new anchor; a gap pair can).

Writes out/release-maps/<EXE>.<release>.gap-map.tsv (linear_start, size, segment, name, start_131, name_131, how,
code, similarity), which function_mesh/ledger_build.py reads with the release maps.

  C:/Python314/python.exe -B run_release_gap_map.py [--releases IDA55_MOM100 ...] [--exes WIZARDS MAGIC]
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parent
MAPS = ROOT / "out" / "release-maps"
DASM = Path(r"J:\STU_DASM")
REF = "IDA55_MOM131"
EARLY = ("IDA55_MOM100", "IDA55_MOM101", "IDA55_MOM110", "IDA55_MOM120", "IDA55_MOM130")
COLS = ["linear_start", "size", "segment", "name", "program_131", "start_131", "name_131", "how", "code", "similarity"]


def load_dump(path: Path):
    """(functions by linear start, segments as (start, end, name)) of a functions export."""
    d = json.loads(path.read_text(encoding="utf-8"))
    fns = {}
    for f in d["functions"]:
        a = int(f["start_linear"], 16)
        fns[a] = {"a": a, "size": int(f["end_linear"], 16) - a, "seg": f["segment"], "name": f["name"],
                  "bytes": bytes.fromhex(f.get("bytes_hex", "")), "ea": f["start_ea"]}
    segs = sorted((int(s["start_linear"], 16), int(s["end_linear"], 16), s["name"]) for s in d["segments"])
    return fns, segs


def stub_targets(fns: Dict[int, Dict]) -> Dict[int, int]:
    """stub start -> the linear start its jmp far goes to (offset in the overlay segment named like the stub's)."""
    base = {}
    for f in fns.values():
        seg, off = f["ea"].split(":")
        base.setdefault(f["seg"], f["a"] - int(off, 16))
    out = {}
    for f in fns.values():
        b = f["bytes"]
        if f["seg"].startswith("stub") and len(b) == 5 and b[0] == 0xEA:
            ovr = "ovr" + f["seg"][4:]
            if ovr in base:
                out[f["a"]] = base[ovr] + int.from_bytes(b[1:3], "little")
    return out


def calls(fns: Dict[int, Dict], stubs: Dict[int, int]) -> Dict[int, List[int]]:
    """function start -> the function starts it calls (near E8 rel16 and far 9A off:seg; a call into an overlay
    stub counts as a call of the stub's target), by a plain scan of its bytes."""
    starts = set(fns)
    out = {}
    for a, f in fns.items():
        b, seg_base = f["bytes"], a - int(f["ea"].split(":")[1], 16)
        got = []
        for i in range(len(b) - 2):
            t = None
            if b[i] == 0xE8:
                t = seg_base + ((a - seg_base + i + 3 + int.from_bytes(b[i + 1:i + 3], "little")) & 0xFFFF)
            elif b[i] == 0x9A and i + 5 <= len(b):
                t = int.from_bytes(b[i + 3:i + 5], "little") * 16 + int.from_bytes(b[i + 1:i + 3], "little")
            if t in starts and t != a:
                got.append(stubs.get(t, t))
        out[a] = got
    return out


def similarity(a: bytes, b: bytes) -> float:
    return SequenceMatcher(None, a, b, autojunk=False).ratio() if a and b else 0.0


def gap_map(release: str, exe: str) -> List[Dict[str, str]]:
    """A release's placements: its map's placed functions as anchors, 1.31 <exe> as the reference."""
    rel_fns, _rel_segs = load_dump(DASM / release / f"{exe}.idb.ida55-functions.json")
    ref_fns, ref_segs = load_dump(DASM / REF / f"{exe}.idb.ida55-functions.json")
    placed: Dict[int, int] = {}                 # release start -> 1.31 start
    with (MAPS / f"{exe}.{release}.map.tsv").open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r.get("linear_start") and r.get("start_131") and r["status_vs_131"] not in ("new-in-release",
                                                                                            "not-found", ""):
                placed[int(r["linear_start"], 16)] = int(r["start_131"], 16)
    ref_stub = stub_targets(ref_fns)
    new = match(rel_fns, ref_fns, [s for _a, _e, s in ref_segs if not s.startswith("stub")], placed,
                calls(ref_fns, ref_stub), ref_stub)
    return rows_out(new, rel_fns, ref_fns, lambda b: (exe, b))


# the demo's reference is both 1.31 programs: MAGIC's starts are moved up by this, its segments named MAGIC:<seg>
MAGIC_SHIFT = 0x1000000


def demo_gap_map() -> List[Dict[str, str]]:
    """The demo's placements (MAGIC.EXE holding code of both 1.31 programs): ledger_build.demo_map's placed rows
    as anchors, 1.31 WIZARDS and MAGIC as one reference."""
    from function_mesh.ledger_build import demo_map, load_refs
    rel_fns, _rel_segs = load_dump(DASM / "IDA55_MOMDEM" / "MAGIC.idb.ida55-functions.json")
    ref_fns, ref_calls, ref_stub, order = {}, {}, {}, []
    for exe, shift in (("WIZARDS", 0), ("MAGIC", MAGIC_SHIFT)):
        fns, segs = load_dump(DASM / REF / f"{exe}.idb.ida55-functions.json")
        stubs = stub_targets(fns)
        cl = calls(fns, stubs)
        pre = "" if exe == "WIZARDS" else "MAGIC:"
        for a, f in fns.items():
            ref_fns[a + shift] = dict(f, a=a + shift, seg=pre + f["seg"])
            ref_calls[a + shift] = [t + shift for t in cl[a]]
        ref_stub.update({s + shift: t + shift for s, t in stubs.items()})
        order += [pre + s for _a, _e, s in segs if not s.startswith("stub")] + [""]   # "": never adjacent across
    placed = {int(r["start"], 16): int(r["start_131"], 16) + (MAGIC_SHIFT if r["program_131"] == "MAGIC" else 0)
              for r in demo_map(load_refs()) if r.get("start_131") and r.get("program_131") in ("WIZARDS", "MAGIC")}
    # the description cross-match's accepted pairs (run_momdem_xmatch_map.py) anchor too; they are not written again
    xm = MAPS / "MAGIC.IDA55_MOMDEM.xmatch-map.tsv"
    if xm.exists():
        with xm.open(encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                placed[int(r["linear_start"], 16)] = int(r["start_131"], 16) + (MAGIC_SHIFT if r["program_131"] == "MAGIC" else 0)
    new = match(rel_fns, ref_fns, order, placed, ref_calls, ref_stub)
    return rows_out(new, rel_fns, ref_fns,
                    lambda b: ("MAGIC", b - MAGIC_SHIFT) if b >= MAGIC_SHIFT else ("WIZARDS", b))


CMK = DASM / "IDA55_CMK"


def mips_calls(fns: Dict[int, Dict]) -> Dict[int, List[int]]:
    """function start -> the function starts its jal instructions call (MIPS, little-endian words)."""
    out = {}
    for a, f in fns.items():
        b, got = f["bytes"], []
        for i in range(0, len(b) - 3, 4):
            w = int.from_bytes(b[i:i + 4], "little")
            if w >> 26 == 3:
                t = ((a + i + 4) & 0xF0000000) | ((w & 0x3FFFFFF) << 2)
                if t in fns and t != a:
                    got.append(t)
        out[a] = got
    return out


def civizard_gap_map() -> List[Dict[str, str]]:
    """Civizard's main EXE (PS-X, MIPS): its releases.tsv rows from the Civizard repo's pairs (WIZARDS.mom-map.tsv)
    as anchors, 1.31 WIZARDS as the reference. Sizes are scaled by the anchors' median size ratio; bytes are not
    compared (another instruction set)."""
    rel_fns, _segs = load_dump(CMK / "WIZARDS.idb.ida55-functions.json")
    ref_fns, ref_segs = load_dump(DASM / REF / "WIZARDS.idb.ida55-functions.json")
    placed = {}
    with (CMK / "WIZARDS.mom-map.tsv").open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r.get("civizard_routine"):
                placed[int(r["civ_addr"], 16)] = int(r["civizard_routine"].split(".")[2], 16)
    ratios = sorted(rel_fns[a]["size"] / ref_fns[b]["size"] for a, b in placed.items()
                    if a in rel_fns and b in ref_fns and ref_fns[b]["size"])
    ref_stub = stub_targets(ref_fns)
    new = match(rel_fns, ref_fns, [s for _a, _e, s in ref_segs if not s.startswith("stub")], placed,
                calls(ref_fns, ref_stub), ref_stub, rel_calls=mips_calls(rel_fns),
                size_ratio=ratios[len(ratios) // 2], bytes_comparable=False)
    rows = rows_out(new, rel_fns, ref_fns, lambda b: ("WIZARDS", b))
    for r in rows:
        r["code"], r["similarity"] = "provisional", ""
    return rows


def rows_out(new, rel_fns, ref_fns, program_of) -> List[Dict[str, str]]:
    out = []
    for a in sorted(new):
        b, how = new[a]
        fa, fb = rel_fns[a], ref_fns[b]
        sim = similarity(fa["bytes"], fb["bytes"])
        prog, b131 = program_of(b)
        out.append({"linear_start": f"{a:X}", "size": str(fa["size"]), "segment": fa["seg"], "name": fa["name"],
                    "program_131": prog, "start_131": f"{b131:X}", "name_131": fb["name"], "how": how,
                    "code": "same" if fa["bytes"] == fb["bytes"] else "changed", "similarity": f"{sim:.2f}"})
    return out


def match(rel_fns, ref_fns, ref_seg_order, placed, ref_calls, ref_stub, rel_calls=None, size_ratio=1.0,
          bytes_comparable=True) -> Dict[int, Tuple[int, str]]:
    """Release start -> (reference start, how) for what placed (release start -> reference start; extended in
    place) leaves out. A port in another instruction set (Civizard: MIPS) gives its own calls, the typical ratio of
    its sizes to the reference's, and bytes_comparable False (the twin guard then goes by calls alone)."""
    claimed = set(placed.values())
    rel_stub = stub_targets(rel_fns)
    ref_stub_of = {t: s for s, t in ref_stub.items()}
    by_seg = defaultdict(list)
    for a in sorted(rel_fns):
        by_seg[rel_fns[a]["seg"]].append(a)
    ref_by_seg = defaultdict(list)
    for a in sorted(ref_fns):
        ref_by_seg[ref_fns[a]["seg"]].append(a)
    rel_calls = rel_calls if rel_calls is not None else calls(rel_fns, rel_stub)
    new: Dict[int, Tuple[int, str]] = {}

    def call_score(a, b):
        """(shared, jaccard) of a's calls, through what is placed, and b's calls."""
        x = {placed[t] for t in rel_calls[a] if t in placed}
        y = set(ref_calls[b])
        shared = len(x & y)
        return shared, shared / len(x | y) if x | y else 0.0

    def twin(a, b, cands):
        """Another candidate c could be a's partner as well as b: the same callee set as b, a Jaccard within 0.1 of
        b's, or a byte similarity to a within 0.1 of b's. Left unplaced. The last is the one that catches 1.00's
        Clipped_Print_Far: its calls are exactly 1.31 Print_Far's, but its bytes are as close to Print_Far,
        Print_Centered_Far, Print_Right_Far and Clipped_Print_Far (44-byte wrappers, 0.82-0.86)."""
        sb = similarity(rel_fns[a]["bytes"], ref_fns[b]["bytes"]) if bytes_comparable else 0.0
        return any(set(ref_calls[c]) == set(ref_calls[b]) or call_score(a, b)[1] - call_score(a, c)[1] < 0.1
                   or (bytes_comparable and similarity(rel_fns[a]["bytes"], ref_fns[c]["bytes"]) >= sb - 0.1)
                   for c in cands if c != b)

    def unique_best(scored):
        """The one candidate with at least 2 shared calls and a Jaccard of 0.5 that scores above every other."""
        scored = sorted(scored, key=lambda s: s[0], reverse=True)
        if not scored or scored[0][0][0] < 2 or scored[0][0][1] < 0.5:
            return None
        if len(scored) > 1 and scored[1][0] == scored[0][0]:
            return None
        return scored[0][1]

    def gap_candidates(lo, hi):
        """The 1.31 functions a run between anchors lo and hi (1.31 starts; None at a release segment's edge) can
        be: after lo to before hi in one 1.31 segment, or to the end of lo's and from the start of hi's when they
        are adjacent segments (an overlay split in two). None when the anchors don't bracket a range."""
        if lo is None and hi is None:
            return None
        ls = ref_fns[lo]["seg"] if lo is not None else None
        hs = ref_fns[hi]["seg"] if hi is not None else None
        if lo is None:
            return [b for b in ref_by_seg[hs] if b < hi]
        if hi is None:
            return [b for b in ref_by_seg[ls] if b > lo]
        if ls == hs:
            return [b for b in ref_by_seg[ls] if lo < b < hi] if lo < hi else None
        if ls in ref_seg_order and hs in ref_seg_order and ref_seg_order.index(hs) == ref_seg_order.index(ls) + 1:
            return [b for b in ref_by_seg[ls] if b > lo] + [b for b in ref_by_seg[hs] if b < hi]
        return None

    def pair(a, b, how):
        placed[a] = b
        claimed.add(b)
        new[a] = (b, how)

    while True:
        before = len(new)
        for seg, starts in by_seg.items():
            if seg.startswith("stub"):
                continue
            i = 0
            while i < len(starts):
                if starts[i] in placed:
                    i += 1
                    continue
                j = i
                while j < len(starts) and starts[j] not in placed:
                    j += 1
                run, i = starts[i:j], j
                cands = gap_candidates(placed.get(starts[i - len(run) - 1]) if i - len(run) > 0 else None,
                                       placed.get(starts[j]) if j < len(starts) else None)
                if cands is None:
                    continue
                cands = [b for b in cands if b not in claimed]
                if len(cands) == len(run) and all(
                        min(rel_fns[a]["size"] / size_ratio, ref_fns[b]["size"]) * 2
                        >= max(rel_fns[a]["size"] / size_ratio, ref_fns[b]["size"]) for a, b in zip(run, cands)):
                    for a, b in zip(run, cands):
                        pair(a, b, "gap")
                    continue
                # otherwise, the pairs whose calls agree: each the other's one best, in order
                score = {(a, b): call_score(a, b) for a in run for b in cands}
                best_a = {a: unique_best([(score[a, b], b) for b in cands]) for a in run}
                best_b = {b: unique_best([(score[a, b], a) for a in run]) for b in cands}
                good = [(a, b) for a, b in best_a.items() if b is not None and best_b[b] == a and not twin(a, b, cands)]
                if good and all(x[1] < y[1] for x, y in zip(good, good[1:])):
                    for a, b in good:
                        pair(a, b, "gap-calls")
        for s, t in rel_stub.items():
            if s not in placed and t in placed and placed[t] in ref_stub_of and ref_stub_of[placed[t]] not in claimed:
                pair(s, ref_stub_of[placed[t]], "stub-target")
        if len(new) == before:
            break
    return new


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--releases", nargs="*", default=list(EARLY))
    ap.add_argument("--exes", nargs="*", default=["WIZARDS", "MAGIC"])
    ap.add_argument("--demo", action="store_true", help="the demo (IDA55_MOMDEM MAGIC) as well")
    ap.add_argument("--civizard", action="store_true", help="Civizard (IDA55_CMK WIZARDS) as well")
    args = ap.parse_args(argv)
    jobs = [(exe, rel) for exe in args.exes for rel in args.releases] + ([("MAGIC", "IDA55_MOMDEM")] if args.demo else [])
    jobs += [("WIZARDS", "IDA55_CMK")] if args.civizard else []
    for exe, rel in jobs:
        rows = (demo_gap_map() if rel == "IDA55_MOMDEM" else civizard_gap_map() if rel == "IDA55_CMK"
                else gap_map(rel, exe))
        with (MAPS / f"{exe}.{rel}.gap-map.tsv").open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, COLS, delimiter="\t", lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        hows = defaultdict(int)
        for r in rows:
            hows[r["how"]] += 1
        print(f"{exe} {rel}: {len(rows)} placed {dict(hows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
