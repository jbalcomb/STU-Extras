#!/usr/bin/env python3
"""Create a fresh IDA 5.5 database for an executable, with one fixed settings profile, so databases of different
releases are built the same way and can be matched.

    python -B ida55py\\create_idb.py --profile borland16 J:\\STU_DASM\\IDA55_MOM131\\MAGIC.EXE [more EXEs ...]

For each EXE:
  1. Copy the EXE into a new work folder (--work-root, default %TEMP%\\ida55-create\\<stem>-<stamp>).
  2. Run idaw.exe -c -A on the copy with the profile's processor, file type, compiler and config directives, and a
     generated IDC that sets the memory model, type sizes, analysis flags and listing layout, applies the profile's
     FLIRT signatures, waits for the analysis, saves a packed IDB under a new name (SaveBase to a new name writes a
     complete .idb; SaveBase("") would leave it at 0 bytes until IDA closes, and from some shells IDA 5.5 never
     closes cleanly), and writes a marker file.
  3. As soon as the marker exists IDA is killed if it has not exited; only the work folder is affected.
  4. The packed IDB is copied next to the EXE as <stem>.idb. An existing IDB is never overwritten (pass --out-dir
     to put it elsewhere).
The work folder is kept on failure (with the IDA log) and deleted on success (--keep-work keeps it).
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

DEFAULT_IDA_EXE = r"C:\STU_DASM\IDA55\idaw.exe"
IDA_EXE_ENV = "IDA55_EXE"
MARKER = ".create-done.txt"
PACKED_SUFFIX = "-fresh.idb"
DEFAULT_TIMEOUT_SECONDS = 1800


@dataclass(frozen=True)
class Profile:
    """One way to build a database."""
    description: str
    processor: str                      # -p
    file_type: str                      # -T: prefix of the loader's name in the load-file dialog
    compiler: str                       # -C: b = Borland, w = Watcom, v = Visual C++
    model: int                          # INF_MODEL: calling convention | memory model | pointer sizes
    sizes: Dict[str, int]               # INF_SIZEOF_*
    analysis: int                       # INF_AF / ANALYSIS
    analysis2: int                      # INF_AF2 / ANALYSIS2
    asmtype: int                        # INF_ASMTYPE: 0 = MASM, 1 = TASM
    indent: int                         # INF_INDENT / INDENTION
    comment_col: int                    # INF_COMMENT / COMMENTS_INDENTION
    margin: int                         # INF_MARGIN / MAX_DATALINE_LENGTH
    namelen: int                        # MAX_NAMES_LENGTH
    signatures: List[str] = field(default_factory=list)


PROFILES: Dict[str, Profile] = {
    # Borland C++ 3.1, 16-bit MS-DOS, medium model (far code, near data), cdecl: MoM and MoO1. Analysis flags are
    # WIZARDS.idb's (1.31) plus MAGIC.idb's hide-library, no-return and full stack-pointer analysis; listing layout
    # is WIZARDS.idb's (the layout the Piethawn ASM split expects).
    "borland16": Profile(
        description="Borland C++ 3.1, 16-bit MS-DOS EXE, medium model (MoM, MoO1)",
        processor="metapc",
        file_type="MS-DOS executable",
        compiler="b",
        model=0x3E,                     # CM_CC_CDECL 0x30 | CM_M_FN 0x0C (medium) | CM_N16_F32 0x02
        sizes={"INT": 2, "BOOL": 2, "ENUM": 2, "ALGN": 1, "SHORT": 2, "LONG": 4, "LLONG": 8, "LDBL": 10},
        analysis=0xFFFF,
        analysis2=0x0FDD,
        asmtype=1,
        indent=4,
        comment_col=40,
        margin=256,
        namelen=120,
        signatures=["bc31rtd"],
    ),
    # Microsoft C (runtime (c) 1990), 16-bit, MS LINK NE overlay format (4 KB MZ stub + NE header, target OS 0xFF):
    # Star Lords. Medium model and cdecl, as the Borland profile; analysis flags and listing layout are borland16's
    # so the same export and ASM split read it. No FLIRT signatures: IDA 5.5 has none for MS C 6 for DOS.
    "msc16ne": Profile(
        description="Microsoft C 6, 16-bit NE overlay EXE, medium model (Star Lords)",
        processor="metapc",
        file_type="New Executable (NE)",
        compiler="v",
        model=0x3E,                     # CM_CC_CDECL 0x30 | CM_M_FN 0x0C (medium) | CM_N16_F32 0x02
        sizes={"INT": 2, "BOOL": 2, "ENUM": 2, "ALGN": 1, "SHORT": 2, "LONG": 4, "LLONG": 8, "LDBL": 10},
        analysis=0xFFFF,
        analysis2=0x0FDD,
        asmtype=1,
        indent=4,
        comment_col=40,
        margin=256,
        namelen=120,
        signatures=[],
    ),
    # Sony PlayStation PS-X EXE, MIPS R3000A little-endian, Psy-Q (gcc) 3.4: Civizard's WIZARDS.EXE. IDA's psx
    # loader puts the text at its PS-X load address (0x8001xxxx). Psy-Q library code by IDA's psyq FLIRT signatures.
    "psx": Profile(
        description="Sony PlayStation PS-X EXE, MIPS R3000 little-endian, Psy-Q (Civizard)",
        processor="",                   # the psx loader picks the MIPS module itself (-p mipsrl hung it)
        file_type="Sony Playstation",
        compiler="g",
        model=0x33,                     # CM_CC_CDECL 0x30 | CM_N32_F48 0x03 (flat)
        sizes={"INT": 4, "BOOL": 4, "ENUM": 4, "ALGN": 4, "SHORT": 2, "LONG": 4, "LLONG": 8},
        analysis=0xFFFF,
        analysis2=0x0FDD,
        asmtype=0,
        indent=16,
        comment_col=40,
        margin=256,
        namelen=120,
        signatures=["psyq"],
    ),
    # Watcom C 10.x, 32-bit flat (DOS/4GW LE): MoO2's ORION2. Give it the LE image (the bound EXE from the
    # application's own MZ on, without the DOS/4GW loader in front; see Piethawn run_moo2_versions.py). Settings are
    # C:\STU_DASM\IDA55_MOO2131\ORION2-pre-p6.idb's (1.31, before any renames): cdecl flat, Watcom, 4-byte
    # int / enum / alignment, its analysis flags and listing layout. No FLIRT signatures: the debug symbols name
    # the runtime library.
    "watcom32le": Profile(
        description="Watcom C 10.x, 32-bit DOS/4GW LE, flat (MoO2)",
        processor="metapc",
        file_type="Linear Executable",
        compiler="w",
        model=0x33,                     # CM_CC_CDECL 0x30 | CM_N32_F48 0x03 (flat)
        sizes={"INT": 4, "BOOL": 4, "ENUM": 4, "ALGN": 4, "SHORT": 2, "LONG": 4, "LLONG": 8},
        analysis=0xFFFF,
        analysis2=0x3FFD,
        asmtype=0,
        indent=20,
        comment_col=100,
        margin=80,
        namelen=56,
        signatures=[],
    ),
}


class CreateIdbError(RuntimeError):
    pass


def render_idc(profile: Profile, label: str) -> str:
    """The build IDC for a profile."""
    sizes = "\n".join(f"  SetCharPrm(INF_SIZEOF_{k}, {v});" for k, v in profile.sizes.items())
    sigs = "\n".join(f'  ApplySig("{s}");' for s in profile.signatures)
    return f"""#include <idc.idc>

// Generated by IDA55-Py ida55py/create_idb.py (profile {label}).
static main()
{{
  auto packed, h, ea, n, lib, seg, nseg;

  Batch(1);
  SetCharPrm(INF_MODEL, 0x{profile.model:02X});
{sizes}
  SetShortPrm(INF_AF, 0x{profile.analysis:04X});
  SetShortPrm(INF_AF2, 0x{profile.analysis2:04X});
{sigs}
  Wait();
  // listing layout last, after the analysis (ida.cfg's second pass and the analysis can reset it)
  SetCharPrm(INF_ASMTYPE, {profile.asmtype});
  SetCharPrm(INF_INDENT, {profile.indent});
  SetCharPrm(INF_COMMENT, {profile.comment_col});
  SetShortPrm(INF_MARGIN, {profile.margin});
  SetShortPrm(INF_NAMELEN, {profile.namelen});

  n = 0; lib = 0;
  for ( ea = NextFunction(0); ea != BADADDR; ea = NextFunction(ea) )
  {{
    n = n + 1;
    if ( GetFunctionFlags(ea) & FUNC_LIB ) lib = lib + 1;
  }}
  nseg = 0;
  for ( seg = FirstSeg(); seg != BADADDR; seg = NextSeg(seg) ) nseg = nseg + 1;

  packed = GetIdbPath();
  packed = substr(packed, 0, strlen(packed) - 4) + "{PACKED_SUFFIX}";
  if ( !SaveBase(packed, 0) )
  {{
    Message("create-idb: pack failed\\n");
    Batch(0);
    Exit(3);
  }}
  h = fopen(GetIdbPath() + "{MARKER}", "w");
  fprintf(h, "profile={label}\\ninput_md5=%s\\nsegments=%d\\nfunctions=%d\\nlibrary_functions=%d\\npacked=%s\\n",
          GetInputMD5(), nseg, n, lib, packed);
  fclose(h);
  Batch(0);
  Exit(0);
}}
"""


def ida_command(ida_exe: Path, profile: Profile, script: Path, idb: Path, log: Path, exe: Path) -> List[str]:
    """The idaw.exe command line that creates idb from exe."""
    return [
        str(ida_exe), "-c", "-A", *([f"-p{profile.processor}"] if profile.processor else []), f"-T{profile.file_type}",
        f"-C{profile.compiler}",
        f"-DANALYSIS=0x{profile.analysis:04X}", f"-DANALYSIS2=0x{profile.analysis2:04X}",
        f"-DINDENTION={profile.indent}", f"-DCOMMENTS_INDENTION={profile.comment_col}",
        f"-DMAX_DATALINE_LENGTH={profile.margin}", f"-DMAX_NAMES_LENGTH={profile.namelen}",
        f"-o{idb}", f"-L{log}", f"-S{script}", str(exe),
    ]


def kill_tree(process: subprocess.Popen) -> None:
    """Kill IDA and anything it started."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True, check=False)
    else:
        process.kill()
    try:
        process.wait(timeout=30)
    except subprocess.TimeoutExpired:
        process.kill()


def run_until(command: Sequence[str], cwd: Path, done: Callable[[], bool], timeout_seconds: int,
              poll_seconds: float = 5.0) -> int:
    """Run IDA; once done() holds, give it one poll to exit by itself, then kill it."""
    print("+", " ".join(command), flush=True)
    process = subprocess.Popen(list(command), cwd=cwd)
    deadline = time.monotonic() + timeout_seconds
    try:
        while True:
            try:
                return process.wait(timeout=poll_seconds)
            except subprocess.TimeoutExpired:
                pass
            if done():
                time.sleep(poll_seconds)
                if process.poll() is not None:
                    return process.returncode
                print("NOTE: the database is saved but IDA did not exit; killing it (only the work folder is affected).")
                kill_tree(process)
                return 0
            if time.monotonic() > deadline:
                kill_tree(process)
                raise CreateIdbError(f"IDA did not finish within {timeout_seconds} seconds")
    except KeyboardInterrupt:
        kill_tree(process)
        raise


def created_txt(target: Path, exe: Path, record: str) -> Path:
    """Write <stem>.create.txt next to the IDB: source EXE, when, and the build marker's counts."""
    path = target.with_name(target.stem + ".create.txt")
    lines = [f"source_exe={exe}", f"created={datetime.now().isoformat(timespec='seconds')}",
             f"tool=IDA55-Py ida55py/create_idb.py"]
    lines += [line for line in record.splitlines() if not line.startswith("packed=")]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def create_one(exe: Path, profile_name: str, out_dir: Optional[Path], work_root: Path, ida_exe: Path,
               timeout_seconds: int, keep_work: bool, dry_run: bool) -> Path:
    """Build <out_dir or exe folder>/<stem>.idb from exe."""
    profile = PROFILES[profile_name]
    if not exe.is_file():
        raise FileNotFoundError(f"EXE not found: {exe}")
    target = (out_dir or exe.parent) / (exe.stem + ".idb")
    if target.exists():
        raise CreateIdbError(f"Refusing to overwrite an existing database: {target}")
    work = work_root / f"{exe.stem}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    work_exe = work / exe.name
    work_idb = work / (exe.stem + ".idb")
    script = work / "create_idb.idc"
    log = work / (exe.stem + ".ida.log")
    marker = Path(str(work_idb) + MARKER)
    packed = work / (exe.stem + PACKED_SUFFIX)
    command = ida_command(ida_exe, profile, script, work_idb, log, work_exe)
    print(f"{exe} -> {target}  (profile {profile_name}; work {work})")
    if dry_run:
        print("+", " ".join(command))
        return target
    work.mkdir(parents=True)
    shutil.copy2(exe, work_exe)
    script.write_text(render_idc(profile, profile_name), encoding="ascii")
    run_until(command, work, marker.is_file, timeout_seconds)
    if not marker.is_file():
        raise CreateIdbError(f"IDA did not save the database; the work folder is kept: {work}")
    if not packed.is_file() or packed.stat().st_size == 0 or packed.read_bytes()[:3] != b"IDA":
        raise CreateIdbError(f"The packed database is missing or not an IDB: {packed}; work folder kept: {work}")
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(target.name + ".tmp")
    shutil.copy2(packed, temp)
    os.replace(temp, target)
    record = marker.read_text(encoding="ascii", errors="replace").strip()
    summary = record.replace("\n", ", ")
    # IDA records the work copy as the input file, so keep where the EXE really came from next to the IDB
    created_txt(target, exe, record)
    shutil.copy2(log, target.with_name(exe.stem + ".create.ida.log")) if log.is_file() else None
    print(f"created {target}  ({summary})")
    if not keep_work:
        shutil.rmtree(work, ignore_errors=True)
    return target


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    """CLI."""
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("exes", nargs="+", type=Path, help="Executables to disassemble.")
    p.add_argument("--profile", choices=sorted(PROFILES), required=True)
    p.add_argument("--out-dir", type=Path, help="Where the .idb goes. Default: next to each EXE.")
    p.add_argument("--work-root", type=Path, default=Path(tempfile.gettempdir()) / "ida55-create")
    p.add_argument("--ida-exe", type=Path, default=Path(os.environ.get(IDA_EXE_ENV) or DEFAULT_IDA_EXE))
    p.add_argument("--timeout-seconds", type=int, default=DEFAULT_TIMEOUT_SECONDS)
    p.add_argument("--keep-work", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    return p.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Create each database; stop at the first failure."""
    args = parse_args(argv)
    for exe in args.exes:
        create_one(exe, args.profile, args.out_dir, args.work_root, args.ida_exe, args.timeout_seconds,
                   args.keep_work, args.dry_run)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (CreateIdbError, FileNotFoundError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(2)
