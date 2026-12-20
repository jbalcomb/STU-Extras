"""Apply a reviewed ReMoM rename list (SimTex_Styles/review/ReMoM-Renames-<date>.tsv) to ReMoM's C.

Every row is checked first: its remom_name must still define a function in its file (ReMoM's lines move, so the
file and the name are the match, not the line), no two rows may share an old or a new name, and a new name may
already appear in the code only where it is itself being renamed away (a chain) or in a comment. All renames happen in
one pass over each file, so chains need no order. A word that is part of a file name (LBX_Load.h, a path) is left.

Files: ReMoM's tracked and untracked C/C++ sources (.c .h .cpp .hpp .cc .inc .asm .def), not ext/ (third-party code)
and not doc/ (doc/@MoO2/ORION2.asm is MoO2's disassembly, under MoO2's names). Bytes outside the renamed words are
kept as they are (line endings, encoding).

Every changed file's previous bytes go to out/ledger-apply/remom-<stamp>/backup/<path>, the diff to
remom-<stamp>/renames.diff, and the names written to out/ledger-apply/remom.applied.tsv (the record the drift check
needs to tell a stale name from a ReMoM edit).

  C:/Python314/python.exe -B run_remom_apply.py [--list FILE] [--remom DIR] [--dry-run]
"""

from __future__ import annotations

import argparse
import csv
import difflib
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIST = ROOT.parents[1] / "SimTex_Styles" / "review" / "ReMoM-Renames-2026-12-18.tsv"
REMOM = Path("C:/STU/devel/ReMoM")
OUT = ROOT / "out" / "ledger-apply"
EXTS = (".c", ".h", ".cpp", ".hpp", ".cc", ".inc", ".asm", ".def")
SKIP_TOP = {"ext", "doc"}
WORD = re.compile(rb"[A-Za-z_][A-Za-z0-9_]*")
COMMENT = re.compile(rb"//[^\n]*|/\*.*?\*/", re.S)
FILE_NAME = re.compile(rb"\.[A-Za-z]")         # LBX_Load.h, LBX_Load.c: a file name, not the function


def sources(remom: Path):
    """ReMoM's C/C++ sources, tracked and untracked (not ignored), outside ext/ and doc/."""
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=remom, capture_output=True,
                         text=True, check=True).stdout.split("\n")
    return sorted({f for f in out if f.lower().endswith(EXTS) and f.split("/")[0] not in SKIP_TOP
                   and (remom / f).is_file()})


def check(rows, remom: Path, files):
    """Errors that stop the apply."""
    E = []
    for col in ("remom_name", "new_name"):
        for n, c in Counter(r[col] for r in rows).items():
            if c > 1:
                E.append(f"{col} {n} is on {c} rows")
    olds = {r["remom_name"] for r in rows}
    for r in rows:
        p = remom / r["file"]
        if not p.is_file():
            E.append(f"{r['file']}: no such file ({r['remom_name']})")
        elif not re.search(rb"(?<![A-Za-z0-9_])" + re.escape(r["remom_name"].encode()) + rb"\s*\(", p.read_bytes()):
            E.append(f"{r['file']}: {r['remom_name']} isn't there")
    news = {r["new_name"].encode() for r in rows if r["new_name"] not in olds}
    for f in files:
        code = COMMENT.sub(b" ", (remom / f).read_bytes())
        for w in set(WORD.findall(code)) & news:
            E.append(f"{f}: {w.decode()} is already in the code")
    return E


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Apply a reviewed ReMoM rename list to ReMoM's C.")
    ap.add_argument("--list", type=Path, default=LIST)
    ap.add_argument("--remom", type=Path, default=REMOM)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    with args.list.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    files = sources(args.remom)
    E = check(rows, args.remom, files)
    if E:
        print("\n".join(E))
        print(f"{len(E)} errors; nothing written")
        return 1
    ren = {r["remom_name"].encode(): r["new_name"].encode() for r in rows}
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    base = OUT / f"remom-{stamp}"
    hits, changed, diff = Counter(), [], []
    for f in files:
        p = args.remom / f
        old = p.read_bytes()

        def sub(m):
            w = m.group(0)
            if w in ren and not FILE_NAME.match(old, m.end()) and old[m.start() - 1:m.start()] not in (b"/", b"\\"):
                hits[w] += 1
                return ren[w]
            return w
        new = WORD.sub(sub, old)
        if new == old:
            continue
        changed.append(f)
        a, b = old.decode("latin-1").splitlines(True), new.decode("latin-1").splitlines(True)
        diff.extend(difflib.unified_diff(a, b, f"a/{f}", f"b/{f}", n=0))
        if not args.dry_run:
            bk = base / "backup" / f
            bk.parent.mkdir(parents=True, exist_ok=True)
            bk.write_bytes(old)
            p.write_bytes(new)
    unused = [r["remom_name"] for r in rows if hits[r["remom_name"].encode()] == 0]
    print(f"{len(rows)} renames, {sum(hits.values())} words in {len(changed)} files"
          f"{' (dry run)' if args.dry_run else ''}")
    for n in unused:
        print(f"  never found: {n}")
    base.mkdir(parents=True, exist_ok=True)
    (base / "renames.diff").write_text("".join(diff), encoding="latin-1")
    (base / "files.txt").write_text("\n".join(changed) + "\n", encoding="utf-8")
    if not args.dry_run:
        rec = OUT / "remom.applied.tsv"
        new_rec = not rec.is_file()
        with rec.open("a", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh, delimiter="\t", lineterminator="\n")
            if new_rec:
                w.writerow(["stamp", "list", "file", "tags", "routines", "old_name", "new_name", "words"])
            for r in rows:
                w.writerow([stamp, args.list.name, r["file"], r["tags"], r["routines"], r["remom_name"],
                            r["new_name"], hits[r["remom_name"].encode()]])
    print(f"diff: {base / 'renames.diff'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
