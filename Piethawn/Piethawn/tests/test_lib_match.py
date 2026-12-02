from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from library_names import lib_match, omf_obj


def rec(t: int, body: bytes) -> bytes:
    """One OMF record (checksum 0). Powered by Claude."""
    return bytes([t]) + (len(body) + 1).to_bytes(2, "little") + body + b"\x00"


def obj(code: bytes, far_call_at: int, public: str) -> bytes:
    """A one-segment .OBJ: CODE segment _TEXT with the bytes, a far-pointer fixup after the 9A at far_call_at, and
    one public at offset 0. Powered by Claude."""
    locat = 0xC000 | (3 << 10) | (far_call_at + 1)               # FIXUP, segment-relative, location type 3 (pointer)
    return b"".join([
        rec(0x80, bytes([3]) + b"T.C"),
        rec(0x96, b"\x00" + b"\x05_TEXT" + b"\x04CODE"),
        rec(0x98, bytes([0x28]) + len(code).to_bytes(2, "little") + bytes([2, 3, 1])),
        rec(0x90, bytes([0, 1, len(public)]) + public.encode() + b"\x00\x00\x00"),
        rec(0xA0, bytes([1]) + b"\x00\x00" + code),
        rec(0x9C, locat.to_bytes(2, "big") + bytes([0x8C])),      # frame and target by thread, no displacement
        rec(0x8A, b"\x00"),
    ])


def mz(image: bytes) -> bytes:
    """A minimal MZ EXE: a 32-byte header and the load image. Powered by Claude."""
    size = 32 + len(image)
    head = b"MZ" + (size % 512).to_bytes(2, "little") + (-(-size // 512)).to_bytes(2, "little") + b"\x00\x00" + \
        (2).to_bytes(2, "little")
    return head + bytes(32 - len(head)) + image


class LibMatchTests(unittest.TestCase):
    """The library-code matcher (Part 0 without a linker map). Powered by Claude."""

    BODY = bytes(range(0x40, 0x40 + 30))                         # 30 bytes of plain code before the call

    def module(self, name="_f"):
        """Powered by Claude."""
        code = self.BODY + b"\x9A\x00\x00\x00\x00\xC3"
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "T.OBJ"
            p.write_bytes(obj(code, len(self.BODY), name))
            return omf_obj.read_modules(p)[0]

    def test_fixup_and_far_call_opcode_are_masked(self) -> None:
        """The 4 pointer bytes are fixups; the 9A before them is masked too (TLINK: 90 0E E8). Powered by Claude."""
        m = self.module()
        s = m.segments[0]
        self.assertEqual(m.publics, [("_f", 0, 0, False)])
        self.assertEqual(list(s.mask[len(self.BODY):]), [1, 1, 1, 1, 1, 0])
        self.assertEqual(sum(s.mask), 5)

    def test_found_after_tlink_rewrote_the_far_call(self) -> None:
        """Powered by Claude."""
        m = self.module()
        image = b"\xCC" * 100 + self.BODY + b"\x90\x0E\xE8\x12\x34\xC3" + b"\xCC" * 50
        placed = lib_match.match(mz(image), [m])
        self.assertEqual([(p.start, p.how) for p in placed], [(32 + 100, "unique")])
        self.assertEqual([(h.file_offset, h.name) for h in lib_match.hits(placed)], [(132, "_f")])

    def test_short_pattern_needs_a_neighbour(self) -> None:
        """A pattern below UNIQUE_MIN is placed only next to placed code; one with fixups and under ADJACENT_MIN fixed
        bytes only between placed code. Powered by Claude."""
        big = self.module("_big")
        s8 = b"\x55\x8B\xEC\x8B\x46\x06\x5D\xCB"
        small = omf_obj.ObjModule("S", "X.LIB", [omf_obj.Segment("_TEXT", "CODE", 8)], [("_s", 0, 0, False)])
        small.segments[0].data[:] = s8
        small.segments[0].mask[:] = b"\x00" * 8
        jmp = omf_obj.ObjModule("J", "X.LIB", [omf_obj.Segment("_TEXT", "CODE", 3)], [("_j", 0, 0, False)])
        jmp.segments[0].data[:] = b"\xE9\x00\x00"
        jmp.segments[0].mask[:] = b"\x00\x01\x01"
        alone = mz(b"\xCC" * 10 + s8 + b"\xCC" * 10)
        self.assertEqual(lib_match.match(alone, [small]), [])
        code = self.BODY + b"\x9A\x00\x00\x00\x00\xC3"
        # a decoy copy 40 bytes away (more than PAD) and one right after the big module: only the second touches it;
        # the one-fixed-byte jmp right before the big module is not placed
        image = s8 + b"\xCC" * 37 + b"\xE9\x12\x34" + code + s8 + b"\xCC" * 7
        got = [(p.module.name, p.start - 32, p.how) for p in lib_match.match(mz(image), [big, small, jmp])]
        self.assertEqual(got, [("T.C", 48, "unique"), ("S", 48 + len(code), "adjacent")])

    def test_twins_share_a_place(self) -> None:
        """Two modules with the same code: one is placed, the other's publics are aliases there. Powered by Claude."""
        a, b = self.module("_unlink"), self.module("_remove")
        image = self.BODY + b"\x9A\x00\x00\x00\x00\xC3"
        hs = lib_match.hits(lib_match.match(mz(image), [a, b]))
        self.assertEqual(sorted((h.file_offset, h.name) for h in hs), [(32, "_remove"), (32, "_unlink")])
        self.assertEqual(sorted(h.how for h in hs), ["twin", "unique"])

    def test_ida_bytes_add_the_load_segment_to_relocated_words(self) -> None:
        """IDA loads at paragraph 0x1000, so a relocated word shows 0x1000 more than the file. Powered by Claude."""
        import run_lib_match
        image = bytes([0x9A, 0x34, 0x12, 0x05, 0x00, 0xC3, 0x90, 0x90])
        head = bytearray(mz(image)[:32])
        head[6:8] = (1).to_bytes(2, "little")                     # one relocation
        head[0x18:0x1A] = (0x1C).to_bytes(2, "little")            # its table right after the fixed header
        head[0x1C:0x20] = (3).to_bytes(2, "little") + (0).to_bytes(2, "little")   # the segment word at image 3
        exe = bytes(head) + image
        self.assertEqual(run_lib_match.ida_bytes(exe, 32), bytes([0x9A, 0x34, 0x12, 0x05, 0x10, 0xC3, 0x90, 0x90]))


if __name__ == "__main__":
    unittest.main()
