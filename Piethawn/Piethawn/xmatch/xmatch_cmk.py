"""Civizard -> MoM 1.31 cross-match from function descriptions, strings, constants and the call graph.

    python -I xmatch/xmatch_cmk.py  -> out/xmatch/cmk_131_match.tsv (+ a summary on stdout)

The Civizard side is WIZARDS.EXE's functions (IDA55_CMK) with no ledger row and not Psy-Q library code, described
from the Civizard repo's Ghidra C with its comments stripped (in/descriptions/IDA55_CMK.WIZARDS.descriptions.tsv);
strings are the ones Ghidra lists as referenced by the function. The 1.31 side is xmatch_momdem.py's: the 1.31 code
routines described from ReMoM's source (in/descriptions/IDA55_MOM131.*.descriptions.tsv), one candidate per
WIZARDS/MAGIC group, a group left out when any member has a Civizard row.
Score per pair, as xmatch_sl.py: text + strings + numbers TF-IDF cosines, plus call-graph neighbours already paired.
The neighbours start from every Civizard function the ledger already places. Civizard calls come from the Ghidra C
(a call to a Ghidra function counts for the IDA function holding its entry); 1.31 calls from IDA's listings, overlay
stubs resolved. There is no segment limit: the port moved code between files. seg_rank in the output gives where
the candidate's 1.31 segment ranks among the segments of the Civizard function's placed neighbours (1, 2, ... ;
0 = none of them went there). Runtime is not matched.
"""
import bisect
import collections
import csv
import glob
import json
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
CMK = 'J:/STU_DASM/IDA55_CMK'
GH = 'J:/claudeprojects/civizard/cmk/re/current/WIZARDS'
R131 = 'J:/STU_DASM/IDA55_MOM131'
DESC131 = ('MOMDEM-candidates', 'unnamed', 'named', 'cmk', 'extra')


def cmk_side():
    """Civizard's functions keyed (exe, addr): the main EXE (WIZARDS.idb) and each code overlay's IDB
    (run_civizard_overlays.py; exe = the BMF's name). Returns IDA functions, Ghidra bodies, calls between them,
    strings. A Ghidra block or callee lands on the IDA function of its exe holding its address; an overlay's
    Ghidra address is ov_<STEM>_<n>::<addr>."""
    fn, starts, end = {}, {}, {}
    for path in sorted(glob.glob(f'{CMK}/*.idb.ida55-functions.json')):
        exe = os.path.basename(path).split('.')[0]
        if '-' in exe or not os.path.exists(f'{CMK}/{exe}.idb'):
            continue
        for f in json.load(open(path))['functions']:
            if exe != 'WIZARDS' and f['segment'] != 'TEXT':
                continue
            a = int(f['start_ea'].split(':')[-1], 16)
            fn[(exe, a)] = f
            end[(exe, a)] = int(f['end_ea'].split(':')[-1], 16)
    for exe, a in fn:
        starts.setdefault(exe, []).append(a)
    for exe in starts:
        starts[exe].sort()

    def owner(exe, a):
        st = starts.get(exe, [])
        k = bisect.bisect_right(st, a) - 1
        if k >= 0 and a < end[(exe, st[k])]:
            return (exe, st[k])
        return None

    def where(entry):
        if '::' in entry:
            ov, addr = entry.split('::')
            return ov[3:].rsplit('_', 1)[0], int(addr, 16)
        return 'WIZARDS', int(entry, 16)
    gname = {r['name']: where(r['entry']) for r in tsv(f'{GH}/functions.tsv')}
    text = open(f'{GH}/decompiled.c', encoding='latin-1').read()
    parts = re.split(r'^// ==== (\S+) (\S+)\n', text, flags=re.M)
    bodies, gn = {}, {}
    calls = collections.defaultdict(set)
    for i in range(1, len(parts), 3):
        body = re.sub(r'/\*.*?\*/', '', parts[i + 2], flags=re.S)
        o = owner(*where(parts[i]))
        if o is None:
            continue
        if o[1] == where(parts[i])[1]:
            bodies[o], gn[o] = body, parts[i + 1]
        for m in re.finditer(r'\b(\w+)\s*\(', body):
            t = gname.get(m[1])
            if t is None:
                continue
            # an overlay calls its own functions and the main EXE's; the main EXE never an overlay's by name
            t = owner(*t) or (owner('WIZARDS', t[1]) if t[0] != 'WIZARDS' else None)
            if t is not None and t != o:
                calls[o].add(t)
    strs = collections.defaultdict(list)
    byg = {v: k for k, v in gn.items()}
    for r in tsv(f'{GH}/strings.tsv'):
        for ref in r['referenced_by'].split(','):
            if ref in byg:
                strs[byg[ref]].append(r['string'])
    return fn, bodies, calls, strs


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
    seeds = {}                                   # Civizard (exe, addr) -> 1.31 routine
    for r in tsv(os.path.join(LEDGER, 'releases.tsv')):
        if r['release'] == 'IDA55_CMK' and r['routine'].startswith('MOM.'):
            seeds[(r['exe'], int(r['addr'], 16))] = r['routine']

    c_fn, c_body, c_calls, c_strs = cmk_side()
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
    nb_c = undirected(c_calls)
    nb_m = undirected(g131)
    placed131 = {canon(rt) for rt in seeds.values()}

    cmk = {}
    for f, exe_col in (('IDA55_CMK.WIZARDS', None), ('IDA55_CMK.overlays', 'overlay')):
        path = os.path.join(DESC, f + '.descriptions.tsv')
        if not os.path.exists(path):
            continue
        for r in tsv(path):
            if r['kind'] == 'runtime':
                continue
            a = (r[exe_col] if exe_col else 'WIZARDS', int(r['address'], 16))
            if a in seeds:
                continue
            body = c_body.get(a, '')
            strs = c_strs.get(a, []) + re.findall(r"'([^']{3,})'", r['evidence'])
            cmk[('CMK',) + a] = dict(kind=r['kind'], desc=r['description'],
                                     words=words(r['description'] + ' ' + r['evidence']),
                                     strs=strs, nums=nums_of(body + ' ' + r['evidence']))

    bodies131 = remom_bodies()
    mom = {}
    groups = set()
    for f in DESC131:
        path = os.path.join(DESC, f'IDA55_MOM131.{f}.descriptions.tsv')
        if not os.path.exists(path):
            continue
        for r in tsv(path):
            rt = r['routine']
            if r['kind'] == 'runtime' or canon(rt) in placed131 or canon(rt) in groups:
                continue
            groups.add(canon(rt))
            body = bodies131.get(r['remom_id'], ('', 0, ''))[2]
            strs = re.findall(r'"([^"]{3,})"', body) + re.findall(r"'([^']{3,})'", r['evidence'])
            mom[rt] = dict(kind=r['kind'], desc=r['description'], words=words(r['description'] + ' ' + r['evidence']),
                           strs=strs, nums=nums_of(body), seg=(rout[rt]['exe'], rout[rt]['segment']))

    allf = {**cmk, **mom}
    vt = Vec({k: v['words'] for k, v in allf.items()})
    vs = Vec({k: string_words(v['strs']) for k, v in allf.items()})
    vn = Vec({k: v['nums'] for k, v in allf.items()})

    def ok(s, m):
        ks, km = cmk[s]['kind'], mom[m]['kind']
        return ks == km or 'unknown' in (ks, km)

    cand = {s: [m for m in mom if ok(s, m)] for s in cmk}
    base = {(s, m): (vt.cos(s, m), vs.cos(s, m), vn.cos(s, m)) for s, ms in cand.items() for m in ms}
    print(f'Civizard {len(cmk)} functions, 1.31 {len(mom)} candidates, ledger seeds {len(seeds)}')

    pairs = {}

    def nbscore(s, m):
        hits = sum(1 for x in nb_c[s[1:]] if canon(pairs.get(x)) in nb_m[canon(m)])
        return hits / (hits + 1)

    def score(s, m):
        t, st, n = base[s, m]
        return W_TEXT * t + W_STR * st + W_NUM * n + W_NB * nbscore(s, m)

    def assign(carried):
        nonlocal pairs
        cur, chow = {}, {}
        while True:
            pairs = {**seeds, **{k[1:]: v for k, v in carried.items()}, **{k[1:]: v for k, v in cur.items()}}
            used = set(cur.values())
            table = {s: sorted(((score(s, m), m) for m in cand[s] if m not in used), reverse=True)
                     for s in cmk if s not in cur}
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
    pairs = {**seeds, **{k[1:]: v for k, v in paired.items()}}

    def seg_rank(s, m):
        c = collections.Counter((rout[pairs[x]]['exe'], rout[pairs[x]]['segment'])
                                for x in nb_c[s[1:]] if x in pairs and pairs[x] in rout)
        r = {t: i + 1 for i, (t, _) in enumerate(c.most_common())}
        return r.get(mom[m]['seg'], 0)

    os.makedirs(WORK, exist_ok=True)
    out = os.path.join(WORK, 'cmk_131_match.tsv')
    with open(out, 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, delimiter='\t', lineterminator='\n')
        w.writerow(['exe', 'address', 'size', 'kind', 'how', 'score', 'margin', 'text', 'strings', 'nums', 'nb',
                    'seg_rank', 'routine', 'name_131', 'cmk_description', 'description_131', 'alt2', 'alt3'])
        for s in sorted(cmk, key=lambda k: k[1:]):
            v = cmk[s]
            sc = sorted(((score(s, m), m) for m in cand[s]), reverse=True)
            m = paired.get(s) or (sc[0][1] if sc else None)
            h = how.get(s, ('candidate', round(sc[0][0], 3) if sc else 0,
                            round(sc[0][0] - sc[1][0], 3) if len(sc) > 1 else 0))
            alts = [f'{x} {y:.3f}' for y, x in sc if x != m][:2]
            size = c_fn[s[1:]]['size'] if s[1:] in c_fn else ''
            if m:
                t, st, n = base[s, m]
                w.writerow([s[1], f'{s[2]:08X}', size, v['kind'], h[0], h[1], h[2], round(t, 3), round(st, 3), round(n, 3),
                            round(nbscore(s, m), 3), seg_rank(s, m), m, names.get(m, ''), v['desc'], mom[m]['desc']]
                           + alts + [''] * (2 - len(alts)))
            else:
                w.writerow([s[1], f'{s[2]:08X}', size, v['kind'], 'none', 0, 0, 0, 0, 0, 0, '', '', '', v['desc'], '', '', ''])
    print('wrote', out)
    print('result:', dict(collections.Counter(how.get(s, ('candidate',))[0] for s in cmk)))


if __name__ == '__main__':
    main()
