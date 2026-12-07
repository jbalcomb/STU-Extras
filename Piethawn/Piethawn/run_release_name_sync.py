#!/usr/bin/env python3
"""
Named 1.31 databases -> fresh release databases, by segment and offset (group 1: releases patched in place over 1.31).

    c:/python314/python.exe -B run_release_name_sync.py --release IDA55_MOM131 IDA55_MOM140n ... [--exe MAGIC WIZARDS]

Source: the named 1.31 databases' function export, in/<EXE>.idb.ida55-functions.json (ReMoM-synced names).
Target: J:\\STU_DASM\\<release>\\<EXE>.idb, a fresh database from IDA55-Py ida55py/create_idb.py.
Reference code: 1.31's own bytes. IDA55_MOM131 is run first and compared with the source; its result's export is
kept in out/release-name-sync/IDA55_MOM131/ and is the reference for the other releases.

Per release and EXE:
  1. Layout check: the EXE must have 1.31's size and MZ header (a release patched in place); otherwise HALT.
  2. Address map: the unnamed release database is exported; its segments must match 1.31's by count and name. A
     segment that moved keeps its offsets; in a segment that changed size (1.52.03 and 1.60.00 WIZARDS overlays),
     1.31's functions are matched to the functions IDA found there by order and bytes; the rest are "unplaced".
  3. Code compared in the EXE files (release_name_sync/exe_layout.py), not in IDA: IDA relocates with its own
     segment paragraphs and rewrites the overlay stubs, so its bytes differ where the files do not. A function is
     "code" changed (other file bytes) or "relocations" changed (same file bytes, other relocated words).
     release_name_sync/plan.py writes the batch IDC (create/fix functions and tails, copy names, comment changed code).
  4. IDA55-Py idaw.py --work-dir runs it on a copy of the target; the IDC saves a packed copy under a new name and
     writes a marker, and IDA is killed once the marker exists (only the copy is affected).
  5. Verify: the copy is exported again; every placed function must start at its release address and carry its name.
  6. Swap (unless --no-swap): the target becomes <EXE>.fresh.idb (kept), the renamed copy becomes <EXE>.idb, and
     <EXE>.release-names.txt, <EXE>.changed-vs-131.tsv and
     <EXE>.address-map-vs-131.tsv are written next to it.
A target that already has <EXE>.fresh.idb was done before and is skipped (--redo runs it again from the .fresh.idb).

Group 2 (1.00, 1.01, 1.10, 1.20, 1.30: another EXE size or header, so the code moved): steps 1-3 are replaced by a
match by code (release_name_sync/code_match.py): 1.31's functions are matched to the release's by their code read
from both EXE files, with operands masked; functions IDA did not create in the release are looked for in the gaps
between matched neighbours and at the targets of matched calls; overlay stub entries follow their targets. Each match
gets a status (same / operands-differ / changed) and a call check (how many of its calls go where the matching says).
A changed function is commented like in group 1. 1.31 functions with no match are reported, not named.

The demo (--release IDA55_MOMDEM): one combined MAGIC.EXE, matched by code against 1.31 WIZARDS and MAGIC; each
function takes the name of its better match (on a tie WIZARDS). Reports: MAGIC.release-names.txt,
MAGIC.demo-map-vs-131.tsv, MAGIC.not-in-demo.tsv.

ITEMMAKE (--itemmake --release <each MoM release>): ITEMMAKE.EXE shares the game libraries with WIZARDS and MAGIC and
is matched like the demo; the library code Part 0 named (run_lib_match.py's tables) keeps its names, and no other
function takes a library name. Reports: ITEMMAKE.release-names.txt, ITEMMAKE.itemmake-map-vs-131.tsv,
ITEMMAKE.not-in-itemmake.tsv; the database before these names is kept as ITEMMAKE.fresh.idb.

MoO1 (--game moo1, NAME_SYNC_PROCESS.md Part E): ORION and STARMAP. The base is IDA55_MOO1130_official (the MOOV13
EXEs). Its source is the named 1.3 export in/moo1/<exe>.idb.ida55-functions.json moved +0x10000 (those IDBs sit at
paragraph 0), written to out/moo1-release-sync/<base>/<EXE>.named-source.json on each base run. The older releases
(IDA55_MOO1120, IDA55_MOO1_1993-10-08, -09-27, -09-10) are matched by code against it. Reports say vs-130.
Powered by Claude.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Sequence

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT))

from ida_proc_data_export import ida55_export_function_data as export_mod  # noqa: E402
from release_name_sync import plan  # noqa: E402
from release_name_sync.exe_layout import ExeLayout, compare  # noqa: E402
from release_name_sync import code_match  # noqa: E402

DASM_ROOT = Path(r"J:\STU_DASM")
BASE_RELEASE = "IDA55_MOM131"
EXES = ("MAGIC", "WIZARDS")
OUT = REPO_ROOT / "out" / "release-name-sync"
MZ_HEADER_BYTES = 0x1C
GAME = "mom"
BASE_LABEL, BASE_TAG = "1.31", "131"                  # in report text and report file names (vs-131)
NAMES_FROM = "C:\\STU_DASM\\IDA55_MOM131\\{exe}.idb (ReMoM-synced)"
BASE_COMMENT = "official 1.31 code differs from the EXE of the named database (C:\\\\moo\\\\MAGICDV)"

# MoO1: the named 1.3 databases (C:\STU_DASM\IDA55_MOO1130\{orion,starmap}.idb, IDA loaded them at paragraph 0)
# are copied onto fresh borland16 databases of the official 1.3 EXEs (paragraph 0x1000; the same segments, every
# address +0x10000), which are then the reference for the older versions, all matched by code (none has 1.3's size).
MOO1_NAMED = {"ORION": REPO_ROOT / "in" / "moo1" / "orion.idb.ida55-functions.json",
              "STARMAP": REPO_ROOT / "in" / "moo1" / "starmap.idb.ida55-functions.json"}
MOO1_SHIFT = 0x10000


class ReleaseSyncError(RuntimeError):
    pass


def use_game(game: str) -> None:
    """Point the module at one game's databases: "mom" (the default) or "moo1". Powered by Claude."""
    global GAME, BASE_RELEASE, EXES, OUT, BASE_LABEL, BASE_TAG, NAMES_FROM, BASE_COMMENT
    GAME = game
    if game == "moo1":
        BASE_RELEASE, EXES = "IDA55_MOO1130_official", ("ORION", "STARMAP")
        OUT = REPO_ROOT / "out" / "moo1-release-sync"
        BASE_LABEL, BASE_TAG = "1.3", "130"
        NAMES_FROM = ("C:\\STU_DASM\\IDA55_MOO1130\\{lower}.idb (moo1_130 source names by P6, MoO2 names, "
                      "library names), moved +0x10000 onto the official 1.3 EXE's database")
        BASE_COMMENT = ""
        plan.MARK_TEXT = {k: v.replace("1.31", "1.3") for k, v in plan.MARK_TEXT.items()}


def moo1_source(exe: str) -> Path:
    """The named MoO1 1.3 export at the fresh database's addresses: every linear address +0x10000 and the fresh
    export's segment table (two segments P6 renamed keep IDA's names there). Written once per run into
    OUT/<base>/<EXE>.named-source.json. Powered by Claude."""
    import json
    fresh = OUT / BASE_RELEASE / exe / "fresh-export" / f"{exe}.idb{export_mod.JSON_SUFFIX}"
    if not fresh.is_file():
        export(DASM_ROOT / BASE_RELEASE / f"{exe}.idb", fresh.parent)
    named = json.loads(MOO1_NAMED[exe].read_text(encoding="utf-8"))
    segs = json.loads(fresh.read_text(encoding="utf-8"))["segments"]
    if len(segs) != len(named["segments"]) or any(
            int(a["start_linear"], 16) + MOO1_SHIFT != int(b["start_linear"], 16)
            or int(a["end_linear"], 16) + MOO1_SHIFT != int(b["end_linear"], 16)
            for a, b in zip(named["segments"], segs)):
        raise ReleaseSyncError(f"HALT: {exe}: the named 1.3 database's segments are not the fresh one's +0x10000")

    def shift(rec):
        """Move a function or chunk record's linear addresses. Powered by Claude."""
        for k in ("start_linear", "end_linear"):
            if rec.get(k):
                rec[k] = f"{int(rec[k], 16) + MOO1_SHIFT:X}"

    for f in named["functions"]:
        shift(f)
        for c in f.get("chunks", []):
            shift(c)
    named["segments"] = segs
    out = OUT / BASE_RELEASE / f"{exe}.named-source.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(named, indent=1), encoding="utf-8")
    return out


def source_json(exe: str) -> Path:
    """The named 1.31 database's export (MoO1: the named 1.3 export moved onto the fresh database). Powered by
    Claude."""
    if GAME == "moo1":
        out = OUT / BASE_RELEASE / f"{exe}.named-source.json"
        return out if out.is_file() else moo1_source(exe)
    return REPO_ROOT / "in" / f"{exe}.idb.ida55-functions.json"


def reference_json(exe: str) -> Path:
    """The official 1.31 code, from the IDA55_MOM131 run. Powered by Claude."""
    return OUT / BASE_RELEASE / f"{exe}.idb.ida55-functions.json"


MZ_RELOC_COUNT = slice(6, 8)


def same_layout(base_exe: Path, exe: Path) -> bool:
    """Same file size and MZ header as 1.31 (the release was patched in place); only the relocation count may differ
    (1.50.00-1.52.03 WIZARDS.EXE drop 4 relocations: patched code, no moved code). Powered by Claude."""
    a, b = base_exe.read_bytes(), exe.read_bytes()
    ha, hb = bytearray(a[:MZ_HEADER_BYTES]), bytearray(b[:MZ_HEADER_BYTES])
    if ha[MZ_RELOC_COUNT] != hb[MZ_RELOC_COUNT]:
        print(f"  note: {exe.name} has {int.from_bytes(hb[MZ_RELOC_COUNT], 'little')} relocations, {BASE_LABEL} has "
              f"{int.from_bytes(ha[MZ_RELOC_COUNT], 'little')}")
        ha[MZ_RELOC_COUNT] = hb[MZ_RELOC_COUNT]
    return len(a) == len(b) and ha == hb


def export(idb: Path, out_dir: Path) -> Path:
    """Function export of idb (on a copy) into out_dir. Powered by Claude."""
    code = export_mod.main(["--idb-dir", str(idb.parent), "--game", idb.stem, "--out-dir", str(out_dir),
                            "--work-root", str(OUT / "work"), "--log-dir", str(out_dir / "logs")])
    if code != 0:
        raise ReleaseSyncError(f"export of {idb} failed ({code})")
    return out_dir / f"{idb.stem}.idb{export_mod.JSON_SUFFIX}"


def run_idc(idb: Path, idc_text: str, step_dir: Path) -> Path:
    """The IDC on a copy of idb; returns the packed renamed copy. Powered by Claude."""
    step_dir.mkdir(parents=True, exist_ok=True)
    script = step_dir / f"{idb.stem}.release-names.idc"
    script.write_text(idc_text, encoding="ascii")
    work = step_dir / "work"
    if work.exists():
        shutil.rmtree(work)
    log = step_dir / f"{idb.stem}.release-names.ida.log"
    cmd = export_mod.build_ida_command(sys.executable, export_mod.resolve_idaw_wrapper(REPO_ROOT), script, idb, log,
                                       ida_exe=Path(export_mod.DEFAULT_IDA_EXE), work_dir=work)
    marker = work / (idb.name + plan.MARKER)
    export_mod.run_command(cmd, REPO_ROOT, False, 1800, done=marker.is_file)
    packed = work / (idb.stem + plan.PACKED_SUFFIX)
    if not marker.is_file() or not packed.is_file() or packed.read_bytes()[:3] != b"IDA":
        raise ReleaseSyncError(f"{idb.stem}: the IDC did not save a packed copy; see {log}")
    print(f"  IDC: {marker.read_text(encoding='ascii').strip().replace(chr(10), ', ')}")
    result = step_dir / "result" / idb.name                # for the verify export: <EXE>.idb in its own folder
    result.parent.mkdir(exist_ok=True)
    shutil.copy2(packed, result)
    changed = work / (idb.name + plan.CHANGED)
    if changed.is_file():
        shutil.copy2(changed, step_dir / (idb.stem + plan.CHANGED))
    for extra in work.glob(idb.name + ".*.txt"):            # other files the IDC wrote (library_names results)
        if extra.name != idb.name + plan.MARKER:
            shutil.copy2(extra, step_dir / extra.name)
    shutil.rmtree(work, ignore_errors=True)
    return result


def write_reports(target: Path, release: str, checked: plan.Verify, source: List[plan.Function],
                  changed: List[int], reference_fns: Dict[int, plan.Function],
                  result_fns: Dict[int, plan.Function], placed: "Placement") -> None:
    """<EXE>.release-names.txt, <EXE>.changed-vs-131.tsv (from the IDC's own check) and <EXE>.address-map-vs-131.tsv
    next to the IDB. Addresses are the release's, with 1.31's beside them. Powered by Claude."""
    old_of = placed.old_of
    by_start = {f.start: f for f in placed.functions}
    names = target.with_name(target.stem + ".release-names.txt")
    amap = placed.amap
    layout = ""
    if amap is not None:
        layout = (f"segments_moved={len(amap.moved())}\n"
                  + "".join(f"segment_resized={a.name} {a.end - a.start:X}->{b.end - b.start:X}\n"
                            for a, b in amap.resized()))

    def old(a):
        """1.31 address of a release start. Powered by Claude."""
        return f"{old_of.get(a, a):X}"

    if placed.counts:
        layout += "".join(f"{k}={v}\n" for k, v in placed.counts.items())
    names.write_text(
        f"names_from={NAMES_FROM.format(exe=target.stem, lower=target.stem.lower())}, {placed.method}\n"
        f"tool=Piethawn run_release_name_sync.py\ndate={datetime.now().isoformat(timespec='seconds')}\n"
        f"release={release}\nsource_functions={len(source)}\n" + layout
        + f"placed={len(placed.functions)}\nunplaced={len(placed.unplaced)}\n"
        + "".join(f"unplaced_function=- {f.name} ({BASE_LABEL}: {f.start:X}; {placed.unplaced_reason})\n"
                  for f in placed.unplaced)
        + f"missing={len(checked.missing)}\n"
        f"wrong_name={len(checked.wrong_name)}\nwrong_end={len(checked.wrong_end)}\n"
        f"changed_vs_{BASE_TAG}={len(changed)}\nextra_functions={checked.extra}\n"
        f"absorbed={len(checked.absorbed)}\n"
        + "".join(f"allowed_missing={f.start:X} {f.name} ({BASE_LABEL}: {old(f.start)}; IDA's analysis removes this "
                  f"function each time the database is opened; the name stays as a label)\n"
                  for f in getattr(checked, "allowed_missing", []))
        + f"patched_missing={len(getattr(checked, 'patched_missing', []))}\n"
        + "".join(f"patched_missing_function={f.start:X} {f.name} ({BASE_LABEL}: {old(f.start)}; code differs from {BASE_LABEL} "
                  f"and no function fits 1.31's range: review by hand)\n"
                  for f in getattr(checked, "patched_missing", []))
        + "".join(f"absorbed_function={f.start:X} {f.name} ({BASE_LABEL}: {old(f.start)}; now inside {o.name}; the name "
                  f"stays as a label)\n" for f, o in checked.absorbed), encoding="utf-8")
    rows = [f"start\tstart_{BASE_TAG}\tname\tsize\tkind\tsimilarity"]
    kinds: Dict[str, int] = {}
    for a in changed:
        if a not in by_start:
            continue
        before, after = reference_fns.get(old_of.get(a, a)), result_fns.get(a)
        if a in placed.kinds:
            kind, sim = placed.kinds[a]
        elif (before and after and [(x - before.start, y - before.start) for x, y, _ in before.chunks]
                == [(x - after.start, y - after.start) for x, y, _ in after.chunks]):
            kind, ratio = plan.classify(plan.code(before), plan.code(after))
            sim = f"{ratio:.2f}"
        else:
            kind, sim = "range-differs", ""
        kinds[kind] = kinds.get(kind, 0) + 1
        f = by_start[a]
        rows.append(f"{a:X}\t{old(a)}\t{f.name}\t{f.end - a}\t{kind}\t{sim}")
    with names.open("a", encoding="utf-8") as fh:
        fh.write("".join(f"changed_{k}={v}\n" for k, v in sorted(kinds.items())))
    target.with_name(target.stem + f".changed-vs-{BASE_TAG}.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    new_of = {o: n for n, o in old_of.items()}
    amap_rows = [f"start_{BASE_TAG}\tstart\tname\thow\tcalls_agree"]
    for f in source:
        n = new_of.get(f.start)
        c = placed.calls.get(f.start)
        calls = f"{c[0]}/{c[1]}" if c else ""
        amap_rows.append(f"{f.start:X}\t{n:X}\t{f.name}\t{placed.how[f.start]}\t{calls}" if n is not None
                         else f"{f.start:X}\t\t{f.name}\tunplaced\t")
    target.with_name(target.stem + f".address-map-vs-{BASE_TAG}.tsv").write_text("\n".join(amap_rows) + "\n",
                                                                          encoding="utf-8")


def file_changes(placed: "Placement", source: List[plan.Function], reference_fns: Dict[int, plan.Function],
                 old: ExeLayout, new: ExeLayout) -> Dict[int, str]:
    """release start -> "code" / "relocations" for each placed function whose code in the release's EXE file differs
    from 1.31's (over 1.31's ranges for the function; the matched release function's ranges in a resized segment).
    Also fills placed.kinds for the reports. Powered by Claude."""
    by_old = {f.start: f for f in source}
    marked: Dict[int, str] = {}
    for g in placed.functions:
        o = placed.old_of[g.start]
        r = reference_fns.get(o) or by_old[o]
        old_ranges = [(a, b) for a, b, _ in r.chunks]
        if placed.how[o] == "matched":
            new_ranges = [(a, b) for a, b, _ in g.chunks]
        else:
            d = g.start - o
            new_ranges = [(a + d, b + d) for a, b in old_ranges]
        k = compare(old, old_ranges, new, new_ranges)
        if k is None:
            continue
        marked[g.start] = k
        if k == "relocations":
            placed.kinds[g.start] = ("relocation-only", "1.00")
            continue
        a, b = old.code(old_ranges), new.code(new_ranges)
        if a is None or b is None:
            placed.kinds[g.start] = ("range-differs", "")
        else:
            kind, ratio = plan.classify(a, b)
            placed.kinds[g.start] = (kind, f"{ratio:.2f}")
    return marked


class Placement:
    """The source functions at the release's addresses. Powered by Claude."""

    method = "by segment and offset"
    unplaced_reason = "its segment changed size and no release function matches it: rewritten, review by hand"

    def __init__(self, source: List[plan.Function], amap: "plan.AddressMap | None"):
        self.amap = amap
        self.kinds: Dict[int, tuple] = {}                      # release start -> (kind, similarity), from the files
        self.calls: Dict[int, tuple] = {}                      # 1.31 start -> (calls that agree, calls)
        self.counts: Dict[str, int] = {}                       # extra report lines
        if amap is None:                                       # 1.31 itself
            self.functions, self.unplaced = list(source), []
            self.old_of = {f.start: f.start for f in source}
            self.how = {f.start: "same" for f in source}
        else:
            self.functions, self.old_of, self.how, self.unplaced = plan.translate(source, amap)

    @classmethod
    def by_code(cls, source: List[plan.Function], cm: "code_match.CodeMatch") -> "Placement":
        """Group 2: the source names on the release functions their 1.31 code matched. Powered by Claude."""
        self = cls.__new__(cls)
        self.amap, self.kinds, self.calls = None, {}, {}
        self.method = "by code (release_name_sync/code_match.py)"
        self.unplaced_reason = "no release function has code like it: new in 1.31, or rewritten; review by hand"
        self.functions, self.old_of, self.how = [], {}, {}
        for f in source:
            m = cm.matches.get(f.start)
            if m is None:
                continue
            g = plan.Function(m.rel.start, m.rel.end, f.name, m.rel.chunks)
            self.functions.append(g)
            self.old_of[g.start] = f.start
            self.how[f.start] = m.how
            self.calls[f.start] = m.calls
            if m.status != "same":
                self.kinds[g.start] = (m.status, f"{m.similarity:.2f}")
        self.functions.sort(key=lambda g: g.start)
        self.unplaced = [f for f in source if f.start not in self.how]
        hows = {}
        for h in self.how.values():
            hows[h] = hows.get(h, 0) + 1
        self.counts = {f"matched_{k}": v for k, v in sorted(hows.items())}
        self.counts["release_functions_unmatched"] = len(cm.unmatched_rel)
        weak = sum(1 for c in self.calls.values() if c[1] >= 2 and c[0] == 0)
        self.counts["matches_with_no_call_agreeing"] = weak
        return self


def sync_one(release: str, exe: str, swap: bool, redo: bool, allow_missing: Sequence[str] = ()) -> plan.Verify:
    """One release database. Powered by Claude."""
    folder = DASM_ROOT / release
    target, fresh = folder / f"{exe}.idb", folder / f"{exe}.fresh.idb"
    if fresh.exists() and not redo:
        print(f"{release} {exe}: done before ({fresh.name} exists); skipped")
        return None
    base = release == BASE_RELEASE
    moved = not base and not same_layout(DASM_ROOT / BASE_RELEASE / f"{exe}.EXE", folder / f"{exe}.EXE")
    if moved:
        print(f"  {exe}.EXE does not have {BASE_LABEL}'s size and header: group 2, matched by code")
    if base and GAME == "moo1":
        moo1_source(exe)                                    # the named databases' current names, every run
    ref_path = source_json(exe) if base else reference_json(exe)
    if not ref_path.is_file():
        raise ReleaseSyncError(f"No reference {ref_path}: run {BASE_RELEASE} first")
    source = plan.load_functions(source_json(exe))
    reference_fns = {f.start: f for f in plan.load_functions(ref_path)}
    reference = plan.reference_checksums(reference_fns.values())
    label = f"{release} {exe}"
    print(f"{label}: {len(source)} functions from {source_json(exe).name}; reference {ref_path.name}")
    step = OUT / release / exe
    start_idb = target
    if redo and fresh.exists():                             # same file names as a first run: <EXE>.idb
        start_idb = step / "input" / f"{exe}.idb"
        start_idb.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(fresh, start_idb)
    for stale in (step / (exe + plan.CHANGED),):
        stale.unlink(missing_ok=True)
    amap = None
    unnamed = None
    if not base:
        unnamed = step / "fresh-export" / f"{exe}.idb{export_mod.JSON_SUFFIX}"
        if not (moved and unnamed.is_file() and not redo):
            unnamed = export(fresh if fresh.exists() else target, step / "fresh-export")
    if moved:
        old_exe = ExeLayout(DASM_ROOT / BASE_RELEASE / f"{exe}.EXE", plan.load_segments(ref_path))
        new_exe = ExeLayout(folder / f"{exe}.EXE", plan.load_segments(unnamed))
        cm = code_match.match(list(reference_fns.values()), old_exe, plan.load_functions(unnamed), new_exe)
        placed = Placement.by_code(source, cm)
        marked = {g.start: ("code" if k == "changed" else "operands") for g in placed.functions
                  for k in [placed.kinds.get(g.start, ("same",))[0]] if k != "same"}
        print(f"  code match: placed {len(placed.functions)}, unplaced {len(placed.unplaced)}, release functions "
              f"unmatched {len(cm.unmatched_rel)}; " + ", ".join(f"{k} {v}" for k, v in placed.counts.items()))
        print(f"  status: {sum(1 for k in marked.values() if k == 'code')} changed, "
              f"{sum(1 for k in marked.values() if k == 'operands')} operands differ")
        ref_at = {}
    if not moved:
        if not base:                                        # WIZARDS overlays can move: map 1.31 addresses per segment
            try:
                amap = plan.AddressMap(plan.load_segments(ref_path), plan.load_segments(unnamed),
                                       list(reference_fns.values()), plan.load_functions(unnamed))
            except ValueError as error:
                raise ReleaseSyncError(f"HALT: {label}: {error}")
        placed = Placement(source, amap)
        if amap is not None:
            print(f"  layout: {len(amap.moved())} segments moved, resized "
                  + (", ".join(f"{a.name} {a.end - a.start:X}->{b.end - b.start:X}" for a, b in amap.resized())
                     or "none") + f"; placed {len(placed.functions)}, unplaced {len(placed.unplaced)}")
            for f in placed.unplaced:
                print(f"    unplaced {f.start:X} {f.name} (its segment changed size and no release function matches it)")
        ref_at = {n: reference[o] for n, o in placed.old_of.items() if o in reference}
        marked = None
        if amap is not None:                                # compare the EXE files, not IDA's relocated bytes
            old_exe = ExeLayout(DASM_ROOT / BASE_RELEASE / f"{exe}.EXE", plan.load_segments(ref_path))
            new_exe = ExeLayout(folder / f"{exe}.EXE", plan.load_segments(unnamed))
            marked = file_changes(placed, source, reference_fns, old_exe, new_exe)
            print(f"  EXE files: {sum(1 for k in marked.values() if k == 'code')} functions with other code, "
                  f"{sum(1 for k in marked.values() if k == 'relocations')} with other relocations only")
    # 1.31 is compared with the EXE the named database was built from (for WIZARDS a 4-byte gameplay patch of 1.31)
    comment = BASE_COMMENT if base else ""
    if base and GAME == "moo1":
        # the named MoO1 databases sit at paragraph 0, so IDA's relocated bytes differ from the fresh database's
        # everywhere; and STARMAP's was built from another crack of 1.3 (C:\moore\starmap.exe, gone). No check.
        ref_at, marked = {}, {}
    result = run_idc(start_idb, plan.render_idc(placed.functions, ref_at, release.replace("IDA55_", ""), label,
                                                comment, marked), step)
    after = export(result, step / "after")
    result_fns = plan.load_functions(after)
    checked = plan.verify(placed.functions, result_fns, ref_at)
    changed = plan.changed_starts(step / (exe + plan.CHANGED))
    print(f"  verify: missing {len(checked.missing)}, wrong name {len(checked.wrong_name)}, wrong end "
          f"{len(checked.wrong_end)}, changed vs {BASE_LABEL} {len(changed)}, extra {checked.extra}")
    for f, end in checked.wrong_end[:10]:
        print(f"    end {f.start:X} {f.name}: {f.end:X} -> {end:X}")
    for f in checked.missing[:10]:
        print(f"    missing {f.start:X} {f.name}")
    for f, owner in checked.absorbed:
        print(f"    absorbed {f.start:X} {f.name} into {owner.name} by IDA's analysis (name kept as a label)")
    for f, got in checked.wrong_name[:10]:
        print(f"    name {f.start:X} {f.name} -> {got}")
    allowed = [f for f in checked.missing if f.name in allow_missing]
    # the patch rewrote the code there: 1.31's boundaries no longer fall on instructions (review by hand)
    patched = [f for f in checked.missing if f.name not in allow_missing and f.start in set(changed)]
    checked.missing = [f for f in checked.missing if f.name not in allow_missing and f not in patched]
    checked.allowed_missing = allowed
    checked.patched_missing = patched
    for f in allowed:
        print(f"    allowed missing {f.start:X} {f.name} (--allow-missing: IDA's analysis removes it; name kept as a label)")
    for f in patched:
        print(f"    patched missing {f.start:X} {f.name} (code differs from {BASE_LABEL} and no function fits {BASE_LABEL}'s range)")
    if not checked.ok:
        raise ReleaseSyncError(f"{label}: verify failed; nothing swapped. Result kept: {result}")
    if base:
        reference_json(exe).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(after, reference_json(exe))
    if swap:
        if not fresh.exists():
            shutil.copy2(target, fresh)
        tmp = target.with_name(target.name + ".tmp")
        shutil.copy2(result, tmp)
        tmp.replace(target)
        write_reports(target, release, checked, source, changed, reference_fns,
                      {f.start: f for f in result_fns}, placed)
        print(f"  swapped: {target} (unnamed original kept as {fresh.name})")
    return checked


DEMO_RELEASE = "IDA55_MOMDEM"
# how strongly a code match ties a demo function to a 1.31 function (code_match.Match.how)
HOW_RANK = {"unique": 6, "in-gap": 5, "stub-target": 4, "call-target": 3, "found-in-gap": 2, "similar": 1}


def demo_candidates(cms: Dict[str, "code_match.CodeMatch"], names: Dict[str, Dict[int, str]]):
    """demo start -> the chosen (program, Match, name), and the losing claims. The better match wins (HOW_RANK, then
    similarity); on a tie the WIZARDS name. A name already given to a better-ranked demo function is not used again.
    Powered by Claude."""
    claims: Dict[int, list] = {}
    for exe, cm in cms.items():
        for o, m in cm.matches.items():
            claims.setdefault(m.rel.start, []).append((exe, m, names[exe].get(o, m.ref.name)))

    def rank(c):
        """Sort key, best first. Powered by Claude."""
        exe, m, _ = c
        return (-HOW_RANK.get(m.how, 0), -m.similarity, 0 if exe == "WIZARDS" else 1)

    chosen, lost = {}, []
    for start in sorted(claims, key=lambda s: rank(min(claims[s], key=rank))):
        cs = sorted(claims[start], key=rank)
        chosen[start] = cs[0]
        lost += [(start, c) for c in cs[1:]]
    used: Dict[str, int] = {}
    for start in sorted(chosen, key=lambda s: rank(chosen[s])):
        n = chosen[start][2]
        if plan.copies_name(n) and n in used:
            lost.append((start, chosen.pop(start)))
            continue
        used[n] = start
    return chosen, lost


def sync_demo(swap: bool, redo: bool) -> plan.Verify:
    """The MoM demo: one combined program (MAGIC.EXE) with code from both 1.31 programs. Powered by Claude."""
    return sync_combined(DEMO_RELEASE, "MAGIC", swap, redo, {}, "demo")


MIN_SIMILAR_OTHER = 0.80      # a "similar" match into another program (ITEMMAKE) needs at least this similarity
MIN_CHANGED_OTHER = 0.85      # ... and a non-unique match with changed code at least this


def itemmake_library(release: str) -> Dict[int, str]:
    """IDA start -> Part 0 name of every library address in this release's ITEMMAKE (the lib-match table of the
    target whose EXE built it, run_lib_match.py): the code match leaves them alone. Powered by Claude."""
    import run_lib_match
    for t in run_lib_match.TARGETS:
        if any(idb.parent.name == release for idb in run_lib_match.databases(t)):
            return {int(r["ida_linear"], 16): r["name"] for r in run_lib_match.read_table(t)}
    raise ReleaseSyncError(f"{release}: no lib-match table for its ITEMMAKE.EXE; run run_lib_match.py first")


def sync_combined(release: str, program: str, swap: bool, redo: bool, keep: Dict[int, str],
                  tag: str) -> plan.Verify:
    """One program with code from both 1.31 programs (the demo's MAGIC.EXE; ITEMMAKE.EXE, which shares the game
    libraries): matched by code against 1.31 WIZARDS and 1.31 MAGIC; each function takes the name of its better
    match. keep: starts that keep their name (Part 0's library names); no other function is given a library name.
    Powered by Claude."""
    folder = DASM_ROOT / release
    target, fresh = folder / f"{program}.idb", folder / f"{program}.fresh.idb"
    if fresh.exists() and not redo:
        print(f"{release}: done before ({fresh.name} exists); skipped")
        return None
    step = OUT / release / program
    start_idb = target
    if redo and fresh.exists():
        start_idb = step / "input" / f"{program}.idb"
        start_idb.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(fresh, start_idb)
    (step / (program + plan.CHANGED)).unlink(missing_ok=True)
    unnamed = step / "fresh-export" / f"{program}.idb{export_mod.JSON_SUFFIX}"
    if redo or not unnamed.is_file():
        unnamed = export(fresh if fresh.exists() else target, step / "fresh-export")
    demo_fns = plan.load_functions(unnamed)
    demo_exe = ExeLayout(folder / f"{program}.EXE", plan.load_segments(unnamed))
    cms, names, sources = {}, {}, {}
    for exe in EXES:
        sources[exe] = plan.load_functions(source_json(exe))
        names[exe] = {f.start: f.name for f in sources[exe]}
        ref = reference_json(exe)
        cms[exe] = code_match.match(plan.load_functions(ref), ExeLayout(DASM_ROOT / BASE_RELEASE / f"{exe}.EXE",
                                                                       plan.load_segments(ref)), demo_fns, demo_exe)
        print(f"  {exe} 1.31: matched {len(cms[exe].matches)} of {len(sources[exe])}")
    chosen, lost = demo_candidates(cms, names)
    if keep:
        from library_names import protect
        library_names = set(keep.values()) | set(protect.protected("WIZARDS").values()) \
            | set(protect.protected("MAGIC").values())
        held = {s: c for s, c in chosen.items() if s in keep or c[2] in library_names}
        for s in held:
            lost.append((s, chosen.pop(s)))
        print(f"  {len(held)} matches left alone: Part 0 library code, or a library name for another address")
        # another program, not another build: a loose "similar" match is a different routine (ITEMMAKE 1.31's
        # Load_SPELLDAT 0.65, PageFlip_FX 0.70); from 0.81 up they are 1.31's routines from another build
        # and a changed routine found other than uniquely needs MIN_CHANGED_OTHER (1.31's Add_Item 0.83, absorbed by
        # IDA into its neighbour; 1.00's "Redraw_Expanding_Box_Lines" 0.80, the tail of the routine before it)
        weak = {s: c for s, c in chosen.items()
                if c[1].how == "similar" and c[1].similarity < MIN_SIMILAR_OTHER
                or c[1].how != "unique" and c[1].status == "changed" and c[1].similarity < MIN_CHANGED_OTHER}
        # a match that runs on into a function IDA has is not that routine
        import bisect
        starts = sorted(f.start for f in demo_fns)
        for s, c in chosen.items():
            k = bisect.bisect_right(starts, s)
            if k < len(starts) and starts[k] < c[1].rel.end and c[1].how != "unique":
                weak[s] = c
        for s in weak:
            lost.append((s, chosen.pop(s)))
        print(f"  {len(weak)} weak matches not used: "
              + ", ".join(f"{c[2]} {c[1].how} {c[1].status} {c[1].similarity:.2f}" for c in weak.values()))
    functions = sorted((plan.Function(m.rel.start, m.rel.end, n, m.rel.chunks) for _, m, n in chosen.values()),
                       key=lambda f: f.start)
    marked = {s: ("code" if m.status == "changed" else "operands") for s, (_, m, _) in chosen.items()
              if m.status != "same"}
    print(f"  {tag}: {len(functions)} of {len(demo_fns)} functions named ("
          + ", ".join(f"{e} {sum(1 for c in chosen.values() if c[0] == e)}" for e in EXES)
          + f"); {len(lost)} losing claims; {sum(1 for k in marked.values() if k == 'code')} changed, "
          f"{sum(1 for k in marked.values() if k == 'operands')} operands differ")
    label = f"{release} {program}"
    result = run_idc(start_idb, plan.render_idc(functions, {}, release.replace("IDA55_", ""), label, "", marked),
                     step)
    after = export(result, step / "after")
    result_fns = plan.load_functions(after)
    checked = plan.verify(functions, result_fns, {})
    by_start = {f.start: f for f in result_fns}
    kept_wrong = [(s, n, by_start[s].name) for s, n in keep.items() if s in by_start and by_start[s].name != n]
    for s, n, got in kept_wrong[:10]:
        print(f"    library name lost: {s:X} {n} -> {got}")
    print(f"  verify: missing {len(checked.missing)}, wrong name {len(checked.wrong_name)}, wrong end "
          f"{len(checked.wrong_end)}, extra {checked.extra}")
    for f in checked.missing[:10]:
        print(f"    missing {f.start:X} {f.name}")
    for f, got in checked.wrong_name[:10]:
        print(f"    name {f.start:X} {f.name} -> {got}")
    for f, owner in checked.absorbed:
        print(f"    absorbed {f.start:X} {f.name} into {owner.name} by IDA's analysis (name kept as a label)")
    allowed = [f for f in checked.missing if f.name == "LUDIV@"]
    checked.missing = [f for f in checked.missing if f not in allowed]
    if not checked.ok or kept_wrong:
        raise ReleaseSyncError(f"{label}: verify failed; nothing swapped. Result kept: {result}")
    if swap:
        if not fresh.exists():
            shutil.copy2(target, fresh)
        tmp = target.with_name(target.name + ".tmp")
        shutil.copy2(result, tmp)
        tmp.replace(target)
        write_demo_reports(target, chosen, lost, cms, sources, checked, len(demo_fns), release, tag)
        print(f"  swapped: {target} (the database before these names kept as {fresh.name})")
    return checked


def write_demo_reports(target: Path, chosen, lost, cms, sources, checked: plan.Verify, demo_count: int,
                       release: str = DEMO_RELEASE, tag: str = "demo") -> None:
    """<EXE>.release-names.txt, <EXE>.<tag>-map-vs-131.tsv (every function and the 1.31 function it came from)
    and <EXE>.not-in-<tag>.tsv (1.31 functions nothing matched) next to the IDB (tag: demo, itemmake).
    Powered by Claude."""
    program = target.stem
    by_program = {e: sum(1 for c in chosen.values() if c[0] == e) for e in EXES}
    hows: Dict[str, int] = {}
    for _, m, _ in chosen.values():
        hows[m.how] = hows.get(m.how, 0) + 1
    kinds: Dict[str, int] = {}
    for _, m, _ in chosen.values():
        kinds[m.status] = kinds.get(m.status, 0) + 1
    target.with_name(f"{program}.release-names.txt").write_text(
        f"names_from=C:\\STU_DASM\\IDA55_MOM131\\{{WIZARDS,MAGIC}}.idb (ReMoM-synced), by code against both 1.31 programs; "
        f"each {tag} function takes its better match's name (unique > in-gap > stub > call > found-in-gap > similar, "
        f"then similarity; tie: WIZARDS)\ntool=Piethawn run_release_name_sync.py\n"
        f"date={datetime.now().isoformat(timespec='seconds')}\nrelease={release}\n{tag}_functions={demo_count}\n"
        f"named={len(chosen)}\n" + "".join(f"named_from_{e}={v}\n" for e, v in by_program.items())
        + "".join(f"matched_{k}={v}\n" for k, v in sorted(hows.items()))
        + "".join(f"status_{k}={v}\n" for k, v in sorted(kinds.items()))
        + f"losing_claims={len(lost)}\nmissing={len(checked.missing)}\nwrong_name={len(checked.wrong_name)}\n"
        f"wrong_end={len(checked.wrong_end)}\nabsorbed={len(checked.absorbed)}\n"
        + "".join(f"absorbed_function={f.start:X} {f.name} (now inside {o.name}; the name stays as a label)\n"
                  for f, o in checked.absorbed), encoding="utf-8")
    rows = ["start\tend\tname\tprogram_131\tstart_131\thow\tstatus\tsimilarity\tcalls_agree\tother_claims"]
    others: Dict[int, list] = {}
    for s, (e, m, n) in lost:
        others.setdefault(s, []).append(f"{e}:{m.ref.start:X}:{n}:{m.how}:{m.similarity:.2f}")
    for s in sorted(chosen):
        e, m, n = chosen[s]
        rows.append(f"{s:X}\t{m.rel.end:X}\t{n}\t{e}\t{m.ref.start:X}\t{m.how}\t{m.status}\t{m.similarity:.2f}\t"
                    f"{m.calls[0]}/{m.calls[1]}\t{'; '.join(others.get(s, []))}")
    target.with_name(f"{program}.{tag}-map-vs-131.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    placed = {(e, m.ref.start) for e, m, _ in chosen.values()}
    miss = ["program_131\tstart_131\tname"]
    for e in EXES:
        miss += [f"{e}\t{f.start:X}\t{f.name}" for f in sources[e] if (e, f.start) not in placed]
    target.with_name(f"{program}.not-in-{tag}.tsv").write_text("\n".join(miss) + "\n", encoding="utf-8")


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """CLI. Powered by Claude."""
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--game", choices=("mom", "moo1"), default="mom")
    use_game(pre.parse_known_args(argv)[0].game)
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--game", choices=("mom", "moo1"), default="mom",
                   help="moo1: MoO1 ORION / STARMAP, from the named 1.3 databases (base IDA55_MOO1130_official).")
    p.add_argument("--release", nargs="+", required=True, help="Folders under J:\\STU_DASM, e.g. IDA55_MOM140n.")
    p.add_argument("--exe", nargs="+", default=list(EXES), choices=EXES)
    p.add_argument("--no-swap", action="store_true", help="Keep the result in out/ and leave the target alone.")
    p.add_argument("--redo", action="store_true", help="Run again from <EXE>.fresh.idb.")
    p.add_argument("--itemmake", action="store_true",
                   help="Name each release's ITEMMAKE.idb by code against 1.31 WIZARDS and MAGIC (like the demo; the "
                        "lib-match library names stay).")
    p.add_argument("--allow-missing", nargs="*", default=["LUDIV@"],
                   help="Source functions IDA's analysis removes again (default: LUDIV@, Borland's 5-byte long-"
                        "division entry, which N_LUDIV@ falls into). Reported, not fatal.")
    return p.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the releases in order; 1.31 first when it is listed. Powered by Claude."""
    args = parse_args(argv)
    releases = sorted(args.release, key=lambda r: r != BASE_RELEASE)
    for release in releases:
        if release == DEMO_RELEASE:                       # one combined program; --exe does not apply
            print(f"{DEMO_RELEASE} MAGIC (the demo): matched by code against 1.31 WIZARDS and MAGIC")
            sync_demo(not args.no_swap, args.redo)
            continue
        if args.itemmake:                                 # ITEMMAKE.EXE: one program, like the demo
            print(f"{release} ITEMMAKE: matched by code against 1.31 WIZARDS and MAGIC; library code left alone")
            sync_combined(release, "ITEMMAKE", not args.no_swap, args.redo, itemmake_library(release), "itemmake")
            continue
        for exe in args.exe:
            sync_one(release, exe, not args.no_swap, args.redo, args.allow_missing)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ReleaseSyncError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(3)
