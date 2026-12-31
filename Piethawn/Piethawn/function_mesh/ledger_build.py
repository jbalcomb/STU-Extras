"""Build the name ledger's generated files: routines.tsv, releases.tsv, the tier 1-2 rows of names.tsv, pairs.tsv.

    C:/Python314/python.exe -B function_mesh/ledger_build.py [--seed-tier3 PATH]

(capstone is needed for the code compare; Piethawn's .venv does not have it.)

Schema: C:\\STU\\devel\\STU-Extras\\SimTex_Styles\\ledger\\README.md. Writes into that folder:
  routines.tsv   one row per routine of the reference databases (MoM official 1.31 WIZARDS and MAGIC, MoO1 official
                 1.3 ORION and STARMAP, MoO2 1.31 ORION2 (P6)), and the release-only routines
                 (<GAME>.<EXE>@<release>.<addr>, out/release-maps/release-routines.tsv, run_release_routines.py: SimTex_Styles'
                 tier-3 review of the functions no reference routine holds, Civizard's Psy-Q and Star Lords' Microsoft C
                 run-time code); their copies and placements release-copies.tsv, their STARLORD/VORTEX same pairs
                 release-pairs.tsv, the Psy-Q / Microsoft C names release-tier1.tsv; SimTex_Styles' names
                 release-tier3.tsv, seeded once with --seed-tier3.
  releases.tsv   where each routine is in each release: MoM from out/release-maps (Part D) and the demo map, Star Lords
                 from IDA55_SL/<EXE>.moo1-map.tsv (run_starlords_map.py), Civizard from IDA55_CMK/WIZARDS.mom-map.tsv
                 (the Civizard repo's pairs, run_civizard_map.py) and <overlay>.mom-map.tsv (run_civizard_overlay_map.py) and the accepted
                 description cross-match (out/release-maps/IDA55_CMK.xmatch-map.tsv, run_cmk_xmatch_map.py), MoO1
                 from each release's address-map-vs-130 / changed-vs-130 (Part E); early MoM releases and the MoO1
                 betas also the accepted cross-match (out/release-maps/<EXE>.<release>.xmatch-map.tsv,
                 run_release_xmatch_map.py) and the functions made in
                 their gaps since (moo1.gap-map.tsv, run_moo1_gap_map.py); MoO2 from each version's own
                 symbols (same symbol in the same module).
  names.tsv      tier 1 (compiler runtime: in/library-names) and tier 2 (ORION2's debug symbols) rewritten; tier 3
                 rows kept as they are.
  pairs.tsv      same pairs proven by code (WIZARDS/MAGIC, ORION/STARMAP, MoO1/MoM), the mesh MATCH pairs with MoO2,
                 the reviewed pairs of in/moo2-names/lineage-accepted.tsv, open lineage and analogue proposals, and the
                 counterparts table's pairs as proposals. A row with a reviewer is never rewritten.

--seed-tier3 PATH copies tier 3 rows from a names.tsv-shaped file (SimTex_Styles' doc/SimTex-Tier3-Decisions.tsv) into
names.tsv, for routines that have no tier 3 row yet. --seed-same-pairs PATH (doc/SimTex-Tier3-MAGIC-Same-Pairs.tsv)
adds SimTex_Styles' hand-checked WIZARDS/MAGIC same pairs that the code compare does not reach, as reviewed rows. Both
are used once, when the ledger starts; afterwards SimTex_Styles writes into the ledger itself.

Code compare (same pairs between the 16-bit databases): disassembled with capstone; two routines are the same code
when their instructions are equal with addresses blanked (numbers in memory operands, branch and call targets, hex
immediates). One routine of a shape on each side pairs at once (under 8 instructions only next to a paired
neighbour); several of one shape on a side pair by relocation-masked bytes, else only next to a paired neighbour. An
accepted pair by rule that would put two routines of one EXE into one group is dropped and logged; the MoM mesh
MATCH tables are applied before the MoO1 ones.

ITEMMAKE is not in the ledger yet: its reference database has no functions export.
"""

from __future__ import annotations

import argparse
import functools
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from function_mesh.exe_layout import load_layout  # noqa: E402
from function_mesh.p0_check import ida_converter  # noqa: E402

LEDGER = Path("C:/STU/devel/STU-Extras/SimTex_Styles/ledger")
COUNTERPARTS = Path("C:/STU/devel/STU-Extras/SimTex_Styles/doc/SimTex-MoO2-Counterparts.fwv")
# moo1_130's renames (one row per rename, ledger keys): its names since step 136 come from this ledger, so a moo2-names
# row that only agrees by name is no evidence, and lineage-accepted.tsv's ida_name_before may be an old name
MOO1_NAME_MAP = Path("C:/STU/devel/moo1_130/re/name_map.tsv")
MOO1_MOM_MATCH = {"ORION": Path("C:/STU/devel/moo1_130/re/orion_mom_match.tsv"),
                  "STARMAP": Path("C:/STU/devel/moo1_130/re/starmap_mom_match.tsv")}
MESH_NODES = ROOT / "out/function-mesh/mesh/nodes.tsv"
REMOM_FUNCTIONS = ROOT / "out/function-mesh/mesh/remom_functions.current.tsv"
MOO2_NAMES = ROOT / "in/moo2-names"
RELEASE_MAPS = ROOT / "out/release-maps"
DASM = Path("J:/STU_DASM")
TODAY = date.today().isoformat()

GAMES = ("MOO1", "MOM", "MOO2")
EXES = ("ORION", "STARMAP", "WIZARDS", "MAGIC", "ITEMMAKE", "ORION2", "STARLORD", "VORTEX")
# every release, oldest first per game: the order of release-only routines (<GAME>.<EXE>@<release>.<addr>)
RELEASES_IN_ORDER = ("IDA55_SL", "IDA55_MOO1_1993-09-10", "IDA55_MOO1_1993-09-27", "IDA55_MOO1_1993-10-08",
                     "IDA55_MOO1120", "IDA55_MOO1130_official",
                     "IDA55_MOMDEM", "IDA55_MOM100", "IDA55_MOM101", "IDA55_MOM110", "IDA55_MOM120", "IDA55_MOM130",
                     "IDA55_MOM131", "IDA55_CMK", "IDA55_MOM140n", "IDA55_MOM15000", "IDA55_MOM15100",
                     "IDA55_MOM15203", "IDA55_MOM16000",
                     "IDA55_MOO2110", "IDA55_MOO2120", "IDA55_MOO2130", "IDA55_MOO2131", "IDA55_MOO2131D")
# release-only routines (run_release_routines.py): the routines and their rows in other releases
RELEASE_ROUTINES = ROOT / "out/release-maps/release-routines.tsv"
RELEASE_COPIES = ROOT / "out/release-maps/release-copies.tsv"
RELEASE_PAIRS = ROOT / "out/release-maps/release-pairs.tsv"
RELEASE_TIER1 = ROOT / "out/release-maps/release-tier1.tsv"
# release-map rows a SimTex_Styles pair review withdrew (routine, release, exe, addr): left out of releases.tsv
RELEASE_WITHDRAWN = ROOT / "out/release-maps/release-withdrawn.tsv"

# reference databases: (game, exe) -> functions export, EXE file, mesh binary code
REF = {
    ("MOO1", "ORION"): (DASM / "IDA55_MOO1130_official/ORION.idb.ida55-functions.json",
                        DASM / "IDA55_MOO1130_official/ORION.EXE", "ORI"),
    ("MOO1", "STARMAP"): (DASM / "IDA55_MOO1130_official/STARMAP.idb.ida55-functions.json",
                          DASM / "IDA55_MOO1130_official/STARMAP.EXE", "STM"),
    ("MOM", "WIZARDS"): (DASM / "IDA55_MOM131/WIZARDS.idb.ida55-functions.json",
                         DASM / "IDA55_MOM131/WIZARDS.EXE", "WZD"),
    ("MOM", "MAGIC"): (DASM / "IDA55_MOM131/MAGIC.idb.ida55-functions.json",
                       DASM / "IDA55_MOM131/MAGIC.EXE", "MGC"),
    ("MOO2", "ORION2"): (ROOT / "in/moo2/ORION2.idb.ida55-functions.json",
                         Path("C:/STU_DASM/_MoO2v131/ORION2.EXE"), "OR2"),
}
MOM_RELEASES = ("IDA55_MOM100", "IDA55_MOM101", "IDA55_MOM110", "IDA55_MOM120", "IDA55_MOM130",
                "IDA55_MOM140n", "IDA55_MOM15000", "IDA55_MOM15100", "IDA55_MOM15203", "IDA55_MOM16000")
MOO1_RELEASES = ("IDA55_MOO1_1993-09-10", "IDA55_MOO1_1993-09-27", "IDA55_MOO1_1993-10-08", "IDA55_MOO1120")
MOO2_RELEASES = ("IDA55_MOO2110", "IDA55_MOO2120", "IDA55_MOO2130", "IDA55_MOO2131D")
REF_RELEASE = {"MOO1": "IDA55_MOO1130_official", "MOM": "IDA55_MOM131", "MOO2": "IDA55_MOO2131"}

ROUTINE_COLS = ["routine", "game", "exe", "ref_addr", "ref_end", "segment", "file_offset", "kind", "symbol",
                "moo2_module", "remom_id", "mesh_key", "status", "note"]
RELEASE_COLS = ["routine", "release", "exe", "addr", "how", "code", "similarity"]
PAIR_COLS = ["a", "b", "kind", "status", "source", "evidence", "reviewer", "date"]
NAME_COLS = ["routine", "name", "tier", "source", "reason", "date"]

SHAPE_MIN_INSNS = 8          # a pair whose operands differ needs at least this many instructions


# --------------------------------------------------------------------------- small helpers

def h6(x: int) -> str:
    """Ledger hex: uppercase, at least 6 digits."""
    return f"{x:06X}"


def rkey(game: str, exe: str, addr: int) -> str:
    """Routine key."""
    return f"{game}.{exe}.{h6(addr)}"


def split_key(key: str) -> Tuple[str, str, str, int]:
    """game, EXE, release ("" for a reference routine), address of a routine key."""
    g, e, a = key.split(".")
    e, _, rel = e.partition("@")
    return g, e, rel, int(a, 16)


def order(key: str) -> Tuple:
    """Sort order of a routine key: game, then the reference routines (EXE, address), then the release-only ones
    (release, EXE, address). An EXE outside EXES (a Civizard overlay) sorts after them, by name."""
    g, e, rel, a = split_key(key)
    return (GAMES.index(g), RELEASES_IN_ORDER.index(rel) + 1 if rel else 0,
            (EXES.index(e), "") if e in EXES else (len(EXES), e), a)


def read_tsv(path: Path) -> List[Dict[str, str]]:
    """A tab-separated file with a header row (CRLF or LF)."""
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as fh:
        return [{k: (v or "") for k, v in r.items()} for r in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)]


def write_tsv(path: Path, cols: List[str], rows: Iterable[Dict]) -> int:
    """Write a ledger file: LF, UTF-8 without BOM, header first."""
    rows = list(rows)
    out = ["\t".join(cols)]
    for r in rows:
        cells = [str(r.get(c, "") or "") for c in cols]
        for c in cells:
            if "\t" in c or "\n" in c or "\r" in c:
                raise ValueError(f"{path.name}: a cell holds a tab or line break: {c[:60]!r}")
        out.append("\t".join(cells))
    path.write_bytes(("\n".join(out) + "\n").encode("utf-8"))
    return len(rows)


def norm_remom_id(text: str) -> str:
    """'WZD s14p01' / 'WZD s014p01' -> 'WZD s014p01' (the mesh's remom_functions form)."""
    m = re.match(r"^\s*(WZD|MGC)\s+([so])0*(\d+)p0*(\d+)\s*$", text or "")
    if not m:
        return ""
    return f"{m.group(1)} {m.group(2)}{int(m.group(3)):03d}p{int(m.group(4)):02d}"


def module_key(path: str) -> str:
    """A MoO2 module path without its drive, uppercased (versions were built from different drives)."""
    return re.sub(r"^[A-Za-z]:", "", path or "").upper()


def module_stem(path: str) -> str:
    """AIBUILD from L:\\MOX\\AIBUILD.C."""
    return re.split(r"[\\/]", path or "")[-1].split(".")[0].upper()


def library_static_sources(names: List[Dict]) -> Dict[str, set]:
    """Tier 1 name of a 16-bit routine -> the "<LIB> <module>" sources it comes from. A name more than one module
    defines (FARHEAP's and NEARHEAP's static FreeLastBlock) renders <name>__<module>. Release-only routines (Civizard's
    Psy-Q code) are another toolchain's: left out."""
    out: Dict[str, set] = defaultdict(set)
    for n in names:
        if n["tier"] == "1" and not n["routine"].startswith("MOO2.") and "@" not in n["routine"]:
            out[n["name"]].add(n["source"])
    return out


def render_name(n: Dict, by_key: Dict[str, Dict], moo2_count: Counter, lib_sources: Dict[str, set]) -> str:
    """The name the apply step writes for a group whose best name row is n: <name>, <name>__<stem> for a MoO2
    static several MoO2 modules define, <name>__<module> for a library static several library modules define."""
    name = n["name"]
    if n["routine"].startswith("MOO2."):
        if moo2_count[name] > 1:
            name += "__" + module_stem(by_key[n["routine"]]["moo2_module"])
    elif n["tier"] == "1" and "@" not in n["routine"] and len(lib_sources.get(name, ())) > 1:
        name += "__" + n["source"].split(" ")[-1].upper()
    return name


# --------------------------------------------------------------------------- code shapes

_CS = {}


def disasm(code: bytes, bits: int) -> List[Tuple[str, str]]:
    """(mnemonic, operands) of each instruction; capstone, linear sweep."""
    import capstone
    if bits not in _CS:
        _CS[bits] = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_16 if bits == 16 else capstone.CS_MODE_32)
    return [(i.mnemonic, i.op_str) for i in _CS[bits].disasm(code, 0)]


_HEX = re.compile(r"0x[0-9a-f]+")
_NUM = re.compile(r"(?:[-+] )?\b(?:0x[0-9a-f]+|\d+)\b")      # with its sign: [bx + 0x3330] / [bx - 0x7906]
_MEM = re.compile(r"\[[^\]]*\]")
_BRANCH = re.compile(r"^(?:l?call|l?jmp|j\w+|loop\w*)$")


def norm_ops(mnem: str, ops: str) -> str:
    """Operands with addresses blanked: every number inside a memory operand, every branch / call target, and every
    hex immediate (data offsets; capstone writes numbers below 10 in decimal, so those stay as written)."""
    if _BRANCH.match(mnem):
        return _NUM.sub("N", ops)
    # data addresses (incl. cs: variables) are blanked; stack frame offsets ([bp + 6]) are code facts and stay
    ops = _MEM.sub(lambda m: m.group(0) if re.search(r"\bbp\b", m.group(0)) else _NUM.sub("N", m.group(0)), ops)
    return _HEX.sub("N", ops)


_CONST_OPS = re.compile(r"^(?:cmp|test|and|or|xor|shl|shr|sal|sar|rol|ror)$")


def constants(insns: List[Tuple[str, str]]) -> str:
    """The immediates that compare, test, mask or shift a register: code facts, not addresses. Look-alikes (equal
    shapes) differ in them (Remap_Draw_File_Animation_Frame_ASM cmp si, 0x7c00 / EMM_Remap_Draw_Frame_ASM cmp si,
    0xc000)."""
    return "\n".join(o for m, o in insns if _CONST_OPS.match(m) and "[" not in o and _HEX.search(o))


def same_but_epilogue(x: List[Tuple[str, str]], y: List[Tuple[str, str]]) -> bool:
    """Equal shapes, or one is the other plus the routine's own epilogue (pops and a return) that one database
    ends the function before (REF_END_FIX)."""
    if len(x) > len(y):
        x, y = y, x
    extra = y[len(x):]
    return shape(x) == shape(y[:len(x)]) and \
        all(m == "pop" or m.startswith("ret") for m, _o in extra) and (not extra or extra[-1][0].startswith("ret"))


def shape(insns: List[Tuple[str, str]]) -> str:
    """The instruction sequence with addresses blanked (norm_ops)."""
    return "\n".join(f"{m} {norm_ops(m, o)}" for m, o in insns)


def digest(text) -> str:
    """Short hash."""
    data = text if isinstance(text, bytes) else text.encode()
    return hashlib.sha1(data).hexdigest()[:16]


# --------------------------------------------------------------------------- reference databases

# reference functions IDA ended too early: (game, exe, start) -> (end, why). The ledger takes the routine to the end
# given, its bytes from the EXE.
EPILOGUE_LEFT_OUT = "the database ends it before its own epilogue"
REF_END_FIX = {
    ("MOM", "WIZARDS", 0x7C19F): (0x7C91E, "Move_Units_Draw: the official 1.31 database ends it after its push bp "
                                           "(1 byte); its code runs to the next function, 07C91E"),
    # the routine's own epilogue follows the database's end: unreachable (after the last jmp, or after int 21h
    # AH=4Ch), but compiled in as part of it; other copies' databases include it
    ("MOM", "WIZARDS", 0x2016A): (0x20356, EPILOGUE_LEFT_OUT + ": pop ds/es/di/si/bp, retf (Remap_Draw)"),
    ("MOO1", "ORION", 0x1DECA): (0x1E0B6, EPILOGUE_LEFT_OUT + ": pop ds/es/di/si/bp, retf (Remap_Draw)"),
    ("MOO1", "STARMAP", 0x30A30): (0x30C1C, EPILOGUE_LEFT_OUT + ": pop ds/es/di/si/bp, retf (Remap_Draw)"),
    ("MOM", "WIZARDS", 0x1EBF4): (0x1EDDD, EPILOGUE_LEFT_OUT + ": pop bp, retf"),
    ("MOM", "MAGIC", 0x1E2D0): (0x1E4B9, EPILOGUE_LEFT_OUT + ": pop bp, retf"),
    ("MOO1", "ORION", 0x1E2B1): (0x1E49A, EPILOGUE_LEFT_OUT + ": pop bp, retf"),
    ("MOO1", "STARMAP", 0x30E17): (0x31000, EPILOGUE_LEFT_OUT + ": pop bp, retf"),
    ("MOM", "WIZARDS", 0x20546): (0x2072F, EPILOGUE_LEFT_OUT + ": pop bp, retf"),
    ("MOM", "WIZARDS", 0x14F08): (0x14F35, EPILOGUE_LEFT_OUT + ": pop bp, retf after int 21h AH=4Ch"),
    ("MOO1", "ORION", 0x145B6): (0x145E3, EPILOGUE_LEFT_OUT + ": pop bp, retf after int 21h AH=4Ch"),
    # ORION2: the code runs into these (falls through, or jumps there); the database stops before them, and other
    # functions that jump into a shared epilogue hold it as a tail chunk. (NPC_Required_Alliances_ falls into the
    # ret at 026990, but that ret is NPC_To_Human_Diplomacy_ by its debug symbol, and the ret 4 after __CHK is __GRO:
    # not epilogues left out.)
    ("MOO2", "ORION2", 0x41E22): (0x41E88, EPILOGUE_LEFT_OUT + ": pop edi/esi/edx/ecx/ebx, ret"),
    ("MOO2", "ORION2", 0x5D689): (0x5D87C, EPILOGUE_LEFT_OUT + ": pop esi/ecx, ret"),
    ("MOO2", "ORION2", 0x904FD): (0x905B8, EPILOGUE_LEFT_OUT + ": pop edi/esi/edx/ecx/ebx, ret"),
    ("MOO2", "ORION2", 0x105D07): (0x105D37, EPILOGUE_LEFT_OUT + ": pop ebp, ret 4"),
    ("MOO2", "ORION2", 0x10F919): (0x10F93B, EPILOGUE_LEFT_OUT + ": pop ebx, ret"),
    ("MOO2", "ORION2", 0x1172B0): (0x1172D4, EPILOGUE_LEFT_OUT + ": pop ebp/edi/esi/edx/ecx/ebx, ret"),
    ("MOO2", "ORION2", 0x1376CF): (0x1376F8, EPILOGUE_LEFT_OUT + ": pop ebp/edi/esi/edx/ecx/ebx, ret"),
}


class Ref:
    """One reference database: its functions, file offsets, relocations, code shapes."""

    def __init__(self, game: str, exe: str):
        dump_path, exe_path, mesh_code = REF[(game, exe)]
        self.game, self.exe, self.mesh = game, exe, mesh_code
        self.dump = json.loads(dump_path.read_text(encoding="utf-8"))
        self.layout = load_layout(exe_path)
        self.conv = ida_converter(self.layout, self.dump, exe_path)
        self.relocs = self.layout.reloc_file_offsets() if self.layout.kind != "le" else set()
        self.fns: Dict[int, Dict] = {}
        for fn in self.dump["functions"]:
            a = int(fn["start_linear"], 16)
            fn["_addr"] = a
            fn["_end"] = int(fn["end_linear"], 16)
            try:
                fn["_file"] = self.conv.to_file(fn["start_ea"])
            except ValueError:
                fn["_file"] = None
            self.fns[a] = fn
        img = None
        for (g, x, a), (end, _why) in REF_END_FIX.items():
            fn = self.fns.get(a) if (g, x) == (game, exe) else None
            if fn is None or fn["_file"] is None:
                continue
            img = img or exe_path.read_bytes()
            fn["_end"], fn["end_linear"], fn["size"] = end, f"{end:X}", end - a
            fn["bytes_hex"] = img[fn["_file"]:fn["_file"] + end - a].hex().upper()

        self.segs = sorted((int(s["start_linear"], 16), int(s["end_linear"], 16), s["name"])
                           for s in self.dump["segments"])
        self.stub_entry: Dict[int, int] = {}      # IDA linear of an overlay stub entry -> the overlay code it loads
        if self.layout.kind != "le":
            ovr = {name[3:]: start for start, _e, name in self.segs if name.startswith("ovr")}
            for start, _e, name in self.segs:
                if not name.startswith("stub"):
                    continue
                ov = self.layout.overlays.get((start - 0x10000) // 16)
                base = ovr.get(name[4:])
                if ov is None or base is None:
                    continue
                for i, e in enumerate(ov.entries):
                    if e is not None:
                        self.stub_entry[start + 0x20 + 5 * i] = base + e
        self._shapes: Dict[int, Tuple[List, str, List]] = {}

    def symbol_starts(self, sym2: Dict[int, Dict]) -> None:
        """Make a routine of every function symbol IDA has no function start for (symbol_start_plan)."""
        starts = sorted(self.fns)
        plan = symbol_start_plan(starts, {a: self.fns[a]["_end"] for a in starts},
                                 {a: s["symbol"] for a, s in sym2.items()})
        img = REF[(self.game, self.exe)][1].read_bytes()
        self.symbol_log = []
        for how, a, b in plan:
            if how == "inside":
                self.symbol_log.append(f"ORION2 symbol inside an IDA function, left: {a:06X} {sym2[a]['symbol']} "
                                       f"(in {self.fns[b]['name']} {b:06X})")
                continue
            nxt = self.fns[b] if how == "extend" else None
            end = nxt["_end"] if nxt else b
            seg = (nxt or self.fns[min(x for x in self.fns if x > a)])["start_ea"].split(":")[0]
            ea = f"{seg}:{a:08X}"
            fo = self.conv.to_file(ea)
            fn = {"name": sym2[a]["symbol"], "segment": seg, "start_ea": ea, "start_linear": f"{a:X}",
                  "end_linear": f"{end:X}", "size": end - a, "bytes_hex": img[fo:fo + end - a].hex().upper(),
                  "_addr": a, "_end": end, "_file": fo}
            if nxt:
                del self.fns[b]
            self.fns[a] = fn
            how_text = f"IDA function {b:06X} starts there now" if nxt else "a routine of its own"
            self.symbol_log.append(f"ORION2 symbol with no IDA function start, {how_text}: {a:06X}-{end:06X} "
                                   f"{sym2[a]['symbol']}")
        self.fns = dict(sorted(self.fns.items()))

    def key(self, addr: int) -> str:
        """Routine key of an address."""
        return rkey(self.game, self.exe, addr)

    def seg_base(self, addr: int) -> int:
        """Start of the IDA segment holding an address."""
        for s, e, _n in self.segs:
            if s <= addr < e:
                return s
        return addr & ~0xF

    def shapes(self, a: int) -> Tuple[List[Tuple[str, str]], str, List[Optional[int]]]:
        """(instructions, shape digest with addresses blanked, the routines it calls in order): calls are E8 near
        and 9A far calls, far ones followed through an overlay stub; None where no routine starts at the target."""
        if a in self._shapes:
            return self._shapes[a]
        code = self.code(self.fns[a])
        import capstone
        if 16 not in _CS:
            _CS[16] = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_16)
        raw = list(_CS[16].disasm(code, 0))
        ins = [(i.mnemonic, i.op_str) for i in raw]
        base = self.seg_base(a)
        calls: List[Optional[int]] = []
        for i in raw:
            t = None
            if code[i.address] == 0xE8 and i.size == 3:
                rel = int.from_bytes(code[i.address + 1:i.address + 3], "little", signed=True)
                t = base + ((a - base + i.address + 3 + rel) & 0xFFFF)
            elif code[i.address] == 0x9A and i.size == 5:
                off = int.from_bytes(code[i.address + 1:i.address + 3], "little")
                sg = int.from_bytes(code[i.address + 3:i.address + 5], "little")
                t = self.stub_entry.get(sg * 16 + off, sg * 16 + off)
            else:
                continue
            calls.append(t if t in self.fns else None)
        self._shapes[a] = (ins, digest(shape(ins)), calls)
        return self._shapes[a]

    def code(self, fn: Dict) -> bytes:
        """The function's bytes as exported."""
        return bytes.fromhex(fn.get("bytes_hex") or "")

    def masked(self, fn: Dict) -> bytes:
        """The bytes with every relocated byte zeroed."""
        b = bytearray(self.code(fn))
        if fn["_file"] is not None and self.relocs:
            for i in range(len(b)):
                if fn["_file"] + i in self.relocs:
                    b[i] = 0
        return bytes(b)


def load_refs() -> Dict[Tuple[str, str], Ref]:
    """Every reference database."""
    refs = {k: Ref(*k) for k in REF}
    refs[("MOO2", "ORION2")].symbol_starts(moo2_symbols())
    return refs


def symbol_start_plan(starts: List[int], ends: Dict[int, int], symbols: Dict[int, str]) -> List[Tuple]:
    """Where an ORION2 function symbol has no IDA function start: ("extend", addr, next start) when the next IDA
    function has no symbol of its own (IDA started it late: NPC_To_Human_Diplomacy_ is a ret, an early return, and
    its dead body IDA made a function one byte on), ("new", addr, end) when it sits in a gap (Combat_Screen_, an
    empty function: one ret), ("inside", addr, function) when it lies inside an IDA function (left alone). Only
    Watcom register-call symbols (Name_): a leading _ is cdecl code or data, which the symbols can't tell apart."""
    import bisect
    syms = sorted(symbols)
    plan = []
    for a in syms:
        sym = symbols[a]
        if a in ends or not sym.endswith("_") or sym.startswith("_"):
            continue
        i = bisect.bisect_right(starts, a) - 1
        if i >= 0 and a < ends[starts[i]]:
            plan.append(("inside", a, starts[i]))
            continue
        n = starts[i + 1] if i + 1 < len(starts) else None
        j = bisect.bisect_right(syms, a)
        s = syms[j] if j < len(syms) else None
        if n is not None and n not in symbols and (s is None or s > n):
            plan.append(("extend", a, n))
        else:
            plan.append(("new", a, min(x for x in (n, s) if x is not None)))
    return plan


# --------------------------------------------------------------------------- routines.tsv

def library_rows(refs) -> Dict[str, Dict]:
    """Tier 1 names by routine key: MoM library-names, MoO1 lib-match, MoO2 Watcom runtime modules, Civizard's
    Psy-Q SDK names."""
    out: Dict[str, Dict] = {}
    for exe in ("WIZARDS", "MAGIC"):
        for r in read_tsv(ROOT / f"in/library-names/{exe}.library-names.tsv"):
            if r["kind"] != "function":
                continue
            out[rkey("MOM", exe, int(r["ida_start"], 16))] = {
                "name": r["name"], "source": f"{r['library']} {r['module']}"}
    for exe, f in (("ORION", "ORION130"), ("STARMAP", "STARMAP130")):
        for r in read_tsv(ROOT / f"in/library-names/{f}.lib-match.tsv"):
            if r["kind"] != "function":
                continue
            out[rkey("MOO1", exe, int(r["ida_linear"], 16) + 0x10000)] = {
                "name": r["name"], "source": f"{r['library']} {r['module']}"}
    for r in read_tsv(AIL_MATCH):
        game = "MOM" if r["exe"] in ("WIZARDS", "MAGIC") else "MOO1"
        out[rkey(game, r["exe"], int(r["ida_linear"], 16))] = {
            "name": r["name"], "source": f"{r['library']} {r['module']}"}
    locals_ = defaultdict(list)
    for r in read_tsv(BORLAND_LOCALS):
        locals_[r["module"].upper()].append((int(r["offset"], 16), r["name"]))
    for (game, exe), ref in refs.items():
        if ref.layout.kind == "le":
            continue
        for a, _n, lib, mod in borland_places(game, exe):
            for off, name in locals_.get(mod.upper(), []):
                k = rkey(game, exe, a + off)
                if a + off in ref.fns and k not in out:
                    out[k] = {"name": name, "source": f"{lib} {mod}"}
        for a, _n, where, pubs in overlay_info_places(REF[(game, exe)][1].read_bytes()):
            for name, off in pubs:
                if a + off in ref.fns:
                    out[rkey(game, exe, a + off)] = {"name": name, "source": where}
    # release-only library routines: Civizard's Psy-Q SDK code (run_release_routines.py)
    for r in read_tsv(RELEASE_TIER1):
        out[r["routine"]] = {"name": r["name"], "source": r["source"]}
    return out


def moo2_symbols() -> Dict[int, Dict]:
    """ORION2's code symbols by address: name (C form), symbol, module."""
    out = {}
    with (ROOT / "in/moo2/ORION2.debug-names.tsv").open(encoding="utf-8") as fh:
        for line in fh:
            f = line.rstrip("\r\n").split("\t")
            if len(f) < 6 or f[2] != "code":
                continue
            out.setdefault(int(f[0], 16), {"name": f[1], "symbol": f[5], "module": f[4]})
    return out


def is_watcom_runtime(module: str) -> bool:
    """A Watcom C library module: no path and no extension (cstrt386, clock, atoi)."""
    return bool(module) and "\\" not in module and "/" not in module and "." not in module


# third-party libraries in ORION2, by debug-info module path (prefix, upper case) -> library
MOO2_THIRD_PARTY = (("R:\\NET\\LIBS\\AIL\\", "Miles AIL"), ("AILA.ASM", "Miles AIL"), ("AILSSA.ASM", "Miles AIL"),
                    ("D:\\DEVEL\\PROJECTS\\SMACK\\", "RAD Smacker"), ("UNSMACK.ASM", "RAD Smacker"),
                    ("C:\\GCL520\\", "Greenleaf CommLib"), ("..\\ASM_386\\", "Greenleaf CommLib"))


def moo2_library(module: str) -> str:
    """The library a MoO2 debug-info module belongs to: "Watcom" (runtime), a third-party library, or "" (SimTex)."""
    if is_watcom_runtime(module):
        return "Watcom"
    m = module.upper()
    return next((lib for pre, lib in MOO2_THIRD_PARTY if m.startswith(pre)), "")


def moo2_library_kinds(routines: List[Dict]) -> None:
    """MoO2 routines of the Watcom runtime and of third-party libraries are kind library (third-party ones noted
    with the library). A routine with no debug symbol between two routines of library modules is library too:
    note "in <module>, no symbol" (the same module on both sides) or "between <module> and <module>, no symbol"."""
    rs = sorted((r for r in routines if r["game"] == "MOO2"), key=lambda r: int(r["ref_addr"], 16))
    for r in rs:
        lib = moo2_library(r.get("moo2_module", ""))
        if lib:
            r["kind"] = "library"
            if lib != "Watcom":
                r["note"] = lib
    mods = [r.get("moo2_module", "") for r in rs]
    for i, r in enumerate(rs):
        if mods[i] or r["kind"] != "code":
            continue
        p = next((mods[j] for j in range(i - 1, -1, -1) if mods[j]), "")
        n = next((mods[j] for j in range(i + 1, len(rs)) if mods[j]), "")
        if p and n and moo2_library(p) and moo2_library(n):
            r["kind"] = "library"
            r["note"] = f"in {p}, no symbol" if p == n else f"between {p} and {n}, no symbol"


def remom_ids() -> Dict[Tuple[str, int], str]:
    """(exe, linear) -> ReMoM procedure id, from the mesh's remom_functions table."""
    out = {}
    for r in read_tsv(REMOM_FUNCTIONS):
        exe = {"WZD": "WIZARDS", "MGC": "MAGIC"}.get(r["exe"])
        m = re.match(r"^([0-9A-Fa-f]{1,4}):([0-9A-Fa-f]{1,4})$", r.get("ida_address", ""))
        if exe and m:
            out.setdefault((exe, int(m.group(1), 16) * 16 + int(m.group(2), 16)), norm_remom_id(r["id"]))
    return out


def remom_ids_by_mesh_key() -> Dict[str, str]:
    """mesh key -> ReMoM procedure id, from the mesh's remom marker edges (also the 'no code yet' markers)."""
    out = {}
    with (MESH_NODES.parent / "edges.tsv").open(encoding="utf-8") as fh:
        next(fh)
        for line in fh:
            f = line.rstrip("\r\n").split("\t")
            if len(f) >= 8 and f[2] == "remom" and f[3] in ("marker", "marker-todo"):
                m = re.match(r"^((?:WZD|MGC) [so]\d+p\d+)", f[7])
                if m:
                    out.setdefault(f[0], norm_remom_id(m.group(1)))
    return out


def remom_tag_fallback(routines: List[Dict], pairs: List[Dict], names: List[Dict], log: List[str]) -> None:
    """ReMoM ids the address join left out, joined by ReMoM's tag: 'WZD o151p01' is WIZARDS ovr151's 1st code
    routine in address order. Joined only where the routine's ledger name is ReMoM's name (less a _MGC suffix);
    a tag whose routine has another name, or none, is listed and left out (ReMoM may count around stubs or
    empty routines differently)."""
    from function_mesh.ledger_check import resolve
    have = {norm_remom_id(r["remom_id"]) for r in routines if r.get("remom_id")}
    by_seg = defaultdict(list)
    for r in routines:
        if r["game"] == "MOM" and r["kind"] == "code":
            by_seg[(r["exe"], r["segment"])].append(r)
    G, _members, best = resolve(routines, pairs, names)
    for r in read_tsv(REMOM_FUNCTIONS):
        rid = norm_remom_id(r["id"])
        if not rid or not r["function"] or rid in have:
            continue
        prog, so, seg, p = re.match(r"^(WZD|MGC) ([so])(\d+)p(\d+)$", rid).groups()
        exe = {"WZD": "WIZARDS", "MGC": "MAGIC"}[prog]
        seg_rows = sorted(by_seg.get((exe, ("seg" if so == "s" else "ovr") + seg), []), key=lambda x: x["ref_addr"])
        if not 0 < int(p) <= len(seg_rows):
            log.append(f"remom tag {rid} {r['function']}: no such code routine")
            continue
        row = seg_rows[int(p) - 1]
        n = best.get(G.find(row["routine"]))
        ledger_name = n["name"] if n else ""
        want = r["function"][:-4] if r["function"].endswith("_MGC") else r["function"]
        if row["remom_id"] or ledger_name != want:
            log.append(f"remom tag {rid} {r['function']}: not joined to {row['routine']} "
                       f"({'has ' + row['remom_id'] if row['remom_id'] else 'ledger name ' + (ledger_name or 'none')})")
            continue
        row["remom_id"] = rid
        have.add(rid)
        log.append(f"remom tag {rid}: joined to {row['routine']} {ledger_name}")


def mesh_keys() -> set:
    """Every mesh node key."""
    keys = set()
    with MESH_NODES.open(encoding="utf-8") as fh:
        next(fh)
        for line in fh:
            keys.add(line.split("\t", 1)[0])
    return keys


# AIL 2.14's API module in MoO1 1.3 and MoM 1.31, placed and named by run_ail_names.py
AIL_MATCH = ROOT / "in/library-names/AIL214.ail-match.tsv"
AIL_CODE_LEN = 6404
# routines with no symbol in their Borland library module, by module offset (run_lib_match.py LOCALS)
BORLAND_LOCALS = ROOT / "in/library-names/borland31m.locals.tsv"
BORLAND_LIBS = [Path(r"J:\STU_WD\BCC\BCPP31\BORLANDC\LIB") / f for f in ("C0M.OBJ", "CM.LIB", "MATHM.LIB",
                                                                              "OVERLAY.LIB")]


@functools.lru_cache(maxsize=None)
def borland_places(game: str, exe: str) -> List[Tuple[int, int, str, str]]:
    """The Borland C++ 3.1 library modules the code matcher places in a 16-bit reference EXE:
    (linear start, length, library, module), ledger frame."""
    from library_names import lib_match
    img = REF[(game, exe)][1].read_bytes()
    header = int.from_bytes(img[8:10], "little") * 16
    return [(p.start - header + 0x10000, p.length, p.module.library, p.module.name)
            for p in lib_match.match(img, lib_match.modules(BORLAND_LIBS))]


def overlay_info_places(img: bytes) -> List[Tuple[int, int, str, List[Tuple[str, int]]]]:
    """OVERLAY.LIB's OVRINFO-class segments that hold publics (OVRDAT's _VDISKSEG_: the fake VDISK header and
    __BootHandler, the INT 19h handler __INITEXTMEM installs), which the code matcher skips (not CODE class): each
    found once in the load image -> (linear start, length, "<LIB> <module>", [(public, offset)]), ledger frame."""
    from library_names import lib_match
    lo, hi = lib_match.load_image(img)
    header = int.from_bytes(img[8:10], "little") * 16
    out = []
    for m in lib_match.modules(BORLAND_LIBS[-1:]):
        for si, sg in enumerate(m.segments):
            pubs = [(n, off) for n, psi, off, _l in m.publics if psi == si]
            if sg.cls.upper() != "OVRINFO" or not pubs or len(sg.mask) - sum(sg.mask) < 16:
                continue
            at = lib_match.find_all(img, lo, hi, bytes(sg.data), bytes(sg.mask))
            if len(at) == 1:
                out.append((at[0] - header + 0x10000, sg.length, f"{m.library} {m.name}", pubs))
    return out


def library_spans(refs) -> Dict[Tuple[str, str], List[Tuple[int, int, str]]]:
    """(game, exe) -> (start, end, what) of the code that isn't SimTex's, for the 16-bit references:
    - every Borland C++ 3.1 library module the code matcher places (library_names/lib_match.py, as Part 0's
      run_lib_match.py): "<LIB> <module>";
    - AIL 2.14's API module, where run_ail_names.py placed it: "AIL.OBJ AIL.ASM"."""
    ail = defaultdict(set)
    for r in read_tsv(AIL_MATCH):
        a = int(r["module_start"], 16)
        ail[r["exe"]].add((a, a + AIL_CODE_LEN, f"{r['library']} {r['module']}"))
    out = {}
    for (game, exe), ref in refs.items():
        if ref.layout.kind == "le":
            continue
        img = REF[(game, exe)][1].read_bytes()
        spans = [(a, a + n, f"{lib} {mod}") for a, n, lib, mod in borland_places(game, exe)]
        spans += sorted(ail.get(exe, []))
        spans += [(a, a + n, w) for a, n, w, _p in overlay_info_places(img)]
        out[(game, exe)] = sorted(spans)
    return out


def build_routines(refs, lib, sym2) -> List[Dict]:
    """routines.tsv rows. kind: library (a compiler runtime name, or inside library_spans), stub (an overlay stub
    entry: a jmp far into its overlay; note gives the routine it loads), else code."""
    rids, mkeys, rids_mk = remom_ids(), mesh_keys(), remom_ids_by_mesh_key()
    spans = library_spans(refs)
    rows = []
    for (game, exe), ref in refs.items():
        sp = spans.get((game, exe), [])
        for a, fn in sorted(ref.fns.items()):
            k = ref.key(a)
            within = next((w for s, e, w in sp if s <= a < e), "")
            kind, note = "code", ""
            if fn["segment"].startswith("stub"):
                kind = "stub"
                t = ref.stub_entry.get(a)
                note = f"stub of {ref.key(t)}" if t in ref.fns else "stub"
            elif k in lib:
                kind = "library"
            elif within:
                kind, note = "library", f"in {within}, no public"
            row = {"routine": k, "game": game, "exe": exe, "ref_addr": h6(a), "ref_end": h6(fn["_end"]),
                   "segment": fn["segment"], "file_offset": h6(fn["_file"]) if fn["_file"] is not None else "",
                   "kind": kind, "status": "active", "note": note}
            if game == "MOO2":
                s = sym2.get(a)
                if s:
                    row["symbol"], row["moo2_module"] = s["symbol"], s["module"]
            if game == "MOM":
                row["remom_id"] = rids.get((exe, a), "")
            if fn["_file"] is not None:
                mk = f"{ref.mesh}@{fn['_file']:06X}"
                row["mesh_key"] = mk if mk in mkeys else ""
                if game == "MOM" and not row["remom_id"]:
                    row["remom_id"] = rids_mk.get(mk, "")
            rows.append(row)
    # release-only routines: keyed in the oldest release that holds them (README Keys), from that release's IDB
    for r in read_tsv(RELEASE_ROUTINES):
        rows.append({"routine": r["routine"], "game": r["game"], "exe": r["exe"], "ref_addr": r["addr"],
                     "ref_end": r["end"], "segment": r["segment"], "file_offset": "", "kind": r["kind"],
                     "status": "active", "note": r["note"]})
    rows.sort(key=lambda r: order(r["routine"]))
    return rows


# --------------------------------------------------------------------------- releases.tsv

DEMO_DUMP = DASM / "IDA55_MOMDEM" / "MAGIC.idb.ida55-functions.json"


def demo_map(refs) -> List[Dict[str, str]]:
    """The demo map's rows, with each overlay stub placed by where it jumps: of the stub's claims (the row's and its
    other_claims), the 1.31 stub whose target is the routine the demo map places at the demo stub's jump target. The
    demo map picks the stub claim by similarity alone, and a 5-byte jmp far says little (demo stub126:009D jumps to
    Square_Is_Grasslands but was placed as MAGIC's stub of Square_Is_Desert)."""
    rows = read_tsv(DASM / "IDA55_MOMDEM/MAGIC.demo-map-vs-131.tsv")
    with DEMO_DUMP.open(encoding="utf-8") as fh:
        funcs = json.load(fh)["functions"]
    seg_base = {}
    for f in funcs:
        seg, off = f["start_ea"].split(":")
        seg_base.setdefault(seg, int(f["start_linear"], 16) - int(off, 16))
    jump = {}
    for f in funcs:
        b = bytes.fromhex(f.get("bytes_hex", ""))
        if f["segment"].startswith("stub") and len(b) == 5 and b[0] == 0xEA:
            ovr = "ovr" + f["segment"][4:]
            if ovr in seg_base:
                jump[int(f["start_linear"], 16)] = seg_base[ovr] + int.from_bytes(b[1:3], "little")
    placed = {int(r["start"], 16): (r["program_131"], int(r["start_131"], 16)) for r in rows if r.get("start_131")}
    ref_of = {exe: ref for (game, exe), ref in refs.items() if game == "MOM"}
    for r in rows:
        if r.get("how") != "stub-target" or not r.get("other_claims"):
            continue
        tgt = placed.get(jump.get(int(r["start"], 16), -1))
        if not tgt:
            continue
        claims = [(r["program_131"], int(r["start_131"], 16), r["name"], r["similarity"])]
        for c in r["other_claims"].split():
            exe, a, name, _how, sim = c.split(":")
            claims.append((exe, int(a, 16), name, sim))
        good = [c for c in claims if c[0] in ref_of and c[0] == tgt[0]
                and ref_of[c[0]].stub_entry.get(c[1]) == tgt[1]]
        if len(good) == 1 and good[0][:2] != claims[0][:2]:
            exe, a, _name, sim = good[0]
            r.update(program_131=exe, start_131=f"{a:X}", similarity=sim)
    return rows


def build_releases(refs) -> List[Dict]:
    """releases.tsv rows."""
    release_only = read_tsv(RELEASE_ROUTINES)
    known = {ref.key(a) for ref in refs.values() for a in ref.fns} | {r["routine"] for r in release_only}
    withdrawn = {(r["routine"], r["release"], r["exe"], r["addr"])
                 for r in read_tsv(RELEASE_WITHDRAWN) + read_tsv(RELEASE_MAPS / "release.gap-withdrawn.tsv")}
    rows = []
    taken = set()    # a later map that fills what an earlier one left can repeat a row the earlier one now has

    def add(routine, release, exe, addr, how, code, sim=""):
        if routine in known and (routine, release, exe, addr) not in withdrawn and (routine, release, exe, addr) not in taken:
            taken.add((routine, release, exe, addr))
            rows.append({"routine": routine, "release": release, "exe": exe, "addr": addr, "how": how,
                         "code": code, "similarity": sim})

    for (game, exe), ref in refs.items():
        for a in ref.fns:
            add(ref.key(a), REF_RELEASE[game], exe, h6(a), "reference", "same")
    # MoM: Part D release maps
    for exe in ("WIZARDS", "MAGIC"):
        for rel in MOM_RELEASES:
            for r in read_tsv(RELEASE_MAPS / f"{exe}.{rel}.map.tsv"):
                if not r.get("start_131") or not r.get("linear_start") or \
                        r.get("status_vs_131") in ("new-in-release", "not-found", ""):
                    continue
                add(rkey("MOM", exe, int(r["start_131"], 16)), rel, exe, h6(int(r["linear_start"], 16)),
                    r.get("match") or "address", r["status_vs_131"])
            # what the release map left unplaced, placed by position, calls or stub target (run_release_gap_map.py)
            for r in read_tsv(RELEASE_MAPS / f"{exe}.{rel}.gap-map.tsv"):
                add(rkey("MOM", exe, int(r["start_131"], 16)), rel, exe, h6(int(r["linear_start"], 16)),
                    r["how"], r["code"], r["similarity"])
            # the description cross-match's pairs SimTex_Styles accepted (run_release_xmatch_map.py)
            for r in read_tsv(RELEASE_MAPS / f"{exe}.{rel}.xmatch-map.tsv"):
                add(r["routine"], rel, exe, h6(int(r["linear_start"], 16)), r["how"], r["code"], r["similarity"])
    # placements SimTex_Styles withdrew after a code read (run_momdem_xmatch_map.py): left out of the demo map
    demo_withdrawn = {(r["demo_addr"], r["routine"])
                      for r in read_tsv(RELEASE_MAPS / "MAGIC.IDA55_MOMDEM.withdrawn.tsv")}
    for r in demo_map(refs):
        if r.get("start_131") and r.get("program_131") in ("WIZARDS", "MAGIC") and \
                (h6(int(r["start"], 16)), rkey("MOM", r["program_131"], int(r["start_131"], 16))) not in demo_withdrawn:
            add(rkey("MOM", r["program_131"], int(r["start_131"], 16)), "IDA55_MOMDEM", "MAGIC",
                h6(int(r["start"], 16)), r["how"], r["status"], r.get("similarity", ""))
    for r in read_tsv(RELEASE_MAPS / "MAGIC.IDA55_MOMDEM.gap-map.tsv"):    # what the demo map left (run_release_gap_map)
        add(rkey("MOM", r["program_131"], int(r["start_131"], 16)), "IDA55_MOMDEM", "MAGIC",
            h6(int(r["linear_start"], 16)), r["how"], r["code"], r["similarity"])
    # the description cross-match's pairs SimTex_Styles accepted (run_momdem_xmatch_map.py)
    for r in read_tsv(RELEASE_MAPS / "MAGIC.IDA55_MOMDEM.xmatch-map.tsv"):
        add(rkey("MOM", r["program_131"], int(r["start_131"], 16)), "IDA55_MOMDEM", "MAGIC",
            h6(int(r["linear_start"], 16)), r["how"], r["code"], r["similarity"])
    # MoO1: Part E address maps
    for exe in ("ORION", "STARMAP"):
        for rel in MOO1_RELEASES:
            changed = {r["start"]: r for r in read_tsv(DASM / rel / f"{exe}.changed-vs-130.tsv")}
            for r in read_tsv(DASM / rel / f"{exe}.address-map-vs-130.tsv"):
                if not r.get("start") or r["how"] == "unplaced":
                    continue
                c = changed.get(r["start"])
                add(rkey("MOO1", exe, int(r["start_130"], 16)), rel, exe, h6(int(r["start"], 16)), r["how"],
                    c["kind"] if c else "same", c["similarity"] if c else "")
            # the description cross-match's pairs SimTex_Styles accepted (run_release_xmatch_map.py)
            for r in read_tsv(RELEASE_MAPS / f"{exe}.{rel}.xmatch-map.tsv"):
                add(r["routine"], rel, exe, h6(int(r["linear_start"], 16)), r["how"], r["code"], r["similarity"])
    # functions made after the Part E maps where IDA had left a 1.3 routine's code outside any function
    # (run_moo1_gap_map.py: the OVERLAY.LIB slots)
    # and the same for every MoM and MoO1 release since (run_release_gap_map.py: patch-function-fix-19)
    for r in read_tsv(RELEASE_MAPS / "moo1.gap-map.tsv") + read_tsv(RELEASE_MAPS / "release.gap-map.tsv"):
        add(r["routine"], r["release"], r["exe"], h6(int(r["linear_start"], 16)), r["how"], r["code"], r["similarity"])
    # Star Lords: run_starlords_map.py's pairs (MS C / NE; its own how, code and similarity)
    for exe in ("STARLORD", "VORTEX"):
        for r in read_tsv(DASM / "IDA55_SL" / f"{exe}.moo1-map.tsv"):
            if r.get("moo1_exe") and r.get("moo1_ref_addr"):
                add(rkey("MOO1", r["moo1_exe"], int(r["moo1_ref_addr"], 16)), "IDA55_SL", exe,
                    h6(int(r["sl_addr"], 16)), r["how"], r["code"], r["similarity"])
        # the description cross-match's pairs SimTex_Styles accepted (run_sl_xmatch_map.py)
        for r in read_tsv(RELEASE_MAPS / f"{exe}.IDA55_SL.xmatch-map.tsv"):
            add(rkey("MOO1", r["moo1_exe"], int(r["moo1_ref_addr"], 16)), "IDA55_SL", exe,
                h6(int(r["linear_start"], 16)), r["how"], r["code"], r["similarity"])
    # Civizard: the Civizard repo's pairs at a WIZARDS.idb routine start (run_civizard_map.py); how cmk-repo, code
    # the repo's mark (checked / read / provisional).
    # placements SimTex_Styles withdrew after a code read (run_cmk_xmatch_map.py): left out of Civizard's maps
    cmk_withdrawn = {(r["exe"], r["address"].upper(), r["routine"])
                     for r in read_tsv(RELEASE_MAPS / "IDA55_CMK.withdrawn.tsv")}
    for r in read_tsv(DASM / "IDA55_CMK" / "WIZARDS.mom-map.tsv"):
        if r.get("civizard_routine") and \
                (r["civ_exe"], r["civ_addr"].upper(), r["civizard_routine"]) not in cmk_withdrawn:
            add(r["civizard_routine"], "IDA55_CMK", r["civ_exe"], r["civ_addr"], "cmk-repo", r["civizard_mark"])
    # Civizard's code overlays, one IDB each (run_civizard_overlays.py; exe = the BMF's name): the repo's pairs as
    # above, else run_civizard_overlay_map.py's own (strings / call-target / shape, its code and similarity)
    for path in sorted((DASM / "IDA55_CMK").glob("*.mom-map.tsv")):
        if path.name == "WIZARDS.mom-map.tsv":
            continue
        for r in read_tsv(path):
            if (r.get("civ_exe"), r.get("civ_addr", "").upper(), r.get("civizard_routine")) in cmk_withdrawn:
                continue
            if r.get("civizard_routine") and r.get("civizard_mark"):
                add(r["civizard_routine"], "IDA55_CMK", r["civ_exe"], r["civ_addr"], "cmk-repo", r["civizard_mark"])
            elif r.get("civizard_routine"):
                add(r["civizard_routine"], "IDA55_CMK", r["civ_exe"], r["civ_addr"], r["how"], r["code"],
                    r["similarity"])
    for r in read_tsv(RELEASE_MAPS / "WIZARDS.IDA55_CMK.gap-map.tsv"):     # what the repo's pairs left (gap matcher)
        add(rkey("MOM", "WIZARDS", int(r["start_131"], 16)), "IDA55_CMK", "WIZARDS",
            f"{int(r['linear_start'], 16):08X}", r["how"], r["code"], r["similarity"])
    # the description cross-match's pairs SimTex_Styles accepted (run_cmk_xmatch_map.py)
    for r in read_tsv(RELEASE_MAPS / "IDA55_CMK.xmatch-map.tsv"):
        add(r["routine"], "IDA55_CMK", r["exe"], r["address"], r["how"], r["code"], r["similarity"])
    # release-only routines: the reference-style row in their own release, then their copies in other releases and
    # the placements of reference routines from SimTex_Styles' tier-3 review (run_release_routines.py)
    for r in release_only:
        add(r["routine"], r["release"], r["exe"], r["addr"], "reference", "same")
    for r in read_tsv(RELEASE_COPIES):
        add(r["routine"], r["release"], r["exe"], r["addr"], r["how"], r["code"], r["similarity"])
    # MoO2: each version's own symbols, by (symbol, module, ordinal)
    ref2 = refs[("MOO2", "ORION2")]
    sym2 = moo2_symbols()

    def by_symbol(entries):
        out, seen = {}, Counter()
        for addr, symbol, module in sorted(entries):
            k = (symbol, module_key(module))
            out[k + (seen[k],)] = addr
            seen[k] += 1
        return out

    ref_by = by_symbol((a, s["symbol"], s["module"]) for a, s in sym2.items() if a in ref2.fns)
    ref_shape = {}
    for rel in MOO2_RELEASES:
        syms = read_tsv(DASM / rel / "ORION2.symbols.tsv")
        dump_path = DASM / rel / "ORION2.idb.ida55-functions.json"
        fns = {int(f["start_linear"], 16): f for f in json.loads(dump_path.read_text(encoding="utf-8"))["functions"]}
        rel_by = by_symbol((int(r["address"], 16), r["symbol"], r["module"]) for r in syms
                           if r["outcome"] == "function" and int(r["address"], 16) in fns)
        for k, a in ref_by.items():
            b = rel_by.get(k)
            if b is None:
                continue
            if a not in ref_shape:
                ref_shape[a] = disasm(ref2.code(ref2.fns[a]), 32)
            same = same_but_epilogue(disasm(bytes.fromhex(fns[b].get("bytes_hex") or ""), 32), ref_shape[a])
            add(ref2.key(a), rel, "ORION2", h6(b), "symbol", "same" if same else "changed")
    rows.sort(key=lambda r: (order(r["routine"]), r["release"]))
    return rows


# --------------------------------------------------------------------------- pairs.tsv

class Pairs:
    """Pair rows by (a, b), and the groups the accepted same / descendant pairs make so far."""

    def __init__(self):
        self.rows: Dict[Tuple[str, str], Dict] = {}
        self.up: Dict[str, str] = {}
        self.exes: Dict[str, Counter] = {}

    def find(self, x: str) -> str:
        """Group root."""
        self.up.setdefault(x, x)
        while self.up[x] != x:
            self.up[x] = self.up[self.up[x]]
            x = self.up[x]
        return x

    def exes_of(self, x: str) -> Counter:
        """EXEs in x's group."""
        r = self.find(x)
        return self.exes.setdefault(r, Counter({x.split(".")[1]: 1}))

    def would_clash(self, x: str, y: str) -> bool:
        """Joining x and y would put two routines of one EXE in one group."""
        if self.find(x) == self.find(y):
            return False
        return bool(set(self.exes_of(x)) & set(self.exes_of(y)))

    def join(self, x: str, y: str) -> None:
        """Join the groups of x and y."""
        ex, ey = self.exes_of(x), self.exes_of(y)
        rx, ry = self.find(x), self.find(y)
        if rx != ry:
            self.up[ry] = rx
            self.exes[rx] = ex + ey
            self.exes.pop(ry, None)

    @staticmethod
    def ab(x: str, y: str) -> Tuple[str, str]:
        """Earlier first."""
        return (x, y) if order(x) < order(y) else (y, x)

    def get(self, x, y):
        """The row of a pair, if any."""
        return self.rows.get(self.ab(x, y))

    def add(self, x, y, kind, status, source, evidence, reviewer="", day=TODAY) -> Dict:
        """Add a pair unless one exists; returns the row."""
        a, b = self.ab(x, y)
        if (a, b) in self.rows:
            return self.rows[(a, b)]
        row = {"a": a, "b": b, "kind": kind, "status": status, "source": source, "evidence": evidence,
               "reviewer": reviewer, "date": day}
        self.rows[(a, b)] = row
        if status == "accepted" and kind in ("same", "descendant"):
            self.join(a, b)
        return row


TAIL_MAX = 2
_FLOW_END = re.compile(r"^(?:ret|retf|iret|jmp|ljmp)$")


def flow_end(ins: List[Tuple[str, str]], k: int) -> bool:
    """Instruction k ends the flow: ret / retf / iret / jmp, or int 21h with ah = 4Ch (DOS exit) set before it."""
    m, o = ins[k]
    if _FLOW_END.match(m):
        return True
    return m == "int" and o == "0x21" and any(x == ("mov", "ah, 0x4c") for x in ins[max(0, k - 4):k])


def ins_name(ins: List[Tuple[str, str]]) -> str:
    """The last instruction's mnemonic."""
    return ins[-1][0] if ins else ""


def tail_pairs(ia: Dict, ib: Dict, done_a: set, done_b: set) -> Dict[Tuple[int, int], str]:
    """Pairs whose shapes are equal up to a flow end, one side then having 1..TAIL_MAX dead instructions more; or
    equal but for a last ret / retf that one IDB left out of the function."""
    def norm(ins):
        return [f"{m} {norm_ops(m, o)}" for m, o in ins]

    def heads(info, done):
        # digest of every prefix that drops a dead tail of 1..TAIL_MAX -> routines
        out = defaultdict(list)
        for x, (n, _m, ins, *_rest) in info.items():
            if x in done or n - TAIL_MAX < SHAPE_MIN_INSNS:
                continue
            sh = norm(ins)
            for t in range(1, TAIL_MAX + 1):
                if flow_end(ins, n - t - 1):
                    out[digest("\n".join(sh[:n - t]))].append((x, t))
            # the other IDB ended the function one instruction early, before its ret / retf (STARMAP's
            # Transition_Interlace_Push stops at pop bp; WIZARDS' UU_VGA_InterleavedFlip takes the retf)
            if ins[-1][0] in ("ret", "retf") and not flow_end(ins, n - 2):
                out[digest("\n".join(sh[:n - 1]))].append((x, -1))
        return out

    def whole(info, done):
        out = defaultdict(list)
        for x, (n, _m, ins, *_rest) in info.items():
            if x not in done and n >= SHAPE_MIN_INSNS:
                out[digest("\n".join(norm(ins)))].append(x)
        return out

    found: Dict[Tuple[int, int], str] = {}
    wa, wb = whole(ia, done_a), whole(ib, done_b)
    for heads_, whole_, a_side in ((heads(ib, done_b), wa, True), (heads(ia, done_a), wb, False)):
        for d, lst in heads_.items():
            other = whole_.get(d, [])
            if len(lst) != 1 or len(other) != 1:
                continue
            (x, t), y = lst[0], other[0]
            a, b = (y, x) if a_side else (x, y)
            n = min(ia[a][0], ib[b][0])
            found[(a, b)] = (f"{n} instructions, same instructions; one IDB's function has {t} dead instruction(s) "
                             f"more after the flow ends" if t > 0 else
                             f"{n} instructions, same instructions; one IDB ends the function before its last "
                             f"{ins_name(ib[b][2] if a_side else ia[a][2])}")
    ca, cb = Counter(a for a, _ in found), Counter(b for _, b in found)
    return {k: v for k, v in found.items() if ca[k[0]] == 1 and cb[k[1]] == 1}


def code_pairs(refs, A: Ref, B: Ref, lib_keys: set) -> Tuple[List[Tuple[int, int, str]], Counter]:
    """Same-code pairs between two 16-bit databases.

    Two routines are candidates when their instructions are equal with addresses blanked (shape). One routine of a
    shape on each side, or one of a relocation-masked byte pattern among several of a shape, pairs at once; under
    SHAPE_MIN_INSNS instructions, and among look-alikes, only next to a paired neighbour (the same object-file
    layout; across games a look-alike needs paired neighbours on both sides, since MoM inserted routines: MoM's
Print_Integer_Centered follows Print_Integer_Right). Every pair must agree with the calls: where a routine's k-th callee is already paired, the other
    routine's k-th callee must be its partner (Print_Integer_Right is not Print_Integer_Centered). A callee with no
    partner is no evidence either way (MAGIC's Selection_Box calls its own Do_Toggle_Pages where WIZARDS' calls
    PageFlip_FX)."""
    stats = Counter()

    def index(ref):
        by_shape = defaultdict(list)
        info = {}
        for a, fn in ref.fns.items():
            ins, s, calls = ref.shapes(a)
            if not ins:
                continue
            info[a] = (len(ins), digest(ref.masked(fn)), ins, calls, digest(constants(ins)))
            by_shape[s].append(a)
        return by_shape, info

    sa, ia = index(A)
    sb, ib = index(B)
    strong: Dict[Tuple[int, int], str] = {}
    weak: Dict[Tuple[int, int], str] = {}
    for s, la in sa.items():
        lb = sb.get(s)
        if not lb:
            continue
        cands = []
        if len(la) == 1 and len(lb) == 1:
            cands = [(la[0], lb[0])]
        else:
            ma, mb = defaultdict(list), defaultdict(list)
            for a in la:
                ma[ia[a][1]].append(a)
            for b in lb:
                mb[ib[b][1]].append(b)
            for m, xs in ma.items():
                ys = mb.get(m, [])
                if len(xs) == 1 and len(ys) == 1:
                    cands.append((xs[0], ys[0]))
            left_a = [a for a in la if a not in {c[0] for c in cands}]
            left_b = [b for b in lb if b not in {c[1] for c in cands}]
            ka, kb = defaultdict(list), defaultdict(list)       # look-alikes told apart by their constants
            for a in left_a:
                ka[ia[a][4]].append(a)
            for b in left_b:
                kb[ib[b][4]].append(b)
            for k, xs in ka.items():
                ys = kb.get(k, [])
                if len(xs) == 1 and len(ys) == 1 and len(set(ka) | set(kb)) > 1:
                    a, b = xs[0], ys[0]
                    strong[(a, b)] = f"{ia[a][0]} instructions, same instructions as {len(la)} / {len(lb)} " \
                                     f"look-alikes; told apart by their constants; addresses differ"
            left_a = [a for a in left_a if not any(k[0] == a for k in strong)]
            left_b = [b for b in left_b if not any(k[1] == b for k in strong)]
            for a in left_a:
                for b in left_b:
                    weak[(a, b)] = f"{ia[a][0]} instructions, same instructions as {len(la)} / {len(lb)} " \
                                   f"look-alikes; addresses differ"
        for a, b in cands:
            n = ia[a][0]
            if ia[a][1] == ib[b][1]:
                strong[(a, b)] = f"{n} instructions, bytes equal with relocations masked"
                continue
            diff = sum(1 for p, q in zip(ia[a][2], ib[b][2]) if p != q)
            ev = f"{n} instructions, same instructions; {diff} differ only in addresses (data offsets, call " \
                 f"targets, cs: variables)"
            (weak if n < SHAPE_MIN_INSNS else strong)[(a, b)] = ev

    paired: Dict[int, int] = {}
    rpaired: Dict[int, int] = {}
    evidence: Dict[int, str] = {}

    def consistent(a, b) -> bool:
        for x, y in zip(ia[a][3], ib[b][3]):
            if x is not None and x in paired and paired[x] != y:
                return False
            if y is not None and y in rpaired and rpaired[y] != x:
                return False
        return True

    def accept(a, b, ev):
        paired[a], rpaired[b], evidence[a] = b, a, ev

    def prune():
        while True:
            bad = [a for a, b in paired.items() if not consistent(a, b)]
            if not bad:
                return
            for a in bad:
                b = paired.pop(a)
                rpaired.pop(b, None)
                strong.pop((a, b), None)
                weak.pop((a, b), None)
                stats["calls disagree"] += 1

    for (a, b), ev in strong.items():
        accept(a, b, ev)
    prune()
    # one IDB counts a dead tail the other doesn't (WIZARDS' Text_Add_CRLF_Print ends at its int 21h exit, MAGIC's
    # takes the unreachable pop bp / retf after it): equal shapes up to a flow end, then at most TAIL_MAX more
    # instructions on one side; unique both ways among the routines still unpaired
    for (a, b), ev in tail_pairs(ia, ib, set(paired), set(rpaired)).items():
        strong[(a, b)] = ev
        accept(a, b, ev)
        stats["paired with a dead tail"] += 1
    prune()
    sorted_a, sorted_b = sorted(A.fns), sorted(B.fns)
    pos_a = {a: i for i, a in enumerate(sorted_a)}
    pos_b = {b: i for i, b in enumerate(sorted_b)}
    both_sides = A.game != B.game             # across games routines were inserted: a look-alike needs both neighbours
    work = list(paired.items())
    while work:                               # from each pair, step to the next routine on both sides
        x, y = work.pop()
        if paired.get(x) != y:
            continue
        i, j = pos_a[x], pos_b[y]
        for d in (-1, 1):
            if not (0 <= i + d < len(sorted_a) and 0 <= j + d < len(sorted_b)):
                continue
            a, b = sorted_a[i + d], sorted_b[j + d]
            ev = weak.get((a, b))
            if ev is None or a in paired or b in rpaired or not consistent(a, b):
                continue
            note = f"; next to the pair {h6(x)}/{h6(y)}"
            if both_sides and "look-alikes" in ev:
                k, m = i + 2 * d, j + 2 * d
                if not (0 <= k < len(sorted_a) and 0 <= m < len(sorted_b)) or \
                        paired.get(sorted_a[k]) != sorted_b[m]:
                    continue
                note = f"; between the pairs {h6(x)}/{h6(y)} and {h6(sorted_a[k])}/{h6(sorted_b[m])}"
            accept(a, b, ev + note)
            stats["paired short"] += 1
            work.append((a, b))
    prune()
    stats["paired"] = len(paired)
    stats["unsettled (short or look-alike)"] += len({a for a, _ in weak if a not in paired})
    return [(a, b, evidence[a]) for a, b in paired.items()], stats


def omm_pairs() -> Dict[Tuple[str, int, str, int], str]:
    """moo1_130's byte matches with MoM (re/orion_mom_match.tsv, re/starmap_mom_match.tsv):
    (MoO1 exe, linear, MoM exe, MoM linear) -> how. Their seg:off is in the 0x1000 frame, so seg*16+off is already the
    ledger's 0x10000-frame address. Names in them are not used (ghidra_name follows moo1_130's renames)."""
    out = {}
    for exe, path in MOO1_MOM_MATCH.items():
        if not path.is_file():
            continue
        col = exe.lower()
        for r in read_tsv(path):
            m = re.match(r"^(WIZARDS|MAGIC) ([0-9A-Fa-f]{4}):([0-9A-Fa-f]{4})$", r["mom"])
            o = re.match(r"^([0-9A-Fa-f]{4}):([0-9A-Fa-f]{4})$", r[col])
            if m and o:
                out[(exe, int(o.group(1), 16) * 16 + int(o.group(2), 16), m.group(1),
                     int(m.group(2), 16) * 16 + int(m.group(3), 16))] = r["how"]
    return out


def moo2_by_symbol(sym2) -> Dict[Tuple[str, str], int]:
    """(linker symbol, module stem) -> ORION2 address."""
    return {(s["symbol"], module_stem(s["module"])): a for a, s in sym2.items()}


def moo2_by_name(sym2) -> Dict[Tuple[str, str], int]:
    """(C name, module stem) -> ORION2 address."""
    return {(s["name"], module_stem(s["module"])): a for a, s in sym2.items()}


def parse_reviewed(text: str) -> Tuple[str, str]:
    """'2026-12-07 Jim; SimTex_Styles agreed' -> ('Jim', '2026-12-07')."""
    m = re.search(r"(\d{4}-\d{2}-\d{2})", text or "")
    day = m.group(1) if m else ""
    for who in ("Jim", "SimTex_Styles", "Piethawn"):
        if re.search(rf"\b{who}\b", text or ""):
            return who, day
    return "", day


def build_pairs(refs, sym2, lib_keys, old: List[Dict], log: List[str]) -> List[Dict]:
    """pairs.tsv rows."""
    P = Pairs()
    known = {ref.key(a) for ref in refs.values() for a in ref.fns}
    # reviewed rows first: never rewritten
    for r in old:                                 # rows a person reviewed; rule rows are derived again
        if r.get("reviewer") and r["reviewer"] != "rule":
            P.rows[(r["a"], r["b"])] = dict(r)
            if r["status"] == "accepted" and r["kind"] in ("same", "descendant"):
                P.join(r["a"], r["b"])
    clashes: List[str] = []

    def add_same(x, y, source, evidence):
        """An accepted same pair by rule, unless it would put two routines of one EXE in one group."""
        if P.get(x, y):
            return
        if P.would_clash(x, y):
            clashes.append(f"{source}: {x} {y}: joins groups that share an EXE ({evidence[:120]})")
            return
        P.add(x, y, "same", "accepted", source, evidence, "rule")
    ref2 = refs[("MOO2", "ORION2")]
    by_sym, by_name = moo2_by_symbol(sym2), moo2_by_name(sym2)

    # 0. a release-only routine in two EXEs of one release (Star Lords' STARLORD and VORTEX) is two routines joined
    # by a same pair, as SimTex_Styles' tier-3 review gave them (run_release_routines.py): reviewed rows
    for r in read_tsv(RELEASE_PAIRS):
        if not P.get(r["a"], r["b"]):
            P.add(r["a"], r["b"], r["kind"], r["status"], r["source"], r["evidence"], r["reviewer"], r["date"])

    # 1. same pairs by code: WIZARDS/MAGIC, ORION/STARMAP, MoO1/MoM
    omm = omm_pairs()
    combos = [(("MOM", "WIZARDS"), ("MOM", "MAGIC")), (("MOO1", "ORION"), ("MOO1", "STARMAP")),
              (("MOO1", "ORION"), ("MOM", "WIZARDS")), (("MOO1", "ORION"), ("MOM", "MAGIC")),
              (("MOO1", "STARMAP"), ("MOM", "WIZARDS")), (("MOO1", "STARMAP"), ("MOM", "MAGIC"))]
    for ka, kb in combos:
        A, B = refs[ka], refs[kb]
        found, stats = code_pairs(refs, A, B, lib_keys)
        log.append(f"code compare {A.exe}/{B.exe}: {dict(stats)}")
        for a, b, ev in found:
            src = "code compare"
            if A.game == "MOO1" and B.game == "MOM":
                how = omm.get((A.exe, a, B.exe, b))
                if how:
                    src += f"; {A.exe.lower()}_mom_match {how}"
            add_same(A.key(a), B.key(b), src, ev)
    # SimTex_Styles' hand-checked same pairs (seeded once) that the code compare did not reach
    if SEED_SAME:
        dates = {r["routine"]: r["date"] for r in read_tsv(SEED_TIER3)} if SEED_TIER3 else {}
        n = 0
        for r in read_tsv(SEED_SAME):
            if P.get(r["wizards_key"], r["magic_key"]):
                continue
            ev = f"checked by hand: {r['wizards_ida_name']} / {r['magic_ida_name']}, {r['size_w']} / {r['size_m']} " \
                 f"bytes" + (f"; {r['note']}" if r.get("note") else "")
            P.add(r["wizards_key"], r["magic_key"], "same", "accepted", "hand", ev, "SimTex_Styles",
                  dates.get(r["wizards_key"], TODAY))
            n += 1
        log.append(f"seeded {n} same pairs from {SEED_SAME} (the rest the code compare found)")
    # moo1_130 match rows the code compare did not confirm
    miss = Counter()
    for (m1, o, exe, m), how in omm.items():
        if how == "unmatched":
            continue
        x, y = rkey("MOO1", m1, o), rkey("MOM", exe, m)
        if not P.get(x, y):
            miss[(m1, how)] += 1
    log.append(f"moo1_130 <exe>_mom_match rows not confirmed by the code compare (not pairs): {dict(miss)}")

    # 2. moo2-names tables: MATCH -> same; lineage -> descendant; review analogue -> analogue
    moo1_took: Dict[str, Dict] = {}               # routine -> its last moo1_130 rename
    moo1_old: Dict[Tuple[str, str], List[str]] = defaultdict(list)   # (routine, new name) -> its earlier names
    if MOO1_NAME_MAP.is_file():
        for r in read_tsv(MOO1_NAME_MAP):
            if r["kind"] == "function":
                moo1_took[r["routine"]] = r
                moo1_old[(r["routine"], r["new_name"])] += [r["old_name"]] + moo1_old.get((r["routine"], r["old_name"]), [])
    n_circular = 0
    accepted = read_tsv(MOO2_NAMES / "lineage-accepted.tsv")
    acc_by = {(r["exe"], r["ida_name_before"], r["moo2_name"]): r for r in accepted}
    for exe, game in (("WIZARDS", "MOM"), ("MAGIC", "MOM"), ("ORION", "MOO1"), ("STARMAP", "MOO1")):
        shift = 0x10000 if game == "MOO1" else 0

        def moo2_key(r):
            stem = module_stem(r["moo2_module"])
            a2 = by_sym.get((r["moo2_symbol"], stem)) if r.get("moo2_symbol") else None
            if a2 is None:
                a2 = by_name.get((r["moo2_name"], stem))
            return ref2.key(a2) if a2 is not None and a2 in ref2.fns else None

        for r in read_tsv(MOO2_NAMES / f"{exe}.moo2-names.tsv"):
            if r["confidence"] != "MATCH":
                continue
            x, y = rkey(game, exe, int(r["ida_start"], 16) + shift), moo2_key(r)
            took = moo1_took.get(x)
            if took and took["new_name"] == r["moo2_name"] and took["old_name"] != r["moo2_name"] and \
                    "moo1_130 source comment" not in r["evidence"]:
                n_circular += 1               # moo1_130 took this name from the ledger: the name is not evidence
                continue
            if x in known and y:
                add_same(x, y, "mesh MATCH", r["evidence"])
            else:
                log.append(f"MATCH row not placed: {exe} {r['ida_start']} {r['current_name']} -> {r['moo2_name']}")
        for r in read_tsv(MOO2_NAMES / f"{exe}.moo2-names.lineage.tsv"):
            x, y = rkey(game, exe, int(r["ida_start"], 16) + shift), moo2_key(r)
            if x not in known or not y:
                log.append(f"lineage row not placed: {exe} {r['ida_start']} {r['current_name']} -> {r['moo2_name']}")
                continue
            acc = next((acc_by[k] for k in ((exe, nm, r["moo2_name"]) for nm in
                                            [r["current_name"]] + moo1_old.get((x, r["current_name"]), []))
                        if k in acc_by), None)
            if acc and acc["status"] in ("accepted", "rejected"):
                who, day = parse_reviewed(acc["reviewed"])
                P.add(x, y, acc.get("kind") or "descendant", acc["status"], "moo2_lineage", acc["evidence"],
                      who, day or TODAY)
            elif r["confidence"] == "LINEAGE":
                P.add(x, y, "descendant", "proposed", "moo2_lineage", r["evidence"])
        for r in read_tsv(MOO2_NAMES / f"{exe}.moo2-names.review.tsv"):
            if r["confidence"] != "review: analogue":
                continue
            x, y = rkey(game, exe, int(r["ida_start"], 16) + shift), moo2_key(r)
            if x in known and y:
                P.add(x, y, "analogue", "proposed", "moo2_names review", r["evidence"])
    log.append(f"moo2-names MATCH rows skipped, the MoO1 name came from this ledger (moo1_130 name_map): "
               f"{n_circular}")
    # lineage-accepted rows that are not MoM/MoO1 <-> MoO2 (analogues inside MoM: DESBOX)
    remom_key = {}
    for row in ROUTINES_CACHE:
        if row.get("remom_id"):
            remom_key.setdefault(row["remom_id"], row["routine"])
    names_in = defaultdict(list)            # the names lineage-accepted.tsv was written against: the named C: IDBs
    for exe in ("WIZARDS", "MAGIC"):        # as they were before the ledger's names went in (2026-12-18)
        path = ROOT / f"in/{exe}.idb.pre-ledger-names.ida55-functions.json"
        for fn in json.loads(path.read_text(encoding="utf-8"))["functions"]:
            names_in[(exe, fn["name"])].append(rkey("MOM", exe, int(fn["start_linear"], 16)))
    for r in accepted:
        if r.get("kind") != "analogue":
            continue
        x = remom_key.get(norm_remom_id(r.get("remom_id", "")))
        xs = [x] if x else names_in.get((r["exe"], r["ida_name_before"]), [])
        a2 = by_name.get((r["moo2_name"], module_stem(r["moo2_module"])))
        y = ref2.key(a2) if a2 is not None and a2 in ref2.fns else None
        if len(xs) == 1 and y:
            who, day = parse_reviewed(r["reviewed"])
            P.add(xs[0], y, "analogue", r["status"], "hand", r["evidence"], who, day or TODAY)
        else:
            log.append(f"analogue row not placed: {r['exe']} {r['ida_name_before']} -> {r['moo2_name']}")

    # 3. counterparts table: proposals
    n_cp = Counter()
    for r in read_counterparts():
        x = remom_key.get(norm_remom_id(r["id"]))
        mod, nm = r["moo2_module"].upper(), r["moo2_name"]
        a2 = by_sym.get((nm, mod))
        if a2 is None:
            a2 = by_name.get((nm[:-1] if nm.endswith("_") else nm, mod))
        if not x or a2 is None or a2 not in ref2.fns:
            n_cp["not placed"] += 1
            continue
        y = ref2.key(a2)
        if P.get(x, y):
            n_cp["already a pair"] += 1
            continue
        c = r["comment"]
        kind = "analogue" if ("¿" in c or c.lstrip("/ ").startswith("~")) else "descendant"
        P.add(x, y, kind, "proposed", f"counterparts {norm_remom_id(r['id'])}", c)
        n_cp[f"proposed {kind}"] += 1
    log.append(f"counterparts table: {dict(n_cp)}")
    log.extend(f"dropped: {c}" for c in clashes)

    # proposed rows of the old file keep their date, and so do rule rows derived again unchanged
    for r in old:
        row = P.rows.get((r["a"], r["b"]))
        if not row:
            continue
        if not r.get("reviewer") and row["status"] == "proposed":
            row["date"] = r["date"]
        elif r.get("reviewer") == "rule" and all(row[c] == r[c] for c in PAIR_COLS if c != "date"):
            row["date"] = r["date"]
    return sorted(P.rows.values(), key=lambda r: (order(r["a"]), order(r["b"])))


def read_counterparts() -> List[Dict]:
    """SimTex-MoO2-Counterparts.fwv rows: fixed-width columns cut at the header's column starts."""
    lines = COUNTERPARTS.read_text(encoding="utf-8").splitlines()
    head = lines[0]
    cols = [(m.group(0), m.start()) for m in re.finditer(r"\S+", head)]
    out = []
    for line in lines[1:]:
        if not line.strip():
            continue
        r = {}
        for i, (name, start) in enumerate(cols):
            end = cols[i + 1][1] if i + 1 < len(cols) else None
            r[name] = (line[start:end] if end else line[start:]).strip()
        out.append(r)
    return out


ROUTINES_CACHE: List[Dict] = []
SEED_SAME: Optional[Path] = None
SEED_TIER3: Optional[Path] = None


# --------------------------------------------------------------------------- names.tsv

def build_names(routines, lib, sym2, old: List[Dict], seed: Optional[Path], log: List[str]) -> List[Dict]:
    """names.tsv: tier 1-2 rewritten, tier 3 kept (and seeded once)."""
    rows: Dict[str, Dict] = {}
    by_key = {r["routine"]: r for r in routines}
    for k, v in lib.items():
        if k in by_key:
            rows[k] = {"routine": k, "name": v["name"], "tier": "1", "source": v["source"], "reason": "",
                       "date": TODAY}
    for r in routines:
        if r["game"] != "MOO2" or not r.get("symbol"):
            continue
        a = int(r["ref_addr"], 16)
        s = sym2[a]
        if is_watcom_runtime(s["module"]):
            rows[r["routine"]] = {"routine": r["routine"], "name": s["name"], "tier": "1",
                                  "source": f"Watcom {s['module']}", "reason": "", "date": TODAY}
        else:
            rows[r["routine"]] = {"routine": r["routine"], "name": s["name"], "tier": "2",
                                  "source": f"ORION2 symbol {s['symbol']}", "reason": "", "date": TODAY}
    # tier 1-2 rows of the old file keep their date when unchanged
    for r in old:
        n = rows.get(r["routine"])
        if n and r["tier"] in ("1", "2") and (n["name"], n["tier"], n["source"]) == (r["name"], r["tier"], r["source"]):
            n["date"] = r["date"]
    tier3 = [r for r in old if r["tier"] == "3"]
    if seed:
        have = {r["routine"] for r in tier3}
        added = [r for r in read_tsv(seed) if r.get("tier") == "3" and r["routine"] not in have]
        log.append(f"seeded {len(added)} tier 3 rows from {seed}")
        tier3 += added
    for r in tier3:
        if r["routine"] in rows:
            log.append(f"tier 3 row on a routine with a tier {rows[r['routine']]['tier']} row: {r['routine']} "
                       f"{r['name']} (kept the tier 3 row out)")
            continue
        rows[r["routine"]] = {c: r.get(c, "") for c in NAME_COLS}
    for r in rows.values():
        if r["routine"] not in by_key:
            log.append(f"name on an unknown routine: {r['routine']} {r['name']}")
    return sorted(rows.values(), key=lambda r: order(r["routine"]))


# --------------------------------------------------------------------------- main

def main(argv=None) -> int:
    """Rebuild the generated ledger files."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--seed-tier3", type=Path)
    ap.add_argument("--seed-same-pairs", type=Path)
    ap.add_argument("--ledger", type=Path, default=LEDGER)
    args = ap.parse_args(argv)
    global SEED_SAME, SEED_TIER3
    SEED_SAME, SEED_TIER3 = args.seed_same_pairs, args.seed_tier3
    log: List[str] = []
    refs = load_refs()
    log += refs[("MOO2", "ORION2")].symbol_log
    lib = library_rows(refs)
    sym2 = moo2_symbols()
    routines = build_routines(refs, lib, sym2)
    moo2_library_kinds(routines)
    ROUTINES_CACHE[:] = routines
    lib_keys = {r["routine"] for r in routines if r["kind"] == "library"}
    releases = build_releases(refs)
    pairs = build_pairs(refs, sym2, lib_keys, read_tsv(args.ledger / "pairs.tsv"), log)
    names = build_names(routines, lib, sym2, read_tsv(args.ledger / "names.tsv"), args.seed_tier3, log)
    remom_tag_fallback(routines, pairs, names, log)
    n = {f: write_tsv(args.ledger / f, cols, rows) for f, cols, rows in (
        ("routines.tsv", ROUTINE_COLS, routines), ("releases.tsv", RELEASE_COLS, releases),
        ("pairs.tsv", PAIR_COLS, pairs), ("names.tsv", NAME_COLS, names))}
    for line in log:
        print(line)
    print(json.dumps(n))
    c = Counter((r["kind"], r["status"], r["source"].split(";")[0].split(" ")[0]) for r in pairs)
    for k, v in sorted(c.items()):
        print(f"pairs {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
