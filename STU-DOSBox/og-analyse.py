#!/usr/bin/env python3
# Run with the project venv: ../.venv/bin/python og-analyse.py ... (numpy/pandas/scipy/statsmodels/sklearn live there)
"""og-analyse.py -- statistics over og-experiment.py results.

    ./og-analyse.py /path/exp1/results.csv [--goal cities|pop|expansion] [--propose N]

Uses pandas + scipy + statsmodels when installed (recommended:
    python3 -m pip install --user numpy pandas scipy statsmodels scikit-learn
) and falls back to the standard library otherwise.

Per variant: n, survival rate, mean cities / population / units at the end with 95% confidence
intervals, P(>= 2 cities), and the goal score.  Across variants: a one-way ANOVA / Kruskal-Wallis
on the goal, pairwise Welch t-tests against the best variant, and a logistic regression (statsmodels
Logit) of survival and of expansion on build-order features (1 / (1 + rank of an item's first
appearance)).  --propose N scores single moves of the best order with the fitted model and prints the
N most promising new orders.  Goal "expansion" = cities + pop/10.  Powered by Claude.
"""
import argparse, csv, json, math, random, statistics, sys
from collections import defaultdict

try:
    import numpy as np
    import pandas as pd
    from scipy import stats
    import statsmodels.api as sm
    HAVE_LIBS = True
except ImportError:
    HAVE_LIBS = False

ITEMS = ["Unit", "Settlers", "Granary", "BuildersHall", "Smithy", "Barracks", "Marketplace",
         "FarmersMarket", "Sawmill", "Library", "Shrine", "CityWalls", "Housing"]


def t2c(vals):
    """Mean turn of the second city over the runs that got one ('-' when none).  Powered by Claude."""
    v = [x for x in vals if x is not None and x >= 0]
    return f"{sum(v) / len(v):5.0f}" if v else "    -"


def load(path):
    rows = []
    with open(path) as f:
        for r in csv.DictReader(f, delimiter="	" if path.endswith(".tsv") else ","):   # Boss: TSV   /* CLAUDE */
            try:
                r["cities"] = int(r.get("cities") or 0)
                r["pop"] = int(r.get("pop") or 0)
                r["units"] = int(r.get("units") or 0)
                for k in ("settlers_built", "founded", "lost", "captures", "banished"):          # settler outcome counters (0 for older runs)   /* CLAUDE */
                    r[k] = int(r.get(k) or 0)
                r["first_found_turn"] = int(r.get("first_found_turn") or -1)
                r["end_turn"] = int(r.get("end_turn") or 0)
                r["defeated"] = 1 if str(r.get("defeated", "")).lower() in ("1", "true") or "defeated" in (r.get("reason") or "") else 0
                r["settings"] = json.loads(r.get("settings") or "{}")
            except ValueError:
                continue
            r["build"] = r["settings"].get("OG_STYLE_BUILD", "")
            rows.append(r)
    return rows


def goal_value(r, goal):
    if goal == "cities":
        return float(r["cities"])
    if goal == "pop":
        return float(r["pop"])
    return r["cities"] + r["pop"] / 10.0


def order_features(build):
    names = [t for t in build.replace(" ", "").split(",") if t]
    feats = []
    for it in ITEMS:
        pos = next((i for i, nm in enumerate(names) if nm == it), None)
        feats.append(0.0 if pos is None else 1.0 / (1.0 + pos))
    return feats


# ---------------------------------------------------------------- fallback ----
def bootstrap_ci(xs, n=2000, alpha=0.05):
    if not xs:
        return (float("nan"), float("nan"))
    rnd = random.Random(1)
    vals = sorted(statistics.mean([rnd.choice(xs) for _ in xs]) for _ in range(n))
    return vals[int(alpha / 2 * n)], vals[int((1 - alpha / 2) * n) - 1]


def logistic_fit_plain(X, y, iters=3000, lr=0.5, l2=0.01):
    n, d = len(X), len(X[0])
    w, b = [0.0] * d, 0.0
    for _ in range(iters):
        gw, gb = [0.0] * d, 0.0
        for xi, yi in zip(X, y):
            z = b + sum(wj * xj for wj, xj in zip(w, xi))
            p = 1.0 / (1.0 + math.exp(-max(-30, min(30, z))))
            e = p - yi
            gb += e
            for j in range(d):
                gw[j] += e * xi[j]
        b -= lr * gb / n
        for j in range(d):
            w[j] -= lr * (gw[j] / n + l2 * w[j])
    return w, b


def predict_plain(w, b, x):
    z = b + sum(wj * xj for wj, xj in zip(w, x))
    return 1.0 / (1.0 + math.exp(-max(-30, min(30, z))))


# ------------------------------------------------------------------- main ----
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--goal", default="expansion", choices=["cities", "pop", "expansion"])
    ap.add_argument("--propose", type=int, default=0)
    args = ap.parse_args()
    rows = load(args.results)
    if not rows:
        sys.exit("no rows")
    for r in rows:
        r["goal"] = goal_value(r, args.goal)
        r["survived"] = 1 - r["defeated"]
        r["expanded"] = 1 if r["cities"] >= 2 else 0

    if HAVE_LIBS:
        df = pd.DataFrame(rows)
        g = df.groupby("variant")
        def ci(x):
            if len(x) < 2:
                return (float("nan"), float("nan"))
            m, se = x.mean(), stats.sem(x)
            h = se * stats.t.ppf(0.975, len(x) - 1)
            return (m - h, m + h)
        print(f"{'variant':20s} {'n':>3s} {'surv':>5s} {'cities':>18s} {'pop':>18s} {'units':>6s} {'P(>=2c)':>8s} {'goal':>6s} {'settlers b/f/l':>15s} {'t2c':>5s}")
        summary = []
        for name, d in g:
            cl, ch = ci(d["cities"]); pl, ph = ci(d["pop"])
            print(f"{name:20s} {len(d):3d} {d['survived'].mean():5.2f} {d['cities'].mean():5.2f} [{cl:5.2f},{ch:5.2f}] "
                  f"{d['pop'].mean():6.1f} [{pl:6.1f},{ph:6.1f}] {d['units'].mean():6.1f} {d['expanded'].mean():8.2f} {d['goal'].mean():6.2f} "
                  f"{d['settlers_built'].mean():4.1f}/{d['founded'].mean():4.1f}/{d['lost'].mean():4.1f} {t2c(d['first_found_turn']):>5s}")
            summary.append((d["goal"].mean(), name))
        summary.sort(reverse=True)
        best = summary[0][1]
        print("\nranking by goal (%s): " % args.goal + ", ".join(f"{n} ({v:.2f})" for v, n in summary))
        groups = [d["goal"].values for _, d in g]
        if len(groups) >= 2:
            f_stat, f_p = stats.f_oneway(*groups)
            k_stat, k_p = stats.kruskal(*groups)
            print(f"\none-way ANOVA on goal: F={f_stat:.2f} p={f_p:.3f}; Kruskal-Wallis: H={k_stat:.2f} p={k_p:.3f}")
            print(f"pairwise Welch t-test vs {best}:")
            bg = g.get_group(best)["goal"]
            for name, d in g:
                if name == best:
                    continue
                t, p = stats.ttest_ind(bg, d["goal"], equal_var=False)
                print(f"  {name:20s} diff={bg.mean() - d['goal'].mean():+.2f} t={t:.2f} p={p:.3f}")
        # ---- multi-level models (Boss): variant fixed, seed random intercept ----
        # Every variant plays the same seeds, so the seed effect (map/RNG difficulty) is
        # shared and a random intercept per seed removes it from the variant contrasts.
        if df["variant"].nunique() >= 2 and df["seed"].nunique() >= 2:
            import statsmodels.formula.api as smf
            from statsmodels.genmod.bayes_mixed_glm import BinomialBayesMixedGLM, PoissonBayesMixedGLM
            df["variant"] = pd.Categorical(df["variant"], categories=[best] + sorted(set(df["variant"]) - {best}))
            print(f"\nlinear mixed model: goal ~ variant + (1 | seed)   (reference = {best})")
            try:
                mlm = smf.mixedlm("goal ~ C(variant)", df, groups=df["seed"]).fit(reml=True)
                for name, coef, se, pv in zip(mlm.params.index, mlm.params, mlm.bse, mlm.pvalues):
                    if name.startswith("C(variant)"):
                        print(f"  {name.split('[T.')[-1].rstrip(']'):20s} {coef:+6.2f} (se {se:4.2f}) p={pv:.3f}")
                print(f"  seed random-intercept variance {float(mlm.cov_re.iloc[0, 0]):.2f}, residual {mlm.scale:.2f}")
            except Exception as e:  # noqa: BLE001
                print(f"  mixedlm failed: {e}")
            for target, Model in (("survived", BinomialBayesMixedGLM), ("cities", PoissonBayesMixedGLM)):
                if df[target].min() == df[target].max():
                    print(f"\nmixed GLM for {target}: no variation, skipped")
                    continue
                try:
                    mg = Model.from_formula(f"{target} ~ C(variant)", {"seed": "0 + C(seed)"}, df).fit_vb()
                    print(f"\nBayesian mixed GLM ({Model.__name__}): {target} ~ variant + (1 | seed); posterior mean (sd)")
                    for name, m_, sd_ in zip(mg.model.exog_names, mg.fe_mean, mg.fe_sd):
                        label = name.split("[T.")[-1].rstrip("]") if name.startswith("C(variant)") else name
                        print(f"  {label:20s} {m_:+6.2f} ({sd_:4.2f})")
                    print(f"  seed random-effect sd (posterior mean) {float(np.exp(mg.vcp_mean[0])):.2f}")
                except Exception as e:  # noqa: BLE001
                    print(f"  {Model.__name__} failed: {e}")
            df["variant"] = df["variant"].astype(str)

        builds = {name: d["build"].iloc[0] for name, d in g}
        if len(set(builds.values())) >= 2:
            X = np.array([order_features(b) for b in df["build"]])
            Xc = sm.add_constant(X, has_constant="add")
            fits = {}
            for target in ("survived", "expanded"):
                y = df[target].values
                if y.min() == y.max():
                    print(f"\n{target}: no variation, model skipped")
                    continue
                try:
                    fits[target] = sm.Logit(y, Xc).fit_regularized(alpha=0.5, disp=0)
                except Exception:  # noqa: BLE001  (singular Hessian with few distinct orders)
                    from sklearn.linear_model import LogisticRegression
                    lr = LogisticRegression(C=1.0, max_iter=1000).fit(X, y)

                    class _Fit:                       # the two methods the report uses
                        def __init__(self, m):
                            self.params = np.concatenate([m.intercept_, m.coef_[0]])
                            self._m = m
                        def predict(self, xc):
                            return self._m.predict_proba(np.asarray(xc)[:, 1:])[:, 1]
                    fits[target] = _Fit(lr)
                    print(f"\n{target}: statsmodels Logit singular, using sklearn L2 logistic regression")
            if fits:
                print("\nlogistic regression (feature = 1/(1+rank of first appearance)); coefficients:")
                print(f"{'item':14s}" + "".join(f"{t:>12s}" for t in fits))
                for i, it in enumerate(ITEMS):
                    print(f"{it:14s}" + "".join(f"{fits[t].params[i + 1]:12.2f}" for t in fits))
                print("\npredicted per variant: " + "  ".join(f"P({t})" for t in fits))
                for name in sorted(builds):
                    x = np.array([[1.0] + order_features(builds[name])])
                    print(f"  {name:20s} " + "  ".join(f"{float(fits[t].predict(x)[0]):.2f}" for t in fits))
                if args.propose:
                    base = [t for t in builds[best].replace(" ", "").split(",") if t]
                    cands = {}
                    for i in range(len(base)):
                        for j in range(len(base)):
                            if i == j:
                                continue
                            o = base[:]; item = o.pop(i); o.insert(j, item)
                            key = ",".join(o)
                            if key in builds.values() or key in cands:
                                continue
                            x = np.array([[1.0] + order_features(key)])
                            ps = float(fits["survived"].predict(x)[0]) if "survived" in fits else 1.0
                            pe = float(fits["expanded"].predict(x)[0]) if "expanded" in fits else 0.0
                            cands[key] = ps * (1 + pe)
                    print(f"\nproposed next orders (moves of {best}), score = P(survive) * (1 + P(expand)):")
                    for k, sc in sorted(cands.items(), key=lambda kv: -kv[1])[: args.propose]:
                        print(f"  {sc:.3f}  {k}")
        return

    # ------------------------------------------------------ standard library ----
    print("(numpy/pandas/scipy/statsmodels not installed: standard-library statistics)")
    by = defaultdict(list)
    for r in rows:
        by[r["variant"]].append(r)
    print(f"{'variant':20s} {'n':>3s} {'surv':>5s} {'cities':>14s} {'pop':>14s} {'units':>6s} {'P(>=2c)':>8s} {'goal':>6s} {'settlers b/f/l':>15s} {'t2c':>5s}")
    ranking = []
    for name, rs in sorted(by.items()):
        n = len(rs)
        cities = [r["cities"] for r in rs]; pops = [r["pop"] for r in rs]
        clo, chi = bootstrap_ci(cities); plo, phi = bootstrap_ci(pops)
        gval = statistics.mean(r["goal"] for r in rs)
        print(f"{name:20s} {n:3d} {statistics.mean(r['survived'] for r in rs):5.2f} {statistics.mean(cities):4.2f} [{clo:.2f},{chi:.2f}] "
              f"{statistics.mean(pops):5.1f} [{plo:.1f},{phi:.1f}] {statistics.mean(r['units'] for r in rs):6.1f} "
              f"{statistics.mean(r['expanded'] for r in rs):8.2f} {gval:6.2f} "
              f"{statistics.mean(r['settlers_built'] for r in rs):4.1f}/{statistics.mean(r['founded'] for r in rs):4.1f}/{statistics.mean(r['lost'] for r in rs):4.1f} "
              f"{t2c([r['first_found_turn'] for r in rs]):>5s}")
        ranking.append((gval, name))
    ranking.sort(reverse=True)
    print("\nranking by goal (%s): " % args.goal + ", ".join(f"{n} ({v:.2f})" for v, n in ranking))
    builds = {name: rs[0]["build"] for name, rs in by.items()}
    if len(set(builds.values())) >= 2:
        X = [order_features(r["build"]) for r in rows]
        ws, bs = logistic_fit_plain(X, [r["survived"] for r in rows])
        we, be = logistic_fit_plain(X, [r["expanded"] for r in rows])
        print("\nlogistic model (feature = 1/(1+rank of first appearance)):")
        for it, a, c in zip(ITEMS, ws, we):
            print(f"{it:14s} {a:10.2f} {c:10.2f}")
        if args.propose:
            best = ranking[0][1]
            base = [t for t in builds[best].replace(" ", "").split(",") if t]
            cands = {}
            for i in range(len(base)):
                for j in range(len(base)):
                    if i == j:
                        continue
                    o = base[:]; item = o.pop(i); o.insert(j, item)
                    key = ",".join(o)
                    if key in builds.values() or key in cands:
                        continue
                    x = order_features(key)
                    cands[key] = predict_plain(ws, bs, x) * (1 + predict_plain(we, be, x))
            print(f"\nproposed next orders (moves of {best}):")
            for k, sc in sorted(cands.items(), key=lambda kv: -kv[1])[: args.propose]:
                print(f"  {sc:.3f}  {k}")


if __name__ == "__main__":
    main()
