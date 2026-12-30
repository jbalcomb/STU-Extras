#!/usr/bin/env python3
"""The routines with no name, by kind, from the ledger: names resolved through the accepted same pairs
(ledger_check.resolve), so a copy that takes its name from its pair (MAGIC's OVERLAY.LIB routines from WIZARDS) is
named, not counted here. Never a bare "unnamed" count:

  library   compiler / library code with no public name, by library (the note's module, or the release's library)
  empty     a one-byte routine (a lone ret / retf) with no name
  held      SimTex code SimTex_Styles holds (note "tier-3 review: held")
  code      other SimTex code with no name (not read yet)
  stubs     overlay stubs: named after their target by the apply step, counted apart

  C:/Python314/python.exe -B run_unnamed_report.py [--ledger DIR] [--list N]
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from function_mesh.ledger_build import LEDGER, NAME_COLS, PAIR_COLS, ROUTINE_COLS  # noqa: E402
from function_mesh.ledger_check import read, resolve  # noqa: E402

# the library of a release-only library routine whose note names none
RELEASE_LIBRARY = {"IDA55_SL": "Microsoft C 6.00 runtime (MLIBCE; QuickC 2.50's places the same code)",
                   "IDA55_CMK": "Psy-Q runtime"}
MODULE = re.compile(r"^(?:in (.+?)|(between .+?)), no (?:symbol|public)$")


def library_of(r) -> str:
    m = MODULE.match(r["note"])
    if m:
        return m.group(1) or m.group(2)
    rel = r["routine"].split("@")[1].split(".")[0] if "@" in r["routine"] else ""
    return RELEASE_LIBRARY.get(rel, r["note"] or "library (none given)")


def size(r) -> int:
    try:
        return int(r["ref_end"], 16) - int(r["ref_addr"], 16)
    except ValueError:
        return -1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ledger", type=Path, default=LEDGER)
    ap.add_argument("--list", type=int, default=0, help="routines listed per line (default none)")
    args = ap.parse_args(argv)
    errors: list = []
    routines = read(args.ledger / "routines.tsv", ROUTINE_COLS, errors)
    pairs = read(args.ledger / "pairs.tsv", PAIR_COLS, errors)
    names = read(args.ledger / "names.tsv", NAME_COLS, errors)
    if errors:
        print("\n".join(errors))
        return 1
    G, _members, best = resolve(routines, pairs, names)
    lines = defaultdict(list)           # (exe, kind, detail) -> routines
    stubs = Counter()
    for r in routines:
        exe = r["routine"].split(".")[1]
        if r["kind"] == "stub":
            stubs[exe] += 1
            continue
        if best.get(G.find(r["routine"])):
            continue
        if size(r) == 1:
            key = (exe, "empty", "one-byte return")
        elif r["kind"] == "library":
            key = (exe, "library", library_of(r))
        elif r["note"].startswith("tier-3 review: held"):
            key = (exe, "held", "SimTex_Styles holds it")
        else:
            key = (exe, "code", "not read yet")
        lines[key].append(r["routine"])
    exes = list(dict.fromkeys(r["routine"].split(".")[1] for r in routines))
    order = {"library": 0, "empty": 1, "held": 2, "code": 3}
    for exe in exes:
        rows = sorted((k for k in lines if k[0] == exe), key=lambda k: (order[k[1]], k[2]))
        if not rows:
            continue
        print(f"{exe}  (stubs: {stubs[exe]}, named after their target)")
        for k in rows:
            keys = lines[k]
            print(f"  {k[1]:8s} {len(keys):5d}  {k[2]}")
            for key in keys[:args.list]:
                print(f"                   {key}")
    total = Counter(k[1] for k, v in lines.items() for _ in v)
    print("total: " + ", ".join(f"{k} {total[k]}" for k in sorted(total, key=order.get)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
