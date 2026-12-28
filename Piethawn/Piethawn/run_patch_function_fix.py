#!/usr/bin/env python3
"""Fix the community-patch release IDBs (1.40n-1.60) where IDA kept 1.31 function boundaries over code the patch
rewrote, on work copies only, from out/release-maps/patch-function-fix.tsv (release, exe, action, start, end, note):

  delete     the function at start goes; its name goes too unless a make starts there
  end        the function at start ends at end (the byte before end must be retf); its old tail is undefined
  make       start..end is undefined, made code instruction by instruction and made a function (start must be
             push bp / mov bp,sp, the byte before end retf or ret); names strictly inside with no references go
  make-auto  a function at start with IDA's own end and chunks (Main_Screen's patch hooks)

Actions run in that order. A dump of each copy checks every start and end. The rows come from the rel-04 code read
(SimTex_Styles' answers, out/tier3-release/rel-04.SimTex_Styles-names.tsv) and its copies in the later patch
releases; run_release_routines.py reads the same file for the release-map rows the fix takes away.

  C:/Python314/python.exe -B run_patch_function_fix.py [--only IDA55_MOM16000] [--dry-run]

Writes the copies under out/function-mesh/patch-fix/<code>-<stamp>/ and a results TSV for swap_end_fix_idbs.py.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from function_mesh.p6_apply import dump, run_step, with_marker  # noqa: E402

SPEC = ROOT / "out" / "release-maps" / "patch-function-fix.tsv"
OUT = ROOT / "out" / "function-mesh" / "patch-fix"
DASM = Path("J:/STU_DASM")
CODE = {"IDA55_MOM140n": "140N", "IDA55_MOM15000": "15000", "IDA55_MOM15100": "15100", "IDA55_MOM15203": "15203",
        "IDA55_MOM16000": "16000"}


def read_spec():
    with SPEC.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def idc(label: str, rows) -> str:
    made = {int(r["start"], 16) for r in rows if r["action"] in ("make", "make-auto")}
    calls = []
    for act in ("delete", "end", "make", "make-auto"):
        for r in rows:
            if r["action"] != act:
                continue
            s = int(r["start"], 16)
            if act == "delete":
                calls.append(f"    ok = ok + del_fn({s:#x}, {int(s not in made)});")
            elif act == "end":
                calls.append(f"    ok = ok + end_fn({s:#x}, {int(r['end'], 16):#x});")
            elif act == "make":
                calls.append(f"    ok = ok + make_fn({s:#x}, {int(r['end'], 16):#x});")
            else:
                calls.append(f"    ok = ok + make_auto({s:#x});")
    body = "\n".join(calls)
    return f"""#include <idc.idc>

static del_fn(s, drop_name)
{{
    if ( GetFunctionAttr(s, FUNCATTR_START) != s ) {{ Message("not-start,%a\\n", s); return 0; }}
    if ( !DelFunction(s) ) {{ Message("del-failed,%a\\n", s); return 0; }}
    if ( drop_name && GetTrueName(s) != "" ) {{ Message("name-removed,%s,%a\\n", GetTrueName(s), s); MakeNameEx(s, "", SN_NOWARN); }}
    Message("deleted,%a\\n", s);
    return 1;
}}

static end_fn(s, e)
{{
    auto old;
    if ( GetFunctionAttr(s, FUNCATTR_START) != s ) {{ Message("not-start,%a\\n", s); return 0; }}
    if ( Byte(e - 1) != 0xCB ) {{ Message("not-retf,%a,%a\\n", s, e); return 0; }}
    old = GetFunctionAttr(s, FUNCATTR_END);
    if ( !SetFunctionEnd(s, e) ) {{ Message("end-failed,%a\\n", s); return 0; }}
    if ( old > e ) MakeUnknown(e, old - e, DOUNK_SIMPLE);
    if ( GetFunctionAttr(s, FUNCATTR_END) != e ) {{ Message("end-differs,%a,%a\\n", s, GetFunctionAttr(s, FUNCATTR_END)); return 0; }}
    Message("ended,%a,%a\\n", s, e);
    return 1;
}}

static make_fn(s, e)
{{
    auto ea, n;
    if ( Byte(s) != 0x55 || Byte(s + 1) != 0x8B || Byte(s + 2) != 0xEC ) {{ Message("not-prologue,%a\\n", s); return 0; }}
    if ( Byte(e - 1) != 0xCB && Byte(e - 1) != 0xC3 ) {{ Message("not-ret,%a,%a\\n", s, e); return 0; }}
    if ( GetFunctionAttr(s, FUNCATTR_START) != BADADDR ) {{ Message("owned,%a,%a\\n", s, GetFunctionAttr(s, FUNCATTR_START)); return 0; }}
    MakeUnknown(s, e - s, DOUNK_SIMPLE);
    for ( ea = s + 1; ea < e; ea = ea + 1 ) {{
        n = GetTrueName(ea);
        if ( n != "" ) {{
            if ( RfirstB(ea) != BADADDR || DfirstB(ea) != BADADDR ) {{ Message("name-referenced,%s,%a\\n", n, ea); return 0; }}
            Message("name-removed,%s,%a\\n", n, ea);
            MakeNameEx(ea, "", SN_NOWARN);
        }}
    }}
    for ( ea = s; ea < e; ) {{
        if ( !MakeCode(ea) ) {{ Message("code-failed,%a\\n", ea); return 0; }}
        ea = ea + ItemSize(ea);
    }}
    if ( ea != e ) {{ Message("code-overran,%a,%a\\n", s, ea); return 0; }}
    if ( !MakeFunction(s, e) ) {{ Message("make-failed,%a\\n", s); return 0; }}
    if ( GetFunctionAttr(s, FUNCATTR_END) != e ) {{ Message("end-differs,%a,%a\\n", s, GetFunctionAttr(s, FUNCATTR_END)); return 0; }}
    Message("made,%a,%a\\n", s, e);
    return 1;
}}

static make_auto(s)
{{
    MakeCode(s);
    if ( !MakeFunction(s, BADADDR) ) {{ Message("make-failed,%a\\n", s); return 0; }}
    Message("made-auto,%a,%a\\n", s, GetFunctionAttr(s, FUNCATTR_END));
    return 1;
}}

static main(void)
{{
    auto ok, attempted;
    ok = 0; attempted = {len(calls)};
    Batch(1);
{body}
    Message("{label}-summary,planned={len(calls)},done=%d\\n", ok);
    if ( ok != attempted ) {{ Message("{label}-incomplete\\n"); Batch(0); Exit(3); }}
    if ( !SaveBase("", 0) ) {{ Message("{label}-save-failed\\n"); Batch(0); Exit(2); }}
    Message("{label}-saved\\n");
    Batch(0);
    Exit(0);
}}
"""


def check(rows, new_dump: Path):
    """(ok, problems) of the copy's dump against the spec."""
    fs = {int(f["start_linear"], 16): int(f["end_linear"], 16) for f in json.loads(new_dump.read_text())["functions"]}
    made = {int(r["start"], 16) for r in rows if r["action"] in ("make", "make-auto")}
    bad = []
    for r in rows:
        s = int(r["start"], 16)
        if r["action"] == "delete" and s not in made and s in fs:
            bad.append(f"{s:06X} still a function")
        elif r["action"] in ("make", "end") and fs.get(s) != int(r["end"], 16):
            bad.append(f"{s:06X} ends {fs.get(s, 0):06X}, want {r['end']}")
        elif r["action"] == "make-auto" and s not in fs:
            bad.append(f"{s:06X} no function")
    return not bad, bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", action="append", help="a release (IDA55_MOM16000); repeatable")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    by_idb = defaultdict(list)
    for r in read_spec():
        if not args.only or r["release"] in args.only:
            by_idb[(r["release"], r["exe"])].append(r)
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    results = []
    for (rel, exe), rows in sorted(by_idb.items()):
        code = f"{exe[:3]}{CODE[rel]}"
        idb = DASM / rel / f"{exe}.idb"
        label = f"{code.lower()}-patchfix"
        work = OUT / f"{code}-{stamp}"
        try:
            result = run_step(idb, with_marker(idc(label, rows), label), work / "1-patchfix", label, args.dry_run, 1800)
        except RuntimeError as e:
            print(f"{code}: FAILED: {e}")
            continue
        if args.dry_run:
            continue
        try:
            new_dump = dump(result, work / "verify", False)
        except Exception as e:
            print(f"{code}: dump failed ({e}); check {work / 'verify'} by hand")
            new_dump = work / "verify" / f"{idb.stem}.idb.ida55-functions.json"
        ok, bad = check(rows, new_dump) if new_dump.exists() else (False, ["no dump"])
        print(f"{code}: {'ok' if ok else 'PROBLEMS'} ({len(rows)} rows)" + "".join(f"\n  {b}" for b in bad))
        results.append({"code": code, "idb": str(idb), "result": str(result), "done": str(len(rows) if ok else 0),
                        "planned": str(len(rows)), "dump": str(idb) + ".ida55-functions.json",
                        "new_dump": str(new_dump)})
    if results:
        path = OUT / f"results-{stamp}.tsv"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, list(results[0]), delimiter="\t", lineterminator="\n")
            w.writeheader()
            w.writerows(results)
        print("results:", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
