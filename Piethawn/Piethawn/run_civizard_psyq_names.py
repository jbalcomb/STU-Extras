#!/usr/bin/env python3
"""The Psy-Q SDK's own names for Civizard's library code, from lab313ru's Psy-Q signatures
(https://github.com/lab313ru/psx_psyq_signatures, cloned at C:\\STU_DASM\\psx_psyq_signatures): one JSON per SDK
version and library, one entry per object module with its code bytes (relocated bytes as ??) and the offset of each
public label in it.

    C:/Python314/python.exe -B run_civizard_psyq_names.py [--exe WIZARDS COMBAT ...]

For each EXE (J:\\STU_DASM\\IDA55_CMK\\<EXE>.EXE, a PS-X EXE: load address at 0x18, code from 0x800):
  1. every object of every version is searched for in the code (word-aligned). A whole object found at one place
     names each of its labels there (how object). An object found nowhere or at several places is cut at its labels and
     each piece of 24 or more fixed bytes is searched for on its own; a piece found at one place names that address
     (how function), counted only when its library has whole objects in the EXE and the piece is from that
     library's version.
  2. each library's version is the one whose whole objects cover the most bytes, a tie going to the version nearest
     the EXE's main one (the EXE links one SDK, but a library can come from another release). A whole object needs
     16 fixed bytes to be searched for (a getter of 8 matches every getter), 8 of them outside the stack frame, nops,
     jals and jr ra (a wrapper of three calls matches every such wrapper). At an address, names from the library's version win, then whole objects
     over pieces, then the version nearest to it.
  3. an object the table places by two or more of its labels names the functions between them in label order (how
     order) when IDA has exactly as many functions there as the object has labels, none of them named otherwise:
     the object is linked whole from a build the signatures do not hold byte for byte (Civizard's LIBSND
     VMANAGER.OBJ, between 3.30's and 3.50's).
  4. names that the chosen version gives at the same address are aliases: the same bytes under several names (BIOS
     call stubs differing only in a table entry, LIBCARD's InitCARD / InitCARD2). An address with aliases is listed,
     never named.
Labels the signatures name after their section (loc_1C, text_B4) are not names.

Writes in/library-names/IDA55_CMK.<EXE>.psyq-names.tsv:
  address  name  aliases  version  library  object  how  bytes  ida_name  inside  action
inside: the start of the IDA function the address falls in, when it is not a function start.
action: same (the database has the name), rename (a sub_ / nullsub_ name), differs (IDA has another name: its
FLIRT guess against the signature's full byte match), create (no function there yet), inside (the address is inside
another function), alias (several names, left alone), conflict (another library names the address otherwise: the
bytes are too generic to tell; aliases then lists those names).
Nothing is written to any database.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIGS = Path(r"C:\STU_DASM\psx_psyq_signatures")
CMK_DIR = Path(r"J:\STU_DASM\IDA55_CMK")
OUT = HERE / "in" / "library-names"
SECTION_LABEL = re.compile(r"(loc|text|data|bss|sdata|sbss|rdata)_[0-9A-F]+$")
MIN_FIXED = 24          # a piece cut at the labels: fixed (not ??) bytes it needs to be searched for
MIN_FIXED_OBJECT = 16   # a whole object: a BIOS call stub (li t2,0xB0 / jr t2 / li t1,n) is 16; a getter
                        # (lui / lw / jr ra) is 8 and matches any such getter
MIN_BODY_OBJECT = 8     # and fixed bytes outside the frame: a wrapper of three calls (SsInit) is a stack frame, jals
                        # with their targets masked, and jr ra, which any such game wrapper matches (800BDCB8)


def body_fixed(tok) -> int:
    """Fixed bytes of a signature outside the frame: not in a nop, jr ra, jal (target masked), addiu sp,sp,n, or
    sw / lw of ra or s0-s8 on sp (little-endian words)."""
    n = 0
    for i in range(0, len(tok) - 3, 4):
        w = tok[i:i + 4]
        hi = w[3] if w[3] != "??" else ""
        hi2 = w[2] if w[2] != "??" else ""
        frame = (w == ["00", "00", "00", "00"] or w == ["08", "00", "E0", "03"] or hi == "0C"
                 or (hi == "27" and hi2 == "BD")
                 or (hi in ("AF", "8F") and hi2 in ("BF", "B0", "B1", "B2", "B3", "B4", "B5", "B6", "B7", "BE")))
        if not frame:
            n += sum(1 for t in w if t != "??")
    return n


def pattern(tokens):
    """A regex for a run of signature bytes; ?? is any byte."""
    return re.compile(b"".join(b"." if t == "??" else re.escape(bytes([int(t, 16)])) for t in tokens), re.S)


def find(rx, text):
    return [m.start() for m in rx.finditer(text) if m.start() % 4 == 0]


def versions():
    return sorted((d for d in os.listdir(SIGS) if d.isdigit()), key=lambda v: float(v[0] + "." + v[1:]))


def candidates(text: bytes, base: int):
    """address -> [(name, version, library, object, how, bytes)], and (library, version) -> bytes of whole objects."""
    out = defaultdict(list)
    cover = Counter()
    for v in versions():
        for f in glob.glob(str(SIGS / v / "*.json")):
            lib = Path(f).name[:-5]
            for o in json.load(open(f, encoding="utf-8")):
                if "sig" not in o:
                    continue
                tok = o["sig"].split()
                labs = sorted((l["offset"], l["name"]) for l in o["labels"] if not SECTION_LABEL.match(l["name"]))
                fixed = sum(1 for t in tok if t != "??")
                at = find(pattern(tok), text) if fixed >= MIN_FIXED_OBJECT and body_fixed(tok) >= MIN_BODY_OBJECT \
                    else []
                if len(at) == 1:
                    cover[(lib, v)] += len(tok)
                    for off, name in labs:
                        out[base + at[0] + off].append((name, v, lib, o["name"], "object", len(tok)))
                    continue
                ends = [off for off, _ in labs[1:]] + [len(tok)]
                for (off, name), end in zip(labs, ends):
                    piece = tok[off:end]
                    if sum(1 for t in piece if t != "??") < MIN_FIXED:
                        continue
                    at = find(pattern(piece), text)
                    if len(at) == 1:
                        out[base + at[0]].append((name, v, lib, o["name"], "function", len(piece)))
    return out, cover


def choose(cands, cover):
    """address -> (name, aliases, conflicting names, version, library, object, how, bytes)."""
    num = lambda v: float(v[0] + "." + v[1:])
    total = Counter()
    for (lib, v), n in cover.items():
        total[v] += n
    main = total.most_common(1)[0][0] if total else ""
    best = {}
    for (lib, v), n in cover.items():
        # ties go to the version nearest the EXE's main one (the version covering the most bytes overall)
        if (n, -abs(num(v) - num(main))) > (best.get(lib, ("", 0))[1], -abs(num(best[lib][0]) - num(main))
                                            if lib in best else float("-inf")):
            best[lib] = (v, n)
    out = {}
    for a, cs in cands.items():
        # a piece counts only from a library whose whole objects are in the EXE, and from that library's version
        cs = [c for c in cs if c[4] == "object" or c[2] in best and c[1] == best[c[2]][0]]
        if not cs:
            continue

        def rank(c):
            name, v, lib, obj, how, size = c
            bv = best.get(lib, (v, 0))[0]
            return (v != bv, how != "object", abs(num(v) - num(bv)), -size)
        top = min(cs, key=rank)
        # names the chosen version gives here: two labels at one offset of an object, or identical objects
        same = {c[0] for c in cs if c[1] == top[1] and c[4] == top[4] and c[2] == top[2]}
        # another library naming the address otherwise: for a piece, any version (generic bytes: a prologue, a jal,
        # an epilogue); for a whole object, the same version only (a later SDK's copy of the code, LIBDS's
        # DsPosToInt for LIBCD's CdPosToInt, says nothing about this one)
        named = same | {c[0] for c in cs if c[1] == top[1] and c[3] == top[3]}
        other = {c[0] for c in cs if c[2] != top[2] and c[0] not in named
                 and (top[4] == "function" or c[1] == top[1])}
        out[a] = (top[0], sorted(same - {top[0]}), sorted(other), *top[1:])
    return out


def by_order(chosen, spans):
    """Labels of an object between two of its labels the table already places: when the functions IDA has between
    those two addresses are as many as the labels between them, each takes its label in order (how order). The
    object is linked whole, in its own label order, from a build the signatures do not hold byte for byte (Civizard's
    LIBSND VMANAGER.OBJ sits between 3.30's and 3.50's). The placed labels may come from any version of the same
    library object; the first and last labels run to the nearest address the table places. Only labels no address has
    yet, only functions with no name of their own."""
    objs = {}
    for f in glob.glob(str(SIGS / "*" / "*.json")):
        v, lib = Path(f).parent.name, Path(f).name[:-5]
        for o in json.load(open(f, encoding="utf-8")):
            if "sig" in o:
                objs[(v, lib, o["name"])] = [n for _off, n in sorted((l["offset"], l["name"]) for l in o["labels"]
                                                                    if not SECTION_LABEL.match(l["name"]))]
    starts = [s for s, _e, _n in spans]
    names = {s: n for s, _e, n in spans}
    placed = {c[0]: a for a, c in chosen.items() if not c[1] and not c[2]}
    out = {}
    for (v, lib, obj), labs in objs.items():
        at = [(i, placed[n]) for i, n in enumerate(labs) if n in placed and chosen[placed[n]][4:6] == (lib, obj)]
        if len(at) < 2:                     # an object placed by two of its labels at least
            continue
        # the object's first and last labels end at the nearest address the table places for anything else
        prev = max((a for a in chosen if a < at[0][1]), default=None)
        nxt = min((a for a in chosen if a > at[-1][1]), default=None)
        if prev is not None:
            at.insert(0, (-1, prev))
        if nxt is not None:
            at.append((len(labs), nxt))
        for (i, a), (j, b) in zip(at, at[1:]):
            between = [s for s in starts if a < s < b]
            if j - i < 2 or len(between) != j - i - 1 or b <= a:
                continue
            pair = list(zip(between, labs[i + 1:j]))
            # a function IDA already gives the label's own name (a FLIRT match the table has no bytes for) agrees
            if any(not (names[s].startswith(("sub_", "nullsub_")) or names[s] == n) or s in chosen
                   or n in placed for s, n in pair):
                continue
            for s, n in pair:
                if names[s] != n:
                    out[s] = (n, [], [], v, lib, obj, "order", 0)
    return out


def table(exe: str):
    data = (CMK_DIR / f"{exe}.EXE").read_bytes()
    base, text = int.from_bytes(data[0x18:0x1C], "little"), data[0x800:]
    fns = json.load(open(CMK_DIR / f"{exe}.idb.ida55-functions.json", encoding="utf-8"))["functions"]
    spans = sorted((int(f["start_linear"], 16), int(f["end_linear"], 16), f["name"]) for f in fns)
    names = {s: n for s, _e, n in spans}
    cands, cover = candidates(text, base)
    chosen = choose(cands, cover)
    chosen.update(by_order(chosen, spans))
    rows = []
    for a, (name, aliases, others, v, lib, obj, how, size) in sorted(chosen.items()):
        inside = next((f"{s:08X}" for s, e, _n in spans if s < a < e), "")
        cur = names.get(a, "")
        if others:
            action = "conflict"
            aliases = others
        elif aliases:
            action = "alias"
        elif cur == name:
            action = "same"
        elif cur.startswith(("sub_", "nullsub_")):
            action = "rename"
        elif cur:
            action = "differs"
        elif inside:
            action = "inside"
        else:
            action = "create"
        rows.append([f"{a:08X}", name, " ".join(aliases), v, lib, obj, how, str(size), cur, inside, action])
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exe", nargs="+", default=["WIZARDS"])
    args = ap.parse_args(argv)
    head = "address\tname\taliases\tversion\tlibrary\tobject\thow\tbytes\tida_name\tinside\taction"
    for exe in args.exe:
        rows = table(exe)
        path = OUT / f"IDA55_CMK.{exe}.psyq-names.tsv"
        path.write_text("\n".join([head] + ["\t".join(r) for r in rows]) + "\n", encoding="utf-8")
        print(f"{exe}: {len(rows)} addresses; " + ", ".join(f"{k} {v}" for k, v in
                                                          sorted(Counter(r[10] for r in rows).items()))
              + f"; versions " + ", ".join(f"{k} {v}" for k, v in Counter(r[3] for r in rows).most_common()))
        print(f"  wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
