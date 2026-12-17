#!/usr/bin/env python3
"""
Part 0 for the Miles AIL code: the library names of AIL 2.14's API module (AIL.OBJ) in MoO1 1.3 and MoM 1.31.

    c:/python314/python.exe -B run_ail_names.py

MoO1 1.3 (ORION, STARMAP) and MoM 1.31 (WIZARDS, MAGIC) all link AIL.OBJ, the "Linkable API module" of John Miles'
IBM Audio Interface Library V2.14 (Miles Design, 14-Nov-92; open-source freeware since 26-May-2000). Its source is
AIL.ASM (ReMoM frozen/bin-mom-v131/src/ail, moo1_130 src/ail: the same file); AIL.OBJ is it assembled as both
rebuilds do (TASM 3.1 /ml /m /w+, USE_INT8 and DIGPAK on, DIGPAK_SHARE off); in/library-names/AIL214/AIL.OBJ is
moo1_130's work/bcc/L/AIL.OBJ (md5 4ea28a4ee464bfc99310edafc4807d57). library_names/lib_match.py places its
6404-byte code segment, unique, in each of the four EXEs.

Names: every PROC the configuration assembles (107; the RTC_* / CMOS procedures are under IF NOT USE_INT8), in
source order. The 67 PUBLIC ones are at the offsets AIL.OBJ gives (name: the C name, AIL.H's; symbol: _name; rule
cdecl). The other 40 have no symbol in the OBJ: they take the routine starts of the MoM 1.31 WIZARDS reference
database inside the module, one per PROC in source order. That is checked: WIZARDS has exactly one routine per PROC,
every public's routine is at the public's offset, every PROC with arguments starts push bp / mov bp,sp, and the
other three databases have no routine start in the module that isn't one of these (rule local, symbol the PROC
name).

Writes in/library-names/AIL214.ail-match.tsv, one row per EXE and PROC:
  exe  module_start  module_offset  ida_linear  name  symbol  rule  library  module  how
ida_linear: 0x10000 + load image offset (the ledger's frame for all four).
"""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT))

from library_names import lib_match  # noqa: E402
from function_mesh.ledger_build import REF  # noqa: E402

AIL_ASM = Path(r"C:\STU\devel\ReMoM\frozen\bin-mom-v131\src\ail\AIL.ASM")
AIL_OBJ = REPO_ROOT / "in" / "library-names" / "AIL214" / "AIL.OBJ"   # copied from moo1_130 work/bcc/L
NOT_ASSEMBLED = (r"^\s*IF NOT USE_INT8\b", r"^\s*ENDIF\b")      # the RTC / CMOS block, the only one with PROCs
EXES = (("MOM", "WIZARDS"), ("MOM", "MAGIC"), ("MOO1", "ORION"), ("MOO1", "STARMAP"))
LOAD_BASE = 0x10000
OUT = REPO_ROOT / "in" / "library-names" / "AIL214.ail-match.tsv"
HEAD = ["exe", "module_start", "module_offset", "ida_linear", "name", "symbol", "rule", "library", "module", "how"]


def procs(text: str) -> List[Tuple[str, bool]]:
    """(name, has arguments) of every PROC the configuration assembles, in source order."""
    out, skip = [], False
    for line in text.splitlines():
        code = line.split(";")[0]
        if not skip and re.match(NOT_ASSEMBLED[0], code):
            skip = True
        elif skip and re.match(NOT_ASSEMBLED[1], code):
            skip = False
        elif not skip:
            m = re.match(r"^(\w+)\s+PROC\b(.*)", code)
            if m:
                out.append((m.group(1), bool(m.group(2).strip())))
    return out


def ref_starts(game: str, exe: str, lo: int, hi: int) -> List[int]:
    """The reference database's routine starts in [lo, hi), ledger frame."""
    fns = json.loads(REF[(game, exe)][0].read_text(encoding="utf-8"))["functions"]
    return sorted(a for a in (int(f["start_linear"], 16) for f in fns) if lo <= a < hi)


def main() -> int:
    plist = procs(AIL_ASM.read_text(encoding="latin-1"))
    (mod,) = lib_match.modules([AIL_OBJ])
    (seg,) = [s for si, s in mod.code_segments()]
    code = bytes(seg.data)
    pub = {n: off for n, si, off, local in mod.publics}
    starts: Dict[Tuple[str, str], int] = {}
    for game, exe in EXES:
        img = REF[(game, exe)][1].read_bytes()
        header = int.from_bytes(img[8:10], "little") * 16
        placed = [p for p in lib_match.match(img, [mod])]
        if len(placed) != 1 or placed[0].how != "unique":
            raise SystemExit(f"{exe}: AIL.OBJ placed {[(p.start, p.how) for p in placed]}")
        starts[(game, exe)] = placed[0].start - header + LOAD_BASE
    w0 = starts[("MOM", "WIZARDS")]
    offs = [a - w0 for a in ref_starts("MOM", "WIZARDS", w0, w0 + len(code))]
    if len(offs) != len(plist):
        raise SystemExit(f"WIZARDS: {len(offs)} routines in AIL.OBJ's code, {len(plist)} PROCs")
    table = list(zip(plist, offs))
    bad = [(n, o) for (n, _), o in table if "_" + n in pub and pub["_" + n] != o]
    bad += [(n, o) for (n, args), o in table if args and code[o:o + 3] != b"\x55\x8b\xec"]
    if bad or sum("_" + n in pub for (n, _), _o in table) != len(pub):
        raise SystemExit(f"PROC order check failed: {bad}")
    known = {o for _p, o in table}
    rows = []
    for game, exe in EXES:
        s = starts[(game, exe)]
        extra = [a for a in ref_starts(game, exe, s, s + len(code)) if a - s not in known]
        if extra:
            raise SystemExit(f"{exe}: routine starts not at a PROC: {[f'{a:06X}' for a in extra]}")
        for (name, _args), o in table:
            public = "_" + name in pub
            rows.append({"exe": exe, "module_start": f"{s:06X}", "module_offset": f"{o:04X}",
                         "ida_linear": f"{s + o:06X}", "name": name, "symbol": "_" + name if public else name,
                         "rule": "cdecl" if public else "local", "library": "AIL.OBJ", "module": "AIL.ASM",
                         "how": "public" if public else "proc order"})
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, HEAD, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{OUT.name}: {len(table)} PROCs ({len(pub)} public) x {len(EXES)} EXEs; module at "
          + ", ".join(f"{exe} {a:06X}" for (_g, exe), a in starts.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
