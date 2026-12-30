#!/usr/bin/env python3
"""MoO1 release functions made where IDA had left a reference routine's code outside any function (the MoO1 1.3 /
1.2 / 1993 beta OVERLAY.LIB slots, patch-function-fix-16.tsv): each placed on its 1.3 routine when its code is the
same (ledger_build's shape: instructions with addresses blanked). The Part E address maps were made before these
functions existed, so they have no row for them.

Reads the spec rows (release, exe, action split, start, note "... (1.3 <addr>)") and each release's function dump
(J:/STU_DASM/<release>/<EXE>.idb.ida55-functions.json). Writes out/release-maps/moo1.gap-map.tsv (routine, release,
exe, linear_start, how "code compare", code "same", similarity); a row whose code differs is reported, not written.
ledger_build reads it.

  C:/Python314/python.exe -B run_moo1_gap_map.py
"""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from function_mesh.ledger_build import DASM, REF, disasm, shape  # noqa: E402

SPECS = (ROOT / "out" / "release-maps" / "patch-function-fix-16.tsv",)
OUT = ROOT / "out" / "release-maps" / "moo1.gap-map.tsv"
REF_ADDR = re.compile(r"\(1\.3 ([0-9A-F]{6})\)")
COLS = ["routine", "release", "exe", "linear_start", "how", "code", "similarity"]


def functions(path: Path):
    return {int(f["start_linear"], 16): f for f in json.loads(path.read_text(encoding="utf-8"))["functions"]}


def main() -> int:
    refs = {exe: functions(REF[("MOO1", exe)][0]) for exe in ("ORION", "STARMAP")}
    rows, bad = [], []
    for spec in SPECS:
        with spec.open(encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                m = REF_ADDR.search(r["note"])
                if r["action"] != "split" or not m:
                    continue
                exe, a, a130 = r["exe"], int(r["start"], 16), int(m.group(1), 16)
                fn = functions(DASM / r["release"] / f"{exe}.idb.ida55-functions.json").get(a)
                ref = refs[exe].get(a130)
                if fn is None or ref is None:
                    bad.append(f"{r['release']} {exe} {a:06X}: no function" + ("" if ref else f" at 1.3 {a130:06X}"))
                    continue
                if shape(disasm(bytes.fromhex(fn["bytes_hex"]), 16)) != shape(disasm(bytes.fromhex(ref["bytes_hex"]), 16)):
                    bad.append(f"{r['release']} {exe} {a:06X}: code differs from 1.3 {a130:06X}")
                    continue
                rows.append({"routine": f"MOO1.{exe}.{a130:06X}", "release": r["release"], "exe": exe,
                             "linear_start": f"{a:06X}", "how": "code compare", "code": "same", "similarity": ""})
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, COLS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows -> {OUT}")
    for b in bad:
        print("  not placed:", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
