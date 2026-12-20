#!/usr/bin/env python3
"""Civizard (PlayStation port of MoM, SLPS-00618) routines paired with MoM 1.31's: the release map for IDA55_CMK,
checked against the Civizard repo's own pairs.

The port is SimTex's code recompiled for MIPS R3000 (Psy-Q), so nothing byte-matches MoM's Borland x86 code. The
pairing is run_starlords_map.py's: strings (two or more unique strings that point at one MoM routine),
call-target (aligned call lists of paired routines, high fan-in helpers left out) and shape (the one unpaired
routine between two pairs). MIPS: a string reference is lui + addiu / ori / load / store on the same register;
a call is jal.

The Civizard repo's pairs (J:\\claudeprojects\\civizard\\cmk\\re\\wizards_names_mom.tsv) are the evidence. They name
MoM routines by mom131-source-map's names as they stood before Piethawn's renames (commit b246573), so they are
joined to the ledger by that commit's MoM 1.31 addresses, never by name (mom131_name_sync/mom131_functions.py run
over `git archive b246573 src`).

Inputs: the export of WIZARDS.idb (WIZARDS.fresh.idb + the 84 functions of run_civizard_add_functions.py;
out/release-name-sync/IDA55_CMK/WIZARDS/export/), the official 1.31 exports
(J:\\STU_DASM\\IDA55_MOM131\\{WIZARDS,MAGIC}.idb.ida55-functions.json) and the EXE files.
Addresses: Civizard as IDA's psx loader puts the PS-X EXE (8 hex digits, 8001xxxx); MoM as the ledger's ref_addr.

Writes J:\\STU_DASM\\IDA55_CMK\\WIZARDS.mom-map.tsv (one row per routine of WIZARDS.idb; civizard_routine and
civizard_mark are what the ledger build writes, how = cmk-repo),
J:\\STU_DASM\\IDA55_CMK\\overlays.mom-pairs.tsv (each code overlay, from the Civizard repo's overlays.tsv, with the MoM
routines and modules its code pairs to there) and summary.txt beside them.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import struct
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Set, Tuple

import run_starlords_map as sl

HERE = Path(__file__).resolve().parent
CMK_DIR = Path(r"J:\STU_DASM\IDA55_CMK")
CMK_EXPORT = HERE / "out" / "release-name-sync" / "IDA55_CMK" / "WIZARDS" / "export" / "WIZARDS.idb.ida55-functions.json"
MOM_DIR = Path(r"J:\STU_DASM\IDA55_MOM131")
CIV_RE = Path(r"J:\claudeprojects\civizard\cmk\re")
MSM = Path(r"C:\STU\devel\mom131-source-map")
MSM_COMMIT = "b246573"
LEDGER = HERE.parent.parent / "SimTex_Styles" / "ledger"
MOM_EXES = ("WIZARDS", "MAGIC")
PROG = {"WZD": "WIZARDS", "MGC": "MAGIC"}


def psx_image() -> Tuple[int, bytes]:
    raw = (CMK_DIR / "WIZARDS.EXE").read_bytes()
    if raw[:8] != b"PS-X EXE":
        raise SystemExit("HALT: WIZARDS.EXE is not a PS-X EXE")
    return struct.unpack_from("<I", raw, 0x18)[0], raw[0x800:]


def scan_mips(side: sl.Side, base: int, image: bytes) -> None:
    """String references (lui + addiu / ori / load / store) and jal calls of each routine."""
    strings = {base + o: s for o, s in sl.strings_at(image).items()}
    for fn in side.fns.values():
        hi: Dict[int, int] = {}
        seen: Set[int] = set()
        code = fn.code[: len(fn.code) // 4 * 4]
        for i in range(0, len(code), 4):
            w = struct.unpack_from("<I", code, i)[0]
            op, rs, rt, imm = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 0xFFFF
            simm = imm - 0x10000 if imm & 0x8000 else imm
            if op == 0x0F:
                hi[rt] = imm << 16
                continue
            if rs in hi and (op in (0x09, 0x0D) or 0x20 <= op <= 0x2B):
                addr = (hi[rs] | imm) if op == 0x0D else (hi[rs] + simm) & 0xFFFFFFFF
                s = strings.get(addr)
                if s:
                    fn.strings.add(s)
                if op in (0x09, 0x0D) or op < 0x28:
                    hi.pop(rt, None)
            elif op == 0x03:
                target = ((fn.start + i + 4) & 0xF0000000) | ((w & 0x3FFFFFF) << 2)
                callee = side.at(target)
                if callee and callee.start != fn.start and callee.start not in seen:
                    seen.add(callee.start)
                    fn.calls.append(callee.start)


def mom_dseg(exe: str, segs: List[dict]) -> Dict[int, str]:
    raw = (MOM_DIR / f"{exe}.EXE").read_bytes()
    header = struct.unpack_from("<H", raw, 8)[0] * 16
    seg = next(s for s in segs if s["name"] == "dseg")
    start, end = int(seg["start_linear"], 16), int(seg["end_linear"], 16)
    return sl.strings_at(raw[start - 0x10000 + header: end - 0x10000 + header])


def msm_addresses() -> Dict[str, List[Tuple[str, int, str]]]:
    """mom131-source-map name at MSM_COMMIT -> [(EXE, MoM 1.31 linear, module file)]."""
    work = Path(tempfile.mkdtemp(prefix="msm-"))
    archive = subprocess.run(["git", "-C", str(MSM), "archive", MSM_COMMIT, "src"], capture_output=True, check=True)
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        tar.extractall(work, filter="data")
    out_tsv = work / "mom131_functions.tsv"
    subprocess.run([sys.executable, "-B", str(HERE / "mom131_name_sync" / "mom131_functions.py"), "--source", str(work),
                    "--out", str(out_tsv)], check=True, capture_output=True)
    by = defaultdict(list)
    for r in csv.DictReader(out_tsv.open(encoding="utf-8"), delimiter="\t"):
        if r["ida_address"]:
            seg, off = r["ida_address"].split(":")
            by[r["function"]].append((PROG[r["exe"]], int(seg, 16) * 16 + int(off, 16), r["file"]))
    return by


def civizard_pairs(msm) -> List[dict]:
    """The Civizard repo's pairs, joined to MoM 1.31 addresses."""
    rows = []
    for line in (CIV_RE / "wizards_names_mom.tsv").open(encoding="utf-8"):
        f = line.rstrip("\n").split("\t")
        if not f[0] or f[0].startswith("#") or len(f) < 2:
            continue
        where, _, addr = f[0].rpartition("::")
        text = " ".join(f[2:])
        mark = next((m.lower() for m in ("CHECKED", "READ") if m in text.split()), "provisional")
        rows.append({"area": where or "WIZARDS", "civ": int(addr, 16), "mom_name": f[1], "mom": msm.get(f[1], []),
                     "mark": mark})
    return rows


def main(argv=None) -> int:
    argparse.ArgumentParser(description=__doc__.split("\n")[0]).parse_args(argv)
    base, image = psx_image()
    fns, _segs = sl.load_export(CMK_EXPORT, "WIZARDS")
    civ = sl.Side(fns, sorted(fns))
    scan_mips(civ, base, image)
    mom = sl.load_side(MOM_EXES, lambda e: MOM_DIR / f"{e}.idb.ida55-functions.json", mom_dseg)
    p = sl.Pairing({"WIZARDS": civ}, mom)
    p.by_strings()
    while p.by_calls() or p.by_shape():
        pass

    routines = {l.split("\t")[0] for l in (LEDGER / "routines.tsv").open(encoding="utf-8")}
    msm = msm_addresses()
    theirs = civizard_pairs(msm)
    main_pairs = {r["civ"]: r for r in theirs if r["area"] == "WIZARDS"}

    rows = ["civ_exe\tciv_addr\tciv_ea\tciv_size\tmom_exe\tmom_ref_addr\tmom_name\thow\tcode\tsimilarity\tevidence\t"
            "civizard_pair\tagreement\tcivizard_routine\tcivizard_mark"]
    agree = Counter()
    for s in civ.order:
        fa = civ.fns[s]
        b = p.pair.get(("WIZARDS", s))
        t = main_pairs.get(s)
        their_keys = {f"MOM.{e}.{a:06X}" for e, a, _f in (t["mom"] if t else [])}
        their_txt = (t["mom_name"] + " = " + ",".join(sorted(their_keys))) if t else ""
        in_ledger = sorted(k for k in their_keys if k in routines)
        # a MoM partner in both programs (one C function) is placed on its WIZARDS routine
        chosen = next((k for k in in_ledger if k.startswith("MOM.WIZARDS.")), in_ledger[0] if in_ledger else "")
        extra = f"\t{chosen}\t{t['mark'] if t and chosen else ''}"
        if b is None:
            mine = ""
            word = "theirs only" if t else ""
            rows.append(f"WIZARDS\t{s:08X}\t{fa.ea}\t{len(fa.code)}\t\t\t\t\t\t\t\t{their_txt}\t{word}{extra}")
        else:
            fb = p.fn(b, mom)
            sim = sl.similarity(fa, fb)
            mine = f"MOM.{b[0]}.{b[1]:06X}"
            word = ("agrees" if mine in their_keys else "differs") if t else "mine only"
            rows.append(f"WIZARDS\t{s:08X}\t{fa.ea}\t{len(fa.code)}\t{b[0]}\t{b[1]:06X}\t{fb.name}\t"
                        f"{p.how[('WIZARDS', s)]}\t{'similar' if sim >= 0.7 else 'changed'}\t{sim:.2f}\t"
                        f"{p.evidence[('WIZARDS', s)]}\t{their_txt}\t{word}{extra}")
        if word:
            agree[word] += 1
    (CMK_DIR / "WIZARDS.mom-map.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")

    # overlays: the Civizard repo's overlay table, with the MoM routines its pairs put there
    by_area = defaultdict(list)
    for r in theirs:
        by_area[r["area"]].append(r)
    orows = ["file\tentry\tarea\tbase\tsize\tverdict\tcivizard_pairs\tmom_modules\tmom_routines"]
    for o in csv.DictReader((CIV_RE / "overlays.tsv").open(encoding="utf-8"), delimiter="\t"):
        stem = Path(o["file"]).stem
        prs = by_area.get(f"ov_{stem}_{o['entry']}", [])
        mods = Counter(f for r in prs for _e, _a, f in r["mom"][:1])
        keys = sorted({f"MOM.{e}.{a:06X}" for r in prs for e, a, _f in r["mom"]})
        orows.append(f"{o['file']}\t{o['entry']}\t{o['area']}\t{o['base']}\t{o['size']}\t{o['verdict']}\t{len(prs)}\t"
                     + ", ".join(f"{m} {n}" for m, n in mods.most_common()) + "\t" + ",".join(keys))
    (CMK_DIR / "overlays.mom-pairs.tsv").write_text("\n".join(orows) + "\n", encoding="utf-8")

    starts = set(civ.fns)
    resolved = [r for r in theirs if any(f"MOM.{e}.{a:06X}" in routines for e, a, _f in r["mom"])]
    hows = Counter(p.how.values())
    lines = [
        f"WIZARDS.idb: {len(civ.fns)} routines (IDA's psx loader and auto-analysis + 84 at Ghidra's starts; Psy-Q library "
        f"{sum(1 for f in fns.values() if f.name and not f.name.startswith('sub_'))} by name)",
        f"mine: {len(p.pair)} paired: " + ", ".join(f"{k} {v}" for k, v in sorted(hows.items())),
        f"Civizard repo: {len(theirs)} pairs, {len(resolved)} resolve to ledger routines by MoM 1.31 address "
        f"(unresolved: {', '.join(r['mom_name'] for r in theirs if not r['mom'])}); "
        f"{len(main_pairs)} in the main EXE, {sum(1 for a in main_pairs if a in starts)} of them at a WIZARDS.idb routine start",
        "against the Civizard pairs: " + ", ".join(f"{k} {v}" for k, v in sorted(agree.items())),
    ]
    text = "\n".join(lines) + "\n"
    (CMK_DIR / "summary.txt").write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
