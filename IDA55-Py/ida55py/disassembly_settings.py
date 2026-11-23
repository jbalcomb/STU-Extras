#!/usr/bin/env python3
"""Read the disassembly settings an IDA 5.5 database was built with: the options that decide how IDA disassembled
the EXE (processor, loader/file type, compiler, memory model, analysis flags, type sizes) and how it lists it
(assembler, indent, comment column, line width, name length), plus counts. Work copies only; printed side by side.
Use it to check that databases of different releases were disassembled alike.

    python -B ida55py\\disassembly_settings.py J:\\STU_DASM\\IDA55_MOM131\\MAGIC.idb J:\\STU_DASM\\IDA55_MOM131\\WIZARDS.idb

For each IDB, idaw.py --work-dir copies it and runs idc/ida55_dump_disassembly_settings.idc on the copy; once the dump's last
line (settings_done=1) is written, IDA is killed if it has not exited (it can hang on exit from some shells; only
the copy is affected). The dumps go to --out-dir as <idb>.ida55-disassembly-settings.txt, then a table compares them.
--table-only re-prints the table from dumps already in --out-dir.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ida55py.create_idb import DEFAULT_IDA_EXE, run_until  # noqa: E402

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
IDC = PACKAGE_ROOT / "idc" / "ida55_dump_disassembly_settings.idc"
IDAW = Path(__file__).resolve().parent / "idaw.py"
SUFFIX = ".ida55-disassembly-settings.txt"
DONE = "settings_done=1\n"
SKIP_IN_TABLE = ("idb_path", "settings_done")

# Value names for the coded fields, from IDA 5.5's idc.idc / typeinf.hpp.
FILETYPES = {"8": "LE", "11": "PE", "22": "MS-DOS EXE", "23": "MS-DOS COM"}
COMPILERS = {"0": "unknown", "1": "Visual C++", "2": "Borland", "3": "Watcom"}
ASMTYPES = {"0": "MASM", "1": "TASM"}
MODELS = {0x00: "small", 0x04: "large", 0x08: "compact", 0x0C: "medium"}


def decode(key: str, value: str) -> str:
    """value with a readable name for the coded fields. Powered by Claude."""
    if key == "filetype":
        return f"{value} {FILETYPES.get(value, '')}".strip()
    if key == "compiler":
        return f"{value} {COMPILERS.get(str(int(value) & 0x0F), '')}".strip()
    if key == "asmtype":
        return f"{value} {ASMTYPES.get(value, '')}".strip()
    if key == "model":
        m = int(value, 16)
        name = "flat" if m & 0x03 == 0x03 else MODELS.get(m & 0x0C, "")
        return f"{value} {name}".strip()
    return value


def read_dump(path: Path) -> Dict[str, str]:
    """key=value lines of one dump. Powered by Claude."""
    return dict(line.split("=", 1) for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
                if "=" in line)


def dump_complete(path: Path) -> bool:
    """The IDC has written its last line. Powered by Claude."""
    try:
        return path.read_text(encoding="utf-8", errors="replace").endswith(DONE)
    except OSError:
        return False


def table(dumps: Dict[str, Dict[str, str]], width: int = 22) -> str:
    """The dumps side by side, one row per setting, with decoded values. Powered by Claude."""
    names = list(dumps)
    keys: List[str] = []
    for d in dumps.values():
        keys += [k for k in d if k not in keys and k not in SKIP_IN_TABLE]
    lines = ["setting".ljust(16) + " | " + " | ".join(n[:width].ljust(width) for n in names)]
    for k in keys:
        cells = [decode(k, d.get(k, ""))[:width].ljust(width) for d in dumps.values()]
        mark = " " if len({d.get(k, "") for d in dumps.values()}) == 1 else "*"
        lines.append(f"{k[:15].ljust(15)}{mark} | " + " | ".join(cells))
    return "\n".join(lines) + "\n  (* = differs)"


def idaw_command(python: str, ida_exe: Path, work: Path, idb: Path) -> List[str]:
    """idaw.py runs the IDC on a copy of idb in work. Powered by Claude."""
    return [python, "-B", str(IDAW), "--ida-exe", str(ida_exe), "--work-dir", str(work), "--", "-A", f"-S{IDC}",
            str(idb)]


def read_settings(idb: Path, out_dir: Path, work_root: Path, ida_exe: Path, timeout_seconds: int) -> Path:
    """Dump one IDB's disassembly settings from a copy; returns the dump in out_dir. Powered by Claude."""
    if not idb.is_file():
        raise FileNotFoundError(f"IDB not found: {idb}")
    work = work_root / f"{idb.stem}-{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    result = work / (idb.name + SUFFIX)
    run_until(idaw_command(sys.executable, ida_exe, work, idb), PACKAGE_ROOT, lambda: dump_complete(result),
              timeout_seconds)
    if not dump_complete(result):
        raise RuntimeError(f"No complete disassembly settings dump for {idb}; work folder kept: {work}")
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / result.name
    if target.exists():                                          # two IDBs with one name: keep both
        target = out_dir / f"{idb.parent.name}.{result.name}"
    shutil.copy2(result, target)
    shutil.rmtree(work, ignore_errors=True)
    return target


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    """CLI. Powered by Claude."""
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("idbs", nargs="*", type=Path, help="IDBs to read (only copies are opened).")
    p.add_argument("--out-dir", type=Path, default=Path("disassembly-settings"), help="Where the dumps go. Default: disassembly-settings")
    p.add_argument("--work-root", type=Path, default=Path(tempfile.gettempdir()) / "ida55-disassembly-settings")
    p.add_argument("--ida-exe", type=Path, default=Path(DEFAULT_IDA_EXE))
    p.add_argument("--timeout-seconds", type=int, default=900)
    p.add_argument("--table-only", action="store_true", help="Only print the table of the dumps in --out-dir.")
    return p.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Dump each IDB, then print the comparison. Powered by Claude."""
    args = parse_args(argv)
    if args.table_only:
        paths = sorted(args.out_dir.glob("*" + SUFFIX))
    else:
        if not args.idbs:
            raise SystemExit("Give at least one .idb, or --table-only.")
        paths = [read_settings(idb, args.out_dir, args.work_root, args.ida_exe, args.timeout_seconds)
                 for idb in args.idbs]
    dumps = {p.name[: -len(SUFFIX)]: read_dump(p) for p in paths}
    print(table(dumps))
    return 0


if __name__ == "__main__":
    sys.exit(main())
