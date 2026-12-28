"""The ledger's apply step for the IDBs (SimTex_Styles/ledger/README.md "Apply step and drift check"): write each
function's resolved ledger name into the named MoM 1.31 and MoO1 1.3 IDBs (C:), every MoM and MoO1 release IDB on J:,
and ORION2 (1.31 on C:, every release on J:), on work copies only. ORION2 takes the Watcom symbol (moo2_plan).

The renames are the drift check's (function_mesh/ledger_drift.py) "drift" findings, computed the same way: named IDBs
by address (MoO1's paragraph-0 addresses moved up by 10000h), release IDBs through releases.tsv. Left as they are:
  - a function the ledger gives two names (conflict), or no name (local, noname);
  - a library function named with the C name's public symbol (_AIL_beat_count for AIL_beat_count): that is the
    linker's name, and the IDB keeps it;
  - a rename whose new name another function of the same IDB keeps (reported).

The IDC renames in two passes (every function to a temporary name, then to its new name), so chains need no order;
a third pass names each overlay stub that IDA renamed along with its target (j_zz_ledger_apply_<ea>, which earlier
runs left in the release IDBs) after the target's new name, and a database with such stubs is run even with no
renames.
It checks each function's start first; a current name other than the dump's is reported and renamed all the same
(the IDB was renamed after its dump). IDA keeps no name with a dummy prefix (sub_ptr shows as sub_30AF8). The copy is made, renamed and
saved by function_mesh/p6_apply.run_step; a dump of it is checked (every planned function carries its new name) and
written as the database's new function dump beside the result. swap_end_fix_idbs.py --suffix -pre-names swaps them
in; the names written are logged to out/ledger-apply/<code>.applied.tsv.

  C:/Python314/python.exe -B run_ledger_apply_idb.py [--binaries WZD MGC ORI STM OR2 releases ...] [--dry-run]
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from function_mesh.ledger_build import NAME_COLS, PAIR_COLS, ROUTINE_COLS, LEDGER, module_stem  # noqa: E402
from function_mesh.ledger_check import read  # noqa: E402
from function_mesh.ledger_drift import DEMO, STU_DASM_J, Ctx, compare, read_tsv, shared_stub_render  # noqa: E402
from function_mesh.p0_check import REGISTRY  # noqa: E402
from function_mesh.p6_apply import dump, run_step, with_marker  # noqa: E402
from run_epilogue_end_fix import databases  # noqa: E402
from swap_end_fix_idbs import ida_running  # noqa: E402

OUT = ROOT / "out" / "ledger-apply"
PUBLIC = "the public symbol of the C name"
DUMMY = re.compile(r"^(sub|nullsub|loc|locret|byte|word|dword|off|seg|unk|asc|stru|algn)_")


def placements(ledger: Path) -> Dict[Tuple[str, str, int], List[str]]:
    """(release folder, exe, address) -> the ledger routines placed there."""
    out: Dict = {}
    for r in read_tsv(ledger / "releases.tsv"):
        out.setdefault((r["release"], r["exe"], int(r["addr"], 16)), []).append(r["routine"])
    return out


def plan(ctx: Ctx, funcs: List[Dict], keys_of, render=None) -> Tuple[List[Dict], Counter, List[str]]:
    """The renames for one database: ([{ea, old, new}], counts of what is left, notes). The IDBs carry the source
    name with no linker _ (AIL_startup, _cleanup, main; README target forms, SimTex_Styles 2026-12-19)."""
    rows, left = [], Counter()
    unplaced = []
    for f in funcs:
        keys = keys_of(f)
        if not keys:
            left["unplaced"] += 1
            unplaced.append(f)
            continue
        d = compare(ctx, keys, f["name"], "", render or ctx.idb_rendered)
        if d is None:
            left["same"] += 1
        elif d["finding"] != "drift":
            left[d["finding"]] += 1
        elif DUMMY.match(d["ledger_name"]):           # sub_ptr: IDA keeps no name with a dummy prefix
            left["dummy prefix"] += 1
        else:
            rows.append({"ea": int(f["start_linear"], 16), "old": f["name"], "new": d["ledger_name"]})
    # a routine the ledger no longer places here (a withdrawn pair) gives its name back to IDA's own when the
    # ledger now puts that name on another function of this database (VORTEX 5094 / 50A0 Get_Font_Height, 2026-12-23)
    moving = {r["new"] for r in rows}
    for f in unplaced:
        if f["name"] in moving:
            ea = int(f["start_linear"], 16)
            rows.append({"ea": ea, "old": f["name"], "new": f"sub_{ea:X}", "reset": True})
            left["unplaced"] -= 1
            left["withdrawn"] += 1
    return blocked(rows, funcs, left)


MOO2_VERSIONS = ("IDA55_MOO2110", "IDA55_MOO2120", "IDA55_MOO2130", "IDA55_MOO2131D")   # each has ORION2.symbols.tsv


def moo2_symbols(release: str) -> Dict[int, Dict[str, str]]:
    """address -> the version's debug symbol row (name, symbol, module) of each function."""
    return {int(r["address"], 16): r for r in read_tsv(STU_DASM_J / release / "ORION2.symbols.tsv")
            if r.get("outcome") == "function" and r.get("symbol")}


def moo2_statics(ctx: Ctx) -> set:
    """The symbols that several modules define in any ORION2 version (1.10 through 1.31D): each takes __<MODULE>
    in every version, so a routine has one name everywhere (README static section, SimTex_Styles 2026-12-19)."""
    mods = {}
    for rel in MOO2_VERSIONS:
        seen = {}
        for r in moo2_symbols(rel).values():
            seen.setdefault(r["symbol"], set()).add(r["module"])
        mods.update({s: True for s, m in seen.items() if len(m) > 1})
    count = Counter(r["symbol"] for r in ctx.by_key.values() if r["game"] == "MOO2" and r["symbol"])
    return set(mods) | {s for s, c in count.items() if c > 1}


def moo2_plan(ctx: Ctx, funcs: List[Dict], keys_of, release=None) -> Tuple[List[Dict], Counter, List[str]]:
    """ORION2's renames (README target forms). A symbol several modules define in any version (moo2_statics) is
    <symbol>__<MODULE>, P6's form, in every version. Otherwise a release database (1.10, 1.20, ...) keeps its own
    version's debug name (the `name` column of J:/STU_DASM/<release>/ORION2.symbols.tsv), and 1.31 takes its
    routine's Watcom symbol (routines.symbol). A name IDA already disambiguated with the module
    (Restore_Control__COLBLDG, COLBOMB__Add_Fields_) is kept, but not IDA's numbered duplicate
    (mem_putc__0 -> mem_putc___VSPRINTF)."""
    rows, left = [], Counter()
    statics = moo2_statics(ctx)
    if release is not None:
        own = moo2_symbols(release)
        for f in funcs:
            r = own.get(int(f["start_linear"], 16))
            if not r:
                left["no symbol"] += 1
                continue
            want = f"{r['symbol']}__{module_stem(r['module'])}" if r["symbol"] in statics else r["name"]
            if f["name"] == want:
                left["same"] += 1
            else:
                rows.append({"ea": int(f["start_linear"], 16), "old": f["name"], "new": want})
        return blocked(rows, funcs, left)
    for f in funcs:
        keys = keys_of(f)
        if not keys:
            left["unplaced"] += 1
            continue
        syms = {ctx.by_key[k]["symbol"] for k in keys} - {""}
        if len(syms) != 1:
            left["no symbol" if not syms else "conflict"] += 1
            continue
        (s,) = syms
        n = f["name"]
        if s in statics:
            mod = module_stem(ctx.by_key[keys[0]]["moo2_module"])
            own = (s.rstrip("_") + "__", s + "__")
            numbered = re.fullmatch(re.escape(s.rstrip("_")) + r"__\d+", n)
            if not numbered and (n.startswith(own) or n == f"{mod}__{s}" or n.endswith("__" + s)):
                left["same"] += 1
                continue
            want = f"{s}__{mod}"
        else:
            want = s
        if n == want:
            left["same"] += 1
        else:
            rows.append({"ea": int(f["start_linear"], 16), "old": n, "new": want})
    return blocked(rows, funcs, left)


def blocked(rows: List[Dict], funcs: List[Dict], left: Counter) -> Tuple[List[Dict], Counter, List[str]]:
    """Drop the renames whose new name two functions would take, or a function that isn't renamed keeps."""
    notes = []
    kept = {f["name"] for f in funcs} - {r["old"] for r in rows}
    dup = {n for n, c in Counter(r["new"] for r in rows).items() if c > 1}
    out = []
    for r in rows:
        if r["new"] in dup:
            notes.append(f"{r['ea']:X} {r['old']} -> {r['new']}: two functions would take the name")
        elif r["new"] in kept:
            notes.append(f"{r['ea']:X} {r['old']} -> {r['new']}: another function keeps the name")
        else:
            out.append(r)
            continue
        left["blocked"] += 1
    return out, left, notes


def idc(code: str, rows: List[Dict]) -> str:
    """The batch IDC: two-pass rename with checks; save; report."""
    label = f"{code.lower()}-names"
    # a Civizard overlay IDB carries WIZARDS.idb's names as plain labels on the main EXE's range (outside every
    # function, run_civizard_overlays.py); an overlay copy of a main-EXE routine takes the name, the label goes
    clear = ("    if ( at != BADADDR && at != ea && GetFunctionAttr(at, FUNCATTR_START) == BADADDR ) "
             "{ Message(\"label-cleared,%s,%a\\n\", new, at); MakeNameEx(at, \"\", SN_NOWARN); at = BADADDR; }\n"
             if code.startswith("CMK") and code != "CMK" else "")
    p1 = "\n".join(f'    ok1 = ok1 + to_temp({r["ea"]:#x}, "{r["old"]}");' for r in rows)
    # a reset passes "" (MakeNameEx gives the function IDA's own sub_ name back)
    p2 = "\n".join(f'    ok = ok + to_new({r["ea"]:#x}, "{r["old"]}", "{"" if r.get("reset") else r["new"]}");'
                    for r in rows)
    return f"""#include <idc.idc>

static temp(ea) {{ return form("zz_ledger_apply_%X", ea); }}

static to_temp(ea, old)
{{
    if ( GetFunctionAttr(ea, FUNCATTR_START) != ea ) {{ Message("no-function,%s,%a\\n", old, ea); return 0; }}
    if ( GetTrueName(ea) != old ) Message("name-differs,%s,%a,%s\\n", old, ea, GetTrueName(ea));
    if ( !MakeNameEx(ea, temp(ea), SN_NOWARN) ) {{ Message("temp-failed,%s,%a\\n", old, ea); return 0; }}
    return 1;
}}

static to_new(ea, old, new)
{{
    auto at;
    if ( GetTrueName(ea) != temp(ea) ) return 0;
    at = BADADDR;
    if ( new != "" ) at = LocByName(new);
{clear}    if ( at != BADADDR && at != ea ) {{ Message("name-taken,%s,%a,%a\\n", new, ea, at); MakeNameEx(ea, old, SN_NOWARN); return 0; }}
    if ( !MakeNameEx(ea, new, SN_NOWARN) ) {{ Message("rename-failed,%s,%a\\n", new, ea); MakeNameEx(ea, old, SN_NOWARN); return 0; }}
    return 1;
}}

// IDA renames a stub's j_<target> name with its target, so pass 1 leaves j_zz_ledger_apply_<ea> on the stubs and
// pass 2 does not carry them on: give each its target's name now (also the ones earlier runs left)
static stubs()
{{
    auto f, n, t, want, done;
    done = 0;
    for ( f = NextFunction(0); f != BADADDR; f = NextFunction(f) ) {{
        n = GetTrueName(f);
        if ( substr(n, 0, 18) != "j_zz_ledger_apply_" ) continue;
        t = xtol(substr(n, 18, -1));
        want = "j_" + GetTrueName(t);
        if ( substr(want, 0, 18) == "j_zz_ledger_apply_" || want == "j_" ) {{ Message("stub-left,%a,%s\\n", f, n); continue; }}
        if ( LocByName(want) != BADADDR ) {{ Message("stub-taken,%a,%s\\n", f, want); continue; }}
        if ( MakeNameEx(f, want, SN_NOWARN) ) {{ Message("stub-renamed,%a,%s\\n", f, want); done = done + 1; }}
    }}
    return done;
}}

static main(void)
{{
    auto ok, attempted;
    auto ok1, ok3;
    ok = 0; ok1 = 0; attempted = {len(rows)};
    Batch(1);
{p1}
{p2}
    ok3 = stubs();
    Message("{label}-summary,planned={len(rows)},temp=%d,renamed=%d,stubs=%d\\n", ok1, ok, ok3);
    if ( !SaveBase("", 0) ) {{ Message("{label}-save-failed\\n"); Batch(0); Exit(2); }}
    Message("{label}-saved\\n");
    Batch(0);
    Exit(0);
}}
"""


def wait_for_ida_exit(seconds: int = 120) -> None:
    """idaw.py refuses to start while any IDA runs, and a killed one takes a moment to go."""
    import time
    for _ in range(seconds):
        if not ida_running():
            return
        time.sleep(1)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Write the ledger's names into the Borland IDBs (on copies).")
    ap.add_argument("--binaries", nargs="*", default=["WZD", "MGC", "ORI", "STM", "OR2", "releases"],
                    help="production codes (WZD MGC ORI STM OR2), release codes (WZD100), or 'releases'")
    ap.add_argument("--ledger", type=Path, default=LEDGER)
    ap.add_argument("--timeout-seconds", type=int, default=1800)
    ap.add_argument("--skip", nargs="*", default=[], help="addresses (hex, linear) to leave as they are")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    E: List[str] = []
    ctx = Ctx(read(args.ledger / "routines.tsv", ROUTINE_COLS, E), read(args.ledger / "pairs.tsv", PAIR_COLS, E),
              read(args.ledger / "names.tsv", NAME_COLS, E))
    if E:
        print("\n".join(E))
        return 1
    placed = placements(args.ledger)
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    results = []
    for code, idb, _exe, dump_path, game, exe, release in databases(registry, args.binaries):
        funcs = json.loads(dump_path.read_text(encoding="utf-8"))["functions"]
        if release is None:
            base = 0x10000 if game == "MOO1" else 0

            def keys_of(f, g=game, x=exe, b=base):
                k = f"{g}.{x}.{int(f['start_linear'], 16) + b:06X}"
                return [k] if k in ctx.by_key else []
        else:
            def keys_of(f, rel=release, x=exe):
                return placed.get((rel, x, int(f["start_linear"], 16)), [])
        if game == "MOO2":
            rows, left, notes = moo2_plan(ctx, funcs, keys_of, release)
        else:
            render = (ctx.demo_rendered([k for (rel, _x, _a), ks in placed.items() if rel == release for k in ks])
                      if release == DEMO else None)
            rows, left, notes = plan(ctx, funcs, keys_of, shared_stub_render(ctx, funcs, keys_of, render))
        skip = {int(a, 16) for a in args.skip}
        rows = [r for r in rows if r["ea"] not in skip]
        stale = sum(1 for f in funcs if f["name"].startswith("j_zz_ledger_apply_"))
        print(f"{code}: {len(rows)} renames; left {dict(sorted(left.items()))}"
              + (f"; {stale} stubs with an earlier run's temporary name" if stale else ""))
        for n in notes:
            print(f"  {code} {n}")
        if not rows and not stale:
            continue
        label = f"{code.lower()}-names"
        work = OUT / f"{code}-{stamp}"
        wait_for_ida_exit()
        try:
            result = run_step(idb, with_marker(idc(code, rows), label), work / "1-names", label, args.dry_run,
                              args.timeout_seconds)
        except RuntimeError as e:                       # IDA didn't save: report it, go on with the next
            print(f"  {code}: FAILED: {e}")
            continue
        if args.dry_run:
            continue
        wait_for_ida_exit()
        try:
            new_dump = dump(result, work / "verify", False)
        except Exception as e:                              # the exporter fails now and then; once more
            print(f"  {code}: dump failed ({e}); again")
            wait_for_ida_exit()
            try:
                new_dump = dump(result, work / "verify2", False)
            except Exception as e2:
                print(f"  {code}: FAILED: dump: {e2}")
                continue
        got = {int(f["start_linear"], 16): f["name"] for f in json.loads(new_dump.read_text(encoding="utf-8"))["functions"]}
        done = [r for r in rows if got.get(r["ea"]) == r["new"]]
        for r in rows:
            if got.get(r["ea"]) != r["new"]:
                print(f"  {code} {r['ea']:X} {r['old']} -> {r['new']}: the copy has {got.get(r['ea'])}")
        print(f"{code}: {len(done)} / {len(rows)} renamed; result IDB: {result}")
        results.append({"code": code, "idb": str(idb), "result": str(result), "done": len(done),
                        "planned": len(rows), "dump": str(dump_path), "new_dump": str(new_dump)})
        write_results(OUT / f"results-{stamp}.tsv", results)
        with (work / "renames.tsv").open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh, delimiter="\t", lineterminator="\n")
            w.writerow(["ea", "old_name", "new_name", "done"])
            for r in rows:
                w.writerow([f"{r['ea']:X}", r["old"], r["new"], int(got.get(r["ea"]) == r["new"])])
    if results:
        print(f"results: {OUT / f'results-{stamp}.tsv'}")
    return 0


def write_results(path: Path, results: List[Dict]) -> None:
    """The results so far (rewritten after each database), for swap_end_fix_idbs.py."""
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, list(results[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(results)


if __name__ == "__main__":
    sys.exit(main())
