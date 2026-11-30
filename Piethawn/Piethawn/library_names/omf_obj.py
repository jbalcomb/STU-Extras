"""Read OMF object modules with their code: each segment's bytes and a mask of the bytes the linker patches
(fixups), from a library (.LIB) or a single object file (.OBJ). Used by lib_match.py to find library code in an EXE
that has no linker map. 16-bit and 32-bit records (Borland C++, Microsoft C, Watcom). Powered by Claude."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple

from library_names.omf_lib import LIBEND, LIBHDR, MODEND, MODEND32, PUBDEF, PUBDEF32, THEADR, _index

EXTDEF, LNAMES, SEGDEF, FIXUPP, LEDATA, LIDATA = 0x8C, 0x96, 0x98, 0x9C, 0xA0, 0xA2
LEXTDEF, LPUBDEF = 0xB4, 0xB6
# location type -> how many bytes the linker patches there
FIXUP_SIZE = {0: 1, 1: 2, 2: 2, 3: 4, 4: 1, 5: 2, 9: 4, 11: 6, 13: 4}


@dataclass
class Segment:
    """One segment of an object module. mask is 1 where the linker patches the byte (a fixup) or where no data
    record defines it. Powered by Claude."""
    name: str
    cls: str
    length: int
    data: bytearray = None
    mask: bytearray = None

    def __post_init__(self):
        if self.data is None:
            self.data = bytearray(self.length)
            self.mask = bytearray(b"\x01" * self.length)


@dataclass
class ObjModule:
    """An object module: segments, publics (static LPUBDEF ones too) and external names. Powered by Claude."""
    name: str
    library: str
    segments: List[Segment] = field(default_factory=list)
    publics: List[Tuple[str, int, int, bool]] = field(default_factory=list)   # (name, segment index, offset, local)
    externs: List[str] = field(default_factory=list)

    def code_segments(self) -> List[Tuple[int, Segment]]:
        """(index, segment) of the CODE-class segments that have bytes. Powered by Claude."""
        return [(i, s) for i, s in enumerate(self.segments) if s.cls.upper().endswith("CODE") and s.length]


def _lidata(body: bytes, i: int, wide: bool) -> Tuple[bytes, int]:
    """Expand one LIDATA iterated block. Powered by Claude."""
    w = 4 if wide else 2
    repeat = int.from_bytes(body[i:i + w], "little")
    blocks = int.from_bytes(body[i + w:i + w + 2], "little")
    i += w + 2
    if blocks == 0:
        n = body[i]
        out = bytes(body[i + 1:i + 1 + n])
        i += 1 + n
    else:
        out = b""
        for _ in range(blocks):
            part, i = _lidata(body, i, wide)
            out += part
    return out * repeat, i


def fixups(body: bytes, wide: bool) -> List[Tuple[int, int]]:
    """(offset in the preceding data record, location type) of each FIXUP subrecord; THREAD subrecords are read
    past. Powered by Claude."""
    out, i = [], 0
    while i < len(body):
        b = body[i]
        if not b & 0x80:                                   # THREAD: frame methods 0-2 and target methods 0-3 have an index
            method = (b >> 2) & 7
            i += 1
            if method < 3 or (not b & 0x40 and method == 3):
                _, i = _index(body, i)
            continue
        locat = (b << 8) | body[i + 1]
        i += 2
        fix = body[i]
        i += 1
        if not fix & 0x80 and ((fix >> 4) & 7) < 3:        # explicit frame datum
            _, i = _index(body, i)
        if not fix & 0x08:                                 # explicit target datum
            _, i = _index(body, i)
        if not fix & 0x04:                                 # target displacement
            i += 4 if wide else 2
        out.append((locat & 0x3FF, (locat >> 10) & 0xF))
    return out


def _module(data: bytes, start: int, library: str) -> Tuple[ObjModule, int]:
    """One module from its THEADR to its MODEND. Returns it and the position after the MODEND. Powered by Claude."""
    mod, names, last, i = None, [], None, start
    while i < len(data):
        t = data[i]
        n = int.from_bytes(data[i + 1:i + 3], "little")
        body = data[i + 3:i + 3 + n - 1]
        i += 3 + n
        wide = bool(t & 1)
        base = t & ~1
        if t == THEADR:
            mod = ObjModule(body[1:1 + body[0]].decode("latin-1"), library)
        elif base == LNAMES:
            k = 0
            while k < len(body):
                names.append(body[k + 1:k + 1 + body[k]].decode("latin-1"))
                k += 1 + body[k]
        elif base == SEGDEF:
            acbp = body[0]
            k = 1 + (3 if acbp >> 5 == 0 else 0)
            w = 4 if wide else 2
            length = int.from_bytes(body[k:k + w], "little")
            if acbp & 2 and not wide:
                length = 0x10000
            k += w
            name, k = _index(body, k)
            cls, k = _index(body, k)
            mod.segments.append(Segment(names[name - 1] if name else "", names[cls - 1] if cls else "", length))
        elif t in (PUBDEF, PUBDEF32, LPUBDEF, LPUBDEF + 1):
            _, k = _index(body, 0)
            seg, k = _index(body, k)
            if seg == 0:
                k += 2
            while k < len(body):
                ln = body[k]
                name = body[k + 1:k + 1 + ln].decode("latin-1")
                k += 1 + ln
                off = int.from_bytes(body[k:k + (4 if wide else 2)], "little")
                k += 4 if wide else 2
                _, k = _index(body, k)
                mod.publics.append((name, seg - 1, off, base == LPUBDEF))
        elif base in (EXTDEF, LEXTDEF):
            k = 0
            while k < len(body):
                ln = body[k]
                mod.externs.append(body[k + 1:k + 1 + ln].decode("latin-1"))
                k += 1 + ln
                _, k = _index(body, k)
        elif base in (LEDATA, LIDATA):
            seg, k = _index(body, 0)
            w = 4 if wide else 2
            off = int.from_bytes(body[k:k + w], "little")
            k += w
            if base == LEDATA:
                chunk = bytes(body[k:])
            else:
                chunk = b""
                while k < len(body):
                    part, k = _lidata(body, k, wide)
                    chunk += part
            s = mod.segments[seg - 1]
            if off + len(chunk) > len(s.data):
                grow = off + len(chunk) - len(s.data)
                s.data.extend(bytes(grow))
                s.mask.extend(b"\x01" * grow)
            s.data[off:off + len(chunk)] = chunk
            s.mask[off:off + len(chunk)] = bytes(len(chunk))
            last = (s, off)
        elif base == FIXUPP and last is not None:
            s, at = last
            for off, loc_type in fixups(body, wide):
                for b in range(FIXUP_SIZE.get(loc_type, 2)):
                    if at + off + b < len(s.mask):
                        s.mask[at + off + b] = 1
                # a far call / jump (9A / EA) to the same segment: Borland's TLINK rewrites it as NOP, PUSH CS, near
                # CALL (90 0E E8 rel16), so the opcode byte changes too
                if loc_type == 3 and at + off >= 1 and s.data[at + off - 1] in (0x9A, 0xEA):
                    s.mask[at + off - 1] = 1
        if t in (MODEND, MODEND32, LIBEND):
            break
    return mod, i


def read_modules(path: Path) -> List[ObjModule]:
    """Every module of an OMF library or object file, with code bytes and fixup masks. Powered by Claude."""
    data = Path(path).read_bytes()
    lib = Path(path).name
    if data[0] == THEADR:
        return [_module(data, 0, lib)[0]]
    if data[0] != LIBHDR:
        raise ValueError(f"{path}: not an OMF library or object")
    page = int.from_bytes(data[1:3], "little") + 3
    out, i = [], page
    while i < len(data) and data[i] == THEADR:
        mod, end = _module(data, i, lib)
        out.append(mod)
        i = -(-end // page) * page
    return out
