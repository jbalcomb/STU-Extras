#!/usr/bin/env python3
"""Borland's names for the overlay stub header: the _stub_descr struct of the MoM and MoO1 IDBs takes the field names
of the overlay header record in Turbo Pascal 7.01's SE.ASM, on work copies only.

    C:/Python314/python.exe -B run_stub_header_names.py [--only CODE ...] [--dry-run]

Every overlay stub segment starts with this 32-byte record (int 3Fh, then the fields), and its jump vectors follow
at 32 (stubNNN:0020, :0025, ...). IDA's own struct names the fields int_code, memswap, fileoff, codesize, relsize,
nentries, prevstub and a 16-byte workarea; SE.ASM's record (ovRecSize 32) has the same layout:

    0 ovSignature  2 ovSaveReturn  4 ovFilePos (dword)  8 ovCodeSize  10 ovFixupSize  12 ovJumpCount  14 ovLink
    16 ovSegment  18 ovRetryCount  20 ovNext  22 ovEmsPage  24 ovEmsOffset  26 ovUserData (6 bytes)

The first seven fields are renamed; workarea is replaced by the six fields it holds. The copy is saved packed next
to the work copy; with --swap the original is kept as <EXE>-pre-stubhdr-<date>.idb and the copy takes its place.
Work copies go under J:/STU_DASM/_work; the originals of the C: databases are kept under J:/STU_DASM/_backup
(C: is short of space).
"""

from __future__ import annotations

import argparse
import shutil
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from function_mesh.p6_apply import run_step, with_marker  # noqa: E402

WORK = Path("J:/STU_DASM/_work")
IDBS = {
    "WZD": "C:/STU_DASM/IDA55_MOM131/WIZARDS.idb", "MGC": "C:/STU_DASM/IDA55_MOM131/MAGIC.idb",
    "WZD131J": "J:/STU_DASM/IDA55_MOM131/WIZARDS.idb", "MGC131J": "J:/STU_DASM/IDA55_MOM131/MAGIC.idb",
    "MOMDEM": "J:/STU_DASM/IDA55_MOMDEM/MAGIC.idb",
    "ORI": "C:/STU_DASM/IDA55_MOO1130/orion.idb", "STM": "C:/STU_DASM/IDA55_MOO1130/starmap.idb",
    "ORI130J": "J:/STU_DASM/IDA55_MOO1130/ORION.idb", "STM130J": "J:/STU_DASM/IDA55_MOO1130/STARMAP.idb",
    "ORI130o": "J:/STU_DASM/IDA55_MOO1130_official/ORION.idb",
    "STM130o": "J:/STU_DASM/IDA55_MOO1130_official/STARMAP.idb",
}
for _rel in ("100", "101", "110", "120", "130", "140n", "15000", "15100", "15203", "16000"):
    IDBS[f"WZD{_rel}"] = f"J:/STU_DASM/IDA55_MOM{_rel}/WIZARDS.idb"
    IDBS[f"MGC{_rel}"] = f"J:/STU_DASM/IDA55_MOM{_rel}/MAGIC.idb"
for _rel, _dir in (("120", "IDA55_MOO1120"), ("931008", "IDA55_MOO1_1993-10-08"), ("930927", "IDA55_MOO1_1993-09-27"),
                   ("930910", "IDA55_MOO1_1993-09-10")):
    IDBS[f"ORI{_rel}"] = f"J:/STU_DASM/{_dir}/ORION.idb"
    IDBS[f"STM{_rel}"] = f"J:/STU_DASM/{_dir}/STARMAP.idb"

RENAME = [(0, "ovSignature"), (2, "ovSaveReturn"), (4, "ovFilePos"), (8, "ovCodeSize"), (10, "ovFixupSize"),
          (12, "ovJumpCount"), (14, "ovLink")]
SPLIT = [(16, "ovSegment", 2), (18, "ovRetryCount", 2), (20, "ovNext", 2), (22, "ovEmsPage", 2),
         (24, "ovEmsOffset", 2), (26, "ovUserData", 6)]


def idc(label: str) -> str:
    ren = "\n".join(f'    if ( !SetMemberName(id, {o}, "{n}") && GetMemberName(id, {o}) != "{n}" ) '
                    f'{{ Message("{label}-rename-failed,{o}\\n"); Batch(0); Exit(3); }}' for o, n in RENAME)
    add = "\n".join(f'        if ( AddStrucMember(id, "{n}", {o}, {"FF_WORD" if size == 2 else "FF_BYTE"}|FF_DATA, -1, {size}) != 0 ) '
                    f'{{ Message("{label}-add-failed,{o}\\n"); Batch(0); Exit(3); }}' for o, n, size in SPLIT)
    check = " || ".join(f'GetMemberName(id, {o}) != "{n}"' for o, n in RENAME + [(o, n) for o, n, _ in SPLIT])
    return f"""#include <idc.idc>

static main(void)
{{
    auto ok, attempted;
    auto id;
    ok = 0; attempted = 1;
    Batch(1);
    id = GetStrucIdByName("_stub_descr");
    if ( id == -1 ) {{ Message("{label}-no-struct\\n"); Batch(0); Exit(4); }}
    if ( GetStrucSize(id) != 32 ) {{ Message("{label}-size,%d\\n", GetStrucSize(id)); Batch(0); Exit(4); }}
{ren}
    if ( GetMemberName(id, 16) != "ovSegment" ) {{
        DelStrucMember(id, 16);
{add}
    }}
    if ( {check} || GetStrucSize(id) != 32 ) {{ Message("{label}-check-failed\\n"); Batch(0); Exit(3); }}
    ok = 1;
    Message("{label}-summary,planned=1,done=%d\\n", ok);
    if ( !SaveBase("", 0) ) {{ Message("{label}-save-failed\\n"); Batch(0); Exit(2); }}
    Message("{label}-saved\\n");
    Batch(0);
    Exit(0);
}}
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", nargs="+", help="codes (WZD MGC120 ORI930910 ...)")
    ap.add_argument("--swap", action="store_true", help="keep the original as -pre-stubhdr-<date> and swap the copy in")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    failed = []
    for code, path in IDBS.items():
        if args.only and code not in args.only:
            continue
        idb = Path(path)
        if not idb.is_file():
            print(f"{code}: no IDB {idb}")
            continue
        label = f"{code.lower()}-stubhdr"
        try:
            result = run_step(idb, with_marker(idc(label), label), WORK / f"stubhdr-{code}-{stamp}" / "1-stubhdr",
                              label, args.dry_run, 1800)
        except RuntimeError as e:
            print(f"{code}: FAILED: {e}")
            failed.append(code)
            continue
        if args.dry_run or not args.swap:
            continue
        keep = idb.with_name(f"{idb.stem}-pre-stubhdr-{stamp[:8]}.idb")
        if idb.drive.upper() == "C:":              # C: is short of space: its originals are kept on J:
            keep = Path("J:/STU_DASM/_backup") / idb.parent.name / keep.name
            keep.parent.mkdir(parents=True, exist_ok=True)
        if not keep.exists():
            shutil.copy2(idb, keep)
        shutil.copy2(result, idb)
        shutil.rmtree(WORK / f"stubhdr-{code}-{stamp}", ignore_errors=True)
        print(f"{code}: swapped in; original kept as {keep.name}")
    print("failed:", " ".join(failed) or "none")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
