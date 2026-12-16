"""Descendant pairs (name rule 2, widened 2026-12-07): a MoM function and a MoO2 SimTex-library routine that are the
same library routine carried into the later game and changed there. Proposed as level LINEAGE, from the code and
the call graph; applied only once a person accepts them (in/moo2-names/lineage-accepted.tsv).

Candidates (a MoM function F, a MoO2 WLIBS routine R):
  - review rows of moo2_names.py that name a WLIBS routine (same name failing the MATCH checks, ReMoM's counterparts
    rows incl. its "¿ ?" guesses, call-graph proposals, moo1_130 gold pairs);
  - the pairs a person accepted (lineage-accepted.tsv) and, for MoO1, moo1_130's pairs carried through MoM: tested
    like the rest, so the evidence says whether the tests agree;
  - call position: a paired F <-> R (MATCH or candidate) where F and R each have exactly one callee not yet paired
    (compiler runtime left out) proposes those two callees.
A candidate is LINEAGE when all three hold:
  1. library: R is WLIBS code; F's ReMoM definition is library code (MoX/; for MoO1, its
     moo1_130 definition is under src/engine/); the evidence notes whether that
     file's MATCH rows point into R's module (a condition until 2026-12-08; a library file's routines can land in
     different modules of the later game);
  2. calls: F's callers and callees, mapped through the pairs (MATCH plus the other candidates, provisionally), and
     R's callers and callees that are paired, share at least one routine at Jaccard >= 0.5; candidates that fail
     drop out and the rest are re-tested until none changes (descendants support each other: Draw -> the palette
     wrapper -> the palette copier);
  3. shape: from the two disassemblies, both have a loop or neither, both test something or neither, and they
     make a comparable number of calls (both none, or within one / half).
One-to-one: a function or routine in two passing candidates leaves both in review."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set, Tuple

from function_mesh import mesh

LINEAGE_ACCEPTED = "lineage-accepted.tsv"
# the name-sync session's file (2026-12-07): status "accepted" is applied, "proposed" is not yet
ACCEPTED_COLUMNS = ["exe", "ida_name_before", "moo2_name", "moo2_module", "kind", "status", "remom_id",
                    "project_name", "reviewed", "evidence"]
JUMP = re.compile(r"^\s*(j[a-z]+|loop[a-z]*)\s+(?:short |near ptr |far ptr |near |far )?([A-Za-z_@$?.][\w@$?.]*)")
LABEL = re.compile(r"^([A-Za-z_@$?.][\w@$?.]*):")
CALL = re.compile(r"^\s*call\s+(?:far ptr |near ptr )?([A-Za-z_@$?][\w@$?]*)\s*(?:;.*)?$")
JACCARD = 0.5


def asm_graph(asm: Path, proc: re.Pattern) -> Tuple[Dict[str, Set[str]], Dict[str, Tuple[bool, bool]]]:
    """{function: names it calls} and {function: (has a loop, tests something)} from an IDA .asm export. A loop is a
    `loop` instruction or a jump back to a label earlier in the function; a test is any conditional jump.
    """
    calls: Dict[str, Set[str]] = defaultdict(set)
    shape: Dict[str, Tuple[bool, bool]] = {}
    cur, labels, loop, cond = None, set(), False, False
    for line in asm.read_text(encoding="latin-1").splitlines():
        m = proc.match(line)
        if m:
            cur, labels, loop, cond = m.group(1), set(), False, False
            continue
        if not cur:
            continue
        words = line.split()
        if words and "endp" in words[:2]:
            shape[cur] = (loop, cond)
            cur = None
            continue
        lab = LABEL.match(line)
        if lab:
            labels.add(lab.group(1))
            continue
        c = CALL.match(line)
        if c:
            if c.group(1) != cur:
                calls[cur].add(c.group(1))
            continue
        j = JUMP.match(line)
        if j:
            op, target = j.groups()
            if op.startswith("loop") or target in labels:
                loop = True
            if op != "jmp":
                cond = True
    return calls, shape


def callers_of(calls: Dict[str, Set[str]]) -> Dict[str, Set[str]]:
    """The reverse call graph."""
    out: Dict[str, Set[str]] = defaultdict(set)
    for f, cs in calls.items():
        for c in cs:
            out[c].add(f)
    return out


def read_accepted(path: Path) -> List[Dict[str, str]]:
    """The reviewed descendant pairs (in/moo2-names/lineage-accepted.tsv, kept by the name-sync session): one row per
    (exe, IDA name before the rename, MoO2 name), status "accepted" or "proposed"."""
    if not path.is_file():
        return []
    rows = mesh.read_tsv(path)
    missing = [c for c in ("exe", "ida_name_before", "moo2_name", "status") if rows and c not in rows[0]]
    if missing:
        raise SystemExit(f"{path}: columns {missing} missing")
    # analogue rows (kind "analogue", 2026-12-12) are recorded here until the ledger's pairs.tsv exists; they never
    # carry a name, so the build sees only the descendant rows
    return [r for r in rows if (r.get("kind") or "descendant") == "descendant"]


def shape_text(loop: bool, cond: bool, n: int) -> str:
    """A shape in words."""
    return f"{n} call{'s' if n != 1 else ''}, {'tests' if cond else 'no test'}, {'loop' if loop else 'no loop'}"


def mom_lineage(exe: str, main: List[Dict], review: List[Dict], mom_asm: Path, proc_mom: re.Pattern,
                or2_asm: Path, proc_or2: re.Pattern, name_to_sym: Dict, syms: List[Dict],
                fn_by_name: Dict[str, Tuple[int, Dict]], key_of: Callable[[int], str],
                remom_file: Dict[str, str], remom_id: Dict[str, str], is_wlibs: Callable[[str], bool],
                module_stem: Callable[[str], str], used: Counter, runtime_names: Set[str],
                lib_prefix: str = "MoX/", source: str = "ReMoM",
                extra: Optional[List[Tuple[str, str, str]]] = None,
                failed_out: Optional[Dict[Tuple[str, str], str]] = None) -> List[Dict]:
    """The LINEAGE rows for one MoM or MoO1 program; the review rows they come from are taken out of `review`.
    `remom_file` gives each mesh key its definition's file in `source` (ReMoM for MoM, moo1_130 for MoO1), and
    `lib_prefix` is that project's library tree (MoX/, src/engine/). `extra` adds candidates (function name, MoO2
    symbol, where from) that no review row carries: the accepted list, moo1_130's pairs carried through MoM. A
    failing one of those has no review row to note it on, so its test results go to `failed_out`."""
    calls_m, shape_m = asm_graph(mom_asm, proc_mom)
    callers_m = callers_of(calls_m)
    asm2, shape2_asm = asm_graph(or2_asm, proc_or2)
    by_sym = {s["symbol"]: s for s in syms}
    calls_2: Dict[str, Set[str]] = defaultdict(set)
    shape_2: Dict[str, Tuple[bool, bool]] = {}
    for sym, names in name_to_sym["_by_sym"].items():
        for a in names:
            for c in asm2.get(a, ()):
                t = name_to_sym.get(c)
                if t and t["symbol"] != sym:
                    calls_2[sym].add(t["symbol"])
            if a in shape2_asm:
                shape_2.setdefault(sym, shape2_asm[a])
    callers_2 = callers_of(calls_2)

    def rt_m(name: str) -> bool:
        return name in runtime_names or name.startswith("_") or "@" in name or name not in fn_by_name

    def rt_2(sym: str) -> bool:
        s = by_sym.get(sym)
        return s is None or s["node"].cls == "watcom-rtl" or sym.startswith("__")

    def real_m(name: str) -> Set[str]:
        return {c for c in calls_m.get(name, ()) if not rt_m(c)}

    def real_2(sym: str) -> Set[str]:
        return {c for c in calls_2.get(sym, ()) if not rt_2(c)}

    p0 = {r["current_name"]: r["moo2_symbol"] for r in main if r.get("moo2_symbol")}
    p0_img = set(p0.values())
    file_mods: Dict[str, Counter] = defaultdict(Counter)
    for r in main:
        f = remom_file.get(r["key"])
        if f and r.get("moo2_module"):
            file_mods[f][module_stem(r["moo2_module"])] += 1

    # candidates: (MoM name, MoO2 symbol) -> the review rows / reasons behind it
    cands: Dict[Tuple[str, str], List[str]] = defaultdict(list)
    from_row: Dict[Tuple[str, str], Dict] = {}
    for r in review:
        sym = r.get("moo2_symbol")
        if not sym or sym not in by_sym or not is_wlibs(r["moo2_module"]) or r["current_name"] not in fn_by_name:
            continue
        if r["confidence"] == "review: not one-to-one" or r["current_name"] in p0 or sym in p0_img:
            continue
        cands[(r["current_name"], sym)].append(f"{r['confidence'][8:]}: {r['evidence']}")
        from_row.setdefault((r["current_name"], sym), r)
    for f, sym, why in extra or ():
        if sym in by_sym and f in fn_by_name and f not in p0 and sym not in p0_img:
            cands[(f, sym)].append(why)
    work = list(p0.items()) + list(cands)
    seen = set(work)
    while work:
        f, s = work.pop()
        uf = [c for c in real_m(f) if c not in p0]
        us = [c for c in real_2(s) if c not in p0_img]
        if len(uf) == 1 and len(us) == 1 and is_wlibs(by_sym[us[0]]["module"]):
            pair = (uf[0], us[0])
            cands[pair].append(f"call position: the one unpaired callee of {f} and of {by_sym[s]['cname']}")
            if pair not in seen:
                seen.add(pair)
                work.append(pair)

    # tests 1 and 3, once
    tested: Dict[Tuple[str, str], Dict] = {}
    for (f, s), why in cands.items():
        sm, file = by_sym[s], remom_file.get(key_of(fn_by_name[f][0]), "")
        stem = module_stem(sm["module"])
        mods = file_mods.get(file, Counter())
        # the module agreement is evidence, not a condition (2026-12-08): a library file's routines need not stay
        # together in the later game (moo1_130 PALUPLD.ASM: Tint_Palette is in palstore.asm, Set_Animation_Palette
        # in animate.c)
        lib_ok = is_wlibs(sm["module"]) and file.startswith(lib_prefix)
        lib = (f"library: {file or 'no ' + source + ' definition'} -> {stem}"
               + (f" (the file's pairs: {', '.join(f'{m} {n}' for m, n in mods.most_common())}"
                  + ("" if stem in mods else f"; none in {stem}") + ")" if mods else " (no pair in the file yet)"))
        a, b = shape_m.get(f), shape_2.get(s)
        na, nb = len(real_m(f)), len(real_2(s))
        shape_ok = (a is not None and b is not None and a == b and (na == 0) == (nb == 0)
                    and abs(na - nb) <= max(1, min(na, nb) // 2))
        shp = (f"shape: {shape_text(*a, na) if a else 'no disassembly'} | {shape_text(*b, nb) if b else 'no disassembly'}")
        tested[(f, s)] = {"lib": lib_ok, "lib_text": lib, "shape": shape_ok, "shape_text": shp, "why": why}

    # test 2, to a fixed point
    live = {p for p, t in tested.items() if t["lib"] and t["shape"]}
    while True:
        nf, ns = Counter(f for f, _ in live), Counter(s for _, s in live)
        prov = {f: s for f, s in live if nf[f] == 1 and ns[s] == 1}
        pairs = {**p0, **prov}
        img = set(pairs.values())
        keep = set()
        for f, s in live:
            mine = {pairs[x] for x in (calls_m.get(f, set()) | callers_m.get(f, set())) if x in pairs and x != f}
            theirs = {y for y in (calls_2.get(s, set()) | callers_2.get(s, set())) if y in img and y != s}
            both, either = mine & theirs, mine | theirs
            j = len(both) / len(either) if either else 0.0
            tested[(f, s)]["calls"] = (len(both), len(either), j, sorted(by_sym[x]["cname"] for x in both))
            if both and j >= JACCARD:
                keep.add((f, s))
        if keep == live:
            break
        live = keep
    for p, t in tested.items():
        t.setdefault("calls", (0, 0, 0.0, []))

    nf, ns = Counter(f for f, _ in live), Counter(s for _, s in live)
    out, taken = [], set()
    for (f, s), t in sorted(tested.items()):
        k, n, j, shared = t["calls"]
        calls_text = f"calls agree {k}/{n} (Jaccard {j:.2f}{': ' + ', '.join(shared) if shared else ''})"
        tests = f"{t['lib_text']}; {calls_text}; {t['shape_text']}"
        row = from_row.get((f, s))
        if (f, s) in live and nf[f] == 1 and ns[s] == 1:
            off, fn = fn_by_name[f]
            sm = by_sym[s]
            name = sm["cname"] if not sm["tie"] else f"{sm['cname']}__{module_stem(sm['module'])}"
            flags = [x for x in (row["flags"].split() if row else []) if x not in ("name-in-use",)]
            if f != name and used.get(name):
                flags.append("name-in-use")
            if sm["tie"] and "moo2-static" not in flags:
                flags.append("moo2-static")
            out.append({"ida_start": fn["linear"], "current_name": f, "moo2_name": name,
                        "moo2_module": sm["module"], "moo2_symbol": s,
                        "evidence": f"{tests}; from: {' | '.join(dict.fromkeys(t['why']))}",
                        "confidence": "LINEAGE", "action": "same" if f == name else "rename",
                        "remom_id": remom_id.get(key_of(off), ""), "calls_agree": f"{k}/{n}",
                        "flags": " ".join(flags), "key": key_of(off)})
            taken.add((f, s))
        else:
            if (f, s) in live:
                failed = ["one-to-one"]
            else:
                failed = [x for x, bad in (("library", not t["lib"]), ("shape", not t["shape"]),
                                           ("calls", t["lib"] and t["shape"])) if bad]
            text = f"lineage test failed ({', '.join(failed)}): {tests}"
            if row is not None:
                row["evidence"] += f"; {text}"
            elif failed_out is not None:
                failed_out[(f, s)] = text
    review[:] = [r for r in review if (r["current_name"], r.get("moo2_symbol")) not in taken]
    return out
