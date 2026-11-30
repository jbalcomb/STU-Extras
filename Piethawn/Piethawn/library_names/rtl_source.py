"""Source names of a compiler's runtime library, from its sources (Borland C++: CLIB .C / .CAS / .ASM, RTLINC and
INCLUDE headers). Turns a linker symbol back into the name written in the code:
  - C (cdecl) function: the compiler adds one leading underscore: `_isascii` -> `isascii`, `__dos_findnext` ->
    `_dos_findnext`;
  - pascal function: the compiler upper-cases it: `__DOSCMD` -> `__DOScmd` (case from the source);
  - assembly routine: the symbol is the name; of several names on one address (`SCOPY@` and `F_SCOPY@`) the one
    declared first in the source file is the code's name.
Powered by Claude."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

IDENT = re.compile(r"[A-Za-z_$][A-Za-z0-9_$@?]*")
ASM_NAME = re.compile(r"^\s*([A-Za-z_$@?][A-Za-z0-9_$@?]*)\s*(?::|\s+PROC\b|\s+LABEL\b)", re.IGNORECASE)
ASM_PUBLIC = re.compile(r"^\s*public\s+(.+)$", re.IGNORECASE)
ASM_PROC = re.compile(r"^\s*([A-Za-z_$@?][A-Za-z0-9_$@?]*)\s+PROC\b", re.IGNORECASE)
CALLED = re.compile(r"\b([A-Za-z_$][A-Za-z0-9_$]*)\s*\(")
PASCAL_DECL = re.compile(r"\bpascal\s+(?:near\s+|far\s+)?\**\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*\(")


class SourceIndex:
    """Every identifier in the runtime sources and headers, and the order of assembly labels. Powered by Claude."""

    def __init__(self, roots: Iterable[Path]):
        self.idents: Set[str] = set()
        self.by_upper: Dict[str, Set[str]] = {}
        self.asm_order: Dict[str, Tuple[str, int]] = {}    # asm name -> (file, position of its first label)
        self.asm_procs: Set[str] = set()                     # names declared NAME PROC
        self.pascal: Set[str] = set()                        # names declared after the word pascal
        self.entry = ""                                      # the startup code's first PROC (C0.ASM: STARTX)
        self.callables: Set[str] = set()                     # names written name( in C: functions (or macros)
        for root in roots:
            for p in sorted(Path(root).rglob("*")):
                if p.suffix.upper() not in (".C", ".CAS", ".ASM", ".H", ".INC", ".ASI", ".CPP"):
                    continue
                text = p.read_text(encoding="latin-1")
                for w in IDENT.findall(text):
                    self.idents.add(w)
                self.pascal.update(PASCAL_DECL.findall(text))
                if p.suffix.upper() in (".C", ".CAS", ".H", ".CPP"):
                    self.callables.update(CALLED.findall(text))
                if p.suffix.upper() in (".ASM", ".CAS", ".ASI", ".INC"):
                    for k, line in enumerate(text.splitlines()):
                        m = ASM_NAME.match(line)
                        if m and m[1] not in self.asm_order:
                            self.asm_order[m[1]] = (p.name, k)
                        m = ASM_PROC.match(line)
                        if m:
                            self.asm_procs.add(m[1])
                            if p.name.upper() == "C0.ASM" and not self.entry:
                                self.entry = m[1]
        for w in self.idents:
            self.by_upper.setdefault(w.upper(), set()).add(w)

    def source_name(self, symbol: str) -> Tuple[str, str]:
        """(name in the code, rule) for a linker symbol. rule: cdecl / pascal / asm / symbol (not found in the
        sources: the symbol is kept). Powered by Claude."""
        if "@" in symbol or "$" in symbol:
            return symbol, "asm"
        if symbol.startswith("_") and symbol[1:] in self.idents and symbol[1:] != "":
            return symbol[1:], "cdecl"
        if symbol in self.idents and symbol in self.asm_order:
            return symbol, "asm"
        if symbol == symbol.upper():
            cands = sorted(c for c in self.by_upper.get(symbol, ()) if c != symbol)
            declared = [c for c in cands if c in self.pascal]
            if len(declared) == 1:
                return declared[0], "pascal"
            if len(cands) == 1:
                return cands[0], "pascal"
        if symbol in self.idents:
            return symbol, "asm" if symbol in self.asm_order else "symbol"
        return symbol, "symbol"

    def is_function(self, symbol: str) -> bool:
        """Whether a library symbol in a code segment names code, not a variable or label: an assembly PROC, a name
        the C sources call or declare as name(, or a symbol the sources do not have at all (OVERLAY.LIB has no
        source here; a public in a code segment is code unless a source says otherwise). Powered by Claude."""
        name, rule = self.source_name(symbol)
        if symbol in self.asm_procs or name in self.callables or symbol == self.entry:
            return True
        if symbol.endswith("@"):
            # helper routines are code labels (LDIV@:, N_LDIV@:); DGROUP@ / DATASEG@ are data words (DGROUP@ dw ?)
            return symbol in self.asm_order
        # no source (OVERLAY.LIB): code, except the overlay manager's segment / group words (__OVRGROUP, __DGROUP)
        return rule == "symbol" and symbol not in self.idents and not symbol.endswith("GROUP")

    def primary(self, symbols: Sequence[str]) -> str:
        """Of several symbols on one address, the one declared first in the source (an assembly label order); else
        the one without an F_ / N_ prefix; else the first. Powered by Claude."""
        known = [s for s in symbols if s in self.asm_order]
        if len(known) > 1 and len({self.asm_order[s][0] for s in known}) == 1:
            return min(known, key=lambda s: self.asm_order[s][1])
        plain = [s for s in symbols if not s.startswith(("F_", "N_"))]
        return (plain or list(symbols))[0]
