"""Tests for the function mesh (function_mesh/mesh.py, run_function_mesh.py)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from function_mesh import mesh

ROOT = Path(__file__).resolve().parent.parent


def node(names=None, edges=None, cls="game", conflicts=None):
    """A Node for level tests."""
    n = mesh.Node("WZD", 0x100, cls=cls)
    n.names = dict(names or {})
    n.edges = list(edges or [])
    n.conflicts = list(conflicts or [])
    return n


def edge(project, kind, name="F"):
    """A source edge."""
    return {"project": project, "kind": kind, "file": "a.c", "name": name, "line": "1", "evidence": ""}


class LevelTest(unittest.TestCase):
    """Confidence levels, most severe first."""

    def test_match_needs_a_disassembler(self):
        """A match edge counts only where IDA or Ghidra starts a function."""
        self.assertEqual(mesh.level_of(node({"ida": "F", "map": "_F"}, [edge("mom131", "match")])), "MATCH")
        self.assertEqual(mesh.level_of(node({"map": "_F"}, [edge("mom131", "match")])), "AGREED")

    def test_conflict_wins(self):
        """A conflict outranks a match."""
        n = node({"ida": "F"}, [edge("mom131", "match")], conflicts=["x"])
        self.assertEqual(mesh.level_of(n), "CONFLICT")

    def test_hole_and_single(self):
        """No source edge: HOLE for game code, SINGLE for library code; a todo marker is no source."""
        self.assertEqual(mesh.level_of(node({"ida": "F", "ghidra": "F"})), "HOLE")
        self.assertEqual(mesh.level_of(node({"ida": "F"}, [edge("remom", "marker-todo", "")])), "HOLE")
        self.assertEqual(mesh.level_of(node({"ida": "F"}, cls="borland-rtl")), "SINGLE")

    def test_agreed(self):
        """Two evidence classes, one a source edge."""
        self.assertEqual(mesh.level_of(node({"ida": "F"}, [edge("remom", "marker")])), "AGREED")
        self.assertEqual(mesh.level_of(node({}, [edge("remom", "marker")])), "SINGLE")

    def test_release_levels(self):
        """A MoM release's carried edges: "same" gives CARRIED, "near" / "changed" ADAPTED, below a link."""
        self.assertEqual(mesh.level_of(node({"ida": "F"}, [edge("mom131", "same"), edge("remom", "same")])), "CARRIED")
        self.assertEqual(mesh.level_of(node({"ida": "F"}, [edge("mom131", "near")])), "ADAPTED")
        self.assertEqual(mesh.level_of(node({"ida": "F"}, [edge("mom131", "changed")])), "ADAPTED")
        self.assertEqual(mesh.level_of(node({"ida": "F"}, [edge("mom131", "same"), edge("x", "link")])), "LINKED")

    def test_project_cover(self):
        """The strongest edge kind of a project."""
        n = node({"ida": "F"}, [edge("remom", "name"), edge("remom", "marker")])
        self.assertEqual(mesh.project_cover(n, "remom"), "marker")
        self.assertEqual(mesh.project_cover(n, "mom131"), "")


class ClassAndMapTest(unittest.TestCase):
    """Classes from IDA segments; the MAP's segment list."""

    def test_classes(self):
        """stub / seg000 / _AIL_ / overlay-manager segments / everything else."""
        self.assertEqual(mesh.class_of("stub050"), "overlay-thunk")
        self.assertEqual(mesh.class_of("seg000"), "borland-rtl")
        self.assertEqual(mesh.class_of("_AIL_"), "ail")
        self.assertEqual(mesh.class_of("_VDISKSEG_"), "overlay-manager")
        self.assertEqual(mesh.class_of("ovr076"), "game")

    def test_map_segments(self):
        """Resident segments with class, up to the publics."""
        text = (" Start  Stop   Length Name               Class\n\n"
                " 00000H 03EC6H 03EC7H _TEXT              CODE\n"
                " 237E0H 2382FH 00050H _VDISKSEG_         OVRINFO\n\n"
                "  Address         Publics by Name\n 0000:0000 x\n")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "X.MAP"
            p.write_text(text, encoding="latin-1")
            self.assertEqual(mesh.map_code_ranges(p), [(0, 0x3EC6, "_TEXT", "CODE"),
                                                       (0x237E0, 0x2382F, "_VDISKSEG_", "OVRINFO")])


class MapPublicsTest(unittest.TestCase):
    """Publics by Value of a TLINK map."""

    def test_absolutes_dropped_even_when_idle(self):
        """TLINK shows "idle" in place of "Abs" for an unreferenced absolute; both are left out, code is kept."""
        from function_mesh.p0_check import read_map_publics
        text = ("  Address         Publics by Value\n\n"
                " 0000:0000  Abs  __setargv__\n"
                " 0000:0000 idle  __setenvp__\n"
                " 0000:000C idle  __AHSHIFT\n"
                " 0000:0163       __cleanup\n"
                " 0000:1000 idle  __AHINCR\n"
                " 0000:2A18 idle  _Unused\n")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "T.MAP"
            p.write_text(text, encoding="latin-1")
            got = [r["name"] for r in read_map_publics(p)]
        self.assertEqual(got, ["__cleanup", "_Unused"])


class MapClassTest(unittest.TestCase):
    """Classes from the linker map's segment list."""

    def test_map_class(self):
        """_TEXT, AIL_TEXT, _OVRTEXT_ / OVRINFO, game segments, overlays."""
        from tests.test_function_mesh_addr import make_mz
        from function_mesh.exe_layout import MzOverlayLayout
        lay = MzOverlayLayout(make_mz())
        segs = [(0x00, 0x1F, "_TEXT", "CODE"), (0x20, 0x3F, "AIL_TEXT", "CODE"),
                (0x40, 0x5F, "_OVRTEXT_", "CODE"), (0x60, 0x6F, "_VDISKSEG_", "OVRINFO"),
                (0x70, 0x7F, "GAME_TEXT", "CODE")]
        got = [mesh.map_class(segs, lay, 32 + o) for o in (0x10, 0x30, 0x50, 0x65, 0x75)]
        self.assertEqual(got, ["borland-rtl", "ail", "overlay-manager", "overlay-manager", "game"])
        self.assertEqual(mesh.map_class(segs, lay, 32 + 0x100 + 16 + 0x10), "game")      # overlay code


class WatcomModuleTest(unittest.TestCase):
    """MoO2 debug-info modules: class and source file."""

    def test_module_class(self):
        """Miles AIL, Watcom C library, relative-path libraries, SimTex code."""
        self.assertEqual(mesh.module_class(r"R:\NET\LIBS\AIL\DEV3\FLAT\ail.c"), "ail")
        self.assertEqual(mesh.module_class("cstrt386"), "watcom-rtl")
        self.assertEqual(mesh.module_class(r"..\ASM_386\KILL386.ASM"), "library")
        self.assertEqual(mesh.module_class(r"F:\WLIBS\video\video.c"), "game")

    def test_module_source(self):
        """Drive dropped, under src/."""
        self.assertEqual(mesh.module_source(r"L:\MOX\MOX.C"), "src/MOX/MOX.C")
        self.assertEqual(mesh.module_source(r"F:\WLIBS\special\random.c"), "src/WLIBS/special/random.c")
        self.assertEqual(mesh.module_source("cstrt386"), "")

    def test_module_at(self):
        """The range holding an offset."""
        ranges = [(0, 16, "a"), (16, 32, "b")]
        self.assertEqual([mesh.module_at(ranges, o) for o in (0, 15, 16, 40)], ["a", "a", "b", ""])


@unittest.skipUnless((ROOT / "in" / "moo1" / "starmap.idb.ida55-functions.json").is_file()
                     and Path("C:/STU/devel/moo1_130/work/bcc/L/STARMAP.MAP").is_file(), "MoO1 inputs absent")
class RealStarmapTest(unittest.TestCase):
    """The mesh on the real STARMAP.EXE."""

    @classmethod
    def setUpClass(cls):
        """Build STM once."""
        reg = json.loads((ROOT / "function_mesh" / "registry.json").read_text(encoding="utf-8"))
        cls.result = mesh.build_binary("STM", reg["binaries"]["STM"], reg, ROOT / "in" / "name-snapshots", None)

    def test_no_holes_or_conflicts(self):
        """Overlay manager classed from the MAP; Ghidra's switch-case starts are fragments."""
        levels = {n.level for n in self.result["nodes"] if n.cls == "game"}
        self.assertNotIn("HOLE", levels)
        self.assertNotIn("CONFLICT", levels)
        self.assertTrue(any(n.cls == "fragment" for n in self.result["nodes"]))

    def test_map_only_function(self):
        """Disk_Free: in the MAP and the source, missed by Ghidra; IDA missed it too until P6 made it from the MAP
        (the swapped-in starmap.idb). The ledger apply (2026-12-18) gave the IDB the ledger name too."""
        n = [n for n in self.result["nodes"] if n.names.get("map") == "_Disk_Free"][0]
        self.assertEqual(set(n.names), {"map", "ida"})
        self.assertEqual(n.names["ida"], "Disk_Free")
        self.assertEqual(n.cls, "game")


@unittest.skipUnless((ROOT / "in" / "WIZARDS.idb.ida55-functions.json").is_file()
                     and (ROOT / "in" / "name-snapshots" / "mom131" / "mom131_c_functions.tsv").is_file()
                     and Path("C:/STU/devel/mom131-bridge/work/W/WIZARDS.MAP").is_file(), "MoM inputs absent")
class RealWizardsTest(unittest.TestCase):
    """The mesh on the real WIZARDS.EXE (no ReMoM scan)."""

    @classmethod
    def setUpClass(cls):
        """Build WZD once."""
        reg = json.loads((ROOT / "function_mesh" / "registry.json").read_text(encoding="utf-8"))
        cls.result = mesh.build_binary("WZD", reg["binaries"]["WZD"], reg, ROOT / "in" / "name-snapshots", None)
        cls.by_ida = {n.names.get("ida"): n for n in cls.result["nodes"] if "ida" in n.names}

    def test_truncated_public_matches(self):
        """The MAP's 40-character "_Update_Move_Map_City_Perimeter_Restricti" reaches its definition (mom131-bridge
        builds with -i40 since the ledger names)."""
        n = self.by_ida["Update_Move_Map_City_Perimeter_Restrictions"]
        self.assertEqual(n.level, "MATCH")
        self.assertIn("Update_Move_Map_City_Perimeter_Restrictions", {e["name"] for e in n.edges})

    def test_no_game_holes(self):
        """Every game function has a source edge; __BootHandler is overlay-manager code."""
        self.assertEqual([n.key for n in self.result["nodes"] if n.level == "HOLE"], [])
        self.assertEqual(self.by_ida["__BootHandler"].cls, "overlay-manager")


class RealReleaseTest(unittest.TestCase):
    """MoM 1.50.00 MAGIC joined to 1.31 (registry MGC15000; out/release-maps)."""

    @classmethod
    def setUpClass(cls):
        """Build MGC, then the release on it."""
        reg = json.loads((ROOT / "function_mesh" / "registry.json").read_text(encoding="utf-8"))
        entry = reg["binaries"]["MGC15000"]
        need = [Path(entry["path"]), Path(entry["ida_dump"]), ROOT / entry["release_map"]]
        if not all(p.is_file() for p in need):
            raise unittest.SkipTest("MoM 1.50.00 EXE, dump or release map not here")
        base = mesh.build_binary("MGC", reg["binaries"]["MGC"], reg, ROOT / "in" / "name-snapshots", None)
        cls.result = mesh.build_release("MGC15000", entry, {"MGC": {n.offset: n for n in base["nodes"]}})
        cls.by_ida = {n.names.get("ida"): n for n in cls.result["nodes"]}

    def test_bytes_agree(self):
        """IDA's bytes equal the EXE file's everywhere, ovr051 included (its stub has a patched entry)."""
        self.assertEqual(self.result["facts"]["byte_mismatch"], [])

    def test_carried(self):
        """An unchanged 1.31 function carries mom131's definition."""
        n = self.by_ida["Extend_Islands"]
        self.assertEqual(n.level, "CARRIED")
        self.assertIn("Extend_Islands", {e["name"] for e in n.edges if e["project"] == "mom131"})


class RealDemoTest(unittest.TestCase):
    """The MoM demo (registry MOMDEM): one MAGIC.EXE joined to both 1.31 programs."""

    @classmethod
    def setUpClass(cls):
        """Build WZD and MGC, then the demo on both."""
        reg = json.loads((ROOT / "function_mesh" / "registry.json").read_text(encoding="utf-8"))
        entry = reg["binaries"]["MOMDEM"]
        if not all(Path(p).is_file() for p in (entry["path"], entry["ida_dump"], entry["release_map"])):
            raise unittest.SkipTest("MoM demo EXE, dump or demo map not here")
        snaps = ROOT / "in" / "name-snapshots"
        bases = {c: {n.offset: n for n in mesh.build_binary(c, reg["binaries"][c], reg, snaps, None)["nodes"]}
                 for c in ("WZD", "MGC")}
        cls.result = mesh.build_release("MOMDEM", entry, bases)
        cls.by_ida = {n.names.get("ida"): n for n in cls.result["nodes"]}

    def test_bytes_agree(self):
        """IDA's bytes equal the EXE file's; the overlays are placed without an overlay table."""
        self.assertEqual(self.result["facts"]["byte_mismatch"], [])
        self.assertGreater(self.result["facts"]["bytes_checked"], 1900)

    def test_both_programs(self):
        """Fade_Out comes from 1.31 WIZARDS, Next_Noise_Seed from 1.31 MAGIC."""
        self.assertIn("vs WZD@", self.by_ida["Fade_Out"].note)
        self.assertEqual(self.by_ida["Next_Noise_Seed"].level, "CARRIED")
        self.assertIn("vs MGC@", self.by_ida["Next_Noise_Seed"].note)
        self.assertEqual(self.result["facts"]["base_claimed_twice"], 0)


if __name__ == "__main__":
    unittest.main()
