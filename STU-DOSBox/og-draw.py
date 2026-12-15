#!/usr/bin/env python3
"""Luck of the draw (Boss, 2026-12-03): how much of a game's outcome is the start position. Joins each
game's start profile (game.tsv: start_d_neutral / start_d_wizard / start_d_lair = Chebyshev distance from
the capital to the nearest neutral city, enemy wizard city, intact lair at turn 0) to its outcome
(metrics.json: end_turn, cities founded) and reports, per run directory: the profile per seed, the
outcome by threat band, and an OLS of end_turn on the three distances with the variant as a factor.
Usage: og-draw.py RUN_DIR [RUN_DIR ...]. Powered by Claude."""
import glob, json, os, re, sys
import pandas as pd

def load(dirs):
    rows = []
    for d in dirs:
        for g in sorted(glob.glob(os.path.join(d, "**", "game_*_game.tsv"), recursive=True)):
            kv = dict(l.rstrip("\n").split("\t", 1) for l in open(g) if "\t" in l)
            if "start_d_neutral" not in kv:
                continue
            base = g[:-len("_game.tsv")]
            try:
                m = json.load(open(base + "_metrics.json"))
            except OSError:
                continue
            rel = os.path.relpath(base, d).split(os.sep)
            variant = rel[0] if len(rel) > 2 else os.path.basename(d.rstrip("/"))
            rows.append(dict(run=os.path.basename(d.rstrip("/")), variant=variant, seed=int(kv.get("OG_FORCE_SEED", -1)),
                             d_neutral=int(kv["start_d_neutral"]), d_wizard=int(kv["start_d_wizard"]), d_lair=int(kv["start_d_lair"]),
                             end_turn=m["end_turn"], defeated=m["reason"].startswith("defeated"), founded=m.get("founded", 0), max_cities=m.get("max_cities", 1)))
    return pd.DataFrame(rows)

def main():
    d = load(sys.argv[1:])
    if d.empty:
        print("no games with a start profile (game.tsv start_d_*)"); return
    pd.set_option("display.width", 200)
    prof = d.groupby("seed")[["d_neutral", "d_wizard", "d_lair"]].first()
    print("start profile per seed (distance from the capital to the nearest neutral city / enemy wizard city / intact lair):")
    print(prof.T.to_string())
    print("\noutcome by threat band (all variants pooled):")
    for col, cut in (("d_wizard", 8), ("d_neutral", 5), ("d_lair", 3)):
        near, far = d[d[col] <= cut], d[d[col] > cut]
        print(f"  {col} <= {cut}: n={len(near):3d} median end {near.end_turn.median():5.0f} alive@300 {(near.end_turn >= 300).mean():.2f} founded {near.founded.mean():.2f}"
              f"   | > {cut}: n={len(far):3d} median end {far.end_turn.median():5.0f} alive@300 {(far.end_turn >= 300).mean():.2f} founded {far.founded.mean():.2f}")
    print("\nper variant: median end turn and alive@300, split at d_wizard <= 8:")
    for v, g in d.groupby("variant"):
        near, far = g[g.d_wizard <= 8], g[g.d_wizard > 8]
        print(f"  {v:18s} near wizard n={len(near):2d} end {near.end_turn.median() if len(near) else float('nan'):5.0f} @300 {(near.end_turn >= 300).mean() if len(near) else float('nan'):.2f}"
              f"   far n={len(far):2d} end {far.end_turn.median() if len(far) else float('nan'):5.0f} @300 {(far.end_turn >= 300).mean() if len(far) else float('nan'):.2f}")
    try:
        import statsmodels.formula.api as smf
        if d.variant.nunique() > 1:
            fit = smf.ols("end_turn ~ C(variant) + d_neutral + d_wizard + d_lair", d).fit()
        else:
            fit = smf.ols("end_turn ~ d_neutral + d_wizard + d_lair", d).fit()
        print("\nOLS end_turn ~ variant + start distances (coefficient = turns per tile):")
        for k, v in fit.params.items():
            if k.startswith("d_") or k == "Intercept" or k.startswith("C(variant)"):
                print(f"  {k:32s} {v:8.1f}  p={fit.pvalues[k]:.3f}")
        print(f"  R^2 {fit.rsquared:.2f}, n={int(fit.nobs)}")
    except Exception as e:
        print("OLS skipped:", e)

if __name__ == "__main__":
    main()
