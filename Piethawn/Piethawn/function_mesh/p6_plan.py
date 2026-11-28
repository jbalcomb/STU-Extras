"""P6: what the mesh says to change in each IDA database, as a reviewable plan and IDC scripts. Nothing is applied
here; the IDCs are run by a person through IDA55-Py/ida55py/idaw.py on a work copy.

Per binary (out/function-mesh/p6/):
  <BIN>.plan.tsv            every proposed change: create (a function the linker map and the byte-identical source
                            have and IDA lacks) and rename (IDA's name differs from the rename authority's)
  <BIN>.create.idc          creates: each address is computed in IDA from the segment name / selector and checked
                            against the first non-relocated bytes of the official EXE before MakeFunction / MakeNameEx
  <BIN>.rename-auto.idc     renames of IDA's own names (sub_, nullsub_, j_, unknown_libname): low risk
  <BIN>.rename-named.idc    renames of names a person gave: review each one
  (+ .batch.idc variants of each for idaw.py -A)
Rename authority (registry "rename_authority"): moo1 = the moo1 source name on a match edge. MoM renames stay with
the existing ReMoM -> WZD -> MGC name sync (NAME_SYNC_PROCESS.md), so WZD / MGC get creates only.

  .venv\\Scripts\\python.exe -I function_mesh\\p6_plan.py [--binaries STM ORI WZD MGC]
Powered by Claude."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from collections import Counter
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from function_mesh import addr, mesh  # noqa: E402
from function_mesh.exe_layout import load_layout  # noqa: E402
from function_mesh.p0_check import REGISTRY, ida_converter, resolve  # noqa: E402
from ida_proc_name_sync.generate_magic_name_sync import escape_idc_string, render_idc  # noqa: E402

AUTO_NAME = re.compile(r"^(sub_|nullsub_|j_|unknown_libname_|loc_|FUN_)")
CHECK_BYTES = 4
PLAN_COLUMNS = ["action", "key", "ida_address", "level", "old_name", "new_name", "authority", "other_names", "check",
                "note"]


def ida_expr(address: str) -> str:
    """An IDC expression for an IDA address string: "name:off" through the segment's selector, "SSSS:OOOO" direct,
    and an LE "cseg01:00010018" as its linear address (flat selectors). Powered by Claude."""
    seg, off = address.split(":")
    if len(off) == 8:
        return f"0x{off}"
    if addr.is_named(address):
        return f'MK_FP(AskSelector(SegByName("{escape_idc_string(seg)}")), 0x{off})'
    return f"MK_FP(0x{seg}, 0x{off})"


def check_bytes(layout, relocs: set, off: int) -> List[tuple]:
    """(delta, byte) of the first CHECK_BYTES non-relocated bytes at a file offset. Powered by Claude."""
    out, i = [], 0
    while len(out) < CHECK_BYTES and i < 16:
        if off + i not in relocs:
            out.append((i, layout.data[off + i]))
        i += 1
    return out


def render_create_idc(rows: List[Dict], batch: bool, label: str) -> str:
    """The create IDC: resolve, check bytes, refuse if a function already starts there, MakeFunction, name it.
    Powered by Claude."""
    lines = ["#include <idc.idc>", "",
             "static create_fn(ea, name, b0, b1, b2, b3, d1, d2, d3)",
             "{",
             "    if ( ea == BADADDR ) { Message(\"no-address,%s\\n\", name); return 0; }",
             "    if ( Byte(ea) != b0 || Byte(ea + d1) != b1 || Byte(ea + d2) != b2 || Byte(ea + d3) != b3 )",
             "    { Message(\"byte-mismatch,%s,%a\\n\", name, ea); return 0; }",
             "    if ( GetFunctionAttr(ea, FUNCATTR_START) == ea ) { Message(\"already-function,%s,%a\\n\", name, ea); return 1; }",
             "    if ( GetFunctionAttr(ea, FUNCATTR_START) != BADADDR )",
             "    {",
             "        /* split: the map and the byte-identical source start a function inside this one */",
             "        if ( !SetFunctionEnd(GetFunctionAttr(ea, FUNCATTR_START), ea) )",
             "        { Message(\"split-failed,%s,%a\\n\", name, ea); return 0; }",
             "        Message(\"split,%s,%a\\n\", name, ea);",
             "    }",
             "    if ( LocByName(name) != BADADDR ) { Message(\"collision,%s,%a\\n\", name, ea); return 0; }",
             "    if ( !MakeFunction(ea, BADADDR) ) { Message(\"create-failed,%s,%a\\n\", name, ea); return 0; }",
             "    if ( !MakeNameEx(ea, name, SN_CHECK|SN_NOWARN) ) { Message(\"name-failed,%s,%a\\n\", name, ea); return 0; }",
             "    Message(\"created,%s,%a\\n\", name, ea);",
             "    return 1;",
             "}", "",
             "static main(void)", "{", "    auto ok, attempted;", "    ok = 0; attempted = 0;", "    Batch(1);", ""]
    for r in rows:
        chk = r["_check"]
        b = [c[1] for c in chk] + [0] * (4 - len(chk))
        d = [c[0] for c in chk[1:]] + [0] * (3 - len(chk[1:]))
        lines.append(f'    attempted = attempted + 1; ok = ok + create_fn({ida_expr(r["ida_address"])}, '
                     f'"{escape_idc_string(r["new_name"])}", {b[0]}, {b[1]}, {b[2]}, {b[3]}, {d[0]}, {d[1]}, {d[2]});')
    lines += ["", f'    Message("{label}-summary,attempted=%d,ok=%d,failed=%d\\n", attempted, ok, attempted - ok);']
    if batch:
        lines += ['    if ( !SaveBase("", 0) ) { Message("' + label + '-save-failed\\n"); Batch(0); Exit(2); }',
                  '    Message("' + label + '-saved\\n");', "    Batch(0);", "    if ( ok != attempted ) Exit(1);",
                  "    Exit(0);"]
    else:
        lines += ["    Batch(0);"]
    lines += ["}", ""]
    return "\n".join(lines)


def plan_binary(code: str, entry: Dict, registry: Dict, result: Dict) -> List[Dict]:
    """The plan rows of one binary from its mesh result. Powered by Claude."""
    exe_path = resolve(entry["path"])
    layout = load_layout(exe_path)
    dump = json.loads(resolve(entry["ida_dump"]).read_text(encoding="utf-8"))
    conv = ida_converter(layout, dump, exe_path)
    relocs = layout.reloc_file_offsets() if layout.kind == "mz-fbov" else set()
    authority = entry.get("rename_authority")
    link = entry.get("link_project")
    ida_names = {n.names["ida"] for n in result["nodes"] if "ida" in n.names}
    if authority == "debug_symbols":
        return plan_from_symbols(entry, layout, conv, result, ida_names)
    rows = []
    for n in result["nodes"]:
        # a CONFLICT that is a start inside an IDA function, backed by the map and source, is a split
        split = n.level == "CONFLICT" and any(c.startswith("mid-function") for c in n.conflicts) \
            and any(e["kind"] in ("match", "link") for e in n.edges)
        if n.cls != "game" or (n.level not in ("MATCH", "AGREED", "LINKED") and not split):
            continue
        link_names = sorted({e["name"] for e in n.edges if e["project"] == link and e["kind"] in ("match", "link")})
        others = sorted({e["name"] for e in n.edges if e["name"]} - set(link_names))
        try:
            ida_address = conv.from_file(n.offset)
        except (ValueError, KeyError) as e:
            rows.append({"action": "skip", "key": n.key, "level": n.level, "note": f"no IDA address: {e}"})
            continue
        if "ida" not in n.names:
            if len(link_names) != 1:
                continue
            if n.level == "CONFLICT" and not any(c.startswith("mid-function") for c in n.conflicts):
                continue
            rows.append({"action": "create", "key": n.key, "ida_address": ida_address, "level": n.level,
                         "old_name": "", "new_name": link_names[0], "authority": link, "other_names": ",".join(others),
                         "_check": check_bytes(layout, relocs, n.offset),
                         "note": "IDA has no function here; " + "/".join(sorted(n.names))})
            continue
        if authority != link or len(link_names) != 1 or n.names["ida"] in (link_names[0], "_" + link_names[0]):
            continue                                   # IDA writes C's main as _main: the same symbol
        new = link_names[0]
        rows.append({"action": "rename-auto" if AUTO_NAME.match(n.names["ida"]) else "rename-named", "key": n.key,
                     "ida_address": ida_address, "level": n.level, "old_name": n.names["ida"], "new_name": new,
                     "authority": authority, "other_names": ",".join(others),
                     "note": "new name already used in IDA" if new in ida_names else ""})
    for r in rows:
        if "_check" in r:
            r["check"] = " ".join(f"+{d}={b:02X}" for d, b in r["_check"])
    return rows


def module_stem(module: str) -> str:
    """COLBLDG from D:\\MOX\\COLBLDG.C: the suffix a shared static name gets. Powered by Claude."""
    return re.split(r"[\\/]", module)[-1].split(".")[0].upper() or "MOD"


def plan_from_symbols(entry: Dict, layout, conv, result: Dict, ida_names: set) -> List[Dict]:
    """Plan rows when the original debug symbols are the authority (MoO2): every game routine they list that IDA
    lacks is a create (a split when it starts inside an IDA function), and every IDA name that differs from the
    symbol's linker name is a rename. Check bytes come from the relocated flat image (IDA holds relocated bytes; the
    LE pages do not). Powered by Claude."""
    flat_path = resolve(entry.get("flat_image"))
    flat = flat_path.read_bytes() if flat_path and flat_path.is_file() else b""
    base = layout.objects[0].base
    # a name several modules use (Watcom statics: Update_Fields_ x10) cannot be one IDA name: IDA's own
    # disambiguated names (Update_Fields___COLBLDG, COLBOMB__Add_Fields_) are kept, and a new one gets the module
    shared = Counter(n.names["map"] for n in result["nodes"] if "map" in n.names)
    rows = []
    for n in result["nodes"]:
        if n.cls != "game" or "map" not in n.names:
            continue
        name = n.names["map"]
        if shared[name] > 1:
            if "ida" in n.names and name.rstrip("_") in n.names["ida"]:
                continue                               # already disambiguated in IDA
            name = f"{name}__{module_stem(n.module)}"
        try:
            ida_address = conv.from_file(n.offset)
        except (ValueError, KeyError) as e:
            rows.append({"action": "skip", "key": n.key, "level": n.level, "note": f"no IDA address: {e}"})
            continue
        if "ida" not in n.names:
            if not name.endswith("_") and "ghidra" not in n.names:
                continue                               # "_name": stack-call routine or data; needs Ghidra's word
            va = layout.from_file(n.offset)[1]
            chk = [(i, flat[va - base + i]) for i in range(CHECK_BYTES)] if flat else []
            rows.append({"action": "create", "key": n.key, "ida_address": ida_address, "level": n.level,
                         "old_name": "", "new_name": name, "authority": "debug_symbols", "_check": chk,
                         "note": "split: inside an IDA function" if n.level == "CONFLICT" else "IDA has no function here"})
        elif n.names["ida"] != name:
            rows.append({"action": "rename-auto" if AUTO_NAME.match(n.names["ida"]) else "rename-named", "key": n.key,
                         "ida_address": ida_address, "level": n.level, "old_name": n.names["ida"], "new_name": name,
                         "authority": "debug_symbols",
                         "note": "new name already used in IDA" if name in ida_names else ""})
    for r in rows:
        if r.get("_check"):
            r["check"] = " ".join(f"+{d}={b:02X}" for d, b in r["_check"])
    return [r for r in rows if r["action"] != "create" or r.get("_check")]


def main(argv=None) -> int:
    """Build the mesh for the binaries, write plans and IDCs. Powered by Claude."""
    ap = argparse.ArgumentParser(description="P6: IDA change plans and IDCs from the function mesh.")
    ap.add_argument("--binaries", nargs="*", default=["WZD", "MGC", "STM", "ORI"])
    ap.add_argument("--out", type=Path, default=ROOT / "out" / "function-mesh" / "p6")
    args = ap.parse_args(argv)
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)
    snap = ROOT / "in" / "name-snapshots"
    for code in args.binaries:
        entry = registry["binaries"][code]
        result = mesh.build_binary(code, entry, registry, snap, None)
        rows = plan_binary(code, entry, registry, result)
        mesh.write_tsv(rows, PLAN_COLUMNS, args.out / f"{code}.plan.tsv")
        counts = {}
        for action in ("create", "rename-auto", "rename-named"):
            sel = [r for r in rows if r["action"] == action and not r.get("note", "").startswith("new name already")]
            counts[action] = len(sel)
            for batch in (False, True):
                suffix = ".batch.idc" if batch else ".idc"
                label = f"{code.lower()}-{action}"
                text = (render_create_idc(sel, batch, label) if action == "create" else
                        render_idc([{"old_name": r["old_name"], "new_name": r["new_name"]} for r in sel],
                                   batch=batch, label=label))
                (args.out / f"{code}.{action}{suffix}").write_text(text, encoding="ascii", errors="replace")
        held = sum(1 for r in rows if r.get("note", "").startswith("new name already"))
        print(f"{code}: create {counts['create']}, rename-auto {counts['rename-auto']}, "
              f"rename-named {counts['rename-named']}, held back (name collision) {held}")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
