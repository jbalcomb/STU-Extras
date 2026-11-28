"""P6 apply: run the plan's IDCs on work copies of an IDB, step by step, then dump the result and check every planned
change. The real IDB is never opened or written: the changed copy is left in the apply folder for a person to put in
place (IDA 5.5 hangs on exit from this shell, and a killed in-place run once emptied MAGIC.idb).

Per binary, in order: create (incl. splits), rename-auto, rename-named. Each step copies the previous step's saved
IDB into a new folder through IDA55-Py/ida55py/idaw.py --work-dir, runs the step's .batch.idc with -A, and waits for
a marker file the IDC writes right after SaveBase succeeds; then IDA is killed if it has not exited (only that copy
is affected) and its unpacked parts are removed. Last, ida55_export_function_data.py dumps the final copy (on a copy
of its own) and every plan row is checked against the dump.

  .venv\\Scripts\\python.exe -I function_mesh\\p6_apply.py [--binaries STM ORI OR2] [--dry-run]
Output: out/function-mesh/p6/apply/<BIN>-<stamp>/{1-create,2-rename-auto,3-rename-named}/<idb>, logs, verify.md.
Powered by Claude."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from function_mesh import addr, mesh  # noqa: E402
from function_mesh.exe_layout import load_layout  # noqa: E402
from function_mesh.p0_check import REGISTRY, ida_converter, resolve  # noqa: E402
from ida_proc_data_export.ida55_export_function_data import (DEFAULT_IDA_EXE, build_ida_command,  # noqa: E402
                                                             resolve_idaw_wrapper, run_command)

STEPS = ("create", "rename-auto", "rename-named")
UNPACKED = (".id0", ".id1", ".nam", ".til")
MARKER = ".p6-saved.txt"


PACKED_SUFFIX = "-p6.idb"


def with_marker(idc: str, label: str) -> str:
    """The batch IDC, extended after its SaveBase: SaveBase("") only flushes the unpacked parts (the packed .idb
    stays 0 bytes until IDA closes, and IDA does not close cleanly from this shell), so save again under a new name,
    which writes a complete packed IDB (<name>-p6.idb), then write GetIdbPath() + MARKER. Powered by Claude."""
    saved = f'    Message("{label}-saved\\n");'
    if saved not in idc or "    auto ok, attempted;" not in idc:
        raise ValueError(f"{label}: batch IDC has no save line to hook")
    idc = idc.replace("    auto ok, attempted;", "    auto ok, attempted, mh, mf;", 1)
    hook = (f'\n    mh = GetIdbPath(); mh = substr(mh, 0, strlen(mh) - 4) + "{PACKED_SUFFIX}";'
            f'\n    if ( !SaveBase(mh, 0) ) {{ Message("{label}-pack-failed\\n"); Batch(0); Exit(3); }}'
            f'\n    Message("{label}-packed,%s\\n", mh);'
            f'\n    mf = fopen(GetIdbPath() + "{MARKER}", "w"); '
            f'fprintf(mf, "{label} attempted=%d ok=%d packed=%s\\n", attempted, ok, mh); fclose(mf);')
    return idc.replace(saved, saved + hook, 1)


def plan_rows(path: Path) -> List[Dict[str, str]]:
    """The plan TSV. Powered by Claude."""
    return mesh.read_tsv(path) if path.is_file() else []


def run_step(idb: Path, idc_text: str, step_dir: Path, label: str, dry_run: bool, timeout: int) -> Path:
    """One IDC on a fresh copy of idb in step_dir; returns the saved copy. Powered by Claude."""
    step_dir.mkdir(parents=True, exist_ok=True)
    script = step_dir.parent / f"{label}.batch.idc"
    script.write_text(idc_text, encoding="ascii", errors="replace")
    work = step_dir / "work"
    log = step_dir.parent / f"{label}.ida.log"
    cmd = build_ida_command(sys.executable, resolve_idaw_wrapper(ROOT), script, idb, log,
                            ida_exe=Path(DEFAULT_IDA_EXE), work_dir=work)
    copy = work / idb.name
    marker = Path(str(copy) + MARKER)
    run_command(cmd, ROOT, dry_run, timeout, done=lambda: marker.is_file())
    if dry_run:
        return copy
    if not marker.is_file():
        raise RuntimeError(f"{label}: no save marker; see {log}")
    packed = copy.with_name(copy.stem + PACKED_SUFFIX)
    if not packed.is_file() or packed.stat().st_size == 0 or packed.read_bytes()[:3] != b"IDA":
        raise RuntimeError(f"{label}: the packed copy {packed} is missing or not a packed IDB")
    result = step_dir / idb.name                           # outside work/: the next step copies it again
    shutil.copy2(packed, result)
    print(f"{label}: {marker.read_text(encoding='ascii').strip()} -> {result}")
    return result


def dump(idb: Path, out_dir: Path, dry_run: bool) -> Path:
    """The function dump of an IDB copy through the exporter (which itself works on a copy). Powered by Claude."""
    cmd = [sys.executable, "-B", str(ROOT / "ida_proc_data_export" / "ida55_export_function_data.py"),
           "--idb-dir", str(idb.parent), "--game", idb.stem, "--out-dir", str(out_dir),
           "--work-root", str(out_dir / "work"), "--log-dir", str(out_dir / "logs")]
    print("+", " ".join(cmd))
    if not dry_run:
        subprocess.run(cmd, cwd=ROOT / "ida_proc_data_export", check=True)
    return out_dir / (idb.name + ".ida55-functions.json")


def verify(code: str, entry: Dict, dump_path: Path, rows: List[Dict[str, str]], path: Path) -> Dict:
    """Every applied plan row against the dump of the final copy. Powered by Claude."""
    exe_path = resolve(entry["path"])
    layout = load_layout(exe_path)
    d = json.loads(dump_path.read_text(encoding="utf-8"))
    conv = ida_converter(layout, d, exe_path)
    at = {conv.to_file(f["start_ea"]): f["name"] for f in d["functions"]}
    result = {"ok": 0, "missing": [], "wrong_name": []}
    for r in rows:
        if r["action"] not in STEPS or r.get("note", "").startswith("new name already"):
            continue
        off = addr.parse_key(r["key"])[1]
        if off not in at:
            result["missing"].append(f"{r['action']} {r['key']} {r['ida_address']} {r['new_name']}")
        elif at[off] != r["new_name"]:
            result["wrong_name"].append(f"{r['action']} {r['key']} {r['ida_address']}: {at[off]} (wanted {r['new_name']})")
        else:
            result["ok"] += 1
    lines = [f"# {code}: P6 apply check", "", f"Dump: `{dump_path}`", "",
             f"- planned changes found in the result: **{result['ok']}**",
             f"- no function at the address: **{len(result['missing'])}**",
             f"- function there, other name: **{len(result['wrong_name'])}**", ""]
    for title, items in (("No function at the address", result["missing"]),
                         ("Function there, other name", result["wrong_name"])):
        if items:
            lines += [f"## {title}", ""] + [f"- {x}" for x in items] + [""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return result


def main(argv=None) -> int:
    """Apply each binary's plan to copies, then verify. Powered by Claude."""
    ap = argparse.ArgumentParser(description="Apply P6 IDCs to work copies of IDBs and verify the result.")
    ap.add_argument("--binaries", nargs="*", default=["STM", "ORI", "OR2"])
    ap.add_argument("--plans", type=Path, default=ROOT / "out" / "function-mesh" / "p6")
    ap.add_argument("--timeout-seconds", type=int, default=1200)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    for code in args.binaries:
        entry = registry["binaries"][code]
        idb = Path(entry["idb"])
        rows = plan_rows(args.plans / f"{code}.plan.tsv")
        base = args.plans / "apply" / f"{code}-{stamp}"
        current = idb
        for n, step in enumerate(STEPS, 1):
            if not any(r["action"] == step for r in rows):
                continue
            label = f"{code.lower()}-{step}"
            idc = with_marker((args.plans / f"{code}.{step}.batch.idc").read_text(encoding="ascii"), label)
            current = run_step(current, idc, base / f"{n}-{step}", label, args.dry_run, args.timeout_seconds)
        if args.dry_run or current == idb:
            continue
        dump_path = dump(current, base / "verify", args.dry_run)
        res = verify(code, entry, dump_path, rows, base / "verify.md")
        print(f"{code}: verified {res['ok']}, missing {len(res['missing'])}, other name {len(res['wrong_name'])}; "
              f"result IDB: {current}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
