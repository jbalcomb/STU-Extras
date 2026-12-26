"""MoO1 1993 betas -> MoO1 1.3 for the few STARMAP functions byte matching left over.

    python -I xmatch/xmatch_moo1beta.py  -> out/xmatch/moo1beta_130_match.tsv

Too few for the TF-IDF matcher: each leftover function is compared with every 1.3 STARMAP code routine that has no
row for that beta, in the 1.3 segment its own segment's placed functions went to, by instruction shape (capstone
16-bit mnemonics, operands with numbers blanked, difflib ratio). The beta's description
(in/descriptions/IDA55_MOO1BETA.descriptions.tsv) and the 1.3 one (moo1_130.MOO1.descriptions.tsv, by name) are
written beside the pair for the code read.
"""
import collections, csv, difflib, json, os
import capstone
HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.normpath(os.path.join(HERE, '..'))
L = os.path.normpath(os.path.join(P, '..', '..', 'SimTex_Styles', 'ledger'))
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE))
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_16)


def shape(f):
    return [i.mnemonic + ' ' + ('#' if any(c.isdigit() for c in i.op_str) else i.op_str)
            for c in f['chunks'] for i in md.disasm(bytes.fromhex(c['bytes']), 0)]


rout = {r['routine']: r for r in rd(f'{L}/routines.tsv')}
names = {r['routine']: r['name'] for r in rd(f'{L}/names.tsv')}
d130 = {r['name']: r['description'] for r in rd(f'{P}/in/descriptions/moo1_130.MOO1.descriptions.tsv')}
rel = collections.defaultdict(dict)
for r in rd(f'{L}/releases.tsv'):
    rel[r['release']].setdefault(r['exe'], {})[int(r['addr'], 16)] = r['routine']
ref = {int(f['start_linear'], 16): f for f in
       json.load(open('J:/STU_DASM/IDA55_MOO1130_official/STARMAP.idb.ida55-functions.json'))['functions']}
out = []
for d in rd(f'{P}/in/descriptions/IDA55_MOO1BETA.descriptions.tsv'):
    R, exe = d['release'], d['exe']
    fs = {int(f['start_linear'], 16): f for f in json.load(open(f'J:/STU_DASM/{R}/{exe}.idb.ida55-functions.json'))['functions']}
    f = fs[int(d['linear_start'], 16)]
    placed = rel[R].get(exe, {})
    seg = collections.Counter(rout[rt]['segment'] for a, rt in placed.items()
                              if a in fs and fs[a]['segment'] == f['segment'] and rt in rout)
    segs = {s for s, _ in seg.most_common(2)}
    used = set(placed.values())
    a = shape(f)
    sc = sorted(((difflib.SequenceMatcher(None, a, shape(ref[int(r['ref_addr'], 16)]), autojunk=False).ratio(), rt)
                 for rt, r in rout.items() if r['game'] == 'MOO1' and r['exe'] == exe and r['kind'] == 'code'
                 and r['status'] == 'active' and r['segment'] in segs and rt not in used
                 and int(r['ref_addr'], 16) in ref), reverse=True)
    top = sc[0] if sc else (0, '')
    out.append([R, exe, d['linear_start'], f['start_ea'], f['size'], top[1], names.get(top[1], ''),
                ref[int(rout[top[1]]['ref_addr'], 16)]['size'] if top[1] else '', round(top[0], 3),
                round(top[0] - sc[1][0], 3) if len(sc) > 1 else round(top[0], 3), len(sc),
                d['description'], d130.get(names.get(top[1], ''), '')])
path = f'{P}/out/xmatch/moo1beta_130_match.tsv'
with open(path, 'w', encoding='utf-8', newline='') as o:
    w = csv.writer(o, delimiter='\t', lineterminator='\n')
    w.writerow(['release', 'exe', 'linear_start', 'address', 'size', 'routine', 'name_130', 'size_130', 'shape',
                'margin', 'candidates', 'beta_description', 'description_130'])
    w.writerows(out)
for r in out:
    print(*r[:11])
print('wrote', path)
