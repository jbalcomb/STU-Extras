#!/usr/bin/env python3
"""
MoO2 releases other than 1.31 -> IDA 5.5 databases named from their own Watcom debug symbols.

    c:/python314/python.exe -B run_moo2_versions.py [--version IDA55_MOO2110 ...] [--no-swap] [--redo]

Every MoO2 ORION2.EXE (1.1, 1.2, 1.3, 1.31, the German 1.31) carries its own Watcom debug information (format 3.0,
the 0x8386 trailer): the original linker symbols of every routine. So, unlike MoM and MoO1, no release is matched to
another by code; each is named from its own symbols, as 1.31's ORION2.idb was (Piethawn function mesh P6).

Per version, into J:\\STU_DASM\\<version>\\:
  1. ORION2.EXE from its archive (md5 checked) and ORION2.LE: the bound EXE from the application's own MZ (the one
     whose e_lfanew points at 'LE') up to the debug information, without the DOS/4GW loader in front. IDA's LE
     loader takes this file; the data-page offsets in the LE header count from that MZ.
  2. ORION2.idb from ORION2.LE with IDA55-Py ida55py/create_idb.py --profile watcom32le (1.31's settings).
  3. The symbols: every code symbol of the debug information (kind & 4) at object base + offset (the LE object
     table's bases). Names are the linker symbols, as IDA shows Watcom names (`main_`, `_Bitmap_Width`); a name
     several modules define (Watcom statics: `Update_Fields_`) gets `__<MODULE>` (Update_Fields___COLBLDG), the form
     P6 gave new ones in 1.31; two in one module also get the address.
  4. An IDC on a work copy (IDA55-Py idaw.py --work-dir; the real IDB is never opened) creates a function at every
     symbol no IDA function covers, and at every register-call routine (`Name_`) inside one (ending that function
     there: a split, as P6 did); any other symbol inside a function (`___begtext`, assembly labels) is only named.
     It names them, re-asserts both after the analysis, saves a packed copy and writes a marker; IDA is killed once
     the marker exists.
  5. The copy is exported (ida55_export_function_data.py) and checked: every symbol's name must be at its address.
     A symbol IDA would not make a function at (inside data, a zero-length routine) keeps its name as a label and
     is listed; it does not stop the run.
  6. Swap (unless --no-swap): the unnamed database becomes ORION2.fresh.idb, the named copy ORION2.idb, and
     ORION2.symbols.tsv (every symbol: address, name, module, outcome) and ORION2.version-names.txt are written.
A version that already has ORION2.fresh.idb is skipped (--redo runs it again from the .fresh.idb).

The symbol reader is moo2-source's tools/wdbg.py and tools/le_info.py, imported from the read-only clone
(C:\\claudeprojects\\masteroforion2\\moo2-source); nothing is written there.
Powered by Claude.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Sequence

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT))
MOO2_TOOLS = Path(r"C:\claudeprojects\masteroforion2\moo2-source\tools")
sys.path.insert(0, str(MOO2_TOOLS))

import run_release_name_sync as rs  # noqa: E402
from release_name_sync import plan  # noqa: E402
import le_info  # noqa: E402  (moo2-source)
import wdbg  # noqa: E402  (moo2-source)

DASM_ROOT = Path(r"J:\STU_DASM")
GAMES = Path(r"J:\STU_J\STU-Games\MoO2")
PATCHES = GAMES / "ftp.atari.com patches moo2"
CREATE_IDB = REPO_ROOT.parent.parent / "IDA55-Py" / "ida55py" / "create_idb.py"
OUT = REPO_ROOT / "out" / "moo2-versions"

# version folder -> (where ORION2.EXE comes from: a file, or (zip, member)), md5
VERSIONS: Dict[str, tuple] = {
    "IDA55_MOO2110": (GAMES / "_MoO2-v110 Files" / "ORION2.EXE", "bef5dfc21965"),
    "IDA55_MOO2120": (DASM_ROOT / "IDA55_MOO2120" / "ORION2.EXE", "212fd0303f81"),   # MOO2V12.EXE run on 1.1
    "IDA55_MOO2130": ((PATCHES / "moo2v13.zip", "ORION2.EXE"), "a15258bd05c5"),
    "IDA55_MOO2131D": ((PATCHES / "moo2131d.zip", "ORION2.EXE"), "921969283f9c"),
}


class MoO2VersionError(RuntimeError):
    pass


def md5(data: bytes) -> str:
    """md5 hex of bytes. Powered by Claude."""
    return hashlib.md5(data).hexdigest()


def exe_bytes(version: str) -> bytes:
    """The version's ORION2.EXE, md5-checked. Powered by Claude."""
    src, want = VERSIONS[version]
    if isinstance(src, tuple):
        with zipfile.ZipFile(src[0]) as z:
            data = z.read(src[1])
    else:
        if not src.is_file():
            raise MoO2VersionError(f"{version}: {src} is missing")
        data = src.read_bytes()
    if want and not md5(data).startswith(want):
        raise MoO2VersionError(f"{version}: ORION2.EXE md5 {md5(data)[:12]}, expected {want}")
    return data


def le_image(data: bytes) -> bytes:
    """The application MZ + LE, up to the Watcom debug information. Powered by Claude."""
    mz, _ = le_info.find_le(data)
    dbg_size = int.from_bytes(data[-4:], "little")
    if int.from_bytes(data[-14:-12], "little") != 0x8386:
        raise MoO2VersionError("no Watcom debug information at the end of ORION2.EXE")
    return data[mz:len(data) - dbg_size]


def prepare(version: str) -> Path:
    """ORION2.EXE and ORION2.LE in J:\\STU_DASM\\<version>. Powered by Claude."""
    folder = DASM_ROOT / version
    folder.mkdir(parents=True, exist_ok=True)
    data = exe_bytes(version)
    exe = folder / "ORION2.EXE"
    if not exe.is_file() or exe.read_bytes() != data:
        exe.write_bytes(data)
    le = folder / "ORION2.LE"
    image = le_image(data)
    if not le.is_file() or le.read_bytes() != image:
        le.write_bytes(image)
    print(f"{version}: ORION2.EXE {md5(data)[:12]}, ORION2.LE {len(image)} bytes ({md5(image)[:12]})")
    return le


def symbols(exe: Path) -> List[Dict]:
    """Every code symbol: linear address, IDB name, linker symbol, module. Powered by Claude."""
    g = wdbg.Dbg(str(exe))
    d = g.d
    mz, le = le_info.find_le(d)
    h = le_info.header(d, le)
    bases = {o["n"]: o["base"] for o in le_info.objects(d, le, h)}
    rows = [dict(ea=bases[s["seg"]] + s["off"], symbol=s["name"], module=g.modules[s["mod"]]["name"])
            for s in g.globals if s["kind"] & 4]
    shared = Counter(r["symbol"] for r in rows)
    stems = Counter((r["symbol"], module_stem(r["module"])) for r in rows)
    for r in rows:
        name = r["symbol"]
        if shared[name] > 1:
            name = f"{name}__{module_stem(r['module'])}"
            if stems[(r["symbol"], module_stem(r["module"]))] > 1:
                name = f"{name}_{r['ea']:X}"
        r["name"] = name
    by_ea: Dict[int, Dict] = {}
    for r in sorted(rows, key=lambda r: r["ea"]):      # linker-folded bodies: one address, several names
        if r["ea"] in by_ea:
            by_ea[r["ea"]].setdefault("aliases", []).append(r["name"])
        else:
            by_ea[r["ea"]] = r
    names = Counter(r["name"] for r in by_ea.values())
    if any(v > 1 for v in names.values()):
        raise MoO2VersionError(f"{exe}: names not unique after the module suffix")
    return sorted(by_ea.values(), key=lambda r: r["ea"])


def module_stem(module: str) -> str:
    """COLBLDG from D:\\MOX\\COLBLDG.C (Piethawn function_mesh/p6_plan.py's rule). Powered by Claude."""
    return re.split(r"[\\/]", module)[-1].split(".")[0].upper() or "MOD"


IDC_NAME = re.compile(r"^[A-Za-z_$?@.][A-Za-z0-9_$?@.]*$")


def render_idc(syms: Sequence[Dict], label: str) -> str:
    """The naming IDC. Result lines (ORION2.idb.symbols-result.txt): address, function start there after the
    run (or -), name now. Powered by Claude."""
    mk = "\n".join(f"  mk(0x{s['ea']:X}, {1 if s['symbol'].endswith('_') else 0});" for s in syms)
    nm = "\n".join(f'  nm(0x{s["ea"]:X}, "{s["name"]}");' for s in syms if IDC_NAME.match(s["name"]))
    rp = "\n".join(f"  rp(hr, 0x{s['ea']:X});" for s in syms)
    return f"""#include <idc.idc>
// Generated by Piethawn run_moo2_versions.py ({label}). Powered by Claude.
static mk(ea, split)
{{
  auto f;
  f = GetFunctionAttr(ea, FUNCATTR_START);
  if ( f == ea ) return 0;
  if ( f != BADADDR && !split ) return 0;           // a label inside a routine (___begtext): name only
  if ( f != BADADDR ) SetFunctionEnd(f, ea);
  MakeUnkn(ea, 0);
  MakeCode(ea);
  return MakeFunction(ea, BADADDR);
}}
static nm(ea, name)
{{
  return MakeNameEx(ea, name, SN_NOWARN);
}}
static rp(hr, ea)
{{
  auto f;
  f = GetFunctionAttr(ea, FUNCATTR_START);
  if ( f == ea ) fprintf(hr, "%X\\tfunction\\t%s\\n", ea, Name(ea));
  else fprintf(hr, "%X\\t-\\t%s\\n", ea, Name(ea));
}}
static main()
{{
  auto hr, packed, h;
  Batch(1);
{mk}
  Wait();
{mk}
  Wait();
{nm}
  Wait();
{mk}
{nm}
  hr = fopen(GetIdbPath() + ".symbols-result.txt", "w");
{rp}
  fclose(hr);
  packed = GetIdbPath();
  packed = substr(packed, 0, strlen(packed) - 4) + "{plan.PACKED_SUFFIX}";
  if ( !SaveBase(packed, 0) ) {{ Message("moo2-versions: pack failed\\n"); Batch(0); Exit(3); }}
  h = fopen(GetIdbPath() + "{plan.MARKER}", "w");
  fprintf(h, "symbols={len(syms)}\\npacked=%s\\n", packed);
  fclose(h);
  Batch(0);
  Exit(0);
}}
"""


def create(version: str, le: Path) -> None:
    """ORION2.idb from ORION2.LE (watcom32le), unless it exists. Powered by Claude."""
    if (le.parent / "ORION2.idb").exists():
        return
    code = subprocess.call([sys.executable, "-B", str(CREATE_IDB), "--profile", "watcom32le", str(le)])
    if code != 0 or not (le.parent / "ORION2.idb").is_file():
        raise MoO2VersionError(f"{version}: create_idb.py failed ({code})")


def name_one(version: str, swap: bool, redo: bool) -> None:
    """Steps 1-6 for one version. Powered by Claude."""
    folder = DASM_ROOT / version
    target, fresh = folder / "ORION2.idb", folder / "ORION2.fresh.idb"
    if fresh.exists() and not redo:
        print(f"{version}: done before ({fresh.name} exists); skipped")
        return
    le = prepare(version)
    create(version, le)
    syms = symbols(folder / "ORION2.EXE")
    print(f"{version}: {len(syms)} code symbols (addresses)")
    step = OUT / version
    start = target
    if fresh.exists():
        start = step / "input" / "ORION2.idb"
        start.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(fresh, start)
    result = rs.run_idc(start, render_idc(syms, f"{version} ORION2"), step)
    after = rs.export(result, step / "after")
    funcs = json.loads(after.read_text(encoding="utf-8"))["functions"]
    fstart = {int(f["start_linear"], 16): f["name"] for f in funcs}
    lines = (step / "ORION2.idb.symbols-result.txt").read_text(encoding="latin-1").splitlines() \
        if (step / "ORION2.idb.symbols-result.txt").is_file() else []
    label_names = {int(a, 16): n for a, k, n in (ln.split("\t") for ln in lines)}
    rows, bad, labels = ["address\tname\tsymbol\tmodule\toutcome\taliases"], [], []
    for s in syms:
        if fstart.get(s["ea"]) == s["name"]:
            outcome = "function"
        elif s["ea"] not in fstart and label_names.get(s["ea"]) == s["name"]:
            outcome = "label"
            labels.append(s)
        else:
            outcome = f"WRONG ({fstart.get(s['ea']) or label_names.get(s['ea'])})"
            bad.append(s)
        rows.append(f"{s['ea']:X}\t{s['name']}\t{s['symbol']}\t{s['module']}\t{outcome}\t{' '.join(s.get('aliases', []))}")
    print(f"  check: {len(syms) - len(bad) - len(labels)} functions named, {len(labels)} labels only, "
          f"{len(bad)} wrong; {len(funcs)} functions in the database")
    for s in bad[:15]:
        print(f"    WRONG {s['ea']:X} {s['name']}")
    for s in labels[:15]:
        print(f"    label only {s['ea']:X} {s['name']} ({s['module']})")
    (step / "ORION2.symbols.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    if bad:
        raise MoO2VersionError(f"{version}: {len(bad)} symbols do not have their name; nothing swapped. "
                               f"Result kept: {result}")
    if swap:
        if not fresh.exists():
            shutil.copy2(target, fresh)
        tmp = target.with_name(target.name + ".tmp")
        shutil.copy2(result, tmp)
        tmp.replace(target)
        shutil.copy2(step / "ORION2.symbols.tsv", folder / "ORION2.symbols.tsv")
        (folder / "ORION2.version-names.txt").write_text(
            f"names_from=ORION2.EXE's own Watcom debug symbols (moo2-source tools/wdbg.py)\n"
            f"tool=Piethawn run_moo2_versions.py\ndate={datetime.now().isoformat(timespec='seconds')}\n"
            f"version={version}\nexe_md5={md5((folder / 'ORION2.EXE').read_bytes())}\n"
            f"symbols={len(syms)}\nfunctions_named={len(syms) - len(labels)}\nlabels_only={len(labels)}\n"
            f"functions_in_database={len(funcs)}\n"
            + "".join(f"label_only={s['ea']:X} {s['name']} ({s['module']})\n" for s in labels), encoding="utf-8")
        print(f"  swapped: {target} (unnamed original kept as {fresh.name})")


def main(argv: Sequence[str] | None = None) -> int:
    """CLI. Powered by Claude."""
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", nargs="+", default=list(VERSIONS),
                   choices=list(VERSIONS))
    p.add_argument("--no-swap", action="store_true")
    p.add_argument("--redo", action="store_true")
    args = p.parse_args(argv)
    for v in args.version:
        name_one(v, not args.no_swap, args.redo)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (MoO2VersionError, rs.ReleaseSyncError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(3)
