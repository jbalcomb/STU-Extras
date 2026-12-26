#!/usr/bin/env python3
"""Civizard functions paired with MoM 1.31 routines by the description cross-match (xmatch/xmatch_cmk.py), as
accepted in SimTex_Styles' pair review.

Inputs:
  out/xmatch/cmk_131_pairs.for-SimTex_Styles.tsv      the pairs sent for review (exe, address, routine, score, ...)
  out/xmatch/cmk_131_pairs.SimTex_Styles-review.tsv   its verdict per row: accept (with code) | hold | reject
  out/xmatch/cmk_131_pairs-2.for-SimTex_Styles.tsv    round 2: the reads' suggested counterparts, placement
  out/xmatch/cmk_131_pairs-2.SimTex_Styles-review.tsv conflicts and held rows, and its review; also withdraw (a
                                                      placed Civizard row it takes back: exe, address, routine)
  out/xmatch/cmk_131_pairs-3.SimTex_Styles-review.tsv round 3 (split-routine reads, cmk_review/split.read.tsv);
                                                      its rows carry their own routine and name_131
  out/xmatch/r5_pairs.SimTex_Styles-review.tsv        round 5 (all sets; its cmk rows): decision accept | reject
                                                      | hold, names from r5_pairs.for-SimTex_Styles.tsv; code read
  out/xmatch/r5_held{,2}.SimTex_Styles-review.tsv     round-5 holds read again (HELD5): same columns
Only accepted rows are written: how = "xmatch", code as SimTex_Styles set it (read: our code read), no similarity
(Civizard is MIPS, 1.31 x86: no byte compare).
A row is refused when its Civizard function or its 1.31 routine (or the routine's WIZARDS/MAGIC partner, an
accepted same pair in pairs.tsv) already has an IDA55_CMK row in the ledger other than one this map wrote, or
appears twice among the accepted rows.

Writes out/release-maps/IDA55_CMK.xmatch-map.tsv (exe, address, routine, name_131, how, code, similarity) and
IDA55_CMK.withdrawn.tsv (exe, address, routine: placements ledger_build leaves out of Civizard's other maps).
ledger_build reads both. Writes nothing else.
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
XM = HERE / "out" / "xmatch"
PAIRS = XM / "cmk_131_pairs.for-SimTex_Styles.tsv"
REVIEW = XM / "cmk_131_pairs.SimTex_Styles-review.tsv"
LEDGER = HERE.parent.parent / "SimTex_Styles" / "ledger"
PAIRS2 = XM / "cmk_131_pairs-2.for-SimTex_Styles.tsv"
REVIEW2 = XM / "cmk_131_pairs-2.SimTex_Styles-review.tsv"
REVIEW3 = XM / "cmk_131_pairs-3.SimTex_Styles-review.tsv"   # round 3: the split-routine reads (its own pair rows)
PAIRS5 = XM / "r5_pairs.for-SimTex_Styles.tsv"              # round 5: every set; only its cmk rows are Civizard's
REVIEW5 = XM / "r5_pairs.SimTex_Styles-review.tsv"
HELD5 = [XM / "r5_held.SimTex_Styles-review.tsv", XM / "r5_held2.SimTex_Styles-review.tsv"]           # round-5 holds, read again (names from names.tsv)
OUT = HERE / "out" / "release-maps" / "IDA55_CMK.xmatch-map.tsv"
WITHDRAWN = HERE / "out" / "release-maps" / "IDA55_CMK.withdrawn.tsv"
COLS = ["exe", "address", "routine", "name_131", "how", "code", "similarity"]


def read(path: Path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def main() -> int:
    # keyed by the routine too: a later round can pair a function a rejected earlier pair named (800A8BB0)
    pairs = {(r["exe"], r["address"].upper(), r["routine"]): r for r in read(PAIRS) + read(PAIRS2)}
    mine = {(r["exe"], r["address"].upper(), r["routine"]) for r in read(OUT)} if OUT.exists() else set()
    review = read(REVIEW) + read(REVIEW2) + read(REVIEW3)
    if REVIEW5.exists():
        n5 = {(r["exe"], r["address"].upper(), r["routine"]): r["name"] for r in read(PAIRS5) if r["set"] == "cmk"}
        review += [{"exe": r["exe"], "address": r["address"], "routine": r["routine"], "verdict": r["decision"],
                    "code": "read", "name_131": n5[(r["exe"], r["address"].upper(), r["routine"])]}
                   for r in read(REVIEW5) if r["set"] == "cmk"]
    names = {r["routine"]: r["name"] for r in read(LEDGER / "names.tsv")}
    for path in HELD5:
        if path.exists():
            review += [{"exe": r["exe"], "address": r["address"], "routine": r["routine"], "verdict": r["decision"],
                        "code": "read", "name_131": names.get(r["routine"], "")}
                       for r in read(path) if r["set"] == "cmk"]
    withdrawn = [{"exe": r["exe"], "address": r["address"].upper(), "routine": r["routine"]}
                 for r in review if r["verdict"] == "withdraw"]
    mine |= {(w["exe"], w["address"], w["routine"]) for w in withdrawn}
    twin: dict[str, set[str]] = {}
    for r in read(LEDGER / "pairs.tsv"):
        if r["kind"] == "same" and r["status"] == "accepted" and r["a"].startswith("MOM.") and r["b"].startswith("MOM."):
            twin.setdefault(r["a"], set()).add(r["b"])
            twin.setdefault(r["b"], set()).add(r["a"])
    held_fn, held_rt = set(), set()
    for r in read(LEDGER / "releases.tsv"):
        if r["release"] != "IDA55_CMK" or (r["exe"], r["addr"].upper(), r["routine"]) in mine:
            continue
        held_fn.add((r["exe"], r["addr"].upper()))
        held_rt.add(r["routine"])
    acc = []
    for r in review:
        if r["verdict"] != "accept":
            continue
        k = (r["exe"], r["address"].upper())
        p = pairs.get(k + (r["routine"],), r)
        acc.append((k, r["routine"], p["name_131"], r["code"]))
    n_fn = Counter(k for k, *_ in acc)
    n_rt = Counter(rt for _, rt, *_ in acc)
    out, refused = [], []
    for k, rt, name, code in acc:
        why = ("function placed" if k in held_fn else
               "routine placed" if rt in held_rt else
               "partner placed" if twin.get(rt, set()) & held_rt else
               "twice" if n_fn[k] > 1 or n_rt[rt] > 1 else "")
        if why:
            refused.append((k, rt, why))
            continue
        out.append({"exe": k[0], "address": k[1], "routine": rt, "name_131": name, "how": "xmatch", "code": code,
                    "similarity": ""})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        f.write("\t".join(COLS) + "\n")
        for r in out:
            f.write("\t".join(r[c] for c in COLS) + "\n")
    with open(WITHDRAWN, "w", encoding="utf-8", newline="") as f:
        f.write("exe\taddress\troutine\n")
        for w in withdrawn:
            f.write(f"{w['exe']}\t{w['address']}\t{w['routine']}\n")
    print(f"accepted {len(acc)}, written {len(out)}, refused {len(refused)}, withdrawn {len(withdrawn)}")
    for k, rt, why in refused:
        print("  refused", *k, rt, why)
    return 0


if __name__ == "__main__":
    sys.exit(main())
