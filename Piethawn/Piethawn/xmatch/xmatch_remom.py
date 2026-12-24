"""Harvest Chris's cross-game labels from ReMoM (../ReMoM/MoM/src/*.c) and bridge them to mom131-source-map names.
Log: docs/XMATCH_SEMANTIC_LOG.txt.

ReMoM function headers carry (any subset, above the definition):
    // WZD o85p14                                   overlay 85, procedure 14 of WIZARDS.EXE (sNNpMM = resident seg)
    // MoO2  Module: DIPLOMAC  Break_Treaties_()   the MoO2 original (Simtex) module + name
    // 1oom  game\\game_diplo.c  game_diplo_break_treaty()   the 1oom (MoO1 reimplementation) function
Bridge to mom131-source-map: overlays are numbered in link order (build/WIZARDS.RSP, from the first /o module) from
an OFFSET found by trying offsets and scoring name-word agreement between ReMoM's name and mom131's p-th function.

    python -I tools/xmatch_remom.py     -> work/xmatch/remom_labels.tsv (every labelled ReMoM function, bridged)
"""
import collections
import glob
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PIETHAWN = os.path.normpath(os.path.join(HERE, '..'))
DEVEL = 'C:/STU/devel'
MOO1 = DEVEL + '/moo1_130'                       # MoO1 1.3's C sources and its re/<prog>_mom_match.tsv
XDATA = os.path.join(HERE, 'data')               # concept map, answer key, review sheets (brought from moo1_130)
WORK = os.path.join(PIETHAWN, 'out', 'xmatch')   # features and rankings (regenerated, untracked)
REMOM = DEVEL + '/ReMoM/MoM/src'
MOM = DEVEL + '/mom131-source-map'

TAG = re.compile(r'^//\s*(WZD|MGC)\s+([os])(\d+)p(\d+)\b')
MOO2 = re.compile(r'^//\s*MoO2\s+Module:\s*(\S+)\s+(\w+)')
OOM = re.compile(r'^//\s*1oom:?\s+(\S+\.c)\s+(\w+)\(')
DEF = re.compile(r'^[A-Za-z_][\w \t\*]*?\b(\w+)\s*\([^;]*$')


def remom_labels():
    out = []
    for f in sorted(glob.glob(REMOM + '/*.c')):
        lines = open(f, encoding='latin-1').read().split('\n')
        cur = None
        for i, l in enumerate(lines):
            m = TAG.match(l)
            if m:
                cur = {'exe': m.group(1), 'kind': m.group(2), 'ovl': int(m.group(3)), 'proc': int(m.group(4)),
                       'moo2_mod': '', 'moo2_name': '', 'oom_file': '', 'oom_fn': '', 'file': os.path.basename(f)}
                continue
            if cur is None:
                continue
            m = MOO2.match(l)
            if m:
                cur['moo2_mod'], cur['moo2_name'] = m.group(1), m.group(2)
                continue
            m = OOM.match(l)
            if m:
                cur['oom_file'], cur['oom_fn'] = m.group(1).replace('\\', '/'), m.group(2)
                continue
            if l and not l[0].isspace() and not l.startswith(('/', '*', '#', '{', '}')):
                m = DEF.match(l)
                if m and m.group(1) not in ('if', 'while', 'for', 'switch', 'return'):
                    cur['remom_name'] = m.group(1)
                    out.append(cur)
                    cur = None
    return out


def overlay_modules(rsp):
    mods, on = [], False
    for tok in re.split(r'[+\s]+', open(rsp).read()):
        if tok == '/o':
            on = True
            continue
        if tok in ('/o-',):
            on = False
        if on and tok and not tok.startswith('/'):
            mods.append(re.sub(r'\.OBJ$', '', tok.upper()))
    return mods


def words(n):
    return {w.lower() for w in re.findall(r'[A-Z]+(?![a-z])|[A-Z]?[a-z]+', n.replace('_', ' ')) if len(w) > 2}


def main():
    labels = remom_labels()
    mom = collections.defaultdict(list)  # module (upper, no ext) -> names in file order
    for l in open(os.path.join(WORK, 'feat_mom.jsonl'), encoding='utf-8'):
        r = json.loads(l)
        mom[os.path.splitext(r['file'].split('/')[-1])[0].upper()].append(r['name'])
    mods = overlay_modules(MOM + '/build/WIZARDS.RSP')
    wl = [x for x in labels if x['exe'] == 'WZD' and x['kind'] == 'o']
    best = None
    for off in range(40, 61):
        for base in (0, 1):  # proc numbering 0- or 1-based
            hit = tot = 0
            for x in wl:
                k = x['ovl'] - off
                if 0 <= k < len(mods):
                    names = mom.get(mods[k], [])
                    p = x['proc'] - base
                    if 0 <= p < len(names):
                        tot += 1
                        hit += bool(words(x['remom_name']) & words(names[p]))
            if best is None or hit > best[0]:
                best = (hit, tot, off, base)
    hit, tot, off, base = best
    print('labelled ReMoM functions: %d (WZD overlay %d); with MoO2 label %d; with 1oom label %d' % (
        len(labels), len(wl), sum(bool(x['moo2_name']) for x in labels), sum(bool(x['oom_fn']) for x in labels)))
    print('bridge: overlay number - %d = index in WIZARDS.RSP /o list, proc %d-based; name-word agreement %d / %d' % (
        off, base, hit, tot))
    rows = []
    for x in labels:
        mom_name, agree = '', ''
        if x['exe'] == 'WZD' and x['kind'] == 'o':
            k = x['ovl'] - off
            if 0 <= k < len(mods):
                names = mom.get(mods[k], [])
                p = x['proc'] - base
                if 0 <= p < len(names):
                    mom_name = names[p]
                    agree = 'Y' if words(x['remom_name']) & words(mom_name) else 'n'
        rows.append((x['exe'], '%s%02dp%02d' % (x['kind'], x['ovl'], x['proc']), x['remom_name'], mom_name, agree,
                     x['moo2_mod'], x['moo2_name'], x['oom_file'], x['oom_fn'], x['file']))
    with open(os.path.join(WORK, 'remom_labels.tsv'), 'w', encoding='utf-8') as fo:
        fo.write('exe\ttag\tremom_name\tmom131_name\tname_words_agree\tmoo2_module\tmoo2_name\toom_file\toom_fn\tremom_file\n')
        for r in rows:
            fo.write('\t'.join(map(str, r)) + '\n')
    print('wrote', os.path.join(WORK, 'remom_labels.tsv'))


if __name__ == '__main__':
    main()
