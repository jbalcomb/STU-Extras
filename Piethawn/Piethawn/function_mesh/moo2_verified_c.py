"""MoM functions paired with MoO2 C that compiles to the original MoO2 bytes.

For every row of in/moo2-names/{WIZARDS,MAGIC}.moo2-names[.lineage|.review].tsv (a MoM function tied to a MoO2 routine), this
looks up whether moo2-source holds verified C for that routine:
  recovered          the routine's module is in src/RECOVERED.txt: the whole module compiles, links in place of the
                     original bytes, and the full EXE stays identical (registry identity_verified). The definition in
                     src/ at the snapshot's commit.
  routine-identical  the module is unfinished (its file is in trials/, listed in trials/PARKED.txt), but this routine
                     already compiles to the original bytes (moo2-source tools/routines.py -> in/moo2/routines.tsv;
                     names: function_mesh/moo2_drafts.py). The definition in trials/ at that commit.
  routine-differs    the module is unfinished and this routine does not compile to the original bytes yet
  none               no C for it in moo2-source
and puts the ReMoM definition beside it (by the row's procedure id, else by the MoM function's name when ReMoM has
exactly one definition of it).

  .venv\\Scripts\\python.exe -I function_mesh\\moo2_verified_c.py
Writes in/moo2-names/MoM.moo2-verified-c.tsv. Powered by Claude."""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from function_mesh.mesh import module_source, read_tsv  # noqa: E402
from function_mesh.p0_check import REGISTRY, resolve  # noqa: E402

EXES = ["WIZARDS", "MAGIC"]
SNAP = ROOT / "in" / "name-snapshots"
OUT = ROOT / "in" / "moo2-names" / "MoM.moo2-verified-c.tsv"
COLUMNS = ["exe", "key", "ida_start", "mom_name", "confidence", "remom_id", "remom_file", "remom_line",
           "moo2_module", "moo2_routine", "c_status", "moo2_commit", "moo2_file", "moo2_line"]


def c_name(symbol: str) -> str:
    """The C name of a Watcom linker symbol: register convention "Name_", cdecl "_Name". Powered by Claude."""
    if symbol.endswith("_"):
        return symbol[:-1]
    return symbol[1:] if symbol.startswith("_") else symbol


def manifest_commit(project: str) -> str:
    """The commit a name snapshot was taken at, short. Powered by Claude."""
    m = json.loads((SNAP / project / f"{project}_c_functions.tsv.manifest.json").read_text(encoding="utf-8"))
    return m["commit"][:7]


def main() -> int:
    """Build and write the pairing table. Powered by Claude."""
    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    entry = reg["binaries"]["OR2"]
    verified = bool(entry.get("identity_verified"))
    recovered = {l.strip().lower() for l in resolve(entry["recovered_modules"]).read_text(encoding="utf-8").splitlines()
                 if l.strip() and not l.startswith("#")}
    src_defs: Dict[tuple, List[dict]] = defaultdict(list)
    for r in read_tsv(SNAP / "moo2" / "moo2_c_functions.tsv"):
        if "if0" not in r["flags"]:
            src_defs[(r["file"].lower(), r["name"])].append(r)
    src_commit = manifest_commit("moo2")
    dr = entry["draft_routines"]
    drafts = {(r["module"].lower(), r["routine"]): r for r in read_tsv(resolve(dr["names"]))
              if r["status"] in ("identical", "differs")}
    remom_by_id = {r["id"]: r for r in read_tsv(SNAP / "remom" / "remom_index.tsv")}
    remom_by_name: Dict[str, List[dict]] = defaultdict(list)
    for r in read_tsv(SNAP / "remom" / "remom_c_functions.tsv"):
        if "if0" not in r["flags"]:
            remom_by_name[r["name"]].append(r)

    rows, seen = [], set()
    for exe in EXES:
        for suffix in ("", ".lineage", ".review"):
            for r in read_tsv(ROOT / "in" / "moo2-names" / f"{exe}.moo2-names{suffix}.tsv"):
                if (r["key"], r["moo2_symbol"]) in seen:       # an accepted LINEAGE row is in the main table too
                    continue
                seen.add((r["key"], r["moo2_symbol"]))
                module, routine = r["moo2_module"], c_name(r["moo2_symbol"])
                status, file, line, commit = "none", "", "", ""
                hits = src_defs.get((module_source(module).lower(), routine), [])
                d = drafts.get((module.lower(), routine))
                if verified and module.lower() in recovered and len(hits) == 1:
                    status, file, line, commit = "recovered", hits[0]["file"], hits[0]["line"], src_commit
                elif d:
                    status = "routine-identical" if d["status"] == "identical" else "routine-differs"
                    file, line, commit = d["draft"], d["line"], dr["commit"]
                rem = remom_by_id.get(r["remom_id"])
                if rem is None and len(remom_by_name.get(r["current_name"], [])) == 1:
                    rem = remom_by_name[r["current_name"]][0]
                rows.append({"exe": exe, "key": r["key"], "ida_start": r["ida_start"], "mom_name": r["current_name"],
                             "confidence": r["confidence"], "remom_id": r["remom_id"],
                             "remom_file": rem["file"] if rem else "", "remom_line": rem["line"] if rem else "",
                             "moo2_module": module, "moo2_routine": routine, "c_status": status,
                             "moo2_commit": commit, "moo2_file": file, "moo2_line": line})
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(COLUMNS) + "\n")
        for r in rows:
            f.write("\t".join(r[c] for c in COLUMNS) + "\n")
    for exe in EXES:
        for conf in ("MATCH", "LINEAGE", "review"):
            c = Counter(r["c_status"] for r in rows if r["exe"] == exe and r["confidence"].startswith(conf))
            print(f"{exe} {conf}: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())))
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
