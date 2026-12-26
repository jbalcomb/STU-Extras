#!/usr/bin/env python3
"""MoM demo functions paired with MoM 1.31 routines by the description cross-match (xmatch/xmatch_momdem.py), as
accepted in SimTex_Styles' pair review: the demo's third map, beside its release map and gap map.

Inputs:
  out/xmatch/momdem_131_pairs.for-SimTex_Styles.tsv      the pairs sent for review (score, margin, byte_sim)
  out/xmatch/momdem_131_pairs.SimTex_Styles-review.tsv   its verdict per row: accept (with code same / changed) |
                                                         hold | reject
  out/xmatch/momdem_131_pairs-3.for-SimTex_Styles.tsv    round 3 (group-aware rerun with the new 1.31 descriptions),
  out/xmatch/momdem_131_pairs-3.SimTex_Styles-review.tsv and its review; same forms. A round-3 accept stands over a
                                                         round-1 reject of the same pair.
  out/xmatch/momdem_131_held.SimTex_Styles-review.tsv    its verdicts after the code reads of the held rows
                                                         (momdem_131_held.code-read.tsv, momdem_131_held2.code-read.tsv):
                                                         accept (routine, code), withdraw (an existing demo placement
                                                         it takes back: demo_addr, routine)
Only accepted rows are written: how = "xmatch", code as SimTex_Styles set it, similarity the byte similarity
(difflib ratio of the two functions' bytes; both are Borland C++ builds).
A row is refused when its demo function or its 1.31 routine already has an IDA55_MOMDEM row in the ledger (other
than one this map wrote or one withdrawn), or appears twice among the accepted rows.

Writes out/release-maps/MAGIC.IDA55_MOMDEM.xmatch-map.tsv and MAGIC.IDA55_MOMDEM.withdrawn.tsv (demo_addr, routine:
placements ledger_build leaves out of the demo's other maps). ledger_build reads both. Writes nothing else.
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
XM = HERE / "out" / "xmatch"
PAIRS = [XM / "momdem_131_pairs.for-SimTex_Styles.tsv", XM / "momdem_131_pairs-3.for-SimTex_Styles.tsv"]
REVIEW = [XM / "momdem_131_pairs.SimTex_Styles-review.tsv", XM / "momdem_131_pairs-3.SimTex_Styles-review.tsv"]
LEDGER = HERE.parent.parent / "SimTex_Styles" / "ledger"
HELD = XM / "momdem_131_held.SimTex_Styles-review.tsv"
OUT = HERE / "out" / "release-maps" / "MAGIC.IDA55_MOMDEM.xmatch-map.tsv"
WITHDRAWN = HERE / "out" / "release-maps" / "MAGIC.IDA55_MOMDEM.withdrawn.tsv"
DUMP_DEM = Path("J:/STU_DASM/IDA55_MOMDEM/MAGIC-pre-xmatch-20261223.idb.ida55-functions.json")
DUMP_131 = Path("J:/STU_DASM/IDA55_MOM131")


def byte_sim(a: int, routine: str) -> str:
    """The difflib ratio of the two functions' bytes (dumps read once)."""
    import json
    from difflib import SequenceMatcher
    if not hasattr(byte_sim, "fns"):
        byte_sim.fns = {"DEM": {int(f["start_linear"], 16): f for f in json.load(open(DUMP_DEM))["functions"]}}
        for exe in ("WIZARDS", "MAGIC"):
            byte_sim.fns[exe] = {int(f["start_linear"], 16): f for f in
                                 json.load(open(DUMP_131 / f"{exe}.idb.ida55-functions.json"))["functions"]}
    _, exe, start = routine.split(".")
    x, y = byte_sim.fns["DEM"].get(a), byte_sim.fns[exe].get(int(start, 16))
    if not x or not y:
        return ""
    return f"{SequenceMatcher(None, bytes.fromhex(x['bytes_hex']), bytes.fromhex(y['bytes_hex']), autojunk=False).ratio():.2f}"


def read(path: Path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE))


def main() -> int:
    pairs = {}
    for r in [r for f in PAIRS for r in read(f)]:
        pairs.setdefault((int(r["demo_addr"], 16), r["routine"]), r)
    held = read(HELD) if HELD.exists() else []
    withdrawn = {(int(v["demo_addr"], 16), v["routine"]) for v in held if v["verdict"] == "withdraw"}
    taken_demo, taken_131 = set(), set()
    for r in read(LEDGER / "releases.tsv"):
        if r["release"] == "IDA55_MOMDEM" and r["how"] != "xmatch" and \
                (int(r["addr"], 16), r["routine"]) not in withdrawn:
            taken_demo.add(int(r["addr"], 16))
            taken_131.add(r["routine"])
    rows, seen_d, seen_r, tally, refused = [], set(), set(), Counter(), []
    for v in [v for f in REVIEW for v in read(f)] + [dict(h, held="1") for h in held]:
        tally[v["verdict"] + (" (held)" if v.get("held") else "")] += 1
        if v["verdict"] != "accept":
            continue
        a, rt = int(v["demo_addr"], 16), v["routine"]
        p = pairs.get((a, rt)) or {"score": "", "margin": "", "byte_sim": ""}
        assert v.get("held") or pairs.get((a, rt)), (v["demo_addr"], rt)
        if not p["byte_sim"]:
            p = dict(p, byte_sim=byte_sim(a, rt))
        assert v["code"] in ("same", "changed"), v
        why = ("demo function already placed" if a in taken_demo else "1.31 routine already placed" if rt in taken_131
               else "demo function twice" if a in seen_d else "1.31 routine twice" if rt in seen_r else "")
        if why:
            refused.append((v["demo_addr"], rt, why))
            continue
        seen_d.add(a)
        seen_r.add(rt)
        _, exe, start = rt.split(".")
        rows.append({"linear_start": f"{a:X}", "program_131": exe, "start_131": start, "name_131": v["name_131"],
                     "how": "xmatch", "code": v["code"], "similarity": p["byte_sim"], "score": p["score"],
                     "margin": p["margin"]})
    rows.sort(key=lambda r: int(r["linear_start"], 16))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]) if rows else ["linear_start"], delimiter="\t",
                           lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    with open(WITHDRAWN, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["demo_addr", "routine"])
        for a, rt in sorted(withdrawn):
            w.writerow([f"{a:06X}", rt])
    print(f"withdrawn {len(withdrawn)}: {sorted((f'{a:X}', rt) for a, rt in withdrawn)}")
    print(f"review {dict(tally)}; wrote {len(rows)} pairs ({dict(Counter(r['code'] for r in rows))}) to {OUT}")
    for r in refused:
        print("refused", *r)
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(main())
