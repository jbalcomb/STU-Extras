"""Drift check: a target's names against the resolved ledger names (SimTex_Styles\\ledger\\README.md "Apply step
and drift check"). Writes nothing in the target.

    C:/Python314/python.exe -B function_mesh/ledger_drift.py [--ledger DIR] [--out DIR] [--list N]

Targets so far:
  moo1_130  C:\\STU\\devel\\moo1_130\\re\\function_index.tsv (one row per ledger routine the source defines: routine,
            tag, name, basis, file, line, mom_tags) and re\\name_map.tsv (its renames); format in its
            docs\\LEDGER_SYNC.txt.

Per target it reports:
  unknown     a target routine key the ledger doesn't have (an address frame or export mismatch)
  drift       the ledger names the routine's group, the target uses another name
  stale       the target says it carries the ledger name (basis 1/2/3), but the ledger now has another or none
  tags        the target's MoM tags against the remom_ids of the MoM routines in the routine's ledger group
  renames     a name_map row whose new name isn't the target's name now (a later rename not logged)
  local       the target's own names for groups with no ledger name: SimTex_Styles' proposals, never applied
Output: --out/<target>.drift.tsv (one row per finding) and the counts on stdout. Exit 1 on unknown, drift or stale.
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from function_mesh.ledger_build import LEDGER, NAME_COLS, PAIR_COLS, ROUTINE_COLS, order  # noqa: E402
from function_mesh.ledger_check import read, resolve  # noqa: E402

MOO1_130 = Path("C:/STU/devel/moo1_130")
OUT = ROOT / "out" / "ledger-drift"
COLS = ["routine", "finding", "target_name", "ledger_name", "ledger_tier", "detail", "where"]


def read_tsv(path: Path) -> List[Dict[str, str]]:
    """Rows of a TSV with one header line."""
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def moo1_130(G, members, best, by_key) -> List[Dict[str, str]]:
    """moo1_130's function index and rename log against the ledger."""
    index = read_tsv(MOO1_130 / "re" / "function_index.tsv")
    out = []
    now = {}
    for r in index:
        k = r["routine"]
        where = f"{r['file']}:{r['line']}"
        now[k] = r["name"]
        row = {"routine": k, "target_name": r["name"], "ledger_name": "", "ledger_tier": "", "detail": "",
               "where": where}
        if k not in by_key:
            out.append({**row, "finding": "unknown"})
            continue
        g = G.find(k)
        win = best.get(g)
        if win:
            row.update(ledger_name=win["name"], ledger_tier=win["tier"])
        if win and win["name"] != r["name"]:
            out.append({**row, "finding": "drift" if r["basis"] == "local" else "stale",
                        "detail": f"target basis {r['basis']}"})
        elif not win and r["basis"] != "local":
            out.append({**row, "finding": "stale", "detail": f"target basis {r['basis']}; the ledger has no name"})
        elif not win:
            out.append({**row, "finding": "local"})
        # MoM tags: only where the ledger's MoM members carry remom_ids
        words = r["mom_tags"].split()
        theirs = {f"{words[i]} {words[i + 1]}" for i in range(0, len(words) - 1, 2)}
        mom = [m for m in members[g] if by_key[m]["game"] == "MOM"]
        ours = {by_key[m]["remom_id"] for m in mom if by_key[m]["remom_id"]}
        if theirs and not mom:
            out.append({**row, "finding": "tags", "detail": f"target {sorted(theirs)}; no MoM routine in the group"})
        elif mom and not theirs:
            out.append({**row, "finding": "tags", "detail": f"target none; {len(mom)} MoM routine(s) in the group "
                                                            f"{sorted(ours)}"})
        elif mom and (ours - theirs or len(theirs) != len(mom)):
            out.append({**row, "finding": "tags", "detail": f"target {sorted(theirs)}; group {len(mom)} MoM "
                                                            f"routine(s), remom_ids {sorted(ours)}"})
    last = {}
    for r in read_tsv(MOO1_130 / "re" / "name_map.tsv"):
        if r["kind"] == "function":
            last[r["routine"]] = r
    for k, r in last.items():
        if k in now and now[k] != r["new_name"]:
            out.append({"routine": k, "finding": "renames", "target_name": now[k], "ledger_name": "",
                        "ledger_tier": "", "where": f"name_map {r['commit']}",
                        "detail": f"name_map's last rename gives {r['new_name']}"})
    return out


TARGETS = {"moo1_130": moo1_130}


def main(argv=None) -> int:
    """Check every target; exit 1 on unknown, drift or stale."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ledger", type=Path, default=LEDGER)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--list", type=int, default=8, help="examples per finding")
    args = ap.parse_args(argv)
    E: List[str] = []
    routines = read(args.ledger / "routines.tsv", ROUTINE_COLS, E)
    pairs = read(args.ledger / "pairs.tsv", PAIR_COLS, E)
    names = read(args.ledger / "names.tsv", NAME_COLS, E)
    if E:
        print("\n".join(E))
        return 1
    G, members, best = resolve(routines, pairs, names)
    by_key = {r["routine"]: r for r in routines}
    args.out.mkdir(parents=True, exist_ok=True)
    bad = 0
    for name, fn in TARGETS.items():
        rows = sorted(fn(G, members, best, by_key), key=lambda r: (r["finding"], order(r["routine"])))
        path = args.out / f"{name}.drift.tsv"
        with path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, COLS, delimiter="\t", lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        counts = Counter(r["finding"] for r in rows)
        print(f"{name}: {dict(sorted(counts.items()))} -> {path}")
        shown = defaultdict(int)
        for r in rows:
            if r["finding"] == "local" or shown[r["finding"]] >= args.list:
                continue
            shown[r["finding"]] += 1
            print(f"  {r['finding']:8} {r['routine']}  {r['target_name']} / {r['ledger_name']}  {r['detail']}  "
                  f"{r['where']}")
        bad += sum(counts[f] for f in ("unknown", "drift", "stale"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
