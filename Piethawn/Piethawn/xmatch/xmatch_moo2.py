"""MoO2 1.31 -> MoM 1.31 and MoO1 1.3 cross-match from function descriptions, strings and constants.

    python -I xmatch/xmatch_moo2.py [--eval]     -> out/xmatch/moo2_match.tsv (+ a summary on stdout)

The MoO2 side is in/descriptions/moo2_131.MOO2.descriptions.tsv: moo2-source's recovered C, described in the same
plain style as the others (names kept out of the text). The MoM side is every in/descriptions/IDA55_MOM131.*.tsv
(one row per ledger routine; the first file that describes a routine wins), the MoO1 side
in/descriptions/moo1_130.MOO1.descriptions.tsv. Per MoO2 function the score against each candidate of the same kind is
    text     TF-IDF cosine of the description + evidence words (identifiers dropped on both sides)
    strings  TF-IDF cosine of the words of the strings it uses (MoO2: the C string literals; the others: the
             quoted strings of the description and evidence)
    nums     TF-IDF cosine of its numeric constants 2..1000 (MoO2: the C body; the others: the evidence)
    nb       (MoM only) call neighbours: the MoO2 function's callees and callers (by name, in the recovered C) that
             the ledger pairs with a MoM routine (pairs.tsv accepted, any kind), landing on the candidate's callees
             and callers (J:/STU_DASM/IDA55_MOM131/<EXE>.asm, by ledger name)
Runtime is not matched. A pair is kept when it is mutual best with a margin and above a floor, per target game.
MoO2 functions the ledger already pairs with MoM or MoO1 (pairs.tsv, any kind and status) are left out of the
pairing and listed with how "ledger"; --eval scores them instead and reports where their accepted partner ranks.
A pair whose target's same-code group already has an accepted pair with another MoO2 routine is listed with how
"taken", not "paired"; one a SimTex_Styles/review moo2-*-match sheet already has a verdict on, "reviewed".
A MoM routine shows its same-code group's name, a MoO2 name only when the group has no other.
"""
import collections
import math
import csv
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import xmatch_feat as X                                     # noqa: E402
from xmatch_sl import Vec, string_words, tsv, words        # noqa: E402

PIETHAWN = os.path.normpath(os.path.join(HERE, '..'))
LEDGER = os.path.normpath(os.path.join(PIETHAWN, '..', '..', 'SimTex_Styles', 'ledger'))
DESC = os.path.join(PIETHAWN, 'in', 'descriptions')
WORK = os.path.join(PIETHAWN, 'out', 'xmatch')
REVIEW = os.path.join(os.path.dirname(LEDGER), 'review')
MOO2_SRC = 'C:/STU/devel/moo2_131/moo2-source'

W_TEXT, W_STR, W_NUM, W_NB = 1.0, 0.6, 0.2, 0.2
MOM_ASM = 'J:/STU_DASM/IDA55_MOM131/{}.asm'
MARGIN = 0.04
MIN_SCORE = 0.45


def nums_of(text):
    out = set()
    for m in re.finditer(r'(?<![\w.])(0x[0-9a-fA-F]+|\d+)\b', text):
        v = int(m[1], 16) if m[1].lower().startswith('0x') else int(m[1])
        if 2 <= v <= 1000:
            out.add(str(v))
    return sorted(out)


def quoted(text):
    return re.findall(r"'([^']{3,})'", text)


def load_moo2():
    bodies = {}
    for rel in {r['file'] for r in tsv(os.path.join(DESC, 'moo2_131.MOO2.descriptions.tsv'))}:
        code = open(f'{MOO2_SRC}/src/{rel}', encoding='latin-1').read()
        blanked, items = X.blank(code)
        for name, sig, st, bo, be in X.split_functions(blanked):
            strs = [c for p, k, c in items if k == 'string' and bo <= p < be]
            bodies[(rel, name)] = (blanked[bo:be], strs)
    fns = {}
    for r in tsv(os.path.join(DESC, 'moo2_131.MOO2.descriptions.tsv')):
        body, strs = bodies.get((r['file'], r['name']), ('', []))
        fns[('MOO2', r['file'], r['name'])] = dict(
            kind=r['kind'], desc=r['description'], evidence=r['evidence'], file=r['file'], name=r['name'],
            words=words(r['description'] + ' ' + r['evidence']),
            strs=[s for s in strs if len(s) >= 3] + quoted(r['evidence']), nums=nums_of(body),
            calls=set(re.findall(r'\b([A-Za-z_]\w+)\s*\(', body)) - X.KEYWORDS - {r['name']})
    return fns


def mom_calls(names):
    """MoM routine -> routines it calls, from the 1.31 asm exports (ledger names; j_ stubs followed)."""
    by_name = {}
    for k, n in names.items():
        if k.startswith('MOM.') and '@' not in k:
            by_name.setdefault((k.split('.')[1], n), k)
    out = collections.defaultdict(set)
    for exe in ('WIZARDS', 'MAGIC'):
        cur = None
        for line in open(MOM_ASM.format(exe), encoding='latin-1'):
            m = re.match(r'proc (\S+)', line)
            if m:
                cur = by_name.get((exe, m[1]))
                continue
            m = re.match(r'\s*call\s+(?:(?:far|near) ptr )?(\w+)', line)
            if m and cur:
                c = by_name.get((exe, m[1][2:] if m[1].startswith('j_') else m[1]))
                if c and c != cur:
                    out[cur].add(c)
    return out


def load_mom(names):
    fns = {}
    for path in sorted(glob.glob(os.path.join(DESC, 'IDA55_MOM131.*.descriptions.tsv'))):
        for r in tsv(path):
            k = ('MOM', r['routine'])
            if k in fns or not r['routine'].startswith('MOM.'):
                continue
            text = r['description'] + ' ' + r.get('evidence', '')
            fns[k] = dict(kind=r['kind'], desc=r['description'], evidence=r.get('evidence', ''),
                          file=r['routine'], name=names.get(r['routine'], ''), words=words(text),
                          strs=quoted(text), nums=nums_of(r.get('evidence', '')))
    return fns


def load_moo1():
    fns = {}
    for r in tsv(os.path.join(DESC, 'moo1_130.MOO1.descriptions.tsv')):
        text = r['description'] + ' ' + r['evidence']
        fns[('MOO1', r['file'], r['name'])] = dict(kind=r['kind'], desc=r['description'], evidence=r['evidence'],
                                                   file=r['file'], name=r['name'], words=words(text),
                                                   strs=quoted(text), nums=nums_of(r['evidence']))
    return fns


def moo1_index():
    """moo1_130 re/function_index.tsv: ledger routine <-> ('MOO1', source file, name)."""
    fwd, back = {}, collections.defaultdict(list)
    for r in tsv(os.path.join(X.MOO1, 're', 'function_index.tsv')):
        k = ('MOO1', r['file'][4:] if r['file'].startswith('src/') else r['file'], r['name'])
        fwd[r['routine']] = k
        back[k].append(r['routine'])
    return fwd, back


def same_group_names(names):
    """names.tsv holds one name per same-code group; give every MoM copy in the group that name."""
    adj = collections.defaultdict(set)
    for r in tsv(os.path.join(LEDGER, 'pairs.tsv')):
        if r['status'] == 'accepted' and r['kind'] == 'same':
            adj[r['a']].add(r['b'])
            adj[r['b']].add(r['a'])
    out = dict(names)
    for k in adj:
        if k.startswith('MOM.') and not out.get(k):
            seen, todo = {k}, [k]
            while todo:
                for n in adj[todo.pop()]:
                    if n not in seen:
                        seen.add(n)
                        todo.append(n)
            found = sorted({names[n] for n in seen if names.get(n) and not n.startswith('MOO2.')})
            if not found:
                found = sorted({names[n] for n in seen if names.get(n)})
            if len(found) == 1:
                out[k] = found[0]
    return out


def reviewed_pairs():
    """(side, MoO2 name) -> target keys and names with a verdict on a SimTex_Styles/review/moo2-*-match-*.tsv sheet."""
    out = collections.defaultdict(set)
    for path in sorted(glob.glob(os.path.join(REVIEW, 'moo2-*-match-*.tsv'))):
        for r in tsv(path):
            if r.get('verdict', '').strip() and r.get('side') and r.get('moo2_name'):
                out[r['side'], r['moo2_name']].update(x for x in (r.get('target_key', ''), r.get('target_name', '')) if x)
    return out


def taken_routines():
    """Routines whose same-code group already has an accepted pair (any kind) with a MoO2 routine."""
    same, to_moo2 = collections.defaultdict(set), set()
    for r in tsv(os.path.join(LEDGER, 'pairs.tsv')):
        if r['status'] != 'accepted':
            continue
        if r['kind'] == 'same':
            same[r['a']].add(r['b'])
            same[r['b']].add(r['a'])
        for a, b in ((r['a'], r['b']), (r['b'], r['a'])):
            if b.startswith('MOO2.') and not a.startswith('MOO2.'):
                to_moo2.add(a)
    taken = set()
    for k in to_moo2:
        if k in taken:
            continue
        seen, todo = {k}, [k]
        while todo:
            for n in same[todo.pop()]:
                if n not in seen and not n.startswith('MOO2.'):
                    seen.add(n)
                    todo.append(n)
        taken |= seen
    return taken


def ledger_pairs(names):
    """MoO2 C name -> [(partner routine, partner name, kind, status)] from pairs.tsv."""
    out = collections.defaultdict(list)
    for r in tsv(os.path.join(LEDGER, 'pairs.tsv')):
        for a, b in ((r['a'], r['b']), (r['b'], r['a'])):
            if a.startswith('MOO2.') and not b.startswith('MOO2.'):
                n = names.get(a, '')
                if n:
                    out[n].append((b, names.get(b, ''), r['kind'], r['status']))
    return out


def main():
    eval_mode = '--eval' in sys.argv
    names = {r['routine']: r['name'] for r in tsv(os.path.join(LEDGER, 'names.tsv'))}
    mo2, mom, mo1 = load_moo2(), load_mom(same_group_names(names)), load_moo1()
    allf = {**mo2, **mom, **mo1}
    vt = Vec({k: v['words'] for k, v in allf.items()})
    vs = Vec({k: string_words(v['strs']) for k, v in allf.items()})
    vn = Vec({k: v['nums'] for k, v in allf.items()})
    lp = ledger_pairs(names)
    m1fwd, m1back = moo1_index()
    taken = taken_routines()
    reviewed = reviewed_pairs()
    mcall = mom_calls(names)
    mnb = collections.defaultdict(set)
    for a, cs in mcall.items():
        for c in cs:
            mnb[a].add(c)
            mnb[c].add(a)
    moo2_by_name = {n: k for k, n in names.items() if k.startswith('MOO2.')}
    to_mom = collections.defaultdict(set)                   # MoO2 C name -> paired MoM routines
    for r in tsv(os.path.join(LEDGER, 'pairs.tsv')):
        if r['status'] != 'accepted':
            continue
        for a, b in ((r['a'], r['b']), (r['b'], r['a'])):
            if a.startswith('MOO2.') and b.startswith('MOM.') and '@' not in b and names.get(a):
                to_mom[names[a]].add(b)
    # one step through MoO1: MoO2 -> MoO1 -> MoM accepted pairs
    acc = collections.defaultdict(set)
    for r in tsv(os.path.join(LEDGER, 'pairs.tsv')):
        if r['status'] == 'accepted':
            acc[r['a']].add(r['b'])
            acc[r['b']].add(r['a'])
    for a, n in names.items():
        if a.startswith('MOO2.') and n:
            for b in acc[a]:
                if b.startswith('MOO1.'):
                    to_mom[n].update(c for c in acc[b] if c.startswith('MOM.') and '@' not in c)
    # same ledger name on the MoM side (anchors only, not a pair claim)
    for a, n in names.items():
        if a.startswith('MOM.') and '@' not in a and n:
            to_mom[n].add(a)
    momsame = collections.defaultdict(set)                  # MoM routine -> its accepted same-code MoM copies
    for r in tsv(os.path.join(LEDGER, 'pairs.tsv')):
        if r['status'] == 'accepted' and r['kind'] == 'same' and r['a'].startswith('MOM.') and r['b'].startswith('MOM.'):
            momsame[r['a']].add(r['b'])
            momsame[r['b']].add(r['a'])
    m2nb = collections.defaultdict(set)
    for k, v in mo2.items():
        for c in v['calls']:
            m2nb[v['name']].add(c)
            m2nb[c].add(v['name'])
    print(f'MoO2 {len(mo2)} ({dict(collections.Counter(v["kind"] for v in mo2.values()))}); '
          f'MoM {len(mom)}; MoO1 {len(mo1)}; MoO2 functions with a ledger pair {sum(1 for k in mo2 if k[2] in lp)}')

    def ok(s, t, side):
        ks, kt = mo2[s]['kind'], side[t]['kind']
        if 'runtime' in (ks, kt):
            return False
        return ks == kt or 'unknown' in (ks, kt)

    def nbscore(s, t):
        if t[0] != 'MOM':
            return 0
        hits = sum(1 for n in m2nb[mo2[s]['name']] for p in to_mom.get(n, ()) if p in mnb[t[1]])
        if not hits:
            return 0
        return hits / math.sqrt(max(1, len(m2nb[mo2[s]['name']])) * max(1, len(mnb[t[1]])))

    def score(s, t):
        return W_TEXT * vt.cos(s, t) + W_STR * vs.cos(s, t) + W_NUM * vn.cos(s, t) + W_NB * nbscore(s, t)

    results = {}
    for game, side in (('MOM', mom), ('MOO1', mo1)):
        table = {s: sorted(((score(s, t), t) for t in side if ok(s, t, side)), reverse=True)
                 for s in mo2 if eval_mode or mo2[s]['name'] not in lp}
        best_of = {}
        for s, sc in table.items():
            for y, t in sc[:1]:
                if y > best_of.get(t, (0, None))[0]:
                    best_of[t] = (y, s)
        for s, sc in table.items():
            if not sc:
                results[s, game] = ('none', 0, 0, None, [])
                continue
            top, t = sc[0]
            second = sc[1][0] if len(sc) > 1 else 0
            mutual = best_of.get(t, (0, None))[1] == s
            how = 'paired' if mutual and top - second >= MARGIN and top >= MIN_SCORE else 'candidate'
            tkeys = [t[1]] if game == 'MOM' else m1back.get(t, [])
            if how == 'paired' and any(x in taken for x in tkeys):
                how = 'taken'                               # already paired with another MoO2 routine
            seen = reviewed[game, mo2[s]['name']]
            if how == 'paired' and seen & {t[1], side[t]['name'], '/'.join(tkeys), t[1] if game == 'MOM' else ''} - {''}:
                how = 'reviewed'                            # a review sheet already has a verdict on it
            results[s, game] = (how, round(top, 3), round(top - second, 3), t,
                                [f'{side[x]["name"] or x[1]} {y:.3f}' for y, x in sc[1:3]])
        if eval_mode:
            ranks = []
            for s in mo2:
                for partner, pname, kind, status in lp.get(mo2[s]['name'], []):
                    if status != 'accepted' or not partner.startswith(game + '.'):
                        continue
                    sc = table.get(s, [])
                    keyset = [x for _, x in sc]
                    want = [x for x in keyset if (game == 'MOM' and (x[1] == partner or x[1] in momsame[partner])) or
                            (game == 'MOO1' and x == m1fwd.get(partner))]
                    r = keyset.index(want[0]) + 1 if want else None
                    ranks.append((r, kind))
            for kind in ('same', 'descendant', 'analogue'):
                rs = [r for r, k in ranks if k == kind]
                if rs:
                    print(f'eval {game} {kind}: {len(rs)} pairs, top-1 {sum(1 for r in rs if r == 1)}, '
                          f'top-5 {sum(1 for r in rs if r and r <= 5)}, not described {sum(1 for r in rs if r is None)}')

    os.makedirs(WORK, exist_ok=True)
    out = os.path.join(WORK, 'moo2_match' + ('.eval' if eval_mode else '') + '.tsv')
    with open(out, 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, delimiter='\t', lineterminator='\n')
        w.writerow(['moo2_file', 'moo2_name', 'kind', 'ledger', 'target', 'how', 'score', 'margin', 'target_key',
                    'target_name', 'moo2_description', 'target_description', 'alt2', 'alt3'])
        for s in sorted(mo2, key=lambda k: (k[1], k[2])):
            v = mo2[s]
            led = '; '.join(f'{p} {n} {k} {st}' for p, n, k, st in lp.get(v['name'], []))
            for game, side in (('MOM', mom), ('MOO1', mo1)):
                if (s, game) not in results:
                    w.writerow([v['file'], v['name'], v['kind'], led, game, 'ledger', '', '', '', '', v['desc'],
                                '', '', ''])
                    continue
                how, top, margin, t, alts = results[s, game]
                w.writerow([v['file'], v['name'], v['kind'], led, game, how, top, margin,
                            (t[1] if game == 'MOM' else '/'.join(m1back.get(t, [])) or t[1]) if t else '',
                            side[t]['name'] if t else '', v['desc'],
                            side[t]['desc'] if t else '', *(alts + ['', ''])[:2]])
    print('wrote', out)
    c = collections.Counter((g, r[0]) for (s, g), r in results.items())
    print(dict(sorted(c.items())))


if __name__ == '__main__':
    main()
