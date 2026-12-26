#!/usr/bin/env python3
"""Early MoM releases (1.00-1.20) and the 1993 MoO1 betas: functions paired with their reference routine (MoM 1.31,
MoO1 1.3) by the description cross-match (xmatch/xmatch_momrel.py, xmatch/xmatch_moo1beta.py), as accepted in
SimTex_Styles' round-5 review.

Inputs:
  out/xmatch/r5_pairs.for-SimTex_Styles.tsv       the pairs sent (set, release, exe, address, routine, verdict, ...)
  out/xmatch/r5_pairs.SimTex_Styles-review.tsv    its decision per row: accept | reject | hold (set, release, exe,
                                                  address, routine, decision, note)
  out/xmatch/r5_held.{for-SimTex_Styles,SimTex_Styles-review}.tsv   the holds read again (verdict from the first)
Only accepted rel and moo1 rows are written: how = "xmatch", code = our code read's verdict (same / changed), no
similarity. A row is refused when its function or its routine (for MoM, or the routine's WIZARDS/MAGIC partner, an
accepted same pair in pairs.tsv) already has a row for that release in the ledger other than one this map wrote,
or appears twice among the accepted rows.

Writes out/release-maps/<exe>.<release>.xmatch-map.tsv (linear_start, routine, name, how, code, similarity) for each
release with an accepted row. ledger_build reads them. Writes nothing else.
"""

from __future__ import annotations

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
XM = HERE / "out" / "xmatch"
PAIRS = XM / "r5_pairs.for-SimTex_Styles.tsv"
REVIEW = XM / "r5_pairs.SimTex_Styles-review.tsv"
HELD = [(XM / "r5_held.for-SimTex_Styles.tsv", XM / "r5_held.SimTex_Styles-review.tsv")]   # holds read again
LEDGER = HERE.parent.parent / "SimTex_Styles" / "ledger"
MAPS = HERE / "out" / "release-maps"
COLS = ["linear_start", "routine", "name", "how", "code", "similarity"]


def read(path: Path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def key(r):
    return (r["set"], r["release"], r["exe"], r["address"].upper().lstrip("0"), r["routine"])


def main() -> int:
    names = {r["routine"]: r["name"] for r in read(LEDGER / "names.tsv")}
    pairs = {key(r): r for r in read(PAIRS)}
    acc = [r for r in read(REVIEW) if r["set"] in ("rel", "moo1") and r["decision"] == "accept"]
    for sent, rev in HELD:
        if rev.exists():
            pairs.update({key(r): dict(r, name=names.get(r["routine"], "")) for r in read(sent)})
            acc += [r for r in read(rev) if r["set"] in ("rel", "moo1") and r["decision"] == "accept"]
    mine = set()
    for p in MAPS.glob("*.xmatch-map.tsv"):
        exe, rel = p.name.split(".")[:2]
        if rel.startswith(("IDA55_MOM1", "IDA55_MOO1_")):
            mine |= {(rel, exe, r["linear_start"].upper().lstrip("0"), r["routine"]) for r in read(p)}
    twin = defaultdict(set)
    for r in read(LEDGER / "pairs.tsv"):
        if r["kind"] == "same" and r["status"] == "accepted" and r["a"].startswith("MOM.") and r["b"].startswith("MOM."):
            twin[r["a"]].add(r["b"])
            twin[r["b"]].add(r["a"])
    held_fn, held_rt = set(), defaultdict(set)
    for r in read(LEDGER / "releases.tsv"):
        k = (r["release"], r["exe"], r["addr"].upper().lstrip("0"), r["routine"])
        if k in mine:
            continue
        held_fn.add(k[:3])
        held_rt[r["release"]].add(r["routine"])
    n_fn = Counter((r["release"], r["exe"], r["address"].upper().lstrip("0")) for r in acc)
    n_rt = Counter((r["release"], r["routine"]) for r in acc)
    out, refused = defaultdict(list), []
    for r in acc:
        p = pairs[key(r)]
        fk = (r["release"], r["exe"], r["address"].upper().lstrip("0"))
        rt = r["routine"]
        why = ("function placed" if fk in held_fn else
               "routine placed" if rt in held_rt[r["release"]] else
               "partner placed" if twin[rt] & held_rt[r["release"]] else
               "twice" if n_fn[fk] > 1 or n_rt[(r["release"], rt)] > 1 else
               "code" if p["verdict"] not in ("same", "changed") else "")
        if why:
            refused.append((fk, rt, why))
            continue
        out[(r["exe"], r["release"])].append({"linear_start": fk[2], "routine": rt, "name": p["name"], "how": "xmatch",
                                              "code": p["verdict"], "similarity": ""})
    for (exe, rel), rows in sorted(out.items()):
        with open(MAPS / f"{exe}.{rel}.xmatch-map.tsv", "w", encoding="utf-8", newline="") as f:
            f.write("\t".join(COLS) + "\n")
            for r in sorted(rows, key=lambda r: int(r["linear_start"], 16)):
                f.write("\t".join(r[c] for c in COLS) + "\n")
        print(f"{exe}.{rel}: {len(rows)}")
    print(f"accepted {len(acc)}, written {sum(map(len, out.values()))}, refused {len(refused)}")
    for fk, rt, why in refused:
        print("  refused", *fk, rt, why)
    return 0


if __name__ == "__main__":
    sys.exit(main())
