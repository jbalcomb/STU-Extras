"""Source-side function lists: every function definition in a project, found by several independent parsers.

No single regular expression finds every C function definition (nesting, K&R parameter lists, macros, #ifdef-split
headers, function-pointer returns), so each parser here is one voter and disagreement is a finding:

  rx_brace     mom131_name_sync.mom131_functions.c_definitions: top-level "{" after a parameter list; ASM PROC lines
  rx_line      remom_name_sync.remom_index.signature_at: line-based signature match (ReMoM's own)
  ctags        Universal Ctags (JSON output, start and end line); ASM PROC labels
  tree_sitter  tree-sitter-c on the text after shim(): Borland / Watcom keywords and inline asm blanked to spaces
               (line numbers kept), as a compiler shim header would define them away
  libclang     the compiler front end (function_mesh/clang_extract.py, per-project configuration)

Each returns Def(file, name, line, end, kind): file relative to the project root with "/", line = the line of the
function's name, end = its closing line when the parser knows it, kind "c-def" or "asm-proc". Powered by Claude."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from mom131_name_sync.mom131_functions import asm_definitions, c_definitions
from remom_name_sync.remom_index import PREFIX_COMMENT, block_comment_lines, signature_at

C_EXT = {".c", ".h"}
ASM_EXT = {".asm"}


@dataclass(frozen=True)
class Def:
    """One function definition as one parser saw it. Powered by Claude."""
    file: str
    name: str
    line: int
    end: Optional[int]
    kind: str


@dataclass
class Project:
    """Where a project's source is and which files count. Powered by Claude."""
    name: str
    root: Path
    folders: List[str]
    exclude: List[str]

    def files(self) -> List[Path]:
        """C, header and assembly files under the folders, minus excluded path parts, sorted. Powered by Claude."""
        out = []
        for folder in self.folders:
            for dirpath, dirnames, filenames in os.walk(self.root / folder):
                dirnames[:] = sorted(d for d in dirnames if d not in self.exclude)
                for fn in sorted(filenames):
                    if Path(fn).suffix.lower() in C_EXT | ASM_EXT:
                        out.append(Path(dirpath) / fn)
        return out

    def rel(self, path: Path) -> str:
        """Project-relative path with forward slashes. Powered by Claude."""
        return os.path.relpath(path, self.root).replace(os.sep, "/")


PROJECTS = {
    "remom": Project("remom", Path("C:/STU/devel/ReMoM"), ["MoM/src", "MoX/src", "STU/src", "src"], ["tests"]),
    "mom131": Project("mom131", Path("C:/STU/devel/mom131-bridge"), ["src"], []),
    "moo1": Project("moo1", Path("C:/STU/devel/moo1_130"), ["src"], []),
    "moo2": Project("moo2", Path("C:/claudeprojects/masteroforion2/moo2-source"), ["src"], []),
}


def is_asm(path: Path) -> bool:
    """Assembly source by extension. Powered by Claude."""
    return path.suffix.lower() in ASM_EXT


def read_bytes(path: Path) -> bytes:
    """File bytes (sources are DOS-era latin-1 or UTF-8; parsers get bytes). Powered by Claude."""
    return path.read_bytes()


# ---------------------------------------------------------------- regex voters (the existing extractors, unchanged)

def rx_brace(project: Project, path: Path) -> List[Def]:
    """mom131's brace scanner for C, its PROC regex for assembly. Powered by Claude."""
    text = read_bytes(path).decode("latin-1")
    rel = project.rel(path)
    if is_asm(path):
        return [Def(rel, n, ln, None, "asm-proc") for n, ln, _ in asm_definitions(text)]
    return [Def(rel, n, ln, None, "c-def") for n, ln, _ in c_definitions(text)]


def rx_line(project: Project, path: Path) -> List[Def]:
    """ReMoM's line-based signature matcher, as scan_remom() drives it (no assembly). Powered by Claude."""
    if is_asm(path):
        return []
    lines = read_bytes(path).decode("utf-8", errors="replace").splitlines()
    in_block = block_comment_lines(lines)
    rel, out, skip_to = project.rel(path), [], -1
    for i, raw in enumerate(lines):
        if i <= skip_to or in_block[i]:
            continue
        line = PREFIX_COMMENT.sub("", raw) if raw.startswith("/*") else raw
        text = line.strip()
        if not text or text.startswith(("#", "//")) or line[0].isspace():
            continue
        sig = signature_at(lines[:i] + [line] + lines[i + 1:], i)
        if sig:
            fn, kind, skip_to = sig
            if kind == "definition":
                out.append(Def(rel, fn, i + 1, None, "c-def"))
    return out


# ---------------------------------------------------------------- Universal Ctags

PROC_LINE = re.compile(r"^/\^\s*[A-Za-z_@$?][\w@$?]*\s+proc\b", re.IGNORECASE)


def ctags_exe() -> str:
    """The ctags executable; raises if Universal Ctags is not on PATH. Powered by Claude."""
    exe = shutil.which("ctags")
    if not exe:
        raise FileNotFoundError("Universal Ctags (ctags) is not on PATH")
    return exe


def ctags_version() -> str:
    """First line of `ctags --version`. Powered by Claude."""
    out = subprocess.run([ctags_exe(), "--version"], capture_output=True, text=True, check=True).stdout
    return out.splitlines()[0]


def ctags_all(project: Project, paths: List[Path]) -> List[Def]:
    """One ctags run over all files: C function definitions, and assembly labels whose line is a PROC. Powered by Claude."""
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as fl:
        fl.write("\n".join(str(p) for p in paths))
    try:
        cmd = [ctags_exe(), "--output-format=json", "--fields=+neS", "--languages=C,Asm",
               "--langmap=C:.c.h.C.H,Asm:.asm.ASM", "--kinds-C=f", "--kinds-Asm=l", "-L", fl.name, "-o", "-"]
        proc = subprocess.run(cmd, capture_output=True, check=True)
    finally:
        os.unlink(fl.name)
    out = []
    for raw in proc.stdout.splitlines():
        tag = json.loads(raw.decode("utf-8", errors="replace"))
        if tag.get("_type") != "tag":
            continue
        rel = project.rel(Path(tag["path"]))
        if tag["kind"] == "function":
            out.append(Def(rel, tag["name"], tag["line"], tag.get("end"), "c-def"))
        elif tag["kind"] == "label" and PROC_LINE.match(tag.get("pattern", "")):
            out.append(Def(rel, tag["name"], tag["line"], tag.get("end"), "asm-proc"))
    return out


# ---------------------------------------------------------------- tree-sitter

SHIM_KEYWORDS = re.compile(
    rb"\b(?:_?_?far|_?_?near|_?_?huge|_?_?pascal|_?_?cdecl|_?_?interrupt|_?_?loadds|_?_?saveregs|_?_?export"
    rb"|__watcall|__fastcall|__syscall|_cs|_ds|_es|_ss|_seg)\b")
SHIM_BASED = re.compile(rb"\b__based\s*\((?:[^()]|\([^()]*\))*\)")     # Watcom: __based(__segname("_CODE"))
SHIM_ASM = re.compile(rb"^[ \t]*_?_?asm\b")
CPLUSPLUS_IF = re.compile(rb"^[ \t]*#[ \t]*if(?:def[ \t]+__cplusplus\b|[ \t]+defined[ \t]*\(?[ \t]*__cplusplus\b)")
CPLUSPLUS_GUARD = re.compile(rb'^[ \t]*(?:extern[ \t]+"C"[ \t]*\{|\})[ \t]*(?://.*)?\r?$')
PP_IF = re.compile(rb"^[ \t]*#[ \t]*if")
PP_ELSE = re.compile(rb"^[ \t]*#[ \t]*(?:else|elif)\b")
PP_ENDIF = re.compile(rb"^[ \t]*#[ \t]*endif\b")
PP_IF0 = re.compile(rb"^[ \t]*#[ \t]*if[ \t]+0\b")


def _blank(chunk: bytes) -> bytes:
    """Spaces for every byte but newlines. Powered by Claude."""
    return re.sub(rb"[^\n]", b" ", chunk)


def shim(source: bytes) -> bytes:
    """Standard C for tree-sitter: inline asm lines / blocks, DOS-compiler keywords and the C++ `extern "C" {` / `}`
    guard lines inside `#ifdef __cplusplus` blanked, same length and line breaks. Powered by Claude."""
    out, in_block, in_cpp = [], False, False
    for line in source.split(b"\n"):
        if CPLUSPLUS_IF.match(line):
            in_cpp = True
        elif in_cpp and PP_ENDIF.match(line):
            in_cpp = False
        elif in_cpp and CPLUSPLUS_GUARD.match(line):
            out.append(_blank(line))
            continue
        if in_block:
            if b"}" in line:
                in_block = False
            out.append(_blank(line))
            continue
        if SHIM_ASM.match(line):
            if b"{" in line and b"}" not in line:
                in_block = True
            out.append(_blank(line))
            continue
        line = SHIM_BASED.sub(lambda m: _blank(m.group(0)), line)
        out.append(SHIM_KEYWORDS.sub(lambda m: _blank(m.group(0)), line))
    return b"\n".join(out)


def if0_lines(source: bytes) -> set:
    """Line numbers (1-based) inside a `#if 0` branch, nesting-aware; an `#else` / `#elif` ends the dead branch.
    Such code is in no build. Powered by Claude."""
    dead, stack = set(), []                     # stack of "is this #if group's current branch dead"
    for number, line in enumerate(source.split(b"\n"), 1):
        if PP_IF.match(line):
            stack.append(bool(stack and stack[-1]) or bool(PP_IF0.match(line)))
            continue
        if PP_ELSE.match(line) and stack:
            outer = len(stack) > 1 and stack[-2]
            stack[-1] = bool(outer)
            continue
        if PP_ENDIF.match(line) and stack:
            stack.pop()
            continue
        if stack and stack[-1]:
            dead.add(number)
    return dead


_TS_PARSER = None


def ts_parser():
    """The tree-sitter C parser, made once. Powered by Claude."""
    global _TS_PARSER
    if _TS_PARSER is None:
        import tree_sitter_c
        from tree_sitter import Language, Parser
        _TS_PARSER = Parser(Language(tree_sitter_c.language()))
    return _TS_PARSER


def _declared_name(node):
    """The identifier a declarator declares, through pointer / parenthesized / function declarators. Powered by Claude."""
    if node is None:
        return None
    if node.type in ("identifier", "field_identifier"):
        return node
    inner = node.child_by_field_name("declarator")
    if inner is not None:
        return _declared_name(inner)
    for child in node.named_children:
        if child.type != "parameter_list":
            found = _declared_name(child)
            if found is not None:
                return found
    return None


def tree_sitter_defs(project: Project, path: Path) -> List[Def]:
    """function_definition nodes anywhere in the tree (inside #if blocks too); parse errors in .errors. Powered by Claude."""
    if is_asm(path):
        return []
    tree = ts_parser().parse(shim(read_bytes(path)))
    rel, out = project.rel(path), []
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if node.type == "function_definition":
            name = _declared_name(node.child_by_field_name("declarator"))
            at = name or node
            out.append(Def(rel, name.text.decode("latin-1") if name else "?", at.start_point[0] + 1,
                           node.end_point[0] + 1, "c-def"))
            continue
        stack.extend(reversed(node.children))
    out.sort(key=lambda d: d.line)
    return out


def tree_sitter_errors(path: Path) -> List[int]:
    """Lines of ERROR / missing nodes tree-sitter reports for a file (after shim). Powered by Claude."""
    if is_asm(path):
        return []
    tree = ts_parser().parse(shim(read_bytes(path)))
    lines, stack = [], [tree.root_node]
    while stack:
        node = stack.pop()
        if node.type == "ERROR" or node.is_missing:
            lines.append(node.start_point[0] + 1)
        if node.has_error:
            stack.extend(node.children)
    return sorted(set(lines))


PER_FILE = {"rx_brace": rx_brace, "rx_line": rx_line, "tree_sitter": tree_sitter_defs}
EXTRACTORS = ("rx_brace", "rx_line", "ctags", "tree_sitter", "libclang")


def run_extractors(project: Project, paths: Iterable[Path], names: Iterable[str]) -> Dict[str, List[Def]]:
    """{extractor: defs} for the named extractors (libclang is run by clang_extract). Powered by Claude."""
    paths = list(paths)
    result: Dict[str, List[Def]] = {}
    for name in names:
        if name == "ctags":
            result[name] = ctags_all(project, paths)
        elif name in PER_FILE:
            result[name] = [d for p in paths for d in PER_FILE[name](project, p)]
    return result
