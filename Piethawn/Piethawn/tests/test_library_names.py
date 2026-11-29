from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from library_names import rtl_source, tlink_map


class LibraryNameTests(unittest.TestCase):
    """Part 0: the compiler's names for library functions. Powered by Claude."""

    def test_map_pieces_publics_and_code_segments(self) -> None:
        """Powered by Claude."""
        text = (" Start  Stop   Length Name               Class\n\n"
                " 00000H 03EC6H 03EC7H _TEXT              CODE\n"
                " 26AA0H 2FFFFH 09560H _DATA              DATA\n\n"
                "Detailed map of segments\n\n"
                " 0000:02D6 002D C=CODE   S=_TEXT          G=(none)  M=ATEXIT     ACBP=28\n"
                " 0000:0400 0010 C=CODE   S=_TEXT          G=(none)  M=game.c     ACBP=28\n\n"
                "  Address         Publics by Value\n\n"
                " 0000:02D6 idle  _atexit\n"
                " 26AA:84A8       __atexitcnt\n")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "X.MAP"
            p.write_text(text, encoding="latin-1")
            pieces, pubs = tlink_map.read(p)
            self.assertEqual([x.module for x in pieces], ["ATEXIT", "game.c"])
            self.assertEqual([(x.name, x.idle) for x in pubs], [("_atexit", True), ("__atexitcnt", False)])
            self.assertEqual(tlink_map.code_ranges(p), [(0, 0x3EC7)])
        self.assertTrue(tlink_map.is_library_module("ATEXIT"))
        self.assertFalse(tlink_map.is_library_module("game.c"))

    def test_source_names(self) -> None:
        """cdecl loses one underscore, pascal gets the declared case, asm aliases: first label wins.
        Powered by Claude."""
        with tempfile.TemporaryDirectory() as d:
            src = Path(d)
            (src / "IS.C").write_text("int isascii(int c) { return c < 128; }\nint _dos_findnext(void *f);\n")
            (src / "IOERROR.C").write_text("int pascal __DOSerror(int e);\nint __doserror;\n")
            (src / "F_SCOPY.ASM").write_text("        public SCOPY@\n        public F_SCOPY@\nSCOPY@:\nF_SCOPY@:\n")
            (src / "C0.ASM").write_text("STARTX          PROC    NEAR\n")
            idx = rtl_source.SourceIndex([src])
        self.assertEqual(idx.source_name("_isascii"), ("isascii", "cdecl"))
        self.assertEqual(idx.source_name("__dos_findnext"), ("_dos_findnext", "cdecl"))
        self.assertEqual(idx.source_name("__DOSERROR"), ("__DOSerror", "pascal"))
        self.assertEqual(idx.source_name("SCOPY@"), ("SCOPY@", "asm"))
        self.assertEqual(idx.primary(["F_SCOPY@", "SCOPY@"]), "SCOPY@")
        self.assertEqual(idx.entry, "STARTX")

    def test_part_b_leaves_library_functions_alone(self) -> None:
        """Powered by Claude."""
        from unittest import mock
        from remom_name_sync import compare_remom_wzd as cmp
        records = [{"class": "rename", "start_ea": "1000:0805", "ida_name": "isascii", "new_name": "UU_isascii"},
                   {"class": "rename", "start_ea": "1000:9000", "ida_name": "sub_19000", "new_name": "Game_Thing"},
                   {"class": "rename", "start_ea": "seg000:0805", "ida_name": "x", "new_name": "y"}]
        with mock.patch("library_names.protect.protected", return_value={0x10805: "isascii"}):
            cmp.protect_library(records)
        self.assertEqual([r["class"] for r in records], ["library", "rename", "rename"])

    def test_part_b_leaves_moo2_names_alone(self) -> None:
        """Name rule 2: a function with a MoO2 debug-symbol name is not renamed to ReMoM's name. Powered by Claude."""
        from unittest import mock
        from remom_name_sync import compare_remom_wzd as cmp
        records = [{"class": "rename", "start_ea": "1000:A6F5", "ida_name": "PSTRM", "new_name": "ST_PSTRM"},
                   {"class": "same", "start_ea": "1000:4B30", "ida_name": "Disk_Free", "new_name": "Disk_Free"},
                   {"class": "rename", "start_ea": "1000:9000", "ida_name": "sub_19000", "new_name": "Game_Thing"}]
        with mock.patch("library_names.protect.protected", return_value={}),                 mock.patch("library_names.protect.moo2_protected",
                           return_value={0x1A6F5: "PSTRM", 0x14B30: "Disk_Free"}):
            cmp.protect_library(records)
        self.assertEqual([r["class"] for r in records], ["moo2", "same", "rename"])

    def test_moo2_table_reads_match_rows_only(self) -> None:
        """Powered by Claude."""
        from unittest import mock
        from library_names import protect
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "X.moo2-names.tsv").write_text(
                "ida_start\tcurrent_name\tmoo2_name\tconfidence\taction\n"
                "1A6F5\tST_PSTRM\tPSTRM\tMATCH\trename\n"
                "14B30\tDisk_Free\tDisk_Free\tMATCH\tsame\n"
                "15000\tFoo\tBar\treview: analogue\trename\n"
                "seg013:0084\tFill_Rect\tFill\tMATCH\trename\n", encoding="utf-8")
            with mock.patch.object(protect, "MOO2_TABLES", Path(d)):
                self.assertEqual(protect.moo2_protected("X"), {0x1A6F5: "PSTRM", 0x14B30: "Disk_Free"})


if __name__ == "__main__":
    unittest.main()
