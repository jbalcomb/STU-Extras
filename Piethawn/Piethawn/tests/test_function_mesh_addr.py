"""Tests for the function-mesh EXE layouts and address converters (FUNCTION_MESH_PLAN.md P0). Powered by Claude."""

from __future__ import annotations

import json
import struct
import unittest
from pathlib import Path

from function_mesh import addr
from function_mesh.exe_layout import LeLayout, MzOverlayLayout, load_layout

ROOT = Path(__file__).resolve().parent.parent


def make_mz() -> bytes:
    """A tiny MZ+FBOV EXE: 32-byte header, 0x100-byte image with one overlay stub at paragraph 8, 0x40 bytes of
    overlay data whose code (0x20 bytes, entries at 0 and 0x10) starts at 0x10. Powered by Claude."""
    hdr = bytearray(32)
    total = 32 + 0x100
    struct.pack_into("<2s4H", hdr, 0, b"MZ", total % 512, (total + 511) // 512, 0, 2)
    image = bytearray(range(256))
    stub = bytearray(0x20)
    stub[0:2] = b"\xCD\x3F"
    struct.pack_into("<IHHH", stub, 4, 0x10, 0x20, 2, 2)
    stub += b"\xCD\x3F\x00\x00\x00" + b"\xCD\x3F\x10\x00\x00"
    image[0x80:0x80 + len(stub)] = stub
    fbov = b"FBOV" + struct.pack("<III", 0x40, 0x80, 0)
    ovl = bytes([0xEE] * 0x10) + bytes([0x55, 0x8B, 0xEC] + [0x90] * 0x1D) + b"\x01\x00" + bytes(0x0E)
    return bytes(hdr) + bytes(image) + fbov + ovl


def make_le() -> bytes:
    """A tiny LE EXE: MZ stub at 0 pointing at 'LE' at 0x40; one object at 0x10000 of 0x180 bytes in two pages of
    0x100 (last page 0x80 bytes); data pages at file 0x200. Powered by Claude."""
    d = bytearray(0x200 + 0x180)
    d[0:2] = b"MZ"
    struct.pack_into("<I", d, 0x3C, 0x40)
    le = 0x40
    d[le:le + 2] = b"LE"
    struct.pack_into("<I", d, le + 0x14, 2)          # num_pages
    struct.pack_into("<I", d, le + 0x28, 0x100)      # page_size
    struct.pack_into("<I", d, le + 0x2C, 0x80)       # last_page_bytes
    struct.pack_into("<I", d, le + 0x40, 0xB0)       # object table
    struct.pack_into("<I", d, le + 0x44, 1)          # num_objects
    struct.pack_into("<I", d, le + 0x48, 0xC8)       # page map
    struct.pack_into("<I", d, le + 0x80, 0x200)      # data pages
    struct.pack_into("<6I", d, le + 0xB0, 0x180, 0x10000, 0x2005, 1, 2, 0)
    d[le + 0xC8:le + 0xCC] = bytes([0, 0, 1, 0])
    d[le + 0xCC:le + 0xD0] = bytes([0, 0, 2, 0])
    return bytes(d)


IDA_SEGMENTS = [
    {"name": "seg000", "start": "1000:0000", "end": "1008:0000"},
    {"name": "stub001", "start": "1008:0000", "end": "100A:0000"},
    {"name": "ovr001", "start": "1100:0000", "end": "1102:0000"},
]
FLAT_MAP = {"resident_paras": 0x10, "overlays": [{"stub_seg": 8, "ovl_seg": 0x10, "ovl_ofs": 0x10, "code_size": 0x20}]}


class MzLayoutTest(unittest.TestCase):
    """MZ+VROOMM layout parsing and file offsets. Powered by Claude."""

    def setUp(self):
        """Parse the synthetic EXE. Powered by Claude."""
        self.data = make_mz()
        self.lay = MzOverlayLayout(self.data)

    def test_finds_the_overlay(self):
        """One overlay at stub paragraph 8, code at 0x10, two entries. Powered by Claude."""
        self.assertEqual(list(self.lay.overlays), [8])
        ov = self.lay.overlays[8]
        self.assertEqual((ov.ovl_ofs, ov.code_size, ov.entries), (0x10, 0x20, [0, 0x10]))

    def test_patched_entry(self):
        """A stub with one entry a patch redirected (no longer CD 3F) is still the overlay; the entry is None.
        Powered by Claude."""
        data = bytearray(self.data)
        e = 32 + 0x80 + 0x20 + 5
        data[e:e + 5] = b"\xEA\x00\x00\x00\x20"
        ov = MzOverlayLayout(bytes(data)).overlays[8]
        self.assertEqual(ov.entries, [0, None])

    def test_round_trips(self):
        """Resident and overlay locations map to file offsets and back. Powered by Claude."""
        self.assertEqual(self.lay.to_file(("res", 0x10)), 32 + 0x10)
        ovl_code = 32 + 0x100 + 16 + 0x10
        self.assertEqual(self.lay.to_file(("ovl", 8, 0)), ovl_code)
        self.assertEqual(self.data[ovl_code:ovl_code + 3], b"\x55\x8B\xEC")
        for loc in (("res", 0), ("res", 0xFF), ("ovl", 8, 0x1F)):
            self.assertEqual(self.lay.from_file(self.lay.to_file(loc)), loc)

    def test_rejects_non_code(self):
        """The header, the FBOV header, overlay padding and relocation lists are not locations. Powered by Claude."""
        for off in (0, 32 + 0x100, 32 + 0x100 + 16, 32 + 0x100 + 16 + 0x30):
            with self.assertRaises(ValueError):
                self.lay.from_file(off)
        with self.assertRaises(ValueError):
            self.lay.to_file(("ovl", 8, 0x20))
        with self.assertRaises(ValueError):
            self.lay.to_file(("ovl", 9, 0))

    def test_load_layout_picks_format(self):
        """load_layout tells MZ+FBOV from LE. Powered by Claude."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            for data, kind in ((make_mz(), "mz-fbov"), (make_le(), "le")):
                p = Path(tmp) / f"{kind}.exe"
                p.write_bytes(data)
                self.assertEqual(load_layout(p).kind, kind)


class ConverterTest(unittest.TestCase):
    """Per-tool address forms against the synthetic MZ. Powered by Claude."""

    def setUp(self):
        """Parse the synthetic EXE. Powered by Claude."""
        self.lay = MzOverlayLayout(make_mz())
        self.ovl_code = 32 + 0x100 + 16 + 0x10

    def test_ida(self):
        """IDA: resident at linear - 0x10000 (aliases agree); ovrNNN pairs with stubNNN. Powered by Claude."""
        c = addr.IdaMz(self.lay, IDA_SEGMENTS)
        self.assertEqual(c.to_file("1000:0010"), 32 + 0x10)
        self.assertEqual(c.to_file("1001:0000"), 32 + 0x10)
        self.assertEqual(c.to_file("1100:0004"), self.ovl_code + 4)
        self.assertEqual(c.from_file(self.ovl_code + 4), "1100:0004")
        self.assertEqual(c.from_file(32 + 0x10), "1000:0010")

    def test_ida_ovr_without_stub(self):
        """An ovrNNN with no stubNNN is refused, not guessed. Powered by Claude."""
        with self.assertRaises(ValueError):
            addr.IdaMz(self.lay, [IDA_SEGMENTS[0], IDA_SEGMENTS[2]])

    def test_tlink(self):
        """TLINK: a stub segment means the overlay code; others are resident. Powered by Claude."""
        c = addr.TlinkMap(self.lay)
        self.assertEqual(c.to_file("0008:0004"), self.ovl_code + 4)
        self.assertEqual(c.to_file("0001:0002"), 32 + 0x12)
        self.assertEqual(c.norm(c.from_file(32 + 0x12)), c.norm("0001:0002"))

    def test_ghidra(self):
        """Ghidra flat: 0x1000 + flat paragraph; overlays where the flat map put them. Powered by Claude."""
        c = addr.GhidraFlat(self.lay, FLAT_MAP)
        self.assertEqual(c.to_file("1010:0004"), self.ovl_code + 4)
        self.assertEqual(c.from_file(self.ovl_code + 4), "1010:0004")
        self.assertEqual(c.to_file("1000:0010"), 32 + 0x10)
        with self.assertRaises(ValueError):
            c.to_file("1013:0000")

    def test_ghidra_flat_map_must_match_exe(self):
        """A flat map from a different EXE is refused. Powered by Claude."""
        bad = json.loads(json.dumps(FLAT_MAP))
        bad["overlays"][0]["ovl_ofs"] = 0x14
        with self.assertRaises(ValueError):
            addr.GhidraFlat(self.lay, bad)

    def test_key(self):
        """Mesh keys format and parse. Powered by Claude."""
        self.assertEqual(addr.key("WZD", 0x267E0), "WZD@0267E0")
        self.assertEqual(addr.parse_key("WZD@0267E0"), ("WZD", 0x267E0))
        with self.assertRaises(ValueError):
            addr.parse_key("WZD0267E0")


SEGTABLE = [
    {"index": 0, "segment_base_paragraph": 0x0, "flag_names": ["CODE"]},
    {"index": 1, "segment_base_paragraph": 0x8, "flag_names": ["CODE", "OVERLAY"]},
    {"index": 2, "segment_base_paragraph": 0xC, "flag_names": ["DATA"]},
    {"index": 3, "segment_base_paragraph": 0xC, "flag_names": ["VIRTUAL"]},
]
NAMED_SEGMENTS = [
    {"name": "seg000", "start": "seg000:0000"},
    {"name": "stub001", "start": "stub001:0000"},
    {"name": "dseg", "start": "dseg:0000"},
    {"name": "seg003", "start": "seg003:0000"},     # IDA's count, not table entry 3 (virtual): unresolved
    {"name": "ovr001", "start": "ovr001:0000"},
]


class IdaNamedTest(unittest.TestCase):
    """IDA with segment names shown, resolved through Borland's segment table. Powered by Claude."""

    def setUp(self):
        """Parse the synthetic EXE and build the converter. Powered by Claude."""
        self.lay = MzOverlayLayout(make_mz())
        self.c = addr.IdaMzNamed(self.lay, NAMED_SEGMENTS, SEGTABLE)
        self.ovl_code = 32 + 0x100 + 16 + 0x10

    def test_names(self):
        """segNNN / stubNNN / ovrNNN by table index; a renamed segment by the free entry in its window. Powered by Claude."""
        self.assertEqual(self.c.to_file("seg000:0010"), 32 + 0x10)
        self.assertEqual(self.c.to_file("stub001:0020"), 32 + 0x80 + 0x20)
        self.assertEqual(self.c.to_file("dseg:0002"), 32 + 0xC0 + 2)
        self.assertEqual(self.c.to_file("ovr001:0004"), self.ovl_code + 4)

    def test_round_trip(self):
        """from_file writes the segment that starts at or before the address. Powered by Claude."""
        for text in ("seg000:0010", "stub001:0025", "dseg:0002", "ovr001:001F"):
            self.assertEqual(self.c.from_file(self.c.to_file(text)), text)

    def test_unplaceable(self):
        """A numbered segment whose entry is virtual and has no free entry left stays unresolved. Powered by Claude."""
        self.assertEqual(self.c.unresolved, ["seg003"])
        with self.assertRaises(ValueError):
            self.c.to_file("seg003:0000")

    def test_is_named(self):
        """Named vs selector forms. Powered by Claude."""
        self.assertTrue(addr.is_named("seg002:000A"))
        self.assertFalse(addr.is_named("1484:0006"))


class LeTest(unittest.TestCase):
    """LE layout and the MoO2 address forms. Powered by Claude."""

    def setUp(self):
        """Parse the synthetic LE. Powered by Claude."""
        self.lay = LeLayout(make_le())

    def test_pages(self):
        """Linear addresses map through the page map, both ways. Powered by Claude."""
        self.assertEqual(self.lay.to_file(("le", 0x10000)), 0x200)
        self.assertEqual(self.lay.to_file(("le", 0x10105)), 0x305)
        self.assertEqual(self.lay.from_file(0x305), ("le", 0x10105))

    def test_outside(self):
        """Addresses past the object or the stored bytes are refused. Powered by Claude."""
        for va in (0xFFFF, 0x10180):
            with self.assertRaises(ValueError):
                self.lay.to_file(("le", va))

    def test_watcom_debug(self):
        """"NN:VVVVVVVV" is object + linear address; the wrong object number is refused. Powered by Claude."""
        c = addr.WatcomDebug(self.lay)
        self.assertEqual(c.to_file("01:00010005"), 0x205)
        self.assertEqual(c.from_file(0x205), "01:00010005")
        with self.assertRaises(ValueError):
            c.to_file("02:00010005")
        self.assertEqual(addr.LeLinear(self.lay).from_file(0x205), "00010005")

    def test_ida_le(self):
        """IDA on LE: the offset after the segment name is the linear address. Powered by Claude."""
        c = addr.IdaLe(self.lay, [{"name": "cseg01", "start": "cseg01:00010000"}])
        self.assertEqual(c.to_file("cseg01:00010005"), 0x205)
        self.assertEqual(c.from_file(0x205), "cseg01:00010005")

    def test_reloc_slots(self):
        """MZ relocation slots: the synthetic EXE has none in its table, and its overlay's one reloc word at code
        offset 1 covers two bytes. Powered by Claude."""
        lay = MzOverlayLayout(make_mz())
        base = 32 + 0x100 + 16 + 0x10
        self.assertEqual(lay.reloc_file_offsets(), {base + 1, base + 2})


def registry_exe(code: str) -> Path:
    """The registry's EXE path for a binary. Powered by Claude."""
    reg = json.loads((ROOT / "function_mesh" / "registry.json").read_text(encoding="utf-8"))
    return Path(reg["binaries"][code]["path"])


@unittest.skipUnless(registry_exe("MGC").is_file()
                     and (ROOT / "in" / "MAGIC.idb.ida55-functions.json").is_file(), "MAGIC.EXE or its IDA dump absent")
class RealMagicTest(unittest.TestCase):
    """The P0 check on the real MAGIC.EXE: no problems. Powered by Claude."""

    def test_magic(self):
        """Every IDA, Ghidra and MAP address of MAGIC.EXE round-trips. Powered by Claude."""
        from function_mesh import p0_check
        reg = json.loads(p0_check.REGISTRY.read_text(encoding="utf-8"))
        rep = p0_check.check_binary("MGC", reg["binaries"]["MGC"])
        self.assertEqual(rep["problems"], [])
        self.assertEqual(rep["ida"]["round_trip_failures"], 0)
        self.assertEqual(rep["map"]["overlay_publics"], rep["map"]["overlay_publics_on_a_function_start"])


if __name__ == "__main__":
    unittest.main()
