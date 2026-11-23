from __future__ import annotations

import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from ida55py import create_idb


class CreateIdbTests(unittest.TestCase):
    """Fresh databases: one fixed profile, built on a copy, never over an existing IDB. Powered by Claude."""

    def test_borland16_idc_sets_the_profile_then_saves_a_packed_copy_and_a_marker(self) -> None:
        """Powered by Claude."""
        idc = create_idb.render_idc(create_idb.PROFILES["borland16"], "borland16")
        for line in ('SetCharPrm(INF_MODEL, 0x3E);', 'SetShortPrm(INF_AF2, 0x0FDD);', 'SetCharPrm(INF_ASMTYPE, 1);',
                     'SetCharPrm(INF_INDENT, 4);', 'SetShortPrm(INF_MARGIN, 256);', 'ApplySig("bc31rtd");'):
            self.assertIn(line, idc)
        self.assertLess(idc.index("ApplySig"), idc.index("Wait();"))
        self.assertLess(idc.index("Wait();"), idc.index("SetCharPrm(INF_INDENT"))       # layout after the analysis
        self.assertLess(idc.index("Wait();"), idc.index("SaveBase(packed, 0)"))   # saved to a new name: a packed IDB
        self.assertLess(idc.index("SaveBase(packed, 0)"), idc.index(create_idb.MARKER))
        self.assertNotIn('SaveBase("", 0)', idc)

    def test_command_creates_a_new_database_with_the_profile(self) -> None:
        """Powered by Claude."""
        cmd = create_idb.ida_command(Path("ida.exe"), create_idb.PROFILES["borland16"], Path("s.idc"), Path("w/M.idb"),
                                     Path("w/M.log"), Path("w/M.EXE"))
        for arg in ("-c", "-A", "-pmetapc", "-TMS-DOS executable", "-Cb", "-DANALYSIS2=0x0FDD", "-DINDENTION=4"):
            self.assertIn(arg, cmd)
        self.assertEqual(cmd[-1], str(Path("w/M.EXE")))
        self.assertIn(f"-o{Path('w/M.idb')}", cmd)

    def test_existing_database_is_never_overwritten_counterexample(self) -> None:
        """Powered by Claude."""
        with tempfile.TemporaryDirectory() as temp_dir:
            exe = Path(temp_dir) / "MAGIC.EXE"
            exe.write_bytes(b"MZ")
            (Path(temp_dir) / "MAGIC.idb").write_bytes(b"IDA1old")
            with self.assertRaisesRegex(create_idb.CreateIdbError, "Refusing to overwrite"):
                create_idb.create_one(exe, "borland16", None, Path(temp_dir) / "work", Path("ida.exe"), 10, False, False)
            self.assertEqual((Path(temp_dir) / "MAGIC.idb").read_bytes(), b"IDA1old")

    def test_dry_run_writes_nothing(self) -> None:
        """Powered by Claude."""
        with tempfile.TemporaryDirectory() as temp_dir:
            exe = Path(temp_dir) / "MAGIC.EXE"
            exe.write_bytes(b"MZ")
            with redirect_stdout(StringIO()):
                target = create_idb.create_one(exe, "borland16", None, Path(temp_dir) / "work", Path("ida.exe"), 10,
                                               False, True)
            self.assertEqual(target, Path(temp_dir) / "MAGIC.idb")
            self.assertFalse(target.exists())
            self.assertFalse((Path(temp_dir) / "work").exists())


if __name__ == "__main__":
    unittest.main()
