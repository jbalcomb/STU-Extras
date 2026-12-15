#!/usr/bin/env python3
"""og-round-summary.py DIR VARIANT... -- summarise an autopilot round (run-og-games.sh batches under DIR/VARIANT/) against
the expansion ladder: per game the turn of the 2nd/3rd/4th city, the Sawmill turn, the capital's production at turns
25/50/100 (p0_cap_* columns of turns.tsv), farmers/pop at 50, gold, pop, units, last turn, cities. Writes DIR/summary.tsv
and prints per-variant medians. Powered by Claude."""
import glob, os, statistics, sys
OUT = sys.argv[1]; variants = sys.argv[2:]; rows = []
for v in variants:
    for t in sorted(glob.glob("%s/%s/game_*_turns.tsv" % (OUT, v))):
        lines = [l.rstrip("\n").split("\t") for l in open(t)]
        h = {k: i for i, k in enumerate(lines[0])}; g = os.path.basename(t).split("_")[1]
        c2 = c3 = c4 = sm = None; P = {}; F = {}; E = {}; last = None
        for r in lines[1:]:
            if len(r) < len(lines[0]): continue
            tn = int(r[h["turn"]]); c = int(r[h["p0_cities"]])
            if sm is None and int(r[h["p0_cap_sawmill"]]) > 0: sm = tn
            if c2 is None and c >= 2: c2 = tn
            if c3 is None and c >= 3: c3 = tn
            if c4 is None and c >= 4: c4 = tn
            if tn in (25, 50, 100): P[tn] = int(r[h["p0_cap_prod"]]); F[tn] = "%s/%s" % (r[h["p0_cap_farmers"]], r[h["p0_cap_popk"]])
            if tn in (25, 50, 100) and "p0_explored" in h: E[tn] = int(r[h["p0_explored"]])   # explored squares (2026-12-10 explorer rounds)
            last = r
        if last is None: continue
        rows.append((v, g, sm, c2, c3, c4, P.get(25), P.get(50), P.get(100), F.get(50), int(last[h["p0_gold"]]), int(last[h["p0_cap_popk"]]), int(last[h["p0_units"]]), int(last[h["turn"]]), int(last[h["p0_cities"]]), E.get(25), E.get(50), E.get(100)))
with open(OUT + "/summary.tsv", "w") as fh:
    fh.write("variant\tgame\tsawmill_t\tcity2_t\tcity3_t\tcity4_t\tprod25\tprod50\tprod100\tfarmers_pop50\tgold_end\tpopk_end\tunits_end\tlast_turn\tcities_end\texplored25\texplored50\texplored100\n")
    for r in rows: fh.write("\t".join("-" if x is None else str(x) for x in r) + "\n")
def med(xs): xs = [x for x in xs if x is not None]; return statistics.median(xs) if xs else "-"
print("variant\tn\tsawmill med\tcity2 med (n)\tcity3 med (n)\tcity4 med (n)\tprod25/50/100 med\tgold med\tpop med\tcities_end mean\tended early\texplored25/50/100 med")
for v in variants:
    R = [r for r in rows if r[0] == v]
    if not R: continue
    print("%s\t%d\t%s\t%s (%d)\t%s (%d)\t%s (%d)\t%s/%s/%s\t%s\t%s\t%.2f\t%d" % (v, len(R), med([r[2] for r in R]), med([r[3] for r in R]), sum(r[3] is not None for r in R), med([r[4] for r in R]), sum(r[4] is not None for r in R), med([r[5] for r in R]), sum(r[5] is not None for r in R), med([r[6] for r in R]), med([r[7] for r in R]), med([r[8] for r in R]), med([r[10] for r in R]), med([r[11] for r in R]), statistics.mean(r[14] for r in R), sum(r[13] < 100 for r in R)) + "\t%s/%s/%s" % (med([r[15] for r in R]), med([r[16] for r in R]), med([r[17] for r in R])))
