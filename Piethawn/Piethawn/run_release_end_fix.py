#!/usr/bin/env python3
"""Extend release-IDB functions that IDA ended short to the compiler's end (pop ... / retf), on work copies only.

A routine's end is what the compiler emitted. For each fix: the function must start at `start`; the byte before
`end` must be retf (CB) and `end` must hold the next routine's push bp (55); every name strictly inside the new range
past the function's current end must have no references (IDA's stray labels on misread bytes), and is removed. The
bytes from `undef` (where IDA's misread begins) to `end` are undefined, the function end is set, and they are made
code again. A dump of the copy checks each function's new end.

  C:/Python314/python.exe -B run_release_end_fix.py [--dry-run]

Writes the copy under out/function-mesh/end-fix/<code>-<stamp>/ and a results TSV for swap_end_fix_idbs.py.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from function_mesh.p6_apply import dump, run_step, with_marker  # noqa: E402

OUT = ROOT / "out" / "function-mesh" / "end-fix"
# code, IDB, (start, undef, end) linear; the round-5 code read of Draw_Mastery_Start_Flic (SimTex_Styles accepted)
FIXES = [
    ("WZD101", Path("J:/STU_DASM/IDA55_MOM101/WIZARDS.idb"), [(0xB3EF3, 0xB3F2F, 0xB3F6F)]),
    ("WZD110", Path("J:/STU_DASM/IDA55_MOM110/WIZARDS.idb"), [(0xB7B76, 0xB7BB2, 0xB7BF2)]),
]


def idc(label: str, fixes) -> str:
    calls = "\n".join(f"    ok = ok + fix({s:#x}, {u:#x}, {e:#x});" for s, u, e in fixes)
    return f"""#include <idc.idc>

static fix(s, u, e)
{{
    auto ea, n;
    if ( GetFunctionAttr(s, FUNCATTR_START) != s ) {{ Message("not-start,%a\\n", s); return 0; }}
    if ( Byte(e - 1) != 0xCB || Byte(e) != 0x55 ) {{ Message("not-epilogue,%a,%a\\n", s, e); return 0; }}
    if ( GetFunctionAttr(e, FUNCATTR_START) != BADADDR && GetFunctionAttr(e, FUNCATTR_START) != e )
        {{ Message("end-owned,%a\\n", e); return 0; }}
    for ( ea = u; ea < e; ea = ea + 1 ) {{
        n = GetTrueName(ea);
        if ( n != "" && ea != s ) {{
            if ( RfirstB(ea) != BADADDR || DfirstB(ea) != BADADDR ) {{ Message("name-referenced,%s,%a\\n", n, ea); return 0; }}
            Message("name-removed,%s,%a\\n", n, ea);
            MakeNameEx(ea, "", SN_NOWARN);
        }}
    }}
    MakeUnknown(u, e - u, DOUNK_SIMPLE);
    if ( !SetFunctionEnd(s, e) ) {{ Message("end-failed,%a\\n", s); return 0; }}
    for ( ea = u; ea < e; ) {{
        if ( !MakeCode(ea) ) {{ Message("code-failed,%a\\n", ea); return 0; }}
        ea = ea + ItemSize(ea);
    }}
    if ( GetFunctionAttr(s, FUNCATTR_END) != e ) {{ Message("end-differs,%a,%a\\n", s, GetFunctionAttr(s, FUNCATTR_END)); return 0; }}
    Message("fixed,%a,%a\\n", s, e);
    return 1;
}}

static main(void)
{{
    auto ok, attempted;
    ok = 0; attempted = {len(fixes)};
    Batch(1);
{calls}
    Message("{label}-summary,planned={len(fixes)},fixed=%d\\n", ok);
    if ( ok != attempted ) {{ Message("{label}-incomplete\\n"); Batch(0); Exit(3); }}
    if ( !SaveBase("", 0) ) {{ Message("{label}-save-failed\\n"); Batch(0); Exit(2); }}
    Message("{label}-saved\\n");
    Batch(0);
    Exit(0);
}}
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    results = []
    for code, idb, fixes in FIXES:
        label = f"{code.lower()}-endfix"
        work = OUT / f"{code}-{stamp}"
        try:
            result = run_step(idb, with_marker(idc(label, fixes), label), work / "1-endfix", label, args.dry_run, 1800)
        except RuntimeError as e:
            print(f"{code}: FAILED: {e}")
            continue
        if args.dry_run:
            continue
        try:
            new_dump = dump(result, work / "verify", False)
        except Exception as e:
            print(f"{code}: dump failed ({e}); check {work / 'verify'} by hand")
            new_dump = work / "verify" / f"{idb.stem}.idb.ida55-functions.json"
        ok = 0
        if new_dump.exists():
            fs = {int(f["start_linear"], 16): int(f["end_linear"], 16) for f in json.loads(new_dump.read_text())["functions"]}
            for s, _u, e in fixes:
                print(f"{code} {s:X}: end {fs.get(s, 0):X} (want {e:X})")
                ok += fs.get(s) == e
        results.append({"code": code, "idb": str(idb), "result": str(result), "done": str(ok), "planned": str(len(fixes)),
                        "dump": str(idb) + ".ida55-functions.json", "new_dump": str(new_dump)})
    if results:
        path = OUT / f"results-release-{stamp}.tsv"
        with path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, list(results[0]), delimiter="\t", lineterminator="\n")
            w.writeheader()
            w.writerows(results)
        print("results:", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
