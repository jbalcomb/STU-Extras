"""Tests for the MoO2-name tables (function_mesh/moo2_names.py). Powered by Claude."""

from __future__ import annotations

import unittest

from function_mesh import moo2_names as mn


def sym(cname, symbol, module, tie=False):
    """A MoO2 routine record. Powered by Claude."""
    return {"cname": cname, "symbol": symbol, "module": module, "tie": tie}


class Moo2NamesTest(unittest.TestCase):
    """Ids, symbol resolution, the one-to-one rule and comment parsing. Powered by Claude."""

    def test_norm_id(self):
        """Zero padding does not split an id. Powered by Claude."""
        self.assertEqual(mn.norm_id("WZD", "s", "30", "1"), mn.norm_id("WZD", "s", "030", "01"))

    def test_resolve_symbol(self):
        """C, linker and cdecl spellings; the module narrows. Powered by Claude."""
        syms = [sym("Fill", "Fill_", r"F:\WLIBS\graphics\graphics.c"), sym("Fill", "Fill_", r"D:\MOX\OTHERS\X.C"),
                sym("TOGGLE_PAGES", "_TOGGLE_PAGES", r"L:\MOX\MOX2.C")]
        self.assertEqual(len(mn.resolve_symbol(syms, "Fill", "graphics")), 1)
        self.assertEqual(len(mn.resolve_symbol(syms, "Fill", "nowhere")), 2)
        self.assertEqual(mn.resolve_symbol(syms, "TOGGLE_PAGES", "MOX2")[0]["symbol"], "_TOGGLE_PAGES")

    def test_one_to_one(self):
        """Of two claims on one routine the one already so named stays; a taken name goes to review.
        Powered by Claude."""
        rows = [{"moo2_symbol": "Fill_", "action": "same", "flags": "", "confidence": "MATCH"},
                {"moo2_symbol": "Fill_", "action": "rename", "flags": "name-in-use", "confidence": "MATCH"},
                {"moo2_symbol": "Draw_", "action": "rename", "flags": "", "confidence": "MATCH"}]
        keep, review = mn.one_to_one(rows, [])
        self.assertEqual([r["action"] for r in keep], ["same", "rename"])
        self.assertEqual(review[0]["confidence"], "review: not one-to-one")
        self.assertIn("moo2-routine-twice", keep[0]["flags"])

    def test_wlibs(self):
        """Only WLIBS modules are shared library code. Powered by Claude."""
        self.assertTrue(mn.is_wlibs(r"E:\WLIBS\fonts\fonts.c"))
        self.assertFalse(mn.is_wlibs(r"D:\MOX\OTHERS\AIBUILD.C"))

    def test_comment_patterns(self):
        """ReMoM's and moo1_130's comment forms. Powered by Claude."""
        m = mn.REMOM_MOO2.search("// MoO2  Module: bitmap  Copy_Bitmap_To_Bitmap()")
        self.assertEqual(m.groups(), ("bitmap", "Copy_Bitmap_To_Bitmap"))
        self.assertEqual(mn.REMOM_ID.search("// WZD s30p01").groups(), ("WZD", "s", "30", "01"))
        m = mn.MOO1_SIMTEX.search("; Simtex name Fill (MoO2 symbols, module graphics); clarified using ReMoM repo")
        self.assertEqual(m.groups(), ("Fill", "graphics"))

    def test_read_fwv(self):
        """A fixed-width table is sliced at the header names' start positions; a cell may hold spaces.
        Powered by Claude."""
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.fwv"
            p.write_text("function     moo2_module  comment\n"
                         "Clipped_Fill clipped      // MoO2  Module: clipped  Fill()\n"
                         "Other                     MoO2  Module: x  Y()\n", encoding="utf-8")
            rows = mn.read_fwv(p)
        self.assertEqual(rows[0], {"function": "Clipped_Fill", "moo2_module": "clipped",
                                   "comment": "// MoO2  Module: clipped  Fill()"})
        self.assertEqual(rows[1]["moo2_module"], "")
        self.assertEqual(mn.REMOM_MOO2.search(rows[1]["comment"]).groups(), ("x", "Y"))


if __name__ == "__main__":
    unittest.main()
