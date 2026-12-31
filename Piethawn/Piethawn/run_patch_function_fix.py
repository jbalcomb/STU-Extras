#!/usr/bin/env python3
"""Fix the community-patch release IDBs (1.40n-1.60) where IDA kept 1.31 function boundaries over code the patch
rewrote, on work copies only, from a spec (release, exe, action, start, end, [owner,] note):

  delete     the function at start goes; its name goes too unless a make starts there
  noret      the function at start loses IDA's no-return flag (a routine that returns: IDA cut its callers at the
             call, Civizard's MIPS code)
  unlabel    the name at start (a label in no function's entry: a false library signature hit) goes, before the
             makes below take its bytes
  end        the function at start ends at end (the byte before end must be retf); its old tail is undefined
  end-code   like end with no retf check (MIPS): a longer end makes the added bytes code first, a shorter one
             leaves the cut bytes undefined
  make       start..end is undefined, made code instruction by instruction and made a function (start must be
             push bp / mov bp,sp, the byte before end retf or ret); names strictly inside with no references go
  make-auto  a function at start with IDA's own end and chunks (Main_Screen's patch hooks)
  code       like make, without the prologue and ret checks: start..end is undefined, IDA codes it by its own
             flow from start, functions IDA makes inside go, and start..end is made a function (the patch's
             routines in caves: near helpers, routines entered without push bp)
  tail       start..end (free bytes) becomes a chunk of the function at owner (flow of that function outside
             its range)
  split      like make for library code with no prologue checks: the function at start goes, chunks other
             functions hold in start..end are taken off them, start..end is coded instruction by instruction
             and made a function, with no wait for IDA's analysis in between (a wait lets the functions that
             jump to the code take it as a tail); one wait at the end, before the save
  split-last like split, after the wait: a function the analysis removes again (LUDIV@, which N_LUDIV@ falls
             into)
  undefine   start..end, code in no function (a community patch's dead leftover after its nops), becomes
             undefined bytes, after the wait, like the patch's other leftovers IDA already left as data
  label      the name column at start, an item head in no function (a library's data or emulator label)
  unname     the function at start loses its name (IDA's sub_ comes back): a name SimTex_Styles took off it,
             held by another function now
  comment    the name column becomes the comment at start (replacing the one there)
  xref       start is a far call IDA could not resolve (no relocation entry); a user code xref goes to the
             function at end, the one at the address as written goes, and a comment tells the call's target

Actions run in that order. The Star Lords IDBs (IDA55_SL) take the same spec. A dump of each copy checks every start and end. The rows come from the rel-04 code read
(SimTex_Styles' answers, out/tier3-release/rel-04.SimTex_Styles-names.tsv) and its copies in the later patch
releases; run_release_routines.py reads the same file for the release-map rows the fix takes away.

  C:/Python314/python.exe -B run_patch_function_fix.py [--spec PATH] [--only IDA55_MOM16000] [--dry-run]

The first spec, out/release-maps/patch-function-fix.tsv, is the rel-04 fix (applied); the second,
patch-function-fix-2.tsv, re-lays every function a patch release changed from its entries (call targets, called
stub slots, prologues) and their control flow.

Writes the copies under out/function-mesh/patch-fix/<code>-<stamp>/ and a results TSV for swap_end_fix_idbs.py.
"""

from __future__ import annotations

import argparse
import ast
import csv
import json
import subprocess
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
MAKES = ("make", "make-auto", "code", "split", "split-last")
CODE = {"IDA55_MOM131": "131", "IDA55_MOM140n": "140N", "IDA55_MOM15000": "15000", "IDA55_MOM15100": "15100", "IDA55_MOM15203": "15203",
        "IDA55_MOM16000": "16000", "IDA55_SL": "SL", "IDA55_MOMDEM": "DEM",
        "IDA55_MOM100": "100", "IDA55_MOM101": "101", "IDA55_MOM110": "110", "IDA55_MOM120": "120",
        "IDA55_MOM130": "130",
        "IDA55_MOO1130_official": "130o", "IDA55_MOO1130": "130J", "IDA55_MOO1120": "120",
        "IDA55_MOO1_1993-10-08": "931008", "IDA55_MOO1_1993-09-27": "930927", "IDA55_MOO1_1993-09-10": "930910",
        "IDA55_CMK": "CMK"}


def read_spec(path=SPEC):
    with Path(path).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def idc(label: str, rows) -> str:
    made = {int(r["start"], 16) for r in rows if r["action"] in MAKES}
    calls, last = [], []
    for act in ("noret", "unlabel", "delete", "end", "end-code", "make", "make-auto", "code", "split", "tail", "split-last", "undefine", "label", "unname", "xref", "comment"):
        for r in rows:
            if r["action"] != act:
                continue
            s = int(r["start"], 16)
            if act == "delete":
                calls.append(f"    ok = ok + del_fn({s:#x}, {int(s not in made)});")
            elif act == "unlabel":
                calls.append(f"    ok = ok + unlabel_fn({s:#x});")
            elif act == "noret":
                calls.append(f"    ok = ok + noret_fn({s:#x});")
            elif act == "end-code":
                calls.append(f"    ok = ok + end_code_fn({s:#x}, {int(r['end'], 16):#x});")
            elif act == "end":
                calls.append(f"    ok = ok + end_fn({s:#x}, {int(r['end'], 16):#x});")
            elif act == "make":
                calls.append(f"    ok = ok + make_fn({s:#x}, {int(r['end'], 16):#x});")
            elif act == "code":
                calls.append(f"    ok = ok + code_fn({s:#x}, {int(r['end'], 16):#x});")
            elif act == "tail":
                calls.append(f"    ok = ok + tail_fn({s:#x}, {int(r['end'], 16):#x}, {int(r['owner'], 16):#x});")
            elif act == "split":
                calls.append(f"    ok = ok + split_fn({s:#x}, {int(r['end'], 16):#x});")
            elif act == "split-last":
                last.append(f"    ok = ok + split_fn({s:#x}, {int(r['end'], 16):#x});")
            elif act == "undefine":
                last.append(f"    ok = ok + undefine_fn({s:#x}, {int(r['end'], 16):#x});")
            elif act == "label":
                calls.append(f'    ok = ok + label_fn({s:#x}, "{r["name"]}");')
            elif act == "unname":
                calls.append(f"    ok = ok + unname_fn({s:#x});")
            elif act == "comment":
                calls.append(f'    ok = ok + comment_fn({s:#x}, "{r["name"]}");')
            elif act == "xref":
                calls.append(f"    ok = ok + xref_fn({s:#x}, {int(r['end'], 16):#x});")
            else:
                calls.append(f"    ok = ok + make_auto({s:#x});")
    body = "\n".join(calls)
    tail = "\n".join(last)
    calls = calls + last
    return f"""#include <idc.idc>

static del_fn(s, drop_name)
{{
    if ( GetFunctionAttr(s, FUNCATTR_START) != s ) {{ Message("not-start,%a\\n", s); return 0; }}
    if ( !DelFunction(s) ) {{ Message("del-failed,%a\\n", s); return 0; }}
    if ( drop_name && GetTrueName(s) != "" ) {{ Message("name-removed,%s,%a\\n", GetTrueName(s), s); MakeNameEx(s, "", SN_NOWARN); }}
    Message("deleted,%a\\n", s);
    return 1;
}}

static unlabel_fn(s)
{{
    auto old;
    old = GetTrueName(s);
    if ( GetFunctionAttr(s, FUNCATTR_START) == s ) {{ Message("is-function,%a\\n", s); return 0; }}
    if ( old == "" ) {{ Message("no-label,%a\\n", s); return 0; }}
    if ( !MakeNameEx(s, "", SN_NOWARN) ) {{ Message("unlabel-failed,%s,%a\\n", old, s); return 0; }}
    Message("unlabeled,%s,%a\\n", old, s);
    return 1;
}}

static noret_fn(s)
{{
    if ( GetFunctionAttr(s, FUNCATTR_START) != s ) {{ Message("not-start,%a\\n", s); return 0; }}
    SetFunctionFlags(s, GetFunctionFlags(s) & ~FUNC_NORET);
    if ( GetFunctionFlags(s) & FUNC_NORET ) {{ Message("noret-kept,%a\\n", s); return 0; }}
    Message("noret-cleared,%a\\n", s);
    return 1;
}}

static end_code_fn(s, e)
{{
    auto old, ea;
    if ( GetFunctionAttr(s, FUNCATTR_START) != s ) {{ Message("not-start,%a\\n", s); return 0; }}
    old = GetFunctionAttr(s, FUNCATTR_END);
    if ( e > old ) {{
        for ( ea = old; ea < e; ea = ea + 1 )
            if ( GetFunctionAttr(ea, FUNCATTR_START) != BADADDR ) {{ Message("owned,%a,%a\\n", ea, GetFunctionAttr(ea, FUNCATTR_START)); return 0; }}
        MakeUnknown(old, e - old, DOUNK_SIMPLE);
        for ( ea = old; ea < e; ) {{
            if ( !MakeCode(ea) ) {{ Message("code-failed,%a\\n", ea); return 0; }}
            ea = ea + ItemSize(ea);
        }}
        if ( ea != e ) {{ Message("code-overran,%a,%a\\n", s, ea); return 0; }}
    }}
    if ( !SetFunctionEnd(s, e) ) {{ Message("end-failed,%a\\n", s); return 0; }}
    if ( old > e ) MakeUnknown(e, old - e, DOUNK_SIMPLE);
    if ( GetFunctionAttr(s, FUNCATTR_END) != e ) {{ Message("end-differs,%a,%a\\n", s, GetFunctionAttr(s, FUNCATTR_END)); return 0; }}
    Message("ended,%a,%a\\n", s, e);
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

static code_fn(s, e)
{{
    auto ea, n, f;
    f = GetFunctionAttr(s, FUNCATTR_START);
    if ( f == s ) {{ Message("auto-made-removed,%a\\n", s); DelFunction(s); }}
    else if ( f != BADADDR ) {{ Message("owned,%a,%a\\n", s, f); return 0; }}
    for ( ea = s + 1; ea < e; ea = ea + 1 ) {{
        if ( GetFunctionAttr(ea, FUNCATTR_START) != BADADDR ) {{ Message("function-inside,%a,%a\\n", s, ea); return 0; }}
        n = GetTrueName(ea);
        if ( n != "" && hasUserName(GetFlags(ea)) ) {{
            if ( RfirstB(ea) != BADADDR || DfirstB(ea) != BADADDR ) {{ Message("name-referenced,%s,%a\\n", n, ea); return 0; }}
            Message("name-removed,%s,%a\\n", n, ea);
            MakeNameEx(ea, "", SN_NOWARN);
        }}
    }}
    MakeUnknown(s, e - s, DOUNK_SIMPLE);
    if ( !MakeCode(s) ) {{ Message("code-failed,%a\\n", s); return 0; }}
    Wait();
    for ( ea = NextFunction(s); ea != BADADDR && ea < e; ea = NextFunction(s) ) {{
        Message("auto-made-removed,%a\\n", ea);
        if ( !DelFunction(ea) ) {{ Message("del-failed,%a\\n", ea); return 0; }}
    }}
    if ( GetFunctionAttr(s, FUNCATTR_START) == s ) DelFunction(s);
    for ( ea = s; ea < e; ea = ea + 1 ) {{
        f = GetFunctionAttr(ea, FUNCATTR_START);
        if ( f != BADADDR && f != s ) {{
            if ( !RemoveFchunk(f, ea) ) {{ Message("unchunk-failed,%a,%a\\n", ea, f); return 0; }}
            Message("unchunked,%a,%a\\n", ea, f);
        }}
    }}
    if ( !MakeFunction(s, e) ) {{ Message("make-failed,%a\\n", s); return 0; }}
    if ( GetFunctionAttr(s, FUNCATTR_END) != e ) {{ Message("end-differs,%a,%a\\n", s, GetFunctionAttr(s, FUNCATTR_END)); return 0; }}
    Message("coded,%a,%a\\n", s, e);
    return 1;
}}

static tail_fn(s, e, owner)
{{
    auto ea, f, n, cs, ne, ok;
    if ( GetFunctionAttr(owner, FUNCATTR_START) != owner ) {{ Message("no-owner,%a,%a\\n", s, owner); return 0; }}
    n = 0;
    for ( ea = s; ea < e; ea = ea + 1 ) {{
        f = GetFunctionAttr(ea, FUNCATTR_START);
        if ( f == owner ) n = n + 1;
        else if ( f != BADADDR ) {{ Message("tail-owned,%a,%a\\n", s, f); return 0; }}
    }}
    if ( n == e - s ) {{ Message("tail-already,%a,%a,%a\\n", s, e, owner); return 1; }}
    if ( n != 0 ) {{ Message("tail-partly,%a,%a,%a\\n", s, e, owner); return 0; }}
    if ( !isCode(GetFlags(s)) ) {{ MakeCode(s); Wait(); }}
    for ( ea = s; ea < e && ea != BADADDR; ea = NextFunction(ea) )
        if ( ea > s && ea < e ) {{ Message("tail-auto-removed,%a\\n", ea); DelFunction(ea); }}
    cs = GetFchunkAttr(s - 1, FUNCATTR_START);  /* next to its own chunks: one run, so they merge (AppendFchunk refuses) */
    if ( GetFunctionAttr(s - 1, FUNCATTR_START) != owner || GetFchunkAttr(s - 1, FUNCATTR_END) != s ) cs = BADADDR;
    ne = e;
    if ( GetFunctionAttr(e, FUNCATTR_START) == owner && GetFchunkAttr(e, FUNCATTR_START) == e ) {{
        ne = GetFchunkAttr(e, FUNCATTR_END);
        RemoveFchunk(owner, e);
    }}
    if ( cs == owner ) ok = SetFunctionEnd(owner, ne);
    else if ( cs != BADADDR ) {{ RemoveFchunk(owner, cs); ok = AppendFchunk(owner, cs, ne); }}
    else ok = AppendFchunk(owner, s, ne);
    if ( !ok ) {{ Message("tail-failed,%a,%a\\n", s, owner); return 0; }}
    if ( GetFunctionAttr(s, FUNCATTR_START) != owner ) {{ Message("tail-differs,%a,%a\\n", s, owner); return 0; }}
    Message("tailed,%a,%a,%a\\n", s, e, owner);
    return 1;
}}

static undefine_fn(s, e)
{{
    auto ea;
    for ( ea = s; ea < e; ea = ea + 1 )
        if ( GetFunctionAttr(ea, FUNCATTR_START) != BADADDR ) {{ Message("undefine-owned,%a,%a\\n", s, ea); return 0; }}
    MakeUnknown(s, e - s, DOUNK_SIMPLE);
    for ( ea = s; ea < e; ea = ea + 1 )
        if ( isCode(GetFlags(ea)) ) {{ Message("undefine-failed,%a,%a\\n", s, ea); return 0; }}
    Message("undefined,%a,%a\\n", s, e);
    return 1;
}}

static split_fn(s, e)
{{
    auto ea, f;
    if ( GetFunctionAttr(s, FUNCATTR_START) == s ) {{ DelFunction(s); Message("split-removed,%a\\n", s); }}
    for ( ea = s; ea < e; ea = ea + 1 ) {{
        f = GetFunctionAttr(ea, FUNCATTR_START);
        if ( f == BADADDR ) continue;
        if ( f >= s && f < e ) {{ Message("function-inside,%a,%a\\n", s, f); return 0; }}
        if ( !RemoveFchunk(f, ea) ) {{ Message("owned,%a,%a\\n", ea, f); return 0; }}
        Message("unchunked,%a,%a\\n", ea, f);
    }}
    MakeUnknown(s, e - s, DOUNK_SIMPLE);
    for ( ea = s; ea < e; ) {{
        if ( !MakeCode(ea) ) {{ Message("code-failed,%a\\n", ea); return 0; }}
        ea = ea + ItemSize(ea);
    }}
    if ( ea != e ) {{ Message("code-overran,%a,%a\\n", s, ea); return 0; }}
    if ( !MakeFunction(s, e) ) {{ Message("make-failed,%a\\n", s); return 0; }}
    if ( GetFunctionAttr(s, FUNCATTR_END) != e ) {{ Message("end-differs,%a,%a\\n", s, GetFunctionAttr(s, FUNCATTR_END)); return 0; }}
    Message("split,%a,%a\\n", s, e);
    return 1;
}}

static label_fn(s, name)
{{
    if ( GetFunctionAttr(s, FUNCATTR_START) != BADADDR ) {{ Message("label-in-function,%a,%a\\n", s, GetFunctionAttr(s, FUNCATTR_START)); return 0; }}
    if ( isTail(GetFlags(s)) ) {{ Message("label-not-head,%a\\n", s); return 0; }}
    if ( !MakeNameEx(s, name, SN_NOWARN) ) {{ Message("label-failed,%s,%a\\n", name, s); return 0; }}
    Message("labeled,%s,%a\\n", name, s);
    return 1;
}}

static unname_fn(s)
{{
    auto old;
    if ( GetFunctionAttr(s, FUNCATTR_START) != s ) {{ Message("not-start,%a\\n", s); return 0; }}
    old = GetTrueName(s);
    if ( !MakeNameEx(s, "", SN_NOWARN) ) {{ Message("unname-failed,%s,%a\\n", old, s); return 0; }}
    Message("unnamed,%s,%a,%s\\n", old, s, GetTrueName(s));
    return 1;
}}

static comment_fn(s, c)
{{
    if ( isTail(GetFlags(s)) ) {{ Message("comment-not-head,%a\\n", s); return 0; }}
    MakeComm(s, c);
    if ( Comment(s) != c ) {{ Message("comment-failed,%a\\n", s); return 0; }}
    Message("commented,%a\\n", s);
    return 1;
}}

static xref_fn(s, t)
{{
    auto old, x, found, c;
    if ( Byte(s) != 0x9A ) {{ Message("not-far-call,%a\\n", s); return 0; }}
    if ( GetFunctionAttr(t, FUNCATTR_START) != t ) {{ Message("no-target,%a,%a\\n", s, t); return 0; }}
    old = (Word(s + 3) << 4) + Word(s + 1);
    if ( old != t ) DelCodeXref(s, old, 0);
    AddCodeXref(s, t, fl_CF | XREF_USER);
    found = 0;
    for ( x = Rfirst(s); x != BADADDR; x = Rnext(s, x) ) if ( x == t ) found = 1;
    if ( !found ) {{ Message("xref-failed,%a,%a\\n", s, t); return 0; }}
    c = "far call with no relocation entry: as written it reaches paragraph " + form("%04X", Word(s + 3)) + "; as linked it calls " + GetFunctionName(t);
    if ( Comment(s) != "" && Comment(s) != c ) c = Comment(s) + "; " + c;
    MakeComm(s, c);
    Message("xrefed,%a,%a\\n", s, t);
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
{"    Wait();" if any(r["action"] == "split" for r in rows) else ""}
{tail}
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
    funcs = json.loads(new_dump.read_text())["functions"]
    flags = {int(f["start_linear"], 16): f["flags"] for f in funcs}
    fs = {int(f["start_linear"], 16): int(f["end_linear"], 16) for f in funcs}
    chunk_of = {}
    for f in funcs:
        ch = f.get("chunks") or []
        if isinstance(ch, str):
            ch = ast.literal_eval(ch)
        for c in ch:
            chunk_of[int(c["start_linear"], 16)] = (int(c["end_linear"], 16), int(f["start_linear"], 16))
    made = {int(r["start"], 16) for r in rows if r["action"] in MAKES}
    bad = []
    for r in rows:
        s = int(r["start"], 16)
        if r["action"] == "delete" and s not in made and s in fs:
            bad.append(f"{s:06X} still a function")
        elif r["action"] == "tail" and not any(a <= s and int(r["end"], 16) <= e and o == int(r["owner"], 16)
                                               for a, (e, o) in chunk_of.items()):
            bad.append(f"{s:06X}..{r['end']} not in a chunk of {r['owner']}")
        elif r["action"] == "noret" and flags.get(s, 1) & 1:
            bad.append(f"{s:06X} still no-return")
        elif r["action"] in ("make", "end", "end-code", "code", "split", "split-last") and fs.get(s) != int(r["end"], 16):
            bad.append(f"{s:06X} ends {fs.get(s, 0):06X}, want {r['end']}")
        elif r["action"] == "undefine" and any(a < int(r["end"], 16) and s < e for a, (e, o) in chunk_of.items()):
            bad.append(f"{s:06X}..{r['end']} in a function")
        elif r["action"] == "make-auto" and s not in fs:
            bad.append(f"{s:06X} no function")
    return not bad, bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--spec", default=str(SPEC), help="the spec TSV (default: the rel-04 fix)")
    ap.add_argument("--only", action="append", help="a release (IDA55_MOM16000); repeatable")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--timeout", type=int, default=1800, help="seconds for each IDA run (an IDC that does not "
                    "finish never exits)")
    ap.add_argument("--dasm", default=str(DASM), help="the folder that holds the release folders (default J:/STU_DASM)")
    args = ap.parse_args(argv)
    by_idb = defaultdict(list)
    for r in read_spec(args.spec):
        if not args.only or r["release"] in args.only:
            by_idb[(r["release"], r["exe"])].append(r)
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    results = []
    for (rel, exe), rows in sorted(by_idb.items()):
        code = f"{exe if rel == 'IDA55_CMK' and exe.startswith('WIZ') else exe[:3]}{CODE[rel]}"
        idb = Path(args.dasm) / rel / f"{exe}.idb"
        label = f"{code.lower()}-patchfix"
        work = OUT / f"{code}-{stamp}"
        try:
            result = run_step(idb, with_marker(idc(label, rows), label), work / "1-patchfix", label, args.dry_run, args.timeout)
        except (RuntimeError, subprocess.TimeoutExpired) as e:    # a timeout: the IDC did not finish (incomplete)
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
