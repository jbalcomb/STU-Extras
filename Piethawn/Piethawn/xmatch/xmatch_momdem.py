"""MoM demo -> MoM 1.31 cross-match from function descriptions, strings, constants and the call graph.

    python -I xmatch/xmatch_momdem.py [--any-segment]  -> out/xmatch/momdem_131_match.tsv (+ a summary on stdout)

The demo side is the demo's functions with no ledger row, described from Ghidra C with no names
(in/descriptions/IDA55_MOMDEM.MAGIC.descriptions.tsv). The 1.31 side is the 1.31 code routines with no demo row in
the 1.31 segments the demo's overlays map to, described from ReMoM's source with the names kept out of the text
(in/descriptions/IDA55_MOM131.{MOMDEM-candidates,unnamed,named}.descriptions.tsv; strings and numbers from the
ReMoM body, remom_source.py). Demo functions and 1.31 routines the ledger already pairs for the demo are left out of
both sides.
WIZARDS and MAGIC copies of one function (the ledger's accepted `same` pairs between the two EXEs) are one group: the
demo holds one copy, so a 1.31 routine whose group has a demo row is not a candidate, a group is one candidate (its
first described member), and the call-graph neighbours compare groups, not routines.
Score per pair, as xmatch_sl.py: text + strings + numbers TF-IDF cosines, plus call-graph neighbours already paired.
The neighbours here start from every demo function the ledger already places (byte matches), so nb is strong.
Calls on both sides come from IDA's listings, with overlay stubs resolved to the routine they jump to (Ghidra
misreads some overlay calls). A demo function may pair only with a candidate in one of the two 1.31 segments its
overlay maps to; with --any-segment that limit is dropped, and seg_rank in the output gives where the candidate's
segment ranks for the demo overlay (1, 2, ... ; 0 = no placed function of that overlay went there). Runtime is not
matched. Stubs are not matched: a paired body's stubs follow it.
"""
import bisect
import collections
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from remom_source import remom_bodies  # noqa
from xmatch_sl import Vec, words, string_words, tsv, MARGIN, MIN_SCORE, ROUNDS, W_TEXT, W_STR, W_NUM, W_NB  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
PIETHAWN = os.path.normpath(os.path.join(HERE, '..'))
LEDGER = os.path.normpath(os.path.join(PIETHAWN, '..', '..', 'SimTex_Styles', 'ledger'))
DESC = os.path.join(PIETHAWN, 'in', 'descriptions')
WORK = os.path.join(PIETHAWN, 'out', 'xmatch')
DEM = 'J:/STU_DASM/IDA55_MOMDEM'
R131 = 'J:/STU_DASM/IDA55_MOM131'
GH = DEM + '/ghidra-export'
DEM_STR_SEG = '34b1'


def idb(dump, lst):
    """Functions of one IDB: {linear: fn}, and per function the linear starts it calls (stubs resolved)."""
    fs = json.load(open(dump))['functions']
    by_lin = {int(f['start_linear'], 16): f for f in fs}
    by_name = {f['name']: int(f['start_linear'], 16) for f in fs}
    segbase = {}
    for f in fs:
        seg, off = f['start_ea'].split(':')
        segbase.setdefault(seg, int(f['start_linear'], 16) - int(off, 16))
    jump = {}
    for f in fs:
        if f['segment'].startswith('stub') and f['bytes_hex'].startswith('EA'):
            off = int(f['bytes_hex'][4:6] + f['bytes_hex'][2:4], 16)
            base = segbase.get('ovr' + f['segment'][4:])
            if base is not None and base + off in by_lin:
                jump[int(f['start_linear'], 16)] = base + off
    starts = sorted(by_lin)
    calls = collections.defaultdict(set)
    for line in open(lst, encoding='latin-1'):
        m = re.match(r'^([0-9A-F]{8}) +call +(?:far ptr |near ptr )?(\w+)', line)
        if not m or m[2] not in by_name:
            continue
        a = int(m[1], 16)
        k = bisect.bisect_right(starts, a) - 1
        if k < 0 or a >= int(by_lin[starts[k]]['end_linear'], 16):
            continue
        t = by_name[m[2]]
        t = jump.get(t, t)
        if t != starts[k]:
            calls[starts[k]].add(t)
    return by_lin, jump, calls


def nums_of(text):
    out = set()
    for m in re.finditer(r'(?<![\w.])(0x[0-9a-fA-F]+|\d+)\b(?![_\w])', text):
        v = int(m[1], 16) if m[1].lower().startswith('0x') else int(m[1])
        if 2 <= v <= 1000:
            out.add(str(v))
    return sorted(out)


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
    seeds = {}                                   # demo linear -> 1.31 routine
    for r in tsv(os.path.join(LEDGER, 'releases.tsv')):
        if r['release'] == 'IDA55_MOMDEM' and r['routine'].startswith('MOM.'):
            seeds[int(r['addr'], 16)] = r['routine']

    d_fn, d_jump, d_calls = idb(f'{DEM}/MAGIC.idb.ida55-functions.json', f'{DEM}/MAGIC.lst')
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
    nb_d = undirected(d_calls)
    nb_m = undirected(g131)

    # demo overlay -> the two 1.31 segments most of its placed functions went to
    segmap = collections.defaultdict(collections.Counter)
    for a, rt in seeds.items():
        if a in d_fn and rt in rout:
            segmap[d_fn[a]['segment']][(rout[rt]['exe'], rout[rt]['segment'])] += 1
    allowed = {s: {t for t, _ in c.most_common(2)} for s, c in segmap.items()}
    rank = {s: {t: i + 1 for i, (t, _) in enumerate(c.most_common())} for s, c in segmap.items()}
    any_segment = '--any-segment' in sys.argv
    placed131 = {canon(rt) for rt in seeds.values()}

    # demo side
    gstr = {}
    for r in tsv(f'{GH}/MAGIC/strings.tsv'):
        seg, off = r['address'].split(':')
        if seg == DEM_STR_SEG:
            gstr[int(off, 16)] = r['string']
    text = open(f'{GH}/MAGIC/decompiled.c', encoding='latin-1').read()
    parts = re.split(r'^// ==== (\S+) .*\n', text, flags=re.M)
    bodies = {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}
    dem = {}
    for r in tsv(os.path.join(DESC, 'IDA55_MOMDEM.MAGIC.descriptions.tsv')):
        if r['kind'] in ('stub', 'runtime'):
            continue
        a = int(r['linear_start'], 16)
        if a in seeds:
            continue
        body = bodies.get(r['ghidra_entry'], '')
        strs = [gstr.get(int(m[1], 16), '') for m in re.finditer(r'\bs_\w*?_' + DEM_STR_SEG + r'_([0-9a-f]{4})\b', body)]
        strs += re.findall(r"'([^']{3,})'", r['evidence']) + re.findall(r'"([^"]{3,})"', r['evidence'])
        dem[('DEM', a)] = dict(kind=r['kind'], desc=r['description'], words=words(r['description'] + ' ' + r['evidence']),
                               strs=strs, nums=nums_of(body + ' ' + r['evidence']), seg=d_fn[a]['segment'])

    # 1.31 side
    bodies131 = remom_bodies()
    mom = {}
    rows131 = []
    for f in ('MOMDEM-candidates', 'unnamed', 'named', 'cmk', 'extra'):
        path = os.path.join(DESC, f'IDA55_MOM131.{f}.descriptions.tsv')
        if os.path.exists(path):
            rows131 += tsv(path)
    groups = set()
    for r in rows131:
        rt = r['routine']
        if r['kind'] == 'runtime' or canon(rt) in placed131 or canon(rt) in groups:
            continue
        groups.add(canon(rt))
        body = bodies131.get(r['remom_id'], ('', 0, ''))[2]
        strs = re.findall(r'"([^"]{3,})"', body) + re.findall(r"'([^']{3,})'", r['evidence'])
        mom[rt] = dict(kind=r['kind'], desc=r['description'], words=words(r['description'] + ' ' + r['evidence']),
                       strs=strs, nums=nums_of(body), seg=(rout[rt]['exe'], rout[rt]['segment']))

    allf = {**dem, **mom}
    vt = Vec({k: v['words'] for k, v in allf.items()})
    vs = Vec({k: string_words(v['strs']) for k, v in allf.items()})
    vn = Vec({k: v['nums'] for k, v in allf.items()})

    def ok(s, m):
        ks, km = dem[s]['kind'], mom[m]['kind']
        if ks != km and 'unknown' not in (ks, km):
            return False
        return any_segment or mom[m]['seg'] in allowed.get(dem[s]['seg'], set())

    cand = {s: [m for m in mom if ok(s, m)] for s in dem}
    base = {(s, m): (vt.cos(s, m), vs.cos(s, m), vn.cos(s, m)) for s, ms in cand.items() for m in ms}
    print(f'demo {len(dem)} functions, 1.31 {len(mom)} candidates, ledger seeds {len(seeds)}; '
          f'demo functions with no allowed candidate: {sum(1 for s in cand if not cand[s])}')

    pairs = {}                                   # demo linear -> routine, seeds + this run's

    def nbscore(s, m):
        hits = sum(1 for x in nb_d[s[1]] if canon(pairs.get(x)) in nb_m[canon(m)])
        return hits / (hits + 1)

    def score(s, m):
        t, st, n = base[s, m]
        return W_TEXT * t + W_STR * st + W_NUM * n + W_NB * nbscore(s, m)

    def assign(carried):
        nonlocal pairs
        cur, chow = {}, {}
        while True:
            pairs = {**seeds, **{k[1]: v for k, v in carried.items()}, **{k[1]: v for k, v in cur.items()}}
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
        print(f'round {rnd}: {len(paired)} pairs' + ('' if changed is None else f', {changed} changed'))
        if changed == 0:
            break
        prev, carried = dict(paired), dict(paired)
    if changed:
        for k in [k for k in paired if prev.get(k) != paired[k]]:
            del paired[k], how[k]
        print(f'kept {len(paired)} pairs stable over the last two rounds')
    pairs = {**seeds, **{k[1]: v for k, v in paired.items()}}

    os.makedirs(WORK, exist_ok=True)
    out = os.path.join(WORK, 'momdem_131_match.tsv')
    with open(out, 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, delimiter='\t', lineterminator='\n')
        w.writerow(['linear_start', 'segment', 'kind', 'how', 'score', 'margin', 'text', 'strings', 'nums', 'nb',
                    'seg_rank', 'routine', 'name_131', 'demo_description', 'description_131', 'alt2', 'alt3'])
        for s in sorted(dem, key=lambda k: k[1]):
            v = dem[s]
            sc = sorted(((score(s, m), m) for m in cand[s]), reverse=True)
            m = paired.get(s) or (sc[0][1] if sc else None)
            h = how.get(s, ('candidate', round(sc[0][0], 3) if sc else 0,
                            round(sc[0][0] - sc[1][0], 3) if len(sc) > 1 else 0))
            alts = [f'{x} {y:.3f}' for y, x in sc if x != m][:2]
            if m:
                t, st, n = base[s, m]
                w.writerow([f'{s[1]:X}', v['seg'], v['kind'], h[0], h[1], h[2], round(t, 3), round(st, 3), round(n, 3),
                            round(nbscore(s, m), 3), rank.get(v['seg'], {}).get(mom[m]['seg'], 0), m, names.get(m, ''), v['desc'], mom[m]['desc']]
                           + alts + [''] * (2 - len(alts)))
            else:
                w.writerow([f'{s[1]:X}', v['seg'], v['kind'], 'none', 0, 0, 0, 0, 0, 0, '', '', '', v['desc'], '', '', ''])
    print('wrote', out)
    print('result:', dict(collections.Counter(how.get(s, ('candidate',))[0] for s in dem)))


if __name__ == '__main__':
    main()
