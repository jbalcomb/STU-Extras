#!/usr/bin/env python3
"""Code that is in no function of an IDB: the gaps between its functions in each code segment, read from the EXE
(MZ through the dump's converter, Star Lords' NE through its segment table), and a run_patch_function_fix.py spec
that makes them functions.

Per gap (zero / nop padding skipped; a gap whose bytes do not decode to instructions ending in a return or jump is
data and left alone):
  tail/end  a lone jmp or return the compiler left dead after a function's jmp (Borland's jmp after a jmp between
            two chunks of one function; a dead retf after a function's last jmp): the function's own
  split     a routine: the gap cut at each push bp / mov bp,sp, each piece running to the next and ending in a
            return or jump (a piece that runs into the next with no return joins it); a lone ret / retf / iret (an
            empty routine); or code with no frame after a function that ends in a return or jump, one routine per
            control-flow extent (AIL's mov ax,N / jmp entries, interrupt handlers)
  tail      the same after a chunk of a function (AIL_register_driver's push cs / call tail): a chunk of it
  end-code  code right after a function that does not end in a return or jump (IDA stopped at a call it took for
            no-return, AIL's push cs / call tails, dead epilogues): the function is extended over it
  review    the rest (code with no frame after a return, thunks, pieces that do not decode): listed, not changed

  C:/Python314/python.exe -B run_missing_functions.py --codes ORI130o WZD100 ... [--sl] --out SPEC.tsv
      [--review REVIEW.tsv]

Codes are run_epilogue_end_fix.databases codes (registry, COPIES); --sl adds STARLORD and VORTEX (IDA55_SL). The
spec's release column is the IDB's folder; run C: and J: databases of one folder name in separate runs (--dasm).
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import struct
import sys
from pathlib import Path

import capstone

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from function_mesh.exe_layout import load_layout  # noqa: E402
from function_mesh.p0_check import ida_converter  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_16)
RETS = ("ret", "retf", "iret")
ENDS = RETS + ("jmp", "ljmp")
PROLOGUE = re.compile(b"\x55\x8b\xec")
PAD = (0, 0x90)
SL = Path("J:/STU_DASM/IDA55_SL")


def covered(d):
    return sorted((int(c["start_linear"], 16), int(c["end_linear"], 16))
                  for f in d["functions"] for c in (f.get("chunks") or [f]))


def walk(segs, cov, bytes_at):
    """(segment, start, end, bytes) of every gap in a segment that holds functions."""
    out = []
    for s in segs:
        a, b = int(s["start_linear"], 16), int(s["end_linear"], 16)
        inside = [c for c in cov if a <= c[0] < b]
        if not inside:
            continue
        p = a
        for x, y in inside + [(b, b)]:
            if x > p:
                out.append((s["name"], p, x, bytes_at(s, a, p, x)))
            p = max(p, y)
    return out


def mz_gaps(d, exe_path: Path):
    conv = ida_converter(load_layout(exe_path), d, exe_path)
    raw = exe_path.read_bytes()

    def at(s, a, p, x):
        seg, off0 = s["start"].split(":")
        try:
            fo = conv.to_file(f"{seg}:{p - a + int(off0, 16):04X}")
        except Exception:
            return b""
        return raw[fo:fo + (x - p)]
    return walk(d["segments"], covered(d), at)


def ne_gaps(d, exe_path: Path):
    raw = exe_path.read_bytes()
    ne = struct.unpack_from("<I", raw, 0x3C)[0]
    nseg, segtab = struct.unpack_from("<H", raw, ne + 0x1C)[0], struct.unpack_from("<H", raw, ne + 0x22)[0]
    shift = struct.unpack_from("<H", raw, ne + 0x32)[0]
    table = [struct.unpack_from("<HH", raw, ne + segtab + 8 * i) for i in range(nseg)]
    index = {s["name"]: i for i, s in enumerate(d["segments"])}

    def at(s, a, p, x):
        sector, length = table[index[s["name"]]]
        img = raw[sector << shift:(sector << shift) + length]
        return img[p - a:x - a]
    return walk([s for s in d["segments"] if s["name"].startswith("cseg")], covered(d), at)


def pieces(g: bytes, base: int):
    """The gap cut at each prologue: (start, end, decodes, last mnemonic)."""
    starts = [m.start() for m in PROLOGUE.finditer(g)]
    i = 0
    while i < len(g) and g[i] in PAD:
        i += 1
    if i < len(g) and (not starts or starts[0] != i):
        starts = [i] + starts
    out = []
    for j, s in enumerate(starts):
        e = starts[j + 1] if j + 1 < len(starts) else len(g)
        while e > s and g[e - 1] in PAD:
            e -= 1
        ins = list(MD.disasm(g[s:e], base + s))
        out.append((base + s, base + e, sum(k.size for k in ins) == e - s, ins[-1].mnemonic if ins else ""))
    return out


def extent(g: bytes, base: int, s: int):
    """The routine at s by its control flow inside the gap: (end, clean); clean = every path ends in a return or a
    jump, and the instructions reached cover s..end with no hole."""
    seen, todo, bad = {}, [s], False
    while todo:
        a = todo.pop()
        while base <= a < base + len(g) and a not in seen:
            ins = next(MD.disasm(g[a - base:a - base + 16], a, count=1), None)
            if ins is None:
                bad = True
                break
            seen[a] = ins.size
            m = ins.mnemonic
            if m.startswith(("j", "loop")):
                try:
                    t = int(ins.op_str, 16)
                    if base <= t < base + len(g):
                        todo.append(t)
                except ValueError:
                    pass
            if m in ENDS:
                break
            a += ins.size
        else:
            if not base <= a < base + len(g):
                bad = True                                              # runs out of the gap
    if not seen:
        return s, False
    e = max(a + n for a, n in seen.items())
    return e, not bad and sum(seen.values()) == e - s


def plan(d, gaps):
    """(make, extend, review) rows: (segment, start, end, why)."""
    # every chunk's end: the function that owns it, whether it is the function's own end, and the chunk's last
    # instruction (decoded from the chunk's own bytes)
    ends, last, main_end, starts = {}, {}, set(), {}
    for f in d["functions"]:
        start = int(f["start_linear"], 16)
        for c in (f.get("chunks") or [f]):
            starts[int(c["start_linear"], 16)] = start
        if len(f.get("chunks") or []) <= 1:            # a function with chunks takes a tail chunk, not a new end
            main_end.add(int(f["end_linear"], 16))
        for c in (f.get("chunks") or [{**f, "bytes": f["bytes_hex"]}]):
            e = int(c["end_linear"], 16)
            ends[e] = start
            ins = list(MD.disasm(bytes.fromhex(c.get("bytes") or ""), 0))
            if ins and sum(k.size for k in ins) == len(c.get("bytes") or "") // 2:
                last[e] = ins[-1].mnemonic
    make, extend, review, tails = [], [], [], []
    for seg, p, x, g in gaps:
        if not g.strip(bytes(PAD)):
            continue
        if PROLOGUE.search(g):
            cur = None
            ps = pieces(g, p)
            for s, t, ok, m in ps:
                if not ok:
                    if cur is not None:
                        review.append((seg, cur, s, "runs into bytes that do not decode"))
                        cur = None
                    review.append((seg, s, t, "does not decode"))
                    continue
                cur = s if cur is None else cur
                if m in ENDS:
                    make.append((seg, cur, t, "code outside any function"))
                    cur = None
            if cur is not None:
                review.append((seg, cur, ps[-1][1], "no return at its end"))
            continue
        i = 0
        while i < len(g) and g[i] in PAD:
            i += 1
        e = len(g)
        while e > i and g[e - 1] in PAD:
            e -= 1
        ins = list(MD.disasm(g[i:e], p + i))
        if sum(k.size for k in ins) != e - i or not ins or ins[-1].mnemonic not in ENDS:
            continue                                                    # data
        m = [k.mnemonic for k in ins]
        if len(ins) == 1 and p in ends and i == 0 and last.get(p) in ENDS and starts.get(x) == ends[p]:
            # a lone jmp or return between two chunks of one function, after its jmp: dead code the compiler
            # emitted inside the routine (Borland's jmp after a jmp), the routine's own
            tails.append((seg, p, p + e, ends[p], f"a dead {m[0]} inside the routine, after its {last.get(p)}"))
        elif len(ins) == 1 and m[0] in RETS and p in ends and i == 0 and last.get(p) == "jmp" and p in main_end:
            # a lone return right after a function's last jmp: the compiler's dead epilogue, the routine's own
            # (Next_Noise_Seed, Interlaced_Fade)
            extend.append((seg, ends[p], p + e, "its dead return after its last jmp (the compiler's epilogue)"))
        elif len(ins) == 1 and m[0] in RETS:
            make.append((seg, p + i, p + e, "empty routine (a lone return)"))
        elif p in ends and i == 0 and m[-1] in RETS and last.get(p) not in ENDS and p in main_end:
            extend.append((seg, ends[p], p + e, f"its own code after its last instruction ({last.get(p)})"))
        elif p in ends and i == 0 and m[-1] in RETS and last.get(p) not in ENDS:
            tails.append((seg, p, p + e, ends[p], f"its own code after a chunk's last instruction ({last.get(p)})"))
        elif p in ends and i == 0 and last.get(p) in ENDS:
            # routines with no frame after a routine that returns (AIL's mov ax,N / jmp entries, interrupt
            # handlers): one per control-flow extent
            a = p
            while a < p + e:
                t, clean = extent(g[:e], p, a)
                if not clean:
                    review.append((seg, a, p + e, "code with no frame that does not end cleanly"))
                    break
                make.append((seg, a, t, "code outside any function, after a routine that returns"))
                a = t
        else:
            review.append((seg, p + i, p + e, "code with no frame: " + " ".join(m[:6])))
    return make, extend, review, tails


def main(argv=None) -> int:
    from run_epilogue_end_fix import databases
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--codes", nargs="*", default=[])
    ap.add_argument("--sl", action="store_true", help="also Star Lords' STARLORD and VORTEX")
    ap.add_argument("--out", required=True)
    ap.add_argument("--review")
    args = ap.parse_args(argv)
    registry = json.loads((ROOT / "function_mesh" / "registry.json").read_text(encoding="utf-8"))
    jobs = [(c, Path(idb).parent.name, x, Path(dump), Path(exe), False)
            for c, idb, exe, dump, _g, x, _r in databases(registry, args.codes)]
    if args.sl:
        jobs += [(x, "IDA55_SL", x, SL / f"{x}.idb.ida55-functions.json", SL / f"{x}.EXE", True)
                 for x in ("STARLORD", "VORTEX")]
    spec, rev = [], []
    for code, folder, exe, dump, exe_path, ne in jobs:
        d = json.loads(dump.read_text(encoding="utf-8"))
        make, extend, review, tails = plan(d, (ne_gaps if ne else mz_gaps)(d, exe_path))
        spec += [(folder, exe, "split", s, t, f"{why} ({seg})") for seg, s, t, why in make]
        spec += [(folder, exe, "end-code", s, t, f"{why} ({seg})") for seg, s, t, why in extend]
        spec += [(folder, exe, "tail", s, t, f"{why} ({seg})", o) for seg, s, t, o, why in tails]
        rev += [(code, seg, f"{s:06X}", f"{t:06X}", why) for seg, s, t, why in review]
        print(f"{code}: {len(make)} to make, {len(extend)} to extend, {len(tails)} tails, {len(review)} for review")
    with open(args.out, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["release", "exe", "action", "start", "end", "owner", "name", "note"])
        w.writerows([r[0], r[1], r[2], f"{r[3]:06X}", f"{r[4]:06X}", f"{r[6]:06X}" if len(r) > 6 else "", "", r[5]]
                    for r in spec)
    if args.review:
        with open(args.review, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh, delimiter="\t", lineterminator="\n")
            w.writerow(["code", "segment", "start", "end", "why"])
            w.writerows(rev)
    return 0


if __name__ == "__main__":
    sys.exit(main())
