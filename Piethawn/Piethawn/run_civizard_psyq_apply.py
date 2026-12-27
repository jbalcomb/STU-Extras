#!/usr/bin/env python3
"""Write run_civizard_psyq_names.py's Psy-Q names into Civizard's WIZARDS.idb, on a copy.

    C:/Python314/python.exe -B run_civizard_psyq_apply.py [--dry-run] [--stamp YYYYMMDD]

From in/library-names/IDA55_CMK.WIZARDS.psyq-names.tsv, the rows whose action is
  create   MakeCode + MakeFunction(address, BADADDR) (IDA decides the end), then the name; made from the highest
           address down, so a new function stops at the next one;
  rename   the name over IDA's sub_ / nullsub_;
  differs  the name over IDA's FLIRT name (a later SDK's name, or a wrong guess) - the 3.4 object matches byte for
           byte.
same, alias, inside and conflict rows are left alone. A name the SDK gives to more than one address (a static
function of several objects: LIBETC's memclr in INTR, INTR_DMA, INTR_VB) or that IDA already has at another address
(LIBGPU SYS.OBJ's static memset, the public memset being the BIOS stub IDA named) gets its object's name as a
suffix: memclr_INTR, memclr_INTR_DMA, memclr_INTR_VB, memset_SYS, memcpy_ISO9660 (the public name stays plain). A row
the database already has is skipped, so a rerun writes only what is new. A name IDA's FLIRT left as a plain label elsewhere (not at a function start: LIBSND's four SsUt*VVol at
8013DA50.., LIBGTE's AverageSZ4 inside NormalClip; the 3.3 / 3.4 bytes match only at the table's address) is cleared
there first and logged (label-cleared).

The IDC runs on a copy (function_mesh/p6_apply.py run_step); the copy is dumped and checked name by name; then
J:\\STU_DASM\\IDA55_CMK\\WIZARDS.idb and its dump are kept as WIZARDS-pre-psyq-<stamp>.idb (+ dump) and the result
takes their place. Writes out/civizard-psyq/results.tsv: address, name, action, outcome.
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from function_mesh.p6_apply import run_step, with_marker, dump  # noqa: E402

CMK_DIR = Path(r"J:\STU_DASM\IDA55_CMK")
IDB = CMK_DIR / "WIZARDS.idb"
DUMP = CMK_DIR / "WIZARDS.idb.ida55-functions.json"
TABLE = HERE / "in" / "library-names" / "IDA55_CMK.WIZARDS.psyq-names.tsv"
WORK = HERE / "out" / "civizard-psyq"
LABEL = "cmk-psyq-names"
APPLY = ("create", "rename", "differs")


def plan():
    """(rows to write, rows given an object suffix, rows the database already has)."""
    rows = [dict(r) for r in csv.DictReader(TABLE.open(encoding="utf-8"), delimiter="\t") if r["action"] in APPLY]
    fns = json.loads(DUMP.read_text(encoding="utf-8"))["functions"]
    held = {f["name"]: int(f["start_linear"], 16) for f in fns}
    at = {int(f["start_linear"], 16): f["name"] for f in fns}
    count = Counter(r["name"] for r in rows)
    out, dup, done = [], [], []
    for r in rows:
        a = int(r["address"], 16)
        if count[r["name"]] > 1 or held.get(r["name"], a) != a:
            # a static the SDK names like another function: <name>_<object> (memclr_INTR_VB, memset_SYS)
            r["name"] = f"{r['name']}_{Path(r['object']).stem}"
            dup.append(r)
            if held.get(r["name"], a) != a:
                raise SystemExit(f"HALT: {r['name']} is already at {held[r['name']]:08X}")
        if at.get(a) == r["name"]:
            done.append(r)
        else:
            out.append(r)
    return out, dup, done


def idc(rows) -> str:
    made = [r for r in rows if r["action"] == "create"]
    lines = []
    for r in sorted(made, key=lambda r: -int(r["address"], 16)):
        a = int(r["address"], 16)
        lines.append(f'    MakeCode(0x{a:08X}); if ( !MakeFunction(0x{a:08X}, BADADDR) ) '
                     f'Message("refused,%08X\\n", 0x{a:08X});')
    for r in rows:
        a = int(r["address"], 16)
        lines.append(f'    attempted = attempted + 1; '
                     f'at = LocByName("{r["name"]}"); '
                     f'if ( at != BADADDR && at != 0x{a:08X} && GetFunctionAttr(at, FUNCATTR_START) != at ) '
                     f'{{ Message("label-cleared,{r["name"]},%08X\\n", at); MakeNameEx(at, "", SN_NOWARN); }} '
                     f'if ( GetFunctionAttr(0x{a:08X}, FUNCATTR_START) != 0x{a:08X} ) Message("no-function,%08X\\n", 0x{a:08X}); '
                     f'else if ( MakeNameEx(0x{a:08X}, "{r["name"]}", SN_NOWARN) ) ok = ok + 1; '
                     f'else Message("rename-failed,%08X,{r["name"]}\\n", 0x{a:08X});')
    body = "\n".join(lines)
    return f"""#include <idc.idc>
static main()
{{
    auto ok, attempted;
    auto at;
    Batch(1);
    ok = 0; attempted = 0;
{body}
    Wait();
    Message("{LABEL}: %d of %d named\\n", ok, attempted);
    if ( !SaveBase("", 0) ) {{ Message("{LABEL}-save-failed\\n"); Batch(0); Exit(2); }}
    Message("{LABEL}-saved\\n");
    Batch(0);
    Exit(0);
}}
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--stamp", default="")
    ap.add_argument("--timeout-seconds", type=int, default=1800)
    args = ap.parse_args(argv)
    rows, dup, done = plan()
    print(f"{len(rows)} to write: " + ", ".join(f"{k} {v}" for k, v in sorted(Counter(r['action'] for r in rows).items()))
          + f"; {len(done)} already in the database; object suffixes: "
          + ", ".join(f"{r['address']} {r['name']}" for r in dup))
    if not rows:
        return 0
    if not args.dry_run and not args.stamp:
        raise SystemExit("--stamp is required (the backup's date)")
    backup = CMK_DIR / f"WIZARDS-pre-psyq-{args.stamp}.idb"
    if not args.dry_run and backup.exists():
        raise SystemExit(f"HALT: {backup} exists")
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    work_idb = WORK / "WIZARDS.idb"
    shutil.copy2(IDB, work_idb)
    result = run_step(work_idb, with_marker(idc(rows), LABEL), WORK / "1-names", LABEL, args.dry_run,
                      args.timeout_seconds)
    if args.dry_run:
        return 0
    new_dump = dump(result, WORK / "export", False)
    got = {int(f["start_linear"], 16): f["name"] for f in json.loads(new_dump.read_text(encoding="utf-8"))["functions"]}
    lines, tally = ["address\tname\taction\toutcome"], Counter()
    for r in rows:
        a = int(r["address"], 16)
        out = "done" if got.get(a) == r["name"] else f"not done (IDA: {got.get(a, 'no function')})"
        tally[out == "done"] += 1
        lines.append(f"{r['address']}\t{r['name']}\t{r['action']}\t{out}")
    (WORK / "results.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"checked: {tally[True]} done, {tally[False]} not done -> {WORK / 'results.tsv'}")
    if tally[False]:
        print("not swapped: see results.tsv")
        return 1
    shutil.copy2(IDB, backup)
    shutil.copy2(DUMP, Path(str(backup) + ".ida55-functions.json"))
    shutil.copy2(result, IDB)
    shutil.copy2(new_dump, DUMP)
    print(f"swapped: {IDB} (was kept as {backup.name})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
