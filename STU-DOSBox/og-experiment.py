#!/usr/bin/env python3
"""og-experiment.py -- run build-order (or any OG_STYLE_* setting) variants of the OG
autopilot across a seed range and collect end-of-game metrics into one CSV.

    ./og-experiment.py --variants variants.json --seeds 777-788 --turns 120 --out /path/exp1
    ./og-experiment.py --variants variants.json --seeds 777-788 --turns 120 --out /path/exp1 --only settlers-early

variants.json: {"name": {"OG_STYLE_BUILD": "Unit,Settlers,...", "OG_STYLE_GARRISON": "4"}, ...}
Each variant runs all seeds in parallel (one run-og-games.sh call, --jobs = number of seeds).
Output: <out>/results.csv with one row per (variant, seed): the game_N_metrics.json the autopilot
writes at the end of each game (reason, end_turn, defeated, cities, max_cities, pop, units, gold,
mana, ticks, wall_s) plus the variant's settings.  Re-running appends; existing (variant, seed)
rows are skipped.  Powered by Claude.
"""
import argparse, csv, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
FIELDS = ["variant", "seed", "reason", "end_turn", "turns_done", "defeated", "cities", "max_cities",
          "pop", "units", "gold", "mana", "ticks", "wall_s",
          "settlers_built", "founded", "lost", "captures", "first_found_turn", "banished", "bought", "gold_spent", "settings"]   # settler outcome counters   /* CLAUDE */


def parse_seeds(spec):
    a, b = spec.split("-") if "-" in spec else (spec, spec)
    return list(range(int(a), int(b) + 1))


def load_done(path):
    done = set()
    if os.path.exists(path):
        with open(path) as f:
            for r in csv.DictReader(f, delimiter="\t" if path.endswith(".tsv") else ","):
                if r.get("reason", "").startswith("missing"):     # never ran: do it on the next run   /* CLAUDE */
                    continue
                done.add((r["variant"], int(r["seed"])))
    return done


def mem_available_gb():
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) / 1048576.0
    except OSError:
        pass
    return 0.0


def run_variant(name, settings, seeds, args):
    """Run the variant's seeds in chunks of --jobs; each chunk is one run-og-games.sh call.
    Every chunk waits until MemAvailable leaves --reserve-gb plus ~0.15 GB per game free:
    36 parallel DOSBoxes once took a 30 GB box to the OOM killer (2026-12-02)."""
    out = os.path.join(args.out, name)
    env = dict(os.environ)
    env.setdefault("OG_STYLE", "basic")
    env.update({k: str(v) for k, v in settings.items()})
    rows = []
    for start in range(0, len(seeds), args.jobs):
        chunk = seeds[start:start + args.jobs]
        need = args.reserve_gb + 0.15 * len(chunk)
        waited = 0
        while mem_available_gb() < need and waited < 600:
            print(f"{name}: waiting for memory ({mem_available_gb():.1f} GB available, need {need:.1f})", flush=True)
            time.sleep(10); waited += 10
        cout = os.path.join(out, f"seeds_{chunk[0]}")
        start = ["--newgame", args.newgame] if args.newgame else ["--save", args.save]   # a generated map per seed, or the fixed save   /* CLAUDE */
        cmd = [os.path.join(HERE, "run-og-games.sh")] + start + ["--rng-seed", "auto",
               "--seed-base", str(chunk[0]), "--turns", str(args.turns), "--jobs", str(len(chunk)),
               "--core", "dynamic", "--out", cout]
        os.makedirs(cout, exist_ok=True)
        rc = 3
        for attempt in range(1, 31):            # the runner refuses (exit 3) while MemAvailable is short: wait, retry   /* CLAUDE */
            with open(cout + ".runner.log", "a") as log:
                rc = subprocess.run(cmd, env=env, cwd=HERE, stdout=log, stderr=subprocess.STDOUT).returncode
            if rc != 3:
                break
            print(f"{name}: seeds {chunk[0]}-{chunk[-1]}: runner refused (memory), retry {attempt} in 60 s", flush=True)
            time.sleep(60)
        if rc == 3:                              # no rows: a re-run picks these seeds up again
            print(f"{name}: seeds {chunk[0]}-{chunk[-1]} SKIPPED (memory short for 30 min); re-run to fill in", flush=True)
            continue
        rows.extend(collect(name, settings, chunk, cout))
    return rows


def collect(name, settings, seeds, out):
    rows = []
    for j, seed in enumerate(seeds, 1):
        rec = {"variant": name, "seed": seed, "settings": json.dumps(settings, sort_keys=True)}
        mpath = os.path.join(out, f"game_{j}_metrics.json")
        if os.path.exists(mpath):
            with open(mpath) as f:
                rec.update(json.load(f))
        else:                                   # no metrics file: take what the turn log has
            tpath = os.path.join(out, f"game_{j}_turns.tsv")
            try:
                with open(tpath) as f:
                    last = list(csv.DictReader(f, delimiter="	"))[-1]
                rec.update({"reason": "no metrics", "end_turn": last["turn"], "cities": last["p0_cities"],
                            "units": last["p0_units"], "gold": last["p0_gold"], "mana": last["p0_mana"]})
            except Exception as e:  # noqa: BLE001
                rec.update({"reason": f"missing ({e})"})
        rows.append(rec)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", required=True)
    ap.add_argument("--seeds", default="777-788")
    ap.add_argument("--turns", type=int, default=120)
    ap.add_argument("--save", default="matchup-cases/seed201_rng777/start.GAM")
    ap.add_argument("--newgame", default=None, help='make-og-save.py args, e.g. "--wizard Merlin --race High_Men --opponents 4 --difficulty Normal --landsize Medium": one generated map per seed (luck of the draw, Boss 2026-12-03) instead of --save')   # /* CLAUDE */
    ap.add_argument("--out", required=True, help="output dir; use a DISK path (experiments/runs/<name>), /tmp is RAM-backed tmpfs here")
    ap.add_argument("--only", action="append", default=[], help="run only these variant names")
    ap.add_argument("--jobs", type=int, default=8, help="games in parallel per chunk (default 8; ~0.11 GB RSS each)")
    ap.add_argument("--reserve-gb", type=float, default=6.0, help="MemAvailable to keep free for the rest of the machine")
    args = ap.parse_args()
    with open(args.variants) as f:
        variants = json.load(f)
    seeds = parse_seeds(args.seeds)
    os.makedirs(args.out, exist_ok=True)
    results = os.path.join(args.out, "results.tsv")                      # Boss: TSV (results.csv of older runs still read)   /* CLAUDE */
    done = load_done(results) | load_done(os.path.join(args.out, "results.csv"))
    new_file = not os.path.exists(results)
    with open(results, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore", delimiter="	")
        if new_file:
            w.writeheader()
        for name, settings in variants.items():
            if name.startswith("_") or args.only and name not in args.only:   # "_comment" keys are notes   /* CLAUDE */
                continue
            todo = [s for s in seeds if (name, s) not in done]
            if not todo:
                print(f"{name}: all seeds done", flush=True)
                continue
            print(f"{name}: running seeds {todo[0]}-{todo[-1]} ...", flush=True)
            for rec in run_variant(name, settings, todo, args):
                w.writerow(rec)
            f.flush()
            print(f"{name}: done", flush=True)
    print("results:", results)


if __name__ == "__main__":
    main()
