"""Cross-game semantic matching, step 2: rank candidate partners by TF-IDF cosine over GAME-NEUTRAL feature groups.
Input: work/xmatch/feat_<game>.jsonl (tools/xmatch_feat.py). Log: docs/XMATCH_SEMANTIC_LOG.txt.

    python -I tools/xmatch_rank.py [QUERY_GAME] [TARGET_GAME] [--top N]     (default moo1 mom, top 5)
      -> work/xmatch/rank_<q>_<t>.tsv   one row per (query function, candidate): score + per-group scores
      -> prints an evaluation on re/xmatch/gold.tsv (rank of the true partner; ablations)

Neutralising (each game's own identifiers never overlap, so they are mapped or dropped):
  C:   concepts (from concepts.tsv: name words, globals, structs)           kept
  LIB: calls to the shared engine library (same name in MoM and MoO1)      kept
  NW / CW: name / comment words -> concept if the word is in concepts.tsv for that game, else the word itself
  NUM, STR (lowercased, digits -> #), F (field names - weak)                kept
  game-specific CALL / G / GF / ST                                          dropped here (call-graph step later)
  metrics: one group, similarity = 1 / (1 + mean |log ratio|)
Functions in the shared-library set are excluded on both sides (already matched by binary).
"""
import collections
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PIETHAWN = os.path.normpath(os.path.join(HERE, '..'))
DEVEL = 'C:/STU/devel'
MOO1 = DEVEL + '/moo1_130'                       # MoO1 1.3's C sources and its re/<prog>_mom_match.tsv
XDATA = os.path.join(HERE, 'data')               # concept map, answer key, review sheets (brought from moo1_130)
WORK = os.path.join(PIETHAWN, 'out', 'xmatch')   # features and rankings (regenerated, untracked)
GROUPS = ['C', 'LIB', 'NW', 'CW', 'NUM', 'STR', 'F', 'CG', 'MET']
CSLS_K = 10
DAMP = float(sys.argv[sys.argv.index('--damp') + 1]) if '--damp' in sys.argv else 2.0   # 2: best on HAND gold
GOLD_SRC = sys.argv[sys.argv.index('--gold-src') + 1].split(',') if '--gold-src' in sys.argv else None
JOINT = '--joint' in sys.argv   # per-group default: better on the seed gold (log 2026-11-16)
WEIGHTS = {'C': 1.0, 'LIB': 1.0, 'NW': 1.0, 'CW': 1.0, 'NUM': 0.5, 'STR': 1.0, 'F': 0.3, 'CG': 1.0, 'MET': 0.5}
NO_CG = '--no-cg' in sys.argv


def load_concept_words():
    m = collections.defaultdict(list)
    for l in open(os.path.join(XDATA, 'concepts.tsv'), encoding='utf-8'):
        if l.startswith('#') or l.startswith('concept\t') or not l.strip():
            continue
        c, g, k, t = l.rstrip('\n').split('\t')[:4]
        if k == 'word':
            m[(g, t.lower())].append(c)
    return m


def lib_names():
    lib = set()
    for p in ('orion', 'starmap'):
        for l in open(os.path.join(MOO1, 're', p + '_mom_match.tsv'), encoding='utf-8').read().splitlines()[1:]:
            c = l.split('\t')
            if len(c) > 4 and c[2] in ('exact', 'callgraph') and c[4]:
                lib.add(c[4])
    return lib


LIBSET = set()


def neutral(rec, cw):
    g = rec['game']
    bags = {k: collections.Counter() for k in GROUPS if k != 'MET'}
    bags['CG'].update(rec.get('cg', ()))
    for f in rec['feats']:
        kind, val = f.split(':', 1)
        if kind == 'NUM':   # absolute value: C writes -200 as unary minus on 200, the binary holds -200
            bags['NUM'][val.lstrip('-')] += 1
        elif kind in ('C', 'LIB', 'F'):
            bags[kind][val] += 1
        elif kind == 'CALL' and g == 'moo2' and val in LIBSET:
            bags['LIB'][val] += 1   # MoO2 binary records: calls to the ~40 library names shared with ours
        elif kind == 'STR':
            bags['STR'][re.sub(r'\d+', '#', val.lower())] += 1
        elif kind in ('NW', 'CW'):
            cs = cw.get((g, val))
            for c in cs or [val]:
                bags[kind][('@' + c) if cs else c] += 1
    return bags


def tfidf(bags_list):
    """bags_list: list of Counter -> list of {tok: weight} L2-normalised; idf over this corpus."""
    df = collections.Counter()
    for b in bags_list:
        df.update(b.keys())
    n = len(bags_list)
    out = []
    for b in bags_list:
        v = {t: (1 + math.log(c)) * math.log((n + 1) / (df[t] + 0.5)) for t, c in b.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        out.append({t: x / norm for t, x in v.items()})
    return out


def met_sim(a, b):
    ks = ('loops', 'ifs', 'switches', 'returns', 'maxdepth', 'params', 'calls')
    d = [abs(math.log((a[k] + 1) / (b[k] + 1))) for k in ks]
    return 1.0 / (1.0 + sum(d) / len(d))


LIBMODE = '--lib' in sys.argv   # rank LIBRARY code: ours = the shared-library set, MoO2 = outside D:/L:\MOX


def load(game, lib):
    recs = [json.loads(l) for l in open(os.path.join(WORK, 'feat_%s.jsonl' % game), encoding='utf-8')]
    if game == 'moo2':
        game_code = [r for r in recs if '/MOX/' in r['file'].upper()]
        return [r for r in recs if r not in game_code] if LIBMODE else game_code
    if LIBMODE:
        return [r for r in recs if r['name'] in lib]
    return [r for r in recs if r['name'] not in lib]


def call_graph(game):
    """callees / callers by name over ALL of a game's records (library included)."""
    callees, callers = collections.defaultdict(set), collections.defaultdict(set)
    for l in open(os.path.join(WORK, 'feat_%s.jsonl' % game), encoding='utf-8'):
        r = json.loads(l)
        for f in r['feats']:
            if f.startswith('CALL:'):
                c = f[5:]
                if c != r['name']:
                    callees[r['name']].add(c)
                    callers[c].add(r['name'])
    return callees, callers


def add_cg(q, t, qg, tg, lib, extra=()):
    """Call-graph tokens (BinDiff-style propagation): a neighbour that is half of an ANCHOR pair (gold SAME, not
    library) becomes a shared token 'out:<pair>' (callee) / 'in:<pair>' (caller) on both sides."""
    if NO_CG:
        return 0
    pairs = [(a, b) for a, b in load_gold(qg, tg, all_sources=True) if a not in lib and b not in lib]
    if '--loo' in sys.argv:   # strict check: anchors exclude the pairs being evaluated (no mutual support)
        ev = set(load_gold(qg, tg))
        pairs = [x for x in pairs if x not in ev]
    have = set(pairs)
    pairs += [x[:2] for x in extra if x[:2] not in have]
    aq, at = collections.defaultdict(set), collections.defaultdict(set)
    for i, (a, b) in enumerate(pairs):
        aq[a].add(i)
        at[b].add(i)
    for recs, game, anc in ((q, qg, aq), (t, tg, at)):
        callees, callers = call_graph(game)
        for r in recs:
            toks = []
            for n in callees.get(r['name'], ()):
                toks += ['out:%d' % i for i in anc.get(n, ())]
            for n in callers.get(r['name'], ()):
                toks += ['in:%d' % i for i in anc.get(n, ())]
            r['cg'] = toks
    return len(pairs)


def rank(q, t, weights, top=10, csls=False):
    """q, t: lists of records (with r['vec'][group]). Returns {qi: [(score, ti, parts)]} best first."""
    index = {g: collections.defaultdict(list) for g in GROUPS if g != 'MET'}
    for ti, r in enumerate(t):
        for g, v in r['vec'].items():
            for tok, w in v.items():
                index[g][tok].append((ti, w))
    res = {}
    for qi, r in enumerate(q):
        parts = collections.defaultdict(lambda: collections.defaultdict(float))
        for g, v in r['vec'].items():
            if not weights.get(g):
                continue
            for tok, w in v.items():
                for ti, w2 in index[g].get(tok, ()):
                    parts[ti][g] += w * w2
        scored = []
        wsum = 1.0 if JOINT else sum(weights.values())
        for ti, p in parts.items():
            if DAMP and not JOINT:   # a group with 1-2 tokens saturates to cosine ~1: scale by evidence size
                for g in list(p):
                    nq, nt = len(r['vec'].get(g, ())), len(t[ti]['vec'].get(g, ()))
                    p[g] *= min(1.0, nq / DAMP) * min(1.0, nt / DAMP)
            if weights.get('MET'):
                p['MET'] = met_sim(r['metrics'], t[ti]['metrics'])
            if JOINT:   # dot products of one normalised vector: weights already inside; MET only breaks ties
                scored.append((sum(x for g, x in p.items() if g != 'MET' and weights.get(g)) + 0.01 * p.get('MET', 0), ti, dict(p)))
            else:
                scored.append((sum(weights.get(g, 0) * s for g, s in p.items()) / wsum, ti, dict(p)))
        res[qi] = scored
    if csls:
        # CSLS (hubness correction, from bilingual lexicon induction): s' = 2 s - r_q - r_t, r = mean of the k best
        # similarities of that item to the OTHER set. A target similar to everything (Gen_Roads) is pushed down.
        k = CSLS_K
        r_q = {qi: sum(sorted((x[0] for x in sc), reverse=True)[:k]) / k for qi, sc in res.items()}
        per_t = collections.defaultdict(list)
        for qi, sc in res.items():
            for s, ti, p in sc:
                per_t[ti].append(s)
        r_t = {ti: sum(sorted(v, reverse=True)[:k]) / k for ti, v in per_t.items()}
        for qi, sc in res.items():
            res[qi] = [(2 * s - r_q[qi] - r_t[ti], ti, p) for s, ti, p in sc]
    for qi in res:
        res[qi].sort(key=lambda x: -x[0])
        res[qi] = res[qi][:top]
    return res


def load_gold(qg, tg, all_sources=False):
    path = os.path.join(XDATA, 'gold.tsv')
    pairs = []
    if os.path.exists(path):
        for l in open(path, encoding='utf-8'):
            if l.startswith('#') or not l.strip() or l.startswith('game_a\t'):
                continue
            c = l.rstrip('\n').split('\t')
            ga, a, gb, b, verdict = c[:5]
            if verdict != 'SAME':
                continue
            if GOLD_SRC and not all_sources and (len(c) < 6 or c[5] not in GOLD_SRC):
                continue
            if (ga, gb) == (qg, tg):
                pairs.append((a, b))
            elif (gb, ga) == (qg, tg):
                pairs.append((b, a))
    return pairs


def evaluate(q, t, gold, weights, label, csls=False):
    qn = {r['name']: i for i, r in enumerate(q)}
    tn = {r['name']: i for i, r in enumerate(t)}
    usable = [(qn[a], tn[b]) for a, b in gold if a in qn and b in tn]
    if not usable:
        return
    res = rank(q, t, weights, top=len(t), csls=csls)   # all queries: CSLS needs every target's neighbourhood
    ranks = []
    for qi, ti in usable:
        order = [x[1] for x in res[qi]]
        ranks.append(order.index(ti) + 1 if ti in order else len(t))
    mrr = sum(1 / r for r in ranks) / len(ranks)
    print('  %-22s n=%3d  hit@1 %5.1f%%  hit@5 %5.1f%%  hit@20 %5.1f%%  MRR %.3f  median rank %d' % (
        label, len(ranks), 100 * sum(r <= 1 for r in ranks) / len(ranks), 100 * sum(r <= 5 for r in ranks) / len(ranks),
        100 * sum(r <= 20 for r in ranks) / len(ranks), mrr, sorted(ranks)[len(ranks) // 2]))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    qg, tg = (args + ['moo1', 'mom'])[:2]
    top = int(sys.argv[sys.argv.index('--top') + 1]) if '--top' in sys.argv else 5
    lib, cw = lib_names(), load_concept_words()
    LIBSET.update(lib)
    q, t = load(qg, lib), load(tg, lib)
    iters = int(sys.argv[sys.argv.index('--iter') + 1]) if '--iter' in sys.argv else 0
    extra = []
    for it in range(iters + 1):
        nanch = add_cg(q, t, qg, tg, lib, extra)
        vectorize(q, t, cw)
        print('round %d: call-graph anchors %d (gold SAME non-library + %d bootstrapped)' % (it, nanch, len(extra)))
        if it < iters:
            extra = bootstrap(q, t, qg, tg)
    write_boot(extra, qg, tg)
    gold = load_gold(qg, tg)
    if LIBMODE:   # answer key for library mode: identical names (only the no-name rows are honest)
        tn = {r['name'] for r in t}
        gold = [(r['name'], r['name']) for r in q if r['name'] in tn]
    report(q, t, gold, qg, tg, top)


def vectorize(q, t, cw):
    bags = [neutral(r, cw) for r in q + t]
    if JOINT:   # one vector: small groups cannot saturate to cosine 1.0 (log 2026-11-16)
        joint = []
        for b in bags:
            c = collections.Counter()
            for g, bag in b.items():
                for tok, n in bag.items():
                    c[g + '|' + tok] = n * WEIGHTS[g]
            joint.append(c)
        for r, v in zip(q + t, tfidf(joint)):
            r['vec'] = {g: {} for g in GROUPS if g != 'MET'}
            for k, x in v.items():
                g, tok = k.split('|', 1)
                r['vec'][g][tok] = x
    else:
        for g in GROUPS:
            if g == 'MET':
                continue
            vs = tfidf([b[g] for b in bags])
            for r, v in zip(q + t, vs):
                r.setdefault('vec', {})[g] = v


BOOT_MIN = float(sys.argv[sys.argv.index('--boot-min') + 1]) if '--boot-min' in sys.argv else 0.25    # bootstrap: mutual nearest neighbours with CSLS score >= BOOT_MIN and margin >= BOOT_MARGIN
BOOT_MARGIN = 0.03


def bootstrap(q, t, qg, tg):
    """Provisional anchors: q's best is t AND t's best (over all q) is q, score / margin above the bars."""
    res = rank(q, t, WEIGHTS, top=20, csls=True)
    best_q_for_t = {}
    for qi, lst in res.items():
        for s, ti, p in lst:
            if ti not in best_q_for_t or s > best_q_for_t[ti][0]:
                best_q_for_t[ti] = (s, qi)
    out = []
    for qi, lst in res.items():
        if not lst:
            continue
        s, ti, p = lst[0]
        m = s - lst[1][0] if len(lst) > 1 else s
        if s >= BOOT_MIN and m >= BOOT_MARGIN and best_q_for_t.get(ti, (0, -1))[1] == qi:
            out.append((q[qi]['name'], t[ti]['name'], s, m))
    return out


def write_boot(extra, qg, tg):
    """Audit file + precision against Chris's HAND-REVIEW verdicts (SAME / RELATED / NOT)."""
    verdict = {}
    for l in open(os.path.join(XDATA, 'gold.tsv'), encoding='utf-8'):
        c = l.rstrip('\n').split('\t')
        if len(c) >= 6 and not l.startswith('#'):
            if (c[0], c[2]) == (qg, tg):
                verdict[(c[1], c[3])] = c[4]
            elif (c[2], c[0]) == (qg, tg):
                verdict[(c[3], c[1])] = c[4]
    with open(os.path.join(WORK, 'boot_%s_%s.tsv' % (qg, tg)), 'w', encoding='utf-8') as fo:
        fo.write('query\tcandidate\tscore\tmargin\tgold_verdict\n')
        for a, b, s, m in extra:
            fo.write('%s\t%s\t%.3f\t%.3f\t%s\n' % (a, b, s, m, verdict.get((a, b), '')))
    if extra:
        c = collections.Counter(verdict.get((a, b), 'new') for a, b, s, m in extra)
        print('bootstrapped anchors: %d; vs gold verdicts: %s' % (len(extra), dict(c)))


def report(q, t, gold, qg, tg, top):
    print('%s -> %s: %d query functions, %d candidates (shared library excluded); gold pairs SAME: %d' % (
        qg, tg, len(q), len(t), len(gold)))
    if gold and '--no-eval' not in sys.argv:
        nonames = {k: v for k, v in WEIGHTS.items() if k not in ('NW', 'CW')}
        evaluate(q, t, gold, WEIGHTS, 'all groups')
        evaluate(q, t, gold, WEIGHTS, 'all groups + CSLS', csls=True)
        evaluate(q, t, gold, nonames, 'no name/comment words')
        evaluate(q, t, gold, nonames, 'no names + CSLS', csls=True)
        if '--quick' not in sys.argv:   # --quick: skip the per-group ablations, still write the ranking
            for g in GROUPS:
                evaluate(q, t, gold, {g: 1.0}, 'only ' + g)
    res = rank(q, t, WEIGHTS, top=top, csls='--no-csls' not in sys.argv)
    out = os.path.join(WORK, 'rank_%s_%s%s.tsv' % (qg, tg, '_lib' if LIBMODE else ''))
    with open(out, 'w', encoding='utf-8') as fo:
        fo.write('query\tquery_file\trank\tcandidate\tcand_file\tscore\tmargin\t' + '\t'.join(GROUPS) + '\n')
        for qi, lst in res.items():
            for k, (s, ti, p) in enumerate(lst, 1):
                margin = s - lst[1][0] if k == 1 and len(lst) > 1 else (s if k == 1 else 0.0)
                fo.write('%s\t%s\t%d\t%s\t%s\t%.3f\t%.3f\t%s\n' % (q[qi]['name'], q[qi]['file'].split('/')[-1], k,
                         t[ti]['name'], t[ti]['file'].split('/')[-1], s, margin,
                         '\t'.join('%.2f' % p.get(g, 0) for g in GROUPS)))
    print('wrote', out)


if __name__ == '__main__':
    main()
