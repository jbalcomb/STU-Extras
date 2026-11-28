"""The libclang voter for P2: function definitions as the compiler front end sees them (macros expanded, #if evaluated
with the project's defines).

Per file:
  - the main file is given to clang as shim() text (inline asm and DOS-compiler keywords blanked, line numbers kept);
    headers are read from disk, so the same keywords are also -D'd away
  - include path: every project folder that holds a header, then the compiler's own headers where we have them
    (Borland C++ 3.1 for mom131 / moo1); -nostdinc for the DOS projects so the host's headers do not stand in
  - a header that is still not found is a fatal error in clang (it stops the file), so each run collects the
    "file not found" names, writes an empty stand-in header for each into a scratch folder, and parses again
A definition is kept when its location is a file of the project (headers included) and is_definition() is true.
Powered by Claude."""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from typing import Dict, List, Set

from function_mesh import c_extract as cx

DOS_DEFINES = ["far", "near", "huge", "pascal", "cdecl", "interrupt", "_far", "_near", "_huge", "_pascal",
               "_cdecl", "_interrupt", "__far", "__near", "__huge", "__pascal", "__cdecl", "__interrupt",
               "_loadds", "__loadds", "_saveregs", "__saveregs", "_export", "__export", "__watcall", "__syscall",
               "_cs", "_ds", "_es", "_ss", "_seg", "__based(x)", "_Cdecl", "_CType", "_FAR", "_FARFUNC", "_Pascal"]
CONFIG = {
    # ReMoM as its Debug build (CMakeLists.txt:198 STU_DEBUG; STU_CLOG defaults on with it), the config with most code
    "remom": {"std": "c11", "nostdinc": False, "system": [], "defines": ["STU_DEBUG=1", "NO_SOUND_LIBRARY=1"]},
    "mom131": {"std": "gnu89", "nostdinc": True, "system": ["C:/STU_DASM/drake178/BORLANDC/INCLUDE"],
               "defines": DOS_DEFINES + ["__TURBOC__=0x0410", "__BORLANDC__=0x0410", "__MSDOS__", "__MEDIUM__"]},
    "moo1": {"std": "gnu89", "nostdinc": True, "system": ["C:/STU_DASM/drake178/BORLANDC/INCLUDE"],
             "defines": DOS_DEFINES + ["__TURBOC__=0x0410", "__BORLANDC__=0x0410", "__MSDOS__", "__MEDIUM__"]},
    # moo2-source's build SUBSTs E: F: L: to src/ (tools/build_src.py; RESUME.txt): #include "l:\simtex\wsimtex.h"
    # Watcom headers from the ISOs: game modules 10.6, engine (src/WLIBS) 10.0a (moo2-source RESUME.txt)
    "moo2": {"std": "gnu89", "nostdinc": True, "system": ["J:/claudeprojects/Watcom CPP 10.6 ISO/H"],
             "system_by_folder": {"src/WLIBS": ["J:/claudeprojects/Watcom CPP 10.0a ISO/WATCOM_C10A/WATCOM/H"]},
             "defines": DOS_DEFINES + ["__WATCOMC__=1060", "__DOS__", "__386__", "M_I386", "__FLAT__"],
             "drives": {"e": "src", "f": "src", "l": "src", "": "src"}},   # "": root of the current drive (F:)
}
DRIVE_INCLUDE = re.compile(rb'^([ \t]*#[ \t]*include[ \t]*["<])([A-Za-z]:|)[\\/]([^">]*)([">])', re.MULTILINE)
RESOURCE_DIR = "C:/Program Files/LLVM/lib/clang/20"
NOT_FOUND = re.compile(r"'([^']+)' file not found")
MAX_PASSES = 40          # clang reports one missing header per pass (it is fatal), so a file may need several


def _clang():
    """clang.cindex, imported on first use. Powered by Claude."""
    import clang.cindex as ci
    return ci


def include_dirs(project: cx.Project, paths: List[Path]) -> List[str]:
    """Every folder of the project that holds a header, in path order. Powered by Claude."""
    seen, out = set(), []
    for p in paths:
        if p.suffix.lower() == ".h" and p.parent not in seen:
            seen.add(p.parent)
            out.append(str(p.parent))
    return out


def system_dirs(project: cx.Project, path: Path) -> List[str]:
    """The compiler header folders for one file: a folder-specific set ("system_by_folder") or the project's.
    Powered by Claude."""
    cfg = CONFIG[project.name]
    rel = project.rel(path)
    for folder, dirs in cfg.get("system_by_folder", {}).items():
        if rel.startswith(folder + "/"):
            return dirs
    return cfg["system"]


def args_for(project: cx.Project, paths: List[Path], stub_dir: str, path: Path = None) -> List[str]:
    """clang command-line arguments for the project (for one file, when its compiler headers differ). Powered by Claude."""
    cfg = CONFIG[project.name]
    args = ["-x", "c", f"-std={cfg['std']}", "-w", "-ferror-limit=0", "-fno-spell-checking",
            "-Wno-error", "-fms-extensions"]
    if cfg["nostdinc"]:
        args.append("-nostdinc")
    elif os.path.isdir(RESOURCE_DIR):
        args += ["-resource-dir", RESOURCE_DIR]           # the pip libclang has no built-in headers (stdint.h, ...)
    args += [f"-D{d}=" if "=" not in d else f"-D{d}" for d in cfg["defines"]]
    args += [f"-I{d}" for d in include_dirs(project, paths)]
    args += [f"-isystem{d}" for d in (system_dirs(project, path) if path else cfg["system"]) if os.path.isdir(d)]
    args.append(f"-I{stub_dir}")
    return args


def clang_text(project: cx.Project, path: Path) -> str:
    """What clang reads for a project file: shim() text, with drive-letter includes mapped through the project's
    "drives" (a SUBSTed drive -> a project folder). Powered by Claude."""
    text = cx.shim(path.read_bytes())
    drives = CONFIG[project.name].get("drives", {})
    if drives:
        def to_real(m):
            folder = drives.get(m.group(2).decode().lower().rstrip(":"))
            if folder is None:
                return m.group(0)
            real = (project.root / folder / m.group(3).decode("latin-1").replace("\\", "/")).as_posix()
            return m.group(1) + real.encode("latin-1") + m.group(4)
        text = DRIVE_INCLUDE.sub(to_real, text)
    return text.decode("latin-1")


def _write_stub(stub_dir: str, name: str) -> bool:
    """An empty header at stub_dir/name (sub-folders made, backslashes accepted); False if it already exists or the
    name is absolute (a stand-in cannot be found there). Powered by Claude."""
    if re.match(r"^[A-Za-z]:|^[\\/]", name):
        return False
    target = Path(stub_dir) / name.replace("\\", "/")
    if target.exists():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("/* stand-in written by function_mesh/clang_extract.py */\n", encoding="ascii")
    return True


def _definitions(tu, project: cx.Project, files: Set[str]) -> List[cx.Def]:
    """Function definitions whose location is a project file, walking into extern "C" blocks. Powered by Claude."""
    ci = _clang()
    out, stack = [], list(tu.cursor.get_children())
    while stack:
        c = stack.pop()
        if c.kind in (ci.CursorKind.LINKAGE_SPEC, ci.CursorKind.UNEXPOSED_DECL):
            stack.extend(c.get_children())
            continue
        if c.kind != ci.CursorKind.FUNCTION_DECL or not c.is_definition() or c.location.file is None:
            continue
        path = os.path.normcase(os.path.abspath(c.location.file.name))
        if path in files:
            out.append(cx.Def(project.rel(Path(c.location.file.name)), c.spelling, c.location.line,
                              c.extent.end.line, "c-def"))
    return out


def extract(project: cx.Project, paths: List[Path], report: Dict = None) -> List[cx.Def]:
    """libclang definitions for every C file of the project (one translation unit per .c / .C file; headers'
    definitions are collected from whichever unit includes them). report gets stand-in headers and fatal files.
    Powered by Claude."""
    ci = _clang()
    index = ci.Index.create()
    files = {os.path.normcase(os.path.abspath(p)): p for p in paths}
    found: Dict[tuple, cx.Def] = {}
    stubs: List[str] = []
    fatal: Dict[str, str] = {}
    with tempfile.TemporaryDirectory(prefix="mesh-clang-stubs-") as stub_dir:
        headers = [(str(p), clang_text(project, p)) for p in paths if p.suffix.lower() == ".h"]
        for p in paths:
            if p.suffix.lower() != ".c":
                continue
            args = args_for(project, paths, stub_dir, p)
            unsaved = [(str(p), clang_text(project, p))] + headers
            for _ in range(MAX_PASSES):
                tu = index.parse(str(p), args=args, unsaved_files=unsaved)
                missing = [m.group(1) for d in tu.diagnostics if d.severity >= ci.Diagnostic.Fatal
                           for m in [NOT_FOUND.search(d.spelling)] if m]
                new = [n for n in missing if _write_stub(stub_dir, n)]
                stubs += new
                if not new:
                    break
            fatal_diags = [d.spelling for d in tu.diagnostics if d.severity >= ci.Diagnostic.Fatal]
            if fatal_diags:
                fatal[project.rel(p)] = fatal_diags[0]
            for d in _definitions(tu, project, set(files)):
                found.setdefault((d.file, d.name, d.line), d)
    if report is not None:
        report["stand_in_headers"] = sorted(set(stubs))
        report["fatal"] = fatal
    return sorted(found.values(), key=lambda d: (d.file, d.line))
