"""P2: run every source parser over a project and vote (FUNCTION_MESH_PLAN.md P2).

For each project (function_mesh.c_extract.PROJECTS):
  in/name-snapshots/<project>/<project>_c_functions.tsv           one row per definition, which parsers found it
  in/name-snapshots/<project>/<project>_c_functions.tsv.manifest.json
  out/function-mesh/<project>.extractor-disagreements.md          every row some applicable parser missed or placed
                                                                  differently, grouped by pattern

Voting: definitions are grouped by (file, name); within a group, lines within LINE_SLACK of each other are one
definition (a parser may report the line of the return type rather than the name). A parser "applies" to a file when
it can read that kind of file (no rx_line / tree-sitter for assembly; libclang only when it was run).

  python -I function_mesh/p2_extract.py [--project remom mom131 moo1 moo2] [--libclang]
Powered by Claude."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from function_mesh import c_extract as cx  # noqa: E402

LINE_SLACK = 2
COLUMNS = ["file", "name", "kind", "line", "end", "verdict", "voters", "missing", "flags"] + list(cx.EXTRACTORS)
# verdict: agreed   every applicable parser found it
#          majority two or more did (the rest are the disagreement report's subject)
#          single   one parser only: suspect (e.g. rx_brace taking Watcom __based(...) data for a function)


def applicable(path_rel: str, ran: List[str]) -> List[str]:
    """The extractors that can read this file and were run. Powered by Claude."""
    asm = path_rel.lower().endswith(".asm")
    return [e for e in ran if not (asm and e in ("rx_line", "tree_sitter", "libclang"))]


def vote(found: Dict[str, List[cx.Def]], ran: List[str], dead: Optional[Dict[str, set]] = None) -> List[Dict]:
    """Merge the parsers' lists into one row per definition, recording who found it where. A definition inside
    `#if 0` (dead: {file: lines}) is flagged "if0"; ctags skips such code by design, so its absence there is not a
    miss. Powered by Claude."""
    dead = dead or {}
    groups: Dict[tuple, List[tuple]] = defaultdict(list)          # (file, name) -> [(line, extractor, def)]
    for ext, defs in found.items():
        for d in defs:
            groups[(d.file, d.name)].append((d.line, ext, d))
    rows = []
    for (file, name), hits in groups.items():
        hits.sort(key=lambda h: (h[0], h[1]))
        clusters: List[List[tuple]] = []
        for h in hits:
            if clusters and h[0] - clusters[-1][-1][0] <= LINE_SLACK and h[1] not in {x[1] for x in clusters[-1]}:
                clusters[-1].append(h)
            else:
                clusters.append([h])
        for cl in clusters:
            by = {ext: d for _, ext, d in cl}
            lines = Counter(d.line for d in by.values())
            prefer = by.get("ctags") or by.get("tree_sitter") or by.get("libclang")
            line = prefer.line if prefer and lines[prefer.line] == max(lines.values()) else lines.most_common(1)[0][0]
            ends = Counter(d.end for d in by.values() if d.end)
            app = applicable(file, ran)
            in_if0 = line in dead.get(file, ())
            if in_if0:
                app = [e for e in app if e not in ("ctags", "libclang")]
            missing = [e for e in app if e not in by]
            flags = ["if0"] if in_if0 else []
            if len(lines) > 1:
                flags.append("line-differs")
            if len(ends) > 1:
                flags.append("end-differs")
            row = {"file": file, "name": name, "kind": next(iter(by.values())).kind, "line": line,
                   "end": ends.most_common(1)[0][0] if ends else "",
                   "verdict": "agreed" if not missing else ("majority" if len(by) >= 2 else "single"),
                   "voters": len(by),
                   "missing": ",".join(missing), "flags": ",".join(flags)}
            for e in cx.EXTRACTORS:
                row[e] = (by[e].line if e in by else "") if e in app else "-"
            rows.append(row)
    rows.sort(key=lambda r: (r["file"], r["line"], r["name"]))
    # the same name defined twice in one file (e.g. #if alternatives) is worth seeing
    seen = Counter((r["file"], r["name"]) for r in rows)
    for r in rows:
        if seen[(r["file"], r["name"])] > 1:
            r["flags"] = ",".join(filter(None, [r["flags"], "defined-twice"]))
    return rows


def tree_hash(project: cx.Project, paths: List[Path]) -> str:
    """sha256 over (relative path, file sha256) of the parsed files: identifies a tree without git. Powered by Claude."""
    h = hashlib.sha256()
    for p in paths:
        h.update(project.rel(p).encode() + b"\0" + hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


def git_commit(root: Path) -> Optional[str]:
    """HEAD commit, with "-dirty" when the work tree has changes; None outside git. Powered by Claude."""
    try:
        head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    dirty = subprocess.run(["git", "-C", str(root), "status", "--porcelain"], capture_output=True, text=True).stdout
    return head + ("-dirty" if dirty.strip() else "")


def versions(ran: List[str]) -> Dict[str, str]:
    """Versions of the parsers that ran. Powered by Claude."""
    v = {}
    if "ctags" in ran:
        v["ctags"] = cx.ctags_version()
    if "tree_sitter" in ran:
        v["tree_sitter"] = f"tree-sitter {importlib.metadata.version('tree-sitter')}, " \
                           f"tree-sitter-c {importlib.metadata.version('tree-sitter-c')}"
    if "libclang" in ran:
        v["libclang"] = f"libclang {importlib.metadata.version('libclang')}"
    return v


def write_tsv(rows: List[Dict], path: Path) -> None:
    """Rows as TSV with COLUMNS. Powered by Claude."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(COLUMNS) + "\n")
        for r in rows:
            f.write("\t".join(str(r.get(c, "")) for c in COLUMNS) + "\n")


def write_report(project: cx.Project, rows: List[Dict], found: Dict[str, List[cx.Def]], ran: List[str],
                 ts_errors: Dict[str, List[int]], path: Path, examples: int = 12) -> None:
    """The disagreement report: counts, then each pattern of missing parsers / flags with examples. Powered by Claude."""
    agree = [r for r in rows if not r["missing"] and not r["flags"]]
    out = [f"# {project.name}: source parser disagreements", "",
           f"Generated by `function_mesh/p2_extract.py` from `{project.root}`. See FUNCTION_MESH_PLAN.md, P2.", "",
           "| Parser | Definitions found |", "|---|---|"]
    out += [f"| {e} | {len(found.get(e, []))} |" for e in ran]
    out += ["", f"Merged definitions: **{len(rows)}**; every applicable parser agrees on **{len(agree)}**; "
                f"disagreements: **{len(rows) - len(agree)}**.", "",
            "Verdicts: " + ", ".join(f"{v} {n}" for v, n in Counter(r["verdict"] for r in rows).most_common()) + ".",
            "",
            "Only rx_brace and ctags read assembly, so an assembly PROC one of them misses is `single` without "
            "being suspect: ctags' Asm parser drops some `NAME PROC USES ...` lines.", ""]
    if "libclang" in ran:
        from function_mesh.clang_extract import CONFIG, DOS_DEFINES
        cfg = CONFIG[project.name]
        defs = [d for d in cfg["defines"] if d not in DOS_DEFINES]
        out += [f"libclang evaluates `#if` as one build: `-std={cfg['std']}`, defines `{' '.join(defs) or '(none)'}`, "
                "on a Windows host. A libclang-only miss is code outside that build (another platform or "
                "configuration), not a parser fault. ctags skips `#if 0` by design, so `if0` rows do not count "
                "against it.", ""]
    patterns: Dict[str, List[Dict]] = defaultdict(list)
    for r in rows:
        if r["missing"] or r["flags"]:
            label = []
            if r["missing"]:
                label.append("missed by " + r["missing"])
            if r["flags"]:
                label.append(r["flags"])
            patterns["; ".join(label)].append(r)
    for label, rs in sorted(patterns.items(), key=lambda kv: -len(kv[1])):
        out += [f"## {label} ({len(rs)})", ""]
        for r in rs[:examples]:
            seen = ", ".join(f"{e} {r[e]}" for e in ran if r[e] not in ("", "-"))
            out.append(f"- `{r['file']}:{r['line']}` **{r['name']}** ({seen})")
        if len(rs) > examples:
            out.append(f"- ... {len(rs) - examples} more (filter the TSV on `missing` / `flags`)")
        out.append("")
    bad = {f: ls for f, ls in ts_errors.items() if ls}
    if bad:
        out += [f"## tree-sitter parse errors after the shim ({len(bad)} files)", "",
                "A function next to an error may be missing from tree_sitter's list.", ""]
        out += [f"- `{f}`: lines {', '.join(map(str, ls[:8]))}" for f, ls in sorted(bad.items())]
        out.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out), encoding="utf-8")


def run_project(name: str, use_libclang: bool, snap_root: Path, report_root: Path) -> Dict:
    """Extract, vote, write the snapshot, manifest and report for one project; return its summary. The source root is
    the registry's (function_mesh/registry.json projects.<name>.root), so the mesh and the snapshot read the same
    tree. Powered by Claude."""
    from dataclasses import replace
    project = cx.PROJECTS[name]
    reg = json.loads((Path(__file__).resolve().parent / "registry.json").read_text(encoding="utf-8"))
    root = reg.get("projects", {}).get(name, {}).get("root")
    if root:
        project = replace(project, root=Path(root))
    paths = project.files()
    ran = ["rx_brace", "rx_line", "ctags", "tree_sitter"]
    found = cx.run_extractors(project, paths, ran)
    clang_report: Dict = {}
    if use_libclang:
        from function_mesh import clang_extract
        found["libclang"] = clang_extract.extract(project, paths, clang_report)
        ran.append("libclang")
    dead = {project.rel(p): cx.if0_lines(p.read_bytes()) for p in paths if not cx.is_asm(p)}
    rows = vote(found, ran, dead)
    ts_errors = {project.rel(p): cx.tree_sitter_errors(p) for p in paths}
    snap = snap_root / name / f"{name}_c_functions.tsv"
    write_tsv(rows, snap)
    summary = {"project": name, "root": str(project.root), "commit": git_commit(project.root),
               "tree_sha256": tree_hash(project, paths), "taken": datetime.now().astimezone().isoformat(timespec="seconds"),
               "folders": project.folders, "exclude": project.exclude, "files": len(paths),
               "parsers": versions(ran), "found": {e: len(found[e]) for e in ran}, "definitions": len(rows),
               "all_agree": sum(1 for r in rows if not r["missing"] and not r["flags"]),
               "in_if0": sum(1 for r in rows if "if0" in r["flags"]),
               "tree_sitter_error_files": sum(1 for v in ts_errors.values() if v)}
    if clang_report:
        summary["libclang_stand_in_headers"] = clang_report.get("stand_in_headers", [])
        summary["libclang_fatal_files"] = clang_report.get("fatal", {})
    (snap.parent / (snap.name + ".manifest.json")).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    write_report(project, rows, found, ran, ts_errors, report_root / f"{name}.extractor-disagreements.md")
    return summary


def main(argv=None) -> int:
    """Run P2 for the chosen projects and print one line each. Powered by Claude."""
    ap = argparse.ArgumentParser(description="P2: source function lists by several parsers, voted.")
    ap.add_argument("--project", nargs="*", default=list(cx.PROJECTS), choices=list(cx.PROJECTS))
    ap.add_argument("--libclang", action="store_true", help="also run libclang (needs per-project configuration)")
    ap.add_argument("--snapshots", default=str(ROOT / "in" / "name-snapshots"))
    ap.add_argument("--reports", default=str(ROOT / "out" / "function-mesh"))
    args = ap.parse_args(argv)
    for name in args.project:
        s = run_project(name, args.libclang, Path(args.snapshots), Path(args.reports))
        print(f"{name:7} files {s['files']:4}  definitions {s['definitions']:5}  all agree {s['all_agree']:5}  "
              f"found {s['found']}  tree-sitter error files {s['tree_sitter_error_files']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
