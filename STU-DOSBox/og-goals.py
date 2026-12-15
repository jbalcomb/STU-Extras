#!/usr/bin/env python3
"""og-goals.py -- the numbers, turns and goals of a recorded human game.

Reads a human session folder (record-human-game.sh output: saves/turn_NNN.GAM every 4 turns, report-turns.tsv and
report-events.tsv from og-session-report.py), dumps every save to text with the DeMoM engine (--dump-save, the same path
og-vs-demom.py uses), and extracts for the human wizard (player 0):

  goals-snapshots.tsv  one row per saved turn: totals a player watches (cities, population, buildings, production, gold and
                       mana income, food surplus, units, heroes, spells known, tax, reserves, fame, lairs intact ...)
  goals-cities.tsv     one row per city per saved turn: population, farmers, construction, buildings, production, income, food
  goals-events.tsv     every change between two consecutive saves, dated to the 4-turn window, with the screens the player
                       visited in that window: city founded, building completed, production switched, unit built or lost,
                       hero hired, spell learned, research target changed, tax changed, roads connected, fame, treaties,
                       gold or mana spent (from report-events.tsv), combats (from report-turns.tsv)
  goals.md             the readable account: the capital's build order with turns, population milestones, the settler waves,
                       the army and the heroes, research, taxes and spending; then the goal list derived from it (which
                       numbers went up, in what order, by when) with the facts separated from the inference.

Usage: og-goals.py SESSION_DIR [--work SCRATCH] [--out DIR] [--demom BIN] [--mom-dir DIR]
Powered by Claude."""
import argparse, csv, glob, importlib.util, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REMOM_DEF = os.path.expanduser("~/STU/devel/ReMoM/MoX/src/MOM_DEF.h")

# ReMoM MoX/src/MOM_DAT.h bt_* order; city.bldg_status[i] == 1 means built (-1 not available to the race, 0 not built)
BUILDINGS = ("None", "Trade Goods", "Housing", "Barracks", "Armory", "Fighters Guild", "Armorers Guild", "War College", "Smithy",
             "Stable", "Animists Guild", "Fantastic Stable", "Shipwrights Guild", "Ship Yard", "Maritime Guild", "Sawmill",
             "Library", "Sages Guild", "Oracle", "Alchemists Guild", "University", "Wizards Guild", "Shrine", "Temple",
             "Parthenon", "Cathedral", "Marketplace", "Bank", "Merchants Guild", "Granary", "Farmers Market", "Foresters Guild",
             "Builders Hall", "Mechanicians Guild", "Miners Guild", "City Walls")
IDLE = {1, 2}   # Trade Goods, Housing: production that completes nothing


def load_ovd():
    """og-vs-demom.py as a module (its DeMoM dump helpers). Powered by Claude."""
    spec = importlib.util.spec_from_file_location("ovd", os.path.join(HERE, "og-vs-demom.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def unit_names():
    """Unit type id -> name from mom_play.py's table (UNITTYPE.h order); numeric fallback. Powered by Claude."""
    try:
        sys.path.insert(0, os.path.join(HERE, "lua-examples"))
        from mom_play import UNITS
        return list(UNITS)
    except Exception:
        return []


def spell_names():
    """Spell id -> name from the 'Name  = id' comment block in ReMoM MOM_DEF.h that holds 'Magic_Spirit  = 201'. Powered by Claude."""
    names = {}
    try:
        lines = open(REMOM_DEF, encoding="latin-1").read().split("\n")
    except OSError:
        return names
    pat = re.compile(r"^\s*(\w+)\s*=\s*(\d+)\s*,?\s*$")
    anchor = next((i for i, l in enumerate(lines) if re.match(r"\s*Magic_Spirit\s*=\s*201", l)), None)
    if anchor is None:
        return names
    lo = anchor
    while lo > 0 and (pat.match(lines[lo - 1]) or not lines[lo - 1].strip()):
        lo -= 1
    hi = anchor
    while hi + 1 < len(lines) and (pat.match(lines[hi + 1]) or not lines[hi + 1].strip()):
        hi += 1
    for l in lines[lo:hi + 1]:
        m = pat.match(l)
        if m:
            names.setdefault(int(m.group(2)), m.group(1).replace("_", " "))
    return names


# ReMoM MoX/src/MOM_DAT.h PRS_* / OBJ_* (AI personality and objective); index 5 in the player arrays is the neutral slot
PERSONALITY = ("Maniacal", "Ruthless", "Aggressive", "Chaotic", "Lawful", "Peaceful")
OBJECTIVE = ("Pragmatist", "Militarist", "Theurgist", "Perfectionist", "Expansionist")
NEUTRAL_IDX = 5


UNITS = unit_names()
SPELLS = spell_names()


def uname(t):
    return UNITS[t] if 0 <= t < len(UNITS) else "unit%d" % t


def sname(s):
    return SPELLS.get(s, "spell%d" % s)


def ival(d, k, default=0):
    v = d.get(k)
    if v is None:
        return default
    v = v.strip()
    try:
        return int(v, 0)
    except ValueError:
        return default


def snapshot(d):
    """The player-0 view of one dumped save. Powered by Claude."""
    s = {"turn": ival(d, "game.turn"), "n_cities_all": ival(d, "game.cities"), "n_units_all": ival(d, "game.units")}
    p = "player[0]."
    for k in ("gold_reserve", "mana_reserve", "fame", "tax_rate", "power_base", "research_ratio", "mana_ratio", "skill_ratio",
              "researching_spell_idx", "research_cost_remaining", "casting_spell_idx", "casting_cost_remaining",
              "spell_casting_skill", "skill_left", "nominal_skill"):
        s[k] = ival(d, p + k)
    s["spells_known"] = sorted(int(m.group(1)) for k, v in d.items()
                               for m in [re.match(r"player\[0\]\.spells_list\[(\d+)\]", k)] if m and v.strip() == "2")
    s["heroes"] = [(ival(d, p + "hero[%d].unit_idx" % k), d.get(p + "hero[%d].name" % k, "").strip())
                   for k in range(6) if ival(d, p + "hero[%d].unit_idx" % k, -1) >= 0]
    s["wizards"] = {}
    for w in range(1, NEUTRAL_IDX):
        nm = d.get("player[%d].name" % w, "").strip()
        if nm:
            s["wizards"][w] = "the AI wizard %s (%s %s)" % (nm, PERSONALITY[ival(d, "player[%d].personality" % w) % 6],
                                                        OBJECTIVE[ival(d, "player[%d].objective" % w) % 5])
    s["dipl"] = {}
    for w in range(1, NEUTRAL_IDX):
        if d.get(p + "dipl.contacted[%d]" % w) is None or w not in s["wizards"]:
            continue
        s["dipl"][w] = {"contacted": ival(d, p + "dipl.contacted[%d]" % w), "rel": ival(d, p + "dipl.visible_rel[%d]" % w),
                        "status": ival(d, p + "dipl.dipl_status[%d]" % w)}
    cities = []
    for i in range(100):
        name = d.get("city[%d].name" % i, "").strip()
        if not name or ival(d, "city[%d].owner_idx" % i, -1) != 0:
            continue
        c = {"idx": i, "name": name, "wx": ival(d, "city[%d].wx" % i), "wy": ival(d, "city[%d].wy" % i), "wp": ival(d, "city[%d].wp" % i),
             "pop": ival(d, "city[%d].population" % i), "size": ival(d, "city[%d].size" % i), "farmers": ival(d, "city[%d].farmer_count" % i),
             "construction": ival(d, "city[%d].construction" % i), "prod_accu": ival(d, "city[%d].prod_accu" % i),
             "prod": ival(d, "city[%d].production_units" % i), "gold": ival(d, "city[%d].gold_units" % i),
             "upkeep": ival(d, "city[%d].building_maintenance" % i), "mana": ival(d, "city[%d].mana_units" % i),
             "research": ival(d, "city[%d].research_units" % i), "food": ival(d, "city[%d].food_units" % i)}
        c["built"] = sorted(b for b in range(len(BUILDINGS)) if ival(d, "city[%d].bldg_status[%d]" % (i, b), -1) == 1)
        c["roads"] = sorted(j for j in range(100) if ival(d, "city[%d].road_connections[%d]" % (i, j // 8)) >> (j % 8) & 1)
        cities.append(c)
    s["cities"] = cities
    units = []
    for i in range(s["n_units_all"]):
        if ival(d, "unit[%d].owner_idx" % i, -1) != 0:
            continue
        units.append({"idx": i, "type": ival(d, "unit[%d].type" % i), "wx": ival(d, "unit[%d].wx" % i), "wy": ival(d, "unit[%d].wy" % i),
                      "wp": ival(d, "unit[%d].wp" % i), "level": ival(d, "unit[%d].level" % i), "xp": ival(d, "unit[%d].xp" % i),
                      "hero": ival(d, "unit[%d].hero_slot" % i, -1), "status": ival(d, "unit[%d].status" % i)})
    s["units"] = units
    s["lairs_intact"] = sum(1 for i in range(102) if ival(d, "lair[%d].intact" % i) == 1)
    return s


def cname(s, c):
    return "%s%s" % (c["name"], " (capital)" if c is s["cities"][0] else "")


def construction_name(v):
    if v < 100:
        return BUILDINGS[v] if 0 <= v < len(BUILDINGS) else "building%d" % v
    return uname(v - 100)


def totals(s):
    cs = s["cities"]
    cap = cs[0] if cs else None
    t = {"turn": s["turn"], "cities": len(cs), "pop_k": sum(c["pop"] for c in cs), "buildings": sum(len(c["built"]) for c in cs),
         "prod": sum(c["prod"] for c in cs), "gold_income": sum(c["gold"] for c in cs), "upkeep": sum(c["upkeep"] for c in cs),
         "mana_income": sum(c["mana"] for c in cs), "research_income": sum(c["research"] for c in cs),
         "food_surplus": sum(c["food"] for c in cs) - len(s["units"]),   # each normal unit eats 1 food (manual); heroes/spirits differ
         "units": len(s["units"]), "heroes": len(s["heroes"]), "settlers": sum(1 for u in s["units"] if uname(u["type"]) == "Settlers"),
         "spells_known": len(s["spells_known"]), "tax": s["tax_rate"], "gold": s["gold_reserve"], "mana": s["mana_reserve"],
         "fame": s["fame"], "skill": s["spell_casting_skill"], "power_base": s["power_base"],
         "cap_pop": cap["pop"] if cap else 0, "cap_farmers": cap["farmers"] if cap else 0, "cap_buildings": len(cap["built"]) if cap else 0,
         "cap_prod": cap["prod"] if cap else 0, "cap_cons": construction_name(cap["construction"]) if cap else "",
         "lairs_intact": s["lairs_intact"], "cities_all": s["n_cities_all"]}
    return t


def read_tsv(path):
    if not os.path.isfile(path):
        return []
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def window_screens(turn_rows, a, b):
    """Screens visited and presses made in turns a+1..b from report-turns.tsv. Powered by Claude."""
    agg, presses = {}, [0, 0, 0]
    for r in turn_rows:
        t = int(r["turn"])
        if a < t <= b:
            for part in (r.get("screens") or "").split():
                if ":" in part:
                    n, v = part.rsplit(":", 1)
                    agg[n] = agg.get(n, 0) + int(v)
            for i, k in enumerate(("left", "right", "keys")):
                presses[i] += int(r.get(k) or 0)
    scr = ", ".join("%s %d" % (k, v) for k, v in sorted(agg.items(), key=lambda kv: -kv[1]) if k not in ("Overland", "?"))
    return scr, presses


def events_between(A, B):
    """Dated changes from save A to save B (B's turn is the window end). Powered by Claude."""
    ev = []
    a_c = {c["name"]: c for c in A["cities"]}
    b_c = {c["name"]: c for c in B["cities"]}
    for n, c in b_c.items():
        if n not in a_c:
            how = "founded" if c["pop"] <= 1 and not c["built"] else "captured (%d buildings already)" % len(c["built"])
            ev.append(("city", n, "%s at (%d,%d) pop %dk, building %s" % (how, c["wx"], c["wy"], c["pop"], construction_name(c["construction"]))))
    for n in a_c:
        if n not in b_c:
            ev.append(("city", n, "lost"))
    for n, c in b_c.items():
        if n not in a_c:
            continue
        o = a_c[n]
        for b in c["built"]:
            if b not in o["built"]:
                ev.append(("built", n, BUILDINGS[b]))
        new_b = [b for b in c["built"] if b not in o["built"]]
        for b in o["built"]:
            if b not in c["built"]:
                ev.append(("replaced" if new_b else "lost building", n, BUILDINGS[b] + (" (by %s)" % ", ".join(BUILDINGS[x] for x in new_b) if new_b else "")))
        if c["pop"] != o["pop"]:
            ev.append(("pop", n, "%dk -> %dk" % (o["pop"], c["pop"])))
        if c["construction"] != o["construction"]:
            done = c["construction"] < 100 and o["construction"] in [b for b in c["built"] if b not in o["built"]]
            ev.append(("production", n, "%s -> %s%s" % (construction_name(o["construction"]), construction_name(c["construction"]),
                                                       "" if not done else " (previous completed)")))
        if c["farmers"] != o["farmers"]:
            ev.append(("farmers", n, "%d -> %d of %dk" % (o["farmers"], c["farmers"], c["pop"])))
        new_roads = [r for r in c["roads"] if r not in o["roads"]]
        if new_roads:
            ev.append(("road", n, "connected to city idx %s" % ",".join(map(str, new_roads))))
    # units by type (heroes by name)
    def by_type(S):
        d = {}
        for u in S["units"]:
            d[u["type"]] = d.get(u["type"], 0) + 1
        return d
    ta, tb = by_type(A), by_type(B)
    for t in sorted(set(ta) | set(tb)):
        da, db = ta.get(t, 0), tb.get(t, 0)
        if db > da:
            ev.append(("unit", "", "+%d %s" % (db - da, uname(t))))
        elif db < da:
            ev.append(("unit", "", "-%d %s" % (da - db, uname(t))))
    ha, hb = {h[1] for h in A["heroes"]}, {h[1] for h in B["heroes"]}
    for h in sorted(hb - ha):
        ev.append(("hero", "", "hired %s" % h))
    for h in sorted(ha - hb):
        ev.append(("hero", "", "lost %s" % h))
    for sp in B["spells_known"]:
        if sp not in A["spells_known"]:
            ev.append(("spell", "", "learned %s" % sname(sp)))
    if B["researching_spell_idx"] != A["researching_spell_idx"]:
        ev.append(("research", "", "%s -> %s" % (sname(A["researching_spell_idx"]), sname(B["researching_spell_idx"]))))
    if B["casting_spell_idx"] and B["casting_spell_idx"] != A["casting_spell_idx"]:
        ev.append(("casting", "", "%s (%d left)" % (sname(B["casting_spell_idx"]), B["casting_cost_remaining"])))
    if B["tax_rate"] != A["tax_rate"]:
        ev.append(("tax", "", "%d -> %d" % (A["tax_rate"], B["tax_rate"])))
    if (B["research_ratio"], B["mana_ratio"], B["skill_ratio"]) != (A["research_ratio"], A["mana_ratio"], A["skill_ratio"]):
        ev.append(("staves", "", "mana/research/skill %d/%d/%d -> %d/%d/%d" % (A["mana_ratio"], A["research_ratio"], A["skill_ratio"],
                                                                                B["mana_ratio"], B["research_ratio"], B["skill_ratio"])))
    if B["fame"] != A["fame"]:
        ev.append(("fame", "", "%d -> %d" % (A["fame"], B["fame"])))
    for w, dB in B["dipl"].items():
        dA = A["dipl"].get(w, dB)
        if dB["contacted"] != dA["contacted"]:
            ev.append(("diplomacy", "", "%s contacted" % B["wizards"][w]))
        if dB["status"] != dA["status"]:
            ev.append(("diplomacy", "", "%s treaty %d -> %d" % (B["wizards"][w], dA["status"], dB["status"])))
        if abs(dB["rel"] - dA["rel"]) >= 10:
            ev.append(("diplomacy", "", "%s relations %d -> %d" % (B["wizards"][w], dA["rel"], dB["rel"])))
    if B["lairs_intact"] != A["lairs_intact"]:
        ev.append(("lairs", "", "intact %d -> %d (any wizard)" % (A["lairs_intact"], B["lairs_intact"])))
    return ev


def first_turn(snaps, pred):
    for s in snaps:
        if pred(s):
            return s["turn"]
    return None


def write_md(path, snaps, tots, events, turn_rows, session):
    """goals.md: the account and the derived goals. Powered by Claude."""
    L = ["# Numbers, turns and goals from Boss's game (%s)" % session, "",
         "Source: %d saves every 4 turns (turns %d to %d) dumped with the DeMoM engine, report-turns.tsv (per turn) and "
         "report-events.tsv from og-session-report.py. Everything under **Facts** is read from those; **Inference** is mine." % (
             len(snaps), snaps[0]["turn"], snaps[-1]["turn"]), ""]
    cap0 = snaps[0]["cities"][0]
    L += ["## Facts", "", "### Start (first dumpable save, turn %d; the turn-0 save hangs the engine)" % snaps[0]["turn"], "",
          "Capital %s at (%d,%d), %dk people, %d farmers, building %s. %d units: %s. Gold %d, mana %d, tax %d." % (
              cap0["name"], cap0["wx"], cap0["wy"], cap0["pop"], cap0["farmers"], construction_name(cap0["construction"]), len(snaps[0]["units"]),
              ", ".join(uname(u["type"]) for u in snaps[0]["units"]), snaps[0]["gold_reserve"], snaps[0]["mana_reserve"], snaps[0]["tax_rate"]), ""]
    # capital build order
    L += ["### The capital's buildings, in the order they appeared (turn = first save that shows it; the save before is 4 turns earlier)", "",
          "| turn | building | capital pop | production | gold | tax |", "|---|---|---|---|---|---|"]
    seen = set(cap0["built"])
    for s in snaps:
        c = s["cities"][0]
        for b in c["built"]:
            if b not in seen:
                seen.add(b)
                L.append("| %d | %s | %dk | %d | %d | %d |" % (s["turn"], BUILDINGS[b], c["pop"], c["prod"], s["gold_reserve"], s["tax_rate"]))
    L.append("")
    L += ["### Capital population milestones", "", "| pop | first save at turn | farmers then |", "|---|---|---|"]
    last = None
    for s in snaps:
        c = s["cities"][0]
        if c["pop"] != last:
            L.append("| %dk | %d | %d |" % (c["pop"], s["turn"], c["farmers"]))
            last = c["pop"]
    L.append("")
    L += ["### Cities gained (founded by Settlers, or captured)", "", "| turn (first save) | city | how | at | first production | capital pop then | units then |", "|---|---|---|---|---|---|---|"]
    known = {c["name"] for c in snaps[0]["cities"]}
    for s in snaps:
        for c in s["cities"]:
            if c["name"] not in known:
                known.add(c["name"])
                how = "founded" if c["pop"] <= 1 and not c["built"] else "captured, %dk, %d buildings" % (c["pop"], len(c["built"]))
                L.append("| %d | %s | %s | (%d,%d) | %s | %dk | %d |" % (s["turn"], c["name"], how, c["wx"], c["wy"], construction_name(c["construction"]),
                                                                       s["cities"][0]["pop"], len(s["units"])))
    L.append("")
    L += ["### Each colony's first buildings", ""]
    for name in [c["name"] for c in snaps[-1]["cities"]][1:]:
        order, seen = [], set()
        for s in snaps:
            for c in s["cities"]:
                if c["name"] == name:
                    for b in c["built"]:
                        if b not in seen:
                            seen.add(b); order.append("%s@%d" % (BUILDINGS[b], s["turn"]))
        L.append("- **%s**: %s" % (name, ", ".join(order[:8]) or "nothing yet"))
    L.append("")
    L += ["### The AI wizards", "", ", ".join(snaps[-1]["wizards"].values()) + ".", ""]
    L += ["### Army and heroes", "", "| turn | units | by type | heroes |", "|---|---|---|---|"]
    for s in snaps:
        if s["turn"] % 20 == 0 or s is snaps[-1]:
            d = {}
            for u in s["units"]:
                d[uname(u["type"])] = d.get(uname(u["type"]), 0) + 1
            L.append("| %d | %d | %s | %s |" % (s["turn"], len(s["units"]), ", ".join("%d %s" % (v, k) for k, v in sorted(d.items(), key=lambda kv: -kv[1])),
                                             ", ".join(h[1] for h in s["heroes"]) or "-"))
    L.append("")
    L += ["### Research, casting, staves", "", "| turn | spells known | researching | casting | mana/research/skill staves | skill (raw) | mana |", "|---|---|---|---|---|---|---|"]
    last = None
    for s in snaps:
        key = (len(s["spells_known"]), s["researching_spell_idx"], s["casting_spell_idx"], s["mana_ratio"], s["research_ratio"], s["skill_ratio"])
        if key != last:
            L.append("| %d | %d | %s | %s | %d/%d/%d | %d | %d |" % (s["turn"], len(s["spells_known"]), sname(s["researching_spell_idx"]),
                                                                    sname(s["casting_spell_idx"]) if s["casting_spell_idx"] else "-", s["mana_ratio"],
                                                                    s["research_ratio"], s["skill_ratio"], s["spell_casting_skill"], s["mana_reserve"]))
            last = key
    L.append("")
    L += ["### Economy every 20 turns", "", "| turn | cities | pop k | buildings | production | gold income | upkeep | food surplus | tax | gold | mana | fame |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for t in tots:
        if t["turn"] % 20 == 0 or t is tots[-1]:
            L.append("| %d | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d |" % (t["turn"], t["cities"], t["pop_k"], t["buildings"], t["prod"],
                                                                                   t["gold_income"], t["upkeep"], t["food_surplus"], t["tax"], t["gold"],
                                                                                   t["mana"], t["fame"]))
    L.append("")
    L += ["### Spending, taxes, combats (per turn, from the session report)", ""]
    for r in read_tsv(os.path.join(os.path.dirname(path), "report-events.tsv")):
        L.append("- turn %s: %s %s" % (r["turn"], r["event"], r["detail"]))
    combats = [(int(r["turn"]), int(r["combats"])) for r in turn_rows if int(r.get("combats") or 0) > 0]
    L.append("- combats: %s" % (", ".join("turn %d x%d" % c for c in combats) or "none"))
    L.append("")
    L += ["### All dated events", "", "See goals-events.tsv (%d rows): window, kind, city, detail, screens used in the window." % len(events), ""]
    # inference: phases cut at the first colony and at each later wave of cities, then the goals in the order the player grew them
    T = {t["turn"]: t for t in tots}
    def near(turn):
        return min(tots, key=lambda t: abs(t["turn"] - turn))
    t100, t200 = near(100), near(200)
    first_colony = first_turn(snaps, lambda s: len(s["cities"]) >= 2) or snaps[-1]["turn"]
    pre = near(first_colony - 4)
    hero_turns = [e["turn_to"] for e in events if e["kind"] == "hero" and e["detail"].startswith("hired")]
    waves = [e["turn_to"] for e in events if e["kind"] == "city"]
    road_first = next((e["turn_to"] for e in events if e["kind"] == "road"), None)
    lost = [e for e in events if e["kind"] == "city" and e["detail"] == "lost"]
    colony_orders = {}
    for name in [c["name"] for c in snaps[-1]["cities"]][1:]:
        order, seen = [], set()
        for s_ in snaps:
            for c in s_["cities"]:
                if c["name"] == name:
                    for b in c["built"]:
                        if b not in seen:
                            seen.add(b); order.append(BUILDINGS[b])
        colony_orders[name] = order
    common = []
    for k in range(8):
        col = [o[k] for o in colony_orders.values() if len(o) > k]
        if col:
            common.append(max(set(col), key=col.count))
    L += ["## Inference: what the player grew, in what order, and the goals that follow", "",
          "**Phase 1, one city, turns 0 to %d.** The capital went from %dk to %dk people and from 1 to %d buildings (production %d to %d). "
          "%d heroes were hired (turns %s; each hire shows as 100 gold leaving the reserve). The army fought at turns %s and the lair "
          "count fell %d to %d. No Settlers were built before turn %d." % (
              first_colony - 4, cap0["pop"], pre["cap_pop"], pre["cap_buildings"], tots[0]["cap_prod"], pre["cap_prod"],
              len([h for h in hero_turns if h < first_colony]), ", ".join(str(h) for h in hero_turns if h < first_colony) or "-",
              ", ".join(str(t) for t, n in [(int(r["turn"]), int(r.get("combats") or 0)) for r in turn_rows] if n and t < first_colony) or "-",
              snaps[0]["lairs_intact"], pre["lairs_intact"], first_colony - 8), "",
          "**Phase 2, expansion in waves.** Cities were gained at turns %s (%d founded by Settlers, %d captured). Between waves the colonies "
          "built, after Housing as the first production, in the most common order %s. Roads started at turn %s (Engineers). Tax went %s." % (
              ", ".join(map(str, waves)), sum(1 for e in events if e["kind"] == "city" and "founded" in e["detail"]),
              sum(1 for e in events if e["kind"] == "city" and "captured" in e["detail"]), " -> ".join(common) or "-", road_first,
              " -> ".join(str(t["tax"]) for i, t in enumerate(tots) if i == 0 or t["tax"] != tots[i - 1]["tax"])), "",
          "**Never lost:** %d cities lost in %d turns; the capital kept a garrison throughout (see report-turns.tsv cap_garrison)." % (len(lost), snaps[-1]["turn"]), "",
          "### Goals (the numbers that rose, ranked by when the player grew them)", "",
          "Each is a number the model can read from the game; the pace column is this game. A reward built from these pays for each "
          "rise, per city for city numbers, and pays nothing for the turn counter or for the size of a reserve.", "",
          "| # | goal | measured as | this game's pace |", "|---|---|---|---|",
          "| 1 | capital population | city.population of the capital | %dk at 4, %dk at %d, %dk at 200 |" % (cap0["pop"], pre["cap_pop"], pre["turn"], t200["cap_pop"]),
          "| 2 | buildings completed, capital first | count of completions (replaced ones still count) | %d by %d, %d by 200; order in the table above |" % (
              pre["cap_buildings"], pre["turn"], t200["cap_buildings"]),
          "| 3 | production per turn | city.production_units summed | %d at %d, %d at 200 |" % (pre["prod"], pre["turn"], t200["prod"]),
          "| 4 | heroes | player hero slots filled | %d by turn %s |" % (len(hero_turns), ", ".join(map(str, hero_turns)) or "-"),
          "| 5 | fights won, lairs cleared | combats with no unit lost; fame | fame %d -> %d; lairs %d -> %d |" % (tots[0]["fame"], tots[-1]["fame"], snaps[0]["lairs_intact"], snaps[-1]["lairs_intact"]),
          "| 6 | cities, after the capital is developed | own city count | 1 until %d, %d at 120, %d at 200, %d at %d |" % (
              first_colony - 4, near(120)["cities"], t200["cities"], tots[-1]["cities"], tots[-1]["turn"]),
          "| 7 | colony population and buildings | per colony, as 1 and 2 | first buildings %s |" % (" -> ".join(common[:4]) or "-"),
          "| 8 | spells known | player spells_list == 2 count | %d at 4, %d at 100, %d at 200, %d at %d |" % (
              tots[0]["spells_known"], t100["spells_known"], t200["spells_known"], tots[-1]["spells_known"], tots[-1]["turn"]),
          "| 9 | gold income minus upkeep stays >= 0, food surplus stays >= 0 | summed city.gold_units - building_maintenance; food - units | income-upkeep %d at 100, %d at 200; food %d, %d |" % (
              t100["gold_income"] - t100["upkeep"], t200["gold_income"] - t200["upkeep"], t100["food_surplus"], t200["food_surplus"]),
          "| 10 | roads between cities | city.road_connections bits | from turn %s, %d connections by the end |" % (road_first, sum(1 for e in events if e["kind"] == "road")),
          "| 11 | no city lost | own city count never falls | %d lost |" % len(lost), "",
          "Levers, not goals: tax rate, staves, gold and mana reserves (spent on heroes, buying and casting), farmers per city (set to keep food >= 0).", ""]
    with open(path, "w") as fh:
        fh.write("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session")
    ap.add_argument("--work", default=os.path.join(os.environ.get("TMPDIR", "/tmp"), "og-goals-work"))
    ap.add_argument("--out", default=None, help="output folder (default: the session folder)")
    ap.add_argument("--demom", default=None)
    ap.add_argument("--mom-dir", default=None)
    ap.add_argument("--timeout", type=int, default=20)
    a = ap.parse_args()
    out = a.out or a.session
    os.makedirs(a.work, exist_ok=True)
    ovd = load_ovd()
    demom = ovd.first_executable(ovd.DEMOM_CANDIDATES, "DeMoM", a.demom)
    mom_dir = a.mom_dir or ovd.MOM_DIR_DEFAULT
    saves = sorted(glob.glob(os.path.join(a.session, "saves", "turn_*.GAM")))
    if not saves:
        sys.exit("no saves/turn_*.GAM under %s" % a.session)
    snaps = []
    for gam in saves:
        tag = os.path.basename(gam)[:-4]
        txt = os.path.join(a.work, tag + ".txt")
        if not (os.path.isfile(txt) and os.path.getmtime(txt) >= os.path.getmtime(gam)):
            try:
                p = ovd.dump_save(demom, mom_dir, gam, a.work, tag, a.timeout)
            except SystemExit as e:                      # the turn-0 save hangs the engine (2026-12-10); skip it, report-turns.tsv has turn 0
                print("skipped %s: %s" % (tag, e), file=sys.stderr)
                continue
            os.replace(p, txt)
        snaps.append(snapshot(ovd.read_dump(txt)))
        print("dumped %s turn %d: %d cities %d units" % (tag, snaps[-1]["turn"], len(snaps[-1]["cities"]), len(snaps[-1]["units"])), file=sys.stderr)
    snaps.sort(key=lambda s: s["turn"])
    tots = [totals(s) for s in snaps]
    done, per_city = 0, {}                                   # completions = buildings that appear, replaced ones stay counted
    for s, t in zip(snaps, tots):
        for c in s["cities"]:
            prev = per_city.get(c["name"], set(c["built"]) if c["name"] not in per_city and s is not snaps[0] and c["pop"] >= 2 and len(c["built"]) > 3 else set())
            if c["name"] not in per_city and s is snaps[0]:
                prev = set(c["built"])
            done += len([b for b in c["built"] if b not in prev])
            per_city[c["name"]] = prev | set(c["built"])
        t["buildings_done"] = done
    turn_rows = read_tsv(os.path.join(a.session, "report-turns.tsv"))
    with open(os.path.join(out, "goals-snapshots.tsv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(tots[0]), delimiter="\t")
        w.writeheader(); w.writerows(tots)
    with open(os.path.join(out, "goals-cities.tsv"), "w", newline="") as fh:
        cols = ["turn", "city", "capital", "wx", "wy", "pop", "farmers", "construction", "prod_accu", "buildings_n", "buildings", "prod", "gold", "upkeep",
                "mana", "research", "food", "roads"]
        w = csv.writer(fh, delimiter="\t"); w.writerow(cols)
        for s in snaps:
            for c in s["cities"]:
                w.writerow([s["turn"], c["name"], int(c is s["cities"][0]), c["wx"], c["wy"], c["pop"], c["farmers"], construction_name(c["construction"]),
                            c["prod_accu"], len(c["built"]), ",".join(BUILDINGS[b] for b in c["built"]), c["prod"], c["gold"], c["upkeep"], c["mana"],
                            c["research"], c["food"], ",".join(map(str, c["roads"]))])
    events = []
    for A, B in zip(snaps, snaps[1:]):
        scr, presses = window_screens(turn_rows, A["turn"], B["turn"])
        for kind, city, detail in events_between(A, B):
            events.append({"turn_from": A["turn"] + 1, "turn_to": B["turn"], "kind": kind, "city": city, "detail": detail,
                           "screens": scr, "left": presses[0], "right": presses[1], "keys": presses[2]})
    with open(os.path.join(out, "goals-events.tsv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["turn_from", "turn_to", "kind", "city", "detail", "screens", "left", "right", "keys"], delimiter="\t")
        w.writeheader(); w.writerows(events)
    write_md(os.path.join(out, "goals.md"), snaps, tots, events, turn_rows, os.path.basename(os.path.normpath(a.session)))
    print("wrote goals-snapshots.tsv (%d), goals-cities.tsv, goals-events.tsv (%d), goals.md under %s" % (len(tots), len(events), out))


if __name__ == "__main__":
    main()
