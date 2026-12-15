#!/usr/bin/env python3
"""Survival summary of an autopilot round: per game, when the game ended and why, cities / units / capital garrison at
turns 100 and 200, defences of own cities won and lost (COMBAT end lines with at_city=1 and defender=p0), and the
city ladder (first turn with 2, 3, 4 cities). Usage: og-survival-summary.py ROUND_DIR VARIANT... -> TSV on stdout plus
per-variant medians on stderr. Powered by Claude."""
import os, re, sys, glob, statistics

def med(xs):
    xs = [x for x in xs if x is not None]
    return "%g (%d)" % (statistics.median(xs), len(xs)) if xs else "- (0)"

def game_rows(d, variant):
    rows = []
    logs = [p for p in glob.glob(os.path.join(d, variant, "game_*.log")) if re.search(r"game_(\d+)\.log$", p)]
    for log in sorted(logs, key=lambda p: int(re.search(r"game_(\d+)\.log$", p).group(1))):
        g = int(re.search(r"game_(\d+)\.log$", log).group(1))
        txt = open(log, "r", errors="replace").read()
        m = re.search(r"FINISHED \((.*?)\): (\d+) turns", txt)
        end_turn = int(m.group(2)) if m else None
        defeated = 1 if (m and "defeated" in m.group(1)) else 0
        won = lost = 0
        first_lost = None
        for cm in re.finditer(r"COMBAT #\d+ end turn=(\d+) .*?at_city=1 .*?defender=p0 .*?vs p0\(us\) (\d+)/(\d+) alive", txt):
            if int(cm.group(2)) == 0:
                lost += 1
                if first_lost is None: first_lost = int(cm.group(1))
            else:
                won += 1
        at = {}
        ladder = {2: None, 3: None, 4: None}
        tsv = os.path.join(d, variant, "game_%d_turns.tsv" % g)
        if os.path.exists(tsv):
            with open(tsv) as f:
                hdr = f.readline().rstrip("\n").split("\t")
                h = {k: i for i, k in enumerate(hdr)}
                for line in f:
                    p = line.rstrip("\n").split("\t")
                    if len(p) < len(hdr): continue
                    try: t = int(p[h["turn"]])
                    except ValueError: continue
                    c, u, gar = p[h["p0_cities"]], p[h["p0_units"]], p[h.get("p0_cap_garrison", h["p0_units"])]
                    for k in (2, 3, 4):
                        if ladder[k] is None and c.isdigit() and int(c) >= k: ladder[k] = t
                    if t in (100, 200): at[t] = (c, u, gar)
        c100, u100, g100 = at.get(100, ("-", "-", "-"))
        c200, u200, g200 = at.get(200, ("-", "-", "-"))
        rows.append(dict(variant=variant, game=g, end_turn=end_turn, defeated=defeated, cities100=c100, units100=u100, garr100=g100,
                         cities200=c200, units200=u200, garr200=g200, def_won=won, def_lost=lost, first_def_lost=first_lost,
                         city2_t=ladder[2], city3_t=ladder[3], city4_t=ladder[4]))
    return rows

def main():
    d, variants = sys.argv[1], sys.argv[2:]
    cols = ["variant", "game", "end_turn", "defeated", "cities100", "units100", "garr100", "cities200", "units200", "garr200",
            "def_won", "def_lost", "first_def_lost", "city2_t", "city3_t", "city4_t"]
    print("\t".join(cols))
    summary = []
    for v in variants:
        rows = game_rows(d, v)
        for r in rows:
            print("\t".join("-" if r[c] is None else str(r[c]) for c in cols))
        if not rows: continue
        alive200 = [r for r in rows if r["defeated"] == 0]
        def num(k, rs): return [int(r[k]) for r in rs if str(r[k]).lstrip("-").isdigit() and r[k] != "-"]
        summary.append("%-5s n=%d defeated=%d (turns %s) def_won=%d def_lost=%d | city2/3/4 med %s / %s / %s | at100: cities %s units %s garr %s | at200 (alive): cities %s units %s garr %s" % (
            v, len(rows), sum(r["defeated"] for r in rows), ",".join(str(r["end_turn"]) for r in rows if r["defeated"]),
            sum(r["def_won"] for r in rows), sum(r["def_lost"] for r in rows),
            med([r["city2_t"] for r in rows]), med([r["city3_t"] for r in rows]), med([r["city4_t"] for r in rows]),
            med(num("cities100", rows)), med(num("units100", rows)), med(num("garr100", rows)),
            med(num("cities200", alive200)), med(num("units200", alive200)), med(num("garr200", alive200))))
    print("\n".join(summary), file=sys.stderr)

if __name__ == "__main__":
    main()
