#!/usr/bin/env python3
"""Build the minimal MAGIC procedure-name sync handoff from comparison evidence."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from piethawn_sync.jsonio import load_json, write_json
from piethawn_sync.rename_order import order_rename_pairs


DEFAULT_COMPARISON = Path("ida_proc_name_sync_prereq/MGC-vs-WZD.procedure-evidence-comparison.json")
DEFAULT_OUTPUT = Path("ida_proc_name_sync/magic_sync_names_from_wzd.json")


def collect_minimal_renames(comparison: Dict[str, Any]) -> List[Dict[str, str]]:
    """MGC (left) -> WZD (right) renames. A MAGIC library function Part 0 named (in/library-names/
    MAGIC.library-names.tsv) keeps its name, and no MAGIC function is given a library name. A MAGIC function that
    already has its MoO2 debug-symbol name (in/moo2-names/MAGIC.moo2-names.tsv) keeps it. Powered by Claude."""
    from library_names.protect import moo2_protected_names, protected_names
    library = protected_names("MAGIC")
    moo2 = moo2_protected_names("MAGIC")            # a MAGIC function that has its MoO2 name keeps it
    rows: List[Tuple[Tuple[str, int, str, str], Dict[str, str]]] = []
    seen: Dict[str, str] = {}
    for pair in comparison.get("procedure_pairs", []):
        left = pair.get("left", {})
        right = pair.get("right", {})
        old_name = left.get("name")
        new_name = right.get("name")
        if not old_name or not new_name or old_name == new_name:
            continue
        if old_name in library or new_name in library or old_name in moo2:
            continue
        if old_name in seen:
            if seen[old_name] != new_name:
                raise ValueError(f"Conflicting rename targets for {old_name}: {seen[old_name]} and {new_name}")
            continue
        seen[old_name] = new_name
        rows.append(
            (
                (
                    str(left.get("segment", "")),
                    int(pair.get("procedure_ordinal", 0)),
                    str(old_name),
                    str(new_name),
                ),
                {"old_name": str(old_name), "new_name": str(new_name)},
            )
        )
    return [rename for _, rename in sorted(rows)]


def build_handoff(comparison: Dict[str, Any]) -> Dict[str, Any]:
    """The handoff JSON: the minimal renames, ordered so chains and swaps (e.g. Enable_Cancel <-> Disable_Cancel)
    apply one at a time without colliding. Powered by Claude."""
    existing = {
        str(pair.get(side, {}).get("name"))
        for pair in comparison.get("procedure_pairs", [])
        for side in ("left", "right")
        if pair.get(side, {}).get("name")
    }
    return {
        "schema_version": 1,
        "artifact": "magic_proc_name_sync_handoff",
        "renames": order_rename_pairs(collect_minimal_renames(comparison), existing),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build minimal MAGIC procedure-name sync handoff JSON.")
    parser.add_argument("--comparison", type=Path, default=DEFAULT_COMPARISON, help="Procedure evidence comparison JSON.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Output minimal rename handoff JSON.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    print(f"Input comparison: {args.comparison}")
    handoff = build_handoff(load_json(args.comparison))
    write_json(args.output, handoff)
    print(f"Wrote {args.output}")
    print(f"Rename count: {len(handoff['renames'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
