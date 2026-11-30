"""The batch IDC that gives a database its library functions' compiler names (Part 0). For each table row:
  function: end the function IDA folded it into at this address (logged as trimmed), create the function when
            none starts there, give it the name (the name is cleared first wherever else
            it is; each such case is logged), mark it a library function (FUNC_LIB), and put its aliases in a
            repeatable comment;
  label:    give the address the name (no function).
Then it writes <idb>.library-names-result.txt (address, name now, function start there) and
<idb>.library-names-cleared.txt (names it took from other addresses; functions it ended at a second entry point,
"trimmed"; shared bodies it made functions of their own, "split"), saves a packed copy under a new name and
writes the marker, like release_name_sync/plan.py. Powered by Claude."""

from __future__ import annotations

from typing import Dict, List

from release_name_sync import plan

RESULT = ".library-names-result.txt"
CLEARED = ".library-names-cleared.txt"

HELPERS = r"""
static put(ea, name, hc)
{
  auto old;
  old = LocByName(name);
  if ( old != BADADDR && old != ea ) { fprintf(hc, "%X\t%s\n", old, name); MakeNameEx(old, "", SN_NOWARN); }
  return MakeNameEx(ea, name, SN_NOWARN);
}

static fn(ea, name, aliases, next, hc)
{
  auto outer, chunk, end;
  end = next;
  outer = GetFunctionAttr(ea, FUNCATTR_START);
  if ( outer != BADADDR && outer != ea )
  {
    // a second entry point IDA folded into another function (N_LUMOD@ falls into LUMOD@; abort in a tail chunk of
    // the startup code): that function now ends here, as in the linker map
    fprintf(hc, "%X\t%s\ttrimmed\n", outer, GetFunctionName(outer));
    chunk = GetFchunkAttr(ea, FUNCATTR_START);
    if ( GetFchunkAttr(ea, FUNCATTR_END) < end ) end = GetFchunkAttr(ea, FUNCATTR_END);
    if ( chunk != outer ) RemoveFchunk(outer, chunk);
    else SetFunctionEnd(outer, ea);
  }
  if ( GetFunctionAttr(ea, FUNCATTR_START) != ea )
  {
    if ( !MakeFunction(ea, BADADDR) ) { MakeCode(ea); MakeFunction(ea, BADADDR); }
  }
  if ( GetFunctionAttr(ea, FUNCATTR_START) != ea && end != BADADDR ) MakeFunction(ea, end);
  if ( GetFunctionAttr(ea, FUNCATTR_START) != ea ) { Message("library-names: no function at %a\n", ea); return 0; }
  if ( !put(ea, name, hc) ) { Message("library-names: cannot name %a %s\n", ea, name); return 0; }
  SetFunctionFlags(ea, GetFunctionFlags(ea) | FUNC_LIB);
  if ( aliases != "" ) SetFunctionCmt(ea, "also: " + aliases, 1);
  return 1;
}

static cut(t, hc)
{
  auto outer;
  outer = GetFunctionAttr(t, FUNCATTR_START);
  if ( outer == t ) return 1;
  if ( outer != BADADDR )
  {
    if ( GetFchunkAttr(t, FUNCATTR_START) != outer ) RemoveFchunk(outer, GetFchunkAttr(t, FUNCATTR_START));
    else SetFunctionEnd(outer, t);
  }
  fprintf(hc, "%X\t%s\tsplit\n", t, GetFunctionName(outer));
  return MakeFunction(t, BADADDR);
}

static shared(ea, end, lo, hi, arr, hc)
{
  // a shared body: a point inside the module that no table row names and that two or more of its routines jmp to
  // from outside it (H_LDIV.ASM's common:, which LDIV@ / LUDIV@ / LMOD@ jump to and LUMOD@ runs into) starts a
  // function of its own, as in the 1.31 databases; a jump from one routine into another's middle (PADD@ into
  // PSUB@'s subok, PSUB@ into PADD@'s addok) splits nothing. arr counts the routines per target.
  auto x, t, n;
  for ( x = ea; x != BADADDR && x < end; x = NextHead(x, end) )
  {
    if ( !isCode(GetFlags(x)) || GetMnem(x) != "jmp" ) continue;
    t = Rfirst0(x);
    if ( t == BADADDR || (t >= ea && t < end) || t < lo || t >= hi || isrow(t) ) continue;
    n = GetArrayElement(AR_LONG, arr, t) + 1;
    SetArrayLong(arr, t, n);
    if ( n >= 2 ) cut(t, hc);
  }
  return 0;
}

static fresh_array(name)
{
  auto id;
  id = GetArrayId(name);
  if ( id != -1 ) DeleteArray(id);
  return CreateArray(name);
}

static lb(ea, name, hc)
{
  if ( !put(ea, name, hc) ) { Message("library-names: cannot name %a %s\n", ea, name); return 0; }
  return 1;
}
"""


def render(rows: List[Dict[str, str]], label: str) -> str:
    """The IDC for the table rows (dicts with ida_start, name, aliases, kind, and module: rows of one module are
    consecutive). Powered by Claude."""
    body, check, shared = [], [], []
    starts = sorted(int(r["ida_start"], 16) for r in rows)
    following = {a: b for a, b in zip(starts, starts[1:])}  # the next library address: the end when IDA finds none
    # each row's module range [first row of its module, first row of the next module): shared() looks only inside it
    by_start = {int(r["ida_start"], 16): r.get("module", "") for r in rows}
    groups, lo = {}, None
    for k, a in enumerate(starts):
        if k == 0 or by_start[a] != by_start[starts[k - 1]]:
            lo = a
        groups[a] = lo
    ends = {}
    for k, a in enumerate(starts):
        nxt = next((b for b in starts[k + 1:] if groups[b] != groups[a]), None)
        ends[a] = nxt if nxt is not None else starts[-1] + 1
    for a in starts:
        if by_start[a] and a in following:
            shared.append(f"  shared(0x{a:X}, 0x{following[a]:X}, 0x{groups[a]:X}, 0x{ends[a]:X}, arr, hc);")
    isrow = "\n".join(f"  if ( t == 0x{a:X} ) return 1;" for a in starts)
    for r in rows:
        ea = int(r["ida_start"], 16)
        if r["kind"] == "function":
            nxt = f"0x{following[ea]:X}" if ea in following else "BADADDR"
            body.append(f'  done = done + fn(0x{ea:X}, "{r["name"]}", "{r["aliases"]}", {nxt}, hc);')
        else:
            body.append(f'  done = done + lb(0x{ea:X}, "{r["name"]}", hc);')
        check.append(f'  fprintf(hr, "%X\\t%s\\t%d\\n", 0x{ea:X}, Name(0x{ea:X}), '
                     f'GetFunctionAttr(0x{ea:X}, FUNCATTR_START) == 0x{ea:X});')
    return f"""#include <idc.idc>
// Generated by Piethawn library_names/apply_idc.py ({label}). Powered by Claude.
static isrow(t)
{{
{isrow}
  return 0;
}}
{HELPERS}
static main()
{{
  auto done, hc, hr, packed, h, arr;
  done = 0;
  Batch(1);
  hc = fopen(GetIdbPath() + "{CLEARED}", "w");
  // from the highest address down, so a stub that runs on into the next entry (N_LUDIV@ into LUDIV@) meets that
  // function already made; then once more after the analysis settles (it can grow a stub back over its neighbour)
  arr = fresh_array("library_names_shared");
{chr(10).join(shared)}
{chr(10).join(reversed(body))}
  Wait();
  done = 0;
  arr = fresh_array("library_names_shared");
{chr(10).join(shared)}
{chr(10).join(reversed(body))}
  Wait();
  // a third time: re-analysis of a stub (N_LUDIV@) can still take the entry it runs into
  done = 0;
{chr(10).join(reversed(body))}
  Wait();
  // and once more without a Wait after it (LUDIV@ in ITEMMAKE is taken back by every analysis run); whoever reads
  // the result re-opens it to see that it holds (run_lib_match.py probes the saved copy)
  done = 0;
{chr(10).join(reversed(body))}
  fclose(hc);
  hr = fopen(GetIdbPath() + "{RESULT}", "w");
{chr(10).join(check)}
  fclose(hr);
  packed = GetIdbPath();
  packed = substr(packed, 0, strlen(packed) - 4) + "{plan.PACKED_SUFFIX}";
  if ( !SaveBase(packed, 0) ) {{ Message("library-names: pack failed\\n"); Batch(0); Exit(3); }}
  h = fopen(GetIdbPath() + "{plan.MARKER}", "w");
  fprintf(h, "rows={len(rows)}\\ndone=%d\\npacked=%s\\n", done, packed);
  fclose(h);
  Batch(0);
  Exit(0);
}}
"""
