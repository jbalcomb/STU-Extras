#!/usr/bin/env python3
"""
Inventory of empty routines in MoO1, MoM and MoO2: routines whose body does nothing but enter and return, or return a
constant, in some or all releases.  Their names can't come from what they do: unless their callers say what they
were, the ledger gives them a location name, <o|s><segment 3 digits>p<routine 2 digits>_empty_function (Jim
2026-12-17); each also gets a note.

A body is classified from its bytes (the IDA exports' bytes_hex):
  empty     16-bit: [push bp; mov bp,sp] [pop bp] retf/ret[n]          32-bit: ret / ret n
  constant  the same, around one `xor ax,ax` / `mov ax,imm` (16-bit) or `xor eax,eax` / `mov eax,imm` (32-bit)
  code      anything else
  -         not in that release (no function of that name / not matched)
Only SimTex's releases count: Insecticide (1.40n) and the community patches (1.50.00-1.60.00) are left out.
Releases are matched by name: Piethawn's release name sync gave every MoM / MoO1 release the reference release's names
(Parts D, E); every MoO2 version has its own debug symbols (Part F).  A routine is listed when it is empty or constant
in at least one release, plus the hand-listed EXTRA routines, which do something but leave nothing to name them by:
  dead-test   a test whose result is not used (`o062p07`)
  dead-store  a store nobody reads (or reads only to gate an empty call)
  flag-40h    reads map-square flag 40h, whose meaning is unknown, and nothing uses the result

Compiler runtime-library routines (tier 1) and overlay stubs are left out: they are not SimTex code.

Writes doc/SimTex-Empty-Routines.tsv.  Notes live in doc/SimTex-Tier3-Notes.tsv (hand-kept).

Usage:  python3 tools/simtex_empty_routines.py [--piethawn PATH]
"""

import argparse
import collections
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import simtex_paths as paths  # noqa: E402

DEFAULT_PIETHAWN = os.path.join(os.path.dirname(paths.HOME), 'Piethawn', 'Piethawn')
OUT = os.path.join(paths.DOC_DIR, 'SimTex-Empty-Routines.tsv')
J = 'J:/STU_DASM'
GAMES = [  # game, exe, reference release, [releases oldest first], 32-bit?
    ('MOO1', 'ORION', 'IDA55_MOO1130_official',
     ['IDA55_MOO1_1993-09-10', 'IDA55_MOO1_1993-09-27', 'IDA55_MOO1_1993-10-08', 'IDA55_MOO1120', 'IDA55_MOO1130_official'], False),
    ('MOO1', 'STARMAP', 'IDA55_MOO1130_official',
     ['IDA55_MOO1_1993-09-10', 'IDA55_MOO1_1993-09-27', 'IDA55_MOO1_1993-10-08', 'IDA55_MOO1120', 'IDA55_MOO1130_official'], False),
    ('MOM', 'WIZARDS', 'IDA55_MOM131',
     ['IDA55_MOM100', 'IDA55_MOM101', 'IDA55_MOM110', 'IDA55_MOM120', 'IDA55_MOM130', 'IDA55_MOM131'], False),
    ('MOM', 'MAGIC', 'IDA55_MOM131',
     ['IDA55_MOMDEM', 'IDA55_MOM100', 'IDA55_MOM101', 'IDA55_MOM110', 'IDA55_MOM120', 'IDA55_MOM130', 'IDA55_MOM131'], False),
    ('MOO2', 'ORION2', 'IDA55_MOO2131',
     ['IDA55_MOO2110', 'IDA55_MOO2120', 'IDA55_MOO2130', 'IDA55_MOO2131', 'IDA55_MOO2131D'], True),
]
# Not SimTex code, so never evidence for matching or naming (Jim, 2026-12-11): the Insecticide patch (1.40n, "1.4") and
# the MoM community patches 1.50.00, 1.51.00, 1.52.03, 1.60.00.  Left out of every release list above.
NOT_SIMTEX = ['IDA55_MOM140n', 'IDA55_MOM15000', 'IDA55_MOM15100', 'IDA55_MOM15203', 'IDA55_MOM16000']
EXTRA = {
    ('MOM', 'WIZARDS', 'o62p07_Empty_pFxn'): 'dead-test',          # tests troop_count, returns 0 either way
    ('MOM', 'WIZARDS', 'o062p07_empty_function'): 'dead-test',
    ('MOM', 'WIZARDS', 'Clear_Move_Stack_Hook_Called'): 'dead-store',   # clears the word that gates the empty o058p03
    ('MOM', 'WIZARDS', 'UU_IDK_Set_Var2_To_Arg0'): 'dead-store',        # copies its argument into an unread local
    ('MOM', 'WIZARDS', 'Record_Unknown_40H_Squares'): 'flag-40h',
    ('MOM', 'WIZARDS', 'UU_Square_Has_MSF_UNKNOWN_40H'): 'flag-40h',
}
SIMTEX_DESPITE_NAME = {('MOM', 'WIZARDS', '@filebuf@terminate$qv_21')}   # empty SimTex routine in ovr084; the IDB gave it a Borland name

R16_EMPTY = re.compile(r'^(558BEC)?(EB00)?(5D)?(CB|C3|CA....|C2....)$')
R16_CONST = re.compile(r'^(558BEC)?(33C0|31C0|B8....)(EB00)?(5D)?(CB|C3|CA....|C2....)$')   # EB00: Borland's jmp $+2 to the epilogue
R32_EMPTY = re.compile(r'^(C3|C2....)$')
R32_CONST = re.compile(r'^(31C0|33C0|B8........)(C3|C2....)$')


def export_path(release, exe, piethawn):
    if release == 'IDA55_MOO2131':
        return os.path.join(piethawn, 'in', 'moo2', 'ORION2.idb.ida55-functions.json')
    return f'{J}/{release}/{exe}.idb.ida55-functions.json'


def shape(hexbytes, wide):
    b = hexbytes.upper()
    if (R32_EMPTY if wide else R16_EMPTY).match(b):
        return 'empty'
    if (R32_CONST if wide else R16_CONST).match(b):
        return 'constant'
    return 'code'


PROC_RE = re.compile(r'^(\S+)\s+proc\b|^proc\s+(\S+)')
REF_RE = re.compile(r'\b(call|jmp)\s+(?:far ptr |near ptr )?(\S+)|\boffset\s+(\S+)')


def callers(asm_path):
    """{name: {'call': set(callers), 'offset': set(procs that take its address)}} from an IDA .asm export."""
    out = collections.defaultdict(lambda: {'call': set(), 'offset': set()})
    if not os.path.exists(asm_path):
        return out
    # overlay stubs: a proc whose body is one jmp.  Its name need not be j_<target> (j_LD_MAP_TFUnk40_Eval jumps to
    # Record_Unknown_40H_Squares), so calls through a stub are credited to the jmp's target.
    stub, cur, body = {}, None, []
    with open(asm_path, encoding='latin-1') as f:
        for line in f:
            code = line.split(';', 1)[0].strip()
            m = PROC_RE.match(code)
            if m:
                cur, body = m.group(1) or m.group(2), []
            elif code.startswith('endp'):
                if len(body) == 1 and body[0].startswith('jmp '):
                    stub[cur] = body[0].split()[-1]
                cur = None
            elif code and cur:
                body.append(code)
    def real(t):
        t = t.rstrip(',')
        t = stub.get(t, t)
        return t[2:] if t.startswith('j_') else t
    cur = None
    with open(asm_path, encoding='latin-1') as f:
        for line in f:
            code = line.split(';', 1)[0]
            m = PROC_RE.match(code)
            if m:
                cur = m.group(1) or m.group(2)
                continue
            for m in REF_RE.finditer(code):
                if m.group(2):
                    if cur in stub:
                        continue
                    out[real(m.group(2))]['call'].add(cur)
                elif m.group(3):
                    out[real(m.group(3))]['offset'].add(cur)
    return out


def read_tsv(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--piethawn', default=DEFAULT_PIETHAWN)
    args = ap.parse_args()
    pie = args.piethawn

    library = collections.defaultdict(set)
    for exe, table in (('WIZARDS', 'WIZARDS.library-names.tsv'), ('MAGIC', 'MAGIC.library-names.tsv'),
                       ('ORION', 'ORION130.lib-match.tsv'), ('STARMAP', 'STARMAP130.lib-match.tsv')):
        for r in read_tsv(os.path.join(pie, 'in', 'library-names', table)):
            library[exe].update({r['name'], r.get('ida_name', '') or r['name']})
    runtime = {r['current_name'] for r in read_tsv(os.path.join(pie, 'in', 'moo2-names', 'ORION2.moo2-names.tsv'))
               if 'compiler-runtime' in r['flags']}

    rows = []
    for game, exe, ref, releases, wide in GAMES:
        per = {}
        for rel in releases:
            path = export_path(rel, 'MAGIC' if rel == 'IDA55_MOMDEM' else exe, pie)
            if not os.path.exists(path):
                continue
            with open(path, encoding='utf-8') as f:
                funcs = json.load(f)['functions']
            per[rel] = {fn['name']: (fn['start_linear'], shape(fn['bytes_hex'], wide), fn['size']) for fn in funcs}
        refs = callers(os.path.join(pie, 'in', 'moo2', 'ORION2.asm') if wide else f'{J}/{ref}/{exe}.asm')
        for name, (addr, sh, size) in sorted(per[ref].items(), key=lambda kv: int(kv[1][0], 16)):
            if name.startswith('j_') or name in library[exe] or name in runtime:
                continue
            if not wide and (name.startswith(('_', '@')) or addr.upper().lstrip('0') == '1056B') \
                    and (game, exe, name) not in SIMTEX_DESPITE_NAME:
                continue   # Borland runtime / overlay manager (_dummy at 1056B, _Ovr_Placeholder*, @filebuf@...)
            shapes = [per.get(rel, {}).get(name, (None, '-', 0))[1] for rel in releases]
            if not any(s in ('empty', 'constant') for s in shapes) and (game, exe, name) not in EXTRA:
                continue
            rows.append({
                'routine': f'{game}.{exe}.{int(addr, 16):06X}', 'ida_name': name, 'size': size,
                'ref_shape': EXTRA.get((game, exe, name), sh),
                'called_by': ','.join(sorted(c for c in refs[name]['call'] if c and not c.startswith('j_') and c != name)),
                'address_taken_in': ','.join(sorted(c for c in refs[name]['offset'] if c)),
                'releases': ' '.join(f"{rel.replace('IDA55_', '')}={s}" for rel, s in zip(releases, shapes)),
            })
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        cols = ['routine', 'ida_name', 'size', 'ref_shape', 'called_by', 'address_taken_in', 'releases']
        f.write('\t'.join(cols) + '\n')
        for r in rows:
            f.write('\t'.join(str(r[c]) for c in cols) + '\n')
    counts = collections.Counter((r['routine'].rsplit('.', 1)[0], r['ref_shape']) for r in rows)
    print(f'{len(rows)} routines -> {OUT}')
    for k, v in sorted(counts.items()):
        print(f'  {k[0]:13} {k[1]:9} {v}')


if __name__ == '__main__':
    main()
