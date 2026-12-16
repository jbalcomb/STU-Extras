from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from function_mesh import ledger_build as L
from function_mesh import ledger_check as C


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

    def test_tier_3_without_reason_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            self.ledger(d, [], [{"routine": "MOM.WIZARDS.010000", "name": "Foo", "tier": "3",
                                 "source": "SimTex_Styles", "reason": "", "date": "2026-12-15"}])
            self.assertEqual(C.main(["--ledger", t]), 1)


if __name__ == "__main__":
    unittest.main()
