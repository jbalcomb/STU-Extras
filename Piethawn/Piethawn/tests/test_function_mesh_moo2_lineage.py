"""Tests for the descendant-pair level (function_mesh/moo2_lineage.py) and its parts in moo2_names.py."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from function_mesh import moo2_lineage as ln
from function_mesh import moo2_names as mn

# MoM's palette wrapper and copier as IDA exports them (trimmed), and MoO2's copier
MOM_ASM = """proc Load_Palette_From_Animation far
push    bp
call    _fmemcpy
cmp     [bp+animation_header.palette_header_offset], 0
jz      short @@Done
call    FLIC_Load_Palette
@@Done:
retf
endp Load_Palette_From_Animation
proc FLIC_Load_Palette far
cmp     bl, 0
jnz     short @@HaveEmmHndlNbr
@@CopyColorsAndSetFlag:
mov     al, [si]
loop    @@CopyColorsAndSetFlag
@@HaveEmmHndlNbr:
retf
endp FLIC_Load_Palette
"""
OR2_ASM = """Set_Animation_Palette proc near
push    34h
call    __CHK
@@LoopColorCount:
mov     eax, [ebp+itr_color_count]
cmp     eax, [ebp+color_count]
jl      short loc_12AE6C
jmp     short @@Done
@@IncNext:
inc     [ebp+itr_color_count]
jmp     short @@LoopColorCount
loc_12AE6C:
jmp     short @@IncNext
@@Done:
retn
Set_Animation_Palette endp
"""


class LineageTest(unittest.TestCase):
    """The disassembly shape, WLIBS assembly modules, ReMoM's guesses and the accepted list."""

    def parse(self, text, proc):
        """asm_graph over a temporary file."""
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.asm"
            p.write_text(text, encoding="latin-1")
            return ln.asm_graph(p, proc)

    def test_shape_mom(self):
        """The wrapper tests and calls, no loop; the copier loops (a `loop` instruction)."""
        calls, shape = self.parse(MOM_ASM, mn.PROC_MOM)
        self.assertEqual(calls["Load_Palette_From_Animation"], {"_fmemcpy", "FLIC_Load_Palette"})
        self.assertEqual(shape["Load_Palette_From_Animation"], (False, True))
        self.assertEqual(shape["FLIC_Load_Palette"], (True, True))

    def test_shape_or2(self):
        """A jump back to an earlier label is a loop; the 32-bit copier has MoM's copier's shape."""
        calls, shape = self.parse(OR2_ASM, mn.PROC_OR2)
        self.assertEqual(calls["Set_Animation_Palette"], {"__CHK"})
        self.assertEqual(shape["Set_Animation_Palette"], (True, True))

    def test_wlibs_assembly_modules(self):
        """A WLIBS assembly module (folder-relative in the debug info) is WLIBS; a game or AIL module is not."""
        mn.set_wlibs_dirs([{"module": r"F:\WLIBS\animate\animate.c"}, {"module": r"F:\WLIBS\timer\timer.c"}])
        self.assertTrue(mn.is_wlibs(r"animate\shear.asm"))
        self.assertTrue(mn.is_wlibs(r"timer\timer.asm"))
        self.assertFalse(mn.is_wlibs("aila.asm"))
        self.assertFalse(mn.is_wlibs(r"D:\MOX\OTHERS\KEN.C"))

    def test_read_accepted(self):
        """The name-sync session's columns are read; a file without them is refused."""
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "lineage-accepted.tsv"
            p.write_text("\t".join(ln.ACCEPTED_COLUMNS) + "\nWIZARDS\tFLIC_Load_Palette\tSet_Animation_Palette\t"
                         "F:\\WLIBS\\animate\\animate.c\tdescendant\taccepted\tWZD s021p07\t\tJim\tthe copier\n",
                         encoding="utf-8")
            rows = ln.read_accepted(p)
            self.assertEqual(rows[0]["status"], "accepted")
            p.write_text("exe\tkey\nWIZARDS\tWZD@1\n", encoding="utf-8")
            with self.assertRaises(SystemExit):
                ln.read_accepted(p)
            self.assertEqual(ln.read_accepted(Path(d) / "missing.tsv"), [])

    def test_accepted_pairs_are_tested_and_displace(self):
        """An accepted pair becomes a LINEAGE candidate (found by its name before or after the rename), and a MATCH
        row giving that function another routine moves to review."""
        wl = [{"cname": "Draw_Glassed_Animated_Sprite", "module": r"F:\WLIBS\animate\animate.c", "symbol": "DGAS_"},
              {"cname": "Remap_Draw", "module": r"F:\WLIBS\animate\animate.c", "symbol": "Remap_Draw_"}]
        accepted = [{"exe": "WIZARDS", "ida_name_before": "Remap_Draw", "moo2_name": "Draw_Glassed_Animated_Sprite",
                     "moo2_module": r"F:\WLIBS\animate\animate.c", "status": "accepted", "reviewed": "Jim"},
                    {"exe": "WIZARDS", "ida_name_before": "X", "moo2_name": "Y", "status": "rejected"}]
        functions = {"Remap_Draw": ("WZD@1", "2016A")}
        self.assertEqual(mn.accepted_candidates("WIZARDS", accepted, functions, wl),
                         [("Remap_Draw", "DGAS_", "accepted list (Jim)")])
        self.assertEqual(mn.accepted_candidates("MAGIC", accepted, functions, wl), [])
        m = [{"key": "WZD@1", "moo2_symbol": "Remap_Draw_", "evidence": "same name"},
             {"key": "WZD@2", "moo2_symbol": "Other_", "evidence": "same name"}]
        m, r = mn.displace_by_accepted("WIZARDS", m, [], accepted, functions, wl)
        self.assertEqual([x["key"] for x in m], ["WZD@2"])
        self.assertEqual(r[0]["confidence"], "review: replaced by accepted")


if __name__ == "__main__":
    unittest.main()
