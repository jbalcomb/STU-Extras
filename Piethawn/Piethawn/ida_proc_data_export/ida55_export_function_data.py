#!/usr/bin/env python3
"""Export IDA 5.5 function data as JSON, running IDA on a work copy of each IDB.

For each game:
  1. idaw.py copies <idb-dir>\\<GAME>.idb into a new work folder (<work-root>\\<GAME>-<timestamp>) and runs
     ida55_dump_functions.idc on the copy. The real IDB is never opened by IDA.
  2. The IDC writes <GAME>.idb.ida55-functions.txt next to the copy; this script converts it to
     <out-dir>\\<GAME>.idb.ida55-functions.json (default out-dir: in\\).
  3. The work folder is deleted on success (--keep-work keeps it). If IDA hangs, is killed or damages the copy,
     the real IDB is unchanged: delete the work folder and re-run.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Optional, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from piethawn_sync.function_dump import read_function_dump
from piethawn_sync.jsonio import write_json

DEFAULT_IDB_DIR = r"C:\STU_DASM\IDA55_MOM131"
DEFAULT_IDA_EXE = r"C:\STU_DASM\IDA55\idaw.exe"
# Shared IDA launcher, relative to the Piethawn repo root (STU-Extras/Piethawn/Piethawn -> STU-Extras/IDA55-Py).
DEFAULT_IDAW_WRAPPER = Path("..") / ".." / "IDA55-Py" / "ida55py" / "idaw.py"
DEFAULT_GAMES = ("MAGIC", "WIZARDS")
DEFAULT_OUT_DIR = Path("in")
DEFAULT_WORK_ROOT = Path("out") / "ida55-work"
DEFAULT_LOG_DIR = Path("out") / "ida55-function-data-export-logs"
DEFAULT_TIMEOUT_SECONDS = 900
DUMP_SUFFIX = ".ida55-functions.txt"
JSON_SUFFIX = ".ida55-functions.json"


@dataclass(frozen=True)
class FunctionDataExportJob:
    game: str
    idb_path: Path


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export IDA 5.5 function data as JSON (MoM, MoO1, MoO2 IDBs), running IDA on work copies.")
    parser.add_argument("--idb-dir", default=DEFAULT_IDB_DIR, help=f"Directory containing the IDBs (read only). Default: {DEFAULT_IDB_DIR}")
    parser.add_argument("--ida-exe", default=DEFAULT_IDA_EXE, help=f"IDA executable passed to idaw.py. Default: {DEFAULT_IDA_EXE}")
    parser.add_argument("--script", type=Path, default=Path("ida55_dump_functions.idc"), help="IDC function dump script.")
    parser.add_argument("--game", action="append", help="IDB name without .idb, as in --idb-dir (e.g. orion, starmap, ORION2). Repeatable. Default: MAGIC and WIZARDS.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help=f"Where the .json goes. Default: {DEFAULT_OUT_DIR}")
    parser.add_argument("--work-root", type=Path, default=DEFAULT_WORK_ROOT, help=f"Parent of the per-run work folders. Default: {DEFAULT_WORK_ROOT}")
    parser.add_argument("--keep-work", action="store_true", help="Keep the work folder (IDB copy and raw .txt dump) after a successful export.")
    parser.add_argument("--dry-run", action="store_true", help="Print planned actions without copying, running IDA or writing files.")
    parser.add_argument("--skip-verify", action="store_true", help="Do not check that the raw dump exists and is non-empty before converting it.")
    parser.add_argument("--copy", action="store_true", help=argparse.SUPPRESS)  # Old flag: the .json now always goes to --out-dir.
    parser.add_argument("--log-dir", type=Path, default=DEFAULT_LOG_DIR, help=f"Directory for IDA/process logs. Default: {DEFAULT_LOG_DIR}")
    parser.add_argument("--no-ida-log", action="store_true", help="Do not pass IDA's -L logfile option.")
    parser.add_argument("--timeout-seconds", type=int, default=DEFAULT_TIMEOUT_SECONDS, help=f"Seconds to wait for each IDA run before killing it (only the work copy is at risk). 0 disables the timeout. Default: {DEFAULT_TIMEOUT_SECONDS}")
    parser.add_argument("--python", default=sys.executable, help="Python interpreter for child scripts.")
    return parser.parse_args(argv)


def normalize_path(path_value: str | Path, base_dir: Path) -> Path:
    path_text = str(path_value)
    if os.name != "nt":
        drive_match = re.match(r"^([A-Za-z]):[\\/](.*)$", path_text)
        if drive_match:
            drive = drive_match.group(1).lower()
            rest = drive_match.group(2).replace("\\", "/")
            return Path("/mnt") / drive / rest

    path = Path(path_text)
    return path if path.is_absolute() else base_dir / path


def denormalize_for_display(path: Path) -> str:
    text = str(path)
    if os.name != "nt":
        match = re.match(r"^/mnt/([A-Za-z])/(.*)$", text)
        if match:
            return f"{match.group(1).upper()}:\\" + match.group(2).replace("/", "\\")
    return text


def resolve_repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def resolve_idaw_wrapper(repo_root: Path) -> Path:
    """Locate the shared IDA55-Py idaw.py launcher relative to the Piethawn repo root."""
    wrapper = (repo_root / DEFAULT_IDAW_WRAPPER).resolve()
    if not wrapper.is_file():
        raise FileNotFoundError(f"IDAW wrapper not found: {wrapper}")
    return wrapper


def build_jobs(games: Sequence[str], idb_dir: Path) -> List[FunctionDataExportJob]:
    return [FunctionDataExportJob(game=game, idb_path=idb_dir / f"{game}.idb") for game in games]


def expected_dump_for_idb(idb_path: Path) -> Path:
    return Path(str(idb_path) + DUMP_SUFFIX)


def json_output_path(out_dir: Path, idb_path: Path) -> Path:
    """Return <out_dir>/<GAME>.idb.ida55-functions.json for an IDB."""
    return out_dir / (idb_path.name + JSON_SUFFIX)


def work_dir_for_job(work_root: Path, game: str, stamp: str) -> Path:
    """Return the per-run work folder <work_root>/<GAME>-<stamp>."""
    return work_root / f"{game}-{stamp}"


def build_ida_command(
    python: str,
    idaw_wrapper: Path,
    script_path: Path,
    idb_path: Path,
    log_path: Optional[Path] = None,
    *,
    ida_exe: Optional[Path] = None,
    backup_dir: Optional[Path] = None,
    work_dir: Optional[Path] = None,
) -> List[str]:
    """Build the idaw.py command line; idaw.py options go before '--', IDA's after."""
    command = [python, "-B", str(idaw_wrapper)]
    if ida_exe is not None:
        command.extend(["--ida-exe", str(ida_exe)])
    if backup_dir is not None:
        command.extend(["--backup-dir", str(backup_dir)])
    if work_dir is not None:
        command.extend(["--work-dir", str(work_dir)])
    command.extend(["--", "-A"])
    if log_path is not None:
        command.append(f"-L{log_path}")
    command.extend([f"-S{script_path}", str(idb_path)])
    return command


def terminate_process_tree(process: subprocess.Popen) -> None:
    """Kill a child process plus any grandchildren, so a wedged idaw.exe cannot survive."""
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(process.pid)],
            capture_output=True,
            check=False,
        )
    else:
        process.kill()
    try:
        process.wait(timeout=30)
    except subprocess.TimeoutExpired:
        process.kill()


def dump_complete(dump_path: Path) -> bool:
    """True when the IDC has finished the dump: its last line is function_count=N (written just before fclose)."""
    try:
        with dump_path.open("rb") as handle:
            handle.seek(max(0, dump_path.stat().st_size - 200))
            tail = handle.read().decode("utf-8", errors="replace")
    except OSError:
        return False
    lines = tail.rstrip("\n").splitlines()
    return tail.endswith("\n") and bool(lines) and lines[-1].startswith("function_count=")


def run_command(command: Sequence[str], cwd: Path, dry_run: bool, timeout_seconds: int,
                done: Optional[Callable[[], bool]] = None, poll_seconds: float = 5.0) -> int:
    """Run the idaw.py command. IDA 5.5 can hang on exit after the script has finished: when done() reports the
    output complete, IDA is killed and the run counts as a success."""
    print("+", " ".join(command))
    if dry_run:
        return 0
    process = subprocess.Popen(command, cwd=cwd)
    deadline = time.monotonic() + timeout_seconds if timeout_seconds > 0 else None
    try:
        while True:
            try:
                return process.wait(timeout=poll_seconds)
            except subprocess.TimeoutExpired:
                pass
            if done is not None and done():
                time.sleep(poll_seconds)          # let IDA exit by itself if it is about to
                if process.poll() is not None:
                    return process.returncode
                print("NOTE: the dump is complete but IDA did not exit; killing it (only the work copy is affected).")
                terminate_process_tree(process)
                return 0
            if deadline is not None and time.monotonic() > deadline:
                print(
                    f"ERROR: IDA did not exit within {timeout_seconds} seconds. Killing the process tree.\n"
                    "       Only the work copy can be damaged; the real IDB was not opened.",
                    file=sys.stderr,
                )
                terminate_process_tree(process)
                raise subprocess.TimeoutExpired(command, timeout_seconds)
    except KeyboardInterrupt:
        terminate_process_tree(process)
        raise


def verify_file(path: Path, label: str) -> None:
    if not path.exists():
        raise FileNotFoundError(f"{label} not found: {denormalize_for_display(path)}")
    if path.stat().st_size == 0:
        raise RuntimeError(f"{label} is empty: {denormalize_for_display(path)}")


def write_dump_json(dump_path: Path, json_path: Path, source_idb: Path) -> None:
    """Convert the raw dump to JSON, recording the real IDB as idb_path and the copy as work_idb_path.
    Writes to a temporary file first so a failed run never leaves a half-written .json."""
    payload = read_function_dump(dump_path)
    meta = payload.setdefault("meta", {})
    meta["work_idb_path"] = meta.get("idb_path")
    meta["idb_path"] = denormalize_for_display(source_idb)
    temp_path = json_path.with_name(json_path.name + ".tmp")
    write_json(temp_path, payload)
    os.replace(temp_path, json_path)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    repo_root = resolve_repo_root()
    script_dir = Path(__file__).resolve().parent
    idaw_wrapper = resolve_idaw_wrapper(repo_root)
    idb_dir = normalize_path(args.idb_dir, repo_root)
    script_path = normalize_path(args.script, script_dir)
    out_dir = normalize_path(args.out_dir, repo_root)
    work_root = normalize_path(args.work_root, repo_root)
    log_dir = normalize_path(args.log_dir, repo_root)
    games = args.game if args.game else list(DEFAULT_GAMES)
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")

    verify_file(script_path, "IDC script")
    jobs = build_jobs(games, idb_dir)

    if not args.dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)
        if not args.no_ida_log:
            log_dir.mkdir(parents=True, exist_ok=True)

    print(f"IDAW wrapper: {args.python} -B {denormalize_for_display(idaw_wrapper)}")
    print(f"IDC script:   {denormalize_for_display(script_path)}")

    for job in jobs:
        verify_file(job.idb_path, f"{job.game} IDB")
        work_dir = work_dir_for_job(work_root, job.game, stamp)
        dump_path = expected_dump_for_idb(work_dir / job.idb_path.name)
        json_path = json_output_path(out_dir, job.idb_path)
        ida_log = None if args.no_ida_log else log_dir / f"{job.game}.ida.log"
        print(f"{job.game} IDB:    {denormalize_for_display(job.idb_path)}  (read only)")
        print(f"  work:    {denormalize_for_display(work_dir)}")
        print(f"  writes:  {denormalize_for_display(json_path)}")
        command = build_ida_command(
            args.python,
            idaw_wrapper,
            script_path,
            job.idb_path,
            ida_log,
            ida_exe=normalize_path(args.ida_exe, repo_root),
            work_dir=work_dir,
        )
        result = run_command(command, repo_root, args.dry_run, args.timeout_seconds, done=lambda p=dump_path: dump_complete(p))
        if result != 0:
            raise RuntimeError(
                f"IDA function data export failed for {job.game} with exit code {result}. "
                f"The real IDB is unchanged; delete the work folder: {denormalize_for_display(work_dir)}"
            )
        if args.dry_run:
            continue
        if not args.skip_verify:
            verify_file(dump_path, f"{job.game} function dump")
        write_dump_json(dump_path, json_path, job.idb_path)
        print(f"wrote {denormalize_for_display(json_path)}")
        if args.keep_work:
            print(f"kept  {denormalize_for_display(work_dir)}")
        else:
            # a killed IDA can hold the copy for a moment: wait for it, and keep the folder rather than fail the dump
            for wait in (0, 1, 2, 4, 8):
                time.sleep(wait)
                try:
                    shutil.rmtree(work_dir)
                    print(f"removed {denormalize_for_display(work_dir)}")
                    break
                except PermissionError:
                    continue
            else:
                print(f"kept  {denormalize_for_display(work_dir)} (still in use; delete it later)")

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.TimeoutExpired as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(2)
