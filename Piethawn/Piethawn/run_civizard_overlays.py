#!/usr/bin/env python3
"""IDA databases for Civizard's code overlays: one IDB per overlay of the Civizard repo's overlay table
(J:\\claudeprojects\\civizard\\cmk\\re\\overlays.tsv), so the combat, spell, new-game and screen code that
WIZARDS.EXE loads from the CD can be named like the main EXE.

The overlays share two load areas of WIZARDS.EXE (A 0x80010000, B 0x8004de00; zero in the EXE itself), so they
cannot sit in one database. For each overlay:
  1. wrap   its decompressed BMF entry (the Civizard repo's work/bmf/<file>/<entry>.bin) as a PS-X EXE loaded at
            its base, with WIZARDS.EXE's header otherwise (J:\\STU_DASM\\IDA55_CMK\\<STEM>.EXE; not a file of the
            game, only IDA's input);
  2. create a fresh IDB with IDA55-Py's create_idb.py, profile psx (<STEM>.fresh.idb);
  3. finish it on a copy: WIZARDS.idb's function names on the psx loader's RAM segment, which holds the rest of
            WIZARDS.EXE's address range unloaded (no bytes, so no functions: a jal into the main EXE shows its name), a function at each
            start the Civizard repo's Ghidra project gives for the overlay, then a re-analysis (<STEM>.idb);
  4. dump   <STEM>.idb.ida55-functions.json beside it.
<STEM> is the BMF's name (COMBAT, MAGIC, SPELLS, ...). Existing files on J: are never overwritten.

  C:/Python314/python.exe -B run_civizard_overlays.py [--only COMBAT ...] [--dry-run]
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from function_mesh.p6_apply import run_step, with_marker, dump  # noqa: E402

CMK_DIR = Path(r"J:\STU_DASM\IDA55_CMK")
CIV = Path(r"J:\claudeprojects\civizard\cmk")
CREATE = HERE.parent.parent / "IDA55-Py" / "ida55py" / "create_idb.py"
WORK = HERE / "out" / "civizard-overlays"
LABEL = "cmk-overlay"
DUMMY = ("sub_", "nullsub_", "loc_", "unknown_libname_")


def overlays():
    rows = list(csv.DictReader((CIV / "re" / "overlays.tsv").open(encoding="utf-8"), delimiter="\t"))
    for r in rows:
        r["stem"] = Path(r["file"]).stem
        r["base_i"] = int(r["base"], 16)
        r["bin"] = CIV / "work" / "bmf" / r["file"] / f"{int(r['entry']):03d}.bin"
    return rows


def wrap(o) -> Path:
    exe = CMK_DIR / f"{o['stem']}.EXE"
    head = bytearray((CMK_DIR / "WIZARDS.EXE").read_bytes()[:0x800])
    data = o["bin"].read_bytes()
    data += b"\0" * (-len(data) % 0x800)
    entries = [int(e, 16) for e in o["entries"].split(",") if e]
    struct.pack_into("<I", head, 0x10, entries[0] if entries else o["base_i"])
    struct.pack_into("<II", head, 0x18, o["base_i"], len(data))
    blob = bytes(head) + data
    if exe.exists():
        if exe.read_bytes() != blob:
            raise SystemExit(f"HALT: {exe} exists and differs")
    else:
        exe.write_bytes(blob)
    return exe


def ghidra_starts(o):
    tag = f"ov_{o['stem']}_{o['entry']}::"
    return sorted(int(r["entry"].split("::")[1], 16) for r in
                  csv.DictReader((CIV / "re" / "current" / "WIZARDS" / "functions.tsv").open(encoding="utf-8"),
                                 delimiter="\t") if r["entry"].startswith(tag))


def finish_idc(o, size: int) -> str:
    wiz = json.loads((CMK_DIR / "WIZARDS.idb.ida55-functions.json").read_text(encoding="utf-8"))["functions"]
    base, end = o["base_i"], o["base_i"] + size
    areas = ((0x80010000, 0x800322E0), (0x8004DE00, 0x8005E000))
    lines = []
    named = 0
    for f in wiz:
        a = int(f["start_ea"].split(":")[-1], 16)
        if f["name"].startswith(DUMMY) or any(x <= a < y for x, y in areas) or base <= a < end:
            continue
        lines.append(f'    MakeNameEx(0x{a:08X}, "{f["name"]}", SN_NOWARN);')
        named += 1
    starts = ghidra_starts(o)
    for a in starts:
        lines.append(f'    attempted = attempted + 1; MakeCode(0x{a:08X}); '
                     f'if ( GetFunctionAttr(0x{a:08X}, FUNCATTR_START) == 0x{a:08X} || MakeFunction(0x{a:08X}, BADADDR) ) '
                     f'ok = ok + 1; else Message("refused,%08X\\n", 0x{a:08X});')
    body = "\n".join(lines)
    return f"""#include <idc.idc>
static main()
{{
    auto ok, attempted;
    Batch(1);
    ok = 0; attempted = 0;
{body}
    AnalyzeArea(0x{base:08X}, 0x{end:08X});
    Wait();
    Message("{LABEL}: resident names {named}, Ghidra starts %d, functions at them %d\\n", attempted, ok);
    if ( !SaveBase("", 0) ) {{ Message("{LABEL}-save-failed\\n"); Batch(0); Exit(2); }}
    Message("{LABEL}-saved\\n");
    Batch(0);
    Exit(0);
}}
"""


def export(stem: str, idb: Path, out: Path, js: Path) -> int:
    """Dump idb into out and copy the dump to js; a work folder IDA still holds after the kill is left behind."""
    if out.exists():
        shutil.rmtree(out, ignore_errors=True)
    try:
        d = dump(idb, out, False)
    except subprocess.CalledProcessError:
        d = out / (idb.name + ".ida55-functions.json")
        if not d.is_file():
            raise
        print(f"{stem}: the dump is written; its work folder could not be removed")
    shutil.copy2(d, js)
    return len(json.loads(d.read_text(encoding="utf-8"))["functions"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--timeout-seconds", type=int, default=1800)
    args = ap.parse_args(argv)
    todo = [o for o in overlays() if not args.only or o["stem"] in args.only]
    for o in todo:
        stem = o["stem"]
        final = CMK_DIR / f"{stem}.idb"
        js = CMK_DIR / f"{stem}.idb.ida55-functions.json"
        if final.exists():
            if not js.exists() and not args.dry_run:
                export(stem, final, WORK / stem / "export-final", js)
            print(f"{stem}: {final} exists, left alone")
            continue
        exe = wrap(o)
        size = o["bin"].stat().st_size
        wdir = WORK / stem
        if wdir.exists():
            shutil.rmtree(wdir)
        (wdir / "fresh").mkdir(parents=True)
        fresh = CMK_DIR / f"{stem}.fresh.idb"
        if not fresh.exists():
            subprocess.run([sys.executable, "-B", str(CREATE), "--profile", "psx", "--out-dir", str(wdir / "fresh"),
                            str(exe)], check=True)
            shutil.copy2(wdir / "fresh" / f"{stem}.idb", fresh)
            for extra in (wdir / "fresh").glob(f"{stem}.create*"):
                shutil.copy2(extra, CMK_DIR / extra.name.replace(f"{stem}.", f"{stem}.fresh.", 1))
        work_idb = wdir / f"{stem}.idb"
        shutil.copy2(fresh, work_idb)
        result = run_step(work_idb, with_marker(finish_idc(o, size), LABEL), wdir / "1-finish", LABEL, args.dry_run,
                          args.timeout_seconds)
        if args.dry_run:
            continue
        shutil.copy2(result, final)
        n = export(stem, result, wdir / "export", js)
        print(f"{stem}: {n} functions; Ghidra gives {len(ghidra_starts(o))} -> {final}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
