"""ReMoM's C body of each 1.31 routine, found by its tag (the ledger's remom_id, e.g. "WZD o052p24").

ReMoM tags each function with a line `// WZD oNNNpMM` (or MGC; sNNN for a resident segment) above its definition,
with comment lines, /* */ blocks and #if 0 blocks between. A tag with only comments under it (the body lives under another tag)
has no body here; the skip stops at the next tag for the same EXE rather than taking that one's body. A WZD tag and an MGC tag
stacked over one definition both own it. Tags inside a /* */ block (file-header lists of prototypes) are skipped. The body runs from the definition line to its closing brace. Comments are
stripped and long bodies cut, as the 1.31 descriptions were written from (in/descriptions/
IDA55_MOM131.MOMDEM-candidates.descriptions.tsv).
"""
import glob
import re

REMOM = 'C:/STU/devel/ReMoM'
TAG = re.compile(r'^//\s*(WZD|MGC)\s+([os]\d+p\d+)\b')


def remom_bodies(cut=6000):
    """remom_id -> (file, line, body). The first definition under a tag wins."""
    src = {}
    for p in glob.glob(f'{REMOM}/MoM/src/*.c') + glob.glob(f'{REMOM}/MoX/src/*.c'):
        lines = open(p, encoding='latin-1').read().split('\n')
        incom, c = set(), False                  # lines that start inside a /* */ block
        for i, l in enumerate(lines):
            if c:
                incom.add(i)
            k = 0
            while k < len(l):
                if c:
                    e = l.find('*/', k)
                    if e < 0:
                        break
                    c, k = False, e + 2
                else:
                    a, b = l.find('/*', k), l.find('//', k)
                    if a < 0 or 0 <= b < a:
                        break
                    c, k = True, a + 2
        for i, l in enumerate(lines):
            t = TAG.match(l)
            if not t or i in incom:
                continue
            key = f'{t[1]} {t[2]}'
            j = i + 1
            while j < len(lines):
                if lines[j].lstrip().startswith('/*'):
                    while j < len(lines) and '*/' not in lines[j]:
                        j += 1
                    j += 1
                    continue
                if lines[j].startswith('#if 0'):
                    while j < len(lines) and not lines[j].startswith('#endif'):
                        j += 1
                    j += 1
                    continue
                n = TAG.match(lines[j])
                if n and n[1] == t[1]:
                    break
                if lines[j].startswith('//') or not lines[j].strip():
                    j += 1
                    continue
                break
            if j >= len(lines) or j in incom or not re.match(r'^[A-Za-z_][\w \*]*\b\w+\s*\(', lines[j]):
                continue
            text = '\n'.join(lines[j:])
            d, started, q = 0, False, 0
            for q, ch in enumerate(text):
                if ch == '{':
                    d += 1
                    started = True
                elif ch == '}':
                    d -= 1
                    if started and d == 0:
                        break
                elif ch == ';' and not started:
                    break
            if not started:
                continue
            body = re.sub(r'/\*.*?\*/', '', text[:q + 1], flags=re.S)
            body = '\n'.join(x for x in body.split('\n') if x.strip() and not x.strip().startswith('//'))
            src.setdefault(key, (p.replace('\\', '/').split('/')[-1], j + 1, body[:cut]))
    return src
