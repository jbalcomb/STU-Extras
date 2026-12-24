"""MoO2 CODE features from ORION2.EXE 1.31 (32-bit Watcom) for every function in its debug info - not just the
recovered C. Log: docs/XMATCH_SEMANTIC_LOG.txt.

  (once) python -I ../moo2_131/moo2-source/tools/le_flat.py C:/STU_DASM/_MoO2v131/ORION2.EXE work/xmatch/moo2flat
  python -I tools/xmatch_moo2bin.py      -> work/xmatch/feat_moo2bin.jsonl (one record per code symbol)

Flat image: object 1 (code) at 0x10000, object 2 (data) at 0x170000, fixups applied (le_flat.py map json).
Function extent: symbol address .. next code symbol, capped at the module's end (debug address map). Static functions
have no symbol and stay inside the previous one (accepted).
Per function (capstone, linear sweep):
  CALL:<name>   direct call targets, by MoO2 symbol name (Watcom '_' dropped)
  G:<name>      data references (immediate / displacement inside object 2) by data symbol name (leading '_' dropped)
  STR:<text>    a data reference that points at a printable NUL-terminated string (>= 3 chars)
  NUM:<v>       other immediates (not 0 / 1, not addresses)
  NW / C        name words / concepts (as tools/xmatch_feat.py)
  metrics       loops = backward jumps, ifs = conditional jumps, switches = indirect jmp through a table,
                returns = ret, calls, params = 0 (unknown from the binary), maxdepth = 0
"""
import bisect
import json
import os
import re
import sys

from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from capstone import x86

HERE = os.path.dirname(os.path.abspath(__file__))
PIETHAWN = os.path.normpath(os.path.join(HERE, '..'))
DEVEL = 'C:/STU/devel'
MOO1 = DEVEL + '/moo1_130'                       # MoO1 1.3's C sources and its re/<prog>_mom_match.tsv
XDATA = os.path.join(HERE, 'data')               # concept map, answer key, review sheets (brought from moo1_130)
WORK = os.path.join(PIETHAWN, 'out', 'xmatch')   # features and rankings (regenerated, untracked)
sys.path.insert(0, HERE)
import xmatch_feat as XF  # noqa: E402

OBJ_BASE = {1: 0x10000, 2: 0x170000}


def main():
    mp = json.load(open(os.path.join(WORK, 'moo2flat', 'ORION2_FLAT_map.json')))
    img = open(os.path.join(WORK, 'moo2flat', 'ORION2_FLAT.bin'), 'rb').read()
    base = mp['base']
    o2 = [o for o in mp['objects'] if o['n'] == 2][0]
    d_lo, d_hi = o2['base'], o2['base'] + o2['vsize']
    mods = {}
    for l in open(os.path.join(WORK, 'moo2_modules.txt'), encoding='utf-8'):
        m = re.match(r'\s*(\d+)\s+(\S+)', l)
        if m:
            mods[int(m.group(1))] = m.group(2)
    code, data = [], []
    for l in open(os.path.join(WORK, 'moo2_globals.txt'), encoding='utf-8'):
        m = re.match(r'(\d):([0-9a-f]+)\s+(code|data)\s+mod\s+(\d+)\s+(\S+)', l)
        if not m:
            continue
        a = OBJ_BASE[int(m.group(1))] + int(m.group(2), 16)
        (code if m.group(3) == 'code' else data).append((a, m.group(5), mods.get(int(m.group(4)), '?')))
    code.sort()
    data.sort()
    mod_end = []   # (start, end) of address-map ranges in object 1
    for l in open(os.path.join(WORK, 'moo2_addrs.txt'), encoding='utf-8'):
        m = re.match(r'\s*1:([0-9a-f]+)\s+(\d+)\s', l)
        if m:
            s = OBJ_BASE[1] + int(m.group(1), 16)
            mod_end.append((s, s + int(m.group(2))))
    mod_end.sort()
    me_starts = [s for s, _ in mod_end]
    code_at = {a: n for a, n, _ in code}
    d_addrs = [a for a, _, _ in data]

    def data_name(v):
        i = bisect.bisect_right(d_addrs, v) - 1
        if i >= 0 and v - d_addrs[i] < 0x4000:
            return data[i][1].lstrip('_')
        return None

    def string_at(v):
        o = v - base
        if not (0 <= o < len(img)):
            return None
        e = img.find(b'\0', o, o + 200)
        s = img[o:e] if e > o else b''
        if len(s) >= 3 and all(32 <= c < 127 for c in s):
            return s.decode('ascii')
        return None

    concepts = XF.load_concepts()
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    md.detail = True
    out = []
    for k, (a, name, mod) in enumerate(code):
        nxt = code[k + 1][0] if k + 1 < len(code) else a + 0x1000
        j = bisect.bisect_right(me_starts, a) - 1
        end = min(nxt, mod_end[j][1]) if j >= 0 and mod_end[j][0] <= a < mod_end[j][1] else nxt
        if end <= a or end - a > 0x10000:
            continue
        n = name.rstrip('_')
        feats = []
        nw = XF.words(n)
        feats += ['NW:' + w.lower() for w in nw]
        for w in nw:
            feats += ['C:' + c for c in concepts.get(('moo2', 'word', w.lower()), [])]
        met = dict.fromkeys(('loops', 'ifs', 'switches', 'returns', 'maxdepth', 'params', 'calls'), 0)
        for ins in md.disasm(img[a - base:end - base], a):
            g = ins.group
            if g(x86.X86_GRP_CALL):
                op = ins.operands[0] if ins.operands else None
                if op is not None and op.type == x86.X86_OP_IMM:
                    t = code_at.get(op.imm)
                    feats.append('CALL:' + (t.rstrip('_') if t else 'sub_%x' % op.imm))
                met['calls'] += 1
                continue
            if g(x86.X86_GRP_JUMP):
                op = ins.operands[0] if ins.operands else None
                if ins.mnemonic != 'jmp':
                    met['ifs'] += 1
                if op is not None and op.type == x86.X86_OP_IMM and op.imm < ins.address:
                    met['loops'] += 1
                if op is not None and op.type == x86.X86_OP_IMM and op.imm in code_at and op.imm != a:
                    feats.append('CALL:' + code_at[op.imm].rstrip('_'))   # tail call / shared epilogue
                if ins.mnemonic == 'jmp' and op is not None and op.type == x86.X86_OP_MEM and op.mem.index:
                    met['switches'] += 1
                continue
            if g(x86.X86_GRP_RET):
                met['returns'] += 1
                continue
            for op in ins.operands:
                vals = []
                if op.type == x86.X86_OP_IMM:
                    bits = 8 * (op.size or 4)   # sign-extend to the operand size: 0xff38 in a word op = -200
                    v = op.imm & ((1 << bits) - 1)
                    if v >> (bits - 1) and bits < 32:
                        v = (v - (1 << bits)) & 0xffffffff
                    vals.append(('imm', v))
                elif op.type == x86.X86_OP_MEM and not op.mem.base and not op.mem.index:
                    vals.append(('mem', op.mem.disp & 0xffffffff))
                elif op.type == x86.X86_OP_MEM:
                    if d_lo <= (op.mem.disp & 0xffffffff) < d_hi:
                        vals.append(('mem', op.mem.disp & 0xffffffff))
                for kind, v in vals:
                    if d_lo <= v < d_hi:
                        s = string_at(v)
                        if s:
                            feats.append('STR:' + s)
                        dn = data_name(v)
                        if dn:
                            feats.append('G:' + dn)
                    elif kind == 'imm' and v not in (0, 1) and not (base <= v < d_hi):
                        sv = v - (1 << 32) if v & 0x80000000 else v
                        feats.append('NUM:%d' % sv)
        out.append({'game': 'moo2', 'file': mod.replace(chr(92), '/'), 'name': n, 'line': 0, 'comment': '',
                    'nlines': 0, 'addr': '%x' % a, 'size': end - a, 'from_binary': True, 'metrics': met, 'feats': feats})
    with open(os.path.join(WORK, 'feat_moo2bin.jsonl'), 'w', encoding='utf-8') as fo:
        for r in out:
            fo.write(json.dumps(r) + '\n')
    import collections
    nf = collections.Counter(f.split(':', 1)[0] for r in out for f in r['feats'])
    print('moo2bin: %d functions; feature kinds: %s' % (len(out), ' '.join('%s=%d' % kv for kv in sorted(nf.items()))))


if __name__ == '__main__':
    main()
