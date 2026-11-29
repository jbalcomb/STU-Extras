"""The library functions Part 0 named (in/library-names/<EXE>.library-names.tsv): the later name syncs (ReMoM ->
WIZARDS, WIZARDS -> MAGIC, the releases) must not rename them. Powered by Claude."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

TABLES = Path(__file__).resolve().parent.parent / "in" / "library-names"


def table_path(exe: str) -> Path:
    """in/library-names/<EXE>.library-names.tsv. Powered by Claude."""
    return TABLES / f"{exe.upper()}.library-names.tsv"


def protected(exe: str) -> Dict[int, str]:
    """IDA linear start -> the library name there, for one EXE (empty when Part 0 has not run). Powered by Claude."""
    p = table_path(exe)
    if not p.is_file():
        return {}
    lines = p.read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    out = {}
    for line in lines[1:]:
        row = dict(zip(head, line.split("\t")))
        if row.get("ida_start") and row.get("name"):
            out[int(row["ida_start"], 16)] = row["name"]
    return out


def protected_names(exe: str) -> set:
    """The library names of one EXE. Powered by Claude."""
    return set(protected(exe).values())


MOO2_TABLES = TABLES.parent / "moo2-names"


def moo2_protected(exe: str) -> Dict[int, str]:
    """IDA linear start -> the MoO2 debug-symbol name there (name rule 2), from the MATCH rows of
    in/moo2-names/<EXE>.moo2-names.tsv (the function-mesh session's table; `same` and `rename` rows alike: once
    applied, both are names the later syncs must keep). Empty when there is no table or the addresses are not linear
    (MoO1's seg:off). Powered by Claude."""
    p = MOO2_TABLES / f"{exe.upper()}.moo2-names.tsv"
    if not p.is_file():
        return {}
    lines = p.read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    out = {}
    for line in lines[1:]:
        row = dict(zip(head, line.split("\t")))
        if row.get("confidence") != "MATCH" or row.get("action") not in ("same", "rename") or not row.get("moo2_name"):
            continue
        try:
            out[int(row["ida_start"], 16)] = row["moo2_name"]
        except ValueError:
            continue
    return out


def moo2_protected_names(exe: str) -> set:
    """The MoO2 debug-symbol names of one EXE. Powered by Claude."""
    return set(moo2_protected(exe).values())
