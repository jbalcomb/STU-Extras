from __future__ import annotations

import unittest

from release_name_sync import plan


def fn(start, end, name, data="", tails=()):
    """A Function with one main chunk of data plus tails [(start, end, data)]. Powered by Claude."""
    return plan.Function(start, end, name, ((start, end, data),) + tuple(tails))


class ReleaseNameSyncTests(unittest.TestCase):
    """Copying functions and names by address from the named 1.31 database. Powered by Claude."""

    def test_linear_reads_both_ida_address_forms(self) -> None:
        """Powered by Claude."""
        self.assertEqual(plan.linear("1000:1BD3"), 0x11BD3)
        self.assertEqual(plan.linear("0:00013F21"), 0x13F21)

    def test_checksum_matches_the_idc_formula(self) -> None:
        """acc = (acc * 31 + byte) & 0x7FFFFFFF, also past 32 bits. Powered by Claude."""
        acc = 0
        for b in bytes.fromhex("FFFFFFFFFFFFFFFF"):
            acc = (acc * 31 + b) & 0x7FFFFFFF
        self.assertEqual(plan.checksum("FFFFFFFFFFFFFFFF"), acc)
        self.assertEqual(plan.checksum("0102", plan.checksum("AB")), plan.checksum("AB0102"))

    def test_auto_names_are_not_copied(self) -> None:
        """Powered by Claude."""
        self.assertFalse(plan.copies_name("sub_1A2B0"))
        self.assertTrue(plan.copies_name("Apply_City_Changes"))
        self.assertTrue(plan.copies_name("j_o52p14_empty_function"))
        self.assertFalse(plan.copies_name('bad"name'))

    def test_idc_clears_creates_names_and_compares_in_that_order(self) -> None:
        """Powered by Claude."""
        src = [fn(0x10000, 0x10010, "Main_Menu", "90" * 16, [(0x10100, 0x10108, "C3" * 8)]),
               fn(0x10010, 0x10020, "sub_10010", "90" * 16)]
        idc = plan.render_idc(src, plan.reference_checksums(src), "MOM16000", "test")
        self.assertIn("prep(0x10000, 0x10100, 0x10108);", idc)                    # the tail's range is cleared too
        self.assertIn("mk(0x10000, 0x10010)", idc)
        self.assertIn("tail(0x10000, 0x10100, 0x10108)", idc)
        self.assertIn('nm(0x10000, "Main_Menu")', idc)
        self.assertNotIn('"sub_10010"', idc)                                       # auto name left to IDA
        self.assertIn("MOM16000: code differs from 1.31", idc)
        self.assertLess(idc.index("  prep("), idc.index("  made = made + mk("))
        self.assertLess(idc.index("  made = made + mk("), idc.index("  named = named + nm("))
        self.assertLess(idc.index("SaveBase(packed, 0)"), idc.index(plan.MARKER))
        self.assertNotIn('SaveBase("", 0)', idc)

    def test_verify_finds_missing_misnamed_and_changed(self) -> None:
        """Powered by Claude."""
        src = [fn(0x100, 0x110, "A", "90"), fn(0x110, 0x120, "B", "90"), fn(0x120, 0x130, "C", "90")]
        ref = plan.reference_checksums(src)
        result = [fn(0x100, 0x110, "A", "90"), fn(0x110, 0x120, "B_old", "90"), fn(0x140, 0x150, "Extra", "90")]
        v = plan.verify(src, result, ref)
        self.assertEqual([f.name for f in v.missing], ["C"])
        self.assertEqual([(f.name, got) for f, got in v.wrong_name], [("B", "B_old")])
        self.assertEqual(v.extra, 1)
        self.assertFalse(v.ok)
        absorbed = [fn(0x100, 0x110, "A", "90"), fn(0x110, 0x130, "B", "90")]      # C's start is inside B now
        v = plan.verify(src, absorbed, ref)
        self.assertTrue(v.ok)
        self.assertEqual([(f.name, o.name) for f, o in v.absorbed], [("C", "B")])
        patched = [fn(0x100, 0x110, "A", "91"), fn(0x110, 0x120, "B", "90"), fn(0x120, 0x130, "C", "90")]
        v = plan.verify(src, patched, ref)
        self.assertTrue(v.ok)
        self.assertEqual([f.name for f in v.changed], ["A"])


class AddressMapTests(unittest.TestCase):
    """1.31 addresses -> release addresses, per segment. Powered by Claude."""

    def test_moved_and_resized_segments(self) -> None:
        """ovrA grows by 0x10, so ovrB starts 0x10 later; in ovrA functions are matched by order and bytes.
        Powered by Claude."""
        S = plan.Segment
        ref_segs = [S("seg000", 0x100, 0x200), S("ovrA", 0x200, 0x240), S("ovrB", 0x240, 0x280)]
        rel_segs = [S("seg000", 0x100, 0x200), S("ovrA", 0x200, 0x250), S("ovrB", 0x250, 0x290)]
        body1, body2 = "558BEC" + "11" * 13, "558BEC" + "22" * 29
        ref = [fn(0x200, 0x210, "x", body1), fn(0x210, 0x230, "y", body2), fn(0x230, 0x240, "z", "33" * 16)]
        rel = [fn(0x200, 0x210, "sub_200", body1), fn(0x220, 0x240, "sub_220", body2),
               fn(0x240, 0x250, "sub_240", "C3" + "90" * 15)]
        am = plan.AddressMap(ref_segs, rel_segs, ref, rel)
        self.assertEqual(am.map(0x150), (0x150, "same"))
        self.assertEqual(am.map(0x245), (0x255, "segment-shifted"))
        self.assertEqual(am.map(0x210), (0x220, "matched"))
        self.assertIsNone(am.map(0x230))                                    # rewritten: nothing matches it
        src = [fn(0x150, 0x160, "Keep"), fn(0x210, 0x230, "Moved_In_Grown"), fn(0x230, 0x240, "Gone"),
               fn(0x248, 0x250, "Shifted", tails=[(0x270, 0x278, "")])]
        out, old_of, how, unplaced = plan.translate(src, am)
        self.assertEqual({f.name: f.start for f in out}, {"Keep": 0x150, "Moved_In_Grown": 0x220, "Shifted": 0x258})
        self.assertEqual(next(f for f in out if f.name == "Shifted").chunks[1][:2], (0x280, 0x288))
        self.assertEqual(old_of[0x258], 0x248)
        self.assertEqual(how[0x248], "segment-shifted")
        self.assertEqual([f.name for f in unplaced], ["Gone"])

    def test_segments_must_match_by_name(self) -> None:
        """Powered by Claude."""
        S = plan.Segment
        with self.assertRaises(ValueError):
            plan.AddressMap([S("seg000", 0, 16)], [S("seg001", 0, 16)], [], [])


class ExeLayoutTests(unittest.TestCase):
    """File offsets and relocations for the load image and VROOMM overlays. Powered by Claude."""

    @staticmethod
    def exe(code_byte: int, relocs, fixups) -> bytes:
        """MZ: 0x20-byte header, load image = seg000 (0x10 bytes) + stub050 (0x20-byte header), then FBOV and
        ovr050 (0x10 bytes of code, then its fixup words). Powered by Claude."""
        header = 0x20 + 4 * len(relocs)
        header += (-header) % 16
        image = bytearray(b"\x90" * 0x10)
        stub = bytearray(0x20)
        stub[0:2] = b"\xCD\x3F"
        stub[4:8] = (0).to_bytes(4, "little")              # fileoff
        stub[8:10] = (0x10).to_bytes(2, "little")          # codesize
        stub[10:12] = (2 * len(fixups)).to_bytes(2, "little")
        image += stub
        total = header + len(image)
        mz = bytearray(header)
        mz[0:2] = b"MZ"
        mz[2:4] = (total % 512).to_bytes(2, "little")
        mz[4:6] = ((total + 511) // 512).to_bytes(2, "little")
        mz[6:8] = len(relocs).to_bytes(2, "little")
        mz[8:10] = (header // 16).to_bytes(2, "little")
        mz[0x18:0x1A] = (0x20).to_bytes(2, "little")
        for i, r in enumerate(relocs):
            mz[0x20 + 4 * i:0x22 + 4 * i] = r.to_bytes(2, "little")
        ovr = bytes([code_byte]) * 0x10 + b"".join(f.to_bytes(2, "little") for f in fixups)
        return bytes(mz + image) + b"FBOV" + bytes(12) + ovr

    def test_offsets_and_compare(self) -> None:
        """Powered by Claude."""
        import tempfile
        from pathlib import Path
        from release_name_sync.exe_layout import ExeLayout, compare
        S = plan.Segment
        segs = [S("seg000", 0x10000, 0x10010), S("stub050", 0x10010, 0x10030), S("ovr050", 0x20000, 0x20010)]
        moved = [S("seg000", 0x10000, 0x10010), S("stub050", 0x10010, 0x10030), S("ovr050", 0x20100, 0x20110)]
        with tempfile.TemporaryDirectory() as d:
            paths = []
            for i, data in enumerate([self.exe(0x55, [4], [2]), self.exe(0x55, [], [2]), self.exe(0x55, [4], [6]),
                                      self.exe(0x56, [4], [2])]):
                paths.append(Path(d) / f"{i}.exe")
                paths[-1].write_bytes(data)
            a = ExeLayout(paths[0], segs)
            self.assertEqual(a.file_offset(0x10004), a.header + 4)
            self.assertEqual(a.overlay_file_base("ovr050"), a.image_end + 0x10)
            self.assertEqual(a.code([(0x20000, 0x20004)]), b"\x55" * 4)
            ovr, root = [(0x20000, 0x20010)], [(0x10000, 0x10010)]
            same = ExeLayout(paths[0], moved)                   # IDA placed the overlay elsewhere: no change
            self.assertIsNone(compare(a, ovr, same, [(0x20100, 0x20110)]))
            self.assertEqual(compare(a, root, ExeLayout(paths[1], segs), root), "relocations")
            self.assertEqual(compare(a, ovr, ExeLayout(paths[2], segs), ovr), "relocations")
            self.assertEqual(compare(a, ovr, ExeLayout(paths[3], segs), ovr), "code")


class CodeMatchTests(unittest.TestCase):
    """Group 2 signatures and ordering. Powered by Claude."""

    def test_masks(self) -> None:
        """Powered by Claude."""
        from release_name_sync.code_match import signatures, MASK
        M = MASK
        cases = [
            ("E83412", [0xE8, M, M], [0xE8, M, M]),                 # near call: target moves with the code
            ("A13412", [0xA1, M, M], [0xA1, M, M]),                 # mov ax,[1234h]: a global's address
            ("8B46FE", [0x8B, 0x46, M], [0x8B, 0x46, 0xFE]),        # mov ax,[bp-2]: stack offset kept in strict
            ("B80500", [0xB8, M, M], [0xB8, 0x05, 0x00]),           # mov ax,5: constant kept in strict
            ("9A78563412", [0x9A, M, M, M, M], [0x9A, M, M, M, M]), # far call
            ("7405", [0x74, M], [0x74, 0x05]),                      # short branch kept in strict
        ]
        for hexcode, loose, strict in cases:
            s = signatures(bytes.fromhex(hexcode), ())
            self.assertEqual(list(s.loose), loose, hexcode)
            self.assertEqual(list(s.strict), strict, hexcode)
        s = signatures(bytes.fromhex("B83412"), (1,))                  # mov ax, seg X: relocated word
        self.assertEqual(list(s.strict), [0xB8, M, M])

    def test_order_and_unique(self) -> None:
        """Powered by Claude."""
        from release_name_sync.code_match import _lis, _unique_pairs, Sig
        self.assertEqual(_lis([(0, 0), (1, 5), (2, 1), (3, 2), (4, 3)]), [(0, 0), (2, 1), (3, 2), (4, 3)])
        sig = lambda *b: Sig(tuple(b), tuple(b))
        rs = [sig(1, 2), sig(3, 4), sig(3, 4), sig(5, 6)]
        ts = [sig(5, 6), sig(3, 4), sig(1, 2), sig(3, 4)]
        self.assertEqual(sorted(_unique_pairs(range(4), range(4), rs, ts, 1)), [(0, 2), (3, 0)])


class DemoMergeTests(unittest.TestCase):
    """The demo takes each function's name from its better 1.31 match. Powered by Claude."""

    def test_better_match_then_wizards_and_no_name_twice(self) -> None:
        """Powered by Claude."""
        import run_release_name_sync as r
        from release_name_sync.code_match import CodeMatch, Match
        d = lambda s: fn(s, s + 8, f"sub_{s:X}")
        m = lambda ref, rel, how, sim=1.0: Match(ref, rel, how, "same", sim)
        w, g = CodeMatch(), CodeMatch()
        w.matches = {0x100: m(fn(0x100, 0x108, "UU_isascii"), d(0x500), "unique"),       # tie: WIZARDS
                     0x200: m(fn(0x200, 0x208, "F_PSUB@"), d(0x600), "similar", 0.65),   # MAGIC's exact one wins
                     0x300: m(fn(0x300, 0x308, "Shared"), d(0x700), "similar", 0.7)}     # name used again: dropped
        g.matches = {0x100: m(fn(0x100, 0x108, "RP_isascii"), d(0x500), "unique"),
                     0x200: m(fn(0x200, 0x208, "N_PADD@"), d(0x600), "found-in-gap"),
                     0x400: m(fn(0x400, 0x408, "Shared"), d(0x800), "unique")}
        names = {e: {o: x.ref.name for o, x in cm.matches.items()} for e, cm in (("WIZARDS", w), ("MAGIC", g))}
        chosen, lost = r.demo_candidates({"WIZARDS": w, "MAGIC": g}, names)
        self.assertEqual({s: c[2] for s, c in chosen.items()},
                         {0x500: "UU_isascii", 0x600: "N_PADD@", 0x800: "Shared"})
        self.assertEqual(len(lost), 3)


class LayoutCheckTests(unittest.TestCase):
    """Group 1 needs 1.31's file size and MZ header; only the relocation count may differ. Powered by Claude."""

    def test_relocation_count_may_differ_but_nothing_else(self) -> None:
        """Powered by Claude."""
        import contextlib, io, tempfile
        from pathlib import Path
        import run_release_name_sync as r
        base = bytearray(b"MZ" + bytes(26) + bytes(100))
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "a.exe", Path(d) / "b.exe"
            a.write_bytes(bytes(base))
            fewer = bytearray(base); fewer[6] = 4                  # relocation count
            b.write_bytes(bytes(fewer))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertTrue(r.same_layout(a, b))
            moved = bytearray(base); moved[0x14] = 1               # entry IP
            b.write_bytes(bytes(moved))
            self.assertFalse(r.same_layout(a, b))
            b.write_bytes(bytes(base) + b"x")                      # size
            self.assertFalse(r.same_layout(a, b))


class ClassifyTests(unittest.TestCase):
    """Kinds of change in a release patched in place. Powered by Claude."""

    def test_kinds(self) -> None:
        """Powered by Claude."""
        old = bytes.fromhex("558BEC83EC06568B7606C746FC0100E99B008B5EFC")
        self.assertEqual(plan.classify(old, bytes([0x90]) * len(old))[0], "replaced")                 # NOP fill
        self.assertEqual(plan.classify(old, bytes.fromhex("9A43008735") + bytes([0x90]) * 16)[0], "replaced")
        self.assertEqual(plan.classify(bytes.fromhex("558BEC5DCB"), bytes.fromhex("9A66044D1D"))[0], "replaced")
        patched = bytearray(old); patched[8] = 0x77
        self.assertEqual(plan.classify(old, bytes(patched))[0], "patched")
        self.assertEqual(plan.classify(old, bytes(range(1, len(old) + 1)))[0], "rewritten")


if __name__ == "__main__":
    unittest.main()
