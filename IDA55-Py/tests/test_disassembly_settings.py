from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from ida55py import disassembly_settings as idb_settings


class DisassemblySettingsTests(unittest.TestCase):
    """Reading an IDB's disassembly settings from a copy, and comparing them. Powered by Claude."""

    def test_decode_names_the_coded_fields(self) -> None:
        """Powered by Claude."""
        self.assertEqual(idb_settings.decode("model", "0x3E"), "0x3E medium")
        self.assertEqual(idb_settings.decode("model", "0x36"), "0x36 large")
        self.assertEqual(idb_settings.decode("model", "0x33"), "0x33 flat")
        self.assertEqual(idb_settings.decode("compiler", "2"), "2 Borland")
        self.assertEqual(idb_settings.decode("compiler", "128"), "128 unknown")    # 0x80: compiler not sure
        self.assertEqual(idb_settings.decode("filetype", "22"), "22 MS-DOS EXE")
        self.assertEqual(idb_settings.decode("asmtype", "1"), "1 TASM")
        self.assertEqual(idb_settings.decode("indent", "4"), "4")

    def test_table_marks_settings_that_differ(self) -> None:
        """Powered by Claude."""
        text = idb_settings.table({"MAGIC.idb": {"processor": "metapc", "model": "0x36", "idb_path": "x"},
                                   "WIZARDS.idb": {"processor": "metapc", "model": "0x3E", "idb_path": "y"}})
        rows = {line.split("|")[0].replace(" ", ""): line for line in text.splitlines()}
        self.assertNotIn("*", rows["processor"].split("|")[0])
        self.assertIn("model*", rows)
        self.assertIn("medium", rows["model*"])
        self.assertNotIn("idb_path", text)

    def test_dump_is_complete_only_with_its_last_line(self) -> None:
        """Powered by Claude."""
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / ("MAGIC.idb" + idb_settings.SUFFIX)
            self.assertFalse(idb_settings.dump_complete(path))
            path.write_text("processor=metapc\n", encoding="utf-8")
            self.assertFalse(idb_settings.dump_complete(path))
            path.write_text("processor=metapc\nsettings_done=1\n", encoding="utf-8")
            self.assertTrue(idb_settings.dump_complete(path))
            self.assertEqual(idb_settings.read_dump(path)["processor"], "metapc")

    def test_runs_on_a_work_copy_through_idaw(self) -> None:
        """Powered by Claude."""
        cmd = idb_settings.idaw_command("py", Path("idaw.exe"), Path("w"), Path("J:/x/MAGIC.idb"))
        self.assertIn("--work-dir", cmd)
        self.assertNotIn("--write-back", cmd)
        self.assertEqual(cmd[-1], str(Path("J:/x/MAGIC.idb")))
        self.assertTrue(idb_settings.IDC.is_file())


if __name__ == "__main__":
    unittest.main()
