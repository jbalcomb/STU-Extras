#!/usr/bin/env python3
"""
Draft SimTex_Styles' tier 3 name decisions (ledger/README.md, names.tsv) from the earlier proposals.

Input: doc/SimTex-Name-Renames-Proposed.fwv (hand-written proposals), plus the bottom-group names of
doc/SimTex-Name-Scores-ReMoM-Functions.fwv that have no proposal row.  Each name is checked against:
  - Piethawn's library names (tier 1) and MoO2 names (tier 2: MATCH and accepted LINEAGE rows), which a tier 3 row
    must not override;
  - Piethawn's proposed descendant pairs and non-analogue review rows, and the counterparts table: a pair still open
    may give the routine a MoO2 name, so the decision waits;
  - collisions: a proposed name that another ReMoM function, a MoO2 routine, or another proposal already has.
The ReMoM procedure id comes from the `// WZD ...` / `// MGC ...` marker above the definition (same scan as
simtex_moo2_counterparts.py); the addresses come from the named 1.31 IDBs' exports (their names are ReMoM's, Part B).
They are provisional keys until ledger/routines.tsv exists.

Writes doc/SimTex-Tier3-Draft.fwv and doc/SimTex-Tier3-Draft.md.  Writes nothing in ledger/.

Usage:  python3 tools/simtex_tier3_draft.py [--remom PATH] [--piethawn PATH]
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
from simtex_moo2_counterparts import scan_source, read_table, TABLE_PATH  # noqa: E402
from simtex_name_score import read_fwv, write_fwv  # noqa: E402

DEFAULT_PIETHAWN = os.path.join(os.path.dirname(paths.HOME), 'Piethawn', 'Piethawn')
PROPOSALS = os.path.join(paths.DOC_DIR, 'SimTex-Name-Renames-Proposed.fwv')
SCORES = os.path.join(paths.DOC_DIR, 'SimTex-Name-Scores-ReMoM-Functions.fwv')
OUT_FWV = os.path.join(paths.DOC_DIR, 'SimTex-Tier3-Draft.fwv')
OUT_MD = os.path.join(paths.DOC_DIR, 'SimTex-Tier3-Draft.md')
COLUMNS = ['status', 'function', 'remom_id', 'wzd_addr', 'mgc_addr', 'decision', 'name', 'file', 'notes', 'reason']

STATUS_ORDER = ['ready', 'collision', 'pair-pending', 'needs-asm', 'no-proposal', 'tier2', 'tier1', 'not-in-exe', 'not-found']
STATUS_MEANING = {
    'ready': 'checked: no tier 1-2 name, no open pair, no collision. The reason still needs the routine\'s job (below).',
    'collision': 'the proposed name is already another ReMoM function\'s, a MoO2 routine\'s, or another proposal\'s.',
    'pair-pending': 'an open pair (proposed descendant, non-analogue review row, counterparts row) may give it a '
                    'MoO2 name: wait for the pair review.',
    'needs-asm': 'no proposal yet: the name needs the behaviour read from the asm.',
    'no-proposal': 'bottom-group name with no row in the proposals file.',
    'tier2': 'has a MoO2 name (MATCH or accepted descendant): no tier 3 row.',
    'tier1': 'compiler runtime-library routine: no tier 3 row.',
    'not-in-exe': 'ReMoM-only or third-party code (the score file\'s origin): outside the ledger.',
    'not-found': 'no procedure id and no IDB function of that name: renamed since the proposal, or never in the EXEs. '
                 'Find the routine by hand.',
}


ID_RE = re.compile(r'^(WZD|MGC) (ovr|o|s)(\d+)p(\d+)$')


def norm(key):
    """Piethawn pads ids ("WZD s005p01"); the counterparts table and the marker scan don't ("WZD s5p01")."""
    m = ID_RE.match(key or '')
    return f"{m.group(1)} {'o' if m.group(2) == 'ovr' else m.group(2)}{int(m.group(3))}p{int(m.group(4)):02d}" if m else key


def read_tsv(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def idb_addresses(piethawn, exe):
    with open(os.path.join(piethawn, 'in', f'{exe}.idb.ida55-functions.json'), encoding='utf-8') as f:
        funcs = json.load(f)['functions']
    out = collections.defaultdict(list)
    for fn in funcs:
        out[fn['name']].append(fn['start_linear'].upper().zfill(6))
    return out


def main():
    ap = argparse.ArgumentParser()
    paths.add_remom_argument(ap)
    ap.add_argument('--piethawn', default=DEFAULT_PIETHAWN, help=f'Piethawn checkout (default {DEFAULT_PIETHAWN})')
    args = ap.parse_args()
    pie = args.piethawn

    # ReMoM: every function's definitions and the procedure ids above them.
    defined = collections.defaultdict(list)     # name -> [(file, line)]
    ids_of = collections.defaultdict(set)       # name -> {id}
    for sub in ('MoM/src', 'MoX/src'):
        for path in sorted(glob.glob(os.path.join(paths.REMOM, sub, '**', '*.c'), recursive=True)):
            rel = os.path.relpath(path, paths.REMOM).replace('\\', '/')
            markers, functions = scan_source(path)
            for name, line in functions.items():
                defined[name].append((rel, line))
            for pid, entries in markers.items():
                for _line, name in entries:
                    if name:
                        ids_of[name].add(pid)

    # Piethawn: library names, MoO2 names, open pairs.
    library = set()
    for exe in ('WIZARDS', 'MAGIC'):
        for r in read_tsv(os.path.join(pie, 'in', 'library-names', f'{exe}.library-names.tsv')):
            library.update({r['name'], r['ida_name']})
    tier2 = {}        # current name or remom_id -> moo2 name
    pending = collections.defaultdict(list)
    for exe in ('WIZARDS', 'MAGIC'):
        base = os.path.join(pie, 'in', 'moo2-names', f'{exe}.moo2-names')
        for r in read_tsv(base + '.tsv'):
            for k in (r['current_name'], norm(r['remom_id'])):
                if k:
                    tier2[k] = r['moo2_name']
        for r in read_tsv(base + '.lineage.tsv'):
            if r['confidence'] == 'LINEAGE':
                for k in (r['current_name'], norm(r['remom_id'])):
                    if k:
                        pending[k].append(f"{exe} proposed descendant {r['moo2_name']}")
        for r in read_tsv(base + '.review.tsv'):
            if r['confidence'] != 'review: analogue':
                for k in (r['current_name'], norm(r['remom_id'])):
                    if k:
                        pending[k].append(f"{exe} {r['confidence']} {r['moo2_name']}")
    analogue_ids = set()
    for exe in ('WIZARDS', 'MAGIC'):
        for r in read_tsv(os.path.join(pie, 'in', 'moo2-names', f'{exe}.moo2-names.review.tsv')):
            if r['confidence'] == 'review: analogue' and r['remom_id']:
                analogue_ids.add(norm(r['remom_id']))
    counterparts = collections.defaultdict(list)
    rows, _errors = read_table(TABLE_PATH)
    for r in rows:
        if r['moo2_name'] != '-' and r['id'] != '-':
            counterparts[norm(r['id'])].append(r['moo2_name'])
    moo2_names = {r['name'] for r in read_tsv(os.path.join(pie, 'in', 'name-snapshots', 'moo2', 'moo2_c_functions.tsv'))}
    wzd = idb_addresses(pie, 'WIZARDS')
    mgc = idb_addresses(pie, 'MAGIC')

    # The names to decide.
    proposals = read_fwv(PROPOSALS)
    scores = {r['function']: r for r in read_fwv(SCORES)}
    proposed_names = collections.Counter(p['proposed'] for p in proposals if p['proposed'])
    todo = [dict(p, _from='proposal') for p in proposals]
    have = {p['function'] for p in proposals}
    for name, s in scores.items():
        if s['bottom'] == 'True' and name not in have:
            todo.append({'function': name, 'kind': '', 'proposed': '', 'why': '', '_from': 'score'})

    out = []
    for p in todo:
        fn = p['function']
        notes = []
        new = p['proposed']
        old_in_idb, new_in_idb = fn in wzd or fn in mgc, new in wzd or new in mgc
        if fn not in defined and new in defined and not (old_in_idb and new_in_idb):
            # ReMoM adopted the proposal; the IDBs (if they have the routine) still carry the old name (Part B not rerun).
            notes.append(f'ReMoM already calls it {new}' + ('; the IDBs still say ' + fn if old_in_idb else ''))
            wz, mg = (wzd.get(fn, []), mgc.get(fn, [])) if old_in_idb else (wzd.get(new, []), mgc.get(new, []))
            fn = new
        else:
            wz, mg = wzd.get(fn, []), mgc.get(fn, [])
        s = scores.get(p['function'], {}) or scores.get(fn, {})
        ids = sorted(ids_of.get(fn, ()))
        if fn not in defined and (fn in wzd or fn in mgc):
            notes.append('no C definition yet (asm only)')
        if len(wz) > 1 or len(mg) > 1:
            notes.append('several IDB functions have this name')
        origin = s.get('origin', '')
        kind = p['kind']
        decision = {'rename': 'rename', 'family': 'rename', 'keep': 'keep'}.get(kind, '')
        name = p['proposed'] if decision == 'rename' else (fn if decision == 'keep' else '')
        if decision == 'rename' and name == fn:
            decision = 'keep'
        moo2 = tier2.get(fn) or next((tier2[i] for i in ids if i in tier2), None)
        opens = pending.get(fn, []) + [x for i in ids for x in pending.get(i, [])]
        cps = [m for i in ids if i not in analogue_ids for m in counterparts.get(i, [])]

        if fn in library:
            status = 'tier1'
        elif moo2:
            status = 'tier2'
            notes.append(f'MoO2 name {moo2}')
        elif origin.startswith(('remom', 'third_party')):
            status = 'not-in-exe'
            notes.append(f'origin {origin}')
        elif not (ids or wz or mg):
            status = 'not-found'
            notes.append('defined in ReMoM without a procedure id' if fn in defined else 'not in ReMoM\'s C or the IDBs')
        elif opens or cps:
            status = 'pair-pending'
            notes += sorted(set(opens)) + [f'counterparts {c}' for c in sorted(set(cps))]
        elif p['_from'] == 'score':
            status = 'no-proposal'
        elif kind == 'none':
            status = 'needs-asm'
        else:
            status = 'ready'
            if decision == 'rename':
                clash = []
                if name in defined and name != fn:
                    clash.append('already a ReMoM function')
                if name in moo2_names:
                    clash.append('a MoO2 routine name (would imply a pair)')
                if proposed_names[name] > 1:
                    clash.append(f'proposed {proposed_names[name]} times')
                if clash:
                    status = 'collision'
                    notes.append(f'{name}: ' + '; '.join(clash))
            elif decision == 'keep' and fn in moo2_names:
                status = 'collision'
                notes.append(f'{fn} is a MoO2 routine name (would imply a pair)')
        if fn in moo2_names and status == 'ready':
            notes.append('current name equals a MoO2 routine name')
        files = sorted({f for f, _ in defined.get(fn, [])}) or ([s['file']] if s.get('file') else [])
        out.append({
            'status': status, 'function': p['function'], 'remom_id': ','.join(i.replace(' ', '_') for i in ids),
            'wzd_addr': ','.join(wz), 'mgc_addr': ','.join(mg), 'decision': decision, 'name': name,
            'file': ','.join(files), 'notes': '; '.join(notes), 'reason': p['why'],
        })

    out.sort(key=lambda r: (STATUS_ORDER.index(r['status']), r['file'], r['function']))
    write_fwv(OUT_FWV, COLUMNS, out)

    counts = collections.Counter(r['status'] for r in out)
    remom_head = os.popen(f'git -C "{paths.REMOM}" log -1 --format=%h').read().strip()
    dirty = os.popen(f'git -C "{paths.REMOM}" status --short -- MoM/src MoX/src').read().strip().count('\n') + 1 \
        if os.popen(f'git -C "{paths.REMOM}" status --short -- MoM/src MoX/src').read().strip() else 0
    with open(OUT_MD, 'w', encoding='utf-8', newline='\n') as f:
        f.write('# SimTex_Styles tier 3 decisions: draft\n\n')
        f.write('Generated by [tools/simtex_tier3_draft.py](../tools/simtex_tier3_draft.py) from '
                '[SimTex-Name-Renames-Proposed.fwv](SimTex-Name-Renames-Proposed.fwv) and the bottom group of '
                '[SimTex-Name-Scores-ReMoM-Functions.fwv](SimTex-Name-Scores-ReMoM-Functions.fwv). Rows: '
                '[SimTex-Tier3-Draft.fwv](SimTex-Tier3-Draft.fwv). A draft for review: nothing here is in '
                '`ledger/names.tsv` yet ([ledger/README.md](../ledger/README.md)).\n\n')
        f.write(f'Read ReMoM at {remom_head}' + (f', with {dirty} uncommitted files in MoM/src and MoX/src' if dirty else '')
                + '; Piethawn\'s `in/` tables as they are.\n\n')
        f.write('| Status | Rows | Meaning |\n|---|---:|---|\n')
        for st in STATUS_ORDER:
            f.write(f'| `{st}` | {counts.get(st, 0)} | {STATUS_MEANING[st]} |\n')
        f.write(f'| total | {len(out)} | |\n\n')
        f.write('Before a `ready` row becomes a names.tsv row:\n'
                '- its key is the routine in `ledger/routines.tsv` (`MOM.WIZARDS.<wzd_addr>`, or MAGIC if WIZARDS has '
                'none); `wzd_addr` / `mgc_addr` here are the named 1.31 IDBs\' addresses, the same as the official '
                '1.31 ones;\n'
                '- its reason states the routine\'s job and the SimTex style evidence. Many carried-over reasons only '
                'give the score fix ("32 -> 26 chars"), which is not enough;\n'
                '- one row per group: a WIZARDS routine and its MAGIC copy get one row.\n')
    print(f'{len(out)} rows -> {OUT_FWV}')
    for st in STATUS_ORDER:
        print(f'  {st:13} {counts.get(st, 0)}')


if __name__ == '__main__':
    main()
