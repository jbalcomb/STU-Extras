"""Star Lords -> MoO1 1.3 cross-match from function descriptions, strings, constants and the call graph.

    python -I xmatch/xmatch_sl.py [--eval]     -> out/xmatch/sl_moo1_match.tsv (+ a summary on stdout)

Both sides were described in the same plain style (in/descriptions/IDA55_SL.<EXE>.descriptions.tsv from Ghidra C with
no names, in/descriptions/moo1_130.MOO1.descriptions.tsv from moo1_130's source with the names kept out of the text).
Per Star Lords function the score against each MoO1 function of the same kind and program is
    text     TF-IDF cosine of the description + evidence words (identifiers dropped on both sides)
    strings  TF-IDF cosine of the words of the strings the function references
    nums     TF-IDF cosine of its numeric constants 2..1000
    nb       call-graph neighbours (callers + callees) already paired that land on the candidate's neighbours
STARLORD pairs with STARMAP or engine, VORTEX with ORION or engine. Runtime (Microsoft C vs Borland) is not matched.
Pairs are taken in rounds: mutual best with a margin, then nb is recomputed from the pairs so far.
The 11 Star Lords functions the ledger already pairs with MoO1 are the seeds; --eval leaves them out and reports
where their known partner ranks (the check on the method).
"""
import collections
import csv
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PIETHAWN = os.path.normpath(os.path.join(HERE, '..'))
LEDGER = os.path.normpath(os.path.join(PIETHAWN, '..', '..', 'SimTex_Styles', 'ledger'))
DESC = os.path.join(PIETHAWN, 'in', 'descriptions')
WORK = os.path.join(PIETHAWN, 'out', 'xmatch')
SL_ANCHOR_DESC = os.path.join(PIETHAWN, 'out', 'descriptions', 'sl', 'anchors.tsv')
GHIDRA = 'J:/STU_DASM/IDA55_SL/ghidra-export'
SL_DS = {'STARLORD': '10d0', 'VORTEX': '1098'}
SL_PROG = {'STARLORD': ('starmap', 'engine'), 'VORTEX': ('orion', 'engine')}

W_TEXT, W_STR, W_NUM, W_NB = 1.0, 0.6, 0.2, 0.5
MARGIN = 0.04
MIN_SCORE = 0.5                 # sample check 2026-12-23: 0.35-0.5 was 6/15 right, 0.5 and up 38/45
ROUNDS = 12

STOP = set('''the and for its with from that this then into each when one two all any are was has have not but
only else also both than over per out off via one''' .split()) | {'probably', 'unclear', 'function', 'value',
                                                                   'values', 'returns', 'return', 'given', 'using'}


def tsv(path):
    with open(path, encoding='utf-8', newline='') as fh:
        return list(csv.DictReader(fh, delimiter='\t', quoting=csv.QUOTE_NONE))


def stem(w):
    for suf in ('ing', 'es', 's'):
        if len(w) > 4 + len(suf) - 1 and w.endswith(suf):
            return w[:-len(suf)]
    return w


def words(text, drop_identifiers=True):
    out = []
    for tok in re.findall(r"[A-Za-z0-9_']+", text):
        if drop_identifiers and ('_' in tok or re.search(r'\d', tok) or re.search(r'[a-z][A-Z]', tok)):
            continue
        w = tok.lower().strip("'")
        if len(w) < 3 or w in STOP:
            continue
        out.append(stem(w))
    return out


def string_words(strings):
    return [stem(w.lower()) for s in strings for w in re.findall(r'[A-Za-z]{3,}', s) if w.lower() not in STOP]


class Vec:
    """TF-IDF over one family of tokens."""

    def __init__(self, docs):
        df = collections.Counter()
        for toks in docs.values():
            df.update(set(toks))
        n = len(docs)
        self.idf = {t: math.log((n + 1) / (c + 1)) + 1 for t, c in df.items()}
        self.v = {}
        for k, toks in docs.items():
            tf = collections.Counter(toks)
            v = {t: (1 + math.log(c)) * self.idf[t] for t, c in tf.items()}
            norm = math.sqrt(sum(x * x for x in v.values())) or 1
            self.v[k] = {t: x / norm for t, x in v.items()}

    def cos(self, a, b):
        va, vb = self.v.get(a, {}), self.v.get(b, {})
        if len(va) > len(vb):
            va, vb = vb, va
        return sum(x * vb.get(t, 0) for t, x in va.items())


# ---------------------------------------------------------------- Star Lords side
def load_sl():
    fns = {}                                     # key ('SL', exe, linear) -> dict
    for exe in SL_DS:
        emap = {}
        for r in tsv(f'{GHIDRA}/{exe}.ghidra-map.tsv'):
            emap[r['ghidra_entry']] = r['linear_start'].upper()
        names = {r['name']: r['entry'] for r in tsv(f'{GHIDRA}/{exe}/functions.tsv')}
        strings = {}
        for r in tsv(f'{GHIDRA}/{exe}/strings.tsv'):
            seg, off = r['address'].split(':')
            if seg == SL_DS[exe] and len(r['string']) >= 3:
                strings[int(off, 16)] = r['string']
        text = open(f'{GHIDRA}/{exe}/decompiled.c', encoding='utf-8', errors='replace').read()
        parts = re.split(r'^// ==== (\S+) (\S+)\n', text, flags=re.M)
        bodies = {parts[i]: parts[i + 2] for i in range(1, len(parts), 3)}
        rows = tsv(os.path.join(DESC, f'IDA55_SL.{exe}.descriptions.tsv'))
        for r in rows:
            r['exe'] = exe
        if exe == 'STARLORD' and os.path.exists(SL_ANCHOR_DESC):
            for r in tsv(SL_ANCHOR_DESC):
                r['linear_start'] = r['linear_start'].upper()
                r['ghidra_entry'] = next(e for e, l in emap.items() if l == r['linear_start'])
                rows.append(r)
        for r in rows:
            lin = r['linear_start'].upper()
            body = bodies.get(r['ghidra_entry'], '')
            calls = set()
            for m in re.finditer(r'\bFUN_([0-9a-f]{4})_([0-9a-f]{4})\b', body):
                calls.add(f'{m[1]}:{m[2]}')
            for n in set(re.findall(r'\b([A-Za-z_]\w+)\s*\(', body)):
                if n in names:
                    calls.add(names[n])
            calls = {('SL', exe, emap[e]) for e in calls if e in emap and emap[e] != lin}
            strs = []
            for m in re.finditer(r'\bs_\w*?_' + SL_DS[exe] + r'_([0-9a-f]{4})\b', body):
                strs.append(strings.get(int(m[1], 16), ''))
            for m in re.finditer(r'\b(?:0x([0-9a-f]{3,4})|DAT_' + SL_DS[exe] + r'_([0-9a-f]{4}))\b', body):
                off = int(m[1] or m[2], 16)
                if off in strings and len(strings[off]) >= 4:
                    strs.append(strings[off])
            strs += re.findall(r"'([^']{3,})'", r.get('evidence', ''))
            nums = set()
            for m in re.finditer(r'(?<![\w+\-*] )(?<![-\w])(0x[0-9a-f]+|\d+)\b(?![_\w])', body):
                v = int(m[1], 16) if m[1].startswith('0x') else int(m[1])
                if 2 <= v <= 1000:
                    nums.add(str(v))
            fns[('SL', exe, lin)] = dict(kind=r['kind'], desc=r['description'], evidence=r.get('evidence', ''),
                                         words=words(r['description'] + ' ' + r.get('evidence', '')),
                                         strs=strs, nums=sorted(nums), calls=calls, entry=r['ghidra_entry'])
    return fns


# ---------------------------------------------------------------- MoO1 side
def load_moo1():
    feats = {}
    for line in open(os.path.join(WORK, 'feat_moo1.jsonl'), encoding='utf-8'):
        o = json.loads(line)
        d = o['file'].split('/')[-2]
        feats[(d, o['name'])] = o
    fns = {}
    for r in tsv(os.path.join(DESC, 'moo1_130.MOO1.descriptions.tsv')):
        d = r['file'].split('/')[0]
        o = feats.get((d, r['name']), {'feats': []})
        f = o['feats']
        strs = [t[4:] for t in f if t.startswith('STR:')]
        strs += re.findall(r"'([^']{3,})'", r['evidence'])
        nums = sorted({t[4:] for t in f if t.startswith('NUM:') and t[4:].isdigit() and 2 <= int(t[4:]) <= 1000})
        fns[('MOO1', d, r['name'])] = dict(kind=r['kind'], desc=r['description'], evidence=r['evidence'],
                                           file=r['file'], words=words(r['description'] + ' ' + r['evidence']),
                                           strs=strs, nums=nums,
                                           callnames={t[5:] for t in f if t.startswith('CALL:')})
    by_name = collections.defaultdict(list)
    for k in fns:
        by_name[k[2]].append(k)
    for k, v in fns.items():
        calls = set()
        for n in v['callnames']:
            c = by_name.get(n, [])
            same = [x for x in c if x[1] == k[1]] or [x for x in c if x[1] == 'engine'] or c
            if same:
                calls.add(same[0])
        v['calls'] = calls - {k}
    return fns


def neighbours(fns):
    nb = collections.defaultdict(set)
    for k, v in fns.items():
        for c in v['calls']:
            if c in fns:
                nb[k].add(c)
                nb[c].add(k)
    return nb


def anchors():
    names = {r['routine']: r['name'] for r in tsv(os.path.join(LEDGER, 'names.tsv'))}
    rout = {r['routine']: r for r in tsv(os.path.join(LEDGER, 'routines.tsv'))}
    out = {}
    for r in tsv(os.path.join(LEDGER, 'releases.tsv')):
        if r['release'] == 'IDA55_SL' and r['routine'].startswith('MOO1.') and r['routine'] in names:
            prog = rout[r['routine']]['exe'].lower()
            out[('SL', r['exe'], r['addr'].upper().lstrip('0') or '0')] = (prog, names[r['routine']])
    return out


def main():
    eval_mode = '--eval' in sys.argv
    sl, mo = load_sl(), load_moo1()
    # normalise the SL keys' linear address (no leading zeros) to the anchors' form
    sl = {(a, b, c.lstrip('0') or '0'): v for (a, b, c), v in sl.items()}
    for v in sl.values():
        v['calls'] = {(a, b, c.lstrip('0') or '0') for a, b, c in v['calls']}
    allf = {**sl, **mo}
    vt = Vec({k: v['words'] for k, v in allf.items()})
    vs = Vec({k: string_words(v['strs']) for k, v in allf.items()})
    vn = Vec({k: v['nums'] for k, v in allf.items()})
    nb_sl, nb_mo = neighbours(sl), neighbours(mo)

    anc = {}
    for k, (prog, name) in anchors().items():
        m = next((x for x in mo if x[2] == name and x[1] in (prog, 'engine')), None)
        if k in sl and m:
            anc[k] = m
    print(f'Star Lords {len(sl)} functions ({collections.Counter(v["kind"] for v in sl.values())}); '
          f'MoO1 {len(mo)}; anchors {len(anc)}')

    def ok(s, m):
        ks, km = sl[s]['kind'], mo[m]['kind']
        if ks == 'runtime' or km == 'runtime':
            return False
        if ks != km and 'unknown' not in (ks, km):
            return False
        return m[1] in SL_PROG[s[1]]

    cand = {s: [m for m in mo if ok(s, m)] for s in sl}
    base = {}
    for s, ms in cand.items():
        for m in ms:
            t, st, n = vt.cos(s, m), vs.cos(s, m), vn.cos(s, m)
            base[s, m] = (t, st, n)

    paired = {} if eval_mode else dict(anc)
    how = {s: ('ledger', 0, 0) for s in paired}

    nbpairs = dict(paired)                        # pairs nb counts: the last round's result + this round's so far

    def nbscore(s, m):
        hits = sum(1 for x in nb_sl[s] if x in nbpairs and nbpairs[x] in nb_mo[m])
        return hits / (hits + 1)

    def score(s, m):
        t, st, n = base[s, m]
        return W_TEXT * t + W_STR * st + W_NUM * n + W_NB * nbscore(s, m)

    def assign(seeds, carried):
        """Passes of mutual best with a margin, each pass among what is still free (so a strong pair takes its
        partner out of the others' lists). nb counts the carried pairs (last round) and this round's."""
        nonlocal nbpairs
        cur, chow = dict(seeds), {k: ('ledger', 0, 0) for k in seeds}
        while True:
            nbpairs = {**carried, **cur}
            used = {(s[1], m) for s, m in cur.items()}
            table = {s: sorted(((score(s, m), m) for m in cand[s] if (s[1], m) not in used), reverse=True)
                     for s in sl if s not in cur}
            mbest = {}
            for s, sc in table.items():
                for y, m in sc:
                    if y > mbest.get((s[1], m), (0, None))[0]:
                        mbest[(s[1], m)] = (y, s)
            new = 0
            for s, sc in table.items():
                if not sc:
                    continue
                top, m = sc[0]
                second = sc[1][0] if len(sc) > 1 else 0
                if mbest[(s[1], m)][1] == s and top - second >= MARGIN and top >= MIN_SCORE:
                    cur[s] = m
                    chow[s] = ('paired', round(top, 3), round(top - second, 3))
                    new += 1
            if not new:
                return cur, chow

    # Each round assigns again from the seeds, with nb from the round before, so a pair that later evidence
    # contradicts is dropped (17550 went to Unload_Transports before nb settled it). Kept: pairs in the last
    # two rounds alike; the ones that flip between rounds are left as candidates.
    seeds = dict(paired)
    prev, carried = None, {}
    for rnd in range(1, ROUNDS + 1):
        paired, how = assign(seeds, carried)
        changed = None if prev is None else sum(1 for k in set(paired) | set(prev) if paired.get(k) != prev.get(k))
        print(f'round {rnd}: {len(paired) - len(seeds)} pairs' + ('' if changed is None else f', {changed} changed'))
        if changed == 0:
            break
        prev, carried = dict(paired), dict(paired)
    if changed:
        for k in [k for k in paired if prev.get(k) != paired[k]]:
            del paired[k], how[k]
        print(f'kept {len(paired) - len(seeds)} pairs stable over the last two rounds')
    nbpairs = dict(paired)

    if eval_mode:
        ranks = []
        for s, m in anc.items():
            sc = sorted(((score(s, x), x) for x in cand[s]), reverse=True)
            r = next((i + 1 for i, (_, x) in enumerate(sc) if x == m), None)
            got = paired.get(s)
            ranks.append(r)
            print(f'  {s[2]:>6} -> {m[2]:<28} rank {r}  paired {got[2] if got else "-"}'
                  f'{"  OK" if got == m else ("  WRONG" if got else "")}')
        print(f'anchors: top-1 {sum(1 for r in ranks if r == 1)}/{len(ranks)}, '
              f'top-5 {sum(1 for r in ranks if r and r <= 5)}/{len(ranks)}')

    os.makedirs(WORK, exist_ok=True)
    out = os.path.join(WORK, 'sl_moo1_match' + ('.eval' if eval_mode else '') + '.tsv')
    with open(out, 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, delimiter='\t', lineterminator='\n')
        w.writerow(['exe', 'linear_start', 'kind', 'how', 'score', 'margin', 'text', 'strings', 'nums', 'nb',
                    'moo1_file', 'moo1_name', 'sl_description', 'moo1_description', 'alt2', 'alt3'])
        for s in sorted(sl, key=lambda k: (k[1], int(k[2], 16))):
            v = sl[s]
            sc = sorted(((score(s, m), m) for m in cand[s]), reverse=True)
            m = paired.get(s) or (sc[0][1] if sc else None)
            h = how.get(s, ('candidate', round(sc[0][0], 3) if sc else 0,
                            round(sc[0][0] - sc[1][0], 3) if len(sc) > 1 else 0))
            alts = [f'{x[2]} {y:.3f}' for y, x in sc if x != m][:2]
            if m:
                t, st, n = base[s, m] if (s, m) in base else (0, 0, 0)
                w.writerow([s[1], s[2], v['kind'], h[0], h[1], h[2], round(t, 3), round(st, 3), round(n, 3),
                            round(nbscore(s, m), 3), mo[m]['file'], m[2], v['desc'], mo[m]['desc']]
                           + alts + [''] * (2 - len(alts)))
            else:
                w.writerow([s[1], s[2], v['kind'], 'none', 0, 0, 0, 0, 0, 0, '', '', v['desc'], '', '', ''])
    print('wrote', out)
    c = collections.Counter(how.get(s, ('candidate',))[0].rstrip('0123456789') for s in sl
                            if sl[s]['kind'] != 'runtime')
    print('matchable (not runtime):', sum(1 for v in sl.values() if v['kind'] != 'runtime'), dict(c))


if __name__ == '__main__':
    main()
