#!/usr/bin/env python3
"""
SimTex_Styles' tier 3 work list: every routine in MoO1, MoM and MoO2 that no compiler-library name (tier 1) and no
MoO2 debug symbol (tier 2) names, with our decisions beside it.  See ledger/README.md ("Name authority", "How a
routine's name is resolved").  Until ledger/routines.tsv exists, the routines come from the reference databases'
function exports:

  MOM   J:/STU_DASM/IDA55_MOM131/{WIZARDS,MAGIC}.idb.ida55-functions.json        (official 1.31)
  MOO1  J:/STU_DASM/IDA55_MOO1130_official/{ORION,STARMAP}.idb.ida55-functions.json (official 1.3, load image at 10000)
  MOO2  Piethawn/in/moo2/ORION2.idb.ida55-functions.json                            (P6's 1.31)

less what Piethawn's tables already name:
  tier 1  in/library-names/{WIZARDS,MAGIC}.library-names.tsv, {ORION130,STARMAP130}.lib-match.tsv (paragraph 0: +10000)
  tier 2  in/moo2-names/<EXE>.moo2-names.tsv (MATCH and accepted LINEAGE rows; MoO1 rows at paragraph 0: +10000)
Overlay stubs (`j_<name>`) are not routines: they take their target's name.

Decisions are hand-kept in doc/SimTex-Tier3-Decisions.tsv, in names.tsv's columns (routine, name, tier, source, reason,
date), so they can move into the ledger once routines.tsv exists.  Each decision is checked:
  - the routine is on the work list (not tier 1-2, not a stub);
  - the name carries no ReMoM workflow marker or IDA default (__WIP, __STUB, __NIU, UU_, NIU_, DBG_, CRP_, RP_, IDK,
    sub_, j_, nullsub_, ...);
  - the reason is not empty;
  - no other routine of the same EXE has the name (decided, tier 1-2, or still in the database).
A decision that fails a check is `check-failed`, never `decided`.

Inputs that are context only, not authority: ReMoM's current name for the routine (by procedure id) and the old
proposal in doc/SimTex-Name-Renames-Proposed.fwv.

Writes doc/SimTex-Tier3-Worklist.fwv and doc/SimTex-Tier3-Worklist.md.  Writes nothing in ledger/.

Usage:  python3 tools/simtex_tier3_worklist.py [--remom PATH] [--piethawn PATH]
"""

import argparse
import collections
import csv
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import simtex_paths as paths  # noqa: E402
from simtex_moo2_counterparts import scan_source  # noqa: E402
from simtex_name_score import read_fwv, write_fwv  # noqa: E402

DEFAULT_PIETHAWN = os.path.join(os.path.dirname(paths.HOME), 'Piethawn', 'Piethawn')
DECISIONS = os.path.join(paths.DOC_DIR, 'SimTex-Tier3-Decisions.tsv')
DECISION_COLUMNS = ['routine', 'name', 'tier', 'source', 'reason', 'date']
NOTES = os.path.join(paths.DOC_DIR, 'SimTex-Tier3-Notes.tsv')   # routine, note, see, date (hand-kept)
PROPOSALS = os.path.join(paths.DOC_DIR, 'SimTex-Name-Renames-Proposed.fwv')
OUT_FWV = os.path.join(paths.DOC_DIR, 'SimTex-Tier3-Worklist.fwv')
OUT_MD = os.path.join(paths.DOC_DIR, 'SimTex-Tier3-Worklist.md')
COLUMNS = ['status', 'routine', 'ida_name', 'remom_id', 'remom_name', 'old_proposal', 'name', 'notes', 'reason']
STATUS_ORDER = ['check-failed', 'decided', 'noted', 'todo', 'tier2', 'tier1', 'stub']
STATUS_MEANING = {
    'check-failed': 'a decision that fails a check (notes say which): fix it.',
    'decided': 'our tier 3 name, with its reason; passes the checks.',
    'noted': 'no name by decision (an empty routine: nothing in it says what it was); a note instead (SimTex-Tier3-Notes.tsv).',
    'todo': 'no tier 1-2 name and no decision yet: our work.',
    'tier2': 'named by a MoO2 debug symbol (ORION2, or a MATCH / accepted descendant pair).',
    'tier1': 'a compiler runtime-library routine.',
    'stub': 'an overlay stub (j_<name>): takes its target\'s name.',
}

EXES = [  # game, exe, export path (relative to its root), root key, address shift of Piethawn's tables
    ('MOO1', 'ORION', 'J:/STU_DASM/IDA55_MOO1130_official/ORION.idb.ida55-functions.json', 0x10000),
    ('MOO1', 'STARMAP', 'J:/STU_DASM/IDA55_MOO1130_official/STARMAP.idb.ida55-functions.json', 0x10000),
    ('MOM', 'WIZARDS', 'J:/STU_DASM/IDA55_MOM131/WIZARDS.idb.ida55-functions.json', 0),
    ('MOM', 'MAGIC', 'J:/STU_DASM/IDA55_MOM131/MAGIC.idb.ida55-functions.json', 0),
    ('MOO2', 'ORION2', '{piethawn}/in/moo2/ORION2.idb.ida55-functions.json', 0),
]
LIBRARY_TABLES = {'ORION': 'ORION130.lib-match.tsv', 'STARMAP': 'STARMAP130.lib-match.tsv',
                  'WIZARDS': 'WIZARDS.library-names.tsv', 'MAGIC': 'MAGIC.library-names.tsv'}
REMOM_EXE = {'WIZARDS': 'WZD', 'MAGIC': 'MGC'}

# ReMoM's workflow markers and IDA's default names: never part of a ledger name.
MARKER_RE = re.compile(
    r'(__(WIP|NIU|STUB|SUTB|GEMINI|NOP|DUPE|MSDOS|ALWAYS_FALSE|\d+)$)'
    r'|(^(UU|NIU|DBG|CRP|RP|DEPR)_)'
    r'|(^(sub|j|nullsub|unknown|loc|locret)_)'
    r'|(\bIDK\b|_IDK_|^IDK)'
    r'|(_empty_function$)')
ID_RE = re.compile(r'^(WZD|MGC) (ovr|o|s)(\d+)p(\d+)$')


def norm(key):
    m = ID_RE.match(key or '')
    return f"{m.group(1)} {'o' if m.group(2) == 'ovr' else m.group(2)}{int(m.group(3))}p{int(m.group(4)):02d}" if m else key


def read_tsv(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def hex6(value):
    return f'{value:06X}'


def main():
    ap = argparse.ArgumentParser()
    paths.add_remom_argument(ap)
    ap.add_argument('--piethawn', default=DEFAULT_PIETHAWN)
    args = ap.parse_args()
    pie = args.piethawn

    # ReMoM: procedure id -> current C name (context only).
    name_at = collections.defaultdict(set)
    ids_of_name = collections.defaultdict(set)   # fallback when the mesh's table has no row: C name -> ids
    for sub in ('MoM/src', 'MoX/src'):
        for path in glob.glob(os.path.join(paths.REMOM, sub, '**', '*.c'), recursive=True):
            markers, _functions = scan_source(path)
            for pid, entries in markers.items():
                name_at[pid].update(n for _l, n in entries if n)
                for _l, n in entries:
                    if n:
                        ids_of_name[n].add(pid)
    ids_by_ida_name = collections.defaultdict(set)   # (REMOM exe, IDB name) -> ids
    mesh = os.path.join(pie, 'out', 'function-mesh', 'mesh', 'remom_functions.current.tsv')
    for r in read_tsv(mesh):
        for k in (r['ida_name'], r['function']):
            if k:
                ids_by_ida_name[(r['exe'], k)].add(norm(r['id']))
    old_proposal = {}
    for r in read_fwv(PROPOSALS):
        if r['kind'] in ('rename', 'family', 'keep') and r['proposed']:
            old_proposal[r['function']] = r['proposed']

    decisions = {}
    if os.path.exists(DECISIONS):
        for r in read_tsv(DECISIONS):
            decisions[r['routine']] = r

    notes = {}
    if os.path.exists(NOTES):
        for r in read_tsv(NOTES):
            notes[r['routine']] = r

    rows = []
    taken = collections.defaultdict(collections.Counter)   # exe -> name -> count of routines holding it
    for game, exe, export, shift in EXES:
        with open(export.format(piethawn=pie), encoding='utf-8') as f:
            funcs = json.load(f)['functions']
        tier1, tier2 = {}, {}
        if exe in LIBRARY_TABLES:
            for r in read_tsv(os.path.join(pie, 'in', 'library-names', LIBRARY_TABLES[exe])):
                addr = int(r.get('ida_start') or r.get('ida_linear'), 16) + (shift if 'ida_linear' in r else 0)
                tier1[addr] = r['name']
        for r in read_tsv(os.path.join(pie, 'in', 'moo2-names', f'{exe}.moo2-names.tsv')):
            if r['confidence'] in ('MATCH', 'LINEAGE accepted'):
                tier2[int(r['ida_start'], 16) + shift] = r['moo2_name'].rstrip('_') if exe == 'ORION2' else r['moo2_name']
        for fn in funcs:
            addr = int(fn['start_linear'], 16)
            ida_name = fn['name']
            row = {'routine': f'{game}.{exe}.{hex6(addr)}', 'exe': exe, 'ida_name': ida_name, 'remom_id': '',
                   'remom_name': '', 'old_proposal': '', 'name': '', 'notes': '', 'reason': ''}
            if exe in REMOM_EXE:
                ids = sorted(ids_by_ida_name.get((REMOM_EXE[exe], ida_name), ())
                             or (i for i in ids_of_name.get(ida_name, ()) if i.startswith(REMOM_EXE[exe])))
                row['remom_id'] = ','.join(i.replace(' ', '_') for i in ids)
                cur = sorted({n for i in ids for n in name_at.get(i, ())})
                row['remom_name'] = ','.join(cur)
                row['old_proposal'] = ','.join(sorted({old_proposal[n] for n in cur if n in old_proposal}))
            if addr in tier1:
                row['status'], row['name'] = 'tier1', tier1[addr]
            elif addr in tier2:
                row['status'], row['name'] = 'tier2', tier2[addr]
            elif ida_name.startswith('j_'):
                row['status'] = 'stub'
            else:
                row['status'] = 'todo'
            if row['status'] in ('tier1', 'tier2'):
                taken[exe][row['name']] += 1
            rows.append(row)

    # Decisions.
    by_routine = {r['routine']: r for r in rows}
    for key, d in decisions.items():
        row = by_routine.get(key)
        if row is None:
            print(f'decision for {key}: not a routine in the reference databases', file=sys.stderr)
            continue
        row['name'], row['reason'] = d['name'], d['reason']
        if row['status'] == 'todo':
            taken[row['exe']][d['name']] += 1
    for row in rows:
        d = decisions.get(row['routine'])
        if not d:
            continue
        fails = []
        if row['status'] != 'todo':
            fails.append(f"routine is {row['status']} ({row['name'] if row['status'] != 'stub' else 'stub'})")
        if MARKER_RE.search(d['name']):
            fails.append('name carries a ReMoM marker or an IDA default name')
        if not d['reason'].strip():
            fails.append('empty reason')
        if d.get('tier') != '3' or d.get('source') != 'SimTex_Styles':
            fails.append('tier must be 3 and source SimTex_Styles')
        if taken[row['exe']][d['name']] > 1:
            fails.append(f"another {row['exe']} routine has the name")
        if row['status'] == 'todo':
            row['status'] = 'check-failed' if fails else 'decided'
        row['notes'] = '; '.join(fails)

    for row in rows:
        n = notes.get(row['routine'])
        if n:
            row['notes'] = '; '.join(x for x in (row['notes'], 'note: ' + n['note'], 'see ' + n['see']) if x)
            if row['status'] == 'todo':
                row['status'] = 'noted'
    rows.sort(key=lambda r: (STATUS_ORDER.index(r['status']), r['routine']))
    write_fwv(OUT_FWV, COLUMNS, rows)

    counts = collections.Counter((r['routine'].rsplit('.', 1)[0], r['status']) for r in rows)
    exes = [f'{g}.{e}' for g, e, _p, _s in EXES]
    with open(OUT_MD, 'w', encoding='utf-8', newline='\n') as f:
        f.write('# SimTex_Styles tier 3 work list\n\n')
        f.write('Generated by [tools/simtex_tier3_worklist.py](../tools/simtex_tier3_worklist.py). Every routine of the '
                'reference databases, and whether a compiler-library name (tier 1), a MoO2 debug symbol (tier 2) or our '
                'decision ([SimTex-Tier3-Decisions.tsv](SimTex-Tier3-Decisions.tsv)) names it. Rows: '
                '[SimTex-Tier3-Worklist.fwv](SimTex-Tier3-Worklist.fwv). Nothing here is in `ledger/` yet '
                '([ledger/README.md](../ledger/README.md)).\n\n')
        f.write('| Status | ' + ' | '.join(exes) + ' | Meaning |\n|---|' + '---:|' * len(exes) + '---|\n')
        for st in STATUS_ORDER:
            f.write(f'| `{st}` | ' + ' | '.join(str(counts.get((x, st), 0)) for x in exes) + f' | {STATUS_MEANING[st]} |\n')
        f.write('\n`remom_name` (ReMoM\'s current name, by procedure id) and `old_proposal` '
                '(SimTex-Name-Renames-Proposed.fwv) are context, not authority. A decision starts from the routine\'s '
                'job and SimTex\'s evidence (SimTex-Coding-Style-And-Authorship.md); the reason records that chain.\n')
    print(f'{len(rows)} routines -> {OUT_FWV}')
    for x in exes:
        print(f'  {x:13} ' + '  '.join(f'{st} {counts.get((x, st), 0)}' for st in STATUS_ORDER))


if __name__ == '__main__':
    main()
