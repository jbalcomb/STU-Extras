"""Ghidra decompilation of a release the ledger can't read as C: every function of its IDA database, decompiled.

Targets:
  SL_STARLORD, SL_VORTEX   Star Lords (Microsoft C 6, NE): imported as they are (Ghidra's NE loader; segment n is
                           selector 1000h + 8 * (n - 1), IDA's csegNN).
  MOMDEM                   the MoM demo's MAGIC.EXE (Borland VROOMM overlays): flattened first (ghidra/vroomm.py,
                           brought from moo1_130), DS set to IDA's dseg; overlay n's code is at the flat EXE's segment
                           for the stub segment IDA calls stubNNN.

Steps: (1) import into J:\\STU_DASM\\<release>\\ghidra\\<project> with Ghidra's analysis; (2) CreateFnsAt.java makes Ghidra's
functions the IDB's (each IDA start with its IDA body), named with the IDB's name where it isn't a dummy (sub_...);
(3) ExportAll.java writes J:\\STU_DASM\\<release>\\ghidra-export\\<EXE>\\ (decompiled.c, functions.tsv, strings.tsv).
Then <EXE>.ghidra-map.tsv beside it joins each IDA function (linear start, IDB name) to its Ghidra entry.

  C:/Python314/python.exe -B run_ghidra_decomp.py SL_STARLORD [MOMDEM ...] [--skip-import]
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GHIDRA = Path("C:/claudeprojects/tools/rea")
HEADLESS = GHIDRA / "ghidra_12.1.4_PUBLIC" / "support" / "analyzeHeadless.bat"
JDK = GHIDRA / "jdk-21.0.12.1+1"
SCRIPTS = ROOT / "ghidra" / "scripts"
DASM = Path("J:/STU_DASM")
DUMMY = re.compile(r"^(sub|nullsub|j_sub|unknown_libname)_")

TARGETS = {
    "SL_STARLORD": ("IDA55_SL", "STARLORD", "starlords", "ne"),
    "SL_VORTEX": ("IDA55_SL", "VORTEX", "vortex", "ne"),
    "MOMDEM": ("IDA55_MOMDEM", "MAGIC", "momdem", "vroomm"),
}


def headless(args, log: Path) -> str:
    env = dict(os.environ, JAVA_HOME=str(JDK), PATH=str(JDK / "bin") + os.pathsep + os.environ["PATH"])
    with log.open("w", encoding="utf-8") as fh:
        subprocess.run(["cmd", "/c", str(HEADLESS)] + [str(a) for a in args], stdout=fh, stderr=subprocess.STDOUT,
                       env=env, check=False)
    return log.read_text(encoding="utf-8", errors="replace")


def ghidra_address(kind: str, f: dict, dump: dict, flat_map: dict) -> str:
    """The Ghidra address of an IDA function."""
    seg, off = f["start_ea"].split(":")
    if kind == "ne":
        return f"{0x1000 + 8 * (int(seg[4:]) - 1):04x}:{int(off, 16):04x}"
    segs = {s["name"]: int(s["start_linear"], 16) for s in dump["segments"]}
    if seg.startswith("ovr"):
        stub_para = (segs["stub" + seg[3:]] >> 4) - 0x1000
        ovl = next(o for o in flat_map["overlays"] if o["stub_seg"] == stub_para)
        return f"{ovl['ovl_seg'] + 0x1000:04x}:{int(off, 16):04x}"
    return f"{segs[seg] >> 4:04x}:{int(off, 16):04x}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("targets", nargs="+", choices=sorted(TARGETS))
    ap.add_argument("--skip-import", action="store_true", help="the project exists: only create functions, export")
    args = ap.parse_args(argv)
    for code in args.targets:
        release, exe, project, kind = TARGETS[code]
        rel = DASM / release
        gdir, export = rel / "ghidra", rel / "ghidra-export" / exe
        gdir.mkdir(parents=True, exist_ok=True)
        export.mkdir(parents=True, exist_ok=True)
        dump_path = rel / f"{exe}.idb.ida55-functions.json"
        if not dump_path.is_file():                      # VORTEX has only its fresh database
            dump_path = rel / f"{exe}.fresh.idb.ida55-functions.json"
        dump = json.loads(dump_path.read_text(encoding="utf-8"))
        program, flat_map, pre = rel / f"{exe}.EXE", {}, []
        if kind == "vroomm":
            program = gdir / f"{exe}_FLAT.EXE"
            map_path = gdir / f"{exe}_FLAT_map.json"
            subprocess.run([sys.executable, "-I", str(ROOT / "ghidra" / "vroomm.py"), "flat", str(rel / f"{exe}.EXE"),
                            str(program), str(map_path)], check=True)
            flat_map = json.loads(map_path.read_text(encoding="utf-8"))
            ds = next(int(s["start_linear"], 16) >> 4 for s in dump["segments"] if s["name"] == "dseg")
            pre = ["-preScript", "SetDS.java", f"{ds:x}"]
        rows = []
        for f in sorted(dump["functions"], key=lambda f: int(f["start_linear"], 16)):
            g = ghidra_address(kind, f, dump, flat_map)
            seg, off = g.split(":")
            end = f"{seg}:{int(off, 16) + int(f['end_linear'], 16) - int(f['start_linear'], 16):04x}"
            rows.append((f["start_linear"], f["name"], g, end))
        fn_list = gdir / f"{exe}.ida-starts.txt"
        fn_list.write_text("".join(f"{g}\t{'' if DUMMY.match(n) else n}\t{e}\n" for _a, n, g, e in rows),
                           encoding="utf-8")
        common = [gdir, project]
        if not args.skip_import:
            log = headless(common + ["-import", program, "-overwrite", "-scriptPath", SCRIPTS] + pre, gdir / f"{exe}.import.log")
            if "Import succeeded" not in log:
                print(f"{code}: import failed, see {gdir / (exe + '.import.log')}")
                return 1
        log = headless(common + ["-process", program.name, "-noanalysis", "-scriptPath", SCRIPTS,
                                 "-postScript", "CreateFnsAt.java", fn_list, "-postScript", "ExportAll.java", export],
                       gdir / f"{exe}.export.log")
        for line in log.splitlines():
            if "CreateFnsAt:" in line or "functions:" in line or "Exception" in line:
                print(f"{code}: {line.split('> ')[-1].strip()}")
        with (rel / "ghidra-export" / f"{exe}.ghidra-map.tsv").open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh, delimiter="\t", lineterminator="\n")
            w.writerow(["linear_start", "ida_name", "ghidra_entry", "ghidra_end"])
            w.writerows(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
