#!/usr/bin/env python3
"""
Part 0 for EXEs without a linker map: find the compiler's library code by the code itself (library_names/lib_match.py)
and write the compiler's names for it.

    c:/python314/python.exe -B run_lib_match.py [--target ITEMMAKE131 ORION130 ...] [--check]

Borland C++ 3.1, medium model (C0M.OBJ, CM.LIB, MATHM.LIB, OVERLAY.LIB): every Borland target scores best with it
(MoM 1.31 is checked against its TLINK maps with --check: every library function the maps list is found, none
misplaced). Names follow Part 0 (run_library_names.py): the source's spelling from Borland's runtime sources, a C
function without the compiler's underscore, the startup code (C0.ASM at the start of the placed c0 module) STARTX.

Writes in/library-names/<TARGET>.lib-match.tsv:
  file_offset  image  ida_linear  name  aliases  symbol  rule  library  module  how  kind
image: offset in the load image; ida_linear: 0x10000 + image (IDA loads an MZ EXE at paragraph 0x1000), or
image alone for the MoO1 1.3 databases, which were loaded at paragraph 0 (BASES).
how: unique (found once, long enough to be sure), adjacent (found next to placed library code), twin (another
module with exactly the same code; its names are aliases). kind: function, or label (a variable in a code segment).

The databases (every ITEMMAKE.idb under J:\\STU_DASM\\IDA55_MOM*, each matched to its target by the input_md5 in its
ITEMMAKE.create.txt; MoO1 1.3's orion.idb and starmap.idb on C: and J:, NAMED_DATABASES; byte-identical copies are
renamed once and the result swapped into each), always through a work copy (IDA55-Py idaw.py --work-dir; the real IDB is never opened):
  --probe   writes out/lib-match/<release>/ITEMMAKE.probe.txt: IDA's segments, and at each table address the 8 bytes
            IDA has, its name and whether a function starts there, checked against the EXE's bytes (relocated words
            + 0x1000): this confirms the load base before anything is renamed;
  --apply   the same byte check (a mismatch stops it), then library_names/apply_idc.py's IDC (as Part 0); every name
            is checked in the packed result, kept as out/lib-match/<release>/ITEMMAKE.idb;
  --swap    with --apply: backs the real IDB up as ITEMMAKE-<yyyymmddhhmm>.idb and puts the renamed copy in place.
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Sequence

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT))

from library_names import lib_match, rtl_source  # noqa: E402

LOAD_BASE = 0x10000
# targets whose databases IDA loaded elsewhere (the MoO1 1.3 databases: at paragraph 0; the probe checks the first
# segment against it)
BASES = {"ORION130": 0, "STARMAP130": 0}
BC31 = Path(r"J:\STU_WD\BCC\BCPP31\BORLANDC\LIB")
BORLAND_SRC = Path(r"C:\STU_DASM\drake178\BORLANDC")
LIBS = {"borland31m": [BC31 / "C0M.OBJ", BC31 / "CM.LIB", BC31 / "MATHM.LIB", BC31 / "OVERLAY.LIB"]}
TARGETS = {
    "ITEMMAKE100": (Path(r"J:\STU_WD\MoM131CP_v100\ITEMMAKE.EXE"), "borland31m"),
    "ITEMMAKE131": (Path(r"J:\STU_WD\MoM131\ITEMMAKE.EXE"), "borland31m"),
    "ITEMMAKE140n": (Path(r"J:\STU_WD\MoM131CP_v140n\ITEMMAKE.EXE"), "borland31m"),
    # the 1.3 EXEs the IDA55_MOO1130 databases were made from (= C:\STU_DASM\_MoO1v130; this STARMAP is the
    # cracked one, one byte from MOOV13's)
    "ORION130": (Path(r"J:\STU_WD\MoO1_v130\ORION.EXE"), "borland31m"),
    "STARMAP130": (Path(r"J:\STU_WD\MoO1_v130\STARMAP.EXE"), "borland31m"),
}
CHECKS = {"WIZARDS": Path(r"J:\STU_DASM\IDA55_MOM131\WIZARDS.EXE"), "MAGIC": Path(r"J:\STU_DASM\IDA55_MOM131\MAGIC.EXE")}
OUT = REPO_ROOT / "in" / "library-names"
HEAD = "file_offset\timage\tida_linear\tname\taliases\tsymbol\trule\tlibrary\tmodule\thow\tkind"
# CM.LIB modules with byte-identical code (REMOVE / UNLINK, STPCPY / _STPCPY) cannot be told apart by their code; the
# name TLINK linked in every map we have (MoM 1.31 WIZARDS and MAGIC, MoO1 1.3 ORION and STARMAP) is the name, the
# other an alias
TWIN_LINKED = {"_unlink", "__stpcpy"}
# routines with no symbol in their library module, at a fixed offset in it: in/library-names/borland31m.locals.tsv
# (module, offset, name, label, source, how). The name is the source's: a static C function, a PROC with no PUBLIC,
# or a called label, from Borland's runtime sources (BORLAND_SRC), mapped to the routine starts of the MoO1 1.3 and
# MoM 1.31 reference databases inside the placed module in source order between the module's publics (the module's
# bytes are the same in all four, so its offsets are). C0.ASM's: SaveVectors push ds / mov ax,3500h, Initialize
# mov ax,100h, ErrorDisplay mov ah,40h / mov bx,2. H_LDIV's _DIV_common: the named MoM 1.31 databases' name for
# common:, the body LDIV@ / LUDIV@ / LMOD@ jump to and LUMOD@ runs into.
LOCALS = REPO_ROOT / "in" / "library-names" / "borland31m.locals.tsv"


def local_labels() -> Dict[str, List[tuple]]:
    """Module name (upper case) -> [(offset, name, label)] from LOCALS."""
    out: Dict[str, List[tuple]] = defaultdict(list)
    for r in csv.DictReader(LOCALS.open(encoding="utf-8"), delimiter="\t"):
        out[r["module"].upper()].append((int(r["offset"], 16), r["name"], r["label"]))
    return out


LOCAL_LABELS = local_labels()


def table(exe: bytes, mods, index: rtl_source.SourceIndex, base: int = LOAD_BASE) -> List[List[str]]:
    """One row per library address (ida_linear = base + image)."""
    header = int.from_bytes(exe[8:10], "little") * 16
    placed = lib_match.match(exe, mods)
    at: Dict[int, list] = defaultdict(list)
    for h in lib_match.hits(placed):
        at[h.file_offset].append(h)
    for p in placed:
        if p.module.name.lower() == "c0.asm" and index.entry:
            at.setdefault(p.start, [])                       # the startup code: no public at its first byte
    rows = []
    for off in sorted(at):
        hs = at[off]
        syms = [h.name for h in hs]
        if hs and hs[0].module.lower() == "c0.asm" and not any(h.name == index.entry for h in hs) and \
                off == min(p.start for p in placed if p.module.name.lower() == "c0.asm"):
            name, rule, primary, aliases = index.entry, "asm", index.entry, syms
            first = hs[0]
        elif not hs:
            c0 = next(p for p in placed if p.start == off)
            name, rule, primary, aliases = index.entry, "asm", index.entry, []
            first = lib_match.Hit(off, index.entry, False, c0.module.name, c0.module.library, c0.how)
        else:
            linked = [s for s in syms if s in TWIN_LINKED]
            primary = linked[0] if linked else index.primary(syms)
            name, rule = index.source_name(primary)
            aliases = [index.source_name(s)[0] for s in syms if s != primary]
            first = next(h for h in hs if h.name == primary)
        is_function = name == index.entry or any(index.is_function(x) for x in [primary] + syms)
        if not is_function:
            name, rule, aliases = primary, "asm", [s for s in syms if s != primary]
        image = off - header
        rows.append([f"{off:X}", f"{image:X}", f"{base + image:X}", name, " ".join(aliases), primary, rule,
                     first.library, first.module, first.how, "function" if is_function else "label"])
    for p in placed:
        for rel, name, label in LOCAL_LABELS.get(p.module.name.upper(), []):
            off = p.start + rel
            if off not in at:
                image = off - header
                rows.append([f"{off:X}", f"{image:X}", f"{base + image:X}", name, "", label, "local",
                             p.module.library, p.module.name, p.how, "function"])
    return sorted(rows, key=lambda r: int(r[0], 16))


def check(mods, index) -> bool:
    """MoM 1.31: the matcher's names against the TLINK-map table (in/library-names/<EXE>.library-names.tsv)."""
    import csv
    ok = True
    for exe, path in CHECKS.items():
        rows = {int(r[0], 16): r for r in table(path.read_bytes(), mods, index)}
        truth = list(csv.DictReader((OUT / f"{exe}.library-names.tsv").open(encoding="utf-8"), delimiter="\t"))
        missed = [t for t in truth if int(t["file_offset"], 16) not in rows]
        wrong = [t for t in truth if int(t["file_offset"], 16) in rows and rows[int(t["file_offset"], 16)][3] != t["name"]
                 and t["name"] not in rows[int(t["file_offset"], 16)][4].split()]
        kind = [t for t in truth if int(t["file_offset"], 16) in rows and rows[int(t["file_offset"], 16)][10] != t["kind"]]
        print(f"check {exe}: map table {len(truth)}, matcher {len(rows)}; missed {len(missed)}, other name {len(wrong)}, "
              f"other kind {len(kind)}")
        for t in missed + wrong:
            print(f"    {t['file_offset']} {t['name']}: matcher {rows.get(int(t['file_offset'], 16), ['', '', '', '-'])[3]}")
        for t in kind:
            print(f"    {t['file_offset']} {t['name']}: map table {t['kind']}, matcher {rows[int(t['file_offset'], 16)][10]}")
        ok = ok and not missed and not wrong and not kind
    return ok


DASM_ROOT = Path(r"J:\STU_DASM")
APPLY_OUT = REPO_ROOT / "out" / "lib-match"
PROBE = ".lib-match-probe.txt"
PROBE_BYTES = 8


# databases with no create.txt beside them, named by hand: every copy (C: and J:)
NAMED_DATABASES = {
    "ORION130": [Path(r"C:\STU_DASM\IDA55_MOO1130\orion.idb"), Path(r"J:\STU_DASM\IDA55_MOO1130\orion.idb")],
    "STARMAP130": [Path(r"C:\STU_DASM\IDA55_MOO1130\starmap.idb"), Path(r"J:\STU_DASM\IDA55_MOO1130\starmap.idb")],
}


def databases(target: str) -> List[Path]:
    """The ITEMMAKE.idb of every release folder built from this target's EXE (input_md5 in ITEMMAKE.create.txt), or
    the databases NAMED_DATABASES lists for it."""
    import hashlib
    if target in NAMED_DATABASES:
        return [p for p in NAMED_DATABASES[target] if p.is_file()]
    path, _ = TARGETS[target]
    md5 = hashlib.md5(path.read_bytes()).hexdigest().upper()
    out = []
    for created in sorted(DASM_ROOT.glob(f"IDA55_MOM*/{path.stem}.create.txt")):
        info = dict(line.split("=", 1) for line in created.read_text(encoding="latin-1").splitlines() if "=" in line)
        idb = created.parent / f"{path.stem}.idb"
        if info.get("input_md5", "").upper() == md5 and idb.is_file():
            out.append(idb)
    return out


def ida_bytes(exe: bytes, file_offset: int, n: int = PROBE_BYTES, base: int = LOAD_BASE) -> bytes:
    """The n bytes IDA shows at a file offset of an MZ EXE loaded at linear address base (paragraph base >> 4): the
    file's bytes, with every relocated segment word plus that paragraph."""
    header = int.from_bytes(exe[8:10], "little") * 16
    image = bytearray(exe[header:])
    count, table_at = int.from_bytes(exe[6:8], "little"), int.from_bytes(exe[0x18:0x1A], "little")
    for k in range(count):
        off = int.from_bytes(exe[table_at + 4 * k:table_at + 4 * k + 2], "little")
        seg = int.from_bytes(exe[table_at + 4 * k + 2:table_at + 4 * k + 4], "little")
        at = seg * 16 + off
        if at + 2 <= len(image):
            image[at:at + 2] = ((int.from_bytes(image[at:at + 2], "little") + (base >> 4)) & 0xFFFF).to_bytes(2, "little")
    start = file_offset - header
    return bytes(image[start:start + n])


def probe_idc(eas: List[int], label: str) -> str:
    """IDA's segments, and for each address its bytes, name and whether a function starts there; saves a packed
    copy and the marker (release_name_sync/plan.py), as run_release_name_sync.run_idc expects."""
    from release_name_sync import plan
    rows = "\n".join(f"  row(h, 0x{ea:X});" for ea in eas)
    return f"""#include <idc.idc>
// Generated by Piethawn run_lib_match.py --probe ({label}).
static row(h, ea)
{{
  auto i, b;
  b = "";
  for ( i = 0; i < {PROBE_BYTES}; i++ ) b = b + form("%02X", Byte(ea + i));
  fprintf(h, "row\\t%X\\t%s\\t%s\\t%d\\n", ea, b, Name(ea), GetFunctionAttr(ea, FUNCATTR_START) == ea);
}}

static main()
{{
  auto h, s, packed, m;
  Batch(1);
  h = fopen(GetIdbPath() + "{PROBE}", "w");
  for ( s = FirstSeg(); s != BADADDR; s = NextSeg(s) )
    fprintf(h, "seg\\t%X\\t%X\\t%s\\n", s, SegEnd(s), SegName(s));
{rows}
  fclose(h);
  packed = GetIdbPath();
  packed = substr(packed, 0, strlen(packed) - 4) + "{plan.PACKED_SUFFIX}";
  if ( !SaveBase(packed, 0) ) {{ Message("lib-match probe: pack failed\\n"); Batch(0); Exit(3); }}
  m = fopen(GetIdbPath() + "{plan.MARKER}", "w");
  fprintf(m, "probe={len(eas)}\\npacked=%s\\n", packed);
  fclose(m);
  Batch(0);
  Exit(0);
}}
"""


def read_table(target: str) -> List[Dict[str, str]]:
    """in/library-names/<target>.lib-match.tsv as dicts."""
    import csv
    return list(csv.DictReader((OUT / f"{target}.lib-match.tsv").open(encoding="utf-8"), delimiter="\t"))


def probe(target: str, idb: Path, step: Path | None = None, want_named: bool = False) -> bool:
    """Run the probe on a work copy of idb; report and return whether every table address has the EXE's bytes
    (want_named: and the table's name, and a function start at every function row)."""
    import run_release_name_sync as rs
    rows = read_table(target)
    exe = TARGETS[target][0].read_bytes()
    step = step or APPLY_OUT / idb.parent.name / "probe"
    rs.run_idc(idb, probe_idc([int(r["ida_linear"], 16) for r in rows], f"{target} -> {idb}"), step)
    lines = [line.split("\t") for line in (step / f"{idb.name}{PROBE}").read_text(encoding="latin-1").splitlines()]
    segs = [x for x in lines if x[0] == "seg"]
    got = {int(x[1], 16): x for x in lines if x[0] == "row"}
    report = [f"# {idb}: {len(segs)} segments, first {segs[0][3]} at {segs[0][1]}" if segs else f"# {idb}: no segments"]
    base = BASES.get(target, LOAD_BASE)
    # the load base: the first segment starts there (a table written for another base cannot match)
    wrong_base = not segs or int(segs[0][1], 16) != base
    if wrong_base:
        report.append(f"# first segment not at {base:X}: not the load base the table was written for")
        print(f"  {idb}: the first segment is not at {base:X}")
    bad = 0
    named = Counter()
    for r in rows:
        ea = int(r["ida_linear"], 16)
        want = ida_bytes(exe, int(r["file_offset"], 16), base=base).hex().upper()
        _, _, have, name, is_fn = got[ea]
        ok = have == want
        bad += not ok
        named["same" if name == r["name"] else "auto" if name.startswith(("sub_", "loc_", "unk_", "byte_", "word_"))
              else "other"] += 1
        report.append("\t".join([r["ida_linear"], "ok" if ok else "BYTES DIFFER", want, have, r["name"], name,
                                 "function" if is_fn == "1" else "-", r["kind"]]))
    (step.parent / f"{idb.stem}.probe.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    fns = sum(1 for r in rows if got[int(r["ida_linear"], 16)][4] == "1")
    print(f"  {idb}: {len(segs)} segments; bytes match at {len(rows) - bad} of {len(rows)}; a function starts at "
          f"{fns}; IDA's name now: " + ", ".join(f"{k} {v}" for k, v in sorted(named.items())))
    if want_named:
        lost = [r for r in rows if got[int(r["ida_linear"], 16)][3] != r["name"]
                or r["kind"] == "function" and got[int(r["ida_linear"], 16)][4] != "1"]
        for r in lost:
            print(f"    re-opened, NOT RIGHT {r['ida_linear']} {r['name']}: {got[int(r['ida_linear'], 16)][3:]}")
        return bad == 0 and not wrong_base and not lost
    return bad == 0 and not wrong_base


def apply(target: str, idb: Path, swap: bool, copies: Sequence[Path] = ()) -> bool:
    """The byte check, then the Part 0 IDC on a work copy; every name checked; optionally swapped in, into idb and
    into each of copies (byte-identical to idb)."""
    import shutil
    from datetime import datetime
    import run_release_name_sync as rs
    from library_names import apply_idc
    if not probe(target, idb):
        print(f"  {idb}: bytes differ; not applied")
        return False
    rows = [{"ida_start": r["ida_linear"], "name": r["name"], "aliases": r["aliases"], "kind": r["kind"],
             "module": r["module"]} for r in read_table(target)]
    step = APPLY_OUT / idb.parent.name
    result = rs.run_idc(idb, apply_idc.render(rows, f"{target} -> {idb}"), step)
    got = {}
    for line in (step / f"{idb.name}{apply_idc.RESULT}").read_text(encoding="latin-1").splitlines():
        ea, name, is_fn = line.split("\t")
        got[int(ea, 16)] = (name, is_fn == "1")
    bad = [r for r in rows if got.get(int(r["ida_start"], 16), ("", False))[0] != r["name"]
           or (r["kind"] == "function" and not got[int(r["ida_start"], 16)][1])]
    cleared = step / f"{idb.name}{apply_idc.CLEARED}"
    logged = [line.split("\t") for line in cleared.read_text(encoding="latin-1").splitlines()] if cleared.is_file() else []
    taken = [x[:2] for x in logged if len(x) == 2]
    trimmed = [x[:2] for x in logged if len(x) == 3 and x[2] == "trimmed"]
    split = sorted({x[0] for x in logged if len(x) == 3 and x[2] == "split"})
    starts = {int(r["ida_start"], 16) for r in rows}
    # a trimmed function that is not a table row but lies between two rows of one module is that module's own
    # unnamed helper (OVRMAN's code between __ReadOvrDisk and __ISOVERLAYMOD): library code, ended at the next entry
    import bisect
    order = sorted(starts)
    module_at = {int(r["ida_start"], 16): r["module"] for r in rows}

    def inside_module(a: int) -> bool:
        k = bisect.bisect_right(order, a)
        return 0 < k < len(order) and module_at[order[k - 1]] == module_at[order[k]]

    foreign = [(ea, name) for ea, name in taken if int(ea, 16) not in starts] + \
              [(ea, name) for ea, name in trimmed if int(ea, 16) not in starts and not inside_module(int(ea, 16))]
    print(f"  {idb}: {len(rows) - len(bad)} of {len(rows)} names verified; {len(taken)} names taken from other "
          f"addresses, {len(trimmed)} functions ended at a second entry point ({len(foreign)} not library addresses); "
          f"shared bodies made functions: {', '.join(split) or 'none'}")
    for ea, name in trimmed:
        where = "" if int(ea, 16) in starts else "  (inside a library module)" if inside_module(int(ea, 16)) \
            else "  <- NOT a library address"
        print(f"    ended {name} ({ea}) at the next entry{where}")
    for ea, name in taken:
        print(f"    took {name} from {ea}" + ("  <- NOT a library address" if int(ea, 16) not in starts else ""))
    for r in bad[:20]:
        print(f"    NOT RIGHT {r['ida_start']} {r['name']}: got {got.get(int(r['ida_start'], 16))}")
    if bad or foreign:
        print(f"  {idb}: not for swapping; the copy is {result}")
        return False
    if not probe(target, result, step / "reopened", want_named=True):
        print(f"  {idb}: the names did not hold when the copy was re-opened; not for swapping; the copy is {result}")
        return False
    final = step / idb.name
    shutil.copy2(result, final)
    print(f"  renamed copy: {final} (re-opened: every name and function start holds)")
    if swap:
        stamp = f"{datetime.now():%Y%m%d%H%M}"
        for target_idb in [idb, *copies]:
            backup = target_idb.with_name(f"{target_idb.stem}-{stamp}.idb")
            shutil.copy2(target_idb, backup)
            tmp = target_idb.with_name(target_idb.name + ".tmp")
            shutil.copy2(final, tmp)
            tmp.replace(target_idb)
            print(f"  swapped: {target_idb} (previous kept as {backup.name})")
    return True


def main(argv: Sequence[str] | None = None) -> int:
    """Write the tables; probe or rename the databases."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--target", nargs="+", default=list(TARGETS), choices=list(TARGETS))
    ap.add_argument("--check", action="store_true", help="Check against MoM 1.31's linker maps first.")
    ap.add_argument("--probe", action="store_true", help="Probe work copies of the targets' databases (see above).")
    ap.add_argument("--apply", action="store_true", help="Rename work copies of the targets' databases.")
    ap.add_argument("--swap", action="store_true", help="With --apply: put each renamed copy in place.")
    args = ap.parse_args(argv)
    if args.probe or args.apply:
        ok = True
        for t in args.target:
            import hashlib
            idbs = databases(t)
            # byte-identical copies (C: and J:) are renamed once and the result swapped into each
            same: Dict[str, List[Path]] = defaultdict(list)
            for idb in idbs:
                same[hashlib.sha256(idb.read_bytes()).hexdigest()].append(idb)
            print(f"{t}: {len(idbs)} databases, {len(same)} distinct")
            for group in same.values():
                ok = (apply(t, group[0], args.swap, group[1:]) if args.apply else probe(t, group[0])) and ok
        return 0 if ok else 3
    index = rtl_source.SourceIndex([BORLAND_SRC])
    mods = {k: lib_match.modules(v) for k, v in LIBS.items()}
    if args.check and not check(mods["borland31m"], index):
        print("check failed: tables not written")
        return 3
    OUT.mkdir(parents=True, exist_ok=True)
    for t in args.target:
        path, libs = TARGETS[t]
        rows = table(path.read_bytes(), mods[libs], index, BASES.get(t, LOAD_BASE))
        (OUT / f"{t}.lib-match.tsv").write_text("\n".join([HEAD] + ["\t".join(r) for r in rows]) + "\n",
                                                encoding="utf-8")
        kinds = Counter(r[10] for r in rows)
        hows = Counter(r[9] for r in rows)
        print(f"{t}: {len(rows)} library addresses ({kinds['function']} functions, {kinds['label']} labels); "
              + ", ".join(f"{k} {v}" for k, v in sorted(hows.items())))
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
