#!/usr/bin/env python3
"""og-combat.py -- summarise the autopilot's combat logs (game_N_combat.csv) and settler outcomes
(SETTLER LOST/FOUNDED lines in game_N.log) under one or more run directories.

    ../.venv/bin/python og-combat.py experiments/runs/exp6 [more dirs...]

Per battle: turn, place, attacker/defender, both sides at the start, survivors at the end, result.
Aggregates: battles by our role (defending a city / attacked in the field / attacking), win rate,
losses per battle, enemy compositions that beat us, our unit levels; settler losses by distance from
home, escorts and whether a battle happened that turn.  Powered by Claude.
"""
import csv, glob, os, re, sys, collections

HUMAN = 0


def load_battles(dirs):
    battles = []
    for d in dirs:
        for f in sorted(glob.glob(os.path.join(d, "**", "game_*_combat.tsv"), recursive=True) + glob.glob(os.path.join(d, "**", "game_*_combat.csv"), recursive=True)):
            rows = list(csv.DictReader(open(f), delimiter="	" if f.endswith(".tsv") else ","))   # Boss: TSV (exp6 wrote CSV)   /* CLAUDE */
            by = collections.OrderedDict()
            for r in rows:
                by.setdefault(int(r["combat"]), {"start": [], "end": []})[r["phase"]].append(r)
            for cid, ph in by.items():
                if not ph["start"]:
                    continue
                s0 = ph["start"][0]
                b = {"file": f, "combat": cid, "turn": int(s0["game_turn"]), "att": int(s0["attacker"]), "def": int(s0["defender"]),
                     "wx": int(s0["wx"]), "wy": int(s0["wy"]), "city": s0["city"], "walls": int(s0["walls"]), "auto": int(s0["auto"]),
                     "start": ph["start"], "end": ph["end"], "cturn": int(ph["end"][0]["combat_turn"]) if ph["end"] else -1}
                b["ours0"] = [r for r in ph["start"] if int(r["side"]) == HUMAN]
                b["theirs0"] = [r for r in ph["start"] if int(r["side"]) != HUMAN]
                b["ours1"] = [r for r in ph["end"] if int(r["side"]) == HUMAN and int(r["status"]) == 0]
                b["theirs1"] = [r for r in ph["end"] if int(r["side"]) != HUMAN and int(r["status"]) == 0]
                at_city = int(s0.get("at_city") or 0)
                if at_city == 0:                       # exp6 wrote at_city from the live city table, which is relocated during a battle: use the log's city list   /* CLAUDE */
                    at_city = city_from_log(f, b["turn"], b["wx"], b["wy"])
                b["role"] = "attack" if b["att"] == HUMAN else ("defend city" if at_city == 1 else "defend field")
                if ph["end"]:
                    b["result"] = "won" if b["ours1"] and not b["theirs1"] else ("lost" if not b["ours1"] else "mixed")
                else:
                    b["result"] = "?"
                battles.append(b)
    return battles


_LOG_CITIES = {}


def city_from_log(combat_file, turn, wx, wy):
    """1 if the game log lists a human city at (wx, wy) on or before `turn` ("human cities: city N Name@(x,y)" lines).  Powered by Claude."""
    logf = combat_file.replace("_combat.csv", ".log").replace("_combat.tsv", ".log")
    if logf not in _LOG_CITIES:
        per_turn = []
        try:
            for line in open(logf, errors="replace"):
                if "human cities:" not in line:
                    continue
                m = re.search(r"turn (\d+)", line)
                t = int(m.group(1)) if m else -1
                cities = set((int(x), int(y)) for x, y in re.findall(r"@\((\d+),(\d+)\)", line))
                per_turn.append((t, cities))
        except OSError:
            pass
        _LOG_CITIES[logf] = per_turn
    best = None
    for t, cities in _LOG_CITIES[logf]:
        if t <= turn:
            best = cities
    return 1 if best and (wx, wy) in best else 0


def comp(rows):
    c = collections.Counter(f"{r['name']}L{r['level']}" for r in rows)
    return " ".join(f"{k}x{v}" if v > 1 else k for k, v in sorted(c.items()))



def capital_falls(battles):
    """Per defeated game: the last lost battle at the capital (city 0 in the log's first city list),
    the garrison and attacker there, and the raid sequence before it. Splits "full garrison beaten"
    from "thin garrison picked off" (exp8: 23 vs 15 of 43). Powered by Claude."""
    import json, re
    by_file = collections.OrderedDict()
    for b in battles:
        by_file.setdefault(b["file"], []).append(b)
    falls, thin, full, sides, raids20 = [], 0, 0, collections.Counter(), collections.Counter()
    for f, bs in by_file.items():
        mp = f.replace("_combat.tsv", "_metrics.json").replace("_combat.csv", "_metrics.json")
        if not os.path.exists(mp):
            continue
        m = json.load(open(mp))
        if not str(m.get("reason", "")).startswith("defeated"):
            continue
        lp = f.replace("_combat.tsv", ".log").replace("_combat.csv", ".log")
        cm = re.search(r"human cities: city 0 (\S+?)@", open(lp, errors="replace").read()) if os.path.exists(lp) else None
        cap = cm.group(1) if cm else None
        capb = [b for b in bs if b["role"] == "defend city" and (cap is None or b["city"].strip() == cap)]
        end_turn = m.get("end_turn") or -1
        # the losing battle that ends the game has no end snapshot (the game goes straight to the Hall of
        # Fame): a "?" result at the capital on the last turns counts as the fall   /* CLAUDE */
        lost = [b for b in capb if b["result"] == "lost" or (b["result"] == "?" and b["turn"] >= end_turn - 1)]
        if not lost:
            continue
        x = lost[-1]
        prev = [b for b in capb if b["turn"] < x["turn"]]
        n_ours, n_theirs = len(x["ours0"]), len(x["theirs0"])
        side = x["theirs0"][0]["side"] if x["theirs0"] else "?"
        sides[side] += 1
        raids20[sum(1 for b in prev if x["turn"] - b["turn"] <= 20)] += 1
        if n_ours >= 4:
            full += 1
        elif n_ours <= 2:
            thin += 1
        falls.append((x["turn"], m.get("end_turn"), n_ours, n_theirs, side, comp(x["theirs0"]), comp(x["ours0"]),
                      " ".join("%d:%dv%d%s" % (b["turn"], len(b["ours0"]), len(b["theirs0"]), "W" if b["result"] == "won" else "L") for b in capb[-5:])))
    print("\ncapital falls (last lost battle at the capital, defeated games only): %d" % len(falls))
    for t, e, no, nt, side, th, ou, seq in sorted(falls):
        print("  t%3d end%4s ours %d vs theirs %d (side %s)  theirs [%s]  ours [%s]  seq %s" % (t, e, no, nt, side, th, ou, seq))
    print("  garrison >= 4 beaten: %d; garrison <= 2 picked off: %d; attacker side: %s; raids on the capital in the prior 20 turns: %s"
          % (full, thin, dict(sides), dict(sorted(raids20.items()))))


def main():
    dirs = sys.argv[1:] or ["."]
    battles = load_battles(dirs)
    print(f"battles: {len(battles)}")
    for b in battles[:60]:
        print(f"  t{b['turn']:>3d} {b['role']:12s} {b['city'][:10]:10s} walls={b['walls']} p{b['att']}->p{b['def']} "
              f"ours [{comp(b['ours0'])}] -> {len(b['ours1'])}/{len(b['ours0'])}  theirs [{comp(b['theirs0'])}] -> {len(b['theirs1'])}/{len(b['theirs0'])}  {b['result']} (cturn {b['cturn']})")
    if len(battles) > 60:
        print(f"  ... {len(battles) - 60} more")
    print("\nby role:")
    for role in ("defend city", "defend field", "attack"):
        bs = [b for b in battles if b["role"] == role and b["result"] != "?"]
        if not bs:
            continue
        won = sum(1 for b in bs if b["result"] == "won")
        lost_units = sum(len(b["ours0"]) - len(b["ours1"]) for b in bs)
        print(f"  {role:12s} n={len(bs):3d} won {won / len(bs):.2f}  our units lost/battle {lost_units / len(bs):.2f}  "
              f"our size {sum(len(b['ours0']) for b in bs) / len(bs):.1f} vs theirs {sum(len(b['theirs0']) for b in bs) / len(bs):.1f}")
    print("\ncity defence by walls:")
    for w in (0, 1):
        bs = [b for b in battles if b["role"] == "defend city" and b["walls"] == w and b["result"] != "?"]
        if bs:
            print(f"  walls={w} n={len(bs)} won {sum(1 for b in bs if b['result'] == 'won') / len(bs):.2f}")
    print("\nenemy compositions that beat us (top 12):")
    c = collections.Counter(comp(b["theirs0"]) for b in battles if b["result"] == "lost")
    for k, v in c.most_common(12):
        print(f"  {v:3d}  {k}")
    print("\nour compositions when we lost (top 8):")
    c = collections.Counter(comp(b["ours0"]) for b in battles if b["result"] == "lost")
    for k, v in c.most_common(8):
        print(f"  {v:3d}  {k}")
    # walls: does the AI attack a walled city less often? per game: city battles per 100 turns alive,
    # before and after the first battle that shows walls (the closest marker of their completion)   /* CLAUDE */
    print("\nwalls and the decision to attack (city battles per 100 turns alive, per variant):")
    pergame = collections.defaultdict(list)
    for b in battles:
        pergame[b["file"]].append(b)
    rows_v = collections.defaultdict(lambda: {"games": 0, "turns_nowalls": 0, "atk_nowalls": 0, "turns_walls": 0, "atk_walls": 0, "size_nowalls": [], "size_walls": []})
    for f, bs in pergame.items():
        variant = f.split(os.sep)[-3] if f.count(os.sep) >= 2 else "?"
        tf = f.replace("_combat.csv", "_turns.csv").replace("_combat.tsv", "_turns.tsv")
        try:
            tr = list(csv.DictReader(open(tf), delimiter="\t" if tf.endswith(".tsv") else ","))
            end_turn = int(tr[-1]["turn"])
        except (OSError, IndexError, KeyError):
            continue
        city = [b for b in bs if b["role"] == "defend city"]
        walled = [b["turn"] for b in city if b["walls"] == 1]
        t_walls = min(walled) if walled else end_turn
        r = rows_v[variant]; r["games"] += 1
        r["turns_nowalls"] += t_walls; r["turns_walls"] += end_turn - t_walls
        for b in city:
            if b["turn"] < t_walls:
                r["atk_nowalls"] += 1; r["size_nowalls"].append(len(b["theirs0"]))
            else:
                r["atk_walls"] += 1; r["size_walls"].append(len(b["theirs0"]))
    for v, r in sorted(rows_v.items()):
        def rate(a, t): return f"{100.0 * a / t:5.1f}" if t else "    -"
        def mean(x): return f"{sum(x) / len(x):.1f}" if x else "-"
        print(f"  {v:22s} games {r['games']:2d}  no walls: {rate(r['atk_nowalls'], r['turns_nowalls'])}/100t over {r['turns_nowalls']:5d} turns (enemy stack {mean(r['size_nowalls'])})"
              f"   walls: {rate(r['atk_walls'], r['turns_walls'])}/100t over {r['turns_walls']:5d} turns (enemy stack {mean(r['size_walls'])})")
    capital_falls(battles)   # CLAUDE

    # settlers
    lost, found = [], []
    for d in dirs:
        for f in glob.glob(os.path.join(d, "**", "game_*.log"), recursive=True):
            for line in open(f, errors="replace"):
                m = re.search(r"SETTLER (LOST|FOUNDED) turn=(\d+) at=\((-?\d+),(-?\d+),(-?\d+)\) d_home=(-?\d+) escorts=(\d+) combat_this_turn=(\w+)", line)
                if m:
                    rec = {"turn": int(m.group(2)), "d": int(m.group(6)), "esc": int(m.group(7)), "combat": m.group(8) == "true"}
                    (lost if m.group(1) == "LOST" else found).append(rec)
    print(f"\nsettlers: founded {len(found)}, lost {len(lost)}")
    if lost:
        print(f"  lost: with a battle that turn {sum(1 for r in lost if r['combat']) / len(lost):.2f}; mean d_home {sum(r['d'] for r in lost) / len(lost):.1f}; "
              f"escorts {collections.Counter(r['esc'] for r in lost).most_common()}")
        print(f"  lost by d_home: {sorted(collections.Counter(r['d'] for r in lost).items())}")
    if found:
        print(f"  founded by d_home: {sorted(collections.Counter(r['d'] for r in found).items())}; mean turn {sum(r['turn'] for r in found) / len(found):.0f}")


if __name__ == "__main__":
    main()
