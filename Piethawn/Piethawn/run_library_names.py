#!/usr/bin/env python3
"""
Part 0 of the name sync: the compiler's own names for an EXE's library functions, written as a table.

    c:/python314/python.exe -B run_library_names.py [--exe WIZARDS MAGIC]

For MoM 1.31 (WIZARDS.EXE, MAGIC.EXE), from the byte-identical rebuild (mom131-bridge):
  1. its TLINK .MAP gives every public symbol and its address; a symbol is a library function when Borland's
     libraries define it (CM.LIB, the medium-model C runtime, and OVERLAY.LIB, the VROOMM overlay manager, of
     Borland C++ 3.1) or is a PROC of the medium-model startup object C0M.OBJ, and it lies in a CODE segment;
  2. the name in the code comes from Borland's runtime sources (C:\\STU_DASM\\drake178\\BORLANDC): a C function
     loses the one underscore the compiler adds (_isascii -> isascii), a pascal function gets its source case
     (__DOSCMD -> __DOScmd), an assembly routine keeps its name; of several names on one address the one declared
     first in the source (SCOPY@, not F_SCOPY@) is the name and the others are aliases;
  3. the current name in the named 1.31 database (in/<EXE>.idb.ida55-functions.json) is listed beside it.

Writes in/library-names/<EXE>.library-names.tsv:
  ida_start  file_offset  name  aliases  symbol  rule  library  module  idle  kind  ida_name  action
kind: function, or label (a variable or group label in a code segment: named, never made a function).
action: same (the database has it), rename, create (a function the database lacks), label.
The startup code at offset 0 is named after C0.ASM's first PROC (STARTX).
Nothing is written to any database unless --apply is given:
  --apply runs library_names/apply_idc.py's IDC on a work copy of C:\\STU_DASM\\IDA55_MOM131\\<EXE>.idb (IDA55-Py
  idaw.py --work-dir; IDA is killed once the marker exists) and keeps the renamed packed copy as
  out/library-names/IDA55_MOM131/<EXE>.idb, checked name by name. Swap it in by hand; the original is never touched.
The later syncs (Part B, Part A, the releases) leave every function in these tables alone.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from collections import defaultdict
from pathlib import Path
from typing import Sequence

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT))

from library_names import omf_lib, rtl_source, tlink_map  # noqa: E402
from release_name_sync import plan  # noqa: E402

LOAD_BASE = 0x10000
BORLAND_LIB = Path(r"J:\STU_WD\BCC\BCPP31\BORLANDC\LIB")
BORLAND_SRC = Path(r"C:\STU_DASM\drake178\BORLANDC")
MAPS = {"WIZARDS": Path(r"C:\STU\devel\mom131-bridge\work\W\WIZARDS.MAP"),
        "MAGIC": Path(r"C:\STU\devel\mom131-bridge\work\L\MAGIC.MAP")}
OUT = REPO_ROOT / "in" / "library-names"                # tracked: the later syncs read it (library_names/protect.py)
APPLY_OUT = REPO_ROOT / "out" / "library-names"
NAMED_IDBS = Path(r"C:\STU_DASM\IDA55_MOM131")


def data_names(exe: str) -> dict:
    """name -> IDA linear address of every map public outside the CODE segments (variables): the names a library
    name could collide with besides the database's function names."""
    _, pubs = tlink_map.read(MAPS[exe])
    code = tlink_map.code_ranges(MAPS[exe])
    return {p.name: LOAD_BASE + p.seg * 16 + p.off for p in pubs
            if not any(a <= p.seg * 16 + p.off < b for a, b in code)}


def table(exe: str, index: rtl_source.SourceIndex, lib_publics) -> list:
    """Rows for one EXE."""
    mp = MAPS[exe]
    _, pubs = tlink_map.read(mp)
    code = tlink_map.code_ranges(mp)
    exe_data = (Path(r"J:\STU_DASM\IDA55_MOM131") / f"{exe}.EXE").read_bytes()
    header = int.from_bytes(exe_data[8:10], "little") * 16
    ida = {f.start: f for f in plan.load_functions(REPO_ROOT / "in" / f"{exe}.idb.ida55-functions.json")}
    at = defaultdict(list)
    for p in pubs:
        image = p.seg * 16 + p.off
        if p.name in lib_publics and any(a <= image < b for a, b in code):
            at[image].append(p)
    # every name the database has now (functions from the export; data names are not in it, so the IDC also refuses
    # a name held elsewhere: see apply_idc), to refuse a library name that already names something else
    names_at = {f.name: f.start for f in ida.values()}
    names_at.update(data_names(exe))
    if index.entry and 0 not in at:
        at[0] = []                                  # the startup code is always at offset 0, even with no public there
    at_starts = {LOAD_BASE + image for image in at}
    rows = []
    for image in sorted(at):
        syms = [p.name for p in at[image]]
        start = LOAD_BASE + image
        if image == 0 and index.entry:
            # the startup code (C0.ASM); the publics resolving to 0 there (__setenvp__, __turboCrt) are link-pull
            # symbols, not names of this code
            name, rule, primary, aliases = index.entry, "asm", index.entry, syms
            lib, module = "C0M.OBJ", "c0.ASM"
        else:
            primary = index.primary(syms)
            name, rule = index.source_name(primary)
            aliases = [index.source_name(s)[0] for s in syms if s != primary]
            lib, module = lib_publics[primary]
        f = ida.get(start)
        # a function: an assembly PROC, a C / pascal routine, or what IDA already has as a function; anything
        # else in a code segment (heap pointers, group labels) is named as a label only
        is_function = f is not None or rule in ("cdecl", "pascal") and not name.startswith("__") \
            or primary in index.asm_procs or primary.endswith("@")
        kind = "function" if is_function else "label"
        if kind == "label":
            # a variable or label: the name is the symbol as written in the (assembly) source, e.g. FARHEAP.ASM's
            # ___first; only C-callable functions lose the compiler's underscore
            name, rule, aliases = primary, "asm", [s for s in syms if s != primary]
        if f is None:
            action = "create" if kind == "function" else "label"
        else:
            action = "same" if f.name == name else "rename"
        holder = names_at.get(name)
        if holder is not None and holder != start and holder not in at_starts:
            action = "conflict"                     # the name belongs to another, non-library address: not applied
        rows.append([f"{start:X}", f"{header + image:X}", name, " ".join(aliases), primary, rule, lib, module,
                     "idle" if at[image] and all(p.idle for p in at[image]) else "", kind, f.name if f else "",
                     action])
    return rows


def apply(exe: str, rows: list) -> None:
    """Run the IDC on a work copy of the named 1.31 IDB and check every name in the packed result."""
    import run_release_name_sync as rs
    from library_names import apply_idc
    step = APPLY_OUT / "IDA55_MOM131" / exe
    skipped = [r for r in rows if r["action"] == "conflict"]
    for r in skipped:
        print(f"    conflict, not applied: {r['ida_start']} {r['name']} (the name belongs to another address)")
    rows = [r for r in rows if r["action"] != "conflict"]
    result = rs.run_idc(NAMED_IDBS / f"{exe}.idb", apply_idc.render(rows, f"IDA55_MOM131 {exe}"), step)
    # run_idc keeps the packed copy as step/result/<EXE>.idb and copies the IDC's own .txt files into step/
    got = {}
    for line in (step / f"{exe}.idb{apply_idc.RESULT}").read_text(encoding="latin-1").splitlines():
        ea, name, is_fn = line.split("\t")
        got[int(ea, 16)] = (name, is_fn == "1")
    bad = [r for r in rows if got.get(int(r["ida_start"], 16), ("", False))[0] != r["name"]
           or (r["kind"] == "function" and not got[int(r["ida_start"], 16)][1])]
    cleared = step / f"{exe}.idb{apply_idc.CLEARED}"
    # name lines (address, name), trims (address, function, "trimmed": a function ended at a second entry point) and
    # splits (address, "split": a shared body made a function, not a name; not listed here)
    cleared_rows = [line.split("\t")[:2] for line in cleared.read_text(encoding="latin-1").splitlines()
                    if not line.endswith("\tsplit")] if cleared.is_file() else []
    print(f"  {exe}: applied; {len(rows) - len(bad)} of {len(rows)} names verified; "
          f"{len(cleared_rows)} names taken from other addresses")
    table_starts = {int(r["ida_start"], 16) for r in rows}
    foreign = [(ea, name) for ea, name in cleared_rows if int(ea, 16) not in table_starts]
    for ea, name in cleared_rows:
        print(f"    took {name} from {ea}" + ("  <- NOT a library address" if (ea, name) in foreign else ""))
    if foreign:
        raise SystemExit(f"{exe}: {len(foreign)} names taken from non-library addresses; not for swapping")
    for r in bad[:20]:
        print(f"    NOT RIGHT {r['ida_start']} {r['name']}: got {got.get(int(r['ida_start'], 16))}")
    if bad:
        raise SystemExit(f"{exe}: {len(bad)} names not right; the renamed copy is in {result.parent}, not for swapping")
    final = APPLY_OUT / "IDA55_MOM131" / f"{exe}.idb"
    shutil.copy2(result, final)
    print(f"  renamed copy: {final} (swap it in for {NAMED_IDBS / f'{exe}.idb'})")


def main(argv: Sequence[str] | None = None) -> int:
    """Write the tables."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exe", nargs="+", default=list(MAPS), choices=list(MAPS))
    ap.add_argument("--apply", action="store_true", help="Rename a work copy of each named 1.31 IDB (see above).")
    args = ap.parse_args(argv)
    index = rtl_source.SourceIndex([BORLAND_SRC])
    lib_publics = omf_lib.publics([BORLAND_LIB / "CM.LIB", BORLAND_LIB / "OVERLAY.LIB"])
    # the startup object's PROCs only: its other publics are variables, absolute equates (__AHSHIFT, __AHINCR) and
    # the code-segment words DGROUP@ / __MMODEL
    lib_publics.update({k: v for k, v in omf_lib.publics([BORLAND_LIB / "C0M.OBJ"]).items()
                        if k in index.asm_procs and k not in lib_publics})
    OUT.mkdir(parents=True, exist_ok=True)
    head = "ida_start\tfile_offset\tname\taliases\tsymbol\trule\tlibrary\tmodule\tidle\tkind\tida_name\taction"
    for exe in args.exe:
        rows = table(exe, index, lib_publics)
        (OUT / f"{exe}.library-names.tsv").write_text("\n".join([head] + ["\t".join(r) for r in rows]) + "\n",
                                                      encoding="utf-8")
        count = defaultdict(int)
        for r in rows:
            count[r[11]] += 1
        print(f"{exe}: {len(rows)} library functions; " + ", ".join(f"{k} {v}" for k, v in sorted(count.items())))
        if args.apply:
            apply(exe, [dict(zip(head.split("	"), r)) for r in rows])
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
