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
- kind: port for Civizard rows whose reason starts "port", patch for the community patches' rows (1.40n-1.60), code
  otherwise; library for decision library (no name), and for a name whose reason starts "library, tier 1: <source>"
  (a tier 1 name from that SDK).
- The community patches (rel-04, SimTex_Styles and Jim 2026-12-28): a hold "placement: the patch's rewrite of X (<key>)"
  is an accepted placement, a releases row on <key> with code rewritten; a row "same as <release> <addr>" takes that
  row's decision; the patch's code copied into later patch releases (rel-04.later-copies.tsv) does too. A release-map
  row at a function the boundary fix deleted (patch-function-fix.tsv, run_patch_function_fix.py), or at an address
  the review gives to another routine, is withdrawn.
  A hold is a routine with no name yet (SimTex_Styles' work list), except a placement hold: that becomes a releases
  row on the reference routine once placements.review.tsv accepts it. decision none: no routine.
- A placement is refused when the routine already has a row in that release's same EXE, its accepted same-pair
  partner has one in that release's EXE, or two functions claim it. A placement on a routine whose row in that
  release is in another EXE makes a routine of its own, joined by an accepted same pair.
- The library tables add library routines with their tier 1 names; an address the review already holds keeps the
  review's routine, and takes the table's name only when the review said library (the Ad Lib driver).
- An overlay stub (5-byte jmp far in a stubNNN segment) no releases row places is a stub routine of its release when
  the function it jumps to is placed there; a stub follows its jump (Jim, 2026-12-28): a placed stub whose jump
  reaches another routine is withdrawn, and the same slot jumping to the same routine in a later release is a row on
  the earlier release's stub.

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
# an answer naming a library routine from its SDK ("library, tier 1: Psy-Q LIBSND SsUtKeyOnV; ..."): a library
# routine with that tier 1 name, the source what follows "tier 1:" (SimTex_Styles cmk-15)
LIB_TIER1 = re.compile(r"library, tier 1: ([^;]+)")
READ_LAST = ("cmk-11.SimTex_Styles-names.tsv", "cmk-12.SimTex_Styles-names.tsv", "cmk-15.SimTex_Styles-names.tsv",
             "ctx-16.SimTex_Styles-names.tsv",
             "rel-20.SimTex_Styles-names.tsv")   # rel-20 names two Star Lords rows ctx-16 held
# answers with no release-routine rows (address ranges of reference routines): not read
NOT_READ = ("ovr-01.SimTex_Styles-names.tsv",    # the OVERLAY.LIB copies: no change; MoO1's two gaps, now routines
            "sl-19.SimTex_Styles-names.tsv")    # its placements as holds in sl-19.placements; the rest no change
SL_PAIR = re.compile(r"same pair with (STARLORD|VORTEX) ([0-9A-F]{6})\b")
ENTRY = re.compile(r"the key belongs on the real entry ([0-9A-F]{6,8})")
PAIR_MOVES = T3 / "pair-moves.review.tsv"           # release-map rows SimTex_Styles' pair review withdrew
PSYQ = HERE / "in" / "library-names" / "IDA55_CMK.WIZARDS.psyq-names.tsv"
# the community patches (Insecticide 1.40n and the patches after it): their own code is kind patch
PATCH_RELEASES = ("IDA55_MOM140n", "IDA55_MOM15000", "IDA55_MOM15100", "IDA55_MOM15203", "IDA55_MOM16000")
# the Borland releases whose overlay stubs can jump to code the reference has not
STUB_RELEASES = ("IDA55_MOO1_1993-09-10", "IDA55_MOO1_1993-09-27", "IDA55_MOO1_1993-10-08", "IDA55_MOO1120",
                 "IDA55_MOMDEM", "IDA55_MOM100", "IDA55_MOM101", "IDA55_MOM110", "IDA55_MOM120", "IDA55_MOM130") + \
    PATCH_RELEASES
# the patch IDBs' function boundaries over rewritten code (run_patch_function_fix.py): a release-map row at a function
# the fix deleted is withdrawn
PATCH_FIXES = (OUT / "patch-function-fix.tsv", OUT / "patch-function-fix-2.tsv",   # rel-04 fix; the re-layout;
               OUT / "patch-function-fix-3.tsv",   # the re-layout's two helpers that held a block of their caller
               OUT / "patch-function-fix-4.tsv",   # rel-06: 1.60 MAGIC 01458A, the overlapping entry
               OUT / "patch-function-fix-12.tsv")  # Borland RTL pieces IDA cut off (normalize, eof, close)
# a patch's code copied unchanged into a later patch release (release, exe, address, of_release, of_address,
# similarity): the row takes the decision SimTex_Styles gave the code it copies
LATER_COPIES = (T3 / "rel-04.later-copies.tsv", T3 / "rel-05.later-copies.tsv",
                T3 / "rel-05.placements.later-copies.tsv",   # rel-05: the re-layout's patch code; the 7 placements
                T3 / "rel-06.later-copies.tsv")   # rel-06: the address-only "rewritten" rows read
SAME_AS = re.compile(r"^(?:placement: )?same as (IDA55_\w+) (?:(WIZARDS|MAGIC) )?([0-9A-F]{6})\b")
# rel-04 "the patch's rewrite of X (<1.31 key>)"; rel-05 "rewrite of X (<key>)", the key of a routine of an earlier patch
REWRITE_OF = re.compile(r"^placement: (?:the patch's )?rewrite of \w+ \((MOM\.\w+(?:@IDA55_\w+)?\.[0-9A-F]{6})\)")
# rel-06 "placement: <why>; a releases row on X (<key>)"
REWRITE_ROW = re.compile(r"^placement:.*?a releases row on \w+ \((MOM\.\w+(?:@IDA55_\w+)?\.[0-9A-F]{6})\)")
OWN_HOW = ("review", "stub-jump")           # releases rows this script writes (release-copies.tsv)
PSYQ_RESULTS = HERE / "out" / "civizard-psyq" / "results.tsv"
ROUTINE_COLS = ["routine", "game", "exe", "release", "addr", "end", "segment", "kind", "note"]
DAY = "2026-12-27"   # the date of SimTex_Styles' answers
DAY_PATCH = "2026-12-28"   # the date of its answers on the community patches (rel-04)
DAY_SL18 = "2026-12-31"    # the date of its sl-18 / rel-17 answers
BATCH_DAY = {"rel-20.SimTex_Styles-names.tsv": "2026-12-31"}   # batches answered after DAY / DAY_PATCH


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


def patch_rows(rows, log):
    """The community patches' answers (rel-04), with their later copies (LATER_COPIES): (rows, placements). A row
    "same as <release> [<EXE>] <addr>" takes that row's decision; a stub row is left to the overlay stub step (a stub
    follows its jump); a hold "placement: the patch's rewrite of X (<key>)" is an accepted placement on <key>
    (SimTex_Styles 2026-12-28: every placement of the batch accepted)."""
    by = {(r["release"], r["exe"], r["address"].upper()): r for r in rows}
    extra = []
    for c in (c for path in LATER_COPIES for c in read(path)):
        src = by.get((c["of_release"], c["exe"], c["of_address"].upper()))
        if src is None:
            log.append(f"later copy of nothing: {c['release']} {c['exe']} {c['address']}")
            continue
        extra.append(dict(src, release=c["release"], address=c["address"],
                          reason=f"same as {c['of_release']} {c['exe']} {c['of_address']} "
                                 f"(similarity {c['similarity']})"))
    rows = rows + extra
    by.update({(r["release"], r["exe"], r["address"].upper()): r for r in extra})

    def resolve(r, depth=0):
        m = SAME_AS.match(r["reason"]) if r["decision"] == "hold" else None
        if m and depth < 5:
            ref = by.get((m.group(1), m.group(2) or r["exe"], m.group(3)))
            if ref is not None:
                return resolve(ref, depth + 1)
        return r

    out, place, copy_of = [], {}, {}
    for r in rows:
        if r["release"] not in PATCH_RELEASES:
            out.append(r)
            continue
        f = fn(r["release"], r["exe"], int(r["address"], 16))
        if f is not None and f["segment"].startswith("stub"):
            log.append(f"patch stub row left to the stub step: {r['release']} {r['exe']} {r['address']} "
                       f"{r['decision']} {r['name']}")
            continue
        src = resolve(r)
        if src is not r and src["decision"] == "name":
            r = dict(r, decision="name", name=src["name"], reason=r["reason"])
        elif src is not r and src["decision"] == "hold" and (
                (src["release"], src["exe"]) != (r["release"], r["exe"])
                or compare(fn(r["release"], r["exe"], int(r["address"], 16)),
                           fn(src["release"], src["exe"], int(src["address"], 16)))[0] == "same"):
            # a copy of a function with no name yet: a releases row on the routine the earlier one becomes. In the
            # same release and EXE, "same as" on a hold is the same answer (1.60 MAGIC ovr051), not a copy, unless
            # the code is equal
            copy_of[(r["release"], r["exe"], r["address"].upper())] = (src["release"], src["exe"],
                                                                         src["address"].upper())
        m = (REWRITE_OF.match(src["reason"]) or REWRITE_ROW.match(src["reason"])) if src["decision"] == "hold" else None
        if m:
            k = (r["release"], r["exe"], r["address"].upper())
            place[k] = {"release": r["release"], "exe": r["exe"], "address": r["address"], "routine": m.group(1),
                        "target": "", "decision": "accept", "similarity": "",
                        "note": f"SimTex_Styles {DAY_PATCH} (rel-04): {r['reason']}"}
        out.append(r)
    return out, place, copy_of


def patch_fix_moves(rows, place, log):
    """Release-map rows of the patch releases that the boundary fix (PATCH_FIXES) or the review takes away: a row at a
    function the fix deleted or inside one it made, or at an address SimTex_Styles' review gives to another routine. Rows this withdrew
    before are checked again (the release maps give them on every build)."""
    spec = [r for path in PATCH_FIXES for r in read(path)]
    made = {(r["release"], r["exe"], r["start"]) for r in spec if r["action"] in ("make", "make-auto", "code")}
    deleted = {(r["release"], r["exe"], r["start"]): r["note"] for r in spec
               if r["action"] == "delete" and (r["release"], r["exe"], r["start"]) not in made}
    review_at = {(r["release"], r["exe"], r["address"].upper()): r["name"] for r in rows
                 if r["release"] in PATCH_RELEASES and r["decision"] == "name"}
    review_at.update({k: p["routine"] for k, p in place.items()
                      if p["release"] in PATCH_RELEASES and p["decision"] == "accept"})
    ledger = [r for r in read(LEDGER / "releases.tsv") if r["how"] not in OWN_HOW]
    seen = {(r["routine"], r["release"], r["exe"], r["addr"]) for r in ledger}
    for m in read(OUT / "release-withdrawn.tsv"):
        if m["note"].startswith("patch fix") and (m["routine"], m["release"], m["exe"], m["addr"]) not in seen:
            ledger.append({"routine": m["routine"], "release": m["release"], "exe": m["exe"], "addr": m["addr"]})
    out = []
    for r in ledger:
        if r["release"] not in PATCH_RELEASES or "@" in r["routine"]:
            continue                               # a release-only routine is this script's own
        k = (r["release"], r["exe"], r["addr"].upper())
        a = int(r["addr"], 16)
        inside = next((m for m in spec if m["action"] in ("make", "code") and (m["release"], m["exe"]) == k[:2]
                       and int(m["start"], 16) < a < int(m["end"], 16)), None) or \
            next((m for m in spec if m["action"] == "tail" and (m["release"], m["exe"]) == k[:2]
                  and int(m["start"], 16) <= a < int(m["end"], 16)), None)
        if k in deleted:
            note = f"patch fix: no function at {r['addr']} after the boundary fix ({deleted[k]})"
        elif inside:
            at = inside["owner"] if inside["action"] == "tail" else inside["start"]
            note = f"patch fix: {r['addr']} is inside the function at {at} ({inside['note']})"
        elif k in review_at and review_at[k] != r["routine"]:
            note = f"patch fix: SimTex_Styles' review puts {review_at[k]} at {r['addr']}"
        elif fn(r["release"], r["exe"], a) is None and r.get("code", "") != "label-only":
            # the patch took the code out (1.60: zero bytes under the old label); label-only rows are a name at a
            # label by design (LUDIV@)
            note = f"patch fix: no function at {r['addr']} in the IDB (the patch removed the code)"
        else:
            continue
        out.append({"routine": r["routine"], "release": r["release"], "exe": r["exe"], "addr": r["addr"],
                    "note": note})
    log.append(f"patch fix: {len(out)} release-map rows withdrawn")
    return out


def sl_same_pairs(rows, log):
    """Star Lords answers "accept: same pair with STARLORD <addr> <name>" (sl-18, SimTex_Styles 2026-12-31): the
    copy in the other EXE is one routine with that row. A named row: the copy takes the same name (one name in one
    game is one routine; the oldest-first rule puts it on STARLORD, the copy joins by a same pair). A row placed on a
    MoO1 routine: a placement of the copy on that routine (a second copy in another EXE). A held row: the copy is
    held too, joined to it by a same pair. Returns the rows, the placements and the pairs (copy row, other row)."""
    by = {(r["release"], r["exe"], r["address"].upper()): r for r in rows}
    sl_rel = {(r["exe"], r["addr"].upper()): r["routine"] for r in read(LEDGER / "releases.tsv")
              if r["release"] == "IDA55_SL" and r["how"] not in OWN_HOW}
    out, place, held = [], {}, []
    for r in rows:
        m = SL_PAIR.match(r["reason"]) if r["release"] == "IDA55_SL" and r["decision"] == "accept" else None
        if not m:
            out.append(r)
            continue
        o = by.get(("IDA55_SL", m.group(1), m.group(2)))
        if o is not None and o["decision"] == "name":
            out.append({**r, "decision": "name", "name": o["name"]})
        elif o is not None and o["decision"] == "hold":
            out.append({**r, "decision": "hold"})
            held.append((r, o))
        elif (m.group(1), m.group(2)) in sl_rel:
            k = sl_rel[(m.group(1), m.group(2))]
            place[(r["release"], r["exe"], r["address"].upper())] = {
                "release": r["release"], "exe": r["exe"], "address": r["address"], "routine": k, "target": r["name"],
                "decision": "accept", "similarity": "", "note": f"SimTex_Styles sl-18: {r['reason']}"}
            out.append({**r, "decision": "hold", "reason": "placement: " + r["reason"]})
        else:
            log.append(f"sl same pair with no answer row or placement: {r['exe']} {r['address']} {r['reason']}")
            out.append(r)
    return out, place, held


def main() -> int:
    rows, day_of = {}, {}
    # name order is batch order within a set; across sets, READ_LAST holds batches that answer rows a later-sorting
    # set re-held (rel-07 re-held CMK 80143CA0 / 8014E8AC; cmk-11 named them, 2026-12-29)
    paths = sorted(T3.glob("*.SimTex_Styles-names.tsv"))
    paths = [p for p in paths if p.name not in READ_LAST + NOT_READ] + [T3 / n for n in READ_LAST if (T3 / n).is_file()]
    for path in paths:
        for r in read(path):                    # a later batch's answer at the same address replaces the earlier
            rows[(r["release"], r["exe"], r["address"].upper())] = r   # (rel-05's code read of rel-04's holds)
            if path.name in BATCH_DAY:
                day_of[(r["release"], r["exe"], r["address"].upper())] = BATCH_DAY[path.name]
    rows = list(rows.values())
    log = []
    review_tier1 = []
    rows, patch_place, copy_of = patch_rows(rows, log)
    rows, sl_place, sl_pairs = sl_same_pairs(rows, log)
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
        if r["release"] in PATCH_RELEASES:
            return "patch"
        return "port" if r["release"] == "IDA55_CMK" and r["reason"].lower().startswith("port") else "code"

    # named: one routine per (game, name)
    by_name = defaultdict(list)
    for r in rows:
        if r["decision"] == "name" and not LIB_TIER1.match(r["reason"]):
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
                                  "reviewer": "SimTex_Styles",
                                  "date": day_of.get((r["release"], r["exe"], r["address"].upper()))
                                  or (DAY_PATCH if first["release"] in PATCH_RELEASES else DAY)})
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
                          "reason": first["reason"],
                          "date": day_of.get((first["release"], first["exe"], first["address"].upper()))
                          or (DAY_PATCH if first["release"] in PATCH_RELEASES else DAY)})
        if len(kinds) > 1:
            log.append(f"port and code rows under one name: {name} ({', '.join(sorted(kinds))}); kind code")

    # library and holds: a routine with no name; placement holds wait for placements.review.tsv
    place = {(p["release"], p["exe"], p["address"].upper()): p for p in read(PLACEMENTS)}
    for k, p in list(patch_place.items()) + list(sl_place.items()):
        place.setdefault(k, p)
    PLACE = re.compile(r"placement|place as its counterpart|a placement|demo copy of|compare before naming")
    NOT_PLACE = re.compile(r"not a placement|placement only if|placement or a new name is still open")  # as place.py
    for r in sorted(rows, key=rank):
        k3 = (r["release"], r["exe"], r["address"].upper())
        if r["decision"] == "name" and (m := LIB_TIER1.match(r["reason"])):
            k = new_routine(r, "library", "tier-3 review: library")
            if k:
                review_tier1.append({"routine": k, "name": r["name"], "source": m.group(1)})
        elif r["decision"] == "library":
            new_routine(r, "library", "tier-3 review: library")
        elif r["decision"] == "hold":
            p = place.get(k3)
            if p and p["decision"] == "accept":
                continue                            # a releases row on the reference routine (below)
            if p is None and PLACE.search(r["reason"].lower()) and not NOT_PLACE.search(r["reason"]):
                log.append(f"placement hold not yet reviewed: {' '.join(k3)}")
                continue
            new_routine(r, kind_of(r), "tier-3 review: held")

    # Star Lords copies held with the row they copy: joined by a same pair (sl-18)
    for r, o in sl_pairs:
        ka = f"MOO1.{o['exe']}@IDA55_SL.{int(o['address'], 16):06X}"
        kb = f"MOO1.{r['exe']}@IDA55_SL.{int(r['address'], 16):06X}"
        a, b = (ka, kb) if o["exe"] == "STARLORD" else (kb, ka)
        pairs.append({"a": a, "b": b, "kind": "same", "status": "accepted", "source": "tier-3 review",
                      "evidence": f"SimTex_Styles sl-18: {r['reason']}", "reviewer": "SimTex_Styles", "date": DAY_SL18})

    # placements accepted: releases rows on the reference routine
    have = defaultdict(set)                        # release -> routines with a row there
    at_map = set()                                 # (release, EXE, routine, address) the ledger already has
    have_exe = defaultdict(set)                    # (release, EXE) -> routines with a row there
    moves = read(PAIR_MOVES) if PAIR_MOVES.is_file() else []
    fix_moves = patch_fix_moves(rows, place, log)
    gone = {(m["routine"], m["release"], m["exe"], m["addr"]) for m in moves + fix_moves}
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
            if "@" in e:                            # a routine of an earlier patch release (rel-05)
                e, ref_rel = e.split("@")
            code, sim = compare(fn(rel, p["exe"], int(p["address"], 16)), fn(ref_rel, e, int(a, 16)))
            if code == "changed" and (rel in PATCH_RELEASES or "code rewritten" in p.get("note", "")):
                code = "rewritten"                  # the patch's rewrite in place of the 1.31 routine, or a body
                                                    # the review says was removed (demo 085C6F, 2026-12-29)
        copies.append({"routine": rt, "release": rel, "exe": p["exe"],
                       "addr": f"{int(p['address'], 16):0{width(rel)}X}", "how": "review",
                       "code": code or "read", "similarity": sim})

    # a withdrawn release-map row whose function the review placed nowhere else: a routine of its own, no name yet
    placed_at = {(p["release"], p["exe"], p["address"].upper()) for p in acc}
    for m in moves:
        if (m["release"], m["exe"], m["addr"].upper()) not in placed_at:
            new_routine({"release": m["release"], "exe": m["exe"], "address": m["addr"]}, "code",
                        f"pair review: not {m['routine']}; held")

    # a patch's held code copied into a later patch release: a releases row on the earlier release's routine
    made = {(r["release"], r["exe"], r["addr"]): r for r in routines}
    for (rel, exe, a), (srel, sexe, sa) in sorted(copy_of.items()):
        r, src = made.get((rel, exe, a)), made.get((srel, sexe, sa))
        if r is None or src is None:
            continue
        routines.remove(r)
        code, sim = compare(fn(rel, exe, int(a, 16)), fn(srel, sexe, int(sa, 16)))
        copies.append({"routine": src["routine"], "release": rel, "exe": exe, "addr": a, "how": "review",
                       "code": code, "similarity": sim})
        log.append(f"held copy: {rel} {exe} {a} -> {src['routine']}")

    # Civizard's Psy-Q SDK code (run_civizard_psyq_names.py): library routines with the SDK's name at tier 1; a name
    # the database holds twice carries the object's stem, as run_civizard_psyq_apply.py wrote it (its results.tsv)
    # Star Lords' Microsoft C 6.00 run-time (run_starlords_lib_names.py) the same way: a function inside a placed
    # module with no public at its start (action library) is library code with no name; an address where IDA has
    # no function yet (create, inside) waits for the function to be made in the IDB
    tier1 = list(review_tier1)
    # an accepted placement is a releases row on its reference routine, not a library routine of the release (the
    # MoO1 releases' c0.ASM start, placed on STARTX: SimTex_Styles 2026-12-29)
    taken = {(r["release"], r["exe"], r["addr"]) for r in routines} | \
        {(rel, exe, f"{int(a, 16):0{width(rel)}X}") for rel, exe, a in placed_at}
    # the object-suffixed names run_civizard_psyq_apply.py writes (memset_SYS, memclr_INTR): the IDB's name where it
    # is the table's name with its object's stem, so a later apply run's results.tsv (only its own rows) loses none
    suffixed = {r["address"]: r["name"] for r in read(PSYQ_RESULTS) if r["outcome"] == "done"}
    cmk_names = {int(f["start_linear"], 16): f["name"] for f in
                 json.load(open(DASM / "IDA55_CMK" / "WIZARDS.idb.ida55-functions.json", encoding="utf-8"))["functions"]}
    for p in read(PSYQ):
        n = cmk_names.get(int(p["address"], 16), "")
        if n == f"{p['name']}_{p['object'].rsplit('.', 1)[0]}":
            suffixed[p["address"]] = n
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
    moves += fix_moves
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
    release_stub = {}                              # (exe, stub seg:off, target routine) -> release-only stub
    for rel in sorted(STUB_RELEASES, key=RELEASES_IN_ORDER.index):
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
            jumps, slot = {}, {}
            for f in fns:
                b = bytes.fromhex(f.get("bytes_hex", ""))
                ovr = "ovr" + f["segment"][4:]
                if f["segment"].startswith("stub") and len(b) == 5 and b[0] == 0xEA and ovr in base:
                    jumps[int(f["start_linear"], 16)] = base[ovr] + int.from_bytes(b[1:3], "little")
                    slot[int(f["start_linear"], 16)] = f["start_ea"]
            for a, t in sorted(jumps.items()):            # placed stubs that jump elsewhere than their target
                k = here.get(a)
                if k not in stub_target:
                    continue
                if where.get(stub_target[k]) not in (None, t):
                    note = f"stub jumps to {t:06X}, not to {stub_target[k]} at {where[stub_target[k]]:06X}"
                elif here.get(t) not in (None, stub_target[k]):
                    # the target has no row here, and the jump reaches another routine (a patch's stub slot
                    # pointed at its own code)
                    note = f"stub jumps to {t:06X}, {here[t]}, not to {stub_target[k]}"
                else:
                    continue
                moves.append({"routine": k, "release": rel, "exe": exe, "addr": f"{a:06X}", "note": note})
                del here[a]
                where.pop(k, None)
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
                # a release-only stub an earlier release has, on the same slot to the same routine: a row on it
                s = release_stub.get((exe, slot[a], here[t]))
                if s and s not in in_release:
                    copies.append({"routine": s, "release": rel, "exe": exe, "addr": f"{a:06X}",
                                   "how": "stub-jump", "code": "same", "similarity": ""})
                    here[a] = s
                    in_release.add(s)
                    n_stub["release-only stub of an earlier release"] += 1
                    continue
                k = new_routine({"release": rel, "exe": exe, "address": f"{a:06X}"}, "stub", f"stub of {here[t]}")
                if k:
                    release_stub[(exe, slot[a], here[t])] = k
                    here[a] = k
                    in_release.add(k)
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
