"""Review sheet for Chris: the most confident cross-game pairs, with both comments, for a SAME / RELATED / NOT verdict.
Filled verdicts are imported into re/xmatch/gold.tsv by tools/xmatch_gold_seed.py (source HAND-REVIEW).
Log: docs/XMATCH_SEMANTIC_LOG.txt.

  python -I tools/xmatch_review.py [Q T] [--n 60]   (default moo1 mom; needs work/xmatch/rank_<q>_<t>.tsv)
  -> re/xmatch/review_<q>_<t>.tsv   (an existing sheet's filled verdicts are KEPT; new rows appended)

Order: score x margin (confident AND unambiguous first); pairs already in gold are skipped. same_name = Y flags pairs
whose names are identical - MoO1 names were partly carried from MoM, so the name is no evidence there.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PIETHAWN = os.path.normpath(os.path.join(HERE, '..'))
DEVEL = 'C:/STU/devel'
MOO1 = DEVEL + '/moo1_130'                       # MoO1 1.3's C sources and its re/<prog>_mom_match.tsv
XDATA = os.path.join(HERE, 'data')               # concept map, answer key, review sheets (brought from moo1_130)
WORK = os.path.join(PIETHAWN, 'out', 'xmatch')   # features and rankings (regenerated, untracked)
XM = XDATA
SUF = '_lib' if '--lib' in sys.argv else ''   # library sheet: MoO2 (Simtex) names <-> ours
COLS = ['verdict', 'q_game', 'q_name', 't_game', 't_name', 'score', 'margin', 'same_name', 'runner_up', 'q_comment',
        't_comment']


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    qg, tg = (args + ['moo1', 'mom'])[:2]
    n = int(sys.argv[sys.argv.index('--n') + 1]) if '--n' in sys.argv else 60
    cm = {}
    for g in (qg, tg):
        for l in open(os.path.join(WORK, 'feat_%s.jsonl' % g), encoding='utf-8'):
            r = json.loads(l)
            cm[(g, r['name'])] = (r['comment'] or r['file'].split('/')[-1])[:220].replace('\t', ' ')
    gold = set()
    paired = set()   # (game, name) that already has a SAME partner in the other game of this sheet
    for l in open(os.path.join(XM, 'gold.tsv'), encoding='utf-8'):
        c = l.rstrip('\n').split('\t')
        if len(c) >= 5 and not l.startswith('#'):
            gold.add((c[0], c[1], c[2], c[3]))
            gold.add((c[2], c[3], c[0], c[1]))
            if c[4] == 'SAME' and {c[0], c[2]} == {qg, tg}:
                paired.add((c[0], c[1]))
                paired.add((c[2], c[3]))
    best = {}
    for l in open(os.path.join(WORK, 'rank_%s_%s%s.tsv' % (qg, tg, SUF)), encoding='utf-8').read().splitlines()[1:]:
        c = l.split('\t')
        if c[2] == '1':
            best[c[0]] = [c[3], float(c[5]), float(c[6]), '']
        elif c[2] == '2' and c[0] in best:
            best[c[0]][3] = '%s %.3f' % (c[3], float(c[5]))
    rows = []
    for q, (t, s, m, ru) in best.items():
        if (qg, q, tg, t) in gold or (q == t and '--same-name' not in sys.argv) \
                or (qg, q) in paired or (tg, t) in paired:
            continue
        rows.append((s * m, [' ', qg, q, tg, t, '%.3f' % s, '%.3f' % m, 'Y' if q == t else '', ru,
                             cm.get((qg, q), ''), cm.get((tg, t), '')]))
    rows.sort(key=lambda x: -x[0])
    path = os.path.join(XM, 'review_%s_%s%s.tsv' % (qg, tg, SUF))
    old = []
    if os.path.exists(path):
        old = [l.rstrip('\n').split('\t') for l in open(path, encoding='utf-8') if not l.startswith(('#', 'verdict\t'))]
    have = {(r[2], r[4]) for r in old}
    new = [r for _, r in rows if (r[2], r[4]) not in have][:max(0, n - len(old))]
    with open(path, 'w', encoding='utf-8') as fo:
        fo.write('# Review sheet (tools/xmatch_review.py). Fill the verdict column: SAME (same job, one-to-one) / RELATED '
                 '(same area, partial) / NOT. Leave blank to skip.\n# Then: python -I tools/xmatch_gold_seed.py imports '
                 'filled rows into gold.tsv (source HAND-REVIEW).\n')
        fo.write('\t'.join(COLS) + '\n')
        for r in old + new:
            fo.write('\t'.join(r) + '\n')
    print('%s: %d rows (%d kept, %d new); same-name rows: %d' % (path, len(old) + len(new), len(old), len(new),
                                                                 sum(r[7] == 'Y' for r in old + new)))


if __name__ == '__main__':
    main()
