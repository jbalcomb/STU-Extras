"""Put IDB results made on work copies (run_epilogue_end_fix.py, run_ledger_apply_idb.py) in place of their IDBs.

For each (idb, result) row of the given results TSVs: refuse while any IDA process runs; refuse an IDB written after
its result was made (it changed since it was copied); keep the original beside it as <stem><suffix>.idb, -pre-endfix by default (never
overwriting an earlier one); then copy the result over the IDB and check the copy's bytes.

  C:/Python314/python.exe -B swap_end_fix_idbs.py out/function-mesh/end-fix/results-<stamp>.tsv ... [--suffix -pre-names] [--dry-run]

A results row is (code, idb, result, done, planned); the end fix writes done as "extended".
"""

from __future__ import annotations

import argparse
import csv
import filecmp
import shutil
import subprocess
import sys
from pathlib import Path


def ida_running() -> list:
    """IDA processes (idag, idaw, idaq) now running."""
    out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True).stdout
    return [r[0] for r in csv.reader(out.splitlines()) if r and r[0].lower().startswith(("idag", "idaw", "idaq"))]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Swap result IDBs into place, keeping the originals.")
    ap.add_argument("results", nargs="+", type=Path)
    ap.add_argument("--suffix", default="-pre-endfix", help="the kept original's name: <stem><suffix>.idb")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    running = ida_running()
    if running:
        print(f"IDA is running ({', '.join(running)}); close it first")
        return 1
    rows = []
    for path in args.results:
        with path.open(encoding="utf-8", newline="") as fh:
            rows += list(csv.DictReader(fh, delimiter="\t"))
    failed = 0
    for r in rows:
        idb, result = Path(r["idb"]), Path(r["result"])
        done = r.get("done", r.get("extended"))
        if done != r["planned"]:
            print(f"skip {idb}: only {done} of {r['planned']} changes took")
            failed += 1
            continue
        if idb.stat().st_mtime > result.stat().st_mtime:
            print(f"skip {idb}: written after its result {result} was made")
            failed += 1
            continue
        keep = idb.with_name(idb.stem + args.suffix + ".idb")
        if keep.exists():
            print(f"skip {idb}: {keep} already exists")
            failed += 1
            continue
        print(f"{idb}: original -> {keep.name}; {result} -> {idb.name}")
        if args.dry_run:
            continue
        shutil.copy2(idb, keep)
        shutil.copyfile(result, idb)
        if not filecmp.cmp(result, idb, shallow=False):
            print(f"  copy check failed for {idb}")
            failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
