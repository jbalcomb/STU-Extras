#!/usr/bin/env python3
"""Microsoft C 6.00's own names for Star Lords' run-time library code, by the code itself (library_names/lib_match.py).

    C:/Python314/python.exe -B run_starlords_lib_names.py [--exe STARLORD VORTEX]

Star Lords (J:\\STU_DASM\\IDA55_SL\\<EXE>.EXE, May 1993) is a Microsoft C 6 build in NE format. Its load image for
the matcher is the NE segments' file data at the bases IDA gave them (README Keys: cseg01 at 0, the segments in NE
table order); a segment's relocations sit in the bytes the modules' fixups mask, so they need no applying.
The libraries: J:\\STU_J\\STU\\DBWD\\C600\\LIB MLIBCE.LIB (medium model, emulator floating point: of the 16 C
run-time libraries it places the most code, 87 modules in STARLORD) with EM.LIB and 87.LIB.

Names follow Part 0 (run_library_names.py): the public without the compiler's underscore (Microsoft C prefixes one
to every C name, and the run-time's assembly spells its C-callable names the same way: CRT0DAT.ASM's _exit is C's
exit, __exit C's _exit). Other publics at the same offset are aliases.

Writes in/library-names/IDA55_SL.<EXE>.msc-names.tsv, the columns of run_civizard_psyq_names.py's tables:
  address  name  aliases  version  library  object  how  bytes  ida_name  inside  action
version C600; object the module (dos\\crt0dat.asm); how unique / adjacent (lib_match), or jump (a jump-only module,
malloc / free / atoi / atol, told by where it jumps: see table()); bytes the module's code
length. action: same, rename (an IDA dummy name), differs (IDA has another name), create (no function starts
there), inside (the address is inside another function: inside gives its start), or library (an IDA function inside
a placed module with no public at its start: library code with no name, unless msc600m.locals.tsv names its offset from the startup sources).
Nothing is written to any database.
"""

from __future__ import annotations

import argparse
import bisect
import json
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from library_names import lib_match  # noqa: E402

SL = Path("J:/STU_DASM/IDA55_SL")
C600 = Path("J:/STU_J/STU/DBWD/C600/LIB")
LIBS = [C600 / "MLIBCE.LIB", C600 / "EM.LIB", C600 / "87.LIB"]
OUT = HERE / "in" / "library-names"
# routines with no symbol in their module, at a fixed offset in it, named from Microsoft C 6.00's startup sources
# (J:\\STU_WD\\MSC\\C600\\SOURCE\\STARTUP; the run-time's other sources were not shipped): (module, offset, name, label,
# source, how), as borland31m.locals.tsv
LOCALS = OUT / "msc600m.locals.tsv"
COLS = ["address", "name", "aliases", "version", "library", "object", "how", "bytes", "ida_name", "inside", "action"]
DUMMY = re.compile(r"^(sub|nullsub|j_sub|loc|unknown_libname)_")


def _locals():
    import csv
    with LOCALS.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


LOCAL_ROWS = _locals() if LOCALS.is_file() else []


def image(exe: str):
    """(load image, IDA functions) of a Star Lords EXE: each NE segment's file data at its IDA base."""
    d = (SL / f"{exe}.EXE").read_bytes()
    ne = struct.unpack_from("<I", d, 0x3C)[0]
    nseg = struct.unpack_from("<H", d, ne + 0x1C)[0]
    segtab = ne + struct.unpack_from("<H", d, ne + 0x22)[0]
    shift = struct.unpack_from("<H", d, ne + 0x32)[0]
    fns = json.load(open(SL / f"{exe}.idb.ida55-functions.json"))["functions"]
    base = {}
    for f in fns:
        seg, off = f["start_ea"].split(":")
        base.setdefault(seg, int(f["start_linear"], 16) - int(off, 16))
    img = bytearray(max(base.values()) + 0x20000)
    for i in range(nseg):
        so, ln, _fl, _mn = struct.unpack_from("<HHHH", d, segtab + 8 * i)
        name = f"cseg{i + 1:02d}"
        if name in base and so:
            img[base[name]:base[name] + (ln or 0x10000)] = d[so << shift:(so << shift) + (ln or 0x10000)]
    return bytes(img), fns


def c_name(public: str) -> str:
    return public[1:] if public.startswith("_") else public


def table(exe: str):
    img, fns = image(exe)
    placed = lib_match.match(img, lib_match.modules([p for p in LIBS if p.is_file()]), 0, len(img))
    spans = sorted(((p.start, p.end, p) for p in placed), key=lambda t: t[:2])
    fstart = {int(f["start_linear"], 16): f for f in fns}
    franges = sorted((int(f["start_linear"], 16), int(f["end_linear"], 16)) for f in fns)
    fs = [a for a, _ in franges]
    at = {}
    for h in lib_match.hits(placed):
        at.setdefault(h.file_offset, []).append(h)
    rows = []
    for a, hs in sorted(at.items()):
        main = [h for h in hs if h.how != "twin"] or hs
        names = []
        for h in main + [h for h in hs if h not in main]:
            n = c_name(h.name)
            if n not in names:
                names.append(n)
        top = main[0]
        p = next(p for s, e, p in spans if s <= a <= e)      # a label can sit at the module's end
        f = fstart.get(a)
        k = bisect.bisect_right(fs, a) - 1
        inside = f"{franges[k][0]:06X}" if f is None and k >= 0 and a < franges[k][1] else ""
        action = ("same" if f and f["name"] in names else "rename" if f and DUMMY.match(f["name"]) else
                  "differs" if f else "inside" if inside else "create")
        rows.append({"address": f"{a:06X}", "name": names[0], "aliases": " ".join(names[1:]), "version": "C600",
                     "library": top.library, "object": top.module, "how": top.how, "bytes": str(p.length),
                     "ida_name": f["name"] if f else "", "inside": inside, "action": action})
    # IDA functions inside placed modules with no public at their start: library code, no name
    named = set(at)
    for a, f in sorted(fstart.items()):
        if a in named:
            continue
        p = next((p for s, e, p in spans if s <= a < e), None)
        if p:
            local = next((r["name"] for r in LOCAL_ROWS if r["module"] == p.module.name
                          and int(r["offset"], 16) == a - p.start), "")
            rows.append({"address": f"{a:06X}", "name": local, "aliases": "", "version": "C600",
                         "library": p.module.library, "object": p.module.name, "how": p.how,
                         "bytes": str(p.length), "ida_name": f["name"], "inside": "",
                         "action": "library" if not local else "same" if f["name"] == local else
                         "rename" if DUMMY.match(f["name"]) else "differs"})
    # jump-only modules (malloc.asm: jmp far _nmalloc; atoi.asm: jmp near __catox) have no fixed bytes but the
    # opcode, so the matcher cannot place them; LINK turns the far jump into E9 rel16, 90, 90. An IDA function
    # that is only such a jump, between placed modules, whose target is the one public a jump-only module jumps to,
    # is that module (every such module that jumps there: atoi and atol both jump to __catox, aliases)
    mods = lib_match.modules([p for p in LIBS if p.is_file()])
    jumps = {}
    for m in mods:
        segs = m.code_segments()
        if len(segs) == 1 and len(m.externs) == 1 and segs[0][1].length <= 5 and segs[0][1].data[0] in (0xE9, 0xEA):
            jumps.setdefault(m.externs[0], []).append(m)
    starts = [s for s, _, _ in spans]
    for a, f in sorted(fstart.items()):
        b = bytes.fromhex(f.get("bytes_hex", ""))
        if a in named or len(b) != 3 or b[0] != 0xE9 or any(s <= a < e for s, e, _ in spans):
            continue
        k = bisect.bisect_right(starts, a) - 1
        if k < 0 or k + 1 >= len(spans) or not (0 <= a - spans[k][1] < lib_match.PAD
                                                 and 0 <= spans[k + 1][0] - (a + 3) < lib_match.PAD):
            continue
        t = a + 3 + int.from_bytes(b[1:3], "little", signed=True)
        ms = [m for h in at.get(t, []) for m in jumps.get(h.name, [])]
        if not ms:
            continue
        names = [c_name(n) for m in ms for n, _, _, _ in m.publics]
        rows.append({"address": f"{a:06X}", "name": names[0], "aliases": " ".join(names[1:]), "version": "C600",
                     "library": ms[0].library, "object": ms[0].name, "how": "jump",
                     "bytes": str(ms[0].code_segments()[0][1].length), "ida_name": f["name"], "inside": "",
                     "action": "same" if f["name"] in names else "rename" if DUMMY.match(f["name"]) else "differs"})
    rows.sort(key=lambda r: int(r["address"], 16))
    return rows, placed


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--exe", nargs="+", default=["STARLORD", "VORTEX"])
    args = ap.parse_args(argv)
    for exe in args.exe:
        rows, placed = table(exe)
        path = OUT / f"IDA55_SL.{exe}.msc-names.tsv"
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write("\t".join(COLS) + "\n")
            for r in rows:
                fh.write("\t".join(r[c] for c in COLS) + "\n")
        from collections import Counter
        print(f"{exe}: {len(placed)} modules, {sum(p.length for p in placed)} bytes; "
              f"{dict(Counter(r['action'] for r in rows))}")
        print(f"  wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
