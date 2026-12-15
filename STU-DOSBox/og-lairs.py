#!/usr/bin/env python3
"""Lair intuition from what the player saw (Boss, 2026-12-04): scouting prompts and the battles fought.
Reads game_*_lair-reports.tsv (turn, wx, wy, kind, prompt text; or the LAIR REPORT log lines when the file
is missing) and game_*_combat.tsv; prints, per lair kind, the named guard kinds seen in prompts, and for
every lair we later attacked (a battle on a reported tile with us as attacker) the full enemy composition
and the outcome. The join is the "rough estimate": prompt kind + named guard -> what was actually there.
Usage: og-lairs.py RUN_DIR [RUN_DIR ...]. Powered by Claude."""
import collections, glob, os, re, sys
import pandas as pd

def reports(d):
    rows = []
    for g in sorted(glob.glob(os.path.join(d, "**", "game_*.log"), recursive=True)):
        if not re.search(r"game_\d+\.log$", g):
            continue
        base = g[:-4]
        rf = base + "_lair-reports.tsv"
        if os.path.exists(rf):
            for l in open(rf, errors="replace"):
                p = l.rstrip("\n").split("\t")
                if len(p) >= 5:
                    rows.append(dict(game=base, turn=int(p[0]), wx=int(p[1]), wy=int(p[2]), kind=p[3], text=p[4]))
        else:
            for l in open(g, errors="replace"):
                m = re.search(r"LAIR REPORT turn (\d+) at \((\d+),(\d+)\) ([^:]+): (.*)", l)
                if m:
                    rows.append(dict(game=base, turn=int(m.group(1)), wx=int(m.group(2)), wy=int(m.group(3)), kind=m.group(4).strip(), text=m.group(5).strip()))
    r = pd.DataFrame(rows)
    if not r.empty:
        r["guard"] = r.text.str.extract(r"spotted (?:an? )?(.+?) within", expand=False).fillna("(no guards named)")
    return r

def battles_at(base, wx, wy):
    f = base + "_combat.tsv"
    if not os.path.exists(f):
        return []
    try:
        d = pd.read_csv(f, sep="\t")
    except Exception:
        return []
    out = []
    for cid, b in d.groupby("combat"):
        st = b[b.phase == "start"]
        if st.empty or int(st.wx.iloc[0]) != wx or int(st.wy.iloc[0]) != wy or int(st.attacker.iloc[0]) != 0:
            continue
        e = b[b.phase == "end"]
        theirs = st[st.side != 0]
        comp = collections.Counter(f"{n}L{l}" for n, l in zip(theirs.name, theirs.level))
        won = (not e.empty) and len(e[(e.side == 0) & (e.status == 0)]) > 0 and len(e[(e.side != 0) & (e.status == 0)]) == 0
        out.append(dict(turn=int(st.game_turn.iloc[0]), comp=" ".join(f"{k}x{v}" if v > 1 else k for k, v in sorted(comp.items())), won=won))
    return out

def main():
    r = pd.concat([reports(d) for d in sys.argv[1:]], ignore_index=True) if len(sys.argv) > 1 else pd.DataFrame()
    if r.empty:
        print("no reports"); return
    print(f"reports: {len(r)} from {r.game.nunique()} games")
    print("\nnamed guard by lair kind (what the prompt said):")
    t = r.groupby(["kind", "guard"]).size().reset_index(name="n").sort_values(["kind", "n"], ascending=[True, False])
    print(t.to_string(index=False))
    print("\nreported lairs later attacked by us (prompt -> what was there):")
    n = 0
    for _, row in r.iterrows():
        for b in battles_at(row.game, row.wx, row.wy):
            if b["turn"] >= row.turn:
                n += 1
                print(f"  {row.kind:15s} prompt '{row.guard}' -> battle turn {b['turn']}: [{b['comp']}] {'won' if b['won'] else 'lost'}")
    if n == 0:
        print("  none yet (no attacks on lairs in these runs)")
    # the pooled prior: per (kind, named guard) the largest enemy stack ever seen behind that prompt, and
    # how often that prompt was fought; written for the autopilot (OG_STYLE_LAIR_PRIOR) as rough estimates
    prior = collections.defaultdict(lambda: [0, 0, 0])   # max units, fights, wins
    for _, row in r.iterrows():
        for b in battles_at(row.game, row.wx, row.wy):
            if b["turn"] >= row.turn:
                units = sum(int(x.split("x")[1]) if "x" in x else 1 for x in b["comp"].split()) if b["comp"] else 0
                k = (row.kind, row.guard); prior[k][0] = max(prior[k][0], units); prior[k][1] += 1; prior[k][2] += int(b["won"])
    if prior and os.environ.get("LAIR_PRIOR_OUT"):          # write the pooled prior only when asked: a partial run must not clobber it
        out = os.environ["LAIR_PRIOR_OUT"]
        with open(out, "w") as f:
            f.write("kind\tguard\tmax_units\tfights\twins\n")
            for (k, g), (mx, nf, nw) in sorted(prior.items()):
                f.write(f"{k}\t{g}\t{mx}\t{nf}\t{nw}\n")
        print(f"\nprior written: {out} ({len(prior)} prompt kinds)")

if __name__ == "__main__":
    main()
