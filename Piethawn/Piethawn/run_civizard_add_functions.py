#!/usr/bin/env python3
"""Make IDA functions in Civizard's WIZARDS.fresh.idb where the Civizard repo has a MoM pair in the main EXE but IDA's
auto-analysis made no function, at the start the repo's Ghidra project gives (re/current/WIZARDS/functions.tsv).

Only addresses outside every IDA function. Each is MakeCode + MakeFunction(addr, BADADDR); IDA decides the end. An
address IDA can't make code or a function at is left alone and listed. No address is moved, no name is written.

Runs on a copy (function_mesh/p6_apply.py run_step); the result is left as
J:\\STU_DASM\\IDA55_CMK\\WIZARDS.functions-added.idb, beside WIZARDS.fresh.idb, which is not touched. Then it exports
the copy and writes J:\\STU_DASM\\IDA55_CMK\\WIZARDS.functions-added.tsv: address, Ghidra's size, IDA's size, outcome.
"""

from __future__ import annotations

import argparse
import bisect
import csv
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from function_mesh.p6_apply import run_step, with_marker, dump  # noqa: E402

CMK_DIR = Path(r"J:\STU_DASM\IDA55_CMK")
FRESH = CMK_DIR / "WIZARDS.fresh.idb"
EXPORT = HERE / "out" / "release-name-sync" / "IDA55_CMK" / "WIZARDS" / "fresh-export" / "WIZARDS.idb.ida55-functions.json"
CIV_RE = Path(r"J:\claudeprojects\civizard\cmk\re")
WORK = HERE / "out" / "civizard-add-functions"
LABEL = "cmk-add-functions"


def targets():
    """(address, Ghidra size) of each main-EXE pair outside every IDA function."""
    fns = sorted((int(f["start_linear"], 16), int(f["end_linear"], 16))
                 for f in json.loads(EXPORT.read_text(encoding="utf-8"))["functions"])
    starts = [s for s, _e in fns]
    ghidra = {int(r["entry"], 16): int(r["size"]) for r in
              csv.DictReader((CIV_RE / "current" / "WIZARDS" / "functions.tsv").open(encoding="utf-8"), delimiter="\t")
              if "::" not in r["entry"]}
    out = []
    for line in (CIV_RE / "wizards_names_mom.tsv").open(encoding="utf-8"):
        f = line.rstrip("\n").split("\t")
        if not f[0] or f[0].startswith("#") or "::" in f[0]:
            continue
        a = int(f[0], 16)
        i = bisect.bisect_right(starts, a) - 1
        if a in starts or (i >= 0 and fns[i][0] < a < fns[i][1]) or a not in ghidra:
            continue
        out.append((a, ghidra[a]))
    return sorted(set(out))


def idc(rows) -> str:
    body = "\n".join(
        f'    attempted = attempted + 1; MakeCode(0x{a:08X}); '
        f'if ( MakeFunction(0x{a:08X}, BADADDR) ) {{ ok = ok + 1; Message("made,%08X,%08X\\n", 0x{a:08X}, '
        f'GetFunctionAttr(0x{a:08X}, FUNCATTR_END)); }} else Message("refused,%08X\\n", 0x{a:08X});'
        for a, _s in rows)
    return f"""#include <idc.idc>
static main()
{{
    auto ok, attempted;
    Batch(1);
    ok = 0; attempted = 0;
{body}
    Wait();
    if ( !SaveBase("", 0) ) {{ Message("{LABEL}-save-failed\\n"); Batch(0); Exit(2); }}
    Message("{LABEL}-saved\\n");
    Batch(0);
    Exit(0);
}}
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--timeout-seconds", type=int, default=1800)
    args = ap.parse_args(argv)
    rows = targets()
    print(f"{len(rows)} functions to make")
    if WORK.exists():
        shutil.rmtree(WORK)
    work_idb = WORK / "WIZARDS.idb"
    WORK.mkdir(parents=True)
    shutil.copy2(FRESH, work_idb)
    result = run_step(work_idb, with_marker(idc(rows), LABEL), WORK / "1-make", LABEL, args.dry_run,
                      args.timeout_seconds)
    if args.dry_run:
        return 0
    out = CMK_DIR / "WIZARDS.functions-added.idb"
    if out.exists():
        raise SystemExit(f"HALT: {out} exists")
    shutil.copy2(result, out)
    d = json.loads(dump(result, WORK / "export", False).read_text(encoding="utf-8"))
    ida = {int(f["start_linear"], 16): int(f["end_linear"], 16) - int(f["start_linear"], 16) for f in d["functions"]}
    lines = ["addr\tghidra_size\tida_size\toutcome"]
    made = 0
    for a, size in rows:
        if a in ida:
            made += 1
        lines.append(f"{a:08X}\t{size}\t{ida.get(a, '')}\t" +
                     ("made" if a in ida and ida[a] == size else "made, end differs" if a in ida else "refused"))
    (CMK_DIR / "WIZARDS.functions-added.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"made {made} of {len(rows)}; {len(d['functions'])} functions now; {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
