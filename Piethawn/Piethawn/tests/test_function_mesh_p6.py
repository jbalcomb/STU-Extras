"""Tests for the P6 plan and IDC generation (function_mesh/p6_plan.py). Powered by Claude."""

from __future__ import annotations

import unittest

from function_mesh import p6_plan
from function_mesh.exe_layout import MzOverlayLayout
from tests.test_function_mesh_addr import make_mz


class P6Test(unittest.TestCase):
    """Address expressions, byte checks and the create IDC. Powered by Claude."""

    def test_ida_expr(self):
        """Named addresses go through the segment's selector; selector addresses are direct. Powered by Claude."""
        self.assertEqual(p6_plan.ida_expr("ovr050:0010"), 'MK_FP(AskSelector(SegByName("ovr050")), 0x0010)')
        self.assertEqual(p6_plan.ida_expr("4558:03F8"), "MK_FP(0x4558, 0x03F8)")

    def test_check_bytes_skip_relocations(self):
        """The check uses the first non-relocated bytes. Powered by Claude."""
        lay = MzOverlayLayout(make_mz())
        base = 32 + 0x100 + 16 + 0x10                  # overlay code; reloc word at +1/+2
        chk = p6_plan.check_bytes(lay, lay.reloc_file_offsets(), base)
        self.assertEqual([d for d, _ in chk], [0, 3, 4, 5])
        self.assertEqual(chk[0][1], 0x55)

    def test_create_idc(self):
        """The create IDC checks bytes before MakeFunction and names the function. Powered by Claude."""
        rows = [{"ida_address": "seg013:0002", "new_name": "DOS_Crit_Error_Ignore",
                 "_check": [(0, 0xB0), (1, 0x00), (2, 0xCF), (3, 0x55)]}]
        text = p6_plan.render_create_idc(rows, batch=True, label="stm-create")
        self.assertIn('create_fn(MK_FP(AskSelector(SegByName("seg013")), 0x0002), "DOS_Crit_Error_Ignore", '
                      '176, 0, 207, 85, 1, 2, 3);', text)
        self.assertLess(text.index("byte-mismatch"), text.index("MakeFunction(ea"))
        self.assertIn("Exit(0);", text)


class ApplyHookTest(unittest.TestCase):
    """The save hook p6_apply adds to a batch IDC. Powered by Claude."""

    def test_with_marker(self):
        """After the script's SaveBase: a second SaveBase to <name>-p6.idb (a packed IDB), then the marker.
        Powered by Claude."""
        from function_mesh import p6_apply
        rows = [{"ida_address": "seg013:0002", "new_name": "F", "_check": [(0, 1), (1, 2), (2, 3), (3, 4)]}]
        text = p6_apply.with_marker(p6_plan.render_create_idc(rows, batch=True, label="x"), "x")
        self.assertIn("auto ok, attempted, mh, mf;", text)
        self.assertLess(text.index('Message("x-saved'), text.index('SaveBase(mh, 0)'))
        self.assertLess(text.index('SaveBase(mh, 0)'), text.index(p6_apply.MARKER))
        with self.assertRaises(ValueError):
            p6_apply.with_marker(p6_plan.render_create_idc(rows, batch=False, label="x"), "x")


if __name__ == "__main__":
    unittest.main()
