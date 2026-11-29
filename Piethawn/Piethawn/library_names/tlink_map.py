"""Borland TLINK .MAP files: segments, the detailed segment map (which module each piece of code came from) and the
publics. Used to name a byte-identical rebuild's library functions exactly as the linker saw them.

A detailed-map line:  ' 0000:02D6 002D C=CODE   S=_TEXT          G=(none)  M=ATEXIT     ACBP=28'
A public line:        ' 0000:02D6 idle  _atexit'   ('idle' = nothing references it)
Powered by Claude."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import List

SEGMENT = re.compile(r"^\s*([0-9A-F]{5})H\s+([0-9A-F]{5})H\s+([0-9A-F]{5})H\s+(\S+)\s+(\S+)\s*$")
DETAIL = re.compile(r"^\s*([0-9A-F]{4}):([0-9A-F]{4})\s+([0-9A-F]{4,5})\s+C=(\S+)\s+S=(\S+)\s+G=(\S+)\s+M=(\S+)")
PUBLIC = re.compile(r"^\s*([0-9A-F]{4}):([0-9A-F]{4})\s+(idle\s+|Abs\s+)?(\S+)\s*$")


@dataclass(frozen=True)
class Piece:
    """One module's contribution to a segment. Powered by Claude."""
    seg: int
    off: int
    size: int
    cls: str
    segment: str
    module: str


@dataclass(frozen=True)
class Public:
    """One public symbol. Powered by Claude."""
    seg: int
    off: int
    name: str
    idle: bool


def read(path: Path):
    """(pieces, publics) of a TLINK map; publics from the 'Publics by Value' list. Powered by Claude."""
    lines = Path(path).read_text(encoding="latin-1").splitlines()
    pieces: List[Piece] = []
    publics: List[Public] = []
    mode = ""
    for line in lines:
        if "Detailed map of segments" in line:
            mode = "detail"
            continue
        if "Publics by Value" in line:
            mode = "value"
            continue
        if "Publics by Name" in line or "Program entry point" in line:
            mode = ""
            continue
        if mode == "detail":
            m = DETAIL.match(line)
            if m:
                pieces.append(Piece(int(m[1], 16), int(m[2], 16), int(m[3], 16), m[4], m[5], m[7]))
        elif mode == "value":
            m = PUBLIC.match(line)
            if m and not (m[3] or "").startswith("Abs"):
                publics.append(Public(int(m[1], 16), int(m[2], 16), m[4], bool(m[3])))
    return pieces, publics


def code_ranges(path: Path) -> List[tuple]:
    """(start, end) image offsets of the segments whose class is CODE, from the map's segment list.
    Powered by Claude."""
    out = []
    for line in Path(path).read_text(encoding="latin-1").splitlines():
        m = SEGMENT.match(line)
        if m and m[5] == "CODE":
            out.append((int(m[1], 16), int(m[2], 16) + 1))
    return out


def is_library_module(module: str) -> bool:
    """A module from a library (.LIB): TLINK prints its object name with no extension. Our own sources carry .c /
    .ASM; Borland's startup code is c0.ASM (counted as library: it is the compiler's). Powered by Claude."""
    return "." not in module or module.lower() == "c0.asm"
