"""Check the name ledger (C:\\STU\\devel\\STU-Extras\\SimTex_Styles\\ledger\\, README.md "Ledger check").

    C:/Python314/python.exe -B function_mesh/ledger_check.py [--ledger DIR] [--list N]

Errors (exit 1): format (header, column count, sort order, duplicate key), rows naming an unknown or withdrawn
routine, bad pairs (order, kind, status, reviewer), a group with two routines in one EXE, two names of one tier in a
group, a tier 3 row without a reason, one rendered name on two routines of one EXE, a kind other than code / port /
patch / library / stub (port only on Civizard's release-only routines, patch only on release-only routines of the
community patches 1.40n-1.60), a release-only routine (<GAME>.<EXE>@<release>.<addr>)
with no reference row in its release.
Warnings: a tier 3 row in a group that has a tier 1-2 name, a proposed pair older than 30 days, a MoM routine with no
remom_id, one rendered name on two routines that one release IDB holds.
Also prints the resolved-name counts: routines named by tier, and routines with no ledger name (SimTex_Styles' work
list).
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from function_mesh.ledger_build import (LEDGER, NAME_COLS, PAIR_COLS, RELEASE_COLS, ROUTINE_COLS,  # noqa: E402
                                        library_static_sources, order, render_name)

KINDS = ("same", "descendant", "analogue")
STATUSES = ("proposed", "accepted", "rejected")
REVIEWERS = ("Jim", "SimTex_Styles", "rule")


def read(path: Path, cols: List[str], errors: List[str]) -> List[Dict[str, str]]:
    """Rows of a ledger file, checking the header and the column count."""
    if not path.is_file():
        errors.append(f"{path.name}: missing")
        return []
    text = path.read_bytes().decode("utf-8")
    if text.startswith("\ufeff"):
        errors.append(f"{path.name}: has a BOM")
        text = text[1:]
    lines = text.replace("\r\n", "\n").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines or lines[0].split("\t") != cols:
        errors.append(f"{path.name}: header is not {cols}")
        return []
    rows = []
    for n, line in enumerate(lines[1:], 2):
        f = line.split("\t")
        if len(f) != len(cols):
            errors.append(f"{path.name}:{n}: {len(f)} columns, not {len(cols)}")
            continue
        rows.append(dict(zip(cols, f)))
    return rows


def check_sorted(name: str, rows, keyf, errors: List[str]) -> None:
    """Sorted by key, no duplicate key."""
    prev = None
    for n, r in enumerate(rows, 2):
        k = keyf(r)
        if prev is not None and k == prev:
            errors.append(f"{name}:{n}: duplicate key")
        elif prev is not None and k < prev:
            errors.append(f"{name}:{n}: not sorted")
        prev = k


class Groups:
    """Union-find over routine keys."""

    def __init__(self):
        self.up: Dict[str, str] = {}

    def find(self, x: str) -> str:
        """Root of x."""
        self.up.setdefault(x, x)
        while self.up[x] != x:
            self.up[x] = self.up[self.up[x]]
            x = self.up[x]
        return x

    def join(self, a: str, b: str) -> None:
        """One group."""
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.up[max(ra, rb, key=order)] = min(ra, rb, key=order)


def resolve(routines, pairs, names) -> Tuple[Groups, Dict[str, List[str]], Dict[str, Dict]]:
    """Groups, members by group, and each group's winning name row."""
    G = Groups()
    for r in routines:
        G.find(r["routine"])
    for p in pairs:
        if p["status"] == "accepted" and p["kind"] in ("same", "descendant"):
            G.join(p["a"], p["b"])
    members = defaultdict(list)
    for r in routines:
        members[G.find(r["routine"])].append(r["routine"])
    best: Dict[str, Dict] = {}
    for n in names:
        g = G.find(n["routine"])
        if g not in best or n["tier"] < best[g]["tier"]:
            best[g] = n
    return G, members, best


def main(argv=None) -> int:
    """Run every check; exit 1 on an error."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ledger", type=Path, default=LEDGER)
    ap.add_argument("--list", type=int, default=12, help="examples per message kind")
    args = ap.parse_args(argv)
    E: List[str] = []
    W: List[str] = []
    routines = read(args.ledger / "routines.tsv", ROUTINE_COLS, E)
    releases = read(args.ledger / "releases.tsv", RELEASE_COLS, E)
    pairs = read(args.ledger / "pairs.tsv", PAIR_COLS, E)
    names = read(args.ledger / "names.tsv", NAME_COLS, E)
    check_sorted("routines.tsv", routines, lambda r: order(r["routine"]), E)
    check_sorted("releases.tsv", releases, lambda r: (order(r["routine"]), r["release"]), E)
    check_sorted("pairs.tsv", pairs, lambda r: (order(r["a"]), order(r["b"])), E)
    check_sorted("names.tsv", names, lambda r: order(r["routine"]), E)

    by_key = {r["routine"]: r for r in routines}
    active = {k for k, r in by_key.items() if r["status"] == "active"}
    rel_of = defaultdict(list)
    for r in releases:
        rel_of[r["routine"]].append(r)

    def known(where, k):
        if k not in by_key:
            E.append(f"{where}: unknown routine {k}")
        elif k not in active:
            E.append(f"{where}: withdrawn routine {k}")

    for r in routines:
        if r["kind"] not in ("code", "port", "patch", "library", "stub"):
            E.append(f"routines.tsv: kind {r['kind']!r}: {r['routine']}")
        elif r["kind"] == "port" and "@IDA55_CMK." not in r["routine"]:
            E.append(f"routines.tsv: kind port outside Civizard's release-only routines: {r['routine']}")
        elif r["kind"] == "patch" and not re.search(r"@IDA55_MOM1(40n|5|6)", r["routine"]):
            E.append(f"routines.tsv: kind patch outside the community patches' release-only routines: {r['routine']}")
        if "@" in r["routine"] and not any(x["routine"] == r["routine"] and x["how"] == "reference"
                                           for x in rel_of.get(r["routine"], [])):
            E.append(f"routines.tsv: release-only routine with no reference row in its release: {r['routine']}")
    for r in releases:
        known("releases.tsv", r["routine"])
    for p in pairs:
        known("pairs.tsv", p["a"])
        known("pairs.tsv", p["b"])
        if p["a"] in by_key and p["b"] in by_key and not order(p["a"]) < order(p["b"]):
            E.append(f"pairs.tsv: a not earlier than b: {p['a']} {p['b']}")
        if p["kind"] not in KINDS or p["status"] not in STATUSES:
            E.append(f"pairs.tsv: kind/status {p['kind']}/{p['status']}: {p['a']} {p['b']}")
        if p["status"] == "proposed" and p["reviewer"]:
            E.append(f"pairs.tsv: proposed with a reviewer: {p['a']} {p['b']}")
        if p["status"] != "proposed" and p["reviewer"] not in REVIEWERS:
            E.append(f"pairs.tsv: reviewer {p['reviewer']!r}: {p['a']} {p['b']}")
        if p["status"] == "proposed" and p["date"] and \
                date.fromisoformat(p["date"]) < date.today() - timedelta(days=30):
            W.append(f"proposed for over 30 days: {p['a']} {p['b']} ({p['date']})")
    for n in names:
        known("names.tsv", n["routine"])
        if n["tier"] not in ("1", "2", "3"):
            E.append(f"names.tsv: tier {n['tier']!r}: {n['routine']}")
        if n["tier"] == "3" and not n["reason"].strip():
            E.append(f"names.tsv: tier 3 without a reason: {n['routine']} {n['name']}")
        if n["tier"] == "2" and not n["routine"].startswith("MOO2."):
            E.append(f"names.tsv: tier 2 row on a non-MoO2 routine: {n['routine']}")

    G, members, best = resolve(routines, pairs, names)
    for g, ms in members.items():
        exes = Counter(by_key[m]["exe"] for m in ms)
        two = [e for e, c in exes.items() if c > 1]
        if two:
            E.append(f"group with two routines in one EXE ({', '.join(two)}): " + " ".join(sorted(ms, key=order)))
    tiers = defaultdict(lambda: defaultdict(list))
    for n in names:
        tiers[G.find(n["routine"])][n["tier"]].append(n)
    for g, t in tiers.items():
        for tier, rows in t.items():
            if len({r["name"] for r in rows}) > 1 or (tier == "3" and len(rows) > 1):
                E.append(f"group with {len(rows)} tier {tier} names: " +
                         ", ".join(f"{r['routine']} {r['name']}" for r in rows))
        if "3" in t and ("1" in t or "2" in t):
            hi = (t.get("1") or t.get("2"))[0]
            for r in t["3"]:
                W.append(f"tier 3 row in a group named at tier {hi['tier']}: {r['routine']} {r['name']} "
                         f"(group name {hi['name']}, {hi['routine']})")

    # rendered names, per EXE: <name>, <name>__<stem> for a MoO2 static (a C name several MoO2 modules define),
    # <name>__<module> for a library static several library modules define (render_name)
    moo2_count = Counter(n["name"] for n in names if n["tier"] in ("1", "2") and n["routine"].startswith("MOO2."))
    lib_sources = library_static_sources(names)
    # a release-only routine's EXE is its key's (WIZARDS@IDA55_CMK): it shares no IDB with the reference WIZARDS
    rendered = defaultdict(list)
    for r in routines:
        if r["game"] == "MOO2" or r["status"] != "active":
            continue
        n = best.get(G.find(r["routine"]))
        if not n:
            continue
        rendered[(r["routine"].split(".")[1], render_name(n, by_key, moo2_count, lib_sources))].append(r["routine"])
    for (exe, name), ks in rendered.items():
        if len(ks) > 1:
            E.append(f"one name on {len(ks)} routines of {exe}: {name}: " + " ".join(ks))
    # and per release IDB: the reference routines and the release-only ones the release holds (a warning: the apply
    # step leaves both functions unrenamed)
    in_idb = defaultdict(set)
    for r in releases:
        k = r["routine"]
        if k not in by_key or by_key[k]["game"] == "MOO2" or by_key[k]["status"] != "active":
            continue
        n = best.get(G.find(k))
        if n:
            # the demo holds both 1.31 programs' code: the apply step writes the MAGIC copy of a WIZARDS name with
            # a 2 (ledger_drift Ctx.demo_rendered, Toggle_Pages_Effect2)
            two = "2" if r["release"] == "IDA55_MOMDEM" and k.split(".")[1] == "MAGIC" else ""
            in_idb[(r["release"], r["exe"], render_name(n, by_key, moo2_count, lib_sources), two)].add(k)
    for (rel, exe, name, two), ks in list(in_idb.items()):
        if two and (rel, exe, name, "") in in_idb:
            in_idb.pop((rel, exe, name, two))
    in_idb = {(rel, exe, name): ks for (rel, exe, name, _two), ks in in_idb.items()}
    for (rel, exe, name), ks in in_idb.items():
        if len(ks) > 1:
            W.append(f"one name on {len(ks)} routines of {rel} {exe}: {name}: " + " ".join(sorted(ks, key=order)))
    # ReMoM compiles one C function per group: a MoM routine is reachable if any MoM routine of its group has an id
    has_id = {G.find(r["routine"]) for r in routines if r["game"] == "MOM" and r["remom_id"]}
    for r in routines:
        if r["game"] == "MOM" and r["kind"] == "code" and "@" not in r["routine"] and \
                G.find(r["routine"]) not in has_id:
            W.append(f"MoM routine with no remom_id in its group: {r['routine']}")

    # summary
    # "no name" counts SimTex code only; unnamed library code and the overlay stubs (named after their target by the
    # apply step) are counted apart
    # release-only routines are counted per release (STARLORD@IDA55_SL), port code with SimTex's
    named = Counter()
    unnamed = Counter()
    for r in routines:
        where = r["routine"].split(".")[1]
        n = best.get(G.find(r["routine"]))
        if r["kind"] == "stub":
            named[(where, "stub")] += 1
        elif n:
            named[(where, n["tier"])] += 1
        else:
            unnamed[(where, "code" if r["kind"] in ("port", "patch") else r["kind"])] += 1
    rel_exes = sorted({r["routine"].split(".")[1] for r in routines if "@" in r["routine"]},
                      key=lambda e: next(order(r["routine"]) for r in routines if r["routine"].split(".")[1] == e))
    for exe in ["ORION", "STARMAP", "WIZARDS", "MAGIC", "ORION2"] + rel_exes:
        tot = sum(1 for r in routines if r["routine"].split(".")[1] == exe)
        print(f"{exe:8s} {tot:5d} routines: tier 1 {named[(exe, '1')]:5d}  tier 2 {named[(exe, '2')]:5d}  "
              f"tier 3 {named[(exe, '3')]:5d}  no name {unnamed[(exe, 'code')]:5d}  "
              f"library no name {unnamed[(exe, 'library')]:4d}  stubs {named[(exe, 'stub')]:5d}")

    def show(label, msgs):
        kinds = Counter(m.split(":")[0] for m in msgs)
        print(f"{label}: {len(msgs)}")
        for k, c in kinds.most_common():
            print(f"  {c:5d}  {k}")
            for m in [m for m in msgs if m.split(':')[0] == k][:args.list]:
                print(f"         {m}")

    show("ERRORS", E)
    show("WARNINGS", W)
    return 1 if E else 0


if __name__ == "__main__":
    raise SystemExit(main())
