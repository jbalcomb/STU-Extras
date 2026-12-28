#!/usr/bin/env python3
"""Ad Lib driver names for Star Lords, from the code read against the 1990 Ad Lib Programmer's Manual sources
(AD-PROG.ZIP: ADLIB.C, MIDIPLAY.C, MIDIMAIN.C, TIMER.ASM, OUTCHIP.ASM, SETFREQ.ASM).

Input:  out/tier3-release/reads-adlib.answers.tsv (exe, address, counterpart, source_file, changed, evidence,
        confidence) and reads-midi.answers.tsv (exe, address, origin, counterpart, evidence: the MIDI layer, its
        adlib-sample rows)
        J:/STU_DASM/IDA55_SL/<EXE>.idb.ida55-functions.json
Writes: in/library-names/IDA55_SL.<EXE>.adlib-names.tsv, the columns of the Microsoft C tables
        (run_starlords_lib_names.py): address, name, aliases, version, library, object, how, bytes, ida_name,
        inside, action. how is "read" or "read, changed by SimTex"; action is same / rename where IDA has a function
        at the address, create where it has none, likely where the read was not sure (left out by the generator).
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "out" / "tier3-release" / "reads-adlib.answers.tsv"
MIDI = HERE / "out" / "tier3-release" / "reads-midi.answers.tsv"   # the MIDI layer (MIDIPLAY.C), origin adlib-sample
DASM = Path("J:/STU_DASM/IDA55_SL")
COLS = ["address", "name", "aliases", "version", "library", "object", "how", "bytes", "ida_name", "inside", "action"]


def main():
    rows = list(csv.DictReader(open(SRC, newline="", encoding="utf-8"), delimiter="\t"))
    # the MIDI read: counterpart "Midi_Init (AD-PROG.ZIP (...) MIDIPLAY.C, ...)"; SimTex_Styles 2026-12-27: library,
    # tier 1 names from the source like ADLIB.C; a row whose evidence tells of SimTex's change is "changed"
    for r in csv.DictReader(open(MIDI, newline="", encoding="utf-8"), delimiter="\t"):
        if r["origin"] != "adlib-sample":
            continue
        src = re.search(r"\b([A-Z]+\.(?:C|ASM))\b", r["counterpart"])
        rows.append({"exe": r["exe"], "address": r["address"], "counterpart": r["counterpart"].split(" (")[0].strip(),
                     "source_file": src.group(1) if src else "MIDIPLAY.C",
                     "changed": "yes" if "SimTex" in r["evidence"] else "no", "confidence": "sure"})
    for exe in ("STARLORD", "VORTEX"):
        fns = json.load(open(DASM / f"{exe}.idb.ida55-functions.json"))["functions"]
        at = {int(f["start_linear"], 16): f for f in fns}
        out = []
        for r in rows:
            if r["exe"] != exe or r["counterpart"].strip() in ("", "-"):
                continue                           # no Ad Lib counterpart: SimTex's own code in the block
            a = int(r["address"], 16)
            f = at.get(a)
            inside = next((g["name"] for g in fns if int(g["start_linear"], 16) < a < int(g["end_linear"], 16)), "")
            changed = not r["changed"].lower().startswith("no")
            action = ("likely" if r["confidence"] != "sure" else "create" if f is None else
                      "same" if f["name"] == r["counterpart"] else "rename")
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", r["counterpart"]):
                print(f"  {exe} {a:06X}: counterpart {r['counterpart']!r} is not a name; left for SimTex_Styles")
            name = r["counterpart"] if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", r["counterpart"]) else ""
            out.append({"address": f"{a:06X}", "name": name, "aliases": "", "version": "1990",
                        "library": "AD-PROG.ZIP", "object": r["source_file"],
                        "how": "read, changed by SimTex" if changed else "read",
                        "bytes": str(len(bytes.fromhex(f.get("bytes_hex", "")))) if f else "",
                        "ida_name": f["name"] if f else "", "inside": "" if f else inside, "action": action})
        out.sort(key=lambda r: r["address"])
        p = HERE / "in" / "library-names" / f"IDA55_SL.{exe}.adlib-names.tsv"
        with open(p, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, COLS, delimiter="\t", lineterminator="\n")
            w.writeheader()
            w.writerows(out)
        n = {}
        for r in out:
            n[r["action"]] = n.get(r["action"], 0) + 1
        print(exe, len(out), n)


if __name__ == "__main__":
    main()
