#!/usr/bin/env python3
"""Clear IDA's wrong "does not return" flag (FUNC_NORET) in Civizard's WIZARDS.idb, and extend the functions it cut
short.

IDA 5.5's psx analysis set FUNC_NORET on nearly every function (1,453 of 1,460), and after a call to a function with
that flag IDA stops the caller. The flag is cleared on every function whose code returns: a `jr ra` inside its
extent (the Civizard repo's Ghidra extent where Ghidra has the same start, else IDA's). Functions with no `jr ra`
keep the flag.

A function that ends right after a call to a function that returns (flag set or not) is extended, by the epilogue rule (extend a short copy to
its own epilogue): only when Ghidra's end is exactly its last `jr ra` + delay slot and no IDA function starts in
between. Others are listed and left. A piece of the same function that IDA kept as a separate tail inside that
range is folded back first (IDA won't extend a function over its own tail); bytes in between are made code.

Runs on a copy of J:\\STU_DASM\\IDA55_CMK\\WIZARDS.idb (function_mesh/p6_apply.py run_step); the result is
WIZARDS.noreturn-fixed.idb beside it, with WIZARDS.noreturn-fixed.tsv: every function whose end or flag changed,
from an export of the copy. WIZARDS.idb is not touched. No address moves, no name is written.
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
GHIDRA = Path(r"J:\claudeprojects\civizard\cmk\re\current\WIZARDS\functions.tsv")
WORK = HERE / "out" / "civizard-fix-noreturn"
LABEL = "cmk-fix-noreturn"
JR_RA = 0x03E00008
FUNC_NORET = 0x1


def plan(export: Path = EXPORT):
    raw = (CMK_DIR / "WIZARDS.EXE").read_bytes()
    base, image = struct.unpack_from("<I", raw, 0x18)[0], raw[0x800:]
    word = lambda a: struct.unpack_from("<I", image, a - base)[0] if 0 <= a - base <= len(image) - 4 else 0
    fns = {int(f["start_linear"], 16): f for f in json.loads(export.read_text(encoding="utf-8"))["functions"]}
    starts = sorted(fns)
    ghidra = {int(r["entry"], 16): int(r["size"]) for r in csv.DictReader(GHIDRA.open(encoding="utf-8"), delimiter="\t")
              if "::" not in r["entry"]}
    end = {a: int(f["end_linear"], 16) for a, f in fns.items()}
    returns = set()
    for a in fns:
        extent = a + ghidra[a] if a in ghidra else end[a]
        if any(word(x) == JR_RA for x in range(a, extent, 4)):
            returns.add(a)
    clear = sorted(a for a in returns if fns[a]["flags"] & FUNC_NORET)
    cleared = returns                               # a caller cut at a call to any of these is extended
    extend, left = [], []
    for a in starts:
        e = end[a]
        w = word(e - 8)
        if w >> 26 != 3:
            continue
        target = ((e - 4) & 0xF0000000) | ((w & 0x3FFFFFF) << 2)
        if target not in cleared:
            continue
        g = a + ghidra[a] if a in ghidra else None
        jr = [x for x in range(a, g, 4) if word(x) == JR_RA] if g else []
        if g is None:
            left.append((a, e, "no Ghidra function at this start"))
        elif g <= e:
            left.append((a, e, "Ghidra's end is not later"))
        elif not jr or jr[-1] + 8 != g:
            left.append((a, e, "Ghidra's end is not this function's last jr ra + delay slot"))
        elif any(e <= s < g for s in starts):
            left.append((a, e, "an IDA function starts in between"))
        else:
            extend.append((a, e, g))
    return fns, clear, extend, left


def idc(clear, extend) -> str:
    flags = "\n".join(f"    SetFunctionFlags(0x{a:08X}, GetFunctionFlags(0x{a:08X}) & ~{FUNC_NORET});" for a in clear)
    ends = "\n".join(
        f"    attempted = attempted + 1;\n"
        f"    for ( ea = 0x{e:08X}; ea < 0x{g:08X}; ea = ea + 4 ) {{\n"
        f"      if ( GetFunctionAttr(ea, FUNCATTR_START) == 0x{a:08X} && GetFchunkAttr(ea, FUNCATTR_START) != 0x{a:08X} )\n"
        f"        RemoveFchunk(0x{a:08X}, GetFchunkAttr(ea, FUNCATTR_START));\n"
        f"      if ( !isCode(GetFlags(ea)) && !isTail(GetFlags(ea)) ) MakeCode(ea);\n"
        f"    }}\n"
        f"    if ( SetFunctionEnd(0x{a:08X}, 0x{g:08X}) ) ok = ok + 1; else Message(\"refused,%08X\\n\", 0x{a:08X});"
        for a, e, g in extend)
    return f"""#include <idc.idc>
static main()
{{
    auto ok, attempted;
    auto ea;
    Batch(1);
    ok = 0; attempted = 0;
{flags}
{ends}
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
    ap.add_argument("--idb", type=Path, default=IDB, help="Database to start from (copied). Default: WIZARDS.idb")
    ap.add_argument("--export", type=Path, default=EXPORT, help="Its export. Default: WIZARDS.idb's")
    ap.add_argument("--out", type=Path, default=CMK_DIR / "WIZARDS.noreturn-fixed.idb")
    ap.add_argument("--work", type=Path, default=WORK)
    args = ap.parse_args(argv)
    fns, clear, extend, left = plan(args.export)
    print(f"clear the flag on {len(clear)}; extend {len(extend)}; leave {len(left)}")
    out, work = args.out, args.work
    if out.exists() and not args.dry_run:
        raise SystemExit(f"HALT: {out} exists")
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    work_idb = work / "WIZARDS.idb"
    shutil.copy2(args.idb, work_idb)
    result = run_step(work_idb, with_marker(idc(clear, extend), LABEL), work / "1-fix", LABEL, args.dry_run,
                      args.timeout_seconds)
    if args.dry_run:
        return 0
    shutil.copy2(result, out)
    after = {int(f["start_linear"], 16): f for f in
             json.loads(dump(result, work / "export", False).read_text(encoding="utf-8"))["functions"]}
    planned = {a: g for a, _e, g in extend}
    why = {a: r for a, _e, r in left}
    lines = ["addr\told_end\tnew_end\told_flags\tnew_flags\toutcome"]
    counts = {}
    for a in sorted(set(fns) | set(after)):
        b, f = fns.get(a), after.get(a)
        if b and f and b["end_linear"] == f["end_linear"] and b["flags"] == f["flags"] and a not in why \
                and a not in planned:
            continue
        if not b:
            outcome = "new function"
        elif not f:
            outcome = "function gone"
        elif a in planned:
            outcome = "extended" if int(f["end_linear"], 16) == planned[a] else "not extended"
        elif a in why:
            outcome = "left: " + why[a]
        elif b["end_linear"] != f["end_linear"]:
            outcome = "end moved by IDA"
        else:
            outcome = "flag cleared"
        counts[outcome.split(":")[0]] = counts.get(outcome.split(":")[0], 0) + 1
        lines.append(f"{a:08X}\t{b['end_linear'] if b else ''}\t{f['end_linear'] if f else ''}\t"
                     f"{hex(b['flags']) if b else ''}\t{hex(f['flags']) if f else ''}\t{outcome}")
    out.with_suffix(".tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    still = sum(1 for a in clear if a in after and after[a]["flags"] & FUNC_NORET)
    print(f"{len(after)} functions now; " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))
          + f"; flag back on {still} of {len(clear)}; {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
