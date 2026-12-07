"""MoO2 routines already byte-identical in moo2-source's parked game drafts, by name.

moo2-source's tools/routines.py (work/routines.tsv, copied to in/moo2/routines.tsv) compiles every draft in
trials/PARKED.txt and counts, per module, the routines identical to ORION2.EXE (wtry.py SAME or SAME (rel): equal
bytes with fixups masked, or differing only in rel32 displacements that reach the same routine + offset). It names
only the differing ones. This takes the identical ones as: the draft's function definitions (any of the mesh's C
extractors) that the module's debug info lists as code, minus the differing ones. Every module is checked against
routines.tsv's counts; the counts also include constant tables the compiler puts in the code segment (_orbit_consts),
which are code symbols but not functions, so they are counted here and listed with status "table".

  .venv\\Scripts\\python.exe -I function_mesh\\moo2_drafts.py
Reads registry binaries.OR2.draft_routines (counts, names, commit) and the moo2 project root (a git clone holding
that commit). Writes the names table: module, draft, routine (C name), line (in the draft at the commit), status
(identical / differs / table-identical / table-differs). Powered by Claude."""

from __future__ import annotations

import io
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Set

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from function_mesh import c_extract as cx  # noqa: E402
from function_mesh.p0_check import REGISTRY, resolve  # noqa: E402

COLUMNS = ["module", "draft", "routine", "line", "status"]


def game_code(debug_names: Path) -> Dict[str, Dict[str, str]]:
    """Per module (lower-case path): C name -> linker symbol, for every code symbol. Powered by Claude."""
    out: Dict[str, Dict[str, str]] = defaultdict(dict)
    for line in debug_names.read_text(encoding="utf-8").splitlines():
        f = line.split("\t")
        if len(f) >= 6 and f[2] == "code":
            out[f[4].lower()][f[1]] = f[5]
    return out


def draft_definitions(root: Path, commit: str, drafts: List[str]) -> Dict[str, Dict[str, int]]:
    """Function names each trials/ draft defines at the commit (union of the C extractors), each with its first
    definition line. Powered by Claude."""
    tar = subprocess.run(["git", "-C", str(root), "archive", commit, "trials"], capture_output=True, check=True).stdout
    with tempfile.TemporaryDirectory() as d:
        with tarfile.open(fileobj=io.BytesIO(tar)) as t:
            t.extractall(d, filter="data")
        proj = cx.Project("moo2-drafts", Path(d), ["trials"], [])
        found = cx.run_extractors(proj, [Path(d) / "trials" / x for x in drafts],
                                  ["rx_brace", "rx_line", "ctags", "tree_sitter"])
    defs: Dict[str, Dict[str, int]] = defaultdict(dict)
    for ds in found.values():
        for x in ds:
            d = defs[x.file[len("trials/"):]]
            d[x.name] = min(d.get(x.name, x.line), x.line)
    return defs


def build(counts: Path, debug_names: Path, root: Path, commit: str) -> List[Dict[str, str]]:
    """The names table; raises if a module's counts disagree with routines.tsv. Powered by Claude."""
    rows = [l.split("\t") for l in counts.read_text(encoding="utf-8").splitlines() if l.strip()]
    game = game_code(debug_names)
    defs = draft_definitions(root, commit, [r[1] for r in rows])
    out, bad = [], []
    for r in rows:
        mod, draft, same, total = r[0], r[1], int(r[2]), int(r[3])
        differ = set(r[6].split()) if len(r) > 6 else set()
        code = game[mod.lower()]
        fns = defs[draft].keys() & set(code)
        src = subprocess.run(["git", "-C", str(root), "show", f"{commit}:trials/{draft}"],
                             capture_output=True, check=True).stdout.decode("latin-1")
        # a code symbol that is no function: a table (no trailing "_" on the linker symbol) the draft defines
        tables = {c for c, sym in code.items() if not sym.endswith("_") and c not in fns
                  and re.search(r"\b%s\s*\[" % re.escape(c.lstrip("_")), src)}
        n_same = len(fns - differ) + len(tables - differ)
        n_total = len(fns) + len(tables)
        if (n_same, n_total) != (same, total):
            bad.append(f"{mod} {draft}: routines.tsv {same}/{total}, here {n_same}/{n_total}")
        for c in sorted(fns):
            out.append({"module": mod, "draft": f"trials/{draft}", "routine": c, "line": str(defs[draft][c]),
                        "status": "differs" if c in differ else "identical"})
        lines = src.splitlines()
        for c in sorted(tables):
            at = next((i + 1 for i, l in enumerate(lines)
                       if re.search(r"\b%s\s*\[" % re.escape(c.lstrip("_")), l)), "")
            out.append({"module": mod, "draft": f"trials/{draft}", "routine": c, "line": str(at),
                        "status": "table-differs" if c in differ else "table-identical"})
    if bad:
        raise SystemExit("counts disagree with routines.tsv:\n  " + "\n  ".join(bad))
    return out


def main() -> int:
    """Build and write the names table. Powered by Claude."""
    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    entry = reg["binaries"]["OR2"]
    dr = entry["draft_routines"]
    rows = build(resolve(dr["counts"]), resolve(entry["debug_names"]), Path(reg["projects"]["moo2"]["root"]),
                 dr["commit"])
    path = resolve(dr["names"])
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(COLUMNS) + "\n")
        for r in rows:
            f.write("\t".join(r[c] for c in COLUMNS) + "\n")
    st = defaultdict(int)
    for r in rows:
        st[r["status"]] += 1
    print(f"{len({r['module'] for r in rows})} modules agree with routines.tsv; " +
          ", ".join(f"{k} {v}" for k, v in sorted(st.items())) + f"; wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
