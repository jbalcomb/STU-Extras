#!/usr/bin/env python3
"""
Name maps of the two rebuild projects: every function moo1_130 (MoO1 1.3 ORION / STARMAP) and moo2-source
(MoO2 1.31 ORION2) define, beside the name and address our IDA database gives the same code.

    c:/python314/python.exe -B run_project_name_maps.py [--mesh out/function-mesh/mesh]

Neither project is renamed from here (FUNCTION_MESH_PLAN.md: read-only toward the projects). The maps are for later:
once a project is finished and frozen, a copy of it can take our names (or ours take its names) from these rows.

Inputs: the function mesh's edges.tsv (project kind "match": the project's definition compiles to exactly these
bytes; file, line and name are the project's) and nodes.tsv (mesh level), and our current IDB dumps
(in/moo1/{orion,starmap}.idb.ida55-functions.json, in/moo2/ORION2.idb.ida55-functions.json), read through the mesh's
address converters (function_mesh/moo2_names.py ida_index), so a name changed in the IDB after the mesh run shows here.

Output: in/project-name-maps/<project>.<EXE>.name-map.tsv and README.md (counts). Columns:
  key            mesh key, <BIN>@<file offset>
  ida_address    our IDB's address (MoO1: the 1.3 IDB at paragraph 0; ORION2: LE linear)
  ida_name       our IDB's name now
  project_name   the name in the project's source
  same           y when the names agree: equal, or equal after Watcom's register-call `_` (ORION2's IDB holds
                 linker symbols, `main_`; moo2-source C names, `main`) or Borland's `_` prefix
  project_file, project_line   where the project defines it
  level          the mesh level of the function
  evidence       how the mesh tied the project definition to the bytes
Powered by Claude.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Sequence

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT))

from function_mesh import moo2_names as mn  # noqa: E402
from function_mesh.p0_check import REGISTRY  # noqa: E402

OUT = REPO_ROOT / "in" / "project-name-maps"
TARGETS = (("moo1", "ORI", "ORION"), ("moo1", "STM", "STARMAP"), ("moo2", "OR2", "ORION2"))


def read_tsv(path: Path) -> List[Dict[str, str]]:
    """Rows of a TSV with a header. Powered by Claude."""
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def same_name(ida: str, project: str) -> bool:
    """The names agree, allowing Watcom's trailing `_` and Borland's leading `_`. Powered by Claude."""
    if not ida or not project:
        return False
    # a shared static's module suffix (Update_Fields___COLBLDG) or IDA's own prefix (COLBOMB__Add_Fields_)
    ida = re.sub(r"__[A-Z0-9]+$", "", re.sub(r"^[A-Z0-9]+__(?=[A-Za-z])", "", ida))
    forms = {ida, ida.rstrip("_") if ida.endswith("_") else ida, ida[1:] if ida.startswith("_") else ida}
    return project in forms or ("_" + project) in forms or (project + "_") in forms


def build(mesh_dir: Path) -> Dict[str, Dict]:
    """Write the maps; returns counts per map. Powered by Claude."""
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))["binaries"]
    nodes = {r["key"]: r for r in read_tsv(mesh_dir / "nodes.tsv")}
    edges = defaultdict(list)
    for e in read_tsv(mesh_dir / "edges.tsv"):
        if e["kind"] == "match":
            edges[(e["binary"], e["project"])].append(e)
    OUT.mkdir(parents=True, exist_ok=True)
    counts = {}
    for project, code, exe in TARGETS:
        index, _ = mn.ida_index(code, registry[code])         # {file offset: current dump function}
        rows = []
        for e in sorted(edges[(code, project)], key=lambda e: int(e["key"].split("@")[1], 16)):
            off = int(e["key"].split("@")[1], 16)
            fn = index.get(off)
            ida_name = fn["name"] if fn else ""
            ida_addr = fn["linear"] if fn else mn.CONVS[code].from_file(off)
            rows.append({"key": e["key"], "ida_address": str(ida_addr), "ida_name": ida_name,
                         "project_name": e["name"], "same": "y" if same_name(ida_name, e["name"]) else "n",
                         "project_file": e["file"], "project_line": e["line"],
                         "level": nodes.get(e["key"], {}).get("level", ""), "evidence": e["evidence"]})
        out = OUT / f"{project}.{exe}.name-map.tsv"
        with out.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]) if rows else ["key"], delimiter="\t",
                               lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        c = Counter(r["same"] for r in rows)
        counts[out.name] = {"rows": len(rows), "same": c["y"], "differ": c["n"],
                            "no_ida_function": sum(1 for r in rows if not r["ida_name"])}
        print(f"{out}: {len(rows)} project functions, {c['y']} same name, {c['n']} differ")
    return counts


def write_readme(counts: Dict[str, Dict], mesh_dir: Path) -> None:
    """in/project-name-maps/README.md. Powered by Claude."""
    lines = ["# Project name maps", "",
             f"Built by Piethawn `run_project_name_maps.py` on {datetime.now():%Y-%m-%d %H:%M} from "
             f"`{mesh_dir.relative_to(REPO_ROOT).as_posix()}` and the current IDB dumps. See the script's docstring "
             "for the columns.", "",
             "| Map | Project functions | Same name | Differ | No IDA function there |", "|---|---|---|---|---|"]
    lines += [f"| {k} | {v['rows']} | {v['same']} | {v['differ']} | {v['no_ida_function']} |"
              for k, v in counts.items()]
    lines += ["", "Rows with `same` = n are the renames to make in a frozen copy of the project (or in our IDB), "
              "once the owner's naming is settled."]
    (OUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    """CLI. Powered by Claude."""
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mesh", type=Path, default=REPO_ROOT / "out" / "function-mesh" / "mesh")
    args = p.parse_args(argv)
    mesh_dir = args.mesh if args.mesh.is_absolute() else REPO_ROOT / args.mesh
    write_readme(build(mesh_dir), mesh_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
