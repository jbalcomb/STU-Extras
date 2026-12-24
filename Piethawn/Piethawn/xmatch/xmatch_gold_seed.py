"""Grow the cross-game answer key from LABELS (not from the ranker). Re-runnable: rewrites only rows whose source it owns.
Log: docs/XMATCH_SEMANTIC_LOG.txt.

  python -I tools/xmatch_gold_seed.py
inputs:  work/xmatch/remom_labels.tsv (tools/xmatch_remom.py), work/xmatch/moo2_globals.txt + moo2_modules.txt
         (moo2-source/tools/wdbg.py on ORION2.EXE 1.31, C:\\STU_DASM\\_MoO2v131), ReMoM/MoM/src/*.c
outputs: re/xmatch/gold.tsv      + rows source REMOM-MOO2 (Chris's "// MoO2 Module:" labels: mom <-> moo2, SAME)
                                 + rows source CHAIN-1OOM (Chris's "// 1oom" label -> 1oom fn -> MoO1 fn ranked #1 by
                                   tools/xmatch_rank.py oom moo1; mom <-> moo1, SAME, to be confirmed)
         re/xmatch/lineage.tsv   one-sided markers: code that CAME FROM another game
         work/xmatch/moo2_symbols.tsv   MoO2 code symbols: name (Watcom '_' dropped), address, module path
"""
import collections
import glob
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PIETHAWN = os.path.normpath(os.path.join(HERE, '..'))
DEVEL = 'C:/STU/devel'
MOO1 = DEVEL + '/moo1_130'                       # MoO1 1.3's C sources and its re/<prog>_mom_match.tsv
XDATA = os.path.join(HERE, 'data')               # concept map, answer key, review sheets (brought from moo1_130)
WORK = os.path.join(PIETHAWN, 'out', 'xmatch')   # features and rankings (regenerated, untracked)
XM = XDATA
OWNED = ('REMOM-MOO2', 'CHAIN-1OOM', 'HAND-REVIEW', 'CARRIED-NAME', 'TRANSITIVE')


def moo2_symbols():
    mods = {}
    for l in open(os.path.join(WORK, 'moo2_modules.txt'), encoding='utf-8'):
        m = re.match(r'\s*(\d+)\s+(\S+)', l)
        if m:
            mods[int(m.group(1))] = m.group(2)
    syms = []
    for l in open(os.path.join(WORK, 'moo2_globals.txt'), encoding='utf-8'):
        m = re.match(r'(\d:[0-9a-f]+)\s+code\s+mod\s+(\d+)\s+(\S+)', l)
        if m:
            syms.append((m.group(3), m.group(1), mods.get(int(m.group(2)), '?')))
    with open(os.path.join(WORK, 'moo2_symbols.tsv'), 'w', encoding='utf-8') as fo:
        fo.write('name\tdecorated\taddr\tmodule\n')
        for n, a, mod in syms:
            fo.write('%s\t%s\t%s\t%s\n' % (n.rstrip('_'), n, a, mod))
    return {n.rstrip('_'): (a, mod) for n, a, mod in syms}


def remom_marker_functions(marker):
    """ReMoM function names whose body mentions marker."""
    out = set()
    for f in glob.glob(DEVEL + '/ReMoM/MoM/src/*.c'):
        cur = None
        for l in open(f, encoding='latin-1'):
            m = re.match(r'^[A-Za-z_][\w \t\*]*?\b(\w+)\s*\([^;]*$', l)
            if m and m.group(1) not in ('if', 'while', 'for', 'switch', 'return'):
                cur = m.group(1)
            elif l.startswith('}'):
                cur = None
            elif cur and marker in l:
                out.add(cur)
    return out


def main():
    sym = moo2_symbols()
    lab = [l.rstrip('\n').split('\t') for l in open(os.path.join(WORK, 'remom_labels.tsv'), encoding='utf-8')][1:]
    rows = []
    for exe, tag, rn, mn, agree, m2mod, m2name, oomf, oomfn, rf in lab:
        if m2name and mn:
            n2 = m2name.rstrip('_')
            where = ('%s %s' % sym[n2]) if n2 in sym else 'NOT IN ORION2.EXE symbols'
            rows.append(('mom', mn, 'moo2', n2, 'SAME', 'REMOM-MOO2',
                         'ReMoM %s %s %s (MoO2 %s; %s)' % (rf, tag, rn, m2mod, where)))
    # 1oom chain: confirmed by hand reading on 2026-11-16 for the two below (ranker #1, margin clear; see log)
    chain = {'game_diplo_break_treaty': 'Diplo_Break_Treaty', 'game_diplo_start_war': 'Diplo_Declare_War'}
    for exe, tag, rn, mn, agree, m2mod, m2name, oomf, oomfn, rf in lab:
        if oomfn in chain and mn:
            rows.append(('mom', mn, 'moo1', chain[oomfn], 'SAME', 'CHAIN-1OOM',
                         'ReMoM %s %s labelled 1oom %s; xmatch_rank oom->moo1 #1 = %s. Chris: "pretty sure" (Break_Treaties)'
                         % (tag, rn, oomfn, chain[oomfn])))
    # identical non-library names in MoO1 and MoM C: MoO1 names were carried from MoM (mom_xmatch / hand naming) -
    # SAME, PROVISIONAL; the name is NOT independent evidence (evaluate with names hidden)
    import json
    lib = set()
    for p in ('orion', 'starmap'):
        for l in open(os.path.join(MOO1, 're', p + '_mom_match.tsv'), encoding='utf-8').read().splitlines()[1:]:
            c = l.split('	')
            if len(c) > 4 and c[2] in ('exact', 'callgraph') and c[4]:
                lib.add(c[4])
    names = {}
    for g in ('moo1', 'mom'):
        names[g] = {json.loads(l)['name'] for l in open(os.path.join(WORK, 'feat_%s.jsonl' % g), encoding='utf-8')}
    have = {(r[1], r[3]) for r in rows}
    for n in sorted((names['moo1'] & names['mom']) - lib):
        if (n, n) not in have and n not in ('main',):
            rows.append(('moo1', n, 'mom', n, 'SAME', 'CARRIED-NAME', 'identical name in both C trees; PROVISIONAL'))
    # Chris's verdicts from the review sheets (tools/xmatch_review.py)
    for rp in glob.glob(os.path.join(XM, 'review_*.tsv')):
        for l in open(rp, encoding='utf-8'):
            c = l.rstrip('\n').split('\t')
            if l.startswith(('#', 'verdict\t')) or len(c) < 5:
                continue
            v = c[0].strip().upper()
            if v in ('SAME', 'RELATED', 'NOT'):
                rows.append((c[1], c[2], c[3], c[4], v, 'HAND-REVIEW',
                             '%s score %s margin %s' % (os.path.basename(rp), c[5], c[6])))
    path = os.path.join(XM, 'gold.tsv')
    keep = [l for l in open(path, encoding='utf-8') if not any('\t%s\t' % o in l for o in OWNED)]
    # TRANSITIVE: a ~ b (one pair of games) and b ~ c (another) -> a ~ c; SAME only; never through a NOT / RELATED.
    same = []
    for r in [tuple(l.rstrip('\n').split('\t')) for l in keep if not l.startswith(('#', 'game_a\t'))] + rows:
        if len(r) >= 6 and r[4] == 'SAME':
            same.append((r[0], r[1], r[2], r[3], r[5]))
            same.append((r[2], r[3], r[0], r[1], r[5]))
    by = collections.defaultdict(list)
    for ga, a, gb, b, src in same:
        by[(ga, a)].append((gb, b, src))
    have = {(ga, a, gb, b) for ga, a, gb, b, src in same}
    trans = set()
    for ga, a, gb, b, s1 in same:
        for gc, c, s2 in by[(gb, b)]:
            if gc not in (ga, gb) and (ga, a, gc, c) not in have and (gc, c, ga, a) not in trans:
                trans.add((ga, a, gc, c, gb, b, s1, s2))
    order = {'moo1': 0, 'oom': 1, 'mom': 2, 'moo2': 3}
    done = set()
    for ga, a, gc, c, gb, b, s1, s2 in sorted(trans):
        if order[ga] > order[gc]:   # one orientation per pair: older game first
            ga, a, gc, c = gc, c, ga, a
        if (ga, a, gc, c) in done:
            continue
        done.add((ga, a, gc, c))
        rows.append((ga, a, gc, c, 'SAME', 'TRANSITIVE', 'via %s %s (%s + %s)' % (gb, b, s1, s2)))
    with open(path, 'w', encoding='utf-8') as fo:
        fo.writelines(keep)
        for r in rows:
            fo.write('\t'.join(r) + '\n')
    # lineage markers
    name_of = {(r[2]): r[3] for r in lab}   # remom name -> mom131 name
    lin = ['# One-sided lineage markers (Chris 2026-11-16): code that CAME FROM another game. Not pairs - a prior for the ranker.\n',
           'game\tname\tfrom\tevidence\n']
    for rn in sorted(remom_marker_functions('MOO_MONSTER_PLAYER_IDX')):
        lin.append('mom\t%s\tmoo1\tReMoM %s uses MOO_MONSTER_PLAYER_IDX\n' % (name_of.get(rn) or '?' + rn, rn))
    for n, (a, mod) in sorted(sym.items()):
        if 'Hero' in n:
            lin.append('moo2\t%s\tmom\tORION2.EXE symbol name contains Hero (%s %s)\n' % (n, a, mod))
    open(os.path.join(XM, 'lineage.tsv'), 'w', encoding='utf-8').writelines(lin)
    print('moo2 code symbols %d; gold rows written: %s; lineage markers %d' % (
        len(sym), dict(collections.Counter(r[5] for r in rows)), len(lin) - 2))


if __name__ == '__main__':
    main()
