"""Put back the old names that run_remom_apply.py wrote into ReMoM's comments (code renames stay).

The apply renamed every whole word, comments included. ReMoM's own review greps comments for the old names, so the
comments go back to what they said. Per file: the pre-apply bytes (earliest remom-<stamp>/backup) are lined up against
the file as it is now, line by line; a word that differs only by one of the applied renames (or a chain of them) and
sits inside a comment in today's file gets its old word back. Lines that changed in other ways too are left and listed.

Comments: // and /* */ in C/C++ (strings and char literals skipped), ; in .asm/.def/.inc.

Writes: today's bytes of each changed file to out/ledger-apply/remom-comments-<stamp>/backup/<path>, the words put
back to remom-comments-<stamp>/reverted.tsv, lines left alone to remom-comments-<stamp>/left.tsv.

  C:/Python314/python.exe -B run_remom_comment_revert.py [--remom DIR] [--dry-run]
"""

from __future__ import annotations

import argparse
import csv
import difflib
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out" / "ledger-apply"
RUNS = ["remom-20261218155613", "remom-20261218163908"]
REMOM = Path("C:/STU/devel/ReMoM")
TOK = re.compile(rb"[A-Za-z_][A-Za-z0-9_]*|[^A-Za-z_]+|[A-Za-z_]")
WORD = re.compile(rb"[A-Za-z_][A-Za-z0-9_]*")


def rename_pairs():
    """Every (old, new) the applies could have left in a file, chains included."""
    m1, m2 = {}, {}
    with (OUT / "remom.applied.tsv").open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["stamp"] == RUNS[0].split("-")[1]:
                m1[r["old_name"].encode()] = r["new_name"].encode()
            elif r["stamp"] == RUNS[1].split("-")[1]:
                m2[r["old_name"].encode()] = r["new_name"].encode()
    pairs = set(m1.items()) | set(m2.items())
    pairs |= {(o, m2[n]) for o, n in m1.items() if n in m2}
    return pairs


def comment_mask(data: bytes, asm: bool) -> bytearray:
    """1 for every byte inside a comment."""
    mask = bytearray(len(data))
    i, n = 0, len(data)
    if asm:
        for m in re.finditer(rb";[^\n]*", data):
            mask[m.start():m.end()] = b"\x01" * (m.end() - m.start())
        return mask
    while i < n:
        c = data[i:i + 1]
        if data.startswith(b"//", i):
            j = data.find(b"\n", i)
            j = n if j < 0 else j
            mask[i:j] = b"\x01" * (j - i)
            i = j
        elif data.startswith(b"/*", i):
            j = data.find(b"*/", i + 2)
            j = n if j < 0 else j + 2
            mask[i:j] = b"\x01" * (j - i)
            i = j
        elif c in (b'"', b"'"):
            j = i + 1
            while j < n and data[j:j + 1] not in (c, b"\n"):
                j += 2 if data[j:j + 1] == b"\\" else 1
            i = j + 1
        else:
            i += 1
    return mask


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Put back old names in ReMoM comments.")
    ap.add_argument("--remom", type=Path, default=REMOM)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    pairs = rename_pairs()
    orig = {}
    for run in RUNS:
        for f in (OUT / run / "files.txt").read_text(encoding="utf-8").split():
            orig.setdefault(f, OUT / run / "backup" / f)
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    base = OUT / f"remom-comments-{stamp}"
    reverted, left, changed = [], [], 0
    for f, bk in sorted(orig.items()):
        p = args.remom / f
        if not p.is_file():
            left.append([f, "", "file is gone", ""])
            continue
        old, cur = bk.read_bytes(), p.read_bytes()
        mask = comment_mask(cur, f.lower().endswith((".asm", ".def", ".inc")))
        ol, cl = old.splitlines(True), cur.splitlines(True)
        starts, pos = [], 0
        for line in cl:
            starts.append(pos)
            pos += len(line)
        edits = []                                           # (offset in cur, len, old word)
        sm = difflib.SequenceMatcher(None, ol, cl, autojunk=False)
        for tag, a0, a1, b0, b1 in sm.get_opcodes():
            if tag != "replace":
                continue
            if a1 - a0 != b1 - b0:
                for k in range(b0, b1):
                    if any(m.group(0) in {n for _, n in pairs} for m in WORD.finditer(cl[k])):
                        left.append([f, k + 1, "block changed size", cl[k].decode("latin-1").rstrip()])
                continue
            for k in range(a1 - a0):
                a, b = ol[a0 + k], cl[b0 + k]
                ta, tb = TOK.findall(a), TOK.findall(b)
                diffs = [(i, x, y) for i, (x, y) in enumerate(zip(ta, tb)) if x != y]
                if len(ta) != len(tb) or any((x, y) not in pairs for _, x, y in diffs):
                    if any(m.group(0) in {n for _, n in pairs} for m in WORD.finditer(b)):
                        left.append([f, b0 + k + 1, "line changed otherwise", b.decode("latin-1").rstrip()])
                    continue
                off = starts[b0 + k]
                at = [off + sum(len(t) for t in tb[:i]) for i in range(len(tb))]
                for i, x, y in diffs:
                    if mask[at[i]]:
                        edits.append((at[i], len(y), x))
                        reverted.append([f, b0 + k + 1, y.decode(), x.decode()])
        if not edits:
            continue
        changed += 1
        new = bytearray(cur)
        for o, ln, w in sorted(edits, reverse=True):
            new[o:o + ln] = w
        if not args.dry_run:
            b = base / "backup" / f
            b.parent.mkdir(parents=True, exist_ok=True)
            b.write_bytes(cur)
            p.write_bytes(bytes(new))
    base.mkdir(parents=True, exist_ok=True)
    with (base / "reverted.tsv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["file", "line", "applied_name", "comment_name_restored"])
        w.writerows(reverted)
    with (base / "left.tsv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["file", "line", "why", "text"])
        w.writerows(left)
    print(f"{len(reverted)} comment words put back in {changed} files; {len(left)} lines left"
          f"{' (dry run)' if args.dry_run else ''}\n{base}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
