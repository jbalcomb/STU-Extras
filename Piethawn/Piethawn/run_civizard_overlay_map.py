#!/usr/bin/env python3
"""Civizard's code overlays (the IDBs of run_civizard_overlays.py) paired with MoM 1.31's routines: the release maps
for IDA55_CMK <STEM>.

Per overlay, as run_civizard_map.py does for the main EXE:
  - the Civizard repo's overlay pairs (wizards_names_mom.tsv rows ov_<STEM>_<entry>::<addr>), joined to the ledger
    by mom131-source-map's MoM 1.31 addresses at commit b246573, never by name (civizard_routine, civizard_mark);
  - run_starlords_map.py's pairing (strings, call-target, shape) on one side made of the overlay's functions and
    WIZARDS.idb's resident ones, with the ledger's Civizard placements of the resident functions as the pairs it
    starts from; only the overlay's new pairs are kept (how, evidence). MIPS strings and jal calls are read from
    WIZARDS.EXE's image with the overlay's bytes in its load area.
civizard_routine is the repo's pair when it has one (civizard_mark its mark), else this pairing's (civizard_mark empty).

Writes J:\\STU_DASM\\IDA55_CMK\\<STEM>.mom-map.tsv (WIZARDS.mom-map.tsv's columns) and overlays.summary.txt.

  python -B run_civizard_overlay_map.py
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

import run_starlords_map as sl
from run_civizard_map import (CMK_DIR, CIV_RE, LEDGER, MOM_DIR, MOM_EXES, civizard_pairs, mom_dseg, msm_addresses,
                              psx_image, scan_mips)
from run_civizard_overlays import overlays

COLS = ("civ_exe\tciv_addr\tciv_ea\tciv_size\tmom_exe\tmom_ref_addr\tmom_name\thow\tcode\tsimilarity\tevidence\t"
        "civizard_pair\tagreement\tcivizard_routine\tcivizard_mark")
AREAS = ((0x80010000, 0x800322E0), (0x8004DE00, 0x8005E000))


def main() -> int:
    base, image = psx_image()
    mom = sl.load_side(MOM_EXES, lambda e: MOM_DIR / f"{e}.idb.ida55-functions.json", mom_dseg)
    routines = {l.split("\t")[0] for l in (LEDGER / "routines.tsv").open(encoding="utf-8")}
    seeds = {}
    for r in csv.DictReader((LEDGER / "releases.tsv").open(encoding="utf-8"), delimiter="\t"):
        if r["release"] == "IDA55_CMK" and r["exe"] == "WIZARDS" and r["routine"].startswith("MOM."):
            _g, exe, ref = r["routine"].split(".")
            seeds[int(r["addr"], 16)] = (exe, int(ref, 16))
    theirs = civizard_pairs(msm_addresses())
    held = {f"MOM.{e}.{x:06X}" for e, x in seeds.values()}
    summary, dropped = [], []
    for o in overlays():
        stem, ob = o["stem"], o["base_i"]
        dump = CMK_DIR / f"{stem}.idb.ida55-functions.json"
        if not dump.is_file():
            summary.append(f"{stem}: no IDB dump")
            continue
        ofns, _ = sl.load_export(dump, "WIZARDS")
        ofns = {a: f for a, f in ofns.items() if f.seg == "TEXT"}
        resident, _ = sl.load_export(CMK_DIR / "WIZARDS.idb.ida55-functions.json", "WIZARDS")   # fresh: scans add to it
        resident = {a: f for a, f in resident.items() if not any(x <= a < y for x, y in AREAS)}
        fns = {**resident, **ofns}
        img = bytearray(image)
        data = o["bin"].read_bytes()
        img[ob - base: ob - base + len(data)] = data
        side = sl.Side(fns, sorted(fns))
        scan_mips(side, base, bytes(img))
        p = sl.Pairing({"WIZARDS": side}, mom)
        for a, b in seeds.items():
            if a in fns and b[1] in mom[b[0]].fns:
                p.add(("WIZARDS", a), b, "ledger", "")
        p.by_strings()
        while p.by_calls() or p.by_shape():
            pass
        mine = {a: p.pair[("WIZARDS", a)] for a in ofns if ("WIZARDS", a) in p.pair}
        rep = {r["civ"]: r for r in theirs if r["area"] == f"ov_{stem}_{o['entry']}"}
        rows, agree = [COLS], Counter()
        for a in sorted(ofns):
            fa = ofns[a]
            t = rep.get(a)
            their_keys = {f"MOM.{e}.{x:06X}" for e, x, _f in (t["mom"] if t else [])}
            their_txt = (t["mom_name"] + " = " + ",".join(sorted(their_keys))) if t else ""
            in_ledger = sorted(k for k in their_keys if k in routines)
            # the copy in the overlay's own MoM program first (MAGIC.BMF is Civizard's MAGIC.EXE), and none the
            # main EXE or an earlier overlay already holds: a release holds a routine once
            prefer = "MOM.MAGIC." if stem == "MAGIC" else "MOM.WIZARDS."
            free = [k for k in sorted(in_ledger, key=lambda k: not k.startswith(prefer))
                    if k not in held]
            chosen = free[0] if free else ""
            if in_ledger and not free:
                dropped.append(f"{stem} {a:08X} {t['mom_name']}: " + ",".join(in_ledger) + " already placed")
            mark = t["mark"] if t and chosen else ""
            b = mine.get(a)
            if b is None:
                word = "theirs only" if t else ""
                rows.append(f"{stem}\t{a:08X}\t{fa.ea}\t{len(fa.code)}\t\t\t\t\t\t\t\t{their_txt}\t{word}\t{chosen}\t{mark}")
            else:
                fb = p.fn(b, mom)
                sim = sl.similarity(fa, fb)
                key = f"MOM.{b[0]}.{b[1]:06X}"
                word = ("agrees" if key in their_keys else "differs") if t else "mine only"
                if not chosen and key in routines and key not in held:
                    chosen = key
                rows.append(f"{stem}\t{a:08X}\t{fa.ea}\t{len(fa.code)}\t{b[0]}\t{b[1]:06X}\t{fb.name}\t"
                            f"{p.how[('WIZARDS', a)]}\t{'similar' if sim >= 0.7 else 'changed'}\t{sim:.2f}\t"
                            f"{p.evidence[('WIZARDS', a)]}\t{their_txt}\t{word}\t{chosen}\t{mark}")
            if word:
                agree[word] += 1
            if chosen:
                held.add(chosen)
        (CMK_DIR / f"{stem}.mom-map.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
        placed = sum(1 for r in rows[1:] if r.split("\t")[13])
        hows = Counter(p.how[("WIZARDS", a)] for a in mine)
        summary.append(f"{stem}: {len(ofns)} functions, placed {placed}; repo pairs {len(rep)}; mine {len(mine)} "
                       f"{dict(hows)}; " + ", ".join(f"{k} {v}" for k, v in sorted(agree.items())))
    text = "\n".join(summary + ["left unplaced, the routine already placed elsewhere in Civizard:"] + dropped) + "\n"
    (CMK_DIR / "overlays.summary.txt").write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
