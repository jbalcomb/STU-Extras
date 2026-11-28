"""Where a function's bytes sit in its EXE file: the tool-independent half of the function-mesh key.

Two formats:
  MZ + Borland VROOMM overlays (WIZARDS, MAGIC, ORION, STARMAP).
    file = MZ header | resident load image | "FBOV" u32 ovl_size u32 stub_ofs u32 count | overlay data
    Each overlay has a paragraph-aligned stub in the resident image: +0 CD 3F, +4 u32 ovl_ofs (offset of its code in
    the overlay data), +8 u16 code_size, +A u16 reloc_size, +C u16 n_entries, +20 n_entries x (CD 3F u16 off 00).
    Format as worked out in moo1_130/tools/vroomm.py (2026-10-15); the stub check below is the same as its _stub_at.
  LE, DOS/4GW-bound (ORION2). Objects at link-time linear addresses, mapped to file pages by the page map.
    As in moo2-source/tools/le_info.py.

A location is ("res", image_offset), ("ovl", stub_segment, offset_in_overlay_code) or ("le", linear_address).
Powered by Claude."""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

INT3F = b"\xCD\x3F"


@dataclass
class Overlay:
    """One VROOMM overlay: its stub segment (load-relative paragraph) and where its code is. Powered by Claude."""
    stub_seg: int
    ovl_ofs: int
    code_size: int
    reloc_size: int
    entries: List[Optional[int]] = field(default_factory=list)


class MzOverlayLayout:
    """File layout of a Borland MZ EXE with VROOMM overlays. Powered by Claude."""

    kind = "mz-fbov"

    def __init__(self, data: bytes, path: str = ""):
        """Parse the MZ header, the FBOV header and every overlay stub. Powered by Claude."""
        if data[:2] != b"MZ":
            raise ValueError(f"{path}: not an MZ file")
        cblp, cp, _crlc, cparhdr = struct.unpack_from("<4H", data, 2)
        self.data = data
        self.path = path
        self.hdr = cparhdr * 16
        self.img_end = (cp - 1) * 512 + (cblp or 512)
        self.image_size = self.img_end - self.hdr
        fbov = data[self.img_end:self.img_end + 16]
        if fbov[:4] != b"FBOV":
            raise ValueError(f"{path}: no FBOV header at {self.img_end:#x}")
        self.ovl_size, self.stub_ofs, self.count = struct.unpack_from("<III", fbov, 4)
        self.ovl_base = self.img_end + 16
        if self.ovl_base + self.ovl_size > len(data):
            raise ValueError(f"{path}: overlay data runs past the end of the file")
        self.overlays: Dict[int, Overlay] = {}
        for p in range(0, self.image_size - 0x20, 16):
            ov = self._stub_at(p)
            if ov:
                self.overlays[ov.stub_seg] = ov
        self._by_ofs = sorted(self.overlays.values(), key=lambda o: o.ovl_ofs)

    def _stub_at(self, p: int) -> Optional[Overlay]:
        """A well-formed overlay stub at image offset p, else None. Powered by Claude."""
        d, base = self.data, self.hdr + p
        if d[base:base + 2] != INT3F:
            return None
        ovl_ofs, csz, rsz, ne = struct.unpack_from("<IHHH", d, base + 4)
        if not (csz > 0 and ne > 0 and rsz % 2 == 0 and ovl_ofs + csz + rsz <= self.ovl_size):
            return None
        if p + 0x20 + 5 * ne > self.image_size:
            return None
        # an entry a patch redirected (MoM 1.50.00-1.52.03 MAGIC ovr051 entry 43) is not an INT 3F entry any more; it
        # is kept as None, and the stub still counts while most entries are well formed
        entries: List[Optional[int]] = []
        for i in range(ne):
            e = base + 0x20 + 5 * i
            if d[e:e + 2] != INT3F or d[e + 4] != 0:
                entries.append(None)
                continue
            off = struct.unpack_from("<H", d, e + 2)[0]
            if off >= csz:
                return None
            entries.append(off)
        if sum(1 for x in entries if x is None) * 2 > ne:
            return None
        return Overlay(stub_seg=p // 16, ovl_ofs=ovl_ofs, code_size=csz, reloc_size=rsz, entries=entries)

    def reloc_file_offsets(self) -> set:
        """File offsets of every byte a loader rewrites: the 2-byte segment words of the MZ relocation table and of
        each overlay's relocation list. Powered by Claude."""
        crlc, = struct.unpack_from("<H", self.data, 6)
        lfarlc, = struct.unpack_from("<H", self.data, 0x18)
        out = set()
        for i in range(crlc):
            off, seg = struct.unpack_from("<HH", self.data, lfarlc + 4 * i)
            f = self.hdr + seg * 16 + off
            out.update((f, f + 1))
        for ov in self.overlays.values():
            base = self.ovl_base + ov.ovl_ofs
            for k in range(ov.reloc_size // 2):
                r, = struct.unpack_from("<H", self.data, base + ov.code_size + 2 * k)
                out.update((base + r, base + r + 1))
        return out

    def to_file(self, loc: Tuple) -> int:
        """File offset of a ("res", image_offset) or ("ovl", stub_seg, offset) location. Powered by Claude."""
        if loc[0] == "res":
            if not 0 <= loc[1] < self.image_size:
                raise ValueError(f"image offset {loc[1]:#x} outside the resident image")
            return self.hdr + loc[1]
        if loc[0] == "ovl":
            ov = self.overlays.get(loc[1])
            if ov is None:
                raise ValueError(f"no overlay stub at segment {loc[1]:04X}")
            if not 0 <= loc[2] < ov.code_size:
                raise ValueError(f"offset {loc[2]:#x} outside overlay {loc[1]:04X} ({ov.code_size:#x} bytes)")
            return self.ovl_base + ov.ovl_ofs + loc[2]
        raise ValueError(f"not an MZ location: {loc!r}")

    def from_file(self, offset: int) -> Tuple:
        """The location holding a file offset; raises for the header, FBOV header and relocation lists. Powered by Claude."""
        if self.hdr <= offset < self.img_end:
            return ("res", offset - self.hdr)
        x = offset - self.ovl_base
        if 0 <= x < self.ovl_size:
            for ov in self._by_ofs:
                if ov.ovl_ofs <= x < ov.ovl_ofs + ov.code_size:
                    return ("ovl", ov.stub_seg, x - ov.ovl_ofs)
        raise ValueError(f"file offset {offset:#x} is not code in the load image or an overlay")


@dataclass
class LeObject:
    """One LE object: number, link-time base, size and first page. Powered by Claude."""
    n: int
    base: int
    vsize: int
    page_index: int
    num_pages: int


class LeLayout:
    """File layout of a DOS/4GW-bound LE EXE. Powered by Claude."""

    kind = "le"

    def __init__(self, data: bytes, path: str = ""):
        """Find the LE image behind the DOS/4GW loader and read its object table and page map. Powered by Claude."""
        self.data = data
        self.path = path
        self.mz, self.le = self._find_le(data, path)
        u32 = lambda o: struct.unpack_from("<I", data, self.le + o)[0]  # noqa: E731
        self.num_pages, self.page_size, self.last_page_bytes = u32(0x14), u32(0x28), u32(0x2C)
        object_table, num_objects, self.page_map, self.data_pages = u32(0x40), u32(0x44), u32(0x48), u32(0x80)
        self.objects: List[LeObject] = []
        for i in range(num_objects):
            vsize, base, _flags, pidx, npages, _ = struct.unpack_from("<6I", data, self.le + object_table + 24 * i)
            self.objects.append(LeObject(i + 1, base, vsize, pidx, npages))

    @staticmethod
    def _find_le(d: bytes, path: str) -> Tuple[int, int]:
        """(mz_offset, le_offset) of the MZ whose e_lfanew points at an 'LE' signature. Powered by Claude."""
        for m in re.finditer(rb"MZ", d):
            o = m.start()
            if o + 0x40 > len(d):
                break
            lfa = struct.unpack_from("<I", d, o + 0x3C)[0]
            if 0 < lfa < 0x100000 and d[o + lfa:o + lfa + 2] == b"LE":
                return o, o + lfa
        raise ValueError(f"{path}: no LE image")

    def _page(self, page: int) -> Tuple[int, int, int]:
        """(file offset, flags, size in file) of logical page `page` (1-based). Powered by Claude."""
        e = self.data[self.le + self.page_map + 4 * (page - 1):self.le + self.page_map + 4 * page]
        num = (e[0] << 16) | (e[1] << 8) | e[2]
        size = self.page_size if page < self.num_pages else self.last_page_bytes
        return self.mz + self.data_pages + (num - 1) * self.page_size, e[3], size

    def object_of(self, va: int) -> LeObject:
        """The object containing linear address va. Powered by Claude."""
        for o in self.objects:
            if o.base <= va < o.base + o.vsize:
                return o
        raise ValueError(f"linear address {va:#x} is in no LE object")

    def to_file(self, loc: Tuple) -> int:
        """File offset of an ("le", linear_address) location; raises if that byte is not stored in the file. Powered by Claude."""
        if loc[0] != "le":
            raise ValueError(f"not an LE location: {loc!r}")
        va = loc[1]
        o = self.object_of(va)
        k, within = divmod(va - o.base, self.page_size)
        if k >= o.num_pages:
            raise ValueError(f"linear address {va:#x} is past object {o.n}'s stored pages (zero-filled)")
        off, flags, size = self._page(o.page_index + k)
        if flags != 0 or within >= size:
            raise ValueError(f"linear address {va:#x} is on a page not stored verbatim (flags {flags})")
        return off + within

    def from_file(self, offset: int) -> Tuple:
        """The ("le", linear_address) stored at a file offset. Powered by Claude."""
        for o in self.objects:
            for k in range(o.num_pages):
                off, flags, size = self._page(o.page_index + k)
                if flags == 0 and off <= offset < off + size:
                    return ("le", o.base + k * self.page_size + offset - off)
        raise ValueError(f"file offset {offset:#x} is in no LE data page")


def load_layout(path: Path):
    """MzOverlayLayout or LeLayout for an EXE, by its format. Powered by Claude."""
    data = Path(path).read_bytes()
    if data[:2] == b"MZ":
        cblp, cp = struct.unpack_from("<2H", data, 2)
        img_end = (cp - 1) * 512 + (cblp or 512)
        if data[img_end:img_end + 4] == b"FBOV":
            return MzOverlayLayout(data, str(path))
    return LeLayout(data, str(path))
