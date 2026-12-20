"""The ledger's rename list for moo2-source (C:/claudeprojects/masteroforion2/moo2-source, read-only from here):
every function the project defines whose name isn't its routine's ledger name. Nothing is written in the project;
the list is for its owner.

Input: in/project-name-maps/moo2.ORION2.name-map.tsv (run_project_name_maps.py: the project's definitions tied to
ORION2 addresses by the function mesh). The name expected is the ledger's plain C name: C statics of different
modules may share a name, so the __MODULE form of the IDBs is not used.

Output: out/ledger-apply/moo2-source.renames.tsv (project_file, project_line, project_name, ledger_name, routine,
tier) and the count on stdout.

  C:/Python314/python.exe -B run_moo2_source_rename_list.py
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from function_mesh.ledger_build import LEDGER, NAME_COLS, PAIR_COLS, ROUTINE_COLS  # noqa: E402
from function_mesh.ledger_check import read, resolve  # noqa: E402

MAP = ROOT / "in" / "project-name-maps" / "moo2.ORION2.name-map.tsv"
OUT = ROOT / "out" / "ledger-apply" / "moo2-source.renames.tsv"


def main() -> int:
    E = []
    routines = read(LEDGER / "routines.tsv", ROUTINE_COLS, E)
    G, _members, best = resolve(routines, read(LEDGER / "pairs.tsv", PAIR_COLS, E), read(LEDGER / "names.tsv", NAME_COLS, E))
    if E:
        print("\n".join(E))
        return 1
    keys = {r["routine"] for r in routines}
    out, same, unknown = [], 0, 0
    with MAP.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            k = f"MOO2.ORION2.{int(r['ida_address'].split(':')[-1], 16):06X}"
            if k not in keys:
                unknown += 1
                continue
            n = best.get(G.find(k))
            if not n or n["name"] == r["project_name"]:
                same += 1
                continue
            out.append([r["project_file"], r["project_line"], r["project_name"], n["name"], k, n["tier"]])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["project_file", "project_line", "project_name", "ledger_name", "routine", "tier"])
        w.writerows(sorted(out))
    print(f"moo2-source: {len(out)} renames, {same} same or unnamed, {unknown} not in the ledger -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
