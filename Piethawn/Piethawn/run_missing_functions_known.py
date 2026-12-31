#!/usr/bin/env python3
"""The run_patch_function_fix.py rows for the gaps run_missing_functions.py leaves for review that were read and
settled (a reference database holds the same code as a function, or the code was read):

  ZeroDivision    mov cx,lgth / mov dx,msg / jmp (C0.ASM), a function in MoO1 1.3's and MoM 1.31's: split
  LUDIV@          mov cx,1 / jmp after N_LUDIV@, which falls into it (H_LDIV), as in MoM 1.31's: split-last (the
                  analysis after a split takes it off again)
  __setargv       SETARGV.ASM, two chunks around NextChar as in MoM 1.31's MAGIC: split + tail (nop nop / jmp
                  abort / ...)
  Gray_Scale      MoM 1.00-1.30's third Gray_Scale_Bitmap sibling (1.31 has three): split to its retf; the 4
                  bytes after it are data, as in 1.31
  Draw_Unit_Movement  MoM 1.5x: IDA stopped after its push bp; end-code over its body to the retf
  ovr156 leftover MoM 1.5x: the patch's dead lcall / add sp / ret after its nops, an old copy of Unit_Distance's
                  end, no reference: undefine (bytes, like the patch's other leftovers IDA already left as data)
  Star Lords      the 8087 emulator fixup handlers in cseg25 (sti / wait / push ax entries, iret), and the push-all
                  entries that jump into sub_4E9F6's body: split-last, 04E958 after 04E975 (the switch analysis
                  of 04E975 types 04E958 as a fifth entry of the table at 04E950)

Not settled here, left as they are: bytes IDA holds as data (stub headers, jump tables, MoM 1.60's dead patch
leftovers), and MoM 1.60 MAGIC's loc_14585, an entry whose instructions overlap Draw_Option_Entry's.

  C:/Python314/python.exe -B run_missing_functions_known.py OUT.tsv CODE ... [STARLORD]
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import run_missing_functions as m  # noqa: E402
from run_epilogue_end_fix import databases  # noqa: E402

SL_EMULATOR = [
    (0x4E52E, 0x4E5AF, "8087 emulator fixup handlers (three entries: sti / wait / push ax, one body, iret)"),
    (0x4E975, 0x4E9F6, "8087 emulator entries (sti / push all), jump into sub_4E9F6's body"),
    (0x4E958, 0x4E96D, "8087 emulator fixup handler (iret); after 04E975: its function's switch analysis types "
                       "this as a fifth entry of the table at 04E950"),
]


def rows_for(folder, exe, d, exe_path, ne):
    ends = {}
    for f in d["functions"]:
        for c in (f.get("chunks") or [f]):
            ends[int(c["end_linear"], 16)] = f
    gaps = (m.ne_gaps if ne else m.mz_gaps)(d, exe_path)
    out = []

    def add(act, s, e, note, owner=""):
        out.append((folder, exe, act, f"{s:06X}", f"{e:06X}", owner, "", note))
    for seg, p, x, b in gaps:
        while b and b[0] in m.PAD:
            b, p = b[1:], p + 1
        h = b.hex()
        if h.startswith("b90e00ba4800e9") and len(b) >= 9:
            add("split", p, p + 9, "ZeroDivision (C0.ASM), as in MoO1 1.3's and MoM 1.31's")
        elif h.startswith("b90100eb0e") and (ends.get(p) or {}).get("name", "").endswith("N_LUDIV@"):
            add("split-last", p, p + 5, "LUDIV@ (N_LUDIV@ falls into it), as in MoM 1.31's; after the wait")
        elif h.startswith("8f06") and h[8:12] == "8f06" and "2e8c1e" in h[:40] and x - p == 0x93:
            add("split", p, x, "__setargv (SETARGV.ASM), its first chunk, as in MoM 1.31's MAGIC")
            second = [(q, y) for _s, q, y, bb in gaps
                      if q > x and bb[:2] == b"\x90\x90" and bb[5:8].hex() == "5903ca"]
            if second:
                add("tail", second[0][0], second[0][1], "__setargv's second chunk, as in MoM 1.31's MAGIC", f"{p:06X}")
        elif h.startswith("558bec1e5756061e8b5608be0000a1") and h.endswith("5e5f1f5dcb93280a00"):
            add("split", p, x - 4, "the third Gray_Scale_Bitmap sibling (MoM 1.31 has three); 4 bytes of data after")
        elif h.startswith("8bec83ec2e5657") and (ends.get(p) or {}).get("bytes_hex", "").upper() == "55":
            e = x
            while b[e - p - 1] in m.PAD:
                e -= 1
            add("end-code", int(ends[p]["start_linear"], 16), e,
                "Draw_Unit_Movement: IDA stopped after its push bp; its body runs to the retf")
        elif seg == "ovr156" and h.startswith("9a") and h[10:18] == "83c40ac3":
            add("undefine", p, p + 9, "the 1.50 patch's dead leftover after its nops (no reference): bytes")
        elif ne and p == 0x4E52E:
            for s, e, note in SL_EMULATOR:
                add("split-last", s, e, note)
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    out_path, codes = argv[0], argv[1:]
    registry = json.loads((ROOT / "function_mesh" / "registry.json").read_text(encoding="utf-8"))
    jobs = [(Path(idb).parent.name, x, Path(dump), Path(exe), False)
            for c, idb, exe, dump, _g, x, _r in databases(registry, [c for c in codes if c != "STARLORD"])]
    if "STARLORD" in codes:
        jobs.append(("IDA55_SL", "STARLORD", m.SL / "STARLORD.idb.ida55-functions.json", m.SL / "STARLORD.EXE", True))
    rows = []
    for folder, exe, dump, exe_path, ne in jobs:
        rows += rows_for(folder, exe, json.loads(dump.read_text(encoding="utf-8")), exe_path, ne)
    with open(out_path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["release", "exe", "action", "start", "end", "owner", "name", "note"])
        w.writerows(rows)
    print(f"{len(rows)} rows -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
