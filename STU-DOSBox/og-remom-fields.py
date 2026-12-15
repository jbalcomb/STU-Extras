#!/usr/bin/env python3
"""og-remom-fields.py - extract every field registration (Add_*_Field call) from the ReMoM C sources into a TSV so the
catalogue of inputs can take its names from the disassembly-derived code instead of from guesses.
Columns: file line kind var x_expr y_expr x y x2 y2 label hotkey_expr hk. x/y are evaluated only for integer literals and
for 'base + N' forms (the base variable is kept in x_expr; the OG's popup_base_x/y are 0 for the plain screens).
Usage: og-remom-fields.py [--src ~/STU/devel/ReMoM/MoM/src] [--out Auto-MoM/remom-fields.tsv]
Powered by Claude."""
import argparse, csv, glob, os, re

CALL = re.compile(r"(?:(\w+(?:\[[^\]]*\])?)\s*=\s*)?\bAdd_(\w+?)_Field\s*\((.*?)\)\s*;", re.S)
HK_ARG = {"Button": 4, "Hidden": 4, "Scroll": -2, "Picture": 3, "Multi_Hot_Key": 0, "Input": -2, "Continuous_String_Input": None, "Grid": None}


def split_args(s):
    """Split a C argument list at top-level commas. Powered by Claude."""
    out, depth, cur = [], 0, []
    for ch in s:
        if ch in "([": depth += 1
        elif ch in ")]": depth -= 1
        if ch == "," and depth == 0:
            out.append("".join(cur).strip()); cur = []
        else:
            cur.append(ch)
    if cur: out.append("".join(cur).strip())
    return out


def eval_coord(e):
    """Integer literal or 'base + N' -> int (N for the base form); otherwise None. Powered by Claude."""
    e = re.sub(r"\s+", "", e)
    while e.startswith("(") and e.endswith(")"): e = e[1:-1]
    if re.fullmatch(r"-?\d+", e): return int(e)
    m = re.fullmatch(r"\(?(\w+)\)?\+\(?(\d+)\)?", e)
    if m and m.group(1) in ("popup_base_x", "popup_base_y", "x_start", "y_start", "xpos", "ypos"): return int(m.group(2))
    return None


def eval_hotkey(e):
    """Hotkey argument -> byte code: "O" -> 79, str_hotkey_O__ovrNNN -> 79, empty strings -> 0, else None. Powered by Claude."""
    if e is None: return None
    e = e.strip().lstrip("&")
    m = re.fullmatch(r'"(.)"', e)
    if m: return ord(m.group(1))
    if e == '""': return 0
    m = re.search(r"str_hotkey_(\w)__", e)
    if m: return ord(m.group(1))
    if m is None and re.match(r"(str_)?empty_string|cnst_ZeroString|str_empty", e): return 0
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.expanduser("~/STU/devel/ReMoM/MoM/src"))
    ap.add_argument("--out", default="Auto-MoM/remom-fields.tsv")
    a = ap.parse_args()
    rows = []
    for path in sorted(glob.glob(os.path.join(a.src, "*.c"))):
        text = open(path, errors="replace").read()
        for m in CALL.finditer(text):
            var, kind, args = m.group(1) or "", m.group(2), [re.sub(r"\s+", " ", x) for x in split_args(m.group(3))]   # one line per row: args may span lines
            line = text.count("\n", 0, m.start()) + 1
            x = y = x2 = y2 = None; label = ""
            if kind in ("Button", "Hidden", "Scroll", "Picture", "Input", "Continuous_String_Input", "Grid") and len(args) >= 2:
                x, y = eval_coord(args[0]), eval_coord(args[1])
            if kind == "Hidden" and len(args) >= 4:
                x2, y2 = eval_coord(args[2]), eval_coord(args[3])
            if kind == "Button" and len(args) >= 3:
                lm = re.fullmatch(r'"([^"]*)"', args[2].strip())
                if lm: label = lm.group(1)
            hi = HK_ARG.get(kind)
            hk_expr = args[hi] if (hi is not None and -len(args) <= hi < len(args)) else ""
            rows.append([os.path.basename(path), line, kind, var, args[0] if args else "", args[1] if len(args) > 1 else "",
                         "" if x is None else x, "" if y is None else y, "" if x2 is None else x2, "" if y2 is None else y2,
                         label, hk_expr, "" if eval_hotkey(hk_expr) is None else eval_hotkey(hk_expr)])
    with open(a.out, "w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", quoting=csv.QUOTE_NONE, escapechar="\\")
        w.writerow(["file", "line", "kind", "var", "x_expr", "y_expr", "x", "y", "x2", "y2", "label", "hotkey_expr", "hk"])
        w.writerows(rows)
    kinds = {}
    for r in rows: kinds[r[2]] = kinds.get(r[2], 0) + 1
    print("%d registrations from %d files -> %s; kinds %s; with literal x,y: %d" % (
        len(rows), len(set(r[0] for r in rows)), a.out, kinds, sum(1 for r in rows if r[6] != "" and r[7] != "")))


if __name__ == "__main__":
    main()
