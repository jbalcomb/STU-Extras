#!/usr/bin/env python3
"""Borland C++ 3.1's own names for library code that only a release links (MoM 1.00's conio: cprintf, getch, the
video helpers), by the code itself (library_names/lib_match.py, as run_lib_match.py).

    C:/Python314/python.exe -B run_release_lib_names.py [--release IDA55_MOM100 ...]

Each release EXE (J:\\STU_DASM\\<release>\\<EXE>.EXE, MZ) against C0M.OBJ, CM.LIB, MATHM.LIB, OVERLAY.LIB
(J:\\STU_WD\\BCC\\BCPP31\\BORLANDC\\LIB, run_lib_match.py's borland31m set). Linear = 0x10000 + load-image offset.
Only functions that no releases row of the ledger places are listed: the rest are the reference's library
routines, placed by the release maps.

Names follow Part 0: the public without the compiler's underscore. Writes
in/library-names/<release>.<EXE>.bc31-names.tsv in run_starlords_lib_names.py's columns (version BC31; action
same / rename / differs, or library for a function inside a placed module with no public at its start). A release
with nothing to list gets no file. Nothing is written to any database.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from library_names import lib_match  # noqa: E402
from run_lib_match import LIBS, LOCAL_LABELS  # noqa: E402

DASM = Path("J:/STU_DASM")
LEDGER = Path("C:/STU/devel/STU-Extras/SimTex_Styles/ledger")
OUT = HERE / "in" / "library-names"
RELEASES = ("IDA55_MOMDEM", "IDA55_MOM100", "IDA55_MOM101", "IDA55_MOM110", "IDA55_MOM120", "IDA55_MOM130",
            "IDA55_MOO1_1993-09-10", "IDA55_MOO1_1993-09-27", "IDA55_MOO1_1993-10-08", "IDA55_MOO1120")
EXES = ("WIZARDS", "MAGIC", "ORION", "STARMAP")
COLS = ["address", "name", "aliases", "version", "library", "object", "how", "bytes", "ida_name", "inside", "action"]
DUMMY = re.compile(r"^(sub|nullsub|j_sub|loc|unknown_libname)_")


def c_name(public: str) -> str:
    return public[1:] if public.startswith("_") else public


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--release", nargs="+", default=list(RELEASES))
    args = ap.parse_args(argv)
    mods = lib_match.modules(LIBS["borland31m"])
    with open(LEDGER / "releases.tsv", encoding="utf-8", newline="") as fh:
        # a release's own routines (key <GAME>.<EXE>@<release>.<addr>, made from these files) are not placements
        placed_rows = {(r["release"], r["exe"], int(r["addr"], 16))
                       for r in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)
                       if f"@{r['release']}." not in r["routine"]}
    for rel in args.release:
        for exe in EXES:
            ep, dp = DASM / rel / f"{exe}.EXE", DASM / rel / f"{exe}.idb.ida55-functions.json"
            if not ep.is_file() or not dp.is_file():
                continue
            data = ep.read_bytes()
            lo, hi = lib_match.load_image(data)
            placed = lib_match.match(data, mods, lo, hi)
            lin = lambda fo: 0x10000 + fo - lo
            spans = sorted(((lin(p.start), lin(p.end), p) for p in placed), key=lambda t: t[:2])
            pubs = {}
            for h in lib_match.hits(placed):
                pubs.setdefault(lin(h.file_offset), []).append(h)
            rows = []
            for f in json.load(open(dp))["functions"]:
                a = int(f["start_linear"], 16)
                if (rel, exe, a) in placed_rows:
                    continue
                p = next((p for s, e, p in spans if s <= a < e), None)
                if p is None:
                    continue
                hs = pubs.get(a, [])
                main_ = [h for h in hs if h.how != "twin"] or hs
                names = []
                for h in main_ + [h for h in hs if h not in main_]:
                    if c_name(h.name) not in names:
                        names.append(c_name(h.name))
                name = names[0] if names else ""
                inside = ""
                if not name:
                    # a routine with no symbol in its module: the RTL source's name at its offset (LOCAL_LABELS,
                    # borland31m.locals.tsv); at no listed offset, the routine it falls in (a piece IDA cut off)
                    off = a - lin(p.start)
                    locs = LOCAL_LABELS.get(p.module.name.upper(), [])
                    name = next((n for o, n, _ in locs if o == off), "")
                    if not name:
                        starts = [(lin(h.file_offset), c_name(h.name)) for h in lib_match.hits(placed)
                                  if lin(p.start) <= lin(h.file_offset) <= a]
                        starts += [(lin(p.start) + o, n) for o, n, _ in locs if o <= off]
                        inside = max(starts)[1] if starts else ""
                action = ("library" if not name else "same" if f["name"] in names else
                          "rename" if DUMMY.match(f["name"]) else "differs")
                rows.append({"address": f"{a:06X}", "name": name, "aliases": " ".join(names[1:]), "version": "BC31",
                             "library": p.module.library, "object": p.module.name, "how": p.how,
                             "bytes": str(p.length), "ida_name": f["name"], "inside": inside, "action": action})
            if not rows:
                continue
            path = OUT / f"{rel}.{exe}.bc31-names.tsv"
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write("\t".join(COLS) + "\n")
                for r in rows:
                    fh.write("\t".join(r[c] for c in COLS) + "\n")
            print(f"{rel} {exe}: {len(placed)} modules; {dict(Counter(r['action'] for r in rows))} -> {path.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
