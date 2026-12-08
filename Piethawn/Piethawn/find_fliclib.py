"""Search a drive for Jim Kent's FLI/FLIC library (FLILIB / FLIClib) and its routines.

Three passes in one walk:
  1. file and folder names (fliclib, flilib, aaplay, ...);
  2. member names inside .zip archives (the central directory only);
  3. the bytes of small source/text/library files, on disk and inside zips,
     for the library's routine names and its author's name.

Other archive types (.7z .rar .arj .lzh .lha) are listed, not opened.

Usage: python find_fliclib.py [ROOT ...] [--out TSV]   (default root J:/)
"""
import argparse
import os
import re
import sys
import zipfile

NAME_RE = re.compile(r"fli[c_]?lib|flilib|aaplay|animator.?pro|flic.?lib|\bfli\b|\.fl[ic]$", re.I)

# Routine / symbol names from Kent's FLI code and Animator Pro, plus the author.
CONTENT_TOKENS = [
    b"fliclib", b"flilib", b"jim kent", b"unbrun", b"unlccomp", b"unss2",
    b"fli_read", b"fli_open", b"fli_next", b"fli_play", b"pj_fli", b"pjfli",
    b"flic_open", b"flic_next", b"flic_play", b"fii_", b"FLI_BRUN", b"FLI_LC",
    b"FLI_COLOR", b"FLI_SS2", b"aaplay", b"Animator Pro",
]
CONTENT_RE = re.compile(b"|".join(re.escape(t) for t in CONTENT_TOKENS), re.I)

SCAN_EXT = {".c", ".h", ".asm", ".inc", ".i", ".txt", ".doc", ".me", ".1st",
            ".lib", ".obj", ".mak", ".lst", ".map", ".def", ""}
OTHER_ARCHIVES = {".7z", ".rar", ".arj", ".lzh", ".lha", ".zoo", ".arc", ".cab"}
SKIP_DIRS = {"$RECYCLE.BIN", "System Volume Information"}
MAX_SCAN = 2 * 1024 * 1024


def content_hits(data):
    """Return the distinct tokens found in data, lower-cased."""
    return sorted({m.group(0).decode("latin1").lower() for m in CONTENT_RE.finditer(data)})


def scan_zip(path, out):
    """Check a zip's member names and the contents of its small source members."""
    try:
        with zipfile.ZipFile(path) as z:
            for info in z.infolist():
                name = info.filename
                if NAME_RE.search(os.path.basename(name.rstrip("/"))):
                    out("zip-name", path, name, "")
                ext = os.path.splitext(name)[1].lower()
                if ext in SCAN_EXT and 0 < info.file_size <= MAX_SCAN:
                    try:
                        hits = content_hits(z.read(info))
                    except Exception:
                        continue
                    if hits:
                        out("zip-content", path, name, ",".join(hits))
    except Exception as e:
        out("zip-error", path, "", type(e).__name__)


def main():
    """Walk the roots and write one TSV row per hit."""
    ap = argparse.ArgumentParser()
    ap.add_argument("roots", nargs="*", default=["J:/"])
    ap.add_argument("--out", default="fliclib-search.tsv")
    a = ap.parse_args()

    fh = open(a.out, "w", encoding="utf-8", newline="")
    fh.write("kind\tpath\tmember\thits\n")
    counts = {}

    def out(kind, path, member, hits):
        """Write one hit row and echo it."""
        counts[kind] = counts.get(kind, 0) + 1
        row = f"{kind}\t{path}\t{member}\t{hits}"
        fh.write(row + "\n")
        fh.flush()
        if kind != "zip-error":
            print(row, flush=True)

    nfiles = 0
    for root in a.roots:
        for d, dirs, files in os.walk(root):
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
            for x in dirs:
                if NAME_RE.search(x):
                    out("dir-name", os.path.join(d, x), "", "")
            for f in files:
                nfiles += 1
                p = os.path.join(d, f)
                ext = os.path.splitext(f)[1].lower()
                if NAME_RE.search(f):
                    out("file-name", p, "", "")
                if ext == ".zip":
                    scan_zip(p, out)
                elif ext in OTHER_ARCHIVES:
                    counts["other-archive"] = counts.get("other-archive", 0) + 1
                elif ext in SCAN_EXT:
                    try:
                        if os.path.getsize(p) <= MAX_SCAN:
                            with open(p, "rb") as g:
                                hits = content_hits(g.read())
                            if hits:
                                out("content", p, "", ",".join(hits))
                    except OSError:
                        pass
                if nfiles % 200000 == 0:
                    print(f"# {nfiles} files, at {d}", file=sys.stderr, flush=True)
    fh.close()
    print(f"# done: {nfiles} files; {counts}", file=sys.stderr)


if __name__ == "__main__":
    main()
