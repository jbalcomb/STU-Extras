"""Plan and IDC for copying functions and names by address from the named 1.31 database to a release database patched
in place over 1.31 (1.31 itself, 1.40n, 1.50.00, 1.51.00, 1.52.03, 1.60.00). Addresses are mapped per segment
(AddressMap): WIZARDS.EXE overlays that changed size move every later overlay in IDA's address space.

For every function of the source (the named 1.31 database) the IDC:
  1. clears the way: a target function that covers one of the source function's chunks but starts elsewhere is cut
     back to where the chunk starts (or its tail is removed), and target functions that start inside the chunk are
     deleted;
  2. creates the function (start, end) if the target has none there, or corrects its end, and adds its tails;
  3. gives it the source name (a name already used elsewhere in the target is cleared there first); IDA's automatic
     names (sub_XXXX) are not copied;
  4. compares the code with the reference (1.31) by a checksum over the same byte ranges, and gives a function whose
     bytes differ a repeatable function comment: "<release>: code differs from 1.31".
Then it waits for the analysis, saves a packed copy under a new name (SaveBase to a new name; SaveBase("") would
leave the .idb at 0 bytes until IDA closes, and IDA does not close cleanly from every shell), and writes a marker.
Powered by Claude."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

MARKER = ".release-names-done.txt"
CHANGED = ".release-names-changed.txt"
PACKED_SUFFIX = "-named.idb"
AUTO_NAME = re.compile(r"^(sub|loc|locret|unk|byte|word|dword|off|seg|algn|stru|asc)_[0-9A-Fa-f]+$")
IDC_NAME = re.compile(r"^[A-Za-z_$?@.][A-Za-z0-9_$?@.]*$")


@dataclass(frozen=True)
class Function:
    """One function: linear start/end, name, chunks [(start, end, bytes_hex)] (the first is the main one).
    Powered by Claude."""
    start: int
    end: int
    name: str
    chunks: Tuple[Tuple[int, int, str], ...]


def linear(ea: str) -> int:
    """IDA's '1000:1BD3' (paragraph:offset) or '0:00013F21' (linear) address as a linear address. Powered by Claude."""
    seg, off = ea.split(":")
    return int(seg, 16) * 16 + int(off, 16)


def load_functions(path: Path) -> List[Function]:
    """Functions of an ida55_export_function_data.py JSON, in address order. Powered by Claude."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []

    def at(rec, linear_key, ida_key):
        """rec[linear_key] (hex) when the dump has it (a segment-name address like 'seg000:0163' cannot be converted
        without the segment table), else rec[ida_key] converted. Powered by Claude."""
        lin = rec.get(linear_key)
        return int(lin, 16) if lin else linear(rec[ida_key])

    for f in data["functions"]:
        start = at(f, "start_linear", "start_ea")
        end = at(f, "end_linear", "end_ea")
        chunks = tuple((at(c, "start_linear", "start"), at(c, "end_linear", "end"), c.get("bytes", ""))
                       for c in f.get("chunks", [])) or ((start, end, f.get("bytes_hex", "")),)
        out.append(Function(start, end, f["name"], chunks))
    return sorted(out, key=lambda f: f.start)


def checksum(byte_hex: str, acc: int = 0) -> int:
    """The IDC's checksum: acc = (acc * 31 + byte) & 0x7FFFFFFF over the bytes. Powered by Claude."""
    for i in range(0, len(byte_hex), 2):
        acc = (acc * 31 + int(byte_hex[i:i + 2], 16)) & 0x7FFFFFFF
    return acc


def function_checksum(f: Function) -> int:
    """Checksum over all chunks, in order. Powered by Claude."""
    acc = 0
    for _, _, b in f.chunks:
        acc = checksum(b, acc)
    return acc


def copies_name(name: str) -> bool:
    """A name worth copying: not one of IDA's automatic names, and valid in an IDC string. Powered by Claude."""
    return bool(name) and not AUTO_NAME.match(name) and IDC_NAME.match(name) is not None


HELPERS = r"""
static prep(fs, cs, ce)
{
  auto g, c, f;
  g = GetFunctionAttr(cs, FUNCATTR_START);
  if ( g != BADADDR && g != fs )
  {
    c = GetFchunkAttr(cs, FUNCATTR_START);
    if ( c == g && g < cs ) SetFunctionEnd(g, cs);
    else if ( c == g ) DelFunction(g);
    else RemoveFchunk(g, cs);
  }
  f = NextFunction(cs);
  while ( f != BADADDR && f < ce )
  {
    if ( f != fs ) DelFunction(f);
    f = NextFunction(f);
  }
}

static mk(fs, fe)
{
  if ( GetFunctionAttr(fs, FUNCATTR_START) != fs )
  {
    if ( !MakeFunction(fs, fe) )
    {
      MakeUnknown(fs, fe - fs, 0);
      MakeCode(fs);
      MakeFunction(fs, fe);
    }
  }
  else if ( GetFunctionAttr(fs, FUNCATTR_END) != fe )
    SetFunctionEnd(fs, fe);
  if ( GetFunctionAttr(fs, FUNCATTR_START) != fs ) { Message("release-names: no function at %a\n", fs); return 0; }
  return 1;
}

static tail(fs, cs, ce)
{
  if ( GetFunctionAttr(cs, FUNCATTR_START) == fs ) return 1;
  if ( !AppendFchunk(fs, cs, ce) )
  {
    MakeUnknown(cs, ce - cs, 0);
    MakeCode(cs);
    if ( !AppendFchunk(fs, cs, ce) ) { Message("release-names: no tail %a for %a\n", cs, fs); return 0; }
  }
  return 1;
}

static nm(fs, name)
{
  auto old;
  old = LocByName(name);
  if ( old != BADADDR && old != fs ) MakeNameEx(old, "", SN_NOWARN);
  if ( !MakeNameEx(fs, name, SN_NOWARN) ) { Message("release-names: cannot name %a %s\n", fs, name); return 0; }
  return 1;
}

static csum(cs, ce, acc)
{
  auto ea;
  for ( ea = cs; ea < ce; ea = ea + 1 ) acc = (acc * 31 + Byte(ea)) & 0x7FFFFFFF;
  return acc;
}
"""


MARK_TEXT = {"code": "code differs from 1.31",
             "relocations": "relocations differ from 1.31 (same bytes in the EXE file)",
             "operands": "same instructions as 1.31, other operands (constants or addresses)"}


def render_idc(source: Sequence[Function], reference: Dict[int, int], release: str, label: str,
               comment: str = "", marked: Optional[Dict[int, str]] = None) -> str:
    """The batch IDC. reference: start -> expected checksum (1.31 code); a function missing from it is not compared.
    marked: start -> "code" / "relocations", decided from the EXE files (exe_layout.compare); when given it replaces
    the checksum check, which compares IDA's bytes (relocated with IDA's own segment paragraphs, overlay stubs
    rewritten). Powered by Claude."""
    prep, make, tails, names, checks = [], [], [], [], []
    if marked is not None:
        for start, kind in sorted(marked.items()):
            checks.append(f'  SetFunctionCmt(0x{start:X}, "{release}: {MARK_TEXT[kind]}", 1); changed = changed + 1; '
                          f'fprintf(hc, "%X\\n", 0x{start:X});')
        reference = {}
    for f in source:
        for cs, ce, _ in f.chunks:
            prep.append(f"  prep(0x{f.start:X}, 0x{cs:X}, 0x{ce:X});")
        make.append(f"  made = made + mk(0x{f.start:X}, 0x{f.end:X});")
        for cs, ce, _ in f.chunks[1:]:
            tails.append(f"  tails = tails + tail(0x{f.start:X}, 0x{cs:X}, 0x{ce:X});")
        if copies_name(f.name):
            names.append(f'  named = named + nm(0x{f.start:X}, "{f.name}");')
        if f.start in reference:
            parts = "".join(f"  c = csum(0x{cs:X}, 0x{ce:X}, c);\n" for cs, ce, _ in f.chunks)
            checks.append(f"  c = 0;\n{parts}  if ( c != {reference[f.start]} ) "
                          f'{{ SetFunctionCmt(0x{f.start:X}, "{comment or release + ": code differs from 1.31"}", 1); changed = changed + 1; '
                          f'fprintf(hc, "%X\\n", 0x{f.start:X}); }}')
    # IDA's analysis can fold a function that is entered partway into its neighbour (Borland's LUDIV@ into LDIV@)
    # back into that neighbour: re-assert every function after the analysis, and once more just before the save.
    again = [line.replace("made = made + mk(", "remade = remade + mk(") for line in make]
    # a function the patch broke may only exist after the re-assert passes, so name once more at the end; "named"
    # counts that last pass
    first_names = [line.replace("named = named + nm(", "named0 = named0 + nm(") for line in names]
    body = "\n".join(prep + make + ["  Wait();"] + tails + ["  Wait();"] + first_names + again + ["  Wait();"]
                     + again + names + checks)
    return f"""#include <idc.idc>
// Generated by Piethawn release_name_sync/plan.py ({label}). Powered by Claude.
{HELPERS}
static main()
{{
  auto made, remade, tails, named0, named, changed, c, packed, h, hc;
  made = 0; remade = 0; tails = 0; named0 = 0; named = 0; changed = 0;
  Batch(1);
  hc = fopen(GetIdbPath() + "{CHANGED}", "w");   // starts of the functions whose code differs from 1.31
{body}
  fclose(hc);
  Wait();
  packed = GetIdbPath();
  packed = substr(packed, 0, strlen(packed) - 4) + "{PACKED_SUFFIX}";
  if ( !SaveBase(packed, 0) ) {{ Message("release-names: pack failed\\n"); Batch(0); Exit(3); }}
  h = fopen(GetIdbPath() + "{MARKER}", "w");
  fprintf(h, "functions={len(source)}\\nmade=%d\\ntails={sum(len(f.chunks) - 1 for f in source)}\\ntails_ok=%d\\n"
             "names={len(names)}\\nnamed=%d\\ncompared={len(checks)}\\nchanged=%d\\npacked=%s\\n",
          made, tails, named, changed, packed);
  fclose(h);
  Batch(0);
  Exit(0);
}}
"""


@dataclass
class Verify:
    """Result of comparing the renamed database with the source. Powered by Claude."""
    missing: List[Function]                 # no function starts there, and none covers the start
    wrong_name: List[Tuple[Function, str]]  # (source, name in the result)
    wrong_end: List[Tuple[Function, int]]
    changed: List[Function]                 # code differs from the reference
    extra: int                              # result functions the source does not have
    absorbed: List[Tuple[Function, Function]] = None   # (source, result function covering its start)

    @property
    def ok(self) -> bool:
        """Every source function is there with its name, or was absorbed by IDA's analysis into the function before
        it (Borland's N_LUDIV@ falls into LUDIV@; the name stays as a label). Powered by Claude."""
        return not self.missing and not self.wrong_name


def verify(source: Sequence[Function], result: Sequence[Function], reference: Dict[int, int]) -> Verify:
    """Compare. "changed" is only judged where the result has the source's byte ranges (when IDA's analysis split
    a function differently, the IDC's own check over the source ranges is the authority: changed_starts()).
    Powered by Claude."""
    by_start = {f.start: f for f in result}
    missing, wrong_name, wrong_end, changed, absorbed = [], [], [], [], []

    def covering(ea):
        """The result function whose chunks contain ea. Powered by Claude."""
        return next((r for r in result if any(a <= ea < b for a, b, _ in r.chunks)), None)

    for f in source:
        r = by_start.get(f.start)
        if r is None:
            owner = covering(f.start)
            (absorbed.append((f, owner)) if owner else missing.append(f))
            continue
        if copies_name(f.name) and r.name != f.name:
            wrong_name.append((f, r.name))
        if r.end != f.end:
            wrong_end.append((f, r.end))
        same_ranges = [(a, b) for a, b, _ in r.chunks] == [(a, b) for a, b, _ in f.chunks]
        if same_ranges and f.start in reference and function_checksum(r) != reference[f.start]:
            changed.append(r)
    starts = {f.start for f in source}
    return Verify(missing, wrong_name, wrong_end, changed, sum(1 for f in result if f.start not in starts), absorbed)


FAR_CALL, FAR_JMP, NOP = 0x9A, 0xEA, 0x90


def classify(old: bytes, new: bytes) -> Tuple[str, float]:
    """How a function's code changed in a release patched in place: (kind, similarity to 1.31).
      replaced  - the slot is NOP fill, or a far call / jump to new code followed by NOP fill
      patched   - still mostly 1.31's code (similarity >= 0.5)
      rewritten - other code in the slot
    Powered by Claude."""
    import difflib
    ratio = difflib.SequenceMatcher(None, old, new, autojunk=False).ratio() if old and new else 0.0
    if new and (new.count(NOP) >= 0.9 * len(new)
                or (new[0] in (FAR_CALL, FAR_JMP) and new[5:].count(NOP) >= 0.8 * max(1, len(new) - 5))
                or (len(new) == 5 and new[0] in (FAR_CALL, FAR_JMP) and ratio < 0.5)):
        return "replaced", ratio
    return ("patched" if ratio >= 0.5 else "rewritten"), ratio


def changed_starts(path: Path) -> List[int]:
    """The IDC's list of functions whose code differs from 1.31 (hex starts, one per line). Powered by Claude."""
    return [int(line, 16) for line in Path(path).read_text(encoding="ascii").split()] if Path(path).is_file() else []


def reference_checksums(functions: Sequence[Function]) -> Dict[int, int]:
    """start -> checksum, for the reference (1.31) code. Powered by Claude."""
    return {f.start: function_checksum(f) for f in functions}


# --- 1.31 address -> release address -----------------------------------------------------------------------------
# IDA lays WIZARDS.EXE's overlays end to end. When a release grows or shrinks one overlay (1.52.03, 1.60.00), every
# later overlay starts at another linear address in IDA, although its code did not move inside the overlay (the game
# loads overlays by number). So addresses are mapped per segment: by the segment's own shift when the segment kept
# its size, and by aligning the segment's code with 1.31's when it did not.

MIN_SIMILARITY = 0.5   # a 1.31 function matches a release function in a resized segment at this byte similarity


@dataclass(frozen=True)
class Segment:
    """One IDA segment: name and linear [start, end). Powered by Claude."""
    name: str
    start: int
    end: int


def load_segments(path: Path) -> List[Segment]:
    """Segments of a functions export, in address order. Powered by Claude."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return sorted((Segment(s["name"], int(s["start_linear"], 16), int(s["end_linear"], 16))
                   for s in data["segments"]), key=lambda s: s.start)


def code(f: Function) -> bytes:
    """All chunks' bytes, in order. Powered by Claude."""
    return bytes.fromhex("".join(c[2] for c in f.chunks))


def align_functions(old: Sequence[Function], new: Sequence[Function], old_base: int, new_base: int) -> Dict[int, Function]:
    """1.31 function start -> release function, for one segment that changed size. The functions keep their order;
    a pair counts when its bytes are at least MIN_SIMILARITY alike. Dynamic programming over both lists maximises the
    total similarity; among equal totals the pair whose offset in the segment moved least wins. Powered by Claude."""
    import difflib
    n, m = len(old), len(new)
    oc, nc = [code(f) for f in old], [code(f) for f in new]

    def score(i, j):
        """Similarity of old[i] and new[j], or None. Powered by Claude."""
        if not oc[i] or not nc[j]:
            return None
        r = difflib.SequenceMatcher(None, oc[i], nc[j], autojunk=False).ratio()
        if r < MIN_SIMILARITY:
            return None
        moved = abs((new[j].start - new_base) - (old[i].start - old_base))
        return r - moved * 1e-7

    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    take = [[0] * (m + 1) for _ in range(n + 1)]       # 0 skip old, 1 skip new, 2 pair
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            best[i][j], take[i][j] = (best[i + 1][j], 0) if best[i + 1][j] >= best[i][j + 1] else (best[i][j + 1], 1)
            sc = score(i, j)
            if sc is not None and sc + best[i + 1][j + 1] > best[i][j]:
                best[i][j], take[i][j] = sc + best[i + 1][j + 1], 2
    out, i, j = {}, 0, 0
    while i < n and j < m:
        t = take[i][j]
        if t == 2:
            out[old[i].start] = new[j]
            i, j = i + 1, j + 1
        elif t == 0:
            i += 1
        else:
            j += 1
    return out


class AddressMap:
    """1.31 linear address -> release linear address. Segments must match by count and name.
    How an address was mapped: "same" (nothing moved), "segment-shifted" (the segment moved and kept its size: same
    offset inside it), "matched" (the segment changed size: the 1.31 function was matched to a function IDA found in
    the release by order and bytes). Powered by Claude."""

    def __init__(self, ref_segs: Sequence[Segment], rel_segs: Sequence[Segment],
                 ref_fns: Sequence[Function], rel_fns: Sequence[Function]):
        if [s.name for s in ref_segs] != [s.name for s in rel_segs]:
            raise ValueError("the release's segments do not match 1.31's by count and name")
        self.ref_segs, self.rel_segs = list(ref_segs), list(rel_segs)
        self.matches: Dict[int, Dict[int, Function]] = {}     # resized segment index -> {1.31 start: release fn}
        self.unmatched: Dict[int, List[Function]] = {}        # resized segment index -> 1.31 functions not matched
        for i, (a, b) in enumerate(zip(ref_segs, rel_segs)):
            if a.end - a.start != b.end - b.start:
                old = [f for f in ref_fns if a.start <= f.start < a.end]
                new = [f for f in rel_fns if b.start <= f.start < b.end]
                self.matches[i] = align_functions(old, new, a.start, b.start)
                self.unmatched[i] = [f for f in old if f.start not in self.matches[i]]
        self._starts = [s.start for s in self.ref_segs]

    def resized(self) -> List[Tuple[Segment, Segment]]:
        """(1.31, release) segments whose size differs. Powered by Claude."""
        return [(self.ref_segs[i], self.rel_segs[i]) for i in sorted(self.matches)]

    def moved(self) -> List[Tuple[Segment, Segment]]:
        """(1.31, release) segments that start elsewhere. Powered by Claude."""
        return [(a, b) for a, b in zip(self.ref_segs, self.rel_segs) if a.start != b.start]

    def segment_index(self, ea: int) -> Optional[int]:
        """Index of the 1.31 segment holding ea. Powered by Claude."""
        import bisect
        i = bisect.bisect_right(self._starts, ea) - 1
        return i if i >= 0 and ea < self.ref_segs[i].end else None

    def map(self, ea: int) -> Optional[Tuple[int, str]]:
        """(release address, how), or None when the address cannot be placed. In a resized segment only addresses
        inside a matched 1.31 function's main range can be placed. Powered by Claude."""
        i = self.segment_index(ea)
        if i is None:
            return None
        a, b = self.ref_segs[i], self.rel_segs[i]
        if i not in self.matches:
            return b.start + ea - a.start, ("same" if a.start == b.start else "segment-shifted")
        g = self.matches[i].get(ea)
        return (g.start, "matched") if g else None

    def matched_function(self, ea: int) -> Optional[Function]:
        """The release function matched to the 1.31 function starting at ea (resized segments only). Powered by Claude."""
        i = self.segment_index(ea)
        return self.matches.get(i, {}).get(ea) if i is not None else None


def translate(source: Sequence[Function], amap: AddressMap):
    """The source functions at their release addresses.
    Returns (functions, old_of {release start: 1.31 start}, how {1.31 start: how}, unplaced [1.31 functions]).
    A function in a segment that kept its size keeps its offset in the segment (all chunks). A function in a resized
    segment takes the matched release function's ranges. A function is unplaced when it, or one of its tails, cannot
    be mapped, or when it would land on a start another function already took. Powered by Claude."""
    out, old_of, how, unplaced = [], {}, {}, []
    order = ("matched", "segment-shifted", "same")
    for f in source:
        m = amap.matched_function(f.start)
        if m is not None:
            g, kinds = Function(m.start, m.end, f.name, m.chunks), ["matched"]
        else:
            chunks, kinds = [], []
            for cs, ce, data in f.chunks:
                s = amap.map(cs)
                e = amap.map(ce - 1)
                if s is None or s[1] == "matched" or e is None or e[1] != s[1] or e[0] - s[0] != ce - 1 - cs:
                    break
                chunks.append((s[0], s[0] + ce - cs, data))
                kinds.append(s[1])
            if len(chunks) != len(f.chunks):
                unplaced.append(f)
                continue
            g = Function(chunks[0][0], chunks[0][1], f.name, tuple(chunks))
        if g.start in old_of:
            unplaced.append(f)
            continue
        out.append(g)
        old_of[g.start] = f.start
        how[f.start] = min(kinds, key=order.index)
    return out, old_of, how, unplaced
