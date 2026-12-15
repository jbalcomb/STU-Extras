#!/usr/bin/env python3
"""Our progress against the in-game AI players, from the per-turn turns.tsv files of a run directory.
Columns p0..p5 _cities/_units/_gold; p0 = human. Prints, per variant, the median over games of our
cities/units and of the AI players' mean cities/units at turns 50..400, and the share of games where we
hold at least the AI mean. Boss (2026-12-03): "see the data for the in-game AI and get some sense of how
your progress is tracking". Powered by Claude."""
import glob, os, sys
import pandas as pd

def load(run):
    rows = []
    for f in sorted(glob.glob(os.path.join(run, "**", "game_*_turns.tsv"), recursive=True)):
        t = pd.read_csv(f, sep="\t").drop_duplicates("turn").set_index("turn").sort_index()
        variant = f.split(os.sep)[-3] if "seeds_" in f else os.path.basename(os.path.dirname(f))
        n_ai = int(t["num_players"].iloc[0]) - 1 if "num_players" in t else 4
        ai = [p for p in range(1, 6) if f"p{p}_cities" in t and t[f"p{p}_name"].iloc[0] not in ("", None)][:n_ai]
        for T in (50, 100, 150, 200, 250, 300, 350, 400):
            if T not in t.index:
                continue
            r = t.loc[T]
            ai_c = [r[f"p{p}_cities"] for p in ai]; ai_u = [r[f"p{p}_units"] for p in ai]
            rows.append(dict(variant=variant, game=f, turn=T, our_cities=r["p0_cities"], our_units=r["p0_units"], our_pop=r.get("p0_pop", float("nan")),
                             ai_cities=sum(ai_c) / len(ai_c), ai_units=sum(ai_u) / len(ai_u), ai_max_cities=max(ai_c), ai_max_units=max(ai_u)))
    return pd.DataFrame(rows)

def main():
    d = load(sys.argv[1])
    if d.empty:
        print("no turns.tsv found"); return
    pd.set_option("display.width", 200)
    for v, g in d.groupby("variant"):
        print(f"\n[{v}]  games alive at turn: " + " ".join(f"{T}:{(g.turn == T).sum()}" for T in sorted(g.turn.unique())))
        s = g.groupby("turn").agg(our_cities=("our_cities", "median"), ai_cities=("ai_cities", "median"), ai_max_cities=("ai_max_cities", "median"),
                                  our_units=("our_units", "median"), ai_units=("ai_units", "median"), ai_max_units=("ai_max_units", "median"))
        s["we>=ai cities"] = g.groupby("turn").apply(lambda x: (x.our_cities >= x.ai_cities).mean()).round(2)
        s["we>=ai units"] = g.groupby("turn").apply(lambda x: (x.our_units >= x.ai_units).mean()).round(2)
        print(s.round(1).to_string())

if __name__ == "__main__":
    main()
