"""P3-P5: the function mesh. Binary function nodes (one per function start, keyed "<BIN>@<file offset>"), source
function nodes (the P2 voted lists), and typed edges between them; then a confidence level per binary function and
coverage per project (FUNCTION_MESH_PLAN.md).

Binary side, per binary (function_mesh/registry.json):
  ida      every IDA function start (dump), with IDA's segment giving the class
  ghidra   every Ghidra functions.tsv start
  map      every linker-map public in a CODE-class segment or an overlay
Source side:
  link     a map public whose name (less TLINK's leading "_") is a definition in the link project's files for this
           program. "match" instead of "link" when the link project's rebuilt EXE is byte-identical to the target:
           then that source compiles to exactly these bytes.
  marker   a ReMoM procedure id ("// WZD o076p01") placed on an IDA procedure (remom_name_sync.remom_functions);
           "marker-todo" when the id has no code yet.

Levels (most severe first wins):
  CONFLICT  sources disagree: one name maps to several definitions, a ReMoM id claimed twice, or a start one tool
            puts strictly inside another tool's function
  MATCH     a "match" edge, and at least one disassembler starts a function there
  LINKED    a "link" edge (rebuild not byte-identical)
  CARRIED   (MoM releases) a "same" edge: bytes identical to a 1.31 function, whose source edges are carried over
  ADAPTED   (MoM releases) a "near" or "changed" edge: matched to a 1.31 function whose code differs here
  AGREED    at least two independent evidence classes, one of them a source edge
  HOLE      class "game", seen by a tool, no source edge from any project
  SINGLE    one evidence class only
Classes: game, borland-rtl (seg000), ail (_AIL_), overlay-manager (_OVRTEXT_), overlay-thunk (stubNNN); HOLE counts
only "game"."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from function_mesh import addr
from function_mesh.exe_layout import load_layout
from function_mesh.p0_check import ida_converter, read_map_publics, read_tsv_starts, resolve

DISASSEMBLERS = ("ida", "ghidra")
SIGNIFICANT = 32                    # Borland C++ 3.1 identifier significance (-i32); TLINK writes no more
# Borland VROOMM's own segments: _OVRTEXT_ (CODE) and the OVRINFO-class ones, which also hold code (__BootHandler
# in _VDISKSEG_)
OVERLAY_MANAGER_SEGMENTS = {"_OVRTEXT_", "_VDISKSEG_", "_EMSSEG_", "_EXTSEG_", "_STUB_", "_OVRDATA_", "_EXEINFO_"}
CODE_CLASSES = {"CODE", "OVRINFO"}
LEVELS = ("CONFLICT", "MATCH", "LINKED", "CARRIED", "ADAPTED", "AGREED", "HOLE", "SINGLE")
# A MoM release's function against 1.31's (out/release-maps, run_release_maps.py): the release map's status ->
# the edge kind it gives. "same": identical bytes and relocations; "near": the same code with other operands,
# relocations or small patches; "changed": different code matched to the 1.31 function. absorbed / label-only /
# not-found / unplaced have no release function; new-in-release has no 1.31 function.
RELEASE_KINDS = {"same": "same", "operands-differ": "near", "patched": "near", "relocation-only": "near",
                 "changed": "changed", "rewritten": "changed", "replaced": "changed", "needs-review": "changed"}
COVER_KINDS = ("match", "link", "same", "near", "changed", "marker", "name", "marker-todo")
MAP_SEGMENT = re.compile(r"^\s*([0-9A-F]{5})H\s+([0-9A-F]{5})H\s+[0-9A-F]{5}H\s+(\S+)\s+(\S+)\s*$")


@dataclass
class Node:
    """One binary function start."""
    binary: str
    offset: int
    cls: str = "game"
    names: Dict[str, str] = field(default_factory=dict)        # tool -> name there
    edges: List[Dict] = field(default_factory=list)            # source edges
    conflicts: List[str] = field(default_factory=list)
    level: str = ""
    note: str = ""                                             # why a class was given
    module: str = ""                                           # debug-info module (MoO2)

    @property
    def key(self) -> str:
        """The mesh key."""
        return addr.key(self.binary, self.offset)


def read_tsv(path: Path) -> List[Dict[str, str]]:
    """A TSV with a header row."""
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def map_code_ranges(path: Path) -> List[Tuple[int, int, str, str]]:
    """(start, stop, name, class) of the resident segments in a TLINK .MAP's segment list (image offsets)."""
    out = []
    for line in path.read_text(encoding="latin-1").splitlines():
        m = MAP_SEGMENT.match(line)
        if m:
            out.append((int(m.group(1), 16), int(m.group(2), 16), m.group(3), m.group(4)))
        elif out and "Publics by" in line:
            break
    return out


def ida_segment(conv, layout, off: int) -> str:
    """Name of the IDA segment holding a file offset, for classing."""
    try:
        loc = layout.from_file(off)
    except ValueError:
        return ""
    if isinstance(conv, addr.IdaMz):
        if loc[0] == "ovl":
            return conv.stub_ovr[loc[1]][1]
        seg = conv.segment_at(loc[1] + addr.IDA_BASE * 16)
        return seg[3] if seg else ""
    try:
        return conv.from_loc(loc).split(":")[0]
    except (ValueError, KeyError):
        return ""


def class_of(segment: str) -> str:
    """Function class from its IDA segment."""
    if segment.startswith("stub"):
        return "overlay-thunk"
    if segment == "seg000":
        return "borland-rtl"
    if segment == "_AIL_":
        return "ail"
    if segment in OVERLAY_MANAGER_SEGMENTS:
        return "overlay-manager"
    return "game"


def map_class(segments: List[Tuple[int, int, str, str]], layout, off: int) -> str:
    """Function class from the linker map's resident segment holding a file offset (overlays are game code):
    _TEXT = C0 + RTL, AIL_TEXT / _AIL_ = AIL, _OVRTEXT_ and OVRINFO-class = overlay manager."""
    try:
        loc = layout.from_file(off)
    except ValueError:
        return "game"
    if loc[0] != "res":
        return "game"
    for start, stop, name, cls in segments:
        if start <= loc[1] <= stop:
            if name == "_TEXT":
                return "borland-rtl"
            if name in ("AIL_TEXT", "_AIL_"):
                return "ail"
            if name in OVERLAY_MANAGER_SEGMENTS or cls.upper() == "OVRINFO":
                return "overlay-manager"
            return "game"
    return "game"


def module_at(ranges: List[Tuple[int, int, str]], off: int) -> str:
    """The debug-info module whose code range holds a file offset, or ""."""
    found = ""
    for start, end, module in ranges:
        if start > off:
            break
        if off < end:
            found = module
    return found


def module_class(module: str) -> str:
    """Class from a Watcom debug-info module path: Miles AIL (R:\\NET\\LIBS\\AIL), the Watcom C library (bare module
    names, cstrt386), other libraries (relative paths), SimTex game / engine code (drive paths)."""
    m = module.replace("/", "\\").upper()
    if "\\AIL\\" in m:
        return "ail"
    if not m:
        return "game"
    if "\\" not in m and ":" not in m:
        return "watcom-rtl"
    if not re.match(r"^[A-Z]:\\", m):
        return "library"
    return "game"


def module_source(module: str) -> str:
    """The project-relative src/ file of a debug-info module: drive dropped ("L:\\MOX\\MOX.C" -> src/MOX/MOX.C);
    "" when it is not a drive path."""
    m = re.match(r"^[A-Za-z]:\\(.*)$", module)
    return "src/" + m.group(1).replace("\\", "/") if m else ""


def program_membership(project: str, binary: str, root: Path):
    """A predicate: is this project-relative source file part of this binary's program?"""
    if project == "mom131":
        from mom131_name_sync.programs import program_files
        files = program_files(root).get(binary, set())
        return lambda f: f in files
    if project == "moo1":
        own = {"ORI": "src/orion/", "STM": "src/starmap/"}.get(binary, "")
        other = {"ORI": "src/starmap/", "STM": "src/orion/"}.get(binary, "")
        return lambda f: f.startswith(own) or not f.startswith(other)
    return lambda f: True


def sha256(path: Path) -> str:
    """sha256 of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_binary(code: str, entry: Dict, registry: Dict, snap_root: Path, remom_rows: Optional[List[Dict]]) -> Dict:
    """All nodes and edges of one binary; returns {"nodes": [...], "unplaced": {...}, "facts": {...}}."""
    exe_path = resolve(entry["path"])
    layout = load_layout(exe_path)
    nodes: Dict[int, Node] = {}
    facts: Dict = {"binary": code, "exe": entry["exe"]}

    def node(off: int) -> Node:
        if off not in nodes:
            nodes[off] = Node(code, off)
        return nodes[off]

    # --- IDA: starts, extents, classes
    ida_conv, extents = None, []
    dump_path = resolve(entry.get("ida_dump"))
    if dump_path and dump_path.is_file():
        dump = json.loads(dump_path.read_text(encoding="utf-8"))
        ida_conv = ida_converter(layout, dump, exe_path)
        for fn in dump["functions"]:
            off = ida_conv.to_file(fn["start_ea"])
            n = node(off)
            n.names["ida"] = fn["name"]
            for ch in fn.get("chunks") or []:
                start = ida_conv.to_file(ch["start"])
                extents.append((start, start + int(ch.get("size") or 0), off))
    extents.sort()

    # --- Ghidra
    gpath, mpath = resolve(entry.get("ghidra_functions")), resolve(entry.get("ghidra_flat_map"))
    if gpath and gpath.is_file() and mpath and mpath.is_file():
        gconv = addr.GhidraFlat(layout, json.loads(mpath.read_text(encoding="utf-8")))
        for row in read_tsv_starts(gpath):
            node(gconv.to_file(row["entry"])).names["ghidra"] = row["name"]
    elif gpath and gpath.is_file() and layout.kind == "le":
        # moo2's Ghidra image is the LE flattened at its link bases (tools/le_flat.py): addresses are linear
        lconv = addr.LeLinear(layout)
        for row in read_tsv_starts(gpath):
            try:
                node(lconv.to_file(row["entry"].split(":")[-1])).names["ghidra"] = row["name"]
            except ValueError:
                pass

    # --- linker map: code publics
    map_publics: List[Tuple[int, str]] = []
    map_segments: List[Tuple[int, int, str, str]] = []
    lpath = resolve(entry.get("linker_map"))
    if lpath and lpath.is_file() and layout.kind == "mz-fbov":
        tconv = addr.TlinkMap(layout)
        map_segments = map_code_ranges(lpath)
        code_ranges = [(a, b) for a, b, _n, cls in map_segments if cls.upper() in CODE_CLASSES]
        for p in read_map_publics(lpath):
            loc = tconv.to_loc(p["addr"])
            if loc[0] == "res" and not any(a <= loc[1] <= b for a, b in code_ranges):
                continue                                   # a data public
            off = tconv.to_file(p["addr"])
            n = node(off)
            n.names.setdefault("map", p["name"])
            map_publics.append((off, p["name"]))

    # --- debug symbols (LE, MoO2): every routine of the original incl. statics, with its module; they play the map's
    # part ("map" tool), and the module gives the class and the source file
    symbols: List[Tuple[int, str, str]] = []
    module_ranges: List[Tuple[int, int, str]] = []
    spath = resolve(entry.get("debug_names"))
    if spath and spath.is_file() and layout.kind == "le":
        for line in spath.read_text(encoding="utf-8").splitlines():
            f = line.split("\t")
            if len(f) < 6 or f[2] != "code":
                continue
            try:
                off = layout.to_file(("le", int(f[0], 16)))
            except ValueError:
                continue
            sym = nodes.setdefault(off, Node(code, off))
            sym.names.setdefault("map", f[5])
            sym.module = sym.module or f[4]
            symbols.append((off, f[1], f[4]))
        mpath2 = spath.with_name(spath.name.replace("debug-names", "debug-modules"))
        if mpath2.is_file():
            for line in mpath2.read_text(encoding="utf-8").splitlines():
                f = line.split("\t")
                try:
                    a = layout.to_file(("le", int(f[0], 16)))
                except (ValueError, IndexError):
                    continue
                module_ranges.append((a, a + int(f[1]), f[2]))
            module_ranges.sort()

    # --- classes: IDA's segment name where it is telling, else the linker map's segment (MoO1's IDBs leave the
    # overlay manager in an unnamed segNNN; the MAP calls it _OVRTEXT_), else the debug-info module
    for n in nodes.values():
        n.cls = class_of(ida_segment(ida_conv, layout, n.offset)) if ida_conv and layout.kind != "le" else "game"
        if n.cls == "game" and map_segments:
            n.cls = map_class(map_segments, layout, n.offset)
        if module_ranges:
            n.cls = module_class(module_at(module_ranges, n.offset))
        # Watcom register-call routines end in "_"; a "_name" code symbol no disassembler starts is data placed in
        # the code segment (__based(__segname("_CODE")) arrays such as _main_palette_player_colors)
        if symbols and set(n.names) == {"map"} and not n.names["map"].endswith("_"):
            n.cls = "data-in-code"
    complete_symbols = bool(map_segments) or bool(entry.get("symbols_complete") and symbols)

    # --- tool disagreement: a start strictly inside another tool's function. With a linker map, a start the map
    # has no public for is a disassembler fragment (Ghidra's switch-case / jump-table blocks, caseD_0, FUN_...), not
    # a function: class "fragment". With a map public there, IDA's boundary is wrong: a conflict.
    for n in nodes.values():
        if "ida" in n.names or n.cls != "game":
            continue
        for start, end, owner in extents:
            if start > n.offset:
                break
            if start < n.offset < end:
                inside = f"{nodes[owner].names.get('ida', '?')} ({addr.key(code, owner)})"
                if complete_symbols and "map" not in n.names:
                    n.cls = "fragment"
                    n.conflicts = []
                    n.note = f"inside IDA {inside}, no map public"
                else:
                    n.conflicts.append(f"mid-function: {'/'.join(sorted(n.names))} start inside IDA {inside}")
                break

    # --- link / match edges
    unplaced: Dict[str, List[str]] = {}
    link_project = entry.get("link_project")
    if link_project and map_publics:
        root = Path(registry["projects"][link_project]["root"])
        member = program_membership(link_project, code, root)
        # Borland keeps 32 significant characters (-i32): the MAP's "_City_Screen_Add_Fields_Productio" is
        # City_Screen_Add_Fields_Production_Window. Key definitions by their public spelling, truncated.
        # identifier significance of the project's build (registry "identifier_significance"; moo1_130 builds with
        # -i40 since 2026-12-16, so its maps carry names up to 40 characters)
        sig = int(entry.get("identifier_significance", SIGNIFICANT))
        defs = defaultdict(list)
        for r in read_tsv(snap_root / link_project / f"{link_project}_c_functions.tsv"):
            if "if0" not in r["flags"] and member(r["file"]):
                defs[("_" + r["name"])[:sig]].append(r)
                defs[r["name"][:sig]].append(r)
        # the rebuilt EXE when it is on disk, else the sha256 recorded when it was built (moo1's links clear each
        # other's output: in/moo1/rebuild.manifest.json)
        rebuild = resolve(entry.get("rebuild_exe"))
        rebuilt = sha256(rebuild) if rebuild and rebuild.is_file() else entry.get("rebuild_sha256")
        identical = rebuilt == entry["sha256"]
        facts["rebuild_identical"] = identical
        kind = "match" if identical else "link"
        used = set()
        for off, public in map_publics:
            # a public with "_" is a C name (or a model-C PROC); without, a pascal / plain assembly name
            hits = list({(h["file"], h["line"]): h for h in defs.get(public[:sig], [])}.values())
            if not hits:
                continue
            n = nodes[off]
            if len(hits) > 1:
                n.conflicts.append(f"{link_project}: {public} matches {len(hits)} definitions: " +
                                   ", ".join(f"{h['file']}:{h['line']}" for h in hits))
            for h in hits:
                used.add((h["file"], h["name"], h["line"]))
                n.edges.append({"project": link_project, "kind": kind, "file": h["file"], "name": h["name"],
                                "line": h["line"], "evidence": f"map public {public}"})
        unplaced[link_project] = sorted({f"{r['file']}:{r['line']} {r['name']}" for rs in defs.values() for r in rs
                                         if (r["file"], r["name"], r["line"]) not in used})

    # --- ReMoM marker edges
    marker_project = entry.get("marker_project")
    if marker_project and remom_rows is not None and ida_conv is not None:
        claimed = Counter()
        for r in remom_rows:
            if r["exe"] != code or not r["ida_address"]:
                continue
            off = ida_conv.to_file(r["ida_address"])
            n = node(off)
            if not r["function"]:
                n.edges.append({"project": marker_project, "kind": "marker-todo", "file": r["file"], "name": "",
                                "line": r["line"], "evidence": f"{r['id']} (no code yet)"})
                continue
            claimed[off] += 1
            n.edges.append({"project": marker_project, "kind": "marker", "file": r["file"], "name": r["function"],
                            "line": r["line"], "evidence": f"{r['id']} {r['evidence']}"})
            if r["evidence"].endswith("?"):
                n.conflicts.append(f"{marker_project}: {r['id']} {r['function']} is claimed by another id "
                                   f"({r['evidence']})")
        facts["remom_rows_unplaced"] = sum(1 for r in remom_rows if r["exe"] == code and not r["ida_address"])
        # weaker: no id here, but a ReMoM definition carries the node's mom131 or IDA name (MAGIC's shared code is
        # tagged with WZD ids only)
        by_name = defaultdict(list)
        for r in read_tsv(snap_root / marker_project / f"{marker_project}_c_functions.tsv"):
            if "if0" not in r["flags"]:
                by_name[r["name"]].append(r)
        for n in nodes.values():
            if any(e["project"] == marker_project for e in n.edges):
                continue
            wanted = {e["name"] for e in n.edges if e["name"]} | ({n.names["ida"]} if "ida" in n.names else set())
            hits = [r for w in sorted(wanted) for r in by_name.get(w, [])]
            if len(hits) == 1:
                h = hits[0]
                n.edges.append({"project": marker_project, "kind": "name", "file": h["file"], "name": h["name"],
                                "line": h["line"], "evidence": "same name, no procedure id"})

    # --- debug-symbol link edges (MoO2): the symbol's module file + C name is a definition of the link project.
    # "match" for a module in src/RECOVERED.txt once moo2's full-EXE identity check has passed here (registry
    # "identity_verified": the 76 compiled modules linked in place of their stand-ins give the official EXE);
    # "link" otherwise.
    if symbols and link_project:
        facts["rebuild_identical"] = bool(entry.get("identity_verified"))
        root = Path(registry["projects"][link_project]["root"])
        defs = defaultdict(list)
        for r in read_tsv(snap_root / link_project / f"{link_project}_c_functions.tsv"):
            if "if0" not in r["flags"]:
                defs[(r["file"].lower(), r["name"])].append(r)
        recovered_path = resolve(entry.get("recovered_modules"))
        recovered = {l.strip().lower() for l in recovered_path.read_text(encoding="utf-8").splitlines()
                     if l.strip() and not l.startswith("#")} if recovered_path and recovered_path.is_file() else set()
        facts["recovered_modules"] = len(recovered)
        used = set()
        for off, cname, module in symbols:
            file = module_source(module)
            hits = defs.get((file.lower(), cname), []) if file else []
            kind = "match" if facts["rebuild_identical"] and module.lower() in recovered else "link"
            for h in hits:
                used.add((h["file"], h["name"], h["line"]))
                nodes[off].edges.append({"project": link_project, "kind": kind, "file": h["file"],
                                         "name": h["name"], "line": h["line"],
                                         "evidence": f"debug symbol {cname} in {module}"
                                                     + (" (recovered module)" if module.lower() in recovered else "")})
        unplaced[link_project] = sorted({f"{r['file']}:{r['line']} {r['name']}" for rs in defs.values() for r in rs
                                         if (r["file"], r["name"], r["line"]) not in used})
        # a routine already byte-identical inside a parked draft of a module not yet recovered (moo2-source
        # tools/routines.py: wtry SAME / SAME (rel)); function_mesh/moo2_drafts.py names them
        dr = entry.get("draft_routines") or {}
        npath = resolve(dr.get("names"))
        if npath and npath.is_file():
            ident = {(r["module"].lower(), r["routine"]): r["draft"] for r in read_tsv(npath)
                     if r["status"] == "identical"}
            n_draft = 0
            for off, cname, module in symbols:
                draft = ident.get((module.lower(), cname))
                if draft and not any(e["kind"] == "match" for e in nodes[off].edges):
                    n_draft += 1
                    nodes[off].edges.append({"project": link_project, "kind": "match", "file": draft, "name": cname,
                                             "line": "", "evidence": f"identical in the parked draft (moo2-source "
                                                                     f"{dr.get('commit')} tools/routines.py)"})
            facts["draft_identical"] = n_draft

    # With a byte-identical rebuild and its map, every function of the program has a map public (mom131 and moo1
    # have no static functions), so a game start with no public and no source edge anywhere is a disassembler
    # artifact (Ghidra's caseD_ / FUN_ blocks in code IDA left unanalysed): a fragment, not a hole. MoO2's debug
    # symbols list every routine incl. statics, so the same holds there.
    if (facts.get("rebuild_identical") and map_segments) or complete_symbols and symbols:
        for n in nodes.values():
            if n.cls == "game" and "map" not in n.names and not n.edges and not n.conflicts:
                n.cls = "fragment"
                n.note = "no map public in the byte-identical rebuild"

    for n in nodes.values():
        n.level = level_of(n)
    facts["nodes"] = len(nodes)
    return {"nodes": sorted(nodes.values(), key=lambda n: n.offset), "unplaced": unplaced, "facts": facts}


def release_bases(entry: Dict) -> Dict[str, str]:
    """{1.31 program (EXE stem): base binary code} of a release entry. A release has one base ("release_of": "WZD");
    the demo, one program built from both 1.31 programs' code, has two ({"WIZARDS": "WZD", "MAGIC": "MGC"}).
    """
    rel = entry["release_of"]
    return rel if isinstance(rel, dict) else {Path(entry["exe"]).stem.upper(): rel}


def release_rows(entry: Dict, to_file) -> List[Dict]:
    """The release map as rows of status, release file offset (or None), 1.31 program, 1.31 linear start, how
    matched and calls_agree. Two formats: run_release_maps.py's <EXE>.<release>.map.tsv (one base, file offsets
    given), and the demo's MAGIC.demo-map-vs-131.tsv from run_release_name_sync.py (a program_131 column, linear
    addresses only)."""
    out = []
    program = next(iter(release_bases(entry)))
    # MoO1 (run_release_name_sync.py --game moo1, 2026-12-02): <EXE>.address-map-vs-130.tsv places a release function
    # (start) on a 1.3 one (start_130, in the official 1.3's addresses); <EXE>.changed-vs-130.tsv lists the placed
    # ones whose code differs (kind changed / operands-differ); the rest are the same
    changes = {}
    if entry.get("release_changes"):
        changes = {int(r["start"], 16): r["kind"] for r in read_tsv(resolve(entry["release_changes"]))}
    for r in read_tsv(resolve(entry["release_map"])):
        if "start_130" in r:
            placed = bool(r["start"]) and r["how"] != "unplaced"
            start = int(r["start"], 16) if placed else None
            out.append({"status": changes.get(start, "same") if placed else "unplaced",
                        "offset": to_file(start) if placed else None, "program": program, "start_131": r["start_130"],
                        "name": r["name"], "match": r["how"], "calls_agree": r["calls_agree"]})
            continue
        if "program_131" in r:                             # the demo map
            out.append({"status": r["status"], "offset": to_file(int(r["start"], 16)), "program": r["program_131"],
                        "start_131": r["start_131"], "name": r["name"], "match": r["how"],
                        "calls_agree": r["calls_agree"]})
        else:
            out.append({"status": r["status_vs_131"], "offset": int(r["file_offset"], 16) if r["file_offset"] else None,
                        "program": program, "start_131": r["start_131"], "name": r["name"],
                        "match": r.get("match", ""), "calls_agree": r.get("calls_agree", "")})
    return out


def build_release(code: str, entry: Dict, bases: Dict[str, Dict[int, Node]]) -> Dict:
    """One MoM release (1.00-1.60.00, or the demo) joined to its 1.31 binaries' nodes (`bases`: {binary code: nodes
    by file offset}). Nodes are the release IDB's IDA functions; each release-map row ties one to a 1.31 function,
    and that node's source edges are carried over with the release's kind (RELEASE_KINDS) and the 1.31 key in the
    evidence. The map's file offsets are checked against the IDA dump's."""
    exe_path = resolve(entry["path"])
    layout = load_layout(exe_path)
    dump = json.loads(resolve(entry["ida_dump"]).read_text(encoding="utf-8"))
    # The release IDBs number stubNNN by IDA's own count, not Borland's segment table, so addresses go through the
    # dump's linear addresses: an overlay by the release map's overlay table (file offset of its code), the resident
    # image at the MZ header + (linear - 0x10000). The demo has no overlay table: there release_name_sync's
    # ExeLayout places IDA's ovrNNN segments from their stubs' headers. Every function's bytes are then checked
    # against the EXE file, less the relocated words; overlay stubs are skipped (IDA rewrites CD 3F entries as far
    # jumps).
    rm = resolve(entry["release_map"])
    ov_path = rm.with_name(rm.name[:-len(".map.tsv")] + ".overlays.tsv") if rm.name.endswith(".map.tsv") else None
    if ov_path and ov_path.is_file():
        overlays = [(int(r["ida_start"], 16), int(r["ida_end"], 16), int(r["file_offset"], 16))
                    for r in read_tsv(ov_path)]
    else:
        from release_name_sync.exe_layout import ExeLayout
        from release_name_sync.plan import load_segments
        rl = ExeLayout(exe_path, load_segments(resolve(entry["ida_dump"])))
        overlays = [(s.start, s.end, rl.overlays[s.name][0]) for s in rl.segments if s.name in rl.overlays]

    def to_file(linear: int) -> int:
        for a, b, f in overlays:
            if a <= linear < b:
                return f + linear - a
        return layout.to_file(("res", linear - addr.IDA_BASE * 16))

    relocs = layout.reloc_file_offsets()
    nodes: Dict[int, Node] = {}
    bytes_checked, byte_mismatch = 0, []
    for fn in dump["functions"]:
        off = to_file(int(fn["start_linear"], 16))
        n = nodes.setdefault(off, Node(code, off))
        n.names["ida"] = fn["name"]
        n.cls = class_of(fn.get("segment", ""))
        if n.cls == "overlay-thunk" or not fn.get("chunks"):
            continue
        # per chunk: a patched release's NOP run after a jmp is outside the function, so its chunks are not contiguous
        bytes_checked += 1
        if any(f + i not in relocs and layout.data[f + i] != v
               for ch in fn["chunks"] if ch.get("bytes")
               for f in (to_file(int(ch["start_linear"], 16)),)
               for i, v in enumerate(bytes.fromhex(ch["bytes"]))):
            byte_mismatch.append(f"{fn['name']}@{off:06X}")
            n.conflicts.append(f"IDA's bytes differ from the EXE file at {off:06X}")
    progs = release_bases(entry)
    if entry.get("base_dump"):
        # MoO1: the base is the named 1.3 IDB, loaded at paragraph 0; the release maps give 1.3 addresses as the
        # official 1.3 has them, base_shift higher
        bd = entry["base_dump"]
        bexe = resolve(bd["exe"])
        bdump = json.loads(resolve(bd["ida_dump"]).read_text(encoding="utf-8"))
        conv = ida_converter(load_layout(bexe), bdump, bexe)
        shift = int(bd["shift"], 16)
        base_off = {next(iter(progs)): {int(fn["start_linear"], 16) + shift: conv.to_file(fn["start_ea"])
                                        for fn in bdump["functions"]}}
    else:
        base_maps = entry.get("base_maps") or {next(iter(progs)): entry["base_map"]}
        base_off = {p: {int(r["linear_start"], 16): int(r["file_offset"], 16)
                        for r in read_tsv(resolve(m)) if r["file_offset"]} for p, m in base_maps.items()}
    facts: Dict = {"binary": code, "exe": entry["exe"], "release_of": "+".join(progs.values()),
                   "version": entry.get("version"), "statuses": Counter(), "map_rows_without_ida_function": [],
                   "ida_functions_without_map_row": 0, "base_claimed_twice": 0,
                   "bytes_checked": bytes_checked, "byte_mismatch": byte_mismatch, "by_program": Counter()}
    mapped, claimed = set(), Counter()
    for r in release_rows(entry, to_file):
        st = r["status"]
        facts["statuses"][st] += 1
        if r["offset"] is None or (st not in RELEASE_KINDS and st != "new-in-release"):
            continue                                       # no release function: unplaced, absorbed, label-only
        off = r["offset"]
        n = nodes.get(off)
        if n is None:
            facts["map_rows_without_ida_function"].append(f"{r['name']}@{off:06X}")
            continue
        mapped.add(off)
        if st == "new-in-release":
            n.note = "new in this release: no 1.31 function"
            continue
        bcode = progs.get(r["program"])
        b = bases.get(bcode, {}).get(base_off.get(r["program"], {}).get(int(r["start_131"], 16), -1))
        if b is None:
            n.conflicts.append(f"1.31 {r['program']} function {r['start_131']} is not a {bcode} node")
            continue
        facts["by_program"][r["program"]] += 1
        claimed[b.key] += 1
        kind = RELEASE_KINDS[st]
        how = f", matched {r['match']} (calls {r['calls_agree']})" if r.get("match") else ""
        n.note = f"{st} vs {b.key} ({b.level}){how}"
        if b.cls != "game" and n.cls == "game":
            n.cls = b.cls
        for e in b.edges:
            if e["kind"] != "marker-todo":
                n.edges.append({**e, "kind": kind, "evidence": f"{st} vs {b.key}: {e['kind']} {e['evidence']}"})
    for off in set(nodes) - mapped:
        if not nodes[off].note:
            nodes[off].note = "in no release-map row: no 1.31 function matched"
    facts["ida_functions_without_map_row"] = len(set(nodes) - mapped)
    facts["base_claimed_twice"] = sum(1 for v in claimed.values() if v > 1)
    for n in nodes.values():
        n.level = level_of(n)
    facts["nodes"] = len(nodes)
    return {"nodes": sorted(nodes.values(), key=lambda n: n.offset), "unplaced": {}, "facts": facts}


JUMP_OPERAND = (0xE8, 0xE9)                       # call / jmp rel32; 0F 80-8F: jcc rel32


def le_routines(img: bytes, base: int, fixups: List, code_end: int,
                symbols: List[Tuple[int, str, str]]) -> Tuple[Dict[Tuple[str, str], Tuple[int, int]], Set[int]]:
    """{(linker symbol, module lower-case): (linear start, length)} for the code symbols (a routine runs to the next
    code symbol), and the linear addresses of every fixup byte."""
    syms = sorted((a, s, m) for a, s, m in symbols if base <= a < code_end)
    out = {}
    for i, (a, s, m) in enumerate(syms):
        end = syms[i + 1][0] if i + 1 < len(syms) else code_end
        out.setdefault((s, m.lower()), (a, end - a))
    masked = {va + k for va, _t, _s, _p in fixups for k in range(4)}
    return out, masked


def grade_routine(a: Tuple, b: Tuple) -> str:
    """same / operands-differ / changed between two routines, each (image, image base, start, length, fixup bytes):
    fixup bytes are masked; "operands-differ" when every other difference is a rel32 operand of a call, jmp or jcc
    (a target that moved)."""
    (ia, ba, sa, la, ma), (ib, bb, sb, lb, mb) = a, b
    if la != lb:
        return "changed"
    da, db = ia[sa - ba:sa - ba + la], ib[sb - bb:sb - bb + lb]
    diffs = [k for k in range(la) if da[k] != db[k] and sa + k not in ma and sb + k not in mb]
    if not diffs:
        return "same"
    operand = set()
    for q in range(la):
        if da[q] == db[q] and da[q] in JUMP_OPERAND:
            operand.update(range(q + 1, q + 5))
        elif q + 1 < la and da[q] == db[q] == 0x0F and da[q + 1] == db[q + 1] and 0x80 <= da[q + 1] <= 0x8F:
            operand.update(range(q + 2, q + 6))
    return "operands-differ" if all(k in operand for k in diffs) else "changed"


def build_le_release(code: str, entry: Dict, base_entry: Dict, bases: Dict[str, Dict[int, Node]],
                     moo2_root: Path) -> Dict:
    """One MoO2 release (1.1, 1.2, 1.3, 1.31 German) joined to 1.31's ORION2 nodes. Every release carries its own
    Watcom debug symbols (run_moo2_versions.py's ORION2.symbols.tsv), so a release routine pairs with the 1.31 routine
    of the same linker symbol in the same module; no code matching. The pair's kind comes from the bytes, both EXEs
    flattened by moo2-source's tools/le_flat.py (read from the clone, nothing written there): same, operands-differ
    (near) or changed. Nodes are the release IDB's functions."""
    import sys
    tools = str(moo2_root / "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import le_flat  # moo2-source tools/le_flat.py: the LE image with its fixups applied, and the fixup list

    exe_path = resolve(entry["path"])
    layout = load_layout(exe_path)
    dump = json.loads(resolve(entry["ida_dump"]).read_text(encoding="utf-8"))
    rel_img, rel_info = le_flat.flatten(str(exe_path))
    old_img, old_info = le_flat.flatten(str(resolve(base_entry["path"])))

    def code_end(info: Dict) -> int:
        return max(o["base"] + o["vsize"] for o in info["objects"] if o["code"])

    rel_syms = [(int(r["address"], 16), r["symbol"], r["module"]) for r in read_tsv(resolve(entry["release_symbols"]))]
    old_syms = []
    for line in resolve(base_entry["debug_names"]).read_text(encoding="utf-8").splitlines():
        f = line.split("\t")
        if len(f) >= 6 and f[2] == "code":
            old_syms.append((int(f[0], 16), f[5], f[4]))
    rel_rt, rel_mask = le_routines(rel_img, rel_info["base"], rel_info["fixup_list"], code_end(rel_info), rel_syms)
    old_rt, old_mask = le_routines(old_img, old_info["base"], old_info["fixup_list"], code_end(old_info), old_syms)
    rel_at = {a: (s, m) for (s, m), (a, _n) in rel_rt.items()}

    base_nodes = bases.get(entry["release_of"], {})
    by_symbol = {(n.names["map"], n.module.lower()): n for n in base_nodes.values() if "map" in n.names}
    nodes: Dict[int, Node] = {}
    facts: Dict = {"binary": code, "exe": entry["exe"], "release_of": entry["release_of"],
                   "version": entry.get("version"), "statuses": Counter(), "map_rows_without_ida_function": [],
                   "ida_functions_without_map_row": 0, "base_claimed_twice": 0, "bytes_checked": 0,
                   "byte_mismatch": [], "by_program": Counter()}
    claimed = Counter()
    for fn in dump["functions"]:
        linear = int(fn["start_ea"].split(":")[-1], 16)
        try:
            off = layout.to_file(("le", linear))
        except ValueError:
            continue
        n = nodes.setdefault(off, Node(code, off))
        n.names["ida"] = fn["name"]
        n.cls = "game"
        sm = rel_at.get(linear)
        if not sm:
            n.note = "no debug symbol at this start"
            facts["ida_functions_without_map_row"] += 1
            continue
        n.names["map"] = sm[0]
        b = by_symbol.get(sm)
        if b is None or sm not in old_rt:
            n.note = f"{sm[0]} ({sm[1]}): no 1.31 routine of that symbol and module"
            facts["statuses"]["new-in-release"] += 1
            continue
        st = grade_routine((rel_img, rel_info["base"], linear, rel_rt[sm][1], rel_mask),
                           (old_img, old_info["base"], old_rt[sm][0], old_rt[sm][1], old_mask))
        facts["statuses"][st] += 1
        facts["by_program"]["ORION2"] += 1
        claimed[b.key] += 1
        kind = RELEASE_KINDS[st]
        n.note = f"{st} vs {b.key} ({b.level}), debug symbol {sm[0]}"
        n.cls = b.cls
        n.module = b.module
        for e in b.edges:
            if e["kind"] != "marker-todo":
                n.edges.append({**e, "kind": kind, "evidence": f"{st} vs {b.key}: {e['kind']} {e['evidence']}"})
    facts["base_claimed_twice"] = sum(1 for v in claimed.values() if v > 1)
    for n in nodes.values():
        n.level = level_of(n)
    facts["nodes"] = len(nodes)
    return {"nodes": sorted(nodes.values(), key=lambda n: n.offset), "unplaced": {}, "facts": facts}


def level_of(n: Node) -> str:
    """The node's confidence level (see the module docstring)."""
    if n.conflicts:
        return "CONFLICT"
    tools = set(n.names)
    kinds = {e["kind"] for e in n.edges}
    if "match" in kinds and tools & set(DISASSEMBLERS):
        return "MATCH"
    if "link" in kinds:
        return "LINKED"
    if "same" in kinds:
        return "CARRIED"
    if kinds & {"near", "changed"}:
        return "ADAPTED"
    source_classes = {(e["project"], e["kind"]) for e in n.edges if e["kind"] != "marker-todo"}
    classes = len(tools) + len(source_classes)
    if source_classes and classes >= 2:
        return "AGREED"
    if not source_classes and n.cls == "game":
        return "HOLE"
    return "SINGLE"


def project_cover(n: Node, project: str) -> str:
    """How a project covers a node: the strongest edge kind it has there, or ""."""
    kinds = {e["kind"] for e in n.edges if e["project"] == project}
    for k in COVER_KINDS:
        if k in kinds:
            return k
    return ""


NODE_COLUMNS = ["key", "binary", "offset", "class", "level", "ida", "ghidra", "map", "projects", "source_names",
                "conflicts", "note", "module"]
EDGE_COLUMNS = ["key", "binary", "project", "kind", "file", "line", "name", "evidence"]


def node_row(n: Node, projects: List[str]) -> Dict:
    """A nodes.tsv row."""
    names = sorted({e["name"] for e in n.edges if e["name"]})
    return {"key": n.key, "binary": n.binary, "offset": f"{n.offset:06X}", "class": n.cls, "level": n.level,
            "ida": n.names.get("ida", ""), "ghidra": n.names.get("ghidra", ""), "map": n.names.get("map", ""),
            "projects": ",".join(f"{p}={project_cover(n, p) or '-'}" for p in projects),
            "source_names": ",".join(names), "conflicts": " | ".join(n.conflicts),
            "note": n.note, "module": n.module}


def write_tsv(rows: List[Dict], columns: List[str], path: Path) -> None:
    """Rows to TSV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(columns) + "\n")
        for r in rows:
            f.write("\t".join(str(r.get(c, "")).replace("\t", " ") for c in columns) + "\n")


def write_sqlite(nodes: List[Dict], edges: List[Dict], path: Path) -> None:
    """nodes and edges tables for ad-hoc queries."""
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    for table, rows, cols in (("nodes", nodes, NODE_COLUMNS), ("edges", edges, EDGE_COLUMNS)):
        con.execute(f"create table {table} ({', '.join(c + ' text' for c in cols)})")
        con.executemany(f"insert into {table} values ({', '.join('?' for _ in cols)})",
                        [[str(r.get(c, "")) for c in cols] for r in rows])
    con.commit()
    con.close()
