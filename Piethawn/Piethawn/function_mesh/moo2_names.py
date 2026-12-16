"""Names that come from MoO2's debug symbols (name rule 2, 2026-11-27): for ORION2 itself, and for every MoM / MoO1
function matched to MoO2's SimTex shared-library code (F:\\WLIBS\\..., E:\\WLIBS\\...).

  .venv\\Scripts\\python.exe -I function_mesh/moo2_names.py

Writes in/moo2-names/<EXE>.moo2-names.tsv (MATCH rows and accepted LINEAGE rows: the ones to apply),
<EXE>.moo2-names.lineage.tsv (descendant pairs, function_mesh/moo2_lineage.py) and <EXE>.moo2-names.review.tsv (the
rest) for WIZARDS, MAGIC, ORION, STARMAP and ORION2 (no LINEAGE file). Reads in/moo2-names/lineage-accepted.tsv (the
name-sync session's reviewed pairs). README.md there is kept by hand.

Evidence:
  ORION2   the debug symbol starts exactly where IDA starts a function: the symbol is the original's own name.
  MoM      MoO2 is 32-bit Watcom, MoM 16-bit Borland: no body can be byte-identical across them. A MATCH row is a
           MoM function the mesh puts at MATCH (its mom131 source compiles to it) whose name is the C name of exactly
           one WLIBS routine; the call graph is checked (calls_agree: anchored callees of the MoM function whose MoO2
           partner the MoO2 routine also calls). Review rows: call-graph proposals for WLIBS routines no MoM function
           is named after, same-name pairs that fail a check, and moo1_130's hand / ReMoM pairs (re/xmatch/gold.tsv)
           with MoO2 game code - those are analogues (same job in another game), not shared code.
  MoO1     the same name rule against the mesh's MoO1 nodes (current name = the moo1 source name P6 applied);
           review rows carried through moo1_130's MoO1 <-> MoM pairs.
Flags: library-name (in/library-names: compiler names win), name-in-use (the MoO2 name is another function's name in
the same IDB), moo2-static (the C name is a static in several MoO2 modules: the tie name name__MODULE is given).
"""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from function_mesh import mesh  # noqa: E402
from function_mesh import moo2_lineage as lineage  # noqa: E402
from function_mesh.exe_layout import load_layout  # noqa: E402
from function_mesh.p0_check import REGISTRY, ida_converter, resolve  # noqa: E402
from function_mesh.p6_plan import module_stem  # noqa: E402

OUT = ROOT / "in" / "moo2-names"
CONVS: Dict = {}                                 # binary code -> its IDA address converter (ida_index)
GOLD = Path("C:/STU/devel/moo1_130/re/xmatch/gold.tsv")
# moo1_130's ORION <-> MoM byte matches, by address (2026-12-11): gold.tsv pairs by name and misses a pair whose
# names differ, or that it never lists (ORION LBX_Load)
ORION_MOM_MATCH = Path("C:/STU/devel/moo1_130/re/orion_mom_match.tsv")
# moo1_130's renames (step 136 on, one row per rename): gold.tsv stays at the names of its day (b90b223), the mesh
# carries moo1_130's current names, so a gold name is looked up as it is and then as renamed
MOO1_NAME_MAP = Path("C:/STU/devel/moo1_130/re/name_map.tsv")
ORION_MOM_HOW = ("exact", "fuzzy", "callgraph")       # "position" and "unmatched" are not evidence enough
_ORION_MOM_PAIRS: List[Dict] = []                     # built on the ORION pass, reused for STARMAP (same names)
OR2_ASM = Path("C:/STU_DASM/IDA55_MOO2131/ORION2.asm")
COLUMNS = ["ida_start", "current_name", "moo2_name", "moo2_module", "evidence", "confidence",
           "action", "moo2_symbol", "remom_id", "calls_agree", "flags", "key"]
EXES = {"WZD": "WIZARDS", "MGC": "MAGIC", "ORI": "ORION", "STM": "STARMAP", "OR2": "ORION2"}
CALL = re.compile(r"^\s*call\s+(?:far ptr |near ptr )?([A-Za-z_@$?][\w@$?]*)\s*(?:;.*)?$")
PROC_MOM = re.compile(r"^proc\s+(\S+)\s+(?:near|far)")
PROC_OR2 = re.compile(r"^(\S+)\s+proc\s+(?:near|far)")


REMOM_ID = re.compile(r"//\s*(WZD|MGC)\s+([os])(\d+)p(\d+)\b")
REMOM_MOO2 = re.compile(r"MoO2\s+Module:\s*([A-Za-z0-9_-]+)\s+([A-Za-z_]\w*)\s*\(")
MOO1_SIMTEX = re.compile(r"Simtex name\s+([A-Za-z_]\w*)\s+\(MoO2 symbols, module\s+([A-Za-z0-9_-]+)\)")


def norm_id(exe: str, letter: str, seg, proc) -> str:
    """A ReMoM procedure id without zero padding: "WZD s30p01" and "WZD s030p01" are one id."""
    return f"{exe} {letter}{int(seg)}p{int(proc):02d}"


def resolve_symbol(syms: List[Dict], name: str, module: str) -> List[Dict]:
    """MoO2 routines called `name` (C or linker spelling) in the module whose file stem is `module`; if none there,
    every routine of that name."""
    want = name.rstrip("_")
    bare = want.lstrip("_")
    hits = [s for s in syms if s["cname"] == name or s["symbol"].rstrip("_") == want or s["cname"] == want
            or s["symbol"].strip("_") == bare or s["cname"].strip("_") == bare]
    here = [s for s in hits if re.split(r"[\\/]", s["module"])[-1].split(".")[0].lower() == module.lower()]
    return here or hits



# moved out of ReMoM (doc/@SimTex_Style/) into STU-Extras\SimTex_Styles, 2026-12-08; remom_file stays relative to
# the ReMoM root
REMOM_COUNTERPARTS = ROOT.parents[1] / "SimTex_Styles" / "doc" / "SimTex-MoO2-Counterparts.fwv"
BLOCK_COMMENT = " (from a block comment)"
GUESS = " (ReMoM's guess: ¿ ?)"


def read_fwv(path: Path) -> List[Dict[str, str]]:
    """A fixed-width table: each row sliced at the start positions of the header's names."""
    lines = path.read_text(encoding="utf-8").splitlines()
    head = lines[0]
    cols = [(m.group(0), m.start()) for m in re.finditer(r"\S+", head)]
    out = []
    for line in lines[1:]:
        if not line.strip():
            continue
        out.append({name: line[s:cols[i + 1][1] if i + 1 < len(cols) else None].strip()
                    for i, (name, s) in enumerate(cols)})
    return out


def remom_counterparts(root: Path, edges: Path, syms: List[Dict]) -> List[Tuple[str, str, str, str]]:
    """ReMoM's own MoO2 identifications: (procedure id, MoO2 name, MoO2 module, where) for
      - every row of SimTex_Styles' doc/SimTex-MoO2-Counterparts.fwv, one per original
        "// MoO2  Module: <m>  <Name>()" comment line, keyed by procedure id (the table's id, moo2_name and
        moo2_module columns; rows with id or name "-" are skipped, a "?" after the name marks a guess, which is
        skipped, and the same (id, name) from a .c and a .h copy is kept once), and
      - every ReMoM function whose own name is a MoO2 code routine and whose procedure id has no table row: it is its
        own counterpart. The module is the routine's, when exactly one WLIBS module has it; the id is the one the MoM
        mesh's marker edge gives that ReMoM definition (file + name).
    """
    out, seen, tabled = [], set(), set()
    for row in read_fwv(REMOM_COUNTERPARTS):
        rid, name, c = row["id"], row["moo2_name"], row["comment"]
        if rid == "-" or name == "-":
            continue
        m = re.match(r"(WZD|MGC)\s+([os])(\d+)p(\d+)$", rid)
        rid = norm_id(*m.groups()) if m else rid
        tabled.add(rid)
        at = c.find(name)
        if at > 0 and c[at - 1] in "._":                   # a fragment, e.g. "_Weapon_" of "Best_..._Weapon_()"
            continue
        # "// ¿ MoO2  Module: animate  Draw_Palette() ?": ReMoM's guess; since 2026-12-07 supporting evidence for a
        # descendant pair (moo2_lineage.py), never a MATCH
        guess = at >= 0 and ("?" in c[at + len(name):].split("//")[0][:40] or "¿" in c[:at])
        if (rid, name) in seen:
            continue
        seen.add((rid, name))
        # a "//" line is ReMoM's tie; block "y" is a line inside a /* */ note, where ReMoM often lists several
        # candidate routines (Clipped_Copy_Bitmap's names four) or quotes an old header: such a row is review only
        block = (BLOCK_COMMENT if row["block"] == "y" else "") + (GUESS if guess else "")
        module = "" if row["moo2_module"] == "-" else row["moo2_module"]
        out.append((rid, name, module,
                    f"{REMOM_COUNTERPARTS.name}, {row['remom_file']}:{row['line']} {row['function']}{block}"))
    ids: Dict[Tuple[str, str], List[str]] = defaultdict(list)
    for r in mesh.read_tsv(edges):
        if r["project"] == "remom" and r["kind"] == "marker":
            p = r["evidence"].split()
            m = re.match(r"([os])(\d+)p(\d+)$", p[1]) if len(p) > 1 else None
            if m and norm_id(p[0], *m.groups()) not in ids[(r["file"], r["name"])]:
                ids[(r["file"], r["name"])].append(norm_id(p[0], *m.groups()))
    by_cname = defaultdict(list)
    for s in syms:
        by_cname[s["cname"]].append(s)
    for (file, name), rids in sorted(ids.items()):
        hits = by_cname.get(name, [])
        rids = [r for r in rids if r not in tabled]
        if not hits or not rids:
            continue
        wl = {Path(re.split(r"[\\/]", s["module"])[-1]).stem for s in hits if is_wlibs(s["module"])}
        module = next(iter(wl)) if len(wl) == 1 else ""
        for rid in rids:
            out.append((rid, name, module, f"ReMoM name, {file}"))
    return out


def moo1_comments(root: Path, defs: List[Dict]) -> List[Tuple[str, str, str, str, str]]:
    """moo1_130's "Simtex name X (MoO2 symbols, module m)" comments, each tied to the next definition in its file
    (within 10 lines): (file, definition name, MoO2 name, MoO2 module, file:line)."""
    by_file = defaultdict(list)
    for d in defs:
        by_file[d["file"]].append((int(d["line"]), d["name"]))
    out = []
    for f, items in by_file.items():
        p = root / f
        if not p.is_file():
            continue
        items.sort()
        for i, line in enumerate(p.read_text(encoding="latin-1").splitlines(), 1):
            m = MOO1_SIMTEX.search(line)
            if not m:
                continue
            nxt = [n for l, n in items if i < l <= i + 10]
            if nxt:
                out.append((f, nxt[0], m.group(1), m.group(2), f"{f}:{i}"))
    return out


WL_DIRS: Set[str] = set()                     # WLIBS library folders (animate, fonts, ...), from the C modules' paths


def is_wlibs(module: str) -> bool:
    """A SimTex shared-library module: a C module under ...\\WLIBS\\, or an assembly module the debug info names
    relative to a WLIBS library folder (animate\\shear.asm, timer\\timer.asm, net\\dshells.msm)."""
    if "\\WLIBS\\" in module.upper():
        return True
    parts = module.split("\\")
    return len(parts) == 2 and ":" not in module and parts[0].lower() in WL_DIRS


def set_wlibs_dirs(syms: List[Dict]) -> None:
    """Fill WL_DIRS from the WLIBS C modules (F:\\WLIBS\\animate\\animate.c -> animate)."""
    for s in syms:
        m = re.search(r"\\WLIBS\\([^\\]+)\\", s["module"], re.I)
        if m:
            WL_DIRS.add(m.group(1).lower())


def call_graph(asm: Path, proc: re.Pattern) -> Dict[str, Set[str]]:
    """{function name: names it calls} from an IDA .asm export."""
    calls: Dict[str, Set[str]] = defaultdict(set)
    cur = None
    for line in asm.read_text(encoding="latin-1").splitlines():
        m = proc.match(line)
        if m:
            cur = m.group(1)
            continue
        if cur and ("endp" in line.split()[:2] if line.strip() else False):
            cur = None
            continue
        if cur:
            c = CALL.match(line)
            if c and c.group(1) != cur:
                calls[cur].add(c.group(1))
    return calls


def ida_index(code: str, entry: Dict) -> Tuple[Dict[int, Dict], Counter]:
    """{file offset: IDA dump function (with "linear")}, and how many functions carry each name."""
    exe = resolve(entry["path"])
    layout = load_layout(exe)
    dump = json.loads(resolve(entry["ida_dump"]).read_text(encoding="utf-8"))
    conv = ida_converter(layout, dump, exe)
    out = {}
    for fn in dump["functions"]:
        # MoM dumps give the linear address; ORION2's (LE) addresses are linear after the segment; MoO1's dumps have
        # neither, so their rows carry IDA's own "seg000:01B0"
        lin = fn.get("start_linear") or (fn["start_ea"].split(":")[-1].lstrip("0") or "0" if layout.kind == "le"
                                         else fn["start_ea"])
        out[conv.to_file(fn["start_ea"])] = {**fn, "linear": lin if ":" in lin else lin.upper()}
    CONVS[code] = conv
    return out, Counter(fn["name"] for fn in dump["functions"])


def library_names(exe: str) -> Tuple[Set[str], Set[str]]:
    """(ida_start values, names) of in/library-names/<EXE>.library-names.tsv."""
    p = ROOT / "in" / "library-names" / f"{exe}.library-names.tsv"
    if not p.is_file():
        return set(), set()
    rows = mesh.read_tsv(p)
    return ({r["ida_start"].upper() for r in rows},
            {n for r in rows for n in [r["name"], r["ida_name"]] + r["aliases"].split() if n})


def remom_ids(edges: Path) -> Dict[str, str]:
    """{mesh key: ReMoM procedure id} from the MoM mesh's marker edges."""
    out = {}
    for r in mesh.read_tsv(edges):
        if r["project"] == "remom" and r["kind"] == "marker":
            out.setdefault(r["key"], " ".join(r["evidence"].split()[:2]))
    return out


def moo2_symbols(registry: Dict) -> Tuple[List[Dict], Dict]:
    """Every ORION2 code routine from the debug symbols, by mesh node, with the name P6 gives it; and the OR2 build."""
    entry = registry["binaries"]["OR2"]
    res = mesh.build_binary("OR2", entry, registry, ROOT / "in" / "name-snapshots", None)
    cnames = {}
    for line in resolve(entry["debug_names"]).read_text(encoding="utf-8").splitlines():
        f = line.split("\t")
        if len(f) >= 6 and f[2] == "code":
            cnames[(f[5], f[4])] = f[1]
    shared = Counter(n.names["map"] for n in res["nodes"] if "map" in n.names)
    syms = []
    for n in res["nodes"]:
        if "map" not in n.names or n.cls == "data-in-code":
            continue
        sym = n.names["map"]
        tie = shared[sym] > 1
        name = sym
        if tie:
            name = n.names["ida"] if "ida" in n.names and sym.rstrip("_") in n.names["ida"] else \
                f"{sym}__{module_stem(n.module)}"
        syms.append({"node": n, "symbol": sym, "cname": cnames.get((sym, n.module), sym.rstrip("_")),
                     "module": n.module, "name": name, "tie": tie})
    return syms, res


def write(rows: List[Dict], path: Path) -> None:
    """Rows to TSV, sorted by address."""
    rows.sort(key=lambda r: (mesh.addr.parse_key(r["key"])[1] if r.get("key") else 1 << 40, r["moo2_name"]))
    mesh.write_tsv(rows, COLUMNS, path)


def orion2_rows(syms: List[Dict], res: Dict, registry: Dict) -> Tuple[List[Dict], List[Dict]]:
    """ORION2: one row per routine."""
    by_off, used = ida_index("OR2", registry["binaries"]["OR2"])
    main, review = [], []
    for s in syms:
        n = s["node"]
        fn = by_off.get(n.offset)
        cur = fn["name"] if fn else ""
        flags = []
        if s["tie"]:
            flags.append("moo2-static")
        if n.cls == "watcom-rtl":
            flags.append("compiler-runtime")
        if cur != s["name"] and used.get(s["name"]):
            flags.append("name-in-use")
        row = {"ida_start": fn["linear"] if fn else f"{n.offset:X}", "current_name": cur, "moo2_name": s["name"],
               "moo2_module": s["module"], "moo2_symbol": s["symbol"], "key": n.key,
               "action": "same" if cur == s["name"] else ("rename" if fn else "create"), "flags": " ".join(flags)}
        if fn and not n.conflicts:
            row.update(evidence=f"debug symbol {s['symbol']} at IDA's function start; mesh {n.level}",
                       confidence="MATCH")
            main.append(row)
        else:
            if not fn:
                row["ida_start"] = ""
            why = "; ".join(n.conflicts) or "IDA has no function at the symbol"
            row.update(evidence=f"debug symbol {s['symbol']} at file {n.offset:06X}: {why}",
                       confidence="review: IDA boundary")
            review.append(row)
    return main, review


def mom_rows(code: str, registry: Dict, wl: List[Dict], m2calls: Dict[str, Set[str]], or2_name_to_sym: Dict[str, Dict],
             gold: List[Dict], edges: Path, syms: List[Dict], comments: List[Tuple],
             carry: Dict[Tuple[str, str], Dict]) -> Tuple[List[Dict], List[Dict]]:
    """WIZARDS / MAGIC against the WLIBS routines."""
    exe = EXES[code]
    entry = registry["binaries"][code]
    res = mesh.build_binary(code, entry, registry, ROOT / "in" / "name-snapshots", None)
    by_off, used = ida_index(code, entry)
    nodes = {n.offset: n for n in res["nodes"]}
    lib_starts, lib_names = library_names(exe)
    ids = remom_ids(edges)
    calls = call_graph(ROOT / "in" / f"{exe}.asm", PROC_MOM)
    by_cname = defaultdict(list)
    for s in wl:
        by_cname[s["cname"]].append(s)
    fn_by_name = {fn["name"]: (off, fn) for off, fn in by_off.items()}

    # anchors: MoM name == the C name of exactly one WLIBS routine
    anchors: Dict[str, Dict] = {}
    for off, fn in by_off.items():
        hits = by_cname.get(fn["name"], [])
        if len(hits) == 1:
            anchors[fn["name"]] = hits[0]
    m2_by_sym = {s["symbol"]: s for s in wl}

    def m2_callees(s: Dict) -> Set[str]:
        out = set()
        for asm_name in or2_name_to_sym.get("_by_sym", {}).get(s["symbol"], []):
            for c in m2calls.get(asm_name, ()):
                t = or2_name_to_sym.get(c)
                if t:
                    out.add(t["symbol"])
        return out

    def agree(mom_name: str, s: Dict) -> Tuple[int, int]:
        mine = [anchors[c]["symbol"] for c in calls.get(mom_name, ()) if c in anchors]
        theirs = m2_callees(s)
        return sum(1 for x in mine if x in theirs), len(mine)

    def base_row(off: int, fn: Dict, s: Dict, evidence: str, confidence: str) -> Dict:
        n = nodes.get(off)
        flags = []
        if fn["linear"] in lib_starts or s["cname"] in lib_names:
            flags.append("library-name")
        if fn["name"] != s["cname"] and used.get(s["cname"]):
            flags.append("name-in-use")
        if s["tie"]:
            flags.append("moo2-static")
        a, b = agree(fn["name"], s)
        return {"ida_start": fn["linear"], "current_name": fn["name"],
                "moo2_name": s["cname"] if not s["tie"] else f"{s['cname']}__{module_stem(s['module'])}",
                "moo2_module": s["module"], "moo2_symbol": s["symbol"], "evidence": evidence,
                "confidence": confidence, "action": "same" if fn["name"] == s["cname"] else "rename",
                "remom_id": ids.get(mesh.addr.key(code, off), ""), "calls_agree": f"{a}/{b}",
                "flags": " ".join(flags), "key": mesh.addr.key(code, off),
                "_defs": sorted({(e["file"], e["name"]) for e in n.edges if e["project"] == "mom131"}) if n else []}

    main, review = [], []
    for off, fn in by_off.items():
        hits = by_cname.get(fn["name"], [])
        if not hits:
            continue
        n = nodes.get(off)
        if len(hits) > 1:
            for s in hits:
                review.append(base_row(off, fn, s, f"same name as {len(hits)} WLIBS routines", "review: ambiguous"))
            continue
        s = hits[0]
        row = base_row(off, fn, s, "", "")
        a, b = map(int, row["calls_agree"].split("/"))
        level = n.level if n else "no mesh node"
        if level == "MATCH" and (b == 0 or a * 2 >= b) and "library-name" not in row["flags"]:
            row.update(evidence=f"same name as WLIBS routine {s['symbol']}; mesh MATCH; calls agree {a}/{b}",
                       confidence="MATCH")
            main.append(row)
        else:
            row.update(evidence=f"same name as WLIBS routine {s['symbol']}; mesh {level}; calls agree {a}/{b}",
                       confidence="review: check failed")
            review.append(row)

    # ReMoM's own identifications ("// MoO2  Module: bitmap  Copy_Bitmap_To_Bitmap()" under "// WZD s30p01")
    main_by_key = {r["key"]: r for r in main}
    key_by_id = {}
    for k, v in ids.items():
        parts = v.split()
        m = re.match(r"([os])(\d+)p(\d+)", parts[1]) if len(parts) > 1 else None
        if m:
            key_by_id[norm_id(parts[0], *m.groups())] = k
    for rid, name, module, where in comments:
        key = key_by_id.get(rid) if rid.startswith(code + " ") else None
        if not key:
            continue
        off = mesh.addr.parse_key(key)[1]
        fn, n = by_off.get(off), nodes.get(off)
        if not fn:
            continue
        ev = f"ReMoM {rid} ({where}) names MoO2 {(module + ' ') if module else ''}{name}"
        hits = resolve_symbol(syms, name, module)
        if len(hits) != 1:
            review.append({"ida_start": fn["linear"], "current_name": fn["name"], "moo2_name": name,
                           "moo2_module": module, "evidence": f"{ev}: {len(hits)} MoO2 routines fit",
                           "confidence": "review: unresolved", "action": "rename", "key": key,
                           "remom_id": rid, "flags": ""})
            continue
        s = hits[0]
        row = base_row(off, fn, s, ev, "")
        if not is_wlibs(s["module"]):
            row["confidence"] = "review: analogue"
            review.append(row)
            continue
        old = main_by_key.get(key)
        if old and old["moo2_symbol"] == s["symbol"]:
            old["evidence"] += f"; {ev}"
            continue
        if GUESS in where:                                 # a guess supports a pair; it never makes or breaks one
            row["confidence"] = "review: ReMoM guess"
            review.append(row)
            continue
        if old:
            for r in (main_by_key.pop(key), row):
                r["confidence"] = "review: sources disagree"
                review.append(r)
            continue
        if BLOCK_COMMENT in where:                         # one of several names mused over, not ReMoM's own tie
            row["confidence"] = "review: block comment"
            review.append(row)
            continue
        a, b = map(int, row["calls_agree"].split("/"))
        if n and n.level == "MATCH" and "library-name" not in row["flags"] and (b == 0 or a * 2 >= b):
            row.update(evidence=f"{ev}; mesh MATCH; calls agree {a}/{b}", confidence="MATCH")
            main_by_key[key] = row
        else:
            row.update(evidence=f"{ev}; mesh {n.level if n else '-'}; calls agree {a}/{b}",
                       confidence="review: check failed")
            review.append(row)
    # MAGIC: ReMoM ids are WZD's for the code both programs link; a MAGIC function built from the same mom131
    # definition as a WZD MATCH row is the same function
    for off, fn in by_off.items():
        n = nodes.get(off)
        if not n or n.level != "MATCH" or mesh.addr.key(code, off) in main_by_key:
            continue
        defs = {(e["file"], e["name"]) for e in n.edges if e["project"] == "mom131"}
        src = next((carry[d] for d in sorted(defs) if d in carry), None)
        if not src:
            continue
        s = {"symbol": src["moo2_symbol"], "cname": src["moo2_name"].split("__")[0], "module": src["moo2_module"],
             "tie": "__" in src["moo2_name"]}
        row = base_row(off, fn, s, "", "")
        row.update(moo2_name=src["moo2_name"],
                   evidence=f"same mom131 definition as {src['key']} ({src['current_name']}): {src['evidence']}",
                   confidence="MATCH", remom_id=row["remom_id"] or src["remom_id"])
        main_by_key[row["key"]] = row
    main = list(main_by_key.values())
    twice = Counter(r["moo2_symbol"] for r in main)
    for r in main:
        if twice[r["moo2_symbol"]] > 1:
            r["flags"] = (r["flags"] + " moo2-routine-twice").strip()

    # call-graph proposals: a WLIBS routine no MoM function is named after, and a MoM function named after none,
    # sharing anchored neighbours (callees and callers), mutual best
    named = {s["symbol"] for s in anchors.values()}
    callers = defaultdict(set)
    for f, cs in calls.items():
        for c in cs:
            callers[c].add(f)
    m2_callers = defaultdict(set)
    for s in wl:
        for t in m2_callees(s):
            m2_callers[t].add(s["symbol"])

    def mom_nb(name: str) -> Set[str]:
        return {anchors[x]["symbol"] for x in (calls.get(name, set()) | callers.get(name, set())) if x in anchors}

    def m2_nb(s: Dict) -> Set[str]:
        return {x for x in (m2_callees(s) | m2_callers.get(s["symbol"], set())) if x in named}

    free_m2 = [s for s in wl if s["symbol"] not in named]
    free_mom = [fn["name"] for fn in by_off.values() if fn["name"] not in anchors
                and (nodes.get(fn_by_name[fn["name"]][0]) or mesh.Node(code, 0)).cls == "game"]
    mom_sets = {m: mom_nb(m) for m in free_mom}
    best_for_m2 = {}
    for s in free_m2:
        sn = m2_nb(s)
        if len(sn) < 2:
            continue
        scored = sorted(((len(sn & ms) / len(sn | ms), m) for m, ms in mom_sets.items() if len(sn & ms) >= 2),
                        reverse=True)
        if scored and scored[0][0] >= 0.5 and (len(scored) == 1 or scored[1][0] < scored[0][0]):
            best_for_m2[s["symbol"]] = (scored[0][1], scored[0][0], len(sn & mom_sets[scored[0][1]]))
    counts = Counter(m for m, _, _ in best_for_m2.values())
    for sym, (m, score, k) in best_for_m2.items():
        if counts[m] > 1:
            continue
        off, fn = fn_by_name[m]
        review.append(base_row(off, fn, m2_by_sym[sym], f"call graph: {k} anchored neighbours shared "
                                                       f"(Jaccard {score:.2f}), mutual best", "review: call graph"))

    # moo1_130's hand / ReMoM pairs with MoO2 (game code: analogues, not shared code)
    by_remom = {v: k for k, v in ids.items()}
    for g in gold:
        if g["verdict"] != "SAME" or {g["game_a"], g["game_b"]} != {"mom", "moo2"}:
            continue
        mom_name, m2_name = (g["name_a"], g["name_b"]) if g["game_a"] == "mom" else (g["name_b"], g["name_a"])
        rid = re.search(r"\b([os]\d{3}p\d{2})\b", g["note"])
        key = by_remom.get(f"{code} {rid.group(1)}") if rid else None
        hit = fn_by_name.get(mom_name)
        if key:
            off = mesh.addr.parse_key(key)[1]
            hit = (off, by_off.get(off))
        if not hit or not hit[1]:
            continue
        s = or2_name_to_sym.get(m2_name) or or2_name_to_sym.get(m2_name + "_")
        if not s:
            continue
        off, fn = hit
        row = base_row(off, fn, s, f"moo1_130 gold.tsv SAME ({g['source']}): {g['note'][:120]}",
                       "review: analogue" if not is_wlibs(s["module"]) else "review: gold pair")
        review.append(row)
    seen = set()
    review = [r for r in review if not ((r["key"], r.get("moo2_symbol", r["moo2_name"])) in seen
              or seen.add((r["key"], r.get("moo2_symbol", r["moo2_name"]))))]
    return main, review


def moo1_rows(code: str, registry: Dict, wl: List[Dict], gold: List[Dict], mom_main: Dict[str, Dict],
              wl_all: List[Dict], comments: List[Tuple],
              mom_lineage: Dict[str, Dict]) -> Tuple[List[Dict], List[Dict], List[Dict]]:
    """ORION / STARMAP: the moo1 source name (what P6 put in the IDB) against the WLIBS routines, and moo1_130's
    MoO1 <-> MoM pairs carried to MoM's MATCH rows (review) and LINEAGE rows (LINEAGE)."""
    entry = registry["binaries"][code]
    res = mesh.build_binary(code, entry, registry, ROOT / "in" / "name-snapshots", None)
    by_off, _ = ida_index(code, entry)
    by_cname = defaultdict(list)
    for s in wl:
        by_cname[s["cname"]].append(s)
    current = {}
    for n in res["nodes"]:
        names = sorted({e["name"] for e in n.edges if e["project"] == "moo1" and e["name"]})
        cur = names[0] if names else (by_off[n.offset]["name"] if n.offset in by_off else "")
        if cur:
            current[n.offset] = (cur, n)
    in_use = Counter(c for c, _ in current.values())
    main, review = [], []
    for off, (cur, n) in current.items():
        fn = by_off.get(off)
        hits = by_cname.get(cur, [])
        if not hits:
            continue
        for s in hits:
            row = {"ida_start": fn["linear"] if fn else "", "current_name": cur,
                   "moo2_name": s["cname"] if not s["tie"] else f"{s['cname']}__{module_stem(s['module'])}",
                   "moo2_module": s["module"], "moo2_symbol": s["symbol"], "action": "same", "key": n.key,
                   "flags": "moo2-static" if s["tie"] else ""}
            if len(hits) == 1 and n.level == "MATCH" and fn:
                row.update(evidence=f"same name as WLIBS routine {s['symbol']}; mesh MATCH", confidence="MATCH")
                main.append(row)
            else:
                row.update(evidence=f"same name as {len(hits)} WLIBS routine(s); mesh {n.level}",
                           confidence="review: check failed")
                review.append(row)
    # moo1_130's own identifications ("; Simtex name Fill (MoO2 symbols, module graphics)" above Fill_Rect)
    main_by_key = {r["key"]: r for r in main}
    at_def = {(e["file"], e["name"]): (n, current[n.offset][0]) for n in res["nodes"] for e in n.edges
              if e["project"] == "moo1" and n.offset in current}
    for f, dname, name, module, where in comments:
        hit = at_def.get((f, dname))
        if not hit:
            continue
        n, cur = hit
        fn = by_off.get(n.offset)
        hits = resolve_symbol(wl_all, name, module)
        ev = f"moo1_130 source comment ({where}) names MoO2 {module} {name}"
        if not fn:
            try:
                fn = {"linear": CONVS[code].from_file(n.offset), "name": "", "_p6_create": True}
            except (ValueError, KeyError):
                fn = None
        if len(hits) != 1 or not fn:
            review.append({"ida_start": fn["linear"] if fn else "", "current_name": cur, "moo2_name": name,
                           "moo2_module": module, "action": "rename", "key": n.key, "flags": "",
                           "evidence": f"{ev}: {len(hits)} MoO2 routines fit" + ("" if fn else "; no IDA function"),
                           "confidence": "review: unresolved"})
            continue
        s = hits[0]
        mname = s["cname"] if not s["tie"] else f"{s['cname']}__{module_stem(s['module'])}"
        row = {"ida_start": fn["linear"], "current_name": cur, "moo2_name": mname, "moo2_module": s["module"],
               "moo2_symbol": s["symbol"], "action": "same" if cur == mname else "rename", "key": n.key,
               "flags": " ".join(x for x in ("moo2-static" if s["tie"] else "",
                                            "name-in-use" if cur != mname and in_use.get(mname) else "") if x)}
        old = main_by_key.get(n.key)
        if old and old["moo2_symbol"] == s["symbol"]:
            old["evidence"] += f"; {ev}"
            continue
        if old:
            for r in (main_by_key.pop(n.key), row):
                r.update(confidence="review: sources disagree", evidence=r.get("evidence") or ev)
                review.append(r)
            continue
        if fn.get("_p6_create"):
            row["flags"] = (row["flags"] + " p6-create").strip()
        if n.level == "MATCH" and is_wlibs(s["module"]):
            row.update(evidence=f"{ev}; mesh MATCH" + ("; IDA function created by P6 (not in the old dump)"
                                                        if fn.get("_p6_create") else ""), confidence="MATCH")
            main_by_key[n.key] = row
        else:
            row.update(evidence=f"{ev}; mesh {n.level}",
                       confidence="review: analogue" if not is_wlibs(s["module"]) else "review: check failed")
            review.append(row)
    main = list(main_by_key.values())

    # MoO1 <-> MoM (moo1_130 binary / hand pairs) whose MoM side is a MATCH row with another name
    if code == "ORI":
        _ORION_MOM_PAIRS[:] = orion_mom_pairs(current, by_off)
    gold = gold + _ORION_MOM_PAIRS
    game = "moo1"
    names_here = {cur: off for off, (cur, _) in current.items()}
    for g in gold:
        if g["verdict"] != "SAME" or {g["game_a"], g["game_b"]} != {"moo1", "mom"}:
            continue
        m1, mm = (g["name_a"], g["name_b"]) if g["game_a"] == game else (g["name_b"], g["name_a"])
        r = mom_main.get(mm)
        off = moo1_lookup(names_here, m1)
        if not r or off is None:
            continue
        m1 = current[off][0]
        if r["moo2_name"] == m1:
            continue
        fn = by_off.get(off)
        review.append({"ida_start": fn["linear"] if fn else "", "current_name": m1, "moo2_name": r["moo2_name"],
                       "moo2_module": r["moo2_module"], "moo2_symbol": r["moo2_symbol"], "action": "rename",
                       "key": current[off][1].key, "flags": "name-in-use" if in_use.get(r["moo2_name"]) else "",
                       "evidence": f"moo1_130 gold.tsv SAME with MoM {mm} ({g['source']}); MoM {mm} is a MATCH row",
                       "confidence": "review: via MoM"})

    # descendant pairs carried through MoM: MoO1 engine code that moo1_130 pairs with a MoM function (SAME) whose
    # MoO2 pair is LINEAGE (main() adds MoO1's own LINEAGE tests on in/moo1/<EXE>.asm)
    lineage_rows = []
    m1_file = {off: next((e["file"] for e in n.edges if e["project"] == "moo1"), "") for off, (_, n) in current.items()}
    for g in gold:
        if g["verdict"] != "SAME" or {g["game_a"], g["game_b"]} != {"moo1", "mom"}:
            continue
        m1, mm = (g["name_a"], g["name_b"]) if g["game_a"] == game else (g["name_b"], g["name_a"])
        r = mom_lineage.get(mm)
        off = moo1_lookup(names_here, m1)
        if not r or off is None or not m1_file.get(off, "").startswith("src/engine/"):
            continue
        m1 = current[off][0]
        fn = by_off.get(off)
        lineage_rows.append({
            "ida_start": fn["linear"] if fn else "", "current_name": m1, "moo2_name": r["moo2_name"],
            "moo2_module": r["moo2_module"], "moo2_symbol": r["moo2_symbol"],
            "action": "same" if m1 == r["moo2_name"] else "rename", "key": current[off][1].key,
            "flags": "name-in-use" if m1 != r["moo2_name"] and in_use.get(r["moo2_name"]) else "",
            "remom_id": "", "calls_agree": "",
            "evidence": f"library: moo1 {m1_file[off]}; moo1_130 gold.tsv SAME with MoM {mm} ({g['source']}); "
                        f"MoM {mm} is LINEAGE with MoO2 {r['moo2_symbol']}: {r['evidence']}",
            "confidence": "LINEAGE"})
    taken = {(x["key"], x["moo2_symbol"]) for x in lineage_rows}
    review = [x for x in review if (x["key"], x.get("moo2_symbol")) not in taken]
    # current_name is the IDB's name: the moo1 source name P6 wrote, or the MoO2 name once the name-sync session
    # applied the rename (Part E, 2026-12-02); the matching above runs on the moo1 source names
    ida_names = Counter(fn["name"] for fn in by_off.values())
    for x in main + review + lineage_rows:
        fn = by_off.get(mesh.addr.parse_key(x["key"])[1]) if x.get("key") else None
        if not fn or not fn["name"]:
            continue
        x["current_name"] = fn["name"]
        x["action"] = "same" if fn["name"] == x["moo2_name"] else "rename"
        flags = [f for f in x.get("flags", "").split() if f != "name-in-use"]
        if fn["name"] != x["moo2_name"] and ida_names.get(x["moo2_name"]):
            flags.append("name-in-use")
        x["flags"] = " ".join(flags)
    return main, review, lineage_rows


def one_to_one(main: List[Dict], review: List[Dict]) -> Tuple[List[Dict], List[Dict]]:
    """A MATCH row must be one-to-one: one function per MoO2 routine (when several claim it, only one already called
    by its name stays) and a name no other function in the IDB has. The rest go to review. ReMoM points variants at
    the routine they were copied from (Clipped_Fill, City_Screen_Allocate_First_Block -> Fill, Allocate_First_Block):
    a lineage, not a name."""
    groups = defaultdict(list)
    for r in main:
        r["flags"] = " ".join(f for f in r["flags"].split() if f != "moo2-routine-twice")
        groups[r["moo2_symbol"]].append(r)
    keep = []
    for rows in groups.values():
        same = [r for r in rows if r["action"] == "same"]
        winners = same if len(rows) > 1 and len(same) == 1 else (rows if len(rows) == 1 else [])
        for r in rows:
            if len(rows) > 1:
                r["flags"] = (r["flags"] + " moo2-routine-twice").strip()
            if r in winners and "name-in-use" not in r["flags"].split():
                keep.append(r)
            else:
                r["confidence"] = "review: not one-to-one"
                review.append(r)
    return keep, review


def accepted_symbol(a: Dict, functions, wl: List[Dict]) -> Tuple[Optional[str], Optional[Dict]]:
    """An accepted row's function (its name before or after the rename, whichever the IDB has) and MoO2 routine
    (by C name, and module when the row gives one), or None where either is missing or not unique."""
    cur = next((n for n in (a["ida_name_before"], a["moo2_name"]) if n in functions), None)
    mod = a.get("moo2_module", "")
    sym = [s for s in wl if s["cname"] == a["moo2_name"] and (not mod or s["module"].lower() == mod.lower())]
    return cur, (sym[0] if len(sym) == 1 else None)


def accepted_candidates(exe: str, accepted: List[Dict], functions, wl: List[Dict]) -> List[Tuple[str, str, str]]:
    """The accepted pairs of one EXE as LINEAGE candidates (function name, MoO2 symbol, where from), so the tests
    run on them too."""
    out = []
    for a in accepted:
        if a["exe"] == exe and a["status"] == "accepted":
            cur, s = accepted_symbol(a, functions, wl)
            if cur and s:
                out.append((cur, s["symbol"], f"accepted list ({a.get('reviewed') or '-'})"))
    return out


def displace_by_accepted(exe: str, m: List[Dict], r: List[Dict], accepted: List[Dict], functions,
                         wl: List[Dict]) -> Tuple[List[Dict], List[Dict]]:
    """A MATCH row for a function that an accepted pair gives another routine moves to review ("review: replaced by
    accepted"), before the LINEAGE tests, so they test the accepted pair against the remaining pairs."""
    to = {}
    for a in accepted:
        if a["exe"] == exe and a["status"] == "accepted":
            cur, s = accepted_symbol(a, functions, wl)
            if cur and s:
                to[functions[cur][0]] = s["symbol"]
    keep = []
    for x in m:
        if x.get("key") in to and x.get("moo2_symbol") != to[x["key"]]:
            r.append({**x, "confidence": "review: replaced by accepted",
                      "evidence": f"{x['evidence']}; lineage-accepted.tsv pairs this function with another routine"})
        else:
            keep.append(x)
    return keep, r


def apply_accepted(exe: str, lin: List[Dict], accepted: List[Dict], applied: Set,
                   functions: Dict[str, Tuple[str, str]], wl: List[Dict],
                   failed: Optional[Dict[Tuple[str, str], str]] = None) -> List[Dict]:
    """The descendant pairs a person accepted (in/moo2-names/lineage-accepted.tsv, status "accepted"), as rows for
    the main table: applied like MATCH rows. A pair is found by its exe, the function's name (before or after the
    rename: `functions` maps a current IDA name to (key, ida_start)) and the MoO2 name. The LINEAGE row becomes
    "LINEAGE accepted"; a pair the tests did not propose is applied all the same (the person's review is the
    authority), flagged lineage-not-proposed, with the tests' results from `failed` when they ran on it."""
    out = []
    for a in accepted:
        if a["exe"] != exe or a["status"] != "accepted":
            continue
        k = (exe, a["ida_name_before"], a["moo2_name"])
        names = {a["ida_name_before"], a["moo2_name"]}
        why = f"accepted ({a.get('reviewed') or '-'}): {a.get('evidence', '')}"
        hit = next((r for r in lin if r["current_name"] in names and r["moo2_name"] == a["moo2_name"]), None)
        if hit:
            hit["confidence"] = "LINEAGE accepted"
            hit["evidence"] = f"{why}; tests: {hit['evidence']}"
            out.append(dict(hit))
            applied.add(k)
            continue
        cur, s = accepted_symbol(a, functions, wl)
        if not cur or not s:
            continue
        key, start = functions[cur]
        tests = (failed or {}).get((cur, s["symbol"]), "the LINEAGE tests did not run on it (the routine is already paired)")
        row = {"ida_start": start, "current_name": cur, "moo2_name": a["moo2_name"], "moo2_module": s["module"],
               "moo2_symbol": s["symbol"], "evidence": f"{why}; {tests}",
               "confidence": "LINEAGE accepted", "action": "same" if cur == a["moo2_name"] else "rename",
               "remom_id": a.get("remom_id", ""), "calls_agree": "", "flags": "lineage-not-proposed", "key": key}
        lin.append(row)
        out.append(dict(row))
        applied.add(k)
    return out


def mark_rejected(exe: str, lin: List[Dict], accepted: List[Dict]) -> List[Dict]:
    """A proposal (LINEAGE) that a reviewer rejected in lineage-accepted.tsv (status "rejected") is kept in the
    lineage table as "LINEAGE rejected", so it is not offered again and not carried to MoO1 (2026-12-11)."""
    rejected = {(a["ida_name_before"], a["moo2_name"]): a for a in accepted
                if a["exe"] == exe and a["status"] == "rejected"}
    for x in lin:
        a = rejected.get((x["current_name"], x["moo2_name"]))
        if a and x["confidence"] == "LINEAGE":
            x["confidence"] = "LINEAGE rejected"
            x["evidence"] = f"rejected ({a.get('reviewed', '')}): {a.get('evidence', '')}; " + x["evidence"]
    return lin


def orion_mom_pairs(current: Dict, by_off: Dict) -> List[Dict]:
    """moo1_130's ORION <-> MoM byte matches (re/orion_mom_match.tsv: `orion` seg:off in the 0x1000-based frame,
    `mom` "WIZARDS 1584:000a"), as gold.tsv-style SAME rows by name: the moo1 source name at the ORION address, the
    MoM IDB name at the MoM address."""
    if not ORION_MOM_MATCH.is_file():
        return []
    m1_at = {}
    for off, (cur, _) in current.items():
        fn = by_off.get(off)
        if fn and fn.get("linear"):
            m1_at[int(fn["linear"], 16)] = cur
    mom_at = {}
    for exe in ("WIZARDS", "MAGIC"):
        d = json.loads((ROOT / "in" / f"{exe}.idb.ida55-functions.json").read_text(encoding="utf-8"))
        mom_at[exe] = {int(f["start_linear"], 16): f["name"] for f in d["functions"] if f.get("start_linear")}
    out = []
    for row in mesh.read_tsv(ORION_MOM_MATCH):
        if row.get("how") not in ORION_MOM_HOW or not row.get("mom"):
            continue
        seg, o = (int(v, 16) for v in row["orion"].split(":"))
        exe, mseg_off = row["mom"].split()
        mseg, mo = (int(v, 16) for v in mseg_off.split(":"))
        m1 = m1_at.get(seg * 16 + o - 0x10000)            # the named 1.3 IDB is at paragraph 0
        mm = mom_at.get(exe, {}).get(mseg * 16 + mo)
        if m1 and mm:
            out.append({"game_a": "moo1", "name_a": m1, "game_b": "mom", "name_b": mm, "verdict": "SAME",
                        "source": f"orion_mom_match {row['how']} {row.get('ratio', '')} (ORION {row['orion']})",
                        "note": ""})
    return out


def moo1_renames() -> Dict[str, str]:
    """moo1_130 re/name_map.tsv: old name -> its latest new name (renames chained in file order)."""
    if not MOO1_NAME_MAP.is_file():
        return {}
    out: Dict[str, str] = {}
    for r in mesh.read_tsv(MOO1_NAME_MAP):
        if r.get("kind", "function") != "function":
            continue
        for k, v in list(out.items()):
            if v == r["old_name"]:
                out[k] = r["new_name"]
        out[r["old_name"]] = r["new_name"]
    return out


_MOO1_RENAMES: Dict[str, str] = {}


def moo1_lookup(names_here: Dict[str, int], name: str):
    """The offset of a moo1_130 name from gold.tsv: as written, else as moo1_130 renamed it."""
    if name in names_here:
        return names_here[name]
    if not _MOO1_RENAMES:
        _MOO1_RENAMES.update(moo1_renames())
    new = _MOO1_RENAMES.get(name)
    return names_here.get(new) if new else None


def read_gold() -> List[Dict]:
    """moo1_130's cross-game answer key (comment lines skipped)."""
    if not GOLD.is_file():
        return []
    lines = [l for l in GOLD.read_text(encoding="utf-8").splitlines() if l and not l.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def main() -> int:
    """Build all five tables."""
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    syms, or2 = moo2_symbols(registry)
    set_wlibs_dirs(syms)
    wl = [s for s in syms if is_wlibs(s["module"])]
    # ORION2.asm names -> symbols, by address. The .asm is an IDA export of the database before P6 (2026-12-02 it was
    # replaced by the P6 result, which renamed 1710 functions), so its names are the old ones: in/moo2/
    # ORION2.asm-names.tsv gives each one's linear address (from the pre-P6 dump, an auto name's hex, or the debug
    # symbol of that name), and the mesh's file offsets give the symbol there.
    sym_at = {s["node"].offset: s for s in syms}
    name_to_sym: Dict = {"_by_sym": defaultdict(list)}
    or2_layout = load_layout(resolve(registry["binaries"]["OR2"]["path"]))
    for r in mesh.read_tsv(ROOT / "in" / "moo2" / "ORION2.asm-names.tsv"):
        try:
            off = or2_layout.to_file(("le", int(r["linear"], 16)))
        except ValueError:
            continue
        if off in sym_at:
            name_to_sym[r["name"]] = sym_at[off]
            name_to_sym["_by_sym"][sym_at[off]["symbol"]].append(r["name"])
    for s in syms:
        name_to_sym.setdefault(s["symbol"], s)
        name_to_sym.setdefault(s["cname"], s)
    m2calls = call_graph(OR2_ASM, PROC_OR2) if OR2_ASM.is_file() else {}
    gold = read_gold()
    summary = []
    m, r = orion2_rows(syms, or2, registry)
    write(m, OUT / "ORION2.moo2-names.tsv")
    write(r, OUT / "ORION2.moo2-names.review.tsv")
    summary.append(("ORION2", m, r, []))
    mom_main_by_name = {}
    mom_lineage_by_name: Dict[str, Dict] = {}
    edges = ROOT / "out" / "function-mesh" / "mesh" / "edges.tsv"
    rc = remom_counterparts(Path(registry["projects"]["remom"]["root"]), edges, syms)
    accepted = lineage.read_accepted(OUT / lineage.LINEAGE_ACCEPTED)
    applied = set()
    edge_rows = mesh.read_tsv(edges)
    carry: Dict = {}
    for code in ("WZD", "MGC"):
        exe = EXES[code]
        m, r = mom_rows(code, registry, wl, m2calls, name_to_sym, gold, edges, syms, rc, carry)
        m, r = one_to_one(m, r)
        by_off, used = ida_index(code, registry["binaries"][code])
        remom_file = {}
        for e in edge_rows:
            if e["binary"] == code and e["project"] == "remom" and e["kind"] in ("marker", "marker-todo", "name"):
                remom_file.setdefault(e["key"], e["file"])
        functions = {fn["name"]: (mesh.addr.key(code, off), fn["linear"]) for off, fn in by_off.items()}
        m, r = displace_by_accepted(exe, m, r, accepted, functions, wl)
        failed: Dict = {}
        lin = lineage.mom_lineage(
            exe, m, r, ROOT / "in" / f"{exe}.asm", PROC_MOM, OR2_ASM, PROC_OR2, name_to_sym, syms,
            {fn["name"]: (off, fn) for off, fn in by_off.items()}, lambda off, c=code: mesh.addr.key(c, off),
            remom_file, remom_ids(edges), is_wlibs, module_stem, used, library_names(exe)[1],
            extra=accepted_candidates(exe, accepted, functions, wl), failed_out=failed)
        acc = apply_accepted(exe, lin, accepted, applied, functions, wl, failed)
        done = {(x["key"], x["moo2_symbol"]) for x in acc}
        m, r = one_to_one(m + acc, [x for x in r if (x["key"], x.get("moo2_symbol")) not in done])
        if code == "WZD":
            carry = {d: x for x in m for d in x.get("_defs", [])}
        lin = mark_rejected(exe, lin, accepted)
        mom_main_by_name.update({x["current_name"]: x for x in m})
        mom_lineage_by_name.update({x["current_name"]: x for x in lin if x["confidence"] == "LINEAGE"})
        write(m, OUT / f"{exe}.moo2-names.tsv")
        write(r, OUT / f"{exe}.moo2-names.review.tsv")
        write(lin, OUT / f"{exe}.moo2-names.lineage.tsv")
        summary.append((exe, m, r, lin))
    moo1_root = Path(registry["projects"]["moo1"]["root"])
    mc = moo1_comments(moo1_root, mesh.read_tsv(ROOT / "in" / "name-snapshots" / "moo1" / "moo1_c_functions.tsv"))
    for code in ("ORI", "STM"):
        exe = EXES[code]
        m, r, carried = moo1_rows(code, registry, wl, gold, mom_main_by_name, syms, mc, mom_lineage_by_name)
        m, r = one_to_one(m, r)
        by_off, used = ida_index(code, registry["binaries"][code])
        m1_file = {}
        for e in edge_rows:
            if e["binary"] == code and e["project"] == "moo1" and e["file"]:
                m1_file.setdefault(e["key"], e["file"])
        # MoO1's own tests (in/moo1/<EXE>.asm, an IDA export of the named 1.3 IDB), then the pairs carried through MoM
        functions = {fn["name"]: (mesh.addr.key(code, off), fn["linear"]) for off, fn in by_off.items()}
        m, r = displace_by_accepted(exe, m, r, accepted, functions, wl)
        failed = {}
        extra = accepted_candidates(exe, accepted, functions, wl) + [
            (x["current_name"], x["moo2_symbol"], "moo1_130 gold pair carried through MoM") for x in carried]
        lin = lineage.mom_lineage(
            exe, m, r, ROOT / "in" / "moo1" / f"{exe}.asm", PROC_OR2, OR2_ASM, PROC_OR2, name_to_sym, syms,
            {fn["name"]: (off, fn) for off, fn in by_off.items()}, lambda off, c=code: mesh.addr.key(c, off),
            m1_file, {}, is_wlibs, module_stem, used, library_names(exe)[1], "src/engine/", "moo1_130",
            extra=extra, failed_out=failed)
        tested = {(x["key"], x["moo2_symbol"]): x for x in lin}
        for x in carried:
            k = (x["key"], x["moo2_symbol"])
            if k in tested:
                tested[k]["evidence"] += f"; also carried: {x['evidence']}"
            else:
                lin.append(x)
        acc = apply_accepted(exe, lin, accepted, applied, functions, wl, failed)
        done = {(x["key"], x["moo2_symbol"]) for x in acc}
        m, r = one_to_one(m + acc, [x for x in r if (x["key"], x.get("moo2_symbol")) not in done])
        lin = mark_rejected(exe, lin, accepted)
        write(m, OUT / f"{exe}.moo2-names.tsv")
        write(r, OUT / f"{exe}.moo2-names.review.tsv")
        write(lin, OUT / f"{exe}.moo2-names.lineage.tsv")
        summary.append((exe, m, r, lin))
    for a in accepted:
        if a["status"] == "accepted" and (a["exe"], a["ida_name_before"], a["moo2_name"]) not in applied:
            print(f"lineage-accepted.tsv: {a['exe']} {a['ida_name_before']} -> {a['moo2_name']}: no such function "
                  f"or routine now; not applied")
    print(f"ORION2: MATCH {len(summary[0][1])}, review {len(summary[0][2])}")
    for exe, m, r, lin in summary[1:]:
        print(f"{exe}: MATCH {len(m)} ({Counter(x['action'] for x in m)}), LINEAGE {len(lin)} "
              f"({Counter(x['confidence'] for x in lin)}), review {len(r)} ({Counter(x['confidence'] for x in r)}); "
              f"flags {Counter(f for x in m + r for f in x['flags'].split())}")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
