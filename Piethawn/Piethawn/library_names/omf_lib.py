"""Read OMF object libraries (.LIB): Borland C++, Microsoft C and Watcom all write them. For each module: its name
(THEADR) and its public symbols (PUBDEF). An object file (.OBJ) reads as one module."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple

THEADR, MODEND, MODEND32, PUBDEF, PUBDEF32, LIBHDR, LIBEND = 0x80, 0x8A, 0x8B, 0x90, 0x91, 0xF0, 0xF1


@dataclass
class Module:
    """One object module in a library."""
    name: str
    publics: List[Tuple[str, int]] = field(default_factory=list)   # (name, offset in its segment)


def _index(data: bytes, i: int) -> Tuple[int, int]:
    """An OMF index field: 1 byte below 0x80, else 2. Returns (value, next position)."""
    b = data[i]
    if b & 0x80:
        return ((b & 0x7F) << 8) | data[i + 1], i + 2
    return b, i + 1


def _pubdef(rec: bytes, wide: bool) -> List[Tuple[str, int]]:
    """Names and offsets of a PUBDEF record body."""
    out, i = [], 0
    _, i = _index(rec, i)                  # group
    seg, i = _index(rec, i)                # segment
    if seg == 0:
        i += 2                             # frame
    while i < len(rec):
        n = rec[i]
        name = rec[i + 1:i + 1 + n].decode("latin-1")
        i += 1 + n
        off = int.from_bytes(rec[i:i + (4 if wide else 2)], "little")
        i += 4 if wide else 2
        _, i = _index(rec, i)              # type
        out.append((name, off))
    return out


def read(path: Path) -> List[Module]:
    """Modules of an OMF library, in file order; a single object file (.OBJ) reads as a library of one module."""
    data = Path(path).read_bytes()
    if data[0] == THEADR:
        page = 0                           # an object file: one module from offset 0, no pages
    elif data[0] != LIBHDR:
        raise ValueError(f"{path}: not an OMF library or object file")
    else:
        page = int.from_bytes(data[1:3], "little") + 3
    mods: List[Module] = []
    i, cur = page, None
    while i < len(data):
        t = data[i]
        n = int.from_bytes(data[i + 1:i + 3], "little")
        body = data[i + 3:i + 3 + n - 1]
        if t == LIBEND:
            break
        if t == THEADR:
            cur = Module(body[1:1 + body[0]].decode("latin-1"))
            mods.append(cur)
        elif t in (PUBDEF, PUBDEF32) and cur is not None:
            cur.publics += _pubdef(body, t == PUBDEF32)
        i += 3 + n
        if t in (MODEND, MODEND32):
            if not page:
                break
            i = -(-i // page) * page        # next module starts on a page boundary
            cur = None
    return mods


def publics(paths: List[Path]) -> Dict[str, Tuple[str, str]]:
    """public name -> (library file name, module name), over several libraries."""
    out: Dict[str, Tuple[str, str]] = {}
    for p in paths:
        for m in read(p):
            for name, _ in m.publics:
                out.setdefault(name, (Path(p).name, m.name))
    return out
