#!/usr/bin/env python3
"""Extend the Civizard functions that IDA ended early to their own epilogue (the ledger rule: a routine ends where the
compiler's code ends; extend a short copy, never trim the one with the epilogue).

Candidates: the functions run_civizard_add_functions.py made whose IDA end is before the Civizard repo's Ghidra end
(J:\\STU_DASM\\IDA55_CMK\\WIZARDS.functions-added-vs-ghidra.tsv). One is extended only when Ghidra's end is exactly
its last `jr ra` + delay slot and no IDA function starts between IDA's end and that end; otherwise it is listed and
left. The bytes between are made code, then SetFunctionEnd.

Runs on a copy of J:\\STU_DASM\\IDA55_CMK\\WIZARDS.idb (function_mesh/p6_apply.py run_step) and leaves the result as
WIZARDS.ends-extended.idb beside it, plus WIZARDS.ends-extended.tsv (address, old end, new end, outcome) from an
export of the copy. WIZARDS.idb is not touched.
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from function_mesh.p6_apply import dump, run_step, with_marker  # noqa: E402

CMK_DIR = Path(r"J:\STU_DASM\IDA55_CMK")
IDB = CMK_DIR / "WIZARDS.idb"
EXPORT = HERE / "out" / "release-name-sync" / "IDA55_CMK" / "WIZARDS" / "export" / "WIZARDS.idb.ida55-functions.json"
WORK = HERE / "out" / "civizard-extend-ends"
LABEL = "cmk-extend-ends"
JR_RA = 0x03E00008


def plan():
    raw = (CMK_DIR / "WIZARDS.EXE").read_bytes()
    base, image = struct.unpack_from("<I", raw, 0x18)[0], raw[0x800:]
    word = lambda a: struct.unpack_from("<I", image, a - base)[0]
    starts = sorted(int(f["start_linear"], 16) for f in json.loads(EXPORT.read_text(encoding="utf-8"))["functions"])
    todo, left = [], []
    for r in csv.DictReader((CMK_DIR / "WIZARDS.functions-added-vs-ghidra.tsv").open(encoding="utf-8"), delimiter="\t"):
        if r["outcome"] != "made, end differs":
            continue
        a = int(r["addr"], 16)
        ida_end, g_end = a + int(r["ida_size"]), a + int(r["ghidra_size"])
        if g_end <= ida_end:
            left.append((a, ida_end, g_end, "Ghidra's end is not later"))
            continue
        jr = [x for x in range(a, g_end, 4) if word(x) == JR_RA]
        if not jr or jr[-1] + 8 != g_end:
            left.append((a, ida_end, g_end, "Ghidra's end is not this function's last jr ra + delay slot"))
        elif any(ida_end <= s < g_end for s in starts):
            left.append((a, ida_end, g_end, "an IDA function starts in between"))
        else:
            todo.append((a, ida_end, g_end))
    return todo, left


def idc(todo) -> str:
    body = "\n".join(
        f"    attempted = attempted + 1;\n"
        f"    for ( ea = 0x{e:08X}; ea < 0x{g:08X}; ea = ea + 4 ) {{ if ( !isCode(GetFlags(ea)) ) MakeCode(ea); }}\n"
        f"    if ( SetFunctionEnd(0x{a:08X}, 0x{g:08X}) && GetFunctionAttr(0x{a:08X}, FUNCATTR_END) == 0x{g:08X} ) ok = ok + 1;\n"
        f'    else Message("refused,%08X\\n", 0x{a:08X});'
        for a, e, g in todo)
    return f"""#include <idc.idc>
static main()
{{
    auto ok, attempted;
    auto ea;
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
    todo, left = plan()
    print(f"{len(todo)} to extend, {len(left)} left as they are")
    for a, e, g, why in left:
        print(f"  left {a:08X}: {why}")
    out = CMK_DIR / "WIZARDS.ends-extended.idb"
    if out.exists() and not args.dry_run:
        raise SystemExit(f"HALT: {out} exists")
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    work_idb = WORK / "WIZARDS.idb"
    shutil.copy2(IDB, work_idb)
    result = run_step(work_idb, with_marker(idc(todo), LABEL), WORK / "1-extend", LABEL, args.dry_run,
                      args.timeout_seconds)
    if args.dry_run:
        return 0
    shutil.copy2(result, out)
    d = json.loads(dump(result, WORK / "export", False).read_text(encoding="utf-8"))
    ends = {int(f["start_linear"], 16): int(f["end_linear"], 16) for f in d["functions"]}
    lines = ["addr\told_end\tnew_end\toutcome"]
    done = 0
    for a, e, g in todo:
        got = ends.get(a)
        done += got == g
        lines.append(f"{a:08X}\t{e:08X}\t{got or 0:08X}\t" + ("extended" if got == g else "not extended"))
    lines += [f"{a:08X}\t{e:08X}\t{e:08X}\tleft: {why}" for a, e, g, why in left]
    (CMK_DIR / "WIZARDS.ends-extended.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"extended {done} of {len(todo)}; {len(d['functions'])} functions now; {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
