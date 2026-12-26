#!/usr/bin/env python3
"""run_civizard_fix_noreturn.py for the code overlays' IDBs (run_civizard_overlays.py): clear IDA's wrong "does not
return" flag on every overlay function whose code returns, and extend a function IDA stopped right after a call to
one, to the end the Civizard repo's Ghidra project gives (its last jr ra + delay slot). Same rules, the overlay's
bytes and Ghidra's ov_<STEM>_<n>:: starts in place of WIZARDS.EXE's. Passes repeat until nothing more extends.

Each pass runs on a copy; the result replaces J:\\STU_DASM\\IDA55_CMK\\<STEM>.idb, the original kept as
<STEM>-pre-ends.idb (with its dump), and <STEM>.ends-extended.tsv lists every function whose end or flag changed.
No address moves, no name is written.

  C:/Python314/python.exe -B run_civizard_overlay_fix_ends.py [--only COMBAT ...] [--dry-run]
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
from run_civizard_fix_noreturn import FUNC_NORET, GHIDRA, JR_RA, idc  # noqa: E402
from run_civizard_overlays import CMK_DIR, overlays  # noqa: E402
from swap_end_fix_idbs import ida_running  # noqa: E402

WORK = HERE / "out" / "civizard-overlay-fix-ends"
LABEL = "cmk-fix-noreturn"


def plan(o, export: Path):
    data = o["bin"].read_bytes()
    base = o["base_i"]
    word = lambda a: struct.unpack_from("<I", data, a - base)[0] if 0 <= a - base <= len(data) - 4 else 0
    fns = {int(f["start_linear"], 16): f for f in json.loads(export.read_text(encoding="utf-8"))["functions"]
           if f["segment"] == "TEXT"}
    starts = sorted(fns)
    tag = f"ov_{o['stem']}_{o['entry']}::"
    ghidra = {int(r["entry"].split("::")[1], 16): int(r["size"])
              for r in csv.DictReader(GHIDRA.open(encoding="utf-8"), delimiter="\t") if r["entry"].startswith(tag)}
    end = {a: int(f["end_linear"], 16) for a, f in fns.items()}
    returns = {a for a in fns if any(word(x) == JR_RA for x in range(a, a + ghidra[a] if a in ghidra else end[a], 4))}
    clear = sorted(a for a in returns if fns[a]["flags"] & FUNC_NORET)
    extend = []
    for a in starts:
        e = end[a]
        w = word(e - 8)
        if w >> 26 != 3 or (((e - 4) & 0xF0000000) | ((w & 0x3FFFFFF) << 2)) not in returns or a not in ghidra:
            continue
        g = a + ghidra[a]
        jr = [x for x in range(a, g, 4) if word(x) == JR_RA]
        if g > e and jr and jr[-1] + 8 == g and not any(e <= s < g for s in starts):
            extend.append((a, e, g))
    return fns, clear, extend


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--timeout-seconds", type=int, default=1800)
    args = ap.parse_args(argv)
    for o in overlays():
        stem = o["stem"]
        if args.only and stem not in args.only:
            continue
        idb, js = CMK_DIR / f"{stem}.idb", CMK_DIR / f"{stem}.idb.ida55-functions.json"
        first = {int(f["start_linear"], 16): f for f in json.loads(js.read_text(encoding="utf-8"))["functions"]
                 if f["segment"] == "TEXT"}
        cur_idb, cur_js, passes = idb, js, 0
        while True:
            _fns, clear, extend = plan(o, cur_js)
            if not extend and (passes or not clear):
                break
            passes += 1
            print(f"{stem} pass {passes}: clear {len(clear)}, extend {len(extend)}")
            if args.dry_run:
                break
            work = WORK / stem / f"pass{passes}"
            if work.exists():
                shutil.rmtree(work)
            work.mkdir(parents=True)
            shutil.copy2(cur_idb, work / idb.name)
            cur_idb = run_step(work / idb.name, with_marker(idc(clear, extend), LABEL), work / "1-fix", LABEL, False,
                               args.timeout_seconds)
            try:
                cur_js = dump(cur_idb, work / "export", False)
            except Exception:
                cur_js = work / "export" / (idb.name + ".ida55-functions.json")
                if not cur_js.is_file():
                    raise
        if not passes or args.dry_run:
            print(f"{stem}: nothing to change" if not passes else "")
            continue
        if ida_running():
            raise SystemExit("HALT: IDA is running")
        keep = CMK_DIR / f"{stem}-pre-ends.idb"
        if keep.exists():
            raise SystemExit(f"HALT: {keep} exists")
        shutil.copy2(idb, keep)
        shutil.copy2(js, CMK_DIR / f"{stem}-pre-ends.idb.ida55-functions.json")
        shutil.copy2(cur_idb, idb)
        shutil.copy2(cur_js, js)
        after = {int(f["start_linear"], 16): f for f in json.loads(js.read_text(encoding="utf-8"))["functions"]
                 if f["segment"] == "TEXT"}
        lines = ["addr\told_end\tnew_end\told_flags\tnew_flags"]
        for a in sorted(set(first) | set(after)):
            b, f = first.get(a), after.get(a)
            if b and f and b["end_linear"] == f["end_linear"] and b["flags"] == f["flags"]:
                continue
            lines.append(f"{a:08X}\t{b['end_linear'] if b else ''}\t{f['end_linear'] if f else ''}\t"
                         f"{hex(b['flags']) if b else ''}\t{hex(f['flags']) if f else ''}")
        (CMK_DIR / f"{stem}.ends-extended.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"{stem}: {passes} pass(es), {len(lines) - 1} functions changed; {len(after)} functions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
