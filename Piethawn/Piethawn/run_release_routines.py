#!/usr/bin/env python3
"""Release-only routines from SimTex_Styles' tier-3 review of the functions no reference routine holds (Star Lords,
the MoM demo, MoM 1.00-1.30, Civizard), for ledger_build.

Inputs:
  out/tier3-release/<set>-NN.tsv                       the batches sent (set, release, exe, address, ida_name, size, ...)
  out/tier3-release/<set>-NN.SimTex_Styles-names.tsv   its answer per row (release, exe, address, decision, name,
                                                       reason): name | hold | library | none
  out/tier3-release/placements.review.tsv              the holds that are a reference routine's copy, with
                                                       SimTex_Styles' verdict (release, exe, address, routine,
                                                       decision accept | hold | reject, note)
  in/library-names/ IDA55_CMK.WIZARDS.psyq-names.tsv (Psy-Q), IDA55_SL.<EXE>.msc-names.tsv (Microsoft C),
                    IDA55_SL.<EXE>.adlib-names.tsv (Ad Lib, run_starlords_adlib_names.py),
                    <release>.<EXE>.bc31-names.tsv (Borland, run_release_lib_names.py): library routines, tier 1
  J:/STU_DASM/<release>/<EXE>.idb.ida55-functions.json each release's functions (end, segment, bytes)
  the ledger's releases.tsv and pairs.tsv              what is placed already

Rules (ledger README, Keys; SimTex_Styles 2026-12-27):
- A routine is keyed in the oldest release that holds it: <GAME>.<EXE>@<release>.<addr>, the address in that
  release's releases-row width (Civizard 8 digits, the rest 6). Releases oldest first as ledger_build's
  RELEASES_IN_ORDER; Star Lords' STARLORD before VORTEX.
- One name in one game is one routine. Its copies in later releases are releases rows on that key, how "review",
  code same (identical bytes) or changed (with the byte similarity; Civizard: read, MIPS against x86). A copy in a
  second EXE of the oldest release (STARLORD and VORTEX) is a routine of its own, joined to the first by an accepted
  same pair (reviewer SimTex_Styles, source "tier-3 review"); the tier 3 name sits on the first only.
- kind: port for Civizard rows whose reason starts "port", code otherwise; library for decision library (no name).
  A hold is a routine with no name yet (SimTex_Styles' work list), except a placement hold: that becomes a releases
  row on the reference routine once placements.review.tsv accepts it. decision none: no routine.
- A placement is refused when the routine already has a row in that release's same EXE, its accepted same-pair
  partner has one in that release's EXE, or two functions claim it. A placement on a routine whose row in that
  release is in another EXE makes a routine of its own, joined by an accepted same pair.
- The library tables add library routines with their tier 1 names; an address the review already holds keeps the
  review's routine, and takes the table's name only when the review said library (the Ad Lib driver).
- An overlay stub (5-byte jmp far in a stubNNN segment) no releases row places is a stub routine of its release when
  the function it jumps to is placed there.

Writes out/release-maps/release-routines.tsv (routine, game, exe, release, addr, end, segment, kind, note),
release-copies.tsv (routine, release, exe, addr, how, code, similarity), release-pairs.tsv (pairs.tsv columns) and
release-tier3.tsv (names.tsv columns: SimTex_Styles' tier 3 rows, for ledger_build --seed-tier3) and
release-tier1.tsv (the library tables' names). Writes nothing else; ledger_build reads all but release-tier3.tsv.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from function_mesh.ledger_build import (LEDGER, NAME_COLS, PAIR_COLS, RELEASE_COLS, RELEASES_IN_ORDER,  # noqa: E402
                                        order)

T3 = HERE / "out" / "tier3-release"
OUT = HERE / "out" / "release-maps"
DASM = Path("J:/STU_DASM")
PLACEMENTS = T3 / "placements.review.tsv"
ENTRY = re.compile(r"the key belongs on the real entry ([0-9A-F]{6,8})")
PAIR_MOVES = T3 / "pair-moves.review.tsv"           # release-map rows SimTex_Styles' pair review withdrew
PSYQ = HERE / "in" / "library-names" / "IDA55_CMK.WIZARDS.psyq-names.tsv"
# the Borland releases whose overlay stubs can jump to code the reference has not (community patches excluded)
STUB_RELEASES = ("IDA55_MOMDEM", "IDA55_MOM100", "IDA55_MOM101", "IDA55_MOM110", "IDA55_MOM120", "IDA55_MOM130",
                 "IDA55_MOO1_1993-09-10", "IDA55_MOO1_1993-09-27", "IDA55_MOO1_1993-10-08", "IDA55_MOO1120")
OWN_HOW = ("review", "stub-jump")           # releases rows this script writes (release-copies.tsv)
PSYQ_RESULTS = HERE / "out" / "civizard-psyq" / "results.tsv"
ROUTINE_COLS = ["routine", "game", "exe", "release", "addr", "end", "segment", "kind", "note"]
DAY = "2026-12-27"   # the date of SimTex_Styles' answers


def read(path: Path):
    if not path.is_file():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def write(path: Path, cols, rows) -> int:
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\t".join(cols) + "\n")
        for r in rows:
            f.write("\t".join(str(r.get(c, "")) for c in cols) + "\n")
    return len(rows)


_dumps = {}


def fn(release: str, exe: str, addr: int):
    """A release function from its functions export (Civizard overlays: one IDB each)."""
    if (release, exe) not in _dumps:
        p = DASM / release / f"{exe}.idb.ida55-functions.json"
        _dumps[(release, exe)] = ({int(f["start_linear"], 16): f for f in json.load(open(p))["functions"]}
                                  if p.is_file() else {})
    return _dumps[(release, exe)].get(addr)


def width(release: str) -> int:
    return 8 if release == "IDA55_CMK" else 6


def game_of(release: str) -> str:
    return "MOO1" if release in ("IDA55_SL",) or release.startswith("IDA55_MOO1") else "MOM"


def compare(a, b) -> tuple:
    """(code, similarity) of a copy against its routine's first function."""
    if a is None or b is None:
        return "changed", ""
    x, y = bytes.fromhex(a.get("bytes_hex", "")), bytes.fromhex(b.get("bytes_hex", ""))
    if x == y:
        return "same", ""
    return "changed", f"{SequenceMatcher(None, x, y, autojunk=False).ratio():.2f}"


def main() -> int:
    rows = []
    for path in sorted(T3.glob("*.SimTex_Styles-names.tsv")):
        rows += read(path)
    log = []
    rank = lambda r: (RELEASES_IN_ORDER.index(r["release"]), r["exe"] != "STARLORD", r["exe"], int(r["address"], 16))

    routines, copies, pairs, tier3 = [], [], [], []

    def new_routine(r, kind, note=""):
        rel, exe, a = r["release"], r["exe"], int(r["address"], 16)
        # the review can put a key on the real entry inside IDA's function (a Civizard overlay's data table in
        # front of its code): the routine starts there and ends where IDA's function does
        m = ENTRY.search(r.get("reason", ""))
        if m:
            a = int(m.group(1), 16)
            note = (note + "; " if note else "") + f"IDA's function starts at {r['address']}"
        f = fn(rel, exe, a) or (fn(rel, exe, int(r["address"], 16)) if m else None)
        if f is None:
            log.append(f"no function in the export: {rel} {exe} {r['address']}")
            return None
        key = f"{game_of(rel)}.{exe}@{rel}.{a:0{width(rel)}X}"
        routines.append({"routine": key, "game": game_of(rel), "exe": exe, "release": rel,
                         "addr": f"{a:0{width(rel)}X}", "end": f"{int(f['end_linear'], 16):0{width(rel)}X}",
                         "segment": f["segment"], "kind": kind, "note": note})
        return key

    def kind_of(r):
        return "port" if r["release"] == "IDA55_CMK" and r["reason"].lower().startswith("port") else "code"

    # named: one routine per (game, name)
    by_name = defaultdict(list)
    for r in rows:
        if r["decision"] == "name":
            by_name[(game_of(r["release"]), r["name"])].append(r)
    for (game, name), rs in sorted(by_name.items()):
        rs.sort(key=rank)
        first = rs[0]
        kinds = {kind_of(r) for r in rs}
        head = {}                                  # exe of the oldest release -> key
        for r in rs:
            if r["release"] == first["release"]:
                k = new_routine(r, kind_of(first) if len(kinds) == 1 else "code")
                if k is None:
                    continue
                if head:
                    a0 = list(head.values())[0]
                    code, sim = compare(fn(r["release"], r["exe"], int(r["address"], 16)),
                                        fn(first["release"], first["exe"], int(first["address"], 16)))
                    pairs.append({"a": a0, "b": k, "kind": "same", "status": "accepted", "source": "tier-3 review",
                                  "evidence": f"one name in SimTex_Styles' tier-3 review ({name}); bytes {code}"
                                              + (f" {sim}" if sim else ""),
                                  "reviewer": "SimTex_Styles", "date": DAY})
                head[r["exe"]] = k
            else:
                if not head:
                    continue
                k = head.get(r["exe"]) or list(head.values())[0]
                a0 = next(x for x in rs if f"{x['exe']}@{x['release']}" == k.split(".")[1])
                code, sim = ("read", "") if "IDA55_CMK" in (r["release"], first["release"]) else \
                    compare(fn(r["release"], r["exe"], int(r["address"], 16)),
                            fn(a0["release"], a0["exe"], int(a0["address"], 16)))
                copies.append({"routine": k, "release": r["release"], "exe": r["exe"],
                               "addr": f"{int(r['address'], 16):0{width(r['release'])}X}", "how": "review",
                               "code": code, "similarity": sim})
        if head:
            k0 = list(head.values())[0]
            tier3.append({"routine": k0, "name": name, "tier": "3", "source": "SimTex_Styles",
                          "reason": first["reason"], "date": DAY})
        if len(kinds) > 1:
            log.append(f"port and code rows under one name: {name} ({', '.join(sorted(kinds))}); kind code")

    # library and holds: a routine with no name; placement holds wait for placements.review.tsv
    place = {(p["release"], p["exe"], p["address"].upper()): p for p in read(PLACEMENTS)}
    PLACE = re.compile(r"placement|place as its counterpart|a placement|demo copy of|compare before naming")
    NOT_PLACE = re.compile(r"not a placement|placement only if|placement or a new name is still open")  # as place.py
    for r in sorted(rows, key=rank):
        k3 = (r["release"], r["exe"], r["address"].upper())
        if r["decision"] == "library":
            new_routine(r, "library", "tier-3 review: library")
        elif r["decision"] == "hold":
            p = place.get(k3)
            if p and p["decision"] == "accept":
                continue                            # a releases row on the reference routine (below)
            if p is None and PLACE.search(r["reason"].lower()) and not NOT_PLACE.search(r["reason"]):
                log.append(f"placement hold not yet reviewed: {' '.join(k3)}")
                continue
            new_routine(r, kind_of(r), "tier-3 review: held")

    # placements accepted: releases rows on the reference routine
    have = defaultdict(set)                        # release -> routines with a row there
    at_map = set()                                 # (release, EXE, routine, address) the ledger already has
    have_exe = defaultdict(set)                    # (release, EXE) -> routines with a row there
    moves = read(PAIR_MOVES) if PAIR_MOVES.is_file() else []
    gone = {(m["routine"], m["release"], m["exe"], m["addr"]) for m in moves}
    for r in read(LEDGER / "releases.tsv"):
        if (r["routine"], r["release"], r["exe"], r["addr"]) in gone or r["how"] in OWN_HOW:
            continue                                # OWN_HOW: this script's rows from its last run, made again below
        have[r["release"]].add(r["routine"])
        have_exe[(r["release"], r["exe"])].add(r["routine"])
        at_map.add((r["release"], r["exe"], r["routine"], r["addr"].upper()))
    twin = defaultdict(set)
    for r in read(LEDGER / "pairs.tsv"):
        if r["kind"] == "same" and r["status"] == "accepted":
            twin[r["a"]].add(r["b"])
            twin[r["b"]].add(r["a"])
    by_addr = {(r["release"], r["exe"], r["address"].upper()): r for r in rows}
    acc = [p for p in place.values() if p["decision"] == "accept"]
    n_rt = Counter((p["release"], p["routine"]) for p in acc)
    for p in sorted(acc, key=lambda p: (RELEASES_IN_ORDER.index(p["release"]), p["exe"], p["address"])):
        rt, rel = p["routine"], p["release"]
        if (rel, p["exe"], rt, f"{int(p['address'], 16):0{width(rel)}X}") in at_map:
            log.append(f"placement agrees with the release map: {rel} {p['exe']} {p['address']} {rt}")
            continue
        if rt in have[rel]:
            # the routine's same-pair twin when the twin is free in this release (a Civizard overlay holding
            # the MAGIC copy of a routine the WIZARDS IDB holds)
            free = sorted(t for t in twin[rt] if t not in have[rel] and t.split(".")[0] == rt.split(".")[0])
            if len(free) == 1:
                log.append(f"placed on the twin: {rel} {p['exe']} {p['address']} {rt} -> {free[0]}")
                rt = free[0]
        why = ("routine placed" if rt in have[rel] else
               "partner placed" if twin[rt] & have_exe[(rel, p["exe"])] else
               "twice" if n_rt[(rel, p["routine"])] > 1 else "")
        if why == "routine placed" and p["exe"] not in {e for (rl, e), s in have_exe.items() if rl == rel and rt in s}:
            # a second copy in another EXE of the release (Civizard's NEWGAME overlay holding MAGIC's
            # Spell_Select_Screen): a routine of its own in that EXE, joined to the routine by an accepted same pair,
            # as the STARLORD / VORTEX copies are
            r = by_addr[(rel, p["exe"], p["address"].upper())]
            k = new_routine(r, kind_of(r), f"tier-3 review: a second copy of {rt} in this release")
            if k:
                pairs.append({"a": rt, "b": k, "kind": "same", "status": "accepted", "source": "tier-3 review",
                              "evidence": f"SimTex_Styles' placement on {rt} ({p.get('target', '')}); {rt} has its "
                                          f"row in {rel} in another EXE", "reviewer": "SimTex_Styles", "date": DAY})
                log.append(f"second copy in another EXE: {rel} {p['exe']} {p['address']} {rt} -> {k}")
            continue
        if why:
            # refused: the function stays a routine of its own, with no name, until the conflict is settled
            log.append(f"placement refused ({why}): {rel} {p['exe']} {p['address']} {rt}")
            r = by_addr[(rel, p["exe"], p["address"].upper())]
            new_routine(r, kind_of(r), f"tier-3 review: held; placement on {rt} refused ({why})")
            continue
        have[rel].add(rt)
        have_exe[(rel, p["exe"])].add(rt)
        code, sim = p.get("code", ""), ""
        if rel != "IDA55_CMK":
            g, e, a = rt.split(".")
            ref_rel = "IDA55_MOO1130_official" if g == "MOO1" else "IDA55_MOM131"
            code, sim = compare(fn(rel, p["exe"], int(p["address"], 16)), fn(ref_rel, e, int(a, 16)))
        copies.append({"routine": rt, "release": rel, "exe": p["exe"],
                       "addr": f"{int(p['address'], 16):0{width(rel)}X}", "how": "review",
                       "code": code or "read", "similarity": sim})

    # a withdrawn release-map row whose function the review placed nowhere else: a routine of its own, no name yet
    placed_at = {(p["release"], p["exe"], p["address"].upper()) for p in acc}
    for m in moves:
        if (m["release"], m["exe"], m["addr"].upper()) not in placed_at:
            new_routine({"release": m["release"], "exe": m["exe"], "address": m["addr"]}, "code",
                        f"pair review: not {m['routine']}; held")

    # Civizard's Psy-Q SDK code (run_civizard_psyq_names.py): library routines with the SDK's name at tier 1; a name
    # the database holds twice carries the object's stem, as run_civizard_psyq_apply.py wrote it (its results.tsv)
    # Star Lords' Microsoft C 6.00 run-time (run_starlords_lib_names.py) the same way: a function inside a placed
    # module with no public at its start (action library) is library code with no name; an address where IDA has
    # no function yet (create, inside) waits for the function to be made in the IDB
    tier1 = []
    taken = {(r["release"], r["exe"], r["addr"]) for r in routines}
    suffixed = {r["address"]: r["name"] for r in read(PSYQ_RESULTS) if r["outcome"] == "done"}
    lib_names = HERE / "in" / "library-names"
    tables = [("IDA55_CMK", "WIZARDS", PSYQ, "Psy-Q", ("same", "rename", "create", "differs", "alias"))] + \
        [("IDA55_SL", exe, lib_names / f"IDA55_SL.{exe}.msc-names.tsv", "Microsoft C",
          ("same", "rename", "differs", "library")) for exe in ("STARLORD", "VORTEX")] + \
        [("IDA55_SL", exe, lib_names / f"IDA55_SL.{exe}.adlib-names.tsv", "Ad Lib",
          ("same", "rename")) for exe in ("STARLORD", "VORTEX")] + \
        [(p.name.split(".")[0], p.name.split(".")[1], p, "Borland C++ 3.1", ("same", "rename", "differs", "library"))
         for p in sorted(lib_names.glob("*.bc31-names.tsv"))]
    by_place = {(r["release"], r["exe"], r["addr"]): r for r in routines}
    for rel, exe, path, sdk, actions in tables:
        if not path.is_file():
            continue
        for p in read(path):
            if p["action"] not in actions:
                continue                           # inside another function, a conflict, or no function yet
            a = f"{int(p['address'], 16):0{width(rel)}X}"
            name = p["ida_name"] if p["action"] == "alias" else suffixed.get(p["address"], p["name"]) \
                if rel == "IDA55_CMK" else p["name"]
            src = (f"{p['library']} {p['object']}" if sdk.startswith("Borland") else
                   f"Ad Lib {p['object']}" + (", changed by SimTex" if "changed" in p["how"] else "")
                   if sdk == "Ad Lib" else f"{sdk} {p['version']} {p['library']} {p['object']}")
            if (rel, exe, a) in taken:
                r = by_place.get((rel, exe, a))
                if r and r["kind"] == "library" and name and r["routine"] not in {t["routine"] for t in tier1}:
                    tier1.append({"routine": r["routine"], "name": name, "source": src})   # the review said library
                else:
                    log.append(f"{sdk} code at a routine of the tier-3 review: {rel} {exe} {a} {name} (left out)")
                continue
            k = new_routine({"release": rel, "exe": exe, "address": a}, "library", src if name else
                            f"in {src}, no public")
            if k and name:
                tier1.append({"routine": k, "name": name, "source": src})

    # overlay stubs no releases row places (5-byte jmp far in a stubNNN segment): a stub routine of the release
    # when the function it jumps to is a routine there (a release-only one, or a reference routine whose 1.31 stub
    # the release map did not pair); the apply step writes j_<target's name>
    # A stub belongs to what its jump reaches: a placed reference stub whose jump goes elsewhere than its target's
    # placement there (the release map placed it by a target placement the review later moved) is withdrawn, and a
    # stub that jumps to a reference routine takes that routine's reference stub when the release has it nowhere.
    ledger_routines = read(LEDGER / "routines.tsv")
    stub_withdrawn_before = defaultdict(dict)      # the ledger never has these rows: the release maps give them
    for m in (read(OUT / "release-withdrawn.tsv") if (OUT / "release-withdrawn.tsv").is_file() else []):
        if m["note"].startswith("stub jumps to"):
            stub_withdrawn_before[(m["release"], m["exe"])][int(m["addr"], 16)] = m["routine"]
    stub_target = {r["routine"]: m.group(1) for r in ledger_routines
                   if r["kind"] == "stub" and (m := re.match(r"stub of (\S+)", r["note"]))}
    ref_stub = {t: k for k, t in stub_target.items() if "@" not in k}
    old_release_stubs = {k for k in stub_target if "@" in k}     # this run makes them again
    gone = {(m["routine"], m["release"], m["exe"], m["addr"].upper()) for m in moves}
    at_rel = defaultdict(dict)                     # (release, exe) -> address -> routine
    for r in read(LEDGER / "releases.tsv"):
        if r["routine"] not in old_release_stubs and r["how"] not in OWN_HOW and \
                (r["routine"], r["release"], r["exe"], r["addr"].upper()) not in gone:
            at_rel[(r["release"], r["exe"])][int(r["addr"], 16)] = r["routine"]
    for r in routines:
        at_rel[(r["release"], r["exe"])][int(r["addr"], 16)] = r["routine"]
    for r in copies:
        at_rel[(r["release"], r["exe"])][int(r["addr"], 16)] = r["routine"]
    n_stub = Counter()
    for rel in STUB_RELEASES:
        for exe in ("WIZARDS", "MAGIC", "ORION", "STARMAP"):
            p = DASM / rel / f"{exe}.idb.ida55-functions.json"
            if not p.is_file():
                continue
            fns = json.load(open(p))["functions"]
            base = {}
            for f in fns:
                seg, off = f["start_ea"].split(":")
                base.setdefault(seg, int(f["start_linear"], 16) - int(off, 16))
            here = at_rel[(rel, exe)]
            for a, k in stub_withdrawn_before.get((rel, exe), {}).items():
                here.setdefault(a, k)                # a release map row withdrawn last run: checked again
            where = {k: a for a, k in here.items()}
            jumps = {}
            for f in fns:
                b = bytes.fromhex(f.get("bytes_hex", ""))
                ovr = "ovr" + f["segment"][4:]
                if f["segment"].startswith("stub") and len(b) == 5 and b[0] == 0xEA and ovr in base:
                    jumps[int(f["start_linear"], 16)] = base[ovr] + int.from_bytes(b[1:3], "little")
            for a, t in sorted(jumps.items()):            # placed stubs that jump elsewhere than their target
                k = here.get(a)
                if k in stub_target and where.get(stub_target[k]) not in (None, t):
                    moves.append({"routine": k, "release": rel, "exe": exe, "addr": f"{a:06X}",
                                  "note": f"stub jumps to {t:06X}, not to {stub_target[k]} at "
                                          f"{where[stub_target[k]]:06X}"})
                    del here[a], where[k]
                    n_stub["withdrawn (jumps elsewhere)"] += 1
            in_release = {k for (r_, _x), m in at_rel.items() if r_ == rel for k in m.values()}
            for a, t in sorted(jumps.items()):
                if a in here:
                    continue
                if t not in here:
                    n_stub["target not placed"] += 1
                    continue
                s = ref_stub.get(here[t])
                if s and s not in in_release:
                    copies.append({"routine": s, "release": rel, "exe": exe, "addr": f"{a:06X}",
                                   "how": "stub-jump", "code": "same", "similarity": ""})
                    here[a] = s
                    in_release.add(s)
                    n_stub["reference stub by its jump"] += 1
                    continue
                k = new_routine({"release": rel, "exe": exe, "address": f"{a:06X}"}, "stub", f"stub of {here[t]}")
                if k:
                    n_stub["placed"] += 1
    log.append(f"overlay stubs: {dict(n_stub)}")

    keys = Counter(r["routine"] for r in routines)
    for k, c in keys.items():
        if c > 1:
            log.append(f"one key twice: {k}")
    routines.sort(key=lambda r: order(r["routine"]))
    copies.sort(key=lambda r: (order(r["routine"]), r["release"]))
    pairs.sort(key=lambda r: (order(r["a"]), order(r["b"])))
    tier3.sort(key=lambda r: order(r["routine"]))
    OUT.mkdir(parents=True, exist_ok=True)
    n = {"routines": write(OUT / "release-routines.tsv", ROUTINE_COLS, routines),
         "copies": write(OUT / "release-copies.tsv", RELEASE_COLS, copies),
         "withdrawn": write(OUT / "release-withdrawn.tsv", ["routine", "release", "exe", "addr", "note"], moves),
         "pairs": write(OUT / "release-pairs.tsv", PAIR_COLS, pairs),
         "tier3": write(OUT / "release-tier3.tsv", NAME_COLS, tier3),
         "tier1": write(OUT / "release-tier1.tsv", ["routine", "name", "source"],
                        sorted(tier1, key=lambda r: order(r["routine"])))}
    print(n, Counter(r["kind"] for r in routines))
    for line in log:
        print(" ", line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
