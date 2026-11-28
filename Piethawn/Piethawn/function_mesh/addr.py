"""Convert each tool's way of writing an address to the mesh key, and back.

The mesh key of a binary function is "<BIN>@<file offset, 6+ hex digits>": the offset in the EXE file where its first
byte is stored. Every tool's address converts to it, so IDA, Ghidra, a linker map and debug symbols can be compared
directly.

  IdaMz        IDA 5.5 on an MZ+VROOMM EXE. "SSSS:OOOO"; resident segments are load-relative + 0x1000; overlay code
               is in segments ovrNNN, paired by number with the stub segment stubNNN.
  TlinkMap     a Borland TLINK .MAP. "SSSS:OOOO" load-relative; an overlay function is listed at its stub segment
               with its offset in the overlay code (NAME_SNAPSHOT_PIPELINE.md, checked on WZD ovr076).
  GhidraFlat   Ghidra on a vroomm.py-flattened EXE. "ssss:oooo" = 0x1000 + flat paragraph; overlays sit after the
               resident image where <PROG>_FLAT_map.json says (ovl_seg).
  LeLinear     IDA or Ghidra on an LE EXE: the linear address, written "0x..." or as 8 hex digits.
  WatcomDebug  the MoO2 debug-symbol listing: "NN:VVVVVVVV", object number and linear address.

Resident MZ addresses alias (1000:0010 == 1001:0000), so comparisons go through norm(), which every converter
defines as the location itself. Powered by Claude."""

from __future__ import annotations

import re
from typing import Dict, Iterable, List, Optional, Tuple

from function_mesh.exe_layout import LeLayout, MzOverlayLayout

IDA_BASE = 0x1000
SEG_OFF = re.compile(r"^\s*([0-9A-Fa-f]{1,4}):([0-9A-Fa-f]{1,8})\s*$")


def key(binary: str, file_offset: int) -> str:
    """The mesh key "<BIN>@<file offset>". Powered by Claude."""
    return f"{binary}@{file_offset:06X}"


def parse_key(text: str) -> Tuple[str, int]:
    """(binary, file_offset) from a mesh key. Powered by Claude."""
    binary, _, off = text.partition("@")
    if not binary or not off:
        raise ValueError(f"not a mesh key: {text!r}")
    return binary, int(off, 16)


def seg_off(text: str) -> Tuple[int, int]:
    """(segment, offset) from "SSSS:OOOO"; IDA writes linear addresses as "0:000FAF09". Powered by Claude."""
    m = SEG_OFF.match(text)
    if not m:
        raise ValueError(f"not a seg:off address: {text!r}")
    return int(m.group(1), 16), int(m.group(2), 16)


class Converter:
    """Base: to_loc / from_loc are per tool; to_file / from_file go through the layout. Powered by Claude."""

    def __init__(self, layout):
        """Keep the EXE layout the locations refer to. Powered by Claude."""
        self.layout = layout

    def to_loc(self, text: str) -> Tuple:
        """The layout location an address names. Powered by Claude."""
        raise NotImplementedError

    def from_loc(self, loc: Tuple) -> str:
        """The address this tool would write for a location. Powered by Claude."""
        raise NotImplementedError

    def to_file(self, text: str) -> int:
        """File offset of an address. Powered by Claude."""
        return self.layout.to_file(self.to_loc(text))

    def from_file(self, offset: int) -> str:
        """This tool's address for a file offset. Powered by Claude."""
        return self.from_loc(self.layout.from_file(offset))

    def norm(self, text: str) -> Tuple:
        """Alias-free form of an address, for round-trip comparison. Powered by Claude."""
        return self.to_loc(text)


class IdaMz(Converter):
    """IDA 5.5 addresses on an MZ+VROOMM EXE; needs the IDA segment list (dump "segments"). Powered by Claude."""

    def __init__(self, layout: MzOverlayLayout, segments: Iterable[Dict]):
        """Index IDA's segments; pair each ovrNNN with the overlay whose stub is stubNNN. Powered by Claude."""
        super().__init__(layout)
        self.segments = []                       # (start_linear, end_linear, selector, name)
        stubs: Dict[str, int] = {}
        for s in segments:
            sel, off = seg_off(s["start"])
            start = sel * 16 + off
            esel, eoff = seg_off(s["end"])
            self.segments.append((start, esel * 16 + eoff, sel, s["name"]))
            if s["name"].startswith("stub"):
                stubs[s["name"][4:]] = start // 16 - IDA_BASE
        self.segments.sort()
        self.ovr_stub: Dict[str, int] = {}       # ovr segment name -> stub segment (load-relative)
        self.stub_ovr: Dict[int, Tuple[int, str]] = {}
        for start, _end, sel, name in self.segments:
            if name.startswith("ovr"):
                stub = stubs.get(name[3:])
                if stub is None or stub not in layout.overlays:
                    raise ValueError(f"IDA segment {name} has no matching stub{name[3:]} overlay")
                self.ovr_stub[name] = stub
                self.stub_ovr[stub] = (sel, name)

    def segment_at(self, linear: int) -> Optional[Tuple[int, int, int, str]]:
        """The IDA segment containing a linear address. Powered by Claude."""
        for seg in self.segments:
            if seg[0] <= linear < seg[1]:
                return seg
        return None

    def to_loc(self, text: str) -> Tuple:
        """Overlay segments by name; everything else is resident at linear - 0x10000. Powered by Claude."""
        sel, off = seg_off(text)
        linear = sel * 16 + off
        seg = self.segment_at(linear)
        if seg and seg[3] in self.ovr_stub:
            return ("ovl", self.ovr_stub[seg[3]], linear - seg[2] * 16)
        return ("res", linear - IDA_BASE * 16)

    def from_loc(self, loc: Tuple) -> str:
        """Written against the containing segment's selector, as IDA does. Powered by Claude."""
        if loc[0] == "ovl":
            sel, _name = self.stub_ovr[loc[1]]
            return f"{sel:04X}:{loc[2]:04X}"
        linear = loc[1] + IDA_BASE * 16
        seg = self.segment_at(linear)
        sel = seg[2] if seg else linear // 16
        return f"{sel:04X}:{linear - sel * 16:04X}"


NAMED = re.compile(r"^\s*([A-Za-z_$?@][\w$?@]*):([0-9A-Fa-f]{1,8})\s*$")
NUMBERED = re.compile(r"^(seg|stub|ovr)(\d{3})$")


def is_named(text: str) -> bool:
    """True for IDA's "name:offset" form (segment names shown instead of selectors). Powered by Claude."""
    return NAMED.match(text) is not None and not SEG_OFF.match(text)


class IdaMzNamed(Converter):
    """IDA 5.5 on an MZ+VROOMM EXE with segment names displayed ("seg002:000A", "ovr050:0000", "_AIL_:000A").

    IDA's Borland loader names segments by their index in Borland's segment table inside the EXE: segNNN / stubNNN are
    resident at table[NNN]'s paragraph, ovrNNN is the overlay whose stub is table[NNN] (checked on WZD: seg001 =
    entry 1 at 03EC, stub050 = entry 50 at 23DC). A renamed segment (_AIL_, SOUND, dseg) takes the unclaimed table
    entries, in order, between the numbered segments around it. Needs no load base: offsets are within the segment.
    Powered by Claude."""

    def __init__(self, layout: MzOverlayLayout, segments: Iterable[Dict], segtable: Iterable[Dict]):
        """Resolve every IDA segment name to a table entry. IDA's number equals the table index only while IDA's own
        count agrees (on ORION, up to seg040; seg047 after dseg is IDA's count), so a numbered resident segment keeps
        its entry only when the entry's address fits between its neighbours; the rest, like renamed segments, take
        free entries in address order. One that cannot be placed stays unresolved (an error only if an address
        uses it). Powered by Claude."""
        super().__init__(layout)
        table = {e["index"]: e for e in segtable if "VIRTUAL" not in e["flag_names"]}
        segs = [(s["name"], NAMED.match(s["start"])) for s in segments]
        self.base: Dict[str, int] = {}           # resident segment name -> paragraph (load-relative)
        self.ovr_stub: Dict[str, int] = {}
        self.order: List[Tuple[int, str]] = []   # (start image offset, name) of resident segments
        self.unresolved: List[str] = []
        guess: Dict[str, int] = {}
        for name, m in segs:
            if m is None or m.group(1) != name:
                raise ValueError(f"IDA segment {name} start is not in name:offset form")
            num = NUMBERED.match(name)
            if num and num.group(1) == "ovr":
                e = table.get(int(num.group(2)))
                stub = e["segment_base_paragraph"] if e else None
                if stub not in layout.overlays:
                    raise ValueError(f"IDA segment {name}: table entry {num.group(2)} is not an overlay stub")
                self.ovr_stub[name] = stub
            elif num and num.group(1) == "stub":
                # certain like ovrNNN: the entry must be an overlay stub that the EXE has
                e = table.get(int(num.group(2)))
                stub = e["segment_base_paragraph"] if e else None
                if stub not in layout.overlays:
                    raise ValueError(f"IDA segment {name}: table entry {num.group(2)} is not an overlay stub")
                self.base[name] = stub
            elif num and int(num.group(2)) in table:
                guess[name] = int(num.group(2))
        names = [n for n, _ in segs if n not in self.ovr_stub]
        # keep a numbered guess only when its paragraph is in order with the other guesses around it
        for pos, name in enumerate(names):
            if name not in guess:
                continue
            b = table[guess[name]]["segment_base_paragraph"]
            before = [table[guess[n]]["segment_base_paragraph"] for n in names[:pos] if n in guess]
            after = [table[guess[n]]["segment_base_paragraph"] for n in names[pos + 1:] if n in guess]
            if sum(x > b for x in before) + sum(x < b for x in after) == 0:
                self.base[name] = b
        claimed = {guess[n] for n in self.base if n in guess}
        free = sorted((e["segment_base_paragraph"], i) for i, e in table.items()
                      if i not in claimed and "OVERLAY" not in e["flag_names"])
        for pos, name in enumerate(names):
            if name in self.base:
                continue
            lo = max((self.base[n] for n in names[:pos] if n in self.base), default=-1)
            hi = min((self.base[n] for n in names[pos + 1:] if n in self.base), default=1 << 20)
            cands = [(b, i) for b, i in free if lo <= b <= hi]
            if not cands:
                self.unresolved.append(name)
                continue
            free.remove(cands[0])
            self.base[name] = cands[0][0]
        for name, m in segs:
            if name in self.base:
                self.order.append((self.base[name] * 16 + int(m.group(2), 16), name))
        self.order.sort()
        self.stub_ovr = {stub: name for name, stub in self.ovr_stub.items()}

    def to_loc(self, text: str) -> Tuple:
        """name:offset to a resident or overlay location. Powered by Claude."""
        m = NAMED.match(text)
        if not m:
            raise ValueError(f"not a name:offset address: {text!r}")
        name, off = m.group(1), int(m.group(2), 16)
        if name in self.ovr_stub:
            return ("ovl", self.ovr_stub[name], off)
        if name in self.base:
            return ("res", self.base[name] * 16 + off)
        raise ValueError(f"unknown IDA segment {name}")

    def from_loc(self, loc: Tuple) -> str:
        """Written against the last resident segment starting at or before it; overlays by their ovrNNN. Powered by Claude."""
        if loc[0] == "ovl":
            return f"{self.stub_ovr[loc[1]]}:{loc[2]:04X}"
        name = None
        for start, n in self.order:
            if start > loc[1]:
                break
            name = n
        if name is None:
            raise ValueError(f"image offset {loc[1]:#x} is before every IDA segment")
        return f"{name}:{loc[1] - self.base[name] * 16:04X}"


class IdaLe(Converter):
    """IDA 5.5 on an LE program: "cseg01:00010000", where the offset is the linear address (flat selectors).
    Powered by Claude."""

    def __init__(self, layout: LeLayout, segments: Iterable[Dict]):
        """Pair each IDA segment with the LE object it starts in. Powered by Claude."""
        super().__init__(layout)
        self.name_of: Dict[int, str] = {}
        for s in segments:
            m = NAMED.match(s["start"])
            if m:
                self.name_of[layout.object_of(int(m.group(2), 16)).n] = s["name"]

    def to_loc(self, text: str) -> Tuple:
        """The linear address after the colon. Powered by Claude."""
        m = NAMED.match(text) or SEG_OFF.match(text)
        if not m:
            raise ValueError(f"not an IDA LE address: {text!r}")
        return ("le", int(m.group(2), 16))

    def from_loc(self, loc: Tuple) -> str:
        """Segment name of the object, then eight hex digits. Powered by Claude."""
        return f"{self.name_of[self.layout.object_of(loc[1]).n]}:{loc[1]:08X}"


class TlinkMap(Converter):
    """Borland TLINK .MAP publics: load-relative seg:off; overlays at their stub segment. Powered by Claude."""

    def to_loc(self, text: str) -> Tuple:
        """A stub segment means the overlay; anything else is resident. Powered by Claude."""
        sel, off = seg_off(text)
        if sel in self.layout.overlays:
            return ("ovl", sel, off)
        return ("res", sel * 16 + off)

    def from_loc(self, loc: Tuple) -> str:
        """Resident written with a paragraph-normalized segment (the MAP's own segment is not recoverable). Powered by Claude."""
        if loc[0] == "ovl":
            return f"{loc[1]:04X}:{loc[2]:04X}"
        return f"{loc[1] // 16:04X}:{loc[1] % 16:04X}"


class GhidraFlat(Converter):
    """Ghidra addresses on the vroomm.py-flattened EXE, using its <PROG>_FLAT_map.json. Powered by Claude."""

    def __init__(self, layout: MzOverlayLayout, flat_map: Dict):
        """Check the flat map against the EXE's own overlays, then index it. Powered by Claude."""
        super().__init__(layout)
        self.resident_paras = flat_map["resident_paras"]
        if self.resident_paras * 16 != layout.image_size:
            raise ValueError("flat map resident size does not match the EXE")
        self.flat = []                           # (flat_seg, stub_seg, code_size)
        for o in flat_map["overlays"]:
            ov = layout.overlays.get(o["stub_seg"])
            if ov is None or (ov.ovl_ofs, ov.code_size) != (o["ovl_ofs"], o["code_size"]):
                raise ValueError(f"flat map overlay at stub {o['stub_seg']:04X} does not match the EXE")
            self.flat.append((o["ovl_seg"], o["stub_seg"], o["code_size"]))
        self.flat.sort()
        self.by_stub = {stub: fseg for fseg, stub, _size in self.flat}

    def to_loc(self, text: str) -> Tuple:
        """Below the resident size: resident; above: the overlay laid out there. Powered by Claude."""
        sel, off = seg_off(text)
        linear = (sel - IDA_BASE) * 16 + off
        if linear < self.resident_paras * 16:
            return ("res", linear)
        for fseg, stub, size in self.flat:
            if fseg * 16 <= linear < fseg * 16 + size:
                return ("ovl", stub, linear - fseg * 16)
        raise ValueError(f"Ghidra address {text} is in no resident or overlay range")

    def from_loc(self, loc: Tuple) -> str:
        """Lower-case like Ghidra; resident written with a paragraph-normalized segment. Powered by Claude."""
        if loc[0] == "ovl":
            return f"{self.by_stub[loc[1]] + IDA_BASE:04x}:{loc[2]:04x}"
        return f"{loc[1] // 16 + IDA_BASE:04x}:{loc[1] % 16:04x}"


class LeLinear(Converter):
    """Linear addresses in an LE EXE ("0x00010018", "00010018"). Powered by Claude."""

    def to_loc(self, text: str) -> Tuple:
        """The linear address itself. Powered by Claude."""
        t = text.strip()
        return ("le", int(t, 16))

    def from_loc(self, loc: Tuple) -> str:
        """Eight hex digits. Powered by Claude."""
        return f"{loc[1]:08X}"


class WatcomDebug(Converter):
    """MoO2 debug-symbol addresses "NN:VVVVVVVV": object number and linear address (not an offset). Powered by Claude."""

    def __init__(self, layout: LeLayout):
        """Keep the LE layout. Powered by Claude."""
        super().__init__(layout)

    def to_loc(self, text: str) -> Tuple:
        """The linear address, after checking it lies in the named object. Powered by Claude."""
        obj, va = seg_off(text)
        found = self.layout.object_of(va)
        if found.n != obj:
            raise ValueError(f"{text}: address is in object {found.n}, not {obj}")
        return ("le", va)

    def from_loc(self, loc: Tuple) -> str:
        """Object number from the layout. Powered by Claude."""
        return f"{self.layout.object_of(loc[1]).n:02X}:{loc[1]:08X}"
