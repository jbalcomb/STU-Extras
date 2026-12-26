"""Early MoM releases (1.00-1.30) -> MoM 1.31 cross-match from function descriptions, strings, constants and the call graph.

    python -I xmatch/xmatch_momrel.py  -> out/xmatch/momrel_131_match.tsv (+ a summary on stdout)

The release side is each early release's WIZARDS/MAGIC functions with no ledger row that byte matching left over
(usually changed code), described from IDA's listing of that release (in/descriptions/IDA55_MOMREL.descriptions.tsv;
numbers from the listing body). The 1.31 side is xmatch_momdem.py's: the 1.31 code routines described from ReMoM's
source or 1.31's listing (in/descriptions/IDA55_MOM131.*.descriptions.tsv), one candidate per WIZARDS/MAGIC group,
a group left out when any member has a row for that release.
Each release and EXE is matched on its own. A function may pair only with a candidate of the same EXE in one of the
two 1.31 segments its segment's placed functions mostly went to. Score per pair, as xmatch_sl.py: text + strings +
numbers TF-IDF cosines, plus call-graph neighbours already paired (seeded from every function the ledger places for
that release). Calls on both sides from IDA's listings, overlay stubs resolved. Runtime and stubs are not matched.
"""
import collections
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from remom_source import remom_bodies  # noqa
from xmatch_sl import Vec, words, string_words, tsv, MARGIN, MIN_SCORE, ROUNDS, W_TEXT, W_STR, W_NUM, W_NB  # noqa
from xmatch_momdem import idb, nums_of  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
PIETHAWN = os.path.normpath(os.path.join(HERE, '..'))
LEDGER = os.path.normpath(os.path.join(PIETHAWN, '..', '..', 'SimTex_Styles', 'ledger'))
DESC = os.path.join(PIETHAWN, 'in', 'descriptions')
WORK = os.path.join(PIETHAWN, 'out', 'xmatch')
R131 = 'J:/STU_DASM/IDA55_MOM131'
RELEASES = ('IDA55_MOM100', 'IDA55_MOM101', 'IDA55_MOM110', 'IDA55_MOM120', 'IDA55_MOM130')
DESC131 = ('MOMDEM-candidates', 'unnamed', 'named', 'cmk', 'extra')


def asm_nums(text):
    """Constants 2..1000 in an IDA listing body (decimal and NNh hex), as nums_of gives them for C."""
    out = set()
    for m in re.finditer(r'(?<![\w.])([0-9][0-9A-F]*h|\d+)\b', text):
        v = int(m[1][:-1], 16) if m[1].endswith('h') else int(m[1])
        if 2 <= v <= 1000:
            out.add(str(v))
    return sorted(out)


def lst_bodies(path, fns):
    """{linear start: listing text} for the given functions (all their chunks)."""
    want = {}
    for a, f in fns.items():
        for c in f['chunks']:
            want[int(c['start_linear'], 16)] = (a, int(c['end_linear'], 16))
    out = collections.defaultdict(list)
    cur = None
    for ln in open(path, encoding='latin-1'):
        m = re.match(r'^([0-9A-F]{8}) ?(.*)', ln)
        if not m:
            continue
        x = int(m[1], 16)
        if x in want:
            cur = want[x]
        if cur and x >= cur[1]:
            cur = None
        if cur:
            out[cur[0]].append(m[2])
    return {a: '\n'.join(v) for a, v in out.items()}


def main():
    rout = {r['routine']: r for r in tsv(os.path.join(LEDGER, 'routines.tsv'))}
    names = {r['routine']: r['name'] for r in tsv(os.path.join(LEDGER, 'names.tsv'))}
    twin = collections.defaultdict(set)
    for r in tsv(os.path.join(LEDGER, 'pairs.tsv')):
        a, b = r['a'], r['b']
        if r['kind'] == 'same' and r['status'] == 'accepted' and a.startswith('MOM.') and b.startswith('MOM.') \
                and a.split('.')[1] != b.split('.')[1]:
            twin[a].add(b)
            twin[b].add(a)

    def canon(rt):
        return min({rt} | twin.get(rt, set())) if rt else rt
    seeds = collections.defaultdict(dict)        # (release, exe) -> {linear: routine}
    for r in tsv(os.path.join(LEDGER, 'releases.tsv')):
        if r['release'] in RELEASES and r['routine'].startswith('MOM.'):
            seeds[(r['release'], r['exe'])][int(r['addr'], 16)] = r['routine']

    g131 = {}
    for exe in ('WIZARDS', 'MAGIC'):
        fn, jump, calls = idb(f'{R131}/{exe}.idb.ida55-functions.json', f'{R131}/{exe}.lst')
        for a, cs in calls.items():
            g131.setdefault(canon(f'MOM.{exe}.{a:06X}'), set()).update(canon(f'MOM.{exe}.{c:06X}') for c in cs)

    def undirected(g):
        nb = collections.defaultdict(set)
        for k, cs in g.items():
            for c in cs:
                nb[k].add(c)
                nb[c].add(k)
        return nb
    nb_m = undirected(g131)

    # 1.31 side, every described group; each release drops the groups it places
    bodies131 = remom_bodies()
    mom, groups = {}, set()
    for f in DESC131:
        path = os.path.join(DESC, f'IDA55_MOM131.{f}.descriptions.tsv')
        if not os.path.exists(path):
            continue
        for r in tsv(path):
            rt = r['routine']
            if r['kind'] == 'runtime' or canon(rt) in groups:
                continue
            groups.add(canon(rt))
            body = bodies131.get(r['remom_id'], ('', 0, ''))[2]
            strs = re.findall(r'"([^"]{3,})"', body) + re.findall(r"'([^']{3,})'", r['evidence'])
            mom[rt] = dict(kind=r['kind'], desc=r['description'], words=words(r['description'] + ' ' + r['evidence']),
                           strs=strs, nums=nums_of(body + ' ' + r['evidence']),
                           seg=(rout[rt]['exe'], rout[rt]['segment']))

    reldesc = collections.defaultdict(list)
    for r in tsv(os.path.join(DESC, 'IDA55_MOMREL.descriptions.tsv')):
        reldesc[(r['release'], r['exe'])].append(r)

    rows = []
    for rel in RELEASES:
        for exe in ('WIZARDS', 'MAGIC'):
            descs = reldesc.get((rel, exe))
            if not descs:
                continue
            base = f'J:/STU_DASM/{rel}'
            d_fn, d_jump, d_calls = idb(f'{base}/{exe}.idb.ida55-functions.json', f'{base}/{exe}.lst')
            nb_d = undirected(d_calls)
            sd = seeds[(rel, exe)]
            placed = {canon(rt) for k, v in seeds.items() if k[0] == rel for rt in v.values()}
            segmap = collections.defaultdict(collections.Counter)
            for a, rt in sd.items():
                if a in d_fn and rt in rout:
                    segmap[d_fn[a]['segment']][(rout[rt]['exe'], rout[rt]['segment'])] += 1
            allowed = {s: {t for t, _ in c.most_common(2)} for s, c in segmap.items()}
            todo = {}
            for r in descs:
                a = int(r['linear_start'], 16)
                if r['kind'] in ('stub', 'runtime') or a in sd:
                    continue
                todo[a] = (r, d_fn[a])
            lb = lst_bodies(f'{base}/{exe}.lst', {a: f for a, (r, f) in todo.items()})
            dem = {}
            for a, (r, f) in todo.items():
                body = lb.get(a, '')
                strs = re.findall(r"'([^']{3,})'", r['evidence']) + re.findall(r'"([^"]{3,})"', r['evidence'])
                dem[('REL', a)] = dict(kind=r['kind'], desc=r['description'],
                                       words=words(r['description'] + ' ' + r['evidence']), strs=strs,
                                       nums=sorted(set(asm_nums(body)) | set(nums_of(r['evidence']))), seg=f['segment'])
            cands = {m: v for m, v in mom.items() if canon(m) not in placed and v['seg'][0] == exe}
            allf = {**dem, **cands}
            vt = Vec({k: v['words'] for k, v in allf.items()})
            vs = Vec({k: string_words(v['strs']) for k, v in allf.items()})
            vn = Vec({k: v['nums'] for k, v in allf.items()})

            def ok(s, m):
                ks, km = dem[s]['kind'], cands[m]['kind']
                if ks != km and 'unknown' not in (ks, km):
                    return False
                return cands[m]['seg'] in allowed.get(dem[s]['seg'], set())
            cand = {s: [m for m in cands if ok(s, m)] for s in dem}
            basesc = {(s, m): (vt.cos(s, m), vs.cos(s, m), vn.cos(s, m)) for s, ms in cand.items() for m in ms}
            pairs = {}

            def nbscore(s, m):
                hits = sum(1 for x in nb_d[s[1]] if canon(pairs.get(x)) in nb_m[canon(m)])
                return hits / (hits + 1)

            def score(s, m):
                t, st, n = basesc[s, m]
                return W_TEXT * t + W_STR * st + W_NUM * n + W_NB * nbscore(s, m)

            def assign(carried):
                nonlocal pairs
                cur, chow = {}, {}
                while True:
                    pairs = {**sd, **{k[1]: v for k, v in carried.items()}, **{k[1]: v for k, v in cur.items()}}
                    used = set(cur.values())
                    table = {s: sorted(((score(s, m), m) for m in cand[s] if m not in used), reverse=True)
                             for s in dem if s not in cur}
                    mbest = {}
                    for s, sc in table.items():
                        for y, m in sc:
                            if y > mbest.get(m, (0, None))[0]:
                                mbest[m] = (y, s)
                    new = 0
                    for s, sc in table.items():
                        if not sc:
                            continue
                        top, m = sc[0]
                        second = sc[1][0] if len(sc) > 1 else 0
                        if mbest.get(m, (0, None))[1] == s and top - second >= MARGIN and top >= MIN_SCORE:
                            cur[s] = m
                            chow[s] = ('paired', round(top, 3), round(top - second, 3))
                            new += 1
                    if not new:
                        return cur, chow

            prev, carried, changed = None, {}, None
            for rnd in range(1, ROUNDS + 1):
                paired, how = assign(carried)
                changed = None if prev is None else sum(1 for k in set(paired) | set(prev) if paired.get(k) != prev.get(k))
                if changed == 0:
                    break
                prev, carried = dict(paired), dict(paired)
            if changed:
                for k in [k for k in paired if prev.get(k) != paired[k]]:
                    del paired[k], how[k]
            pairs = {**sd, **{k[1]: v for k, v in paired.items()}}
            print(f'{rel} {exe}: {len(dem)} functions, {len(cands)} candidates, '
                  f'{sum(1 for s in cand if not cand[s])} with none allowed, {len(paired)} paired')
            for s in sorted(dem, key=lambda k: k[1]):
                v = dem[s]
                sc = sorted(((score(s, m), m) for m in cand[s]), reverse=True)
                m = paired.get(s) or (sc[0][1] if sc else None)
                h = how.get(s, ('candidate', round(sc[0][0], 3) if sc else 0,
                                round(sc[0][0] - sc[1][0], 3) if len(sc) > 1 else 0))
                alts = [f'{x} {y:.3f}' for y, x in sc if x != m][:2]
                ea = d_fn[s[1]]['start_ea']
                if m:
                    t, st, n = basesc[s, m]
                    rows.append([rel, exe, f'{s[1]:X}', ea, v['kind'], h[0], h[1], h[2], round(t, 3), round(st, 3),
                                 round(n, 3), round(nbscore(s, m), 3), m, names.get(m, ''), v['desc'], cands[m]['desc']]
                                + alts + [''] * (2 - len(alts)))
                else:
                    rows.append([rel, exe, f'{s[1]:X}', ea, v['kind'], 'none', 0, 0, 0, 0, 0, 0, '', '', v['desc'], '',
                                 '', ''])

    os.makedirs(WORK, exist_ok=True)
    out = os.path.join(WORK, 'momrel_131_match.tsv')
    with open(out, 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, delimiter='\t', lineterminator='\n')
        w.writerow(['release', 'exe', 'linear_start', 'address', 'kind', 'how', 'score', 'margin', 'text', 'strings',
                    'nums', 'nb', 'routine', 'name_131', 'rel_description', 'description_131', 'alt2', 'alt3'])
        w.writerows(rows)
    print('wrote', out)
    print('result:', dict(collections.Counter(r[5] for r in rows)))


if __name__ == '__main__':
    main()
