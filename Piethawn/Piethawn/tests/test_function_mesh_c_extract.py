"""Tests for the P2 source parsers and the vote (function_mesh/c_extract.py, clang_extract.py, p2_extract.py).
Powered by Claude."""

from __future__ import annotations

import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

from function_mesh import c_extract as cx
from function_mesh import p2_extract as p2

HAS_TS = importlib.util.find_spec("tree_sitter") is not None and importlib.util.find_spec("tree_sitter_c") is not None
HAS_CLANG = importlib.util.find_spec("clang") is not None
HAS_CTAGS = shutil.which("ctags") is not None

BORLAND_C = b"""#include "GAME.H"
int foo(a, b)
int a; char b;
{
    asm mov ax, 3D00h
    asm int 21h
    return a;
}

void (*signal(int sig, void (*func)(int)))(int)
{
    return 0;
}

static int far * near Bar(void) { return 0; }

void interrupt far Handler(void)
{
    asm {
        cli
    }
}
#if 0
int Dead(void) { return 1; }
#else
int Alive(void) { return 2; }
#endif
"""
NAMES = {"foo", "signal", "Bar", "Handler", "Dead", "Alive"}


class ShimTest(unittest.TestCase):
    """shim() keeps lengths and lines while removing what tree-sitter cannot read. Powered by Claude."""

    def test_same_shape(self):
        """Same byte length and line breaks. Powered by Claude."""
        out = cx.shim(BORLAND_C)
        self.assertEqual(len(out), len(BORLAND_C))
        self.assertEqual(out.count(b"\n"), BORLAND_C.count(b"\n"))

    def test_blanks(self):
        """asm lines and blocks, DOS keywords, __based(...) and the C++ guard go; C stays. Powered by Claude."""
        out = cx.shim(BORLAND_C)
        self.assertNotIn(b"3D00h", out)
        self.assertNotIn(b"cli", out)
        self.assertNotIn(b"far", out)
        self.assertNotIn(b"interrupt", out)
        self.assertIn(b"int foo(a, b)", out)
        based = cx.shim(b'unsigned char __based(__segname("_CODE")) t[2] = { 1, 2 };\n')
        self.assertNotIn(b"__based", based)
        self.assertIn(b"t[2]", based)
        guard = b'#ifdef __cplusplus\nextern "C" {\n#endif\nint x;\n#ifdef __cplusplus\n}\n#endif\n'
        g = cx.shim(guard)
        self.assertNotIn(b'extern "C"', g)
        self.assertEqual(g.split(b"\n")[5].strip(), b"")

    def test_brace_outside_cplusplus_kept(self):
        """A lone } outside #ifdef __cplusplus is code and stays. Powered by Claude."""
        self.assertIn(b"}", cx.shim(b"void f(void)\n{\n}\n"))


class If0Test(unittest.TestCase):
    """#if 0 regions, nesting and #else. Powered by Claude."""

    def test_regions(self):
        """Dead inside #if 0, live after #else, nested #if inside dead stays dead. Powered by Claude."""
        src = b"a\n#if 0\nb\n#ifdef X\nc\n#endif\n#else\nd\n#endif\ne\n"
        self.assertEqual(cx.if0_lines(src), {3, 5})
        self.assertEqual(cx.if0_lines(BORLAND_C), {24})


class ProjectFixture(unittest.TestCase):
    """A temp project holding BORLAND_C as GAME.C and a header. Powered by Claude."""

    def setUp(self):
        """Write the files. Powered by Claude."""
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "src").mkdir()
        (root / "src" / "GAME.C").write_bytes(BORLAND_C)
        (root / "src" / "GAME.H").write_bytes(b"int foo();\n")
        self.project = cx.Project("moo1", root, ["src"], [])
        self.paths = self.project.files()

    def tearDown(self):
        """Remove the files. Powered by Claude."""
        self.tmp.cleanup()


class ExtractorTest(ProjectFixture):
    """Each parser on hard C. Powered by Claude."""

    def test_files(self):
        """Upper-case extensions count. Powered by Claude."""
        self.assertEqual([p.name for p in self.paths], ["GAME.C", "GAME.H"])

    def test_rx_brace_misses_kr(self):
        """The brace scanner's known K&R miss: the reason there are several voters. Powered by Claude."""
        names = {d.name for d in cx.rx_brace(self.project, self.paths[0])}
        self.assertNotIn("foo", names)
        self.assertIn("Bar", names)

    @unittest.skipUnless(HAS_TS, "tree-sitter not installed")
    def test_tree_sitter(self):
        """tree-sitter finds all six, at the name's line, with end lines. Powered by Claude."""
        defs = {d.name: d for d in cx.tree_sitter_defs(self.project, self.paths[0])}
        self.assertEqual(set(defs), NAMES)
        self.assertEqual((defs["foo"].line, defs["foo"].end), (2, 8))
        self.assertEqual(defs["signal"].line, 10)
        self.assertEqual(cx.tree_sitter_errors(self.paths[0]), [])

    @unittest.skipUnless(HAS_CTAGS, "ctags not on PATH")
    def test_ctags(self):
        """ctags finds all but the #if 0 one (it skips dead code by design). Powered by Claude."""
        names = {d.name for d in cx.ctags_all(self.project, self.paths)}
        self.assertEqual(names, NAMES - {"Dead"})

    @unittest.skipUnless(HAS_CLANG, "libclang not installed")
    def test_libclang(self):
        """libclang sees through the shim and evaluates #if 0. Powered by Claude."""
        from function_mesh import clang_extract
        report = {}
        names = {d.name for d in clang_extract.extract(self.project, self.paths, report)}
        self.assertEqual(names, NAMES - {"Dead"})
        self.assertEqual(report["fatal"], {})


class VoteTest(unittest.TestCase):
    """Merging parsers' lists. Powered by Claude."""

    def d(self, name, line, file="a.c", end=None):
        """A Def. Powered by Claude."""
        return cx.Def(file, name, line, end, "c-def")

    def test_slack_and_verdicts(self):
        """Lines within LINE_SLACK merge; verdicts follow who found it. Powered by Claude."""
        found = {"rx_brace": [self.d("F", 10)], "rx_line": [self.d("F", 11)], "ctags": [self.d("F", 10, end=20)],
                 "tree_sitter": [self.d("F", 10, end=20), self.d("G", 30)]}
        rows = {r["name"]: r for r in p2.vote(found, ["rx_brace", "rx_line", "ctags", "tree_sitter"])}
        self.assertEqual(rows["F"]["verdict"], "agreed")
        self.assertEqual(rows["F"]["line"], 10)
        self.assertIn("line-differs", rows["F"]["flags"])
        self.assertEqual(rows["G"]["verdict"], "single")
        self.assertEqual(rows["G"]["missing"], "rx_brace,rx_line,ctags")

    def test_defined_twice_and_if0(self):
        """Two far-apart definitions stay two rows; ctags is not expected inside #if 0. Powered by Claude."""
        found = {"rx_brace": [self.d("R", 5), self.d("R", 50)], "ctags": [self.d("R", 50)]}
        rows = p2.vote(found, ["rx_brace", "ctags"], dead={"a.c": {5}})
        self.assertEqual(len(rows), 2)
        first = rows[0]
        self.assertIn("if0", first["flags"])
        self.assertIn("defined-twice", first["flags"])
        self.assertEqual(first["missing"], "")
        self.assertEqual(first["ctags"], "-")

    def test_asm_applicability(self):
        """Only rx_brace and ctags apply to assembly. Powered by Claude."""
        self.assertEqual(p2.applicable("x/FONT.ASM", list(cx.EXTRACTORS)), ["rx_brace", "ctags"])


if __name__ == "__main__":
    unittest.main()
