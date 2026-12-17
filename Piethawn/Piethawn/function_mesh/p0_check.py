"""P0 check: the registry is right and every address converter round-trips over every address the tools wrote.

For each binary in function_mesh/registry.json:
  registry    the EXE exists and has the recorded sha256; every listed evidence file exists
  layout      the EXE parses (MZ+VROOMM or LE); the Ghidra flat map matches the EXE's own overlay stubs
  ida         every chunk of the IDA dump: address -> file offset -> address, and its dumped bytes against the EXE
  ghidra      every functions.tsv start: round trip, and 16 bytes of the flattened EXE against the original
  map         every TLINK public: round trip, and whether it lands on an IDA / Ghidra function start
  debug       (OR2) every code / function debug symbol: round trip
Byte agreement is never 100%: relocated segment words differ (IDA rebases to 0x1000; overlay code stores segment-table
offsets that the flattener and IDA replace). A low score means a wrong conversion, not a relocation.

  python -I function_mesh/p0_check.py [--out out/function-mesh]
Writes p0-address-check.json and .md; exits 1 if a hash is wrong or any round trip fails."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from function_mesh.addr import (GhidraFlat, IdaLe, IdaMz, IdaMzNamed, LeLinear, TlinkMap, WatcomDebug,  # noqa: E402
                                is_named, key)
from function_mesh.exe_layout import load_layout  # noqa: E402

REGISTRY = ROOT / "function_mesh" / "registry.json"
EVIDENCE_KEYS = ("idb", "ida_dump", "ghidra_functions", "ghidra_flat_map", "linker_map", "debug_symbols")
MAP_PUBLIC = re.compile(r"^\s*([0-9A-F]{4}):([0-9A-F]{4})\s+(Abs|idle)?\s*(\S+)\s*$")
# TLINK prints one flag per public, and "idle" (never referenced) wins over "Abs": the Borland startup's absolute
# symbols lose their "Abs" when nothing uses them (Abs in MAGIC.MAP, idle in WIZARDS.MAP and the moo1_130 maps).
# They are values (__AHSHIFT = 12, __AHINCR = 1000h), not code, so they are known by name too.
MAP_ABSOLUTES = frozenset({"__AHSHIFT", "__AHINCR", "__setargv__", "__setenvp__"})
DEBUG_SYMBOL = re.compile(r"^\s+(code|function) \(\d+ bytes\) (\S+)\s*\n\s+Address: ([0-9A-Fa-f]{2}:[0-9A-Fa-f]{8})",
                          re.MULTILINE)


def resolve(path: Optional[str]) -> Optional[Path]:
    """A registry path, relative ones against the Piethawn root."""
    if not path:
        return None
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


def sha256(path: Path) -> str:
    """sha256 of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def agreement(a: bytes, b: bytes) -> float:
    """Fraction of positions where two byte strings agree."""
    n = min(len(a), len(b))
    return sum(1 for i in range(n) if a[i] == b[i]) / n if n else 0.0


def buckets(scores: List[float]) -> Dict[str, int]:
    """Count byte-agreement scores as >=0.9 / 0.5-0.9 / <0.5."""
    return {">=0.9": sum(s >= 0.9 for s in scores), "0.5-0.9": sum(0.5 <= s < 0.9 for s in scores),
            "<0.5": sum(s < 0.5 for s in scores)}


def round_trip(conv, text: str):
    """(file offset, None) if text -> file -> text keeps the location, else (None, why)."""
    try:
        off = conv.to_file(text)
        back = conv.from_file(off)
    except ValueError as e:
        return None, str(e)
    if conv.norm(back) != conv.norm(text):
        return None, f"{text} -> {off:#x} -> {back}"
    return off, None


def read_tsv_starts(path: Path) -> List[Dict[str, str]]:
    """Rows of a Ghidra functions.tsv (entry, name, ...)."""
    rows = []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    head = lines[0].split("\t")
    for line in lines[1:]:
        if line.strip():
            rows.append(dict(zip(head, line.split("\t"))))
    return rows


def read_map_publics(path: Path) -> List[Dict[str, str]]:
    """Publics by Value of a TLINK .MAP, without absolute symbols."""
    out, inside = [], False
    for line in path.read_text(encoding="latin-1").splitlines():
        if "Publics by Value" in line:
            inside = True
            continue
        if inside:
            m = MAP_PUBLIC.match(line)
            if m and m.group(3) != "Abs" and m.group(4) not in MAP_ABSOLUTES:
                out.append({"addr": f"{m.group(1)}:{m.group(2)}", "name": m.group(4)})
            elif line.strip() and not m and out:
                break
    return out


def ida_converter(layout, dump: Dict, exe_path: Path):
    """The IDA converter for a dump: LE, MZ with selectors shown, or MZ with segment names shown."""
    if layout.kind == "le":
        return IdaLe(layout, dump["segments"])
    if is_named(dump["segments"][0]["start"]):
        import borland_ovrinfo_dump
        table = borland_ovrinfo_dump.inspect_exe(exe_path)["borland_ovrinfo"]["segtable"]["entries"]
        return IdaMzNamed(layout, dump["segments"], table)
    return IdaMz(layout, dump["segments"])


def flat_header(flat_exe: bytes) -> int:
    """Header size of the flattened MZ (its image starts at flat linear 0)."""
    return struct.unpack_from("<H", flat_exe, 8)[0] * 16


def check_binary(code: str, entry: Dict) -> Dict:
    """All P0 checks for one binary."""
    rep: Dict = {"binary": code, "exe": entry["exe"], "problems": [], "notes": []}
    exe_path = resolve(entry["path"])
    if not exe_path.is_file():
        rep["problems"].append(f"EXE missing: {exe_path}")
        return rep
    got = sha256(exe_path)
    rep["sha256_ok"] = got == entry["sha256"]
    if not rep["sha256_ok"]:
        rep["problems"].append(f"sha256 {got} != registry {entry['sha256']}")
    rep["missing_evidence"] = [f"{k}: {entry[k]}" for k in EVIDENCE_KEYS
                               if entry.get(k) and not resolve(entry[k]).exists()]

    layout = load_layout(exe_path)
    exe = layout.data
    rep["format"] = layout.kind
    if layout.kind != entry["format"]:
        rep["problems"].append(f"format {layout.kind} != registry {entry['format']}")
    if layout.kind == "mz-fbov":
        rep["layout"] = {"header": layout.hdr, "image_bytes": layout.image_size, "overlays": len(layout.overlays),
                         "overlay_bytes": layout.ovl_size}
    else:
        rep["layout"] = {"objects": [{"n": o.n, "base": f"{o.base:#x}", "vsize": f"{o.vsize:#x}"}
                                     for o in layout.objects]}

    ida_starts, ghidra_starts = set(), set()

    # IDA dump
    dump_path = resolve(entry.get("ida_dump"))
    if dump_path and dump_path.is_file():
        dump = json.loads(dump_path.read_text(encoding="utf-8"))
        conv = ida_converter(layout, dump, exe_path)
        rep["ida_input"] = {k: dump["meta"].get(k) for k in ("input_file", "input_file_path", "input_md5")}
        md5 = hashlib.md5(exe).hexdigest().upper()
        if dump["meta"].get("input_md5") and dump["meta"]["input_md5"].upper() != md5:
            rep["notes"].append(f"IDB input MD5 {dump['meta']['input_md5']} is not this EXE's ({md5}); "
                                "see the IDA byte agreement for how far they differ")
        fails, scores, thunk_scores, worst = [], [], [], []
        relocs = layout.reloc_file_offsets() if layout.kind == "mz-fbov" else None
        real_diffs: List[str] = []               # bytes that differ outside relocation slots (MZ only)
        compared = 0
        chunks = 0
        for fn in dump["functions"]:
            # IDA's loader rewrites each 5-byte INT 3Fh overlay thunk in stubNNN to JMP FAR: scored apart
            is_thunk = fn["segment"].startswith("stub")
            for ch in fn.get("chunks") or [{"start": fn["start_ea"], "bytes": ""}]:
                chunks += 1
                off, why = round_trip(conv, ch["start"])
                if off is None:
                    fails.append(f"{fn['name']} {ch['start']}: {why}")
                    continue
                if ch["start"] == fn["start_ea"]:
                    ida_starts.add(off)
                raw = bytes.fromhex(ch.get("bytes") or "")
                if raw:
                    s = agreement(raw, exe[off:off + len(raw)])
                    if is_thunk:
                        thunk_scores.append(s)
                        continue
                    scores.append(s)
                    if s < 0.5:
                        worst.append(f"{fn['name']} {ch['start']} -> {off:#x}: {s:.2f}")
                    if relocs is not None:
                        for i, b in enumerate(raw):
                            if off + i in relocs:
                                continue
                            compared += 1
                            if off + i < len(exe) and exe[off + i] != b:
                                real_diffs.append(f"{fn['name']} {ch['start']}+{i:X} (file {off + i:#x}): "
                                                  f"IDB {b:02X}, EXE {exe[off + i]:02X}")
        rep["ida"] = {"functions": len(dump["functions"]), "chunks": chunks, "round_trip_failures": len(fails),
                      "byte_agreement": buckets(scores), "stub_thunks": len(thunk_scores),
                      "examples": fails[:10], "low_agreement": worst[:10]}
        if relocs is not None:
            rep["ida"]["bytes_outside_relocations"] = {"compared": compared, "differ": len(real_diffs)}
            rep["ida"]["byte_differences"] = real_diffs[:40]
        if fails:
            rep["problems"].append(f"IDA: {len(fails)} round-trip failures")
    elif layout.kind == "mz-fbov":
        rep["notes"].append("no IDA dump yet (P1)")

    # Ghidra functions.tsv
    gpath, mpath = resolve(entry.get("ghidra_functions")), resolve(entry.get("ghidra_flat_map"))
    if gpath and gpath.is_file() and mpath and mpath.is_file():
        flat_map = json.loads(mpath.read_text(encoding="utf-8"))
        conv = GhidraFlat(layout, flat_map)
        flat_path = mpath.with_name(mpath.name.replace("_map.json", ".EXE"))
        flat = flat_path.read_bytes() if flat_path.is_file() else b""
        fhdr = flat_header(flat) if flat else 0
        fails, scores, worst, rows = [], [], [], read_tsv_starts(gpath)
        for row in rows:
            addr = row["entry"]
            off, why = round_trip(conv, addr)
            if off is None:
                fails.append(f"{row.get('name')} {addr}: {why}")
                continue
            ghidra_starts.add(off)
            if flat:
                sel, o = (int(x, 16) for x in addr.split(":"))
                fo = fhdr + (sel - 0x1000) * 16 + o
                s = agreement(flat[fo:fo + 16], exe[off:off + 16])
                scores.append(s)
                if s < 0.5:
                    worst.append(f"{row.get('name')} {addr} -> {off:#x}: {s:.2f}")
        rep["ghidra"] = {"functions": len(rows), "round_trip_failures": len(fails),
                         "flat_vs_original_16_bytes": buckets(scores) if flat else "flat EXE missing",
                         "examples": fails[:10], "low_agreement": worst[:10]}
        if fails:
            rep["problems"].append(f"Ghidra: {len(fails)} round-trip failures")

    # TLINK map
    lpath = resolve(entry.get("linker_map"))
    if lpath and lpath.is_file() and layout.kind == "mz-fbov":
        conv = TlinkMap(layout)
        pubs = read_map_publics(lpath)
        fails, on_ida, on_ghidra, ovl, ovl_on = [], 0, 0, 0, 0
        for p in pubs:
            off, why = round_trip(conv, p["addr"])
            if off is None:
                fails.append(f"{p['name']} {p['addr']}: {why}")
                continue
            on_ida += off in ida_starts
            on_ghidra += off in ghidra_starts
            if conv.to_loc(p["addr"])[0] == "ovl":
                ovl += 1
                ovl_on += off in (ida_starts or ghidra_starts)
        rep["map"] = {"publics": len(pubs), "convert_failures": len(fails), "on_ida_start": on_ida,
                      "on_ghidra_start": on_ghidra, "overlay_publics": ovl,
                      "overlay_publics_on_a_function_start": ovl_on, "examples": fails[:10]}
        # data publics (DGROUP) do not round-trip through code; only overlay failures are problems
        if ovl != ovl_on:
            rep["problems"].append(f"map: {ovl - ovl_on} overlay publics not on a function start")

    if ida_starts and ghidra_starts:
        rep["ida_vs_ghidra_starts"] = {"both": len(ida_starts & ghidra_starts),
                                       "ida_only": len(ida_starts - ghidra_starts),
                                       "ghidra_only": len(ghidra_starts - ida_starts)}

    # MoO2 debug symbols
    spath = resolve(entry.get("debug_symbols"))
    if spath and spath.is_file() and layout.kind == "le":
        conv, lin = WatcomDebug(layout), LeLinear(layout)
        text = spath.read_text(encoding="utf-8", errors="replace")
        syms = DEBUG_SYMBOL.findall(text)
        fails, sample = [], []
        for kind, name, addr in syms:
            off, why = round_trip(conv, addr)
            if off is None:
                fails.append(f"{kind} {name} {addr}: {why}")
                continue
            if lin.from_file(off) != addr.split(":")[1].upper():
                fails.append(f"{name}: linear form disagrees")
            if len(sample) < 5:
                sample.append(f"{name} {addr} -> {key(code, off)}")
        rep["debug"] = {"code_symbols": len(syms), "round_trip_failures": len(fails), "examples": fails[:10],
                        "sample": sample}
        if fails:
            rep["problems"].append(f"debug symbols: {len(fails)} round-trip failures")
    return rep


def write_md(reports: List[Dict], path: Path) -> None:
    """Human summary of the JSON report."""
    out = ["# P0 address check", "", "Generated by `function_mesh/p0_check.py`. See FUNCTION_MESH_PLAN.md, P0.", ""]
    for r in reports:
        out.append(f"## {r['binary']} ({r['exe']})")
        out.append("")
        out.append(f"- sha256 matches registry: {r.get('sha256_ok')}")
        out.append(f"- layout: `{json.dumps(r.get('layout'))}`")
        for k in ("ida", "ghidra", "map", "ida_vs_ghidra_starts", "debug"):
            if k in r:
                v = {kk: vv for kk, vv in r[k].items() if kk not in ("examples", "low_agreement", "sample")} \
                    if isinstance(r[k], dict) else r[k]
                out.append(f"- {k}: `{json.dumps(v)}`")
        if r.get("missing_evidence"):
            out.append(f"- missing evidence files: {', '.join(r['missing_evidence'])}")
        for n in r["notes"]:
            out.append(f"- note: {n}")
        out.append(f"- **problems**: {'; '.join(r['problems']) if r['problems'] else 'none'}")
        out.append("")
    path.write_text("\n".join(out), encoding="utf-8")


def main(argv=None) -> int:
    """Run every check, write the reports, return 1 on any problem."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(ROOT / "out" / "function-mesh"))
    ap.add_argument("--only", nargs="*", help="binary codes to check (default: all)")
    args = ap.parse_args(argv)
    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    reports = [check_binary(c, e) for c, e in reg["binaries"].items() if not args.only or c in args.only]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "p0-address-check.json").write_text(json.dumps(reports, indent=1), encoding="utf-8")
    write_md(reports, out / "p0-address-check.md")
    bad = 0
    for r in reports:
        status = "; ".join(r["problems"]) or "ok"
        bad += bool(r["problems"])
        print(f"{r['binary']:4} {r['exe']:12} {status}")
    print(f"wrote {out / 'p0-address-check.md'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
