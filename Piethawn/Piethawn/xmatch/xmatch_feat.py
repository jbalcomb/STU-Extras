"""Cross-game semantic matching, step 1: per-function FEATURES from the C sources of MoM 1.31, MoO1 1.3, MoO2 1.31.
Log / decisions: docs/XMATCH_SEMANTIC_LOG.txt.  Concept map: re/xmatch/concepts.tsv.

    python -I tools/xmatch_feat.py            -> work/xmatch/feat_<game>.jsonl  (+ a summary on stdout)

Source level on purpose (both MoM and MoO1 are matched, named, commented C; MoO2 partly). No parser: functions are
split by top-level brace depth after comments / strings are blanked (compiler-matched C is regular enough).
One JSON object per function:
  game, file, name, line, comment, nlines, metrics{loops,ifs,switches,returns,maxdepth,params,calls}
  feats: list of "KIND:value" tokens (repeats kept = counts)
     NW:  name word              CW: comment word           CALL: callee      LIB: callee that is shared library
     G:   global referenced      F:  field name (.x / ->x)   GF: global.field  ST: struct type mentioned
     NUM: numeric constant (not 0/1)   STR: string literal   C:  concept (via concepts.tsv from NW / G / ST / callee words)
"""
import bisect
import collections
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PIETHAWN = os.path.normpath(os.path.join(HERE, '..'))
DEVEL = 'C:/STU/devel'
MOO1 = DEVEL + '/moo1_130'                       # MoO1 1.3's C sources and its re/<prog>_mom_match.tsv
XDATA = os.path.join(HERE, 'data')               # concept map, answer key, review sheets (brought from moo1_130)
WORK = os.path.join(PIETHAWN, 'out', 'xmatch')   # features and rankings (regenerated, untracked)
OUT = WORK

GAMES = {
    'mom':  {'src': [DEVEL + '/mom131-source-map/src/wizards/*.C', DEVEL + '/mom131-source-map/src/magic/*.C'],
             'hdr': [DEVEL + '/mom131-source-map/src/include/*.H']},
    'moo1': {'src': [MOO1 + '/src/orion/*.C', MOO1 + '/src/starmap/*.C', MOO1 + '/src/engine/*.C'],
             'hdr': [MOO1 + '/src/include/*.H']},
    'moo2': {'src': [DEVEL + '/moo2_131/moo2-source/src/MOX/**/*.C', DEVEL + '/moo2_131/moo2-source/src/WLIBS/**/*.c',
                     DEVEL + '/moo2_131/moo2-source/src/WLIBS/**/*.C'],
             'hdr': [DEVEL + '/moo2_131/moo2-source/src/**/*.H', DEVEL + '/moo2_131/moo2-source/src/**/*.h']},
    # 1oom (MoO1 reimplementation, GPL): an ANSWER KEY / bridge only - names never copied in as ours (CONVENTIONS 3)
    'oom':  {'src': [DEVEL + '/1oom/src/game/*.c'], 'hdr': [DEVEL + '/1oom/src/game/*.h']},
}

KEYWORDS = set('''if else for while do switch case default return break continue goto sizeof struct union enum typedef
 int char short long unsigned signed void far near huge register static extern const volatile pascal cdecl interrupt
 float double _AX _BX _CX _DX _SI _DI _ES _DS asm'''.split())
STOP = set('''the a an of to and or in on is it its for by from with as at be if not no this that are when then than
 into one each else all any only so but was has have per both same also - ours read checked provisional bug see'''.split())


def files(patterns):
    seen, out = set(), []
    for p in patterns:
        for f in sorted(glob.glob(p, recursive=True)):
            k = os.path.normcase(f)
            if k not in seen:
                seen.add(k)
                out.append(f)
    return out


def words(name):
    """Split identifiers: Fleets_Out_Of_Supply -> Fleets Out Of Supply; getUnitX -> get Unit X."""
    parts = re.split(r'_+', name)
    out = []
    for p in parts:
        out += re.findall(r'[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+', p)
    return [w for w in out if w]


def load_concepts():
    m = collections.defaultdict(list)  # (game, kind, token) -> [concept]
    for l in open(os.path.join(XDATA, 'concepts.tsv'), encoding='utf-8'):
        if l.startswith('#') or l.startswith('concept\t') or not l.strip():
            continue
        c, g, k, t = l.rstrip('\n').split('\t')[:4]
        m[(g, k, t.lower() if k == 'word' else t)].append(c)
    return m


def globals_of(game):
    names = set()
    for f in files(GAMES[game]['hdr']):
        t = open(f, encoding='latin-1').read()
        t = re.sub(r'/\*.*?\*/', ' ', t, flags=re.S)
        for st in re.findall(r'\bextern\b([^;(]*);', t):
            for n in re.findall(r'(\w+)\s*(?:\[[^\]]*\]\s*)*(?:,|$)', st.strip()):
                if n not in KEYWORDS:
                    names.add(n)
    return names


def blank(text):
    """Return (code with comments/strings blanked to spaces, [(pos, kind, content)])."""
    items = []

    def rep(m):
        s, p = m.group(), m.start()
        if s.startswith('/*'):
            items.append((p, 'comment', s[2:-2]))
        elif s.startswith('//'):
            items.append((p, 'comment', s[2:]))
        elif s.startswith('"'):
            items.append((p, 'string', s[1:-1]))
        if s[0] in '"\'':
            return s[0] + re.sub(r'[^\n]', ' ', s[1:-1]) + s[-1]
        return re.sub(r'[^\n]', ' ', s)
    code = TOKRE.sub(rep, text)
    return code, items


TOKRE = re.compile(r'/\*.*?(?:\*/|\Z)|//[^\n]*|"(?:\\.|[^"\\\n])*"?|\'(?:\\.|[^\'\\\n])*\'?', re.S)


def signature(h):
    """'void far Foo(int a, int (*f)(void))' -> ('Foo', 'int a, int (*f)(void)'); None if h is not a function head.
    Linear scan (a nested-group regex here backtracked catastrophically - log 2026-11-16)."""
    r = h.rfind(')')
    if r < 0 or re.search(r'[^\s\w]', h[r + 1:]):   # K&R param decls would land here; none seen so far
        return None
    d, i = 0, r
    while i >= 0:
        d += {')': 1, '(': -1}.get(h[i], 0)
        if d == 0:
            break
        i -= 1
    m = re.search(r'(\w+)\s*$', h[:max(i, 0)])
    return (m.group(1), h[i + 1:r]) if i > 0 and m else None


KR = re.compile(r'(?:[\w\s\*]*?\b)?(\w+)\s*\(([\w\s,]*)\)\s*((?:[^;{}()=]*;\s*)+)$')


def split_functions(code):
    """Yield (name, header_start, body_start, body_end) for top-level brace blocks that are function bodies."""
    depth, stmt_start, i = 0, 0, 0
    starts = [0]
    for m in re.finditer(r'[{};]', code):
        ch, p = m.group(), m.start()
        if ch == '{':
            if depth == 0:
                head = code[stmt_start:p]
                body_open = p
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                h = '\n'.join(x for x in head.split('\n') if not x.lstrip().startswith('#')).strip()
                sig = signature(h)
                if sig and '=' not in h and sig[0] not in KEYWORDS:
                    yield sig[0], sig[1], stmt_start, body_open, p + 1
                elif not h:
                    # K&R definition: "int f(a, b) int a; int b; {" - the head is split by the ';' of the parameter
                    # declarations (missed Diplo_Break_Treaty in MoO1 - log 2026-11-16). Try the last few chunks.
                    for st in reversed(starts[-8:]):
                        kr = '\n'.join(x for x in code[st:body_open].split('\n')
                                       if not x.lstrip().startswith('#')).strip()
                        km = KR.match(kr)
                        if km and km.group(1) not in KEYWORDS:
                            yield km.group(1), ', '.join(d.strip() for d in km.group(3).split(';') if d.strip()), \
                                st, body_open, p + 1
                            break
                stmt_start = p + 1
                starts = [stmt_start]
            if depth < 0:
                depth = 0
        elif ch == ';' and depth == 0:
            stmt_start = p + 1
            starts.append(stmt_start)


def maxdepth(body):
    d = md = 0
    for ch in body:
        if ch == '{':
            d += 1
            md = max(md, d)
        elif ch == '}':
            d -= 1
    return md - 1


def extract(game, concepts, lib_names):
    gl = globals_of(game)
    recs = []
    for f in files(GAMES[game]['src']):
        text = open(f, encoding='latin-1').read()
        code, items = blank(text)
        rel = os.path.relpath(f, DEVEL).replace('\\', '/')
        ipos = [it[0] for it in items]
        for name, params, hstart, bstart, bend in split_functions(code):
            body = code[bstart:bend]
            # comment(s) in the header region (between the previous top-level item and the body)
            cmt = ' '.join(c for pos, k, c in items[bisect.bisect_left(ipos, hstart - 2):bisect.bisect_left(ipos, bstart)]
                           if k == 'comment')
            strs = [c for pos, k, c in items[bisect.bisect_left(ipos, bstart):bisect.bisect_left(ipos, bend)]
                    if k == 'string']
            feats = []
            nw = words(name)
            feats += ['NW:' + w.lower() for w in nw]
            for w in nw:
                feats += ['C:' + c for c in concepts.get((game, 'word', w.lower()), [])]
            cw = [w.lower() for w in re.findall(r'[A-Za-z][A-Za-z]+', cmt)]
            feats += ['CW:' + w for w in cw if w not in STOP and len(w) > 2]
            calls = [c for c in re.findall(r'\b([A-Za-z_]\w*)\s*\(', body) if c not in KEYWORDS]
            for c in calls:
                feats.append('CALL:' + c)
                if c in lib_names:
                    feats.append('LIB:' + c)
            idents = re.findall(r'(?<![.>\w])([A-Za-z_]\w*)', body)
            for g in idents:
                if g in gl:
                    feats.append('G:' + g)
                    feats += ['C:' + c for c in concepts.get((game, 'global', g), [])]
            for g, fld in re.findall(r'\b([A-Za-z_]\w*)\s*(?:\[[^\]\n]*\]\s*)*(?:\.|->)\s*(\w+)', body):
                if g in gl:
                    feats.append('GF:%s.%s' % (g, fld))
            feats += ['F:' + x for x in re.findall(r'(?:\.|->)\s*([A-Za-z_]\w*)', body)]
            for st in re.findall(r'\bstruct\s+(\w+)', params + ' ' + body):
                feats.append('ST:' + st)
                feats += ['C:' + c for c in concepts.get((game, 'struct', st), [])]
            for num in re.findall(r'(?<![\w.])(0[xX][0-9a-fA-F]+|\d+)[uUlL]*\b', body):
                v = int(num, 16) if num.lower().startswith('0x') else int(num)
                if v not in (0, 1):
                    feats.append('NUM:%d' % v)
            feats += ['STR:' + s for s in strs]
            np = 0 if params.strip() in ('', 'void') else params.count(',') + 1
            metrics = {'loops': len(re.findall(r'\b(for|while)\b', body)), 'ifs': len(re.findall(r'\bif\b', body)),
                       'switches': len(re.findall(r'\bswitch\b', body)), 'returns': len(re.findall(r'\breturn\b', body)),
                       'maxdepth': maxdepth(body), 'params': np, 'calls': len(calls)}
            recs.append({'game': game, 'file': rel, 'name': name, 'line': code.count('\n', 0, bstart) + 1,
                         'comment': ' '.join(cmt.split())[:400], 'nlines': body.count('\n') + 1,
                         'metrics': metrics, 'feats': feats})
    return recs


def moo2_name_only(have, concepts):
    """MoO2 functions not recovered as C yet: name + module only, from ORION2.EXE's debug info
    (work/xmatch/moo2_symbols.tsv, tools/xmatch_gold_seed.py). Only NW / C features; metrics zero."""
    path = os.path.join(OUT, 'moo2_symbols.tsv')
    if not os.path.exists(path):
        return []
    out = []
    for l in open(path, encoding='utf-8').read().splitlines()[1:]:
        n, dec, addr, mod = l.split('	')
        if n in have or n.startswith(('_', '__')) or mod.startswith('?'):
            continue
        have.add(n)
        nw = words(n)
        feats = ['NW:' + w.lower() for w in nw]
        for w in nw:
            feats += ['C:' + c for c in concepts.get(('moo2', 'word', w.lower()), [])]
        out.append({'game': 'moo2', 'file': mod.replace(chr(92), '/'), 'name': n, 'line': 0, 'comment': '', 'nlines': 0,
                    'name_only': True, 'addr': addr,
                    'metrics': dict.fromkeys(('loops', 'ifs', 'switches', 'returns', 'maxdepth', 'params', 'calls'), 0),
                    'feats': feats})
    return out


def main():
    concepts = load_concepts()
    # Shared library = MoO1 functions matched to MoM by binary (tools/mom_xmatch.py exact / callgraph), by MoM name.
    lib = set()
    for p in ('orion', 'starmap'):
        for l in open(os.path.join(MOO1, 're', p + '_mom_match.tsv'), encoding='utf-8').read().splitlines()[1:]:
            c = l.split('\t')
            if len(c) > 4 and c[2] in ('exact', 'callgraph') and c[4]:
                lib.add(c[4])
    os.makedirs(OUT, exist_ok=True)
    for game in GAMES:
        recs = extract(game, concepts, lib)
        binp = os.path.join(OUT, 'feat_moo2bin.jsonl')
        if game == 'moo2' and os.path.exists(binp):
            # DECISION (log 2026-11-16): MoO2 = the BINARY records for every function (uniform features; recovered
            # and unrecovered scored alike), plus the comment words of the recovered C where it exists.
            cw = {r['name']: [f for f in r['feats'] if f.startswith('CW:')] for r in recs}
            recs = [json.loads(l) for l in open(binp, encoding='utf-8')]
            for r in recs:
                r['feats'] += cw.get(r['name'], [])
        elif game == 'moo2':
            recs += moo2_name_only({r['name'] for r in recs}, concepts)
        with open(os.path.join(OUT, 'feat_%s.jsonl' % game), 'w', encoding='utf-8') as fo:
            for r in recs:
                fo.write(json.dumps(r) + '\n')
        nf = collections.Counter(f.split(':', 1)[0] for r in recs for f in r['feats'])
        islib = sum(1 for r in recs if r['name'] in lib)
        print('%-5s %5d functions from %3d files, %4d in shared-library set; feature kinds: %s' % (
            game, len(recs), len({r['file'] for r in recs}), islib,
            ' '.join('%s=%d' % kv for kv in sorted(nf.items()))))


if __name__ == '__main__':
    main()
