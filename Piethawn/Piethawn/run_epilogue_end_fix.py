"""Carry the ledger's epilogue end fixes (function_mesh/ledger_build.py REF_END_FIX, EPILOGUE_LEFT_OUT) into the
production IDBs of function_mesh/registry.json (WZD, MGC, ORI, STM, OR2), on work copies only.

A routine's end is what the compiler emitted: where IDA ended a routine at its last jmp (or its int 21h exit) and
left the routine's own pop ... / retf outside, the function is extended over it. Each fix is found in the production
IDB by file offset through the binary's own dump, and its bytes are checked in that binary's EXE against the
reference EXE before anything is planned; the IDC checks the start, the current end and the epilogue bytes again.

The real IDB is never opened or written: function_mesh/p6_apply.run_step copies it, runs the IDC with -A, saves a
packed <name>-p6.idb, and the changed copy is left under out/function-mesh/end-fix/<BIN>-<stamp>/ for a person to put
in place. Where another function holds the epilogue as a tail chunk (ORION2: Watcom code elsewhere jumps into
a shared epilogue), the chunk is removed from it first: the bytes lie in the routine's own symbol range. A dump of
that copy is checked: every fixed function must end at its new end.

  C:/Python314/python.exe -B run_epilogue_end_fix.py [--binaries WZD MGC ORI STM OR2] [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from function_mesh import ledger_build as L  # noqa: E402
from function_mesh.exe_layout import load_layout  # noqa: E402
from function_mesh.p0_check import REGISTRY, ida_converter, resolve  # noqa: E402
from function_mesh.p6_apply import dump, run_step, with_marker  # noqa: E402

CODES = {("MOM", "WIZARDS"): "WZD", ("MOM", "MAGIC"): "MGC", ("MOO1", "ORION"): "ORI", ("MOO1", "STARMAP"): "STM",
         ("MOO2", "ORION2"): "OR2"}
OUT = ROOT / "out" / "function-mesh" / "end-fix"
EPILOGUE_POPS = {0x1F, 0x07, 0x17, 0x5D, 0x5E, 0x5F, 0x5B, 0x59, 0x5A, 0x58}   # pop ds/es/ss/bp/si/di/bx/cx/dx/ax


def is_epilogue(tail: bytes) -> bool:
    """pops, then one return: ret / retf (C3 / CB) or ret n / retf n (C2 / CA nn nn)."""
    if tail[-1:] in (b"\xC3", b"\xCB"):
        pops = tail[:-1]
    elif len(tail) >= 3 and tail[-3] in (0xC2, 0xCA):
        pops = tail[:-3]
    else:
        return False
    return all(b in EPILOGUE_POPS for b in pops)


def ref_tails(refs: Dict) -> List[Tuple]:
    """Each epilogue fix in the reference: (game, exe, start, file offset, new length, epilogue bytes)."""
    out = []
    raw = {}
    for (g, x, a), (end, why) in L.REF_END_FIX.items():
        if not why.startswith(L.EPILOGUE_LEFT_OUT):
            continue
        ref = refs.setdefault((g, x), L.Ref(g, x))
        if (g, x) not in raw:
            d = json.loads(L.REF[(g, x)][0].read_text(encoding="utf-8"))
            raw[(g, x)] = {int(f["start_linear"], 16): int(f["end_linear"], 16) for f in d["functions"]}
        rfile = ref.fns[a]["_file"]
        img = L.REF[(g, x)][1].read_bytes()
        out.append((g, x, a, rfile, end - a, img[rfile + raw[(g, x)][a] - a:rfile + end - a]))
    return out


def release_addrs() -> Dict[Tuple[str, str], int]:
    """(routine key, release folder) -> the routine's start in that release's database (ledger releases.tsv)."""
    out = {}
    for r in L.read_tsv(L.LEDGER / "releases.tsv"):
        if r["how"] in ("unique", "same", "symbol", "reference"):
            out[(r["routine"], r["release"])] = int(r["addr"], 16)
    return out


def plan(code: str, exe_path: Path, dump_path: Path, game: str, exe: str, release, refs: Dict,
         rel_addr: Dict) -> Tuple[List[Dict], List[str]]:
    """The epilogue fixes for one database: ([{name, ea, old_end, new_end, owner, tail, done}], skipped notes).
    Production (release None): the routine by file offset, its bytes equal to the reference's. A release: the
    routine at its ledger releases.tsv address, followed by the reference's epilogue bytes."""
    img = exe_path.read_bytes()
    d = json.loads(dump_path.read_text(encoding="utf-8"))
    conv = ida_converter(load_layout(exe_path), d, exe_path)
    fns = {int(f["start_linear"], 16): f for f in d["functions"]}
    by_file = {}
    for f in d["functions"]:
        try:
            by_file[conv.to_file(f["start_ea"])] = f
        except ValueError:
            pass
    rows, skipped = [], []
    for g, x, a, rfile, new_len, ref_tail in ref_tails(refs):
        if (g, x) != (game, exe):
            continue
        key = L.rkey(g, x, a)
        if release is None:
            f = by_file.get(rfile)
        else:
            b = rel_addr.get((key, release))
            f = fns.get(b) if b is not None else None
        if f is None:
            skipped.append(f"{key}: no function for it in this database")
            continue
        ea = int(f["start_linear"], 16)
        fpos = conv.to_file(f["start_ea"])
        old_len = int(f["end_linear"], 16) - ea
        k = len(ref_tail)
        if img[fpos + old_len - k:fpos + old_len] == ref_tail and img[fpos + old_len:fpos + old_len + k] != ref_tail:
            rows.append({"name": f["name"], "ea": ea, "old_end": ea + old_len, "new_end": ea + old_len, "owner": 0,
                         "tail": b"", "done": True})
            continue
        tail = img[fpos + old_len:fpos + old_len + k]
        if tail != ref_tail or not is_epilogue(tail):
            skipped.append(f"{key} {f['name']} {ea:X}: {tail.hex(' ')} after its end {ea + old_len:X}, "
                           f"not the epilogue {ref_tail.hex(' ')}")
            continue
        if release is None and old_len + k != new_len:
            raise SystemExit(f"{code} {f['name']}: production length {old_len:X} + {k} is not {new_len:X}")
        owner = 0      # a function that holds the epilogue as a tail chunk (ORION2: Watcom jumps into a shared one)
        for g2 in d["functions"]:
            for c in (g2.get("chunks") or [])[1:]:
                if int(c["start_linear"], 16) == ea + old_len:
                    if int(c["end_linear"], 16) != ea + old_len + k:
                        raise SystemExit(f"{code} {f['name']}: {g2['name']}'s chunk {c['start_linear']}-"
                                         f"{c['end_linear']} is not the epilogue")
                    owner = int(g2["start_linear"], 16)
        rows.append({"name": f["name"], "ea": ea, "old_end": ea + old_len, "new_end": ea + old_len + k,
                     "owner": owner, "tail": tail, "done": False})
    return rows, skipped


def idc(code: str, rows: List[Dict]) -> str:
    """The batch IDC: extend each function over its epilogue, with checks; save; report."""
    label = f"{code.lower()}-end-fix"
    calls = []
    for r in rows:
        checks = " && ".join(f"Byte({r['old_end'] + i:#x}) == {b:#04x}" for i, b in enumerate(r["tail"]))
        calls.append(f'    attempted = attempted + 1;\n'
                     f'    ok = ok + fix_end({r["ea"]:#x}, {r["old_end"]:#x}, {r["new_end"]:#x}, {r["owner"]:#x}, '
                     f'"{r["name"]}", {checks});')
    return f"""#include <idc.idc>

static fix_end(ea, old_end, new_end, owner, name, tail_ok)
{{
    auto a;
    if ( GetFunctionAttr(ea, FUNCATTR_START) != ea ) {{ Message("no-function,%s,%a\\n", name, ea); return 0; }}
    if ( GetFunctionAttr(ea, FUNCATTR_END) == new_end ) {{ Message("already,%s,%a\\n", name, ea); return 1; }}
    if ( GetFunctionAttr(ea, FUNCATTR_END) != old_end )
    {{ Message("end-differs,%s,%a,%a\\n", name, ea, GetFunctionAttr(ea, FUNCATTR_END)); return 0; }}
    if ( !tail_ok ) {{ Message("byte-mismatch,%s,%a\\n", name, old_end); return 0; }}
    if ( owner != 0 )
    {{
        if ( GetFunctionAttr(old_end, FUNCATTR_START) != owner ) {{ Message("owner-differs,%s,%a\\n", name, old_end); return 0; }}
        if ( !RemoveFchunk(owner, old_end) ) {{ Message("chunk-remove-failed,%s,%a\\n", name, old_end); return 0; }}
        Message("chunk-removed,%s,%a,%a\\n", name, owner, old_end);
    }}
    if ( GetFunctionAttr(old_end, FUNCATTR_START) != BADADDR ) {{ Message("tail-owned,%s,%a\\n", name, old_end); return 0; }}
    for ( a = old_end; a < new_end; a = a + ItemSize(a) )
    {{
        if ( !isCode(GetFlags(a)) ) {{ MakeUnknown(a, new_end - a, 0); if ( !MakeCode(a) ) {{ Message("code-failed,%s,%a\\n", name, a); return 0; }} }}
    }}
    if ( !SetFunctionEnd(ea, new_end) ) {{ Message("set-end-failed,%s,%a\\n", name, ea); return 0; }}
    if ( GetFunctionAttr(ea, FUNCATTR_END) != new_end ) {{ Message("end-not-set,%s,%a\\n", name, ea); return 0; }}
    Message("extended,%s,%a,%a\\n", name, ea, new_end);
    return 1;
}}

static main(void)
{{
    auto ok, attempted;
    ok = 0; attempted = 0;
    Batch(1);
{chr(10).join(calls)}
    Message("{label}-summary,attempted=%d,ok=%d,failed=%d\\n", attempted, ok, attempted - ok);
    if ( !SaveBase("", 0) ) {{ Message("{label}-save-failed\\n"); Batch(0); Exit(2); }}
    Message("{label}-saved\\n");
    Batch(0);
    if ( ok != attempted ) Exit(1);
    Exit(0);
}}
"""


def databases(registry: Dict, which: List[str]) -> List[Tuple]:
    """(code, idb, exe path, dump path, game, exe, release folder or None) for the codes asked for: production
    codes (WZD MGC ORI STM OR2) or "releases" (every J: release database in the registry, and J:'s official 1.31
    MoM databases)."""
    by_exe = {v: k for k, v in CODES.items()}
    exe_of = {"WIZARDS.EXE": "WIZARDS", "MAGIC.EXE": "MAGIC", "ORION.EXE": "ORION", "STARMAP.EXE": "STARMAP",
              "ORION2.EXE": "ORION2"}
    out = []
    for code in which:
        if code in PORTS:                                   # asked for by name only, never by "releases"
            idb, exe_path, dump, game, exe = PORTS[code]
            out.append((code, Path(idb), Path(exe_path), Path(dump), game, exe, Path(idb).parent.name))
            continue
        if code in COPIES:                                  # asked for by name only, never by "releases"
            of, idb = COPIES[code]
            e = registry["binaries"][of]
            g, x = by_exe[of]
            out.append((code, Path(idb), resolve(e["path"]), Path(idb + ".ida55-functions.json"), g, x, None))
            continue
        if code != "releases" and code in by_exe:
            e = registry["binaries"][code]
            g, x = by_exe[code]
            out.append((code, Path(e["idb"]), resolve(e["path"]), ROOT / e["ida_dump"], g, x, None))
            continue
        extra = {"WZD131J": {"idb": "J:/STU_DASM/IDA55_MOM131/WIZARDS.idb", "path": "J:/STU_WD/MoM131CP_v131/WIZARDS.EXE"},
                 "MGC131J": {"idb": "J:/STU_DASM/IDA55_MOM131/MAGIC.idb", "path": "J:/STU_WD/MoM131CP_v131/MAGIC.EXE"}}
        for c, e in list(registry["binaries"].items()) + list(extra.items()):
            if code != "releases" and c != code:
                continue
            idb = Path(e.get("idb") or "")
            if not str(idb).upper().startswith("J:") or idb.parent.name not in RELEASE_FOLDERS:
                continue
            x = exe_of[Path(e["path"]).name.upper()]
            g = {"WIZARDS": "MOM", "MAGIC": "MOM", "ORION": "MOO1", "STARMAP": "MOO1", "ORION2": "MOO2"}[x]
            out.append((c, idb, resolve(e["path"]), idb.with_name(idb.name + ".ida55-functions.json"), g, x,
                        idb.parent.name))
    return out


# Other copies of a production database (its EXE, its address frame): code -> (production code, idb); named by
# code only. J:'s MoO1 1.3 databases are copies of the C: ones (moo1_130's frame, 0x10000 below the official 1.3's).
COPIES = {"ORI130J": ("ORI", "J:/STU_DASM/IDA55_MOO1130/orion.idb"),
          "STM130J": ("STM", "J:/STU_DASM/IDA55_MOO1130/starmap.idb")}

# Releases that are not Borland MZ EXEs (Star Lords: MS C, NE; Civizard: PS-X, MIPS): not in the registry, so the
# mesh and the end fix never see them; run_ledger_apply_idb.py names them by code. (idb, exe, dump, game, exe)
PORTS = {
    "CMK": ("J:/STU_DASM/IDA55_CMK/WIZARDS.idb", "J:/STU_DASM/IDA55_CMK/WIZARDS.EXE",
            "J:/STU_DASM/IDA55_CMK/WIZARDS.idb.ida55-functions.json", "MOM", "WIZARDS"),
    "SLSTARLORD": ("J:/STU_DASM/IDA55_SL/STARLORD.idb", "J:/STU_DASM/IDA55_SL/STARLORD.EXE",
                   "J:/STU_DASM/IDA55_SL/STARLORD.idb.ida55-functions.json", "MOO1", "STARLORD"),
    # VORTEX.idb: a copy of VORTEX.fresh.idb, made when the description cross-match first placed VORTEX routines
    "SLVORTEX": ("J:/STU_DASM/IDA55_SL/VORTEX.idb", "J:/STU_DASM/IDA55_SL/VORTEX.EXE",
                 "J:/STU_DASM/IDA55_SL/VORTEX.idb.ida55-functions.json", "MOO1", "VORTEX"),
}
# Civizard's code overlays (run_civizard_overlays.py): one IDB per BMF, code CMK<STEM> (CMKCOMBAT, CMKMAGIC, ...);
# <STEM>.EXE is the overlay wrapped as a PS-X EXE at its load address
CMK_OVERLAYS = ("COMBAT", "MAGIC", "NEWGAME", "BUILDS", "CARTG", "DEAD", "DIPLO", "GEFFECT", "HEROVIEW", "HISTORY",
                "LVUP", "MEFFECT", "MERCHANT", "NAMEENT", "RATIO", "SETTING", "SPELLMST", "SPELLS", "STSPLM",
                "UNITVIEW", "WIZSEL", "ARTIF", "LOSE", "SCORES", "WIN", "SUMMON0", "SUMMON1", "SUMMON2")
for _s in CMK_OVERLAYS:
    PORTS["CMK" + _s] = (f"J:/STU_DASM/IDA55_CMK/{_s}.idb", f"J:/STU_DASM/IDA55_CMK/{_s}.EXE",
                         f"J:/STU_DASM/IDA55_CMK/{_s}.idb.ida55-functions.json", "MOM", _s)

RELEASE_FOLDERS = set(L.MOM_RELEASES + L.MOO1_RELEASES + L.MOO2_RELEASES) | {"IDA55_MOM131", "IDA55_MOMDEM",
                                                                              "IDA55_MOO1130_official"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Extend IDB functions over their own epilogues (on copies).")
    ap.add_argument("--binaries", nargs="*", default=["WZD", "MGC", "ORI", "STM", "OR2"],
                    help="production codes, release codes (OR2110), or 'releases' for every J: release database")
    ap.add_argument("--timeout-seconds", type=int, default=1200)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    refs: Dict = {}
    rel_addr = release_addrs()
    results = []
    for code, idb, exe_path, dump_path, game, exe, release in databases(registry, args.binaries):
        rows, skipped = plan(code, exe_path, dump_path, game, exe, release, refs, rel_addr)
        for r in rows:
            print(f"{code} {r['name']} {r['ea']:X}: end {r['old_end']:X} -> {r['new_end']:X} "
                  f"({r['tail'].hex(' ')}){' already' if r['done'] else ''}")
        for n in skipped:
            print(f"{code} skipped: {n}")
        todo = [r for r in rows if not r["done"]]
        if not todo:
            continue
        label = f"{code.lower()}-end-fix"
        base = OUT / f"{code}-{stamp}"
        text = with_marker(idc(code, todo), label)
        result = run_step(idb, text, base / "1-end-fix", label, args.dry_run, args.timeout_seconds)
        if args.dry_run:
            print(f"{code}: dry run; IDC at {base / (label + '.batch.idc')}")
            continue
        d = json.loads(dump(result, base / "verify", False).read_text(encoding="utf-8"))
        ends = {int(f["start_linear"], 16): int(f["end_linear"], 16) for f in d["functions"]}
        bad = [r for r in todo if ends.get(r["ea"]) != r["new_end"]]
        for r in bad:
            print(f"{code} {r['name']}: dump end {ends.get(r['ea'], 0):X}, wanted {r['new_end']:X}")
        print(f"{code}: {len(todo) - len(bad)} / {len(todo)} extended; result IDB: {result}")
        results.append(f"{code}\t{idb}\t{result}\t{len(todo) - len(bad)}\t{len(todo)}")
    if results and not args.dry_run:
        (OUT / f"results-{stamp}.tsv").write_text("code\tidb\tresult\textended\tplanned\n" + "\n".join(results) + "\n",
                                                  encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
