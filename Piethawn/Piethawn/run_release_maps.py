"""Hand-off function maps for the MoM releases named from 1.31 (run_release_name_sync.py): by address for 1.40n-1.60.00,
by code for 1.00-1.30.

Writes out/release-maps/:
  <EXE>.<release>.map.tsv   one row per function in that release's named database
  <EXE>.by-release.tsv      one row per 1.31 function, its address range, file offset and status in every release
  <EXE>.<release>.overlays.tsv  where each WIZARDS/MAGIC overlay's code is in the EXE file
  README.md                 what the columns mean
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT))

from release_name_sync import plan  # noqa: E402
from release_name_sync.exe_layout import ExeLayout  # noqa: E402

DASM_ROOT = Path(r"J:\STU_DASM")
SYNC_OUT = REPO_ROOT / "out" / "release-name-sync"
OUT = REPO_ROOT / "out" / "release-maps"
BASE = "IDA55_MOM131"
RELEASES = ("IDA55_MOM100", "IDA55_MOM101", "IDA55_MOM110", "IDA55_MOM120", "IDA55_MOM130", "IDA55_MOM131", "IDA55_MOM140n", "IDA55_MOM15000", "IDA55_MOM15100", "IDA55_MOM15203", "IDA55_MOM16000")
EXES = ("MAGIC", "WIZARDS")
REPORT_LINE = re.compile(r"^(patched_missing_function|absorbed_function|allowed_missing)=([0-9A-F]+) (\S+) "
                         r"\(1\.31: ([0-9A-F]+);")
SPECIAL = {"patched_missing_function": "needs-review", "absorbed_function": "absorbed", "allowed_missing": "label-only"}


def segments(path: Path) -> List[Tuple[int, int, str]]:
    """(start_linear, end_linear, name) of each segment in a functions export. Powered by Claude."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return sorted((int(s["start_linear"], 16), int(s["end_linear"], 16), s["name"]) for s in data["segments"])


def seg_address(linear: int, segs: List[Tuple[int, int, str]]) -> Tuple[str, str]:
    """IDA segment name and paragraph:offset (IDA loads the EXE at 1000:0000) for a linear address.
    Powered by Claude."""
    for start, end, name in segs:
        if start <= linear < end:
            para = start >> 4
            return name, f"{para:04X}:{linear - (para << 4):04X}"
    return "", ""


def tsv(path: Path) -> List[Dict[str, str]]:
    """Rows of a tab-separated file with a header line. Powered by Claude."""
    lines = path.read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    return [dict(zip(head, line.split("\t"))) for line in lines[1:] if line]


def release_view(release: str, exe: str) -> Tuple[Dict[int, int], Dict[int, str], Dict[int, Tuple[str, str]]]:
    """({1.31 start: release start}, {1.31 start: status}, {1.31 start: (how matched, calls agreeing)}) for one
    release, from the reports next to its IDB. Powered by Claude."""
    folder = DASM_ROOT / release
    where: Dict[int, int] = {}
    status: Dict[int, str] = {}
    how: Dict[int, Tuple[str, str]] = {}
    by_code = "by code" in (folder / f"{exe}.release-names.txt").read_text(encoding="utf-8").split("\n", 1)[0]
    for row in tsv(folder / f"{exe}.address-map-vs-131.tsv"):
        old = int(row["start_131"], 16)
        if row["start"]:
            where[old] = int(row["start"], 16)
            how[old] = (row.get("how", ""), row.get("calls_agree", ""))
        else:
            status[old] = "not-found" if by_code else "unplaced"
    for row in tsv(folder / f"{exe}.changed-vs-131.tsv"):
        status[int(row["start_131"], 16)] = row["kind"]
    for line in (folder / f"{exe}.release-names.txt").read_text(encoding="utf-8").splitlines():
        m = REPORT_LINE.match(line)
        if m:
            status[int(m.group(4), 16)] = SPECIAL[m.group(1)]
    return where, status, how


def short(release: str) -> str:
    """IDA55_MOM16000 -> MOM16000. Powered by Claude."""
    return release.replace("IDA55_", "")


def fmt(v) -> str:
    """Hex, or empty for None. Powered by Claude."""
    return "" if v is None else f"{v:X}"


def build(exe: str) -> None:
    """The tables for one EXE. Powered by Claude."""
    source = plan.load_functions(REPO_ROOT / "in" / f"{exe}.idb.ida55-functions.json")
    views: Dict[str, tuple] = {}
    ends: Dict[str, Dict[int, int]] = {}
    layouts: Dict[str, ExeLayout] = {}
    for release in RELEASES:
        after = SYNC_OUT / release / exe / "after" / f"{exe}.idb.ida55-functions.json"
        segs = segments(after)
        layout = layouts[release] = ExeLayout(DASM_ROOT / release / f"{exe}.EXE", plan.load_segments(after))
        result = {f.start: f for f in plan.load_functions(after)}
        where, status, how = views[release] = release_view(release, exe)
        old_of = {n: o for o, n in where.items()}
        size_131 = {f.start: f.end - f.start for f in source}
        ends[release] = {o: (result[n].end if n in result else n + size_131[o]) for o, n in where.items()}
        rows = ["linear_start\tlinear_end\tsize\tsegment\tseg_offset\tfile_offset\tname\tstatus_vs_131\tstart_131"
                "\tmatch\tcalls_agree"]
        for f in result.values():
            seg, so = seg_address(f.start, segs)
            o = old_of.get(f.start)
            st = status.get(o, "same") if o is not None else "new-in-release"
            h, c = how.get(o, ("", ""))
            rows.append(f"{f.start:X}\t{f.end:X}\t{f.end - f.start}\t{seg}\t{so}\t{fmt(layout.file_offset(f.start))}\t"
                        f"{f.name}\t{st}\t{fmt(o)}\t{h}\t{c}")
        for f in source:                       # 1.31 functions this database has no function for
            n = where.get(f.start)
            if n is not None and n not in result:
                seg, so = seg_address(n, segs)
                h, c = how.get(f.start, ("", ""))
                rows.append(f"{n:X}\t\t\t{seg}\t{so}\t{fmt(layout.file_offset(n))}\t{f.name}\t"
                            f"{status.get(f.start, 'same')}\t{f.start:X}\t{h}\t{c}")
        head, body = rows[0], sorted(rows[1:], key=lambda r: int(r.split("\t", 1)[0], 16))
        unplaced = [f"\t\t\t\t\t\t{f.name}\t{status[f.start]}\t{f.start:X}\t\t" for f in source
                    if status.get(f.start) in ("unplaced", "not-found")]
        (OUT / f"{exe}.{release}.map.tsv").write_text("\n".join([head] + body + unplaced) + "\n", encoding="utf-8")
        ov = ["segment\tida_start\tida_end\tcode_size\tfile_offset\tfixups"]
        for sg in layout.segments:
            if sg.name in layout.overlays:
                base, size, fix = layout.overlays[sg.name]
                ov.append(f"{sg.name}\t{sg.start:X}\t{sg.end:X}\t{size:X}\t{base:X}\t{len(fix)}")
        (OUT / f"{exe}.{release}.overlays.tsv").write_text("\n".join(ov) + "\n", encoding="utf-8")
    segs = segments(SYNC_OUT / BASE / exe / "after" / f"{exe}.idb.ida55-functions.json")
    rows = ["start_131\tsize_131\tsegment\tseg_offset_131\tname\t"
            + "\t".join(f"{short(r)}_start\t{short(r)}_end\t{short(r)}_file_offset\t{short(r)}_status" for r in RELEASES)]
    for f in sorted(source, key=lambda f: f.start):
        seg, so = seg_address(f.start, segs)
        cols = []
        for r in RELEASES:
            where, status, _ = views[r]
            n = where.get(f.start)
            cols.append(f"{fmt(n)}\t{fmt(ends[r].get(f.start))}\t"
                        f"{fmt(layouts[r].file_offset(n) if n is not None else None)}\t{status.get(f.start, 'same')}")
        rows.append(f"{f.start:X}\t{f.end - f.start}\t{seg}\t{so}\t{f.name}\t" + "\t".join(cols))
    (OUT / f"{exe}.by-release.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"{exe}: {len(source)} functions x {len(RELEASES)} releases")


README = """# MoM function maps by release

Built by Piethawn `run_release_maps.py` from the named IDA 5.5 databases in `J:\\STU_DASM\\<release>\\`.

Releases: 1.00, 1.01, 1.10, 1.20, 1.30, 1.31, 1.40n, 1.50.00, 1.51.00, 1.52.03, 1.60.00, for MAGIC.EXE and
WIZARDS.EXE. Names come from the ReMoM-synced 1.31 databases. Not covered yet: ITEMMAKE, the demo.
- 1.40n-1.60.00 were patched in place over 1.31 (same EXE size and header): each 1.31 function is at the same offset
  in its segment, and changes are judged from the EXE file bytes (see "status").
- 1.00-1.30 are earlier builds: code moved, segments and overlays differ (1.00 WIZARDS has 111 overlays, 1.31 has
  115). Their functions were matched to 1.31's by code (see "Matching 1.00-1.30").

## Files
- `<EXE>.by-release.tsv`: one row per 1.31 function. For each release: `<release>_start` / `<release>_end` (its
  IDA address range in that release), `<release>_file_offset` (where its first byte is in that release's EXE file)
  and `<release>_status`. To find the functions a release changed, filter its status column for anything other than
  `same`. Rows are keyed by the 1.31 address (`start_131`), not by name: names are the ReMoM-synced ones, which differ
  from older exports (for example `Test_Bit_Field_Near`, not `Test_Bitfield_Near`).
- `<EXE>.<release>.map.tsv`: every function in that release's database, with its address range, file offset,
  status, and the 1.31 address it came from (`start_131`). For 1.00-1.30 also `match` (how it was matched) and
  `calls_agree` (see below).
- `<EXE>.<release>.overlays.tsv`: each overlay segment's IDA range and the file offset of its code.

## Addresses
- Addresses are linear addresses in IDA's image of the EXE, which starts at 0x10000 (paragraph 1000).
- `segment`: IDA's segment name (`seg000`, `stub121`, `ovr115` and so on).
- `seg_offset`: IDA's paragraph:offset. At run time a non-overlay segment is this paragraph - 0x1000 + the DOS load
  segment.
- WIZARDS.EXE overlays (`ovrNNN`) are loaded by number at run time; IDA lays them end to end. The offset inside
  an overlay is what identifies code.
- `file_offset`: the byte's offset in the EXE file. In the load image (root `segNNN` and `stubNNN` segments) it is
  the MZ header size + (address - 0x10000). Overlay code sits after the load image: (end of load image) + 0x10 (the
  `FBOV` header) + the `fileoff` field of the overlay's stub header (stub bytes 4-7), followed by the overlay's fixup
  list (word offsets; `relsize` = stub bytes 10-11). IDA's overlay addresses do not follow the file.
- 1.00-1.30 have their own addresses throughout (the code moved).
- From 1.31 to 1.60.00 most addresses are the same. The exceptions are in WIZARDS:
  - 1.52.03: `stub147` grew and `ovr147` shrank by 9 bytes, so `ovr148`-`ovr164` start 0x10 earlier in IDA than in
    1.31.
  - 1.60.00: `stub121`, `stub147` and `ovr115` grew (`ovr115` by 0x70) and `ovr147` shrank, so `ovr116`-`ovr147`
    start 0x70 later and `ovr148`-`ovr164` 0x60 later.
  In those overlays the code is where it was inside the overlay. The `<release>_start` columns give each release's
  own address.

## status
Code is compared in the EXE files, over 1.31's ranges for the function, together with the relocations that apply
there (the MZ table for the load image, each overlay's fixup list for overlay code). IDA's own bytes are not used for
1.40n onward. IDA relocates with its own segment paragraphs, and it rewrites each overlay stub entry (file:
`CD 3F <offset> 00`) as `EA <offset> <IDA paragraph>`, so its bytes change wherever an overlay moved in IDA.
- `same`: the file bytes and the relocated positions are identical to 1.31.
- `patched`: small edits; the code is still mostly 1.31's.
- `replaced`: NOP fill, or a far call to new code followed by NOPs.
- `rewritten`: different code in 1.31's place.
- `relocation-only`: the file bytes are identical, but the relocations differ, so the loaded code differs. For
  example, 1.60.00 drops MZ relocations inside `Get_Next_Field_In_Direction`.
- `range-differs`: 1.31's range cannot be read from the release's file (it crosses an overlay's end); check by hand.
- `needs-review`: the code changed and no function fits 1.31's range, usually because the patch no longer starts an
  instruction at 1.31's boundary. The name is kept as a label.
- `unplaced`: the function's overlay changed size and none of the functions IDA found there matches it. These are
  rewritten overlays: in 1.60.00, `ovr115` (item making) and `ovr147` (`Move_Path_Find`); in 1.52.03, `ovr147`. No
  address is given.
- `absorbed`: IDA's analysis folded it into the function before it; the name is kept as a label.
- `label-only`: `LUDIV@`, which IDA's analysis removes every time the database opens.
- The 1.31 status compares the official 1.31 EXE with the EXE the ReMoM-synced database was built from. That EXE
  carries a 4-byte gameplay patch, so 2 WIZARDS functions show as `patched` in 1.31.
- `new-in-release` (map files only): a function the release's database has that 1.31's does not; it has IDA's auto
  name.

## Matching 1.00-1.30
Each function's code is read from both EXE files and disassembled (16-bit x86). Two signatures are compared:
- loose: opcodes and registers only; every immediate, displacement, branch or call target, far pointer and relocated
  word is masked. Used to match.
- strict: only what moves with the code is masked: relocated words, near call and jump targets, far pointers,
  absolute memory addresses (`[disp16]`). Stack offsets, short branches and immediates are kept. Used for the status.

`match` says how a pair was found:
- `unique`: the loose signature (8 bytes or more) occurs once in 1.31 and once in the release.
- `in-gap`: unique within the stretch between two matched neighbours, in order.
- `similar`: aligned in order between matched neighbours, loose similarity 0.6 or more.
- `found-in-gap`: IDA had not made a function there in the release (unreferenced code); the 1.31 code was found in
  the release's bytes between the matched neighbours. The function was created in the release database.
- `call-target`: a matched function calls it at the same position in both releases.
- `stub-target`: an overlay stub entry, matched by the function it loads.

`calls_agree` is `a/b`: of the b calls in the longer of the two functions, a go to functions that were matched to
each other. A match with several calls and 0 agreeing is worth checking by hand (it is counted in
`<EXE>.release-names.txt` as `matches_with_no_call_agreeing`).

Status for 1.00-1.30 (each is "what 1.31 has compared with this release"):
- `same`: equal strict signatures: the same code, only moved.
- `operands-differ`: the same instructions, but some constant or address operand differs (often a string or data
  offset that moved; sometimes a real constant change, such as a bug fix that changes a number).
- `changed`: different code; the similarity (0-1) is in `<EXE>.changed-vs-131.tsv` next to the database.
- `not-found`: no release function has code like it. Either new in a later release or rewritten. 1.31's `ovr158`
  (AI stack orders) is an example: in 1.00 it is 17,108 bytes against 26,107 in 1.31.
"""


def main() -> int:
    """Build the maps. Powered by Claude."""
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for exe in EXES:
        build(exe)
    (OUT / "README.md").write_text(README, encoding="utf-8")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
