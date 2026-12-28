"""Drift check: a target's names against the resolved ledger names (SimTex_Styles\\ledger\\README.md "Apply step
and drift check"). Writes nothing in the target.

    C:/Python314/python.exe -B function_mesh/ledger_drift.py [--ledger DIR] [--out DIR] [--list N]

Targets so far:
  moo1_130  C:\\STU\\devel\\moo1_130\\re\\function_index.tsv (one row per ledger routine the source defines: routine,
            tag, name, basis, file, line, mom_tags) and re\\name_map.tsv (its renames); format in its
            docs\\LEDGER_SYNC.txt.
  mom_idb   the named MoM 1.31 IDBs (C:\\STU_DASM\\IDA55_MOM131\\{WIZARDS,MAGIC}.idb), through their function dumps
            in\\{WIZARDS,MAGIC}.idb.ida55-functions.json (the dump's work-copy stamp is printed: a dump older than the
            IDB's last rename misses it). Keyed by address: MOM.<EXE>.<linear>.
  mom_releases  every MoM release IDB on J: (J:\\STU_DASM\\<release>\\<EXE>.idb.ida55-functions.json, official 1.31
            and the demo included), placed through releases.tsv (release, exe, addr).
  moo1_idb  the named MoO1 1.3 IDBs (C:\\STU_DASM\\IDA55_MOO1130\\{orion,starmap}.idb), through their function dumps
            in\\moo1\\{orion,starmap}.idb.ida55-functions.json. Their segments start at paragraph 0: an address moves up
            by 10000h to the ledger's key MOO1.<EXE>.<linear>.
  moo1_releases  every MoO1 release IDB on J: (official 1.3, 1.2, the 1993 builds), through releases.tsv.
  remom     ReMoM's C functions with a procedure id (out\\function-mesh\\mesh\\remom_functions.current.tsv, written by
            the mesh run from ReMoM's id comments), placed by routines.remom_id. Expected names in ReMoM's rendering
            (README "ReMoM's C: one namespace"): a MAGIC-only group whose name a WIZARDS group also uses gets _MGC.

Names are rendered per target as the apply step would write them: <name>, or <name>__<module stem> for a MoO2 static,
then the target's form where it can't hold the name (TARGET_FORMS: ReMoM ST_PSTR, the IDBs' _sub_ptr).
No target has had names applied yet, so a difference is "drift"; "stale" (the ledger moved after an apply) needs the
apply step's record of what it wrote.

Per target it reports:
  unknown     a target routine key the ledger doesn't have (an address frame or export mismatch)
  drift       the ledger names the routine's group, the target uses another name
  stale       the target says it carries the ledger name (basis 1/2/3), but the ledger now has another or none
  conflict    one target function holds ledger routines with different names (a release that merged code)
  missing     a ledger routine of the named 1.31 IDBs with no function there
  unplaced    a release IDB function the ledger doesn't place in that release (new or rewritten code)
  tags        the target's MoM tags against the remom_ids of the MoM routines in the routine's ledger group
  renames     a name_map row whose new name isn't the target's name now (a later rename not logged)
  local       the target's own names for groups with no ledger name: SimTex_Styles' proposals, never applied
  noname      neither the ledger nor the target names it (an IDA auto name)
Output: --out/<target>.drift.tsv (one row per finding) and the counts on stdout. Exit 1 on unknown, drift or stale.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from function_mesh.ledger_build import (LEDGER, NAME_COLS, PAIR_COLS, ROUTINE_COLS,  # noqa: E402
                                        library_static_sources, norm_remom_id, order, render_name)
from function_mesh.ledger_check import read, resolve  # noqa: E402

MOO1_130 = Path("C:/STU/devel/moo1_130")
MOM_IDB_DUMPS = {"WIZARDS": ROOT / "in" / "WIZARDS.idb.ida55-functions.json",
                 "MAGIC": ROOT / "in" / "MAGIC.idb.ida55-functions.json"}
MOO1_IDB_DUMPS = {"ORION": ROOT / "in" / "moo1" / "orion.idb.ida55-functions.json",
                  "STARMAP": ROOT / "in" / "moo1" / "starmap.idb.ida55-functions.json"}
STU_DASM_J = Path("J:/STU_DASM")
REMOM_FUNCTIONS = ROOT / "out" / "function-mesh" / "mesh" / "remom_functions.current.tsv"
AUTO_NAME = re.compile(r"^(sub|nullsub|j_sub|unknown_libname|loc)_[0-9A-Fa-f_]*$")
OUT = ROOT / "out" / "ledger-drift"
# README "Apply step and drift check": where a target can't hold the ledger name, the form written there instead
TARGET_FORMS = {"remom": {"PSTR": "ST_PSTR"},          # a winnt.h typedef
                "idb": {"sub_ptr": "_sub_ptr"}}         # IDA refuses the sub_ dummy prefix
REMOM_ONE_NAME = {"main": "MOM_main"}   # one C function for both programs; ReMoM's platform main holds "main" (Jim, 2026-12-23)
DEMO = "IDA55_MOMDEM"     # and the demo's MAGIC: a name both programs' copies take gets 2 on the MAGIC one (demo_rendered)
COLS = ["routine", "finding", "target_name", "ledger_name", "ledger_tier", "detail", "where"]


def read_tsv(path: Path) -> List[Dict[str, str]]:
    """Rows of a TSV with one header line."""
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def moo1_130(ctx: "Ctx") -> List[Dict[str, str]]:
    """moo1_130's function index and rename log against the ledger."""
    G, members, best, by_key = ctx.G, ctx.members, ctx.best, ctx.by_key
    index = read_tsv(MOO1_130 / "re" / "function_index.tsv")
    out = []
    now = {}
    for r in index:
        k = r["routine"]
        where = f"{r['file']}:{r['line']}"
        now[k] = r["name"]
        row = {"routine": k, "target_name": r["name"], "ledger_name": "", "ledger_tier": "", "detail": "",
               "where": where}
        if k not in by_key:
            out.append({**row, "finding": "unknown"})
            continue
        g = G.find(k)
        win = best.get(g)
        if win:
            row.update(ledger_name=win["name"], ledger_tier=win["tier"])
        if win and win["name"] != r["name"]:
            out.append({**row, "finding": "drift" if r["basis"] == "local" else "stale",
                        "detail": f"target basis {r['basis']}"})
        elif not win and r["basis"] != "local":
            out.append({**row, "finding": "stale", "detail": f"target basis {r['basis']}; the ledger has no name"})
        elif not win:
            out.append({**row, "finding": "local"})
        # MoM tags: only where the ledger's MoM members carry remom_ids
        words = r["mom_tags"].split()
        theirs = {f"{words[i]} {words[i + 1]}" for i in range(0, len(words) - 1, 2)}
        mom = [m for m in members[g] if by_key[m]["game"] == "MOM"]
        ours = {by_key[m]["remom_id"] for m in mom if by_key[m]["remom_id"]}
        if theirs and not mom:
            out.append({**row, "finding": "tags", "detail": f"target {sorted(theirs)}; no MoM routine in the group"})
        elif mom and not theirs:
            out.append({**row, "finding": "tags", "detail": f"target none; {len(mom)} MoM routine(s) in the group "
                                                            f"{sorted(ours)}"})
        elif mom and (ours - theirs or len(theirs) != len(mom)):
            out.append({**row, "finding": "tags", "detail": f"target {sorted(theirs)}; group {len(mom)} MoM "
                                                            f"routine(s), remom_ids {sorted(ours)}"})
    last = {}
    for r in read_tsv(MOO1_130 / "re" / "name_map.tsv"):
        if r["kind"] == "function":
            last[r["routine"]] = r
    for k, r in last.items():
        if k in now and now[k] != r["new_name"]:
            out.append({"routine": k, "finding": "renames", "target_name": now[k], "ledger_name": "",
                        "ledger_tier": "", "where": f"name_map {r['commit']}",
                        "detail": f"name_map's last rename gives {r['new_name']}"})
    return out


class Ctx:
    """The resolved ledger and the names each routine renders to."""

    def __init__(self, routines, pairs, names):
        self.G, self.members, self.best = resolve(routines, pairs, names)
        self.by_key = {r["routine"]: r for r in routines}
        self.by_remom = defaultdict(list)
        for r in routines:
            if r["remom_id"]:
                self.by_remom[norm_remom_id(r["remom_id"])].append(r["routine"])
        self.moo2_count = Counter(n["name"] for n in names
                                  if n["tier"] in ("1", "2") and n["routine"].startswith("MOO2."))
        self.lib_sources = library_static_sources(names)
        self.wzd_names = {self.rendered(r["routine"])[0] for r in routines if r["exe"] == "WIZARDS"} - {""}

    def rendered(self, k: str) -> tuple:
        """(name, tier) the apply step writes on routine k; ("", "") with no ledger name. An overlay stub takes
        j_<its target's name>."""
        r = self.by_key.get(k, {})
        if r.get("kind") == "stub":
            t = r.get("note", "")[len("stub of "):] if r.get("note", "").startswith("stub of ") else ""
            name, tier = self.rendered(t) if t in self.by_key else ("", "")
            return ("j_" + name, tier) if name else ("", "")
        n = self.best.get(self.G.find(k))
        if not n:
            return "", ""
        return render_name(n, self.by_key, self.moo2_count, self.lib_sources), n["tier"]

    def remom_rendered(self, k: str) -> tuple:
        """ReMoM's form (README "ReMoM's C: one namespace"): main is MOM_main for both programs; a MAGIC routine
        named like a WIZARDS one gets _MGC when it is a C function of its own: in a group without WIZARDS, or in a
        group whose WIZARDS routine ReMoM defines separately (their remom_ids are at different definitions; one
        definition can carry both tags); then the ReMoM target forms (ST_PSTR)."""
        name, tier = self.rendered(k)
        if name in REMOM_ONE_NAME:
            return REMOM_ONE_NAME[name], tier
        r = self.by_key[k]
        if name and r["exe"] == "MAGIC" and name in self.wzd_names:
            wzd = [m for m in self.members[self.G.find(k)] if self.by_key[m]["exe"] == "WIZARDS"]
            here = self.remom_defs().get(norm_remom_id(r["remom_id"]))
            if not wzd or (here and all(self.remom_defs().get(norm_remom_id(self.by_key[m]["remom_id"]),
                                                               here) != here for m in wzd)):
                name += "_MGC"
        return TARGET_FORMS["remom"].get(name, name), tier

    def remom_defs(self) -> Dict[str, tuple]:
        """remom_id -> (file, line) of the ReMoM definition carrying it (read once)."""
        if not hasattr(self, "_remom_defs"):
            self._remom_defs = ({norm_remom_id(r["id"]): (r["file"], r["line"]) for r in read_tsv(REMOM_FUNCTIONS)
                                 if r["function"]} if REMOM_FUNCTIONS.is_file() else {})
        return self._remom_defs

    def idb_rendered(self, k: str) -> tuple:
        """An IDB's form: the rendered name, then the IDB target forms (_sub_ptr)."""
        name, tier = self.rendered(k)
        return TARGET_FORMS["idb"].get(name, name), tier

    def demo_rendered(self, placed: List[str]):
        """The MoM demo's form (one EXE with both programs' code): a name that a WIZARDS routine placed in the demo
        also renders to takes a 2 on the MAGIC copy (Toggle_Pages_Effect2); a stub follows its target."""
        wzd = {self.idb_rendered(k)[0] for k in placed if self.by_key[k]["exe"] == "WIZARDS"} - {""}

        def render(k: str) -> tuple:
            r = self.by_key[k]
            t = r["note"][len("stub of "):] if r["kind"] == "stub" and r["note"].startswith("stub of ") else ""
            base = t if t in self.by_key else k
            name, tier = self.idb_rendered(base)
            if name and self.by_key[base]["exe"] == "MAGIC" and name in wzd:
                name += "2"
            return ("j_" + name if name and base != k else name), tier
        return render


def shared_stub_render(ctx: Ctx, funcs: List[Dict], keys_of, render=None):
    """One IDB's render with the stubs that share a target told apart: where two or more of its overlay stubs jump to
    one routine, each takes its slot offset in its stub segment as a suffix and none keeps the plain j_<name>
    (j_Skip_Move_Path_Call_002A; SimTex_Styles 2026-12-28)."""
    render = render or ctx.idb_rendered
    named = {}
    for f in funcs:
        keys = keys_of(f)
        if len(keys) == 1 and ctx.by_key.get(keys[0], {}).get("kind") == "stub":
            name, _tier = render(keys[0])
            if name:
                named[keys[0]] = (name, f["start_ea"].split(":")[1].upper().zfill(4))
    count = Counter(n for n, _o in named.values())
    shared = {k: f"{n}_{o}" for k, (n, o) in named.items() if count[n] > 1}
    if not shared:
        return render

    def out(k: str) -> tuple:
        name, tier = render(k)
        return (shared[k], tier) if k in shared else (name, tier)
    return out


def compare(ctx: Ctx, keys: List[str], have: str, where: str, render=None) -> Dict[str, str]:
    """One target name against the ledger routines it stands for; None when they agree."""
    render = render or ctx.rendered
    want = {}
    for k in keys:
        name, tier = render(k)
        if name:
            want[name] = tier
    row = {"routine": " ".join(keys), "target_name": have, "ledger_name": " / ".join(sorted(want)),
           "ledger_tier": "/".join(sorted(set(want.values()))), "detail": "", "where": where}
    auto = bool(AUTO_NAME.match(have))
    if not want:
        return {**row, "finding": "noname" if auto else "local"}
    if have in want:
        return None
    if len(want) > 1:
        return {**row, "finding": "conflict"}
    (only,) = want
    detail = "IDA auto name" if auto else "the public symbol of the C name" if have == "_" + only else ""
    return {**row, "finding": "drift", "detail": detail}


def load_dump(path: Path) -> tuple:
    """(functions, stamp) of an IDA 5.5 function dump; the stamp is the work copy's name (EXE-yyyymmddhhmmss)."""
    with path.open(encoding="utf-8") as fh:
        d = json.load(fh)
    stamp = Path(d["meta"].get("work_idb_path", "").replace("\\", "/")).parent.name
    return d["functions"], stamp


def named_idbs(ctx: Ctx, label: str, game: str, dumps: Dict[str, Path], base: int, ref: str) -> List[Dict[str, str]]:
    """Named IDBs (their function dumps) against the ledger, by address: <game>.<EXE>.<linear + base>."""
    out = []
    for exe, path in dumps.items():
        funcs, stamp = load_dump(path)
        print(f"  {label} {exe}: {len(funcs)} functions, dump {stamp}")
        seen = set()
        for f in funcs:
            k = f"{game}.{exe}.{int(f['start_linear'], 16) + base:06X}"
            where = f"{path.name.split('.')[0]}.idb {f['start_ea']}"
            if k not in ctx.by_key:
                out.append({"routine": k, "finding": "unknown", "target_name": f["name"], "ledger_name": "",
                            "ledger_tier": "", "detail": f"no such function in the reference IDB ({ref})",
                            "where": where})
                continue
            seen.add(k)
            row = compare(ctx, [k], f["name"], where, ctx.idb_rendered)
            if row:
                out.append(row)
        for r in ctx.by_key.values():
            if r["game"] == game and r["exe"] == exe and r["status"] == "active" and r["routine"] not in seen \
                    and "@" not in r["routine"]:            # a release-only routine is not in the reference IDB
                name, tier = ctx.rendered(r["routine"])
                out.append({"routine": r["routine"], "finding": "missing", "target_name": "", "ledger_name": name,
                            "ledger_tier": tier, "detail": f"kind {r['kind']}", "where": f"{exe}.idb"})
    return out


def mom_idb(ctx: Ctx) -> List[Dict[str, str]]:
    """The named MoM 1.31 IDBs against the ledger."""
    return named_idbs(ctx, "mom_idb", "MOM", MOM_IDB_DUMPS, 0, "official 1.31")


def moo1_idb(ctx: Ctx) -> List[Dict[str, str]]:
    """The named MoO1 1.3 IDBs against the ledger. Their segments start at paragraph 0, the ledger's at 1000h, so
    every address moves up by 10000h."""
    return named_idbs(ctx, "moo1_idb", "MOO1", MOO1_IDB_DUMPS, 0x10000, "official 1.3")


def release_idbs(ctx: Ctx, label: str, prefix: str, more=()) -> List[Dict[str, str]]:
    """Every release IDB on J: whose folder starts with prefix, against the ledger, through releases.tsv; more:
    (release, exe) databases to list even with nothing placed yet."""
    placed = defaultdict(list)
    for r in read_tsv(ctx.ledger / "releases.tsv"):
        if r["release"].startswith(prefix):
            placed[(r["release"], r["exe"], int(r["addr"], 16))].append(r["routine"])
    out = []
    for release, exe in sorted({(rel, exe) for rel, exe, _ in placed} | set(more)):
        path = STU_DASM_J / release / f"{exe}.idb.ida55-functions.json"
        if not path.is_file():
            out.append({"routine": "", "finding": "unknown", "target_name": "", "ledger_name": "", "ledger_tier": "",
                        "detail": "no function dump", "where": str(path)})
            continue
        funcs, stamp = load_dump(path)
        print(f"  {label} {release} {exe}: {len(funcs)} functions, dump {stamp}")
        render = (ctx.demo_rendered([k for (rel, x, _a), ks in placed.items() if rel == release for k in ks])
                  if release == DEMO else ctx.idb_rendered)
        render = shared_stub_render(ctx, funcs, lambda f, rel=release, x=exe: placed.get(
            (rel, x, int(f["start_linear"], 16)), []), render)
        for f in funcs:
            keys = placed.get((release, exe, int(f["start_linear"], 16)))
            where = f"{release}\\{exe}.idb {f['start_ea']}"
            if not keys:
                out.append({"routine": "", "finding": "unplaced", "target_name": f["name"], "ledger_name": "",
                            "ledger_tier": "", "detail": "", "where": where})
                continue
            row = compare(ctx, keys, f["name"], where, render)
            if row:
                out.append(row)
    return out


def mom_releases(ctx: Ctx) -> List[Dict[str, str]]:
    """Every MoM release IDB on J: (official 1.31 and the demo included)."""
    return release_idbs(ctx, "mom_releases", "IDA55_MOM")


def moo1_releases(ctx: Ctx) -> List[Dict[str, str]]:
    """Every MoO1 release IDB on J: (official 1.3, 1.2 and the 1993 builds)."""
    return release_idbs(ctx, "moo1_releases", "IDA55_MOO1")


def remom(ctx: Ctx) -> List[Dict[str, str]]:
    """ReMoM's C functions with a procedure id against the ledger, by remom_id."""
    out = []
    for r in read_tsv(REMOM_FUNCTIONS):
        if not r["function"]:
            continue
        rid = norm_remom_id(r["id"])
        keys = ctx.by_remom.get(rid, [])
        where = f"{r['file']}:{r['line']} {rid}"
        if not keys:
            out.append({"routine": "", "finding": "unknown", "target_name": r["function"], "ledger_name": "",
                        "ledger_tier": "", "detail": "remom_id not in routines.tsv", "where": where})
            continue
        row = compare(ctx, keys, r["function"], where, ctx.remom_rendered)
        if row:
            out.append(row)
    return out


def cmk_release(ctx: Ctx) -> List[Dict[str, str]]:
    """Civizard (IDA55_CMK, the PlayStation port): its WIZARDS.idb and the code overlays' IDBs
    (run_civizard_overlays.py), through releases.tsv."""
    from run_epilogue_end_fix import CMK_OVERLAYS
    return release_idbs(ctx, "cmk_release", "IDA55_CMK", [("IDA55_CMK", s) for s in CMK_OVERLAYS])


def sl_release(ctx: Ctx) -> List[Dict[str, str]]:
    """Star Lords (IDA55_SL): its STARLORD / VORTEX databases, through releases.tsv."""
    return release_idbs(ctx, "sl_release", "IDA55_SL")


TARGETS = {"moo1_130": moo1_130, "mom_idb": mom_idb, "mom_releases": mom_releases, "moo1_idb": moo1_idb,
           "moo1_releases": moo1_releases, "cmk_release": cmk_release, "sl_release": sl_release, "remom": remom}


def main(argv=None) -> int:
    """Check every target; exit 1 on unknown, drift or stale."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ledger", type=Path, default=LEDGER)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--list", type=int, default=8, help="examples per finding")
    ap.add_argument("--target", action="append", choices=sorted(TARGETS), help="only these targets (repeatable)")
    args = ap.parse_args(argv)
    E: List[str] = []
    routines = read(args.ledger / "routines.tsv", ROUTINE_COLS, E)
    pairs = read(args.ledger / "pairs.tsv", PAIR_COLS, E)
    names = read(args.ledger / "names.tsv", NAME_COLS, E)
    if E:
        print("\n".join(E))
        return 1
    ctx = Ctx(routines, pairs, names)
    ctx.ledger = args.ledger
    args.out.mkdir(parents=True, exist_ok=True)
    bad = 0
    for name, fn in TARGETS.items():
        if args.target and name not in args.target:
            continue
        rows = sorted(fn(ctx), key=lambda r: (r["finding"], order(r["routine"].split()[0]) if r["routine"]
                                              else (9, 9, 0), r["where"]))
        path = args.out / f"{name}.drift.tsv"
        with path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, COLS, delimiter="\t", lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        counts = Counter(r["finding"] for r in rows)
        print(f"{name}: {dict(sorted(counts.items()))} -> {path}")
        shown = defaultdict(int)
        for r in rows:
            if r["finding"] in ("local", "noname") or shown[r["finding"]] >= args.list:
                continue
            shown[r["finding"]] += 1
            print(f"  {r['finding']:8} {r['routine']}  {r['target_name']} / {r['ledger_name']}  {r['detail']}  "
                  f"{r['where']}")
        bad += sum(counts[f] for f in ("unknown", "drift", "stale"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
