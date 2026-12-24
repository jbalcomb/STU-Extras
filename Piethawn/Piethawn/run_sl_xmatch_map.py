#!/usr/bin/env python3
"""Star Lords routines paired with MoO1 1.3's by the description cross-match (xmatch/xmatch_sl.py), as accepted in
SimTex_Styles' pair review: the second Star Lords release map, beside run_starlords_map.py's.

Inputs:
  out/xmatch/sl_moo1_pairs.for-SimTex_Styles.tsv          the pairs sent for review (score, margin)
  out/xmatch/sl_moo1_pairs.SimTex_Styles-review.tsv       its verdict per row: accept | reject | hold
  out/xmatch/sl_moo1_held.SimTex_Styles-review.tsv        its verdicts after the code read of the held rows and its
                                                          own suggestions (sl_moo1_held.code-read.tsv): accept (with
                                                          the MoO1 routine), withdraw (a first-round accept it takes
                                                          back), part / none (no row: a part is not the routine)
Only accepted rows are written. how = "xmatch"; code from run_starlords_map's shape similarity (size, call count,
shared strings; code bytes can't be compared across the two compilers): similar >= 0.70, else changed. Star Lords is
never "same" (SimTex_Styles' README).
A row is refused when its Star Lords routine is already paired by run_starlords_map.py, or its MoO1 routine is
already taken in that EXE.

Writes out/release-maps/<EXE>.IDA55_SL.xmatch-map.tsv (ledger_build reads them). Writes nothing else.
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

import run_starlords_map as SM

HERE = Path(__file__).resolve().parent
XM = HERE / "out" / "xmatch"
PAIRS = XM / "sl_moo1_pairs.for-SimTex_Styles.tsv"
REVIEW = XM / "sl_moo1_pairs.SimTex_Styles-review.tsv"
HELD = XM / "sl_moo1_held.SimTex_Styles-review.tsv"
OUT = HERE / "out" / "release-maps"


def read(path: Path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE))


def main() -> int:
    pairs = {(r["sl_exe"], int(r["sl_addr"], 16)): r for r in read(PAIRS)}
    review = read(REVIEW)
    held = read(HELD) if HELD.exists() else []
    withdrawn = {(v["sl_exe"], v["sl_addr"]) for v in held if v["verdict"] == "withdraw"}
    first = {(v["sl_exe"], v["sl_addr"]) for v in review}
    review = [v for v in review if (v["sl_exe"], v["sl_addr"]) not in withdrawn and
              not any((v["sl_exe"], v["sl_addr"]) == (h["sl_exe"], h["sl_addr"]) and h["verdict"] == "accept"
                      for h in held)]
    for h in held:
        if h["verdict"] == "accept":
            review.append({"sl_exe": h["sl_exe"], "sl_addr": h["sl_addr"], "moo1_routine": h["moo1_routine"],
                           "moo1_name": h["moo1_name"], "verdict": "accept", "held": "1"})
        elif h["verdict"] == "withdraw":
            print(f"withdrawn {h['sl_exe']} {h['sl_addr']} {h['moo1_routine']} {h['moo1_name']}")
    assert all((h["sl_exe"], h["sl_addr"]) in first for h in held if h["verdict"] == "withdraw")
    sl = SM.load_side(SM.SL_EXES, lambda e: SM.SL_EXPORT / e / "fresh-export" / f"{e}.idb.ida55-functions.json",
                      lambda e, segs: SM.sl_dseg(e), SM.check_frame)
    moo1 = SM.load_side(SM.MOO1_EXES, lambda e: SM.MOO1_DIR / f"{e}.idb.ida55-functions.json", SM.moo1_dseg)
    taken_sl, taken_moo1 = set(), set()
    for exe in SM.SL_EXES:
        for r in read(SM.OUT / f"{exe}.moo1-map.tsv"):
            if r.get("moo1_ref_addr"):
                taken_sl.add((exe, int(r["sl_addr"], 16)))
                taken_moo1.add((exe, r["moo1_exe"], int(r["moo1_ref_addr"], 16)))
    rows = {exe: [] for exe in SM.SL_EXES}
    tally = Counter()
    for v in review:
        tally[v["verdict"]] += 1
        if v["verdict"] != "accept":
            continue
        exe, addr = v["sl_exe"], int(v["sl_addr"], 16)
        p = pairs.get((exe, addr), {"score": "", "margin": ""})
        if not v.get("held"):
            assert p["moo1_routine"] == v["moo1_routine"], (exe, v["sl_addr"])
        _, mexe, mref = v["moo1_routine"].split(".")
        mref = int(mref, 16)
        fa, fb = sl[exe].fns.get(addr), moo1[mexe].fns.get(mref)
        if fa is None or fb is None:
            print(f"refused {exe} {addr:05X}: no routine at {'Star Lords' if fa is None else 'MoO1'} start")
            tally["refused"] += 1
            continue
        if (exe, addr) in taken_sl or (exe, mexe, mref) in taken_moo1:
            print(f"refused {exe} {addr:05X} -> {v['moo1_routine']}: already paired")
            tally["refused"] += 1
            continue
        taken_moo1.add((exe, mexe, mref))
        sim = SM.similarity(fa, fb)
        rows[exe].append([f"{addr:05X}", mexe, f"{mref:05X}", v["moo1_name"], "xmatch",
                          "similar" if sim >= 0.7 else "changed", f"{sim:.2f}", p["score"], p["margin"],
                          "code-read" if v.get("held") else "review"])
    OUT.mkdir(parents=True, exist_ok=True)
    for exe, rs in rows.items():
        with open(OUT / f"{exe}.IDA55_SL.xmatch-map.tsv", "w", encoding="utf-8", newline="") as fh:
            fh.write("linear_start\tmoo1_exe\tmoo1_ref_addr\tmoo1_name\thow\tcode\tsimilarity\tscore\tmargin\tbasis\n")
            for r in sorted(rs):
                fh.write("\t".join(r) + "\n")
        print(f"{exe}: {len(rs)} pairs ({Counter(r[5] for r in rs)})")
    print("review:", dict(tally))
    return 0


if __name__ == "__main__":
    sys.exit(main())
