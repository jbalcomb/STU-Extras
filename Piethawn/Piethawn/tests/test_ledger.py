from __future__ import annotations

import tempfile
import unittest
import unittest.mock
from pathlib import Path

from function_mesh import ledger_build as L
from function_mesh import ledger_check as C
from function_mesh import ledger_drift as D


class NormOpsTests(unittest.TestCase):
    def test_data_addresses_are_blanked_with_their_sign(self) -> None:
        self.assertEqual(L.norm_ops("and", "word ptr [bx + 0x3330], 0xfdff"),
                         L.norm_ops("and", "word ptr [bx - 0x7906], 0xfdff"))

    def test_cs_variables_are_blanked_even_when_written_in_decimal(self) -> None:
        self.assertEqual(L.norm_ops("mov", "word ptr cs:[0xa], bx"), L.norm_ops("mov", "word ptr cs:[6], bx"))

    def test_stack_offsets_stay(self) -> None:
        self.assertNotEqual(L.norm_ops("mov", "ax, word ptr [bp + 6]"), L.norm_ops("mov", "ax, word ptr [bp + 8]"))

    def test_small_constants_stay(self) -> None:
        self.assertNotEqual(L.norm_ops("mov", "bx, 6"), L.norm_ops("mov", "bx, 4"))

    def test_call_targets_are_blanked(self) -> None:
        self.assertEqual(L.norm_ops("lcall", "0x16a9, 0xc"), L.norm_ops("lcall", "0x1617, 8"))
        self.assertEqual(L.norm_ops("call", "0x1a"), L.norm_ops("call", "9"))


class ConstantsTests(unittest.TestCase):
    def test_compare_constants_tell_look_alikes_apart(self) -> None:
        file_anim = [("mov", "ax, 0x26aa"), ("cmp", "si, 0x7c00"), ("add", "si, word ptr [0xe7e4]")]
        emm = [("mov", "ax, 0x31d1"), ("cmp", "si, 0xc000"), ("add", "si, word ptr [0xa7da]")]
        self.assertEqual(L.shape(file_anim), L.shape(emm))
        self.assertNotEqual(L.constants(file_anim), L.constants(emm))

    def test_data_offsets_and_memory_operands_are_not_constants(self) -> None:
        self.assertEqual(L.constants([("mov", "ax, 0x26aa"), ("cmp", "word ptr [0x1234], 0x5")]), "")


class SameButEpilogueTests(unittest.TestCase):
    def test_a_left_out_epilogue_is_the_same_code(self) -> None:
        body = [("mov", "eax, edx"), ("leave", "")]
        self.assertTrue(L.same_but_epilogue(body, body + [("pop", "edi"), ("pop", "esi"), ("ret", "")]))
        self.assertTrue(L.same_but_epilogue(body + [("ret", "")], body))

    def test_other_extra_code_is_a_change(self) -> None:
        body = [("mov", "eax, edx"), ("leave", "")]
        self.assertFalse(L.same_but_epilogue(body, body + [("pop", "edi")]))
        self.assertFalse(L.same_but_epilogue(body, body + [("inc", "eax"), ("ret", "")]))


class KeyTests(unittest.TestCase):
    def test_remom_ids_take_the_mesh_form(self) -> None:
        self.assertEqual(L.norm_remom_id("WZD s14p01"), "WZD s014p01")
        self.assertEqual(L.norm_remom_id("MGC o050p01"), "MGC o050p01")
        self.assertEqual(L.norm_remom_id("-"), "")

    def test_routine_order_is_game_exe_address(self) -> None:
        keys = ["MOO2.ORION2.010018", "MOM.MAGIC.010000", "MOM.WIZARDS.020000", "MOO1.STARMAP.010000",
                "MOO1.ORION.030000"]
        self.assertEqual(sorted(keys, key=L.order), ["MOO1.ORION.030000", "MOO1.STARMAP.010000",
                                                     "MOM.WIZARDS.020000", "MOM.MAGIC.010000", "MOO2.ORION2.010018"])

    def test_release_only_routines_sort_after_the_reference_ones_by_release(self) -> None:
        keys = ["MOM.COMBAT@IDA55_CMK.8004F474", "MOM.WIZARDS@IDA55_MOM100.042904", "MOM.MAGIC.010000",
                "MOO1.VORTEX@IDA55_SL.0023D2", "MOO1.STARLORD@IDA55_SL.0023D2", "MOM.MAGIC@IDA55_MOMDEM.04A6A8",
                "MOO1.STARMAP.010000"]
        self.assertEqual(sorted(keys, key=L.order), [
            "MOO1.STARMAP.010000", "MOO1.STARLORD@IDA55_SL.0023D2", "MOO1.VORTEX@IDA55_SL.0023D2",
            "MOM.MAGIC.010000", "MOM.MAGIC@IDA55_MOMDEM.04A6A8", "MOM.WIZARDS@IDA55_MOM100.042904",
            "MOM.COMBAT@IDA55_CMK.8004F474"])
        self.assertEqual(L.split_key("MOM.COMBAT@IDA55_CMK.8004F474"), ("MOM", "COMBAT", "IDA55_CMK", 0x8004F474))

    def test_module_stem(self) -> None:
        self.assertEqual(L.module_stem("L:\\MOX\\AIBUILD.C"), "AIBUILD")
        self.assertTrue(L.is_watcom_runtime("cstrt386"))
        self.assertFalse(L.is_watcom_runtime("aila.asm"))
        self.assertFalse(L.is_watcom_runtime("F:\\WLIBS\\dos\\dos.c"))


class DeadTailTests(unittest.TestCase):
    BODY = [("push", "bp"), ("mov", "bp, sp")] + [("inc", "si")] * 6 + [("mov", "ah, 0x4c"), ("int", "0x21")]

    @staticmethod
    def info(ins):
        return (len(ins), "", ins, [])

    def test_dos_exit_ends_the_flow(self) -> None:
        self.assertTrue(L.flow_end(self.BODY, len(self.BODY) - 1))
        self.assertFalse(L.flow_end([("int", "0x21")], 0))

    def test_a_dead_tail_on_one_side_pairs(self) -> None:
        a = {0x100: self.info(self.BODY)}
        b = {0x200: self.info(self.BODY + [("pop", "bp"), ("retf", "")])}
        self.assertEqual(list(L.tail_pairs(a, b, set(), set())), [(0x100, 0x200)])
        self.assertEqual(list(L.tail_pairs(b, a, set(), set())), [(0x200, 0x100)])

    def test_a_live_tail_does_not_pair(self) -> None:
        body = self.BODY[:-2] + [("inc", "si")]
        a = {0x100: self.info(body)}
        b = {0x200: self.info(body + [("pop", "bp"), ("retf", "")])}
        self.assertEqual(L.tail_pairs(a, b, set(), set()), {})

    def test_a_function_cut_before_its_retf_pairs(self) -> None:
        body = self.BODY[:-2] + [("pop", "si"), ("pop", "bp")]
        a = {0x100: self.info(body)}
        b = {0x200: self.info(body + [("retf", "")])}
        found = L.tail_pairs(a, b, set(), set())
        self.assertEqual(list(found), [(0x100, 0x200)])
        self.assertIn("before its last retf", found[(0x100, 0x200)])

    def test_two_candidates_do_not_pair(self) -> None:
        a = {0x100: self.info(self.BODY)}
        b = {0x200: self.info(self.BODY + [("retf", "")]), 0x300: self.info(self.BODY + [("pop", "bp"), ("retf", "")])}
        self.assertEqual(L.tail_pairs(a, b, set(), set()), {})


class PairsTests(unittest.TestCase):
    def test_a_join_that_puts_two_routines_of_one_exe_together_clashes(self) -> None:
        P = L.Pairs()
        P.add("MOM.WIZARDS.01C9DE", "MOO2.ORION2.131922", "same", "accepted", "mesh MATCH", "", "rule")
        P.add("MOO1.ORION.01B25F", "MOM.WIZARDS.01CA00", "same", "accepted", "code compare", "", "rule")
        self.assertTrue(P.would_clash("MOO1.ORION.01B25F", "MOO2.ORION2.131922"))
        self.assertFalse(P.would_clash("MOM.MAGIC.01C0BA", "MOO2.ORION2.131922"))


class CheckTests(unittest.TestCase):
    def write(self, d: Path, name: str, cols, rows) -> None:
        L.write_tsv(d / name, cols, rows)

    def ledger(self, d: Path, pairs, names) -> None:
        routines = [{"routine": k, "game": k.split(".")[0], "exe": k.split(".")[1], "ref_addr": k[-6:],
                     "kind": "code", "status": "active", "remom_id": "WZD s001p01"}
                    for k in ("MOM.WIZARDS.010000", "MOM.WIZARDS.010010", "MOM.MAGIC.010000")]
        self.write(d, "routines.tsv", L.ROUTINE_COLS, routines)
        self.write(d, "releases.tsv", L.RELEASE_COLS, [])
        self.write(d, "pairs.tsv", L.PAIR_COLS, pairs)
        self.write(d, "names.tsv", L.NAME_COLS, names)

    def test_clean_ledger_passes(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            self.ledger(d, [{"a": "MOM.WIZARDS.010000", "b": "MOM.MAGIC.010000", "kind": "same", "status": "accepted",
                             "source": "code compare", "evidence": "x", "reviewer": "rule", "date": "2026-12-15"}],
                        [{"routine": "MOM.WIZARDS.010000", "name": "Foo", "tier": "3", "source": "SimTex_Styles",
                          "reason": "why", "date": "2026-12-15"}])
            self.assertEqual(C.main(["--ledger", t]), 0)

    def test_same_name_twice_in_one_exe_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            names = [{"routine": k, "name": "Foo", "tier": "3", "source": "SimTex_Styles", "reason": "why",
                      "date": "2026-12-15"} for k in ("MOM.WIZARDS.010000", "MOM.WIZARDS.010010")]
            self.ledger(d, [], names)
            self.assertEqual(C.main(["--ledger", t]), 1)

    def test_release_only_routine_needs_its_reference_row(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            self.ledger(d, [], [])
            k = "MOM.COMBAT@IDA55_CMK.8004F474"
            rows = L.read_tsv(d / "routines.tsv") + [{"routine": k, "game": "MOM", "exe": "COMBAT",
                                                      "ref_addr": "8004F474", "kind": "port", "status": "active"}]
            self.write(d, "routines.tsv", L.ROUTINE_COLS, rows)
            self.assertEqual(C.main(["--ledger", t]), 1)
            self.write(d, "releases.tsv", L.RELEASE_COLS, [{"routine": k, "release": "IDA55_CMK", "exe": "COMBAT",
                                                            "addr": "8004F474", "how": "reference", "code": "same"}])
            self.assertEqual(C.main(["--ledger", t]), 0)

    def test_port_kind_only_on_civizard_release_only_routines(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            self.ledger(d, [], [])
            rows = L.read_tsv(d / "routines.tsv")
            rows[0]["kind"] = "port"
            self.write(d, "routines.tsv", L.ROUTINE_COLS, rows)
            self.assertEqual(C.main(["--ledger", t]), 1)

    def test_one_name_twice_in_one_release_idb_is_a_warning_except_the_demos_magic_copy(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            names = [{"routine": k, "name": "Foo", "tier": "3", "source": "SimTex_Styles", "reason": "why",
                      "date": "2026-12-15"} for k in ("MOM.WIZARDS.010000", "MOM.MAGIC.010000")]
            self.ledger(d, [], names)
            for rel, want in (("IDA55_MOMDEM", 0), ("IDA55_MOM100", 1)):
                self.write(d, "releases.tsv", L.RELEASE_COLS, [
                    {"routine": k, "release": rel, "exe": "MAGIC", "addr": a, "how": "x", "code": "same"}
                    for k, a in (("MOM.WIZARDS.010000", "014322"), ("MOM.MAGIC.010000", "073C6C"))])
                with unittest.mock.patch("builtins.print") as out:
                    self.assertEqual(C.main(["--ledger", t]), 0)
                said = " ".join(str(c.args[0]) for c in out.call_args_list if c.args)
                self.assertEqual("one name on 2 routines of" in said, bool(want), rel)

    def test_tier_3_without_reason_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            self.ledger(d, [], [{"routine": "MOM.WIZARDS.010000", "name": "Foo", "tier": "3",
                                 "source": "SimTex_Styles", "reason": "", "date": "2026-12-15"}])
            self.assertEqual(C.main(["--ledger", t]), 1)


class SymbolStartTests(unittest.TestCase):
    def test_symbols_with_no_ida_start(self) -> None:
        # IDA: 0x100-0x110 (has a symbol), 0x111-0x200 (none: started one byte late), 0x211-0x220 (has a symbol)
        starts = [0x100, 0x111, 0x211]
        ends = {0x100: 0x110, 0x111: 0x200, 0x211: 0x220}
        symbols = {0x100: "A_", 0x110: "B_", 0x210: "C_", 0x211: "D_", 0x105: "E_", 0x208: "_data"}
        self.assertEqual(L.symbol_start_plan(starts, ends, symbols),
                         [("inside", 0x105, 0x100), ("extend", 0x110, 0x111), ("new", 0x210, 0x211)])


class Moo2LibraryTests(unittest.TestCase):
    @staticmethod
    def rows(*mods):
        return [{"game": "MOO2", "ref_addr": f"{0x10000 + 16 * i:06X}", "moo2_module": m, "kind": "code", "note": ""}
                for i, m in enumerate(mods)]

    def test_modules_are_classed(self) -> None:
        self.assertEqual(L.moo2_library("strncpy"), "Watcom")
        self.assertEqual(L.moo2_library("unsmack.ASM"), "RAD Smacker")
        self.assertEqual(L.moo2_library("C:\\GCL520\\C_ALL\\MODEM.C"), "Greenleaf CommLib")
        self.assertEqual(L.moo2_library("D:\\MOX\\OTHERS\\AILEADER.C"), "")

    def test_unsymbolled_routine_between_library_modules_is_library(self) -> None:
        rs = self.rows("find386", "", "strncpy", "", "D:\\MOX\\BILL.C", "unsmack.ASM", "", "unsmack.ASM")
        L.moo2_library_kinds(rs)
        self.assertEqual([r["kind"] for r in rs],
                         ["library", "library", "library", "code", "code", "library", "library", "library"])
        self.assertEqual(rs[1]["note"], "between find386 and strncpy, no symbol")
        self.assertEqual(rs[6]["note"], "in unsmack.ASM, no symbol")
        self.assertEqual(rs[5]["note"], "RAD Smacker")


class RenderNameTests(unittest.TestCase):
    def test_library_static_two_modules_define_takes_the_module(self) -> None:
        names = [{"routine": "MOO1.ORION.011327", "name": "FreeLastBlock", "tier": "1", "source": "CM.LIB FARHEAP"},
                 {"routine": "MOO1.ORION.011957", "name": "FreeLastBlock", "tier": "1", "source": "CM.LIB NEARHEAP"},
                 {"routine": "MOO1.ORION.010163", "name": "_cleanup", "tier": "1", "source": "C0M.OBJ c0.ASM"}]
        src = L.library_static_sources(names)
        self.assertEqual(L.render_name(names[0], {}, L.Counter(), src), "FreeLastBlock__FARHEAP")
        self.assertEqual(L.render_name(names[1], {}, L.Counter(), src), "FreeLastBlock__NEARHEAP")
        self.assertEqual(L.render_name(names[2], {}, L.Counter(), src), "_cleanup")


class DriftTests(unittest.TestCase):
    def ctx(self, pairs, names) -> "D.Ctx":
        routines = [{"routine": k, "game": "MOM", "exe": k.split(".")[1], "ref_addr": k[-6:], "kind": "code",
                     "status": "active", "remom_id": rid, "moo2_module": ""}
                    for k, rid in (("MOM.WIZARDS.010000", "WZD s001p01"), ("MOM.MAGIC.010000", "MGC s001p01"),
                                   ("MOM.MAGIC.010010", "MGC s001p02"))]
        names = [{"routine": k, "name": n, "tier": "3"} for k, n in names]
        pairs = [{"a": a, "b": b, "kind": "same", "status": "accepted"} for a, b in pairs]
        return D.Ctx(routines, pairs, names)

    def test_remom_renders_mgc_only_for_a_magic_group_named_like_a_wizards_group(self) -> None:
        c = self.ctx([], [("MOM.WIZARDS.010000", "Foo"), ("MOM.MAGIC.010000", "Foo"), ("MOM.MAGIC.010010", "Bar")])
        self.assertEqual(c.remom_rendered("MOM.MAGIC.010000")[0], "Foo_MGC")
        self.assertEqual(c.remom_rendered("MOM.MAGIC.010010")[0], "Bar")
        self.assertEqual(c.rendered("MOM.MAGIC.010000")[0], "Foo")

    def test_one_group_across_both_exes_keeps_the_plain_name(self) -> None:
        c = self.ctx([("MOM.WIZARDS.010000", "MOM.MAGIC.010000")], [("MOM.WIZARDS.010000", "Foo")])
        c._remom_defs = {"WZD s001p01": ("a.c", "1"), "MGC s001p01": ("a.c", "1")}     # one definition, both tags
        self.assertEqual(c.remom_rendered("MOM.MAGIC.010000")[0], "Foo")

    def test_one_group_remom_defines_twice_takes_mgc_on_magic(self) -> None:
        c = self.ctx([("MOM.WIZARDS.010000", "MOM.MAGIC.010000")], [("MOM.WIZARDS.010000", "Foo")])
        c._remom_defs = {"WZD s001p01": ("a.c", "1"), "MGC s001p01": ("b.c", "9")}
        self.assertEqual(c.remom_rendered("MOM.WIZARDS.010000")[0], "Foo")
        self.assertEqual(c.remom_rendered("MOM.MAGIC.010000")[0], "Foo_MGC")

    def test_remom_main_is_mom_main_in_both(self) -> None:
        c = self.ctx([], [("MOM.WIZARDS.010000", "main"), ("MOM.MAGIC.010000", "main")])
        self.assertEqual(c.remom_rendered("MOM.WIZARDS.010000")[0], "MOM_main")
        self.assertEqual(c.remom_rendered("MOM.MAGIC.010000")[0], "MOM_main")
        self.assertEqual(c.rendered("MOM.MAGIC.010000")[0], "main")

    def test_compare_findings(self) -> None:
        c = self.ctx([], [("MOM.WIZARDS.010000", "abort")])
        self.assertIsNone(D.compare(c, ["MOM.WIZARDS.010000"], "abort", ""))
        r = D.compare(c, ["MOM.WIZARDS.010000"], "_abort", "")
        self.assertEqual((r["finding"], r["detail"]), ("drift", "the public symbol of the C name"))
        self.assertEqual(D.compare(c, ["MOM.MAGIC.010000"], "sub_1234", "")["finding"], "noname")
        self.assertEqual(D.compare(c, ["MOM.MAGIC.010000"], "Mine", "")["finding"], "local")


if __name__ == "__main__":
    unittest.main()
