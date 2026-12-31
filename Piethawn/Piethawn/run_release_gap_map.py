#!/usr/bin/env python3
"""Release functions no release map places (made since the maps, where IDA had left code outside any function:
patch-function-fix-16/-19), placed on their reference routine when the code is the same: ledger_build's shape
(instructions with addresses blanked) and the same compared constants, one reference routine of the same EXE (the
demo's MAGIC: WIZARDS or MAGIC) that has no row in that release and EXE yet. Ambiguous or unmatched functions are
listed for SimTex_Styles' tier-3 review, not placed. Byte-identical copies of one routine (Inverse_Gray_Scale_Bitmap
and ...2) are placed in the reference's order, the first copy on the first routine, whatever placed them before.

Reads the ledger (routines.tsv, releases.tsv), the reference dumps (ledger_build.REF) and each release's function dump
(J:/STU_DASM/<release>/<EXE>.idb.ida55-functions.json). Writes out/release-maps/release.gap-map.tsv (routine,
release, exe, linear_start, how "code compare", code "same", similarity) and release.gap-unplaced.tsv (release, exe,
address, ida_name, size, why). ledger_build reads the map.

  C:/Python314/python.exe -B run_release_gap_map.py
"""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from function_mesh.ledger_build import (DASM, LEDGER, MOM_RELEASES, MOO1_RELEASES, REF, constants, disasm,  # noqa: E402
                                        read_tsv, rkey, shape)

OUT = ROOT / "out" / "release-maps"
MAP = OUT / "release.gap-map.tsv"
UNPLACED = OUT / "release.gap-unplaced.tsv"
WITHDRAWN = OUT / "release.gap-withdrawn.tsv"
COLS = ["routine", "release", "exe", "linear_start", "how", "code", "similarity"]
# (release, exe) -> (game, the reference EXEs a function may match)
TARGETS = {**{(r, x): ("MOM", (x,)) for r in MOM_RELEASES for x in ("WIZARDS", "MAGIC")},
           ("IDA55_MOMDEM", "MAGIC"): ("MOM", ("WIZARDS", "MAGIC")),
           **{(r, x): ("MOO1", (x,)) for r in MOO1_RELEASES for x in ("ORION", "STARMAP")}}


def sig(hexbytes: str):
    insns = disasm(bytes.fromhex(hexbytes), 16)
    return (shape(insns), constants(insns)) if insns else None


def neighbours(placed, a):
    """The reference (exe, addr) of the nearest placed functions before and after release address a."""
    lo = next((ref for addr, ref in reversed(placed) if addr < a), None)
    hi = next((ref for addr, ref in placed if addr > a), None)
    return lo, hi


def main() -> int:
    routines = {r["routine"]: r for r in read_tsv(LEDGER / "routines.tsv")}
    own = {(r["routine"], r["release"], r["exe"], r["linear_start"]) for r in read_tsv(MAP)}
    # rows it withdrew come back while it decides again (ledger_build leaves them out)
    back = read_tsv(WITHDRAWN)
    releases = [r for r in read_tsv(LEDGER / "releases.tsv")            # less the rows this map wrote before
                if (r["routine"], r["release"], r["exe"], r["addr"]) not in own] + back
    placed = {(r["release"], r["exe"], int(r["addr"], 16)) for r in releases if "@" not in r["release"]}
    has_row = {(r["routine"], r["release"], r["exe"]) for r in releases}
    by_sig = defaultdict(list)                       # (game, exe, signature) -> reference keys
    ref_bytes = {}
    by_raw = defaultdict(list)                       # (game, exe, bytes) -> reference keys
    for (game, exe), (dump, _exe_path, _code) in REF.items():
        if game == "MOO2":
            continue
        for f in json.loads(Path(dump).read_text(encoding="utf-8"))["functions"]:
            a = int(f["start_linear"], 16) + (0 if game == "MOM" else 0)
            key = rkey(game, exe, a)
            if key in routines and routines[key]["kind"] != "stub":
                by_sig[(game, exe, sig(f["bytes_hex"]))].append(key)
                ref_bytes[key] = f["bytes_hex"]
                by_raw[(game, exe, f["bytes_hex"])].append(key)
    # placed release functions in address order: (release, exe) -> [(release addr, (reference exe, reference addr))]
    where = defaultdict(list)
    for r in releases:
        if "@" not in r["routine"] and r["routine"].split(".")[0] != "MOO2":
            _g, x, a = r["routine"].split(".")
            where[(r["release"], r["exe"])].append((int(r["addr"], 16), (x, int(a, 16))))
    for v in where.values():
        v.sort()
    # the Borland library match's names of release functions, and the reference routines' tier 1 names
    libname = {}
    for path in (ROOT / "in" / "library-names").glob("*.bc31-names.tsv"):
        rel, exe = path.name.split(".")[:2]
        for r in read_tsv(path):
            libname[(rel, exe, int(r["address"], 16))] = r["name"]
    tier1 = {n["routine"]: n["name"] for n in read_tsv(LEDGER / "names.tsv") if n["tier"] == "1"}
    rows, left, moved = [], [], []
    sig_of = {}
    row_at = {(r["release"], r["exe"], int(r["addr"], 16)): r for r in releases}

    def match(game, ref_exes, rel, exe, a, s):
        """The one reference routine with this code that has no row in the release's EXE, or None; and how many
        reference routines have the code."""
        keys = [k for x in ref_exes for k in by_sig.get((game, x, s), []) if (k, rel, exe) not in has_row]
        alike = len(keys)
        if len(keys) > 1 and (rel, exe, a) in libname:     # look-alikes: the one with the library's name
            keys = [k for k in keys if tier1.get(k) == libname[(rel, exe, a)]] or keys
        if len(keys) > 1:      # look-alikes: the one between the reference routines of its placed neighbours
            lo, hi = neighbours(where.get((rel, exe), []), a)
            keys = [k for k in keys if lo is not None and hi is not None and k.split(".")[1] == lo[0] == hi[0]
                    and lo[1] < int(k.split(".")[2], 16) < hi[1]]
        return (keys[0] if len(keys) == 1 else None), alike

    # the same bytes, relative jumps and constants included, as one reference routine and no other function of the
    # release EXE (AIL's mov ax,N / jmp entries, which the shape and a map's similarity cannot tell apart): that
    # routine, whatever a map placed there or placed the routine on
    fixed = set()
    for (rel, exe), (game, ref_exes) in sorted(TARGETS.items()):
        path = DASM / rel / f"{exe}.idb.ida55-functions.json"
        if not path.is_file():
            continue
        funcs = json.loads(path.read_text(encoding="utf-8"))["functions"]
        count = defaultdict(int)
        for f in funcs:
            count[f["bytes_hex"]] += 1
        for f in funcs:
            keys = [k for x in ref_exes for k in by_raw.get((game, x, f["bytes_hex"]), [])]
            if len(keys) != 1 or count[f["bytes_hex"]] != 1 or len(f["bytes_hex"]) < 10:
                continue
            k, a = keys[0], int(f["start_linear"], 16)
            old = row_at.get((rel, exe, a))
            if old is not None and (old["routine"] == k or "@" in old["routine"] or old["how"] in ("reference", "review")):
                fixed.add((rel, exe, a))
                continue
            others = [r for r in releases if r["routine"] == k and r["release"] == rel and r["exe"] == exe]
            if any(r["how"] in ("reference", "review") for r in others):
                continue
            for r in ([old] if old is not None else []) + others:
                moved.append({"routine": r["routine"], "release": rel, "exe": exe, "addr": r["addr"], "how": r["how"],
                              "code": r["code"], "similarity": r.get("similarity", ""),
                              "note": f"code compare: {r['addr']} is not {r['routine']}'s bytes; {k}'s bytes are at {a:06X}"})
                has_row.discard((r["routine"], rel, exe))
                row_at.pop((rel, exe, int(r["addr"], 16)), None)
                placed.discard((rel, exe, int(r["addr"], 16)))
            has_row.add((k, rel, exe))
            rows.append({"routine": k, "release": rel, "exe": exe, "linear_start": f"{a:06X}",
                         "how": "code compare", "code": "same", "similarity": ""})
            placed.add((rel, exe, a))
            fixed.add((rel, exe, a))
    # a function placed by a map on a routine whose code is not the same (IDA had held several routines in one
    # function, 1.00-1.30's ctype functions): moved to the routine with its exact code, when there is one
    for (rel, exe), (game, ref_exes) in sorted(TARGETS.items()):
        path = DASM / rel / f"{exe}.idb.ida55-functions.json"
        if not path.is_file():
            continue
        for f in json.loads(path.read_text(encoding="utf-8"))["functions"]:
            a = int(f["start_linear"], 16)
            old = row_at.get((rel, exe, a))
            if (rel, exe, a) in fixed or old is None or old["code"] == "same" or "@" in old["routine"] or old["how"] in ("reference", "review"):
                continue
            s = sig(f["bytes_hex"])
            if (game, old["routine"].split(".")[1], s) in by_sig and old["routine"] in by_sig[(game, old["routine"].split(".")[1], s)]:
                continue
            k, _alike = match(game, ref_exes, rel, exe, a, s)
            # only code no other reference routine has: look-alikes (help-list setters differ in data addresses,
            # which the shape blanks) stay where the map's own evidence put them
            if sum(len(by_sig.get((game, x, s), [])) for x in ref_exes) != 1:
                continue
            if k and k != old["routine"]:
                moved.append({"routine": old["routine"], "release": rel, "exe": exe, "addr": old["addr"],
                              "how": old["how"], "code": old["code"], "similarity": old.get("similarity", ""),
                              "note": f"code compare: the function is {k}'s code; IDA had held several routines in it"})
                has_row.discard((old["routine"], rel, exe))
                has_row.add((k, rel, exe))
                rows.append({"routine": k, "release": rel, "exe": exe, "linear_start": f"{a:06X}",
                             "how": "code compare", "code": "same", "similarity": ""})
                placed.add((rel, exe, a))
    for (rel, exe), (game, ref_exes) in sorted(TARGETS.items()):
        path = DASM / rel / f"{exe}.idb.ida55-functions.json"
        if not path.is_file():
            continue
        for f in json.loads(path.read_text(encoding="utf-8"))["functions"]:
            a = int(f["start_linear"], 16)
            if (rel, exe, a) in placed or f.get("segment", "").startswith("stub") or f["start_ea"].startswith("stub"):
                continue
            s = sig(f["bytes_hex"])
            k, alike = match(game, ref_exes, rel, exe, a, s)
            if alike > 1:
                sig_of[(rel, exe, a)] = s
            if k:
                has_row.add((k, rel, exe))
                rows.append({"routine": k, "release": rel, "exe": exe, "linear_start": f"{a:06X}",
                             "how": "code compare", "code": "same", "similarity": ""})
            else:
                left.append({"release": rel, "exe": exe, "address": f"{a:06X}", "ida_name": f["name"],
                             "size": str(int(f["end_linear"], 16) - a),
                             "why": f"same code as {alike} reference routines, none between its placed neighbours"
                             if alike > 1 else "no reference routine with the same code"})
    # runs of look-alikes (AIL's mov ax,N / jmp entries): a run of unplaced release functions between two placed
    # neighbours, matched in order to the reference routines between theirs that have no row in the release, when
    # the counts are the same and each pair has the same code
    for (rel, exe), (game, ref_exes) in sorted(TARGETS.items()):
        here = sorted([(a, ref) for a, ref in where.get((rel, exe), [])] +
                      [(int(r["linear_start"], 16), (r["routine"].split(".")[1], int(r["routine"].split(".")[2], 16)))
                       for r in rows if r["release"] == rel and r["exe"] == exe])
        todo = sorted(a for (r_, x_, a) in sig_of if r_ == rel and x_ == exe)
        runs, cur = [], []
        for a in todo:
            if cur and any(cur[-1] < p < a for p, _ref in here):
                runs.append(cur)
                cur = []
            cur.append(a)
        if cur:
            runs.append(cur)
        for run in runs:
            lo, _ = neighbours(here, run[0])
            _, hi = neighbours(here, run[-1])
            if lo is None or hi is None or lo[0] != hi[0]:
                continue
            refs = sorted(k for (g, x, _s), keys in by_sig.items() if g == game and x == lo[0] for k in keys
                          if lo[1] < int(k.split(".")[2], 16) < hi[1] and (k, rel, exe) not in has_row)
            run_sigs = [sig_of[(rel, exe, a)] for a in run]
            if len(refs) != len(run) or any((game, lo[0], s) not in by_sig or k not in by_sig[(game, lo[0], s)]
                                            for k, s in zip(refs, run_sigs)):
                continue
            for k, a in zip(refs, run):
                has_row.add((k, rel, exe))
                rows.append({"routine": k, "release": rel, "exe": exe, "linear_start": f"{a:06X}",
                             "how": "code compare", "code": "same", "similarity": ""})
            gone = {f"{a:06X}" for a in run}
            left[:] = [r for r in left if not (r["release"] == rel and r["exe"] == exe and r["address"] in gone)]
    # byte-identical copies (Inverse_Gray_Scale_Bitmap / ...2): placed in the reference's order, the first copy on
    # the first routine
    final = [r for r in releases if (r["routine"], r["release"], r["exe"], r["addr"]) not in
             {(m["routine"], m["release"], m["exe"], m["addr"]) for m in moved}]
    final = [{**r, "linear_start": r["addr"]} for r in final] + [dict(r) for r in rows]
    for (rel, exe), (game, ref_exes) in sorted(TARGETS.items()):
        path = DASM / rel / f"{exe}.idb.ida55-functions.json"
        if not path.is_file():
            continue
        raw = {int(f["start_linear"], 16): f["bytes_hex"] for f in json.loads(path.read_text(encoding="utf-8"))["functions"]}
        at = {r["routine"]: r for r in final if r["release"] == rel and r["exe"] == exe}
        for (g, x, s), keys in by_sig.items():
            if g != game or x not in ref_exes or len(keys) < 2 or s is None:
                continue
            here = [(int(k.split(".")[2], 16), int(at[k]["linear_start"], 16), k) for k in keys if k in at]
            if len(here) < 2 or len({ref_bytes[k] for _r, _a, k in here}) != 1 or \
                    len({raw.get(a) for _r, a, _k in here}) != 1 or sig(raw[here[0][1]]) != s:
                continue
            by_ref, by_rel = sorted(here), sorted(a for _r, a, _k in here)
            for (_ref, a, k), want in zip(by_ref, by_rel):
                if a == want:
                    continue
                old = at[k]
                if old in rows:
                    rows.remove(old)
                else:
                    moved.append({"routine": k, "release": rel, "exe": exe, "addr": old["linear_start"],
                                  "how": old["how"], "code": old["code"], "similarity": old.get("similarity", ""),
                                  "note": "code compare: byte-identical copies, placed in the reference's order"})
            for (_ref, a, k), want in zip(by_ref, by_rel):
                if a != want:
                    rows.append({"routine": k, "release": rel, "exe": exe, "linear_start": f"{want:06X}",
                                 "how": "code compare", "code": "same", "similarity": ""})
    seen = set()
    moved = [m for m in moved if (m["routine"], m["release"], m["exe"], m["addr"]) not in seen
             and not seen.add((m["routine"], m["release"], m["exe"], m["addr"]))]
    for path, cols, data in ((MAP, COLS, rows), (UNPLACED, list(left[0]) if left else ["release"], left),
                             (WITHDRAWN, ["routine", "release", "exe", "addr", "how", "code", "similarity", "note"], moved)):
        with path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, cols, delimiter="\t", lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    print(f"{len(rows)} placed -> {MAP} ({len(moved)} moved from a routine with other code); {len(left)} left "
          f"-> {UNPLACED}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
