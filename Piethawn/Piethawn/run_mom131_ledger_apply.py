"""The ledger's apply step for mom131-source-map (BinAlgo's recovered 1.31 source): every function takes its resolved
ledger name, the plain name in both programs (SimTex_Styles/ledger/README.md "Apply step and drift check": the
source builds each EXE on its own, so no _MGC).

The checkout's functions and their 1.31 addresses come from mom131_name_sync/mom131_functions.py (the same snapshot
Part C uses); an address is the ledger key MOM.<EXE>.<linear>. The rename plan is checked with Part C's own checks
(compare_mom131_remom.check_targets: a name in a file both programs link must end up the same for both, a new name
may not be an identifier that stays, nor a Borland library name, nor clash in TLINK's significant length) and
applied with Part C's apply_plan. A function defined in assembly and called from C keeps its name when the new one is longer than
32 characters (the C caller's _Name and TASM's PUBLIC no longer meet: it would not link). It is (code and comments; string literals never). Then the checkout is built
(build/build.py: both EXEs must stay identical to v1.31) and planned again: 0 renames must remain.

Nothing is committed.

  C:/Python314/python.exe -B run_mom131_ledger_apply.py [--source DIR] [--report-only] [--no-verify]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from typing import Dict, List

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from function_mesh.ledger_build import LEDGER, NAME_COLS, PAIR_COLS, ROUTINE_COLS  # noqa: E402
from function_mesh.ledger_check import read  # noqa: E402
from function_mesh.ledger_drift import Ctx  # noqa: E402
from mom131_name_sync import mom131_functions  # noqa: E402
from mom131_name_sync.apply_mom131_renames import apply_plan, dirty  # noqa: E402
from mom131_name_sync.compare_mom131_remom import C_NAME, check_targets, plan, problems_of, source_scope  # noqa: E402
from run_mom131_name_sync import DEFAULT_BC, DEFAULT_DOSBOX, build  # noqa: E402

EXE = {"WZD": "WIZARDS", "MGC": "MAGIC"}
ASM_SIGNIFICANT = 40      # BCC -i40 (build/build.py, SimTex_Styles 2026-12-19): past this a C caller's _Name and TASM's PUBLIC would not meet
OUT = ROOT / "out" / "ledger-apply"


def linear(seg_off: str) -> int:
    s, o = seg_off.split(":")
    return int(s, 16) * 16 + int(o, 16)


def records(ctx: Ctx, rows: List[Dict], scope, c_words: set) -> List[Dict]:
    """One record per placed mom131 function, classed as Part C classes them. c_words: the identifiers of the C
    files."""
    out = []
    for row in rows:
        if not row.get("ida_address"):
            continue
        k = f"MOM.{EXE[row['exe']]}.{linear(row['ida_address']):06X}"
        name = ctx.rendered(k)[0] if k in ctx.by_key else ""
        r = {"id": row["id"] or k, "exe": row["exe"], "mom131_name": row["function"], "module": row["file"],
             "line": row.get("line", ""), "ida_name": row["ida_name"], "remom_name": "", "remom_where": k,
             "new_name": name, "reconciled": ""}
        if not name:
            r["class"] = "no-ledger-name"
        elif not C_NAME.match(name):
            r["class"] = "invalid-name"
        elif name == row["function"]:
            r["class"] = "same"
        elif (row["file"].upper().endswith(".ASM") and len(name) > ASM_SIGNIFICANT
              and row["function"] in c_words):
            r["class"] = "too-long-for-asm"
        elif not scope.words[row["exe"]].get(row["function"]):
            r["class"] = "not-in-source"
        else:
            r["class"] = "rename"
        out.append(r)
    check_targets(out, scope)
    return out


def snapshot_plan(ctx: Ctx, source: Path, bc: str):
    """(records, plan steps) of the checkout as it is now."""
    rows, _ = mom131_functions.take_snapshot(source, ROOT / mom131_functions.DEFAULT_OUT, ROOT)
    scope = source_scope(source, Path(bc) / "BORLANDC" / "INCLUDE")
    c_words = set()
    for f in source.rglob("*"):
        if f.suffix.upper() == ".C" and f.is_file():
            c_words |= set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", f.read_text(encoding="latin-1")))
    recs = records(ctx, rows, scope, c_words)
    return recs, plan(recs, scope)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Write the ledger's names into mom131-source-map.")
    ap.add_argument("--source", type=Path, default=Path("C:/STU/devel/mom131-bridge"))
    ap.add_argument("--ledger", type=Path, default=LEDGER)
    ap.add_argument("--bc", default=DEFAULT_BC)
    ap.add_argument("--dosbox", default=DEFAULT_DOSBOX)
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--no-verify", action="store_true")
    ap.add_argument("--allow-dirty", action="store_true", help="apply over uncommitted changes (an earlier apply)")
    args = ap.parse_args(argv)
    E: List[str] = []
    ctx = Ctx(read(args.ledger / "routines.tsv", ROUTINE_COLS, E), read(args.ledger / "pairs.tsv", PAIR_COLS, E),
              read(args.ledger / "names.tsv", NAME_COLS, E))
    if E:
        print("\n".join(E))
        return 1
    recs, steps = snapshot_plan(ctx, args.source, args.bc)
    counts = Counter(r["class"] for r in recs)
    print(f"{args.source}: {dict(sorted(counts.items()))}; plan {len(steps)} renames")
    OUT.mkdir(parents=True, exist_ok=True)
    tag = args.source.name
    (OUT / f"{tag}.plan.json").write_text(json.dumps({"schema_version": 1, "source": "ledger", "renames": steps},
                                                     indent=1), encoding="utf-8")
    problems = problems_of(recs)
    for p in problems + [r for r in recs if r["class"] == "too-long-for-asm"]:
        print(f"  {p['class']}: {p['id']} {p['mom131_name']} -> {p['new_name']} ({p['remom_where']}) "
              f"{p.get('conflict', '')}  {p['module']}:{p['line']}")
    if args.report_only or not steps:
        return 0
    if dirty(args.source) and not args.allow_dirty:
        print(f"{args.source} has uncommitted changes; commit or stash them first")
        return 1
    applied = apply_plan(args.source, {"renames": steps})
    print(f"renamed {sum(applied['files'].values())} words of {applied['renames']} functions in "
          f"{len(applied['files'])} files")
    for old, where in applied["left_in_shared"]:
        print(f"  left {old} in {where} (WZD and MGC rename it differently)")
    for old, where in applied["left_in_docs"]:
        print(f"  left {old} at {where} (the mention does not say which program)")
    if args.no_verify:
        return 0
    build(SimpleNamespace(source=args.source, bc=args.bc, dosbox=args.dosbox, python=sys.executable))
    _recs, again = snapshot_plan(ctx, args.source, args.bc)
    print(f"verify: both EXEs identical; {len(again)} renames remain")
    return 1 if again else 0


if __name__ == "__main__":
    sys.exit(main())
