#!/usr/bin/env python3
"""
Notes and the shared doc for the empty routines (doc/SimTex-Empty-Routines.tsv, built by simtex_empty_routines.py).

  doc/SimTex-Tier3-Notes.tsv   one note per routine (routine, note, see, date).  Hand-kept: this script only adds a
                               seeded note for a routine that has none; --reseed rewrites every note from the data.
  STU-Extras/doc/EMPTY_ROUTINES.md   the shared doc for every game, for the community; rebuilt from the data and the notes.

Only SimTex's releases appear (simtex_empty_routines.py leaves out Insecticide, 1.40n, and the community patches,
1.50.00-1.60.00: code someone added there later says nothing about SimTex's routine).

Usage:  python3 tools/simtex_empty_routines_doc.py [--reseed] [--piethawn PATH]
"""

import argparse
import csv
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import simtex_paths as paths  # noqa: E402

DEFAULT_PIETHAWN = os.path.join(os.path.dirname(paths.HOME), 'Piethawn', 'Piethawn')
DATA = os.path.join(paths.DOC_DIR, 'SimTex-Empty-Routines.tsv')
NOTES = os.path.join(paths.DOC_DIR, 'SimTex-Tier3-Notes.tsv')
SHARED = os.path.join(os.path.dirname(paths.HOME), 'doc', 'EMPTY_ROUTINES.md')
SEE = {'MOM': 'ReMoM/doc/MoM-Empty-Routines.md', 'MOO1': 'moo1_130/docs/EMPTY_ROUTINES.txt',
       'MOO2': 'moo2_131/moo2-source/docs/EMPTY_ROUTINES.txt'}
SHARED_REL = 'STU-Extras/doc/EMPTY_ROUTINES.md'
WORD = {'empty': 'empty', 'constant': 'returns a constant', 'code': 'has code',
        '-': 'not matched (the release name sync placed no routine of that name)'}
HAND = {   # what the bytes alone don't say; keyed by the IDA name in the reference release
    'o62p07_Empty_pFxn': 'tests troop_count >= 1, then returns 0 on both paths (a dead test)',
    'Unit_Has_WindWalkingItem': 'a named predicate that always gives the same answer; its seven callers ask about a '
                                'unit\'s wind-walking item',
    'Play_Standard_Click_MGC': 'MAGIC\'s Play_Standard_Click: empty in MAGIC (no click sound there)',
    'Load_TERRSTAT': 'the TERRSTAT loader',
    'NPC_To_Human_Diplomacy_': 'the 1.31 "code" is IDA\'s function boundary (IDA has no function at the symbol; '
                               'Piethawn review: IDA boundary), not a body',
}


def read_tsv(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def release_text(releases):
    runs = []
    for item in releases.split():
        rel, sh = item.split('=')
        rel = rel.replace('MOMDEM', 'demo').replace('MOM', '').replace('MOO2', '').replace('MOO1', '')
        if runs and runs[-1][0] == sh:
            runs[-1][2] = rel
        else:
            runs.append([sh, rel, rel])
    if len(runs) == 1:
        return f'{WORD[runs[0][0]]} in every SimTex release'
    return '; '.join(f'{WORD[sh]} in {a}' + (f'-{b}' if b != a else '') for sh, a, b in runs)


def seeded_note(r):
    game = r['routine'].split('.')[0]
    parts = []
    if r['ida_name'] in HAND:
        parts.append(HAND[r['ida_name']])
    parts.append(release_text(r['releases']))
    calls = [c for c in r['called_by'].split(',') if c and not c.startswith('NX_j_')]
    if calls:
        parts.append('called by ' + ', '.join(calls))
    if any(c.startswith('NX_j_') for c in r['called_by'].split(',')):
        parts.append('its overlay stub is never called (NX_j_)')
    if r['address_taken_in']:
        parts.append('address taken in ' + r['address_taken_in'])
    if not calls and not r['called_by'] and not r['address_taken_in'] and game != 'MOO2':
        parts.append('no reference in code (perhaps a callback stored in data)')
    if game == 'MOO2':
        parts.append('SimTex\'s own name for an empty routine (debug symbol)')
    return '; '.join(parts)


def cell(s):
    return s.replace('|', '\\|')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--reseed', action='store_true', help='rewrite every note from the data (loses hand edits)')
    ap.add_argument('--piethawn', default=DEFAULT_PIETHAWN)
    args = ap.parse_args()
    rows = read_tsv(DATA)
    today = datetime.date.today().isoformat()

    notes = {} if args.reseed or not os.path.exists(NOTES) else {r['routine']: r for r in read_tsv(NOTES)}
    for r in rows:
        if r['routine'] not in notes:
            game = r['routine'].split('.')[0]
            notes[r['routine']] = {'routine': r['routine'], 'note': seeded_note(r),
                                   'see': f'{SEE[game]}; {SHARED_REL}', 'date': today}
    with open(NOTES, 'w', encoding='utf-8', newline='\n') as f:
        f.write('routine\tnote\tsee\tdate\n')
        for k in sorted(notes):
            n = notes[k]
            f.write(f"{n['routine']}\t{n['note']}\t{n['see']}\t{n['date']}\n")

    mods = {}
    with open(os.path.join(args.piethawn, 'in', 'moo2', 'ORION2.debug-names.tsv'), encoding='utf-8') as f:
        for r in csv.reader(f, delimiter='\t'):
            if r[2] == 'code':
                mods[r[5]] = r[4]

    L = []
    A = L.append
    A('# Empty routines in Master of Orion 1, Master of Magic and Master of Orion 2\n')
    A('Shared notes on routines that do nothing, or only return a constant, in some or all of SimTex\'s releases. '
      'Built by the SimTex_Styles session from the IDA exports of every release '
      '(`SimTex_Styles/tools/simtex_empty_routines.py`, `simtex_empty_routines_doc.py`).\n')
    A('## Why they matter\n')
    A('- **Naming.** A routine\'s name should come from what it does. An empty routine does nothing, so the name ledger '
      '(`SimTex_Styles/ledger/`) gives it no invented name; it gets a note instead '
      '(`SimTex_Styles/doc/SimTex-Tier3-Notes.tsv`). A name is given only where the callers say what the routine was for.')
    A('- **History.** Many were real routines once: a debug writer compiled out for release, a loader whose feature was '
      'cut, a hook one programmer kept. A few change between SimTex\'s releases.')
    A('- **SimTex kept them, with names.** MoO2\'s debug symbols name its empty routines (below): the only direct '
      'evidence of what SimTex called routines like these.\n')
    A('## How they were found\n')
    A('From the bytes of every function in the IDA exports (`J:\\STU_DASM\\IDA55_*\\<EXE>.idb.ida55-functions.json`; '
      'MoO2 1.31: Piethawn `in/moo2/ORION2.idb.ida55-functions.json`):\n')
    A('| Shape | 16-bit (MoO1, MoM; Borland C++) | 32-bit (MoO2; Watcom) |')
    A('|---|---|---|')
    A('| empty | `55 8B EC [EB 00] [5D] CB` (`push bp / mov bp,sp / pop bp / retf`) | `C3` (`ret`) |')
    A('| constant | the same around `33 C0` (`xor ax,ax`) or `B8 nn nn` (`mov ax,n`) | `31 C0` / `B8 nn nn nn nn`, then `ret` |\n')
    A('`EB 00` is Borland\'s jump to the epilogue after `return`.\n')
    A('**Releases.** Only SimTex\'s releases count:')
    A('- MoO1: 1993-09-10, 1993-09-27, 1993-10-08, 1.2, 1.3 (reference: official 1.3).')
    A('- MoM: the demo (MAGIC only), 1.00, 1.01, 1.10, 1.20, 1.30, 1.31 (reference: official 1.31).')
    A('- MoO2: 1.1, 1.2, 1.3, 1.31, 1.31 German (reference: 1.31).\n')
    A('The Insecticide patch (1.40n) and the community patches (1.50.00-1.60.00) are left out: code someone added there '
      'later says nothing about what SimTex\'s routine was. Releases are matched by name (the release name sync gave every '
      'MoM and MoO1 release the reference release\'s names; every MoO2 version has its own debug symbols). Compiler runtime '
      'and overlay-manager routines (`_dummy`, `_Ovr_Placeholder1`) are left out: they are Borland\'s, not SimTex\'s. The '
      'data, with callers, is `SimTex_Styles/doc/SimTex-Empty-Routines.tsv`.\n')
    A('Names in the MoM and MoO1 tables are the IDA database names, for finding the routine. They are not SimTex\'s '
      'names; MoO2\'s are.\n')
    A('## Master of Orion 2: SimTex\'s own names\n')
    A('| Routine | Name | Module | Shape |')
    A('|---|---|---|---|')
    for r in rows:
        if r['routine'].startswith('MOO2'):
            n = r['ida_name']
            A(f"| `{r['routine']}` | `{n.rstrip('_')}` | `{cell(mods.get(n, '-'))}` | {r['ref_shape']} |")
    A('\nBy kind:\n')
    A('- **Per-programmer defaults:** `Ken_Defaults` (KEN.C), `Eric_Defaults` (ERIC.C).')
    A('- **Data writers emptied for release:** `Write_Map_Gen_Data`, `Write_Other_Mapgen_Stuff`, `Write_Score_To_File`, '
      '`Write_Fltscrn_Big_Icon_Data`.')
    A('- **Loaders and setup for cut or moved features:** `Load_Veggie_Anims`, `Load_People`, `Load_Troop_Anims`, '
      '`Init_Officers`, `Init_Colonies`.')
    A('- **Null callbacks:** `Null_Autofunction`, `Fiz_Game_Popup_Autofuction` (SimTex\'s spelling), '
      '`Draw_Dummy_Turn_Summary_Subscreen`.')
    A('- **Constants where a computation was:** `Defensive_Bonus`, `Generate_Home_Worlds_1`, the four '
      '`Star_Name_Popup_*_Center_*`.\n')
    for game, title in (('MOM', 'Master of Magic'), ('MOO1', 'Master of Orion 1')):
        A(f'## {title}\n')
        A('| Routine | IDA name | Shape (reference release) | Note |')
        A('|---|---|---|---|')
        for r in rows:
            if r['routine'].startswith(game):
                A(f"| `{r['routine']}` | `{cell(r['ida_name'])}` | {r['ref_shape']} | {cell(notes[r['routine']]['note'])} |")
        A('')
    A('## Changes between SimTex\'s releases\n')
    for r in rows:
        shapes = {p.split('=')[1] for p in r['releases'].split()} - {'-'}
        if len(shapes) > 1:
            A(f"- `{r['routine']}` `{r['ida_name']}`: {notes[r['routine']]['note']}")
    A('\n## Per-game notes\n')
    A('Each game project keeps the longer story of its own routines (what the callers did with them, what the routine '
      'was in other releases, bugs that follow from them):\n')
    A('- Master of Magic: `ReMoM/doc/MoM-Empty-Routines.md`')
    A('- Master of Orion 1: `moo1_130/docs/EMPTY_ROUTINES.txt`')
    A('- Master of Orion 2: `moo2_131/moo2-source/docs/EMPTY_ROUTINES.txt`')
    with open(SHARED, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(L) + '\n')
    print(f'{len(notes)} notes -> {NOTES}\n{SHARED}')


if __name__ == '__main__':
    main()
