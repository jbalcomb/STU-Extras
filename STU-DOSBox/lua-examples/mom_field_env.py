#!/usr/bin/env python3
"""mom_field_env.py -- the Master of Magic Gym environment over the OG FIELD TABLE (RL milestone 1, 2026-12-08).

Pairs with mom-gym-env.lua v2. Each observation line carries the decision variables a player sees (mom_gym
MOM_OBS_KEYS_EXT + defeated), the screen id, and the visible field table of the tick (nvis=K fields=x1,y1,x2,y2,
type,hotkey;...). The action space is "press visible field k" (Boss: the catalogue of inputs, clicks over keys),
plus noop; `action_mask()` marks the fields that exist this tick and are not the Game-menu button (random presses
there quit the game). Reward = new human cities + 0.01 * capital population growth + 0.001 per turn advanced,
-10 on defeat; done = the human's defeated flag. That is MOM_REWARD=turns. The default since 2026-12-10 is MOM_REWARD=goals:
the goal reward built from Boss's recorded game (GOAL_W: population, buildings, production per city; heroes, fame, cities,
spells, roads; food penalty, city lost, defeat; nothing for the turn counter).

Smoke (DOSBox started by run-og-games.sh with OG_LUA=mom-gym-env.lua):
    python3 mom_field_env.py --episodes 2 --steps 600
Powered by Claude."""
import argparse, os, random, time

from dosbox_gym import DosBoxEnv, DEFAULT_SCREENS, _num, spaces, np, _SCREEN_LABEL, SCREEN_IDS
from mom_gym import MOM_OBS_KEYS_EXT

MAXF = 64
FIELD_TYPES = (0, 4, 5, 6, 7, 8, 10, 11, 12)                    # field types seen in the catalogue
PAY_FEATS = 6                                                   # payload: building / unit / settler unit / slot settler / slot unit + id/300
FIELD_FEATS = 6 + len(FIELD_TYPES) + PAY_FEATS                  # cx, cy, w, h, hotkey, present + type one-hot + payload
MOM_OBS_KEYS_FIELD = MOM_OBS_KEYS_EXT + ("defeated", "sel_type", "sel_moves")
SETTLER_TYPES = {44, 53, 62, 73, 82, 87, 93, 100, 111, 118, 125, 132, 145, 151}   # og-autopilot.lua SETTLER_TYPES (unit type ids)
EXTRA_SCALARS = 2                                               # sel_settler flag (derived from sel_type), site_vis/300 (/* CLAUDE 2026-12-14 */ Boss's goal two)
SITE_VIS_INDEX = None                                           # index of site_vis in the observation vector, set by MomFieldEnv (for padding older clones)


def payload_features(pay):
    """Field payload (0 none; 1..35 building; 100+unit type; 1000+unit type for a stack slot) -> PAY_FEATS floats. Powered by Claude."""
    out = [0.0] * PAY_FEATS
    if pay <= 0:
        return out
    if pay < 100:
        out[0] = 1.0; out[5] = pay / 300.0
    elif pay < 1000:
        out[2 if (pay - 100) in SETTLER_TYPES else 1] = 1.0; out[5] = pay / 300.0
    else:
        out[3 if (pay - 1000) in SETTLER_TYPES else 4] = 1.0; out[5] = (pay - 1000) / 300.0
    return out


def extra_scalars(fields):
    """Derived scalars shared by the env and the dataset builder: sel_settler, site_vis/300. Powered by Claude."""
    sv = _num(fields.get("site_vis", 0))
    return [1.0 if int(_num(fields.get("sel_type", -1))) in SETTLER_TYPES else 0.0, min(2.0, max(0.0, sv / 300.0))]
GAME_MENU_HK = 71                                               # 'G': the top-bar Game button (quit lives in its menu)
MOVE_KEYS = ("kp7", "kp8", "kp9", "kp4", "kp6", "kp1", "kp2", "kp3",   # 8-way unit moves (Boss plays with the keypad)
             "right", "down", "left", "up")                             # the turtle's 4-way arrows (og-autopilot MOVE_KEYS)
DISMISS = "click:0.875,0.325"                                   # the autopilot's press at (280,65) when no field is registered
MAP_RECT = (0, 20, 239, 199)                                    # the overland map grid field; pressed by CELL, not as a field
MAP_COLS, MAP_ROWS, CELL_FEATS = 12, 10, 6                      # cells=: explored, own city, other city, own units, other units, selected
CELL_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz+/"
CELL_ACTIONS = tuple("mcell:%d,%d" % (c, r) for r in range(MAP_ROWS) for c in range(MAP_COLS))
RCELL_ACTIONS = tuple("rmcell:%d,%d" % (c, r) for r in range(MAP_ROWS) for c in range(MAP_COLS))
KEY_ACTIONS = ("key:esc", "key:enter") + tuple("key:" + k for k in MOVE_KEYS) + (DISMISS,)
OVERLAND_ID = 5
COMBAT_ID = 204                                                 # the tracker's Combat screen: on auto, ANY press cancels auto (og-autopilot.lua)
PRESS_CAP = 20                                                  # /* CLAUDE 2026-12-09 */ presses of one field per turn before it is masked (bc_field_claude flipped Spellbook pages 356 times)
TOPBAR_CAP = 3                                                  # /* CLAUDE 2026-12-09 */ presses of one top-bar button per turn (the clone re-opened the Spellbook after every unstick Esc)
CELL_CAP = 5                                                    # /* CLAUDE 2026-12-09 */ presses of one map cell per turn
AUTO_HOLD = 150                                                 # observations of the auto-battle state during which the cancelling press is masked


# /* CLAUDE 2026-12-11 */ Macro production actions (Boss, 2026-12-11: "Go ahead" on one decision = one product). The
# model picks the product; the env presses Cities -> capital row -> Change -> the row -> popup OK -> City OK (-> garrison Patrol
# restored), as mom_play.py cityprod does. One macro = one decision (the policy never sees the ~15 ticks inside). Exploration over
# the products is one sample instead of a three-press sequence inside a screen the clone loops on (reward-design-notes.md).
BUILDING_NAMES = ("", "Trade Goods", "Housing", "Barracks", "Armory", "Fighters Guild", "Armorers Guild", "War College", "Smithy",
                  "Stable", "Animists Guild", "Fantastic Stable", "Shipwrights Guild", "Ship Yard", "Maritime Guild", "Sawmill",
                  "Library", "Sages Guild", "Oracle", "Alchemists Guild", "University", "Wizards Guild", "Shrine", "Temple",
                  "Parthenon", "Cathedral", "Marketplace", "Bank", "Merchants Guild", "Granary", "Farmers Market", "Foresters Guild",
                  "Builders Hall", "Mechanicians Guild", "Miners Guild", "City Walls")     # bt_* order (ReMoM MOM_DEF.h) = construction id = bldg_status index
MACRO_PRODUCTS = tuple(("prod:%d" % b, BUILDING_NAMES[b], b) for b in range(2, 36)) + (     # Housing + the 33 buildings (no Trade Goods)
    ("prod:uSettlers", "Settlers", "Settlers"), ("prod:uSpearmen", "Spearmen", "Spearmen"), ("prod:uSwordsmen", "Swordsmen", "Swordsmen"))
MACRO_ACTIONS = tuple(t[0] for t in MACRO_PRODUCTS)
MACRO_LOOKUP = {t[0]: t for t in MACRO_PRODUCTS}
SETTLE_ACTIONS = ("settle",)                                    # /* CLAUDE 2026-12-11 */ one decision: walk the selected Settlers to the game's
                                                                # surveyed site (site= token, Boss's doctrine) or press Build when standing on it
MACRO_CAP = 2                                                   # macro decisions per turn


def parse_site(s):
    """site= token -> (vx, vy, wx, wy, dist, score, active_flags, settler_flags) or None. Powered by Claude."""
    try:
        vx, vy, wx, wy, d, sc, act, st = s.split(",")
        return int(vx), int(vy), int(wx), int(wy), int(d), float(sc), act, st
    except (ValueError, AttributeError):
        return None


def macro_matches(matcher, payload):
    """Does a Production row payload (building id, or 100 + unit type) name the macro's product? Powered by Claude."""
    if isinstance(matcher, int):
        return payload == matcher
    if not (100 <= payload < 1000):
        return False
    if matcher == "Settlers":
        return (payload - 100) in SETTLER_TYPES
    from mom_play import pay_name                                   # at call time (mom_play imports this module)
    return pay_name(payload) == matcher
MACRO_MAX_TICKS = 60                                            # game ticks one macro may consume


def build_actions(max_fields=MAXF, macros=False, settle=False):
    """The discrete action list: noop, field:1..N (left press), rfield:1..N (right press), keys. Shared with the
    dataset builder so teacher labels and policy outputs index the same list. macros=True appends MACRO_ACTIONS
    (/* CLAUDE 2026-12-11 */; the clones are trained without them). Powered by Claude."""
    base = (("noop",) + tuple("field:%d" % k for k in range(1, max_fields + 1))
            + tuple("rfield:%d" % k for k in range(1, max_fields + 1)) + KEY_ACTIONS + CELL_ACTIONS + RCELL_ACTIONS)
    if macros: base = base + MACRO_ACTIONS
    if settle: base = base + SETTLE_ACTIONS                      # /* CLAUDE 2026-12-11 */
    return base


def cell_features(cells):
    """cells= string (one char per map cell, bits) -> MAP_COLS*MAP_ROWS x CELL_FEATS floats. Powered by Claude."""
    feats = [0.0] * (MAP_COLS * MAP_ROWS * CELL_FEATS)
    for i, ch in enumerate(cells[:MAP_COLS * MAP_ROWS]):
        v = CELL_CHARS.find(ch)
        if v < 0:
            continue
        o = i * CELL_FEATS
        for b in range(CELL_FEATS):
            if v & (1 << b):
                feats[o + b] = 1.0
    return feats


HIST_N, HIST_FEATS = 8, 8                                       # last 8 non-noop actions: type one-hot(6) + pressed cx, cy
HIST_DIM = HIST_N * HIST_FEATS + 4                              # + since the turn changed, since the screen changed, repeat count, idle ticks
IDLE_GUARD = 10                                                 # observations unchanged in a row -> waiting is masked out (the autopilot's watchdog)
UNSTICK_AT = 100                                                # decisions without a turn change -> the env cycles Enter / Esc / dismiss every 10 (counted: info["unstick"])
TURN_REWARD, STEP_COST = 0.05, 0.001                            # +0.05 per turn advanced, -0.001 per decision
STUCK_LIMIT = int(os.environ.get("MOM_STUCK_LIMIT", "400"))     # decisions without a turn change -> the episode is truncated (reset)
                                                                # /* CLAUDE 2026-12-11 evening */ MOM_STUCK_LIMIT: a save-start episode (6 units
                                                                # awaiting orders at Boss's turn 96) needs more than 400 at temp 1.3; ppo17 uses 1200


def action_kind(a, actions, fields, max_fields=MAXF):
    """(type index 0..5, cx, cy in [0,1]) of action index a: noop, field, rfield, key, cell, rcell. Powered by Claude."""
    name = actions[a]
    if name == "noop":
        return 0, 0.0, 0.0
    if name.startswith("field:") or name.startswith("rfield:"):
        k = int(name.split(":")[1]) - 1
        f = fields[k] if 0 <= k < len(fields) else None
        cx, cy = ((f[0] + f[2]) / 2.0 / 320.0, (f[1] + f[3]) / 2.0 / 200.0) if f else (0.0, 0.0)
        return (1 if name.startswith("field:") else 2), cx, cy
    if name.startswith("mcell:") or name.startswith("rmcell:"):
        c, r = (int(v) for v in name.split(":")[1].split(","))
        return (4 if name.startswith("mcell:") else 5), (c * 20 + 10) / 320.0, (20 + r * 18 + 9) / 200.0
    return 3, 0.0, 0.0


class History(object):
    """Rolling action history for the observation (same code for the env and the dataset builder). Powered by Claude."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.items = []; self.since_turn = 0; self.since_screen = 0; self.repeat = 0; self.idle = 0
        self.last_turn = None; self.last_screen = None; self.last_action = None

    def observe(self, turn, screen):
        """Call once per observation BEFORE the policy acts: turn/screen change counters. Powered by Claude."""
        if self.last_turn is not None and turn != self.last_turn: self.since_turn = 0
        if self.last_screen is not None and screen != self.last_screen: self.since_screen = 0
        self.last_turn, self.last_screen = turn, screen
        self.idle += 1                                            # observations since the last non-noop action (a noop step is one tick)

    def push(self, a, actions, fields):
        """Call once per decision AFTER the policy acts. Powered by Claude."""
        kind, cx, cy = action_kind(a, actions, fields)
        if kind == 0:
            return
        self.idle = 0
        self.repeat = self.repeat + 1 if a == self.last_action else 1
        self.last_action = a
        self.since_turn += 1; self.since_screen += 1
        self.items.append((kind, cx, cy))
        if len(self.items) > HIST_N: self.items.pop(0)

    def features(self):
        out = [0.0] * HIST_DIM
        for i, (kind, cx, cy) in enumerate(reversed(self.items)):      # slot 0 = most recent
            o = i * HIST_FEATS
            out[o + kind] = 1.0; out[o + 6] = cx; out[o + 7] = cy
        out[HIST_N * HIST_FEATS] = min(self.since_turn, 200) / 100.0
        out[HIST_N * HIST_FEATS + 1] = min(self.since_screen, 200) / 100.0
        out[HIST_N * HIST_FEATS + 2] = min(self.repeat, 20) / 10.0
        out[HIST_N * HIST_FEATS + 3] = min(self.idle, 100) / 50.0
        return out


def is_map_field(f):
    return tuple(f[:4]) == MAP_RECT and f[4] == 12


def cell_of_point(x, y):
    """Screen point inside the map rect -> cell index, else None. Powered by Claude."""
    if not (MAP_RECT[0] <= x <= MAP_RECT[2] and MAP_RECT[1] <= y <= MAP_RECT[3]):
        return None
    c, r = (x - MAP_RECT[0]) // 20, (y - MAP_RECT[1]) // 18
    return r * MAP_COLS + c if (0 <= c < MAP_COLS and 0 <= r < MAP_ROWS) else None


def field_features(fields, max_fields=MAXF):
    """Visible fields (6-int tuples, table order) -> flat feature list of max_fields x FIELD_FEATS. Powered by Claude."""
    feats = [0.0] * (max_fields * FIELD_FEATS)
    for i, f in enumerate(fields[:max_fields]):
        x1, y1, x2, y2, t, hk = f[:6]
        pay = f[6] if len(f) > 6 else 0
        o = i * FIELD_FEATS
        feats[o:o + 6] = [(x1 + x2) / 2.0 / 320.0, (y1 + y2) / 2.0 / 200.0, (x2 - x1 + 1) / 320.0, (y2 - y1 + 1) / 200.0, hk / 256.0, 1.0]
        if t in FIELD_TYPES:
            feats[o + 6 + FIELD_TYPES.index(t)] = 1.0
        feats[o + 6 + len(FIELD_TYPES):o + FIELD_FEATS] = payload_features(pay)
    return feats


def action_mask_for(fields, hidden, screen_id, stack_n, max_fields=MAXF):
    """Valid actions for a tick (same rule for the env and the dataset). Powered by Claude."""
    n = 1 + 2 * max_fields + len(KEY_ACTIONS) + 2 * MAP_COLS * MAP_ROWS
    m = np.zeros(n, dtype=bool)
    m[0] = True
    map_up = False
    for i, f in enumerate(fields[:max_fields]):
        if is_map_field(f):
            map_up = True                                       # the overland map: cell actions instead of the field's centre
            continue
        if not field_hazard(f):
            m[1 + i] = True
            m[1 + max_fields + i] = (f[4] == 12)              # right press only on other grids (minimap, battlefield)
    base = 1 + 2 * max_fields
    cb = base + len(KEY_ACTIONS)
    if map_up:
        m[cb:cb + 2 * MAP_COLS * MAP_ROWS] = True
    m[base + 0] = (27 in hidden) or (len(fields) == 0)      # Esc: hidden Esc-only modal, or nothing clickable (escape hatch)
    m[base + 1] = True                                       # Enter: text prompts, and the teacher's idle fallback on the Overland
    prompt = any(f[4] == 4 for f in fields)                  # a text prompt takes keys as text: no unit moves then
    moves = (screen_id == OVERLAND_ID) and stack_n > 0 and not prompt
    for j in range(len(MOVE_KEYS)):
        m[base + 2 + j] = bool(moves)
    m[base + 2 + len(MOVE_KEYS)] = (len(fields) == 0)       # dismiss press at (280,65): only when nothing is registered
    return m


def parse_fields(s):
    """'x1,y1,x2,y2,t,hk[,payload];...' -> list of 7-int tuples (payload 0 when absent). Powered by Claude."""
    out = []
    for tok in s.split(";"):
        p = tok.split(",")
        if len(p) in (6, 7):
            try:
                v = tuple(int(x) for x in p)
                out.append(v if len(v) == 7 else v + (0,))
            except ValueError:
                pass
    return out


def canonical_order(fields):
    """Visible fields in a LAYOUT-INVARIANT order: by type, then y1, then x1 (the game registers them in screen-build
    order, so a button's index shifted with the garrison size and the clone pressed Change for OK). Returns the sorted
    list and, per sorted slot, the index in the game's table order (what the Lua presses). Powered by Claude."""
    order = sorted(range(len(fields)), key=lambda i: (fields[i][4], fields[i][1], fields[i][0], fields[i][2], fields[i][3]))
    return [fields[i] for i in order], order


def field_hazard(f):
    """Fields a random or untrained policy must not press: the Game-menu button. Powered by Claude."""
    return f[5] == GAME_MENU_HK and f[1] < 16


def mom_field_reward(prev, cur, best=None):
    """Reward from observation deltas. The in-turn counters flicker (h_cities 1 -> 0 -> 1 while the game rewrites its
    tables), so growth is paid only on NEW MAXIMA (best = a dict the env keeps per episode): +1 per city above the best
    so far, +0.01 per capital population above the best, +0.001 per turn advanced; -10 on defeat. Powered by Claude."""
    if not prev:
        return 0.0
    r = 0.0
    if best is not None:
        for k, w in (("h_cities", 1.0), ("cap_pop", 0.01)):
            v = _num(cur.get(k, 0))
            if v > best.get(k, -1e9):
                if k in best: r += w * (v - best[k])
                best[k] = v
    dt = _num(cur.get("turn", 0)) - _num(prev.get("turn", 0))
    if 0 < dt < 50:
        r += TURN_REWARD * dt
    r -= STEP_COST                                                # every decision costs: being stuck is worse than progressing
    if _num(cur.get("defeated", 0)) and not _num(prev.get("defeated", 0)):
        r -= 10.0
    return r


# /* CLAUDE 2026-12-10 */ The goal reward, built from Boss's recorded game (og-goals.py -> experiments/human/20261208-114622/goals.md):
# pay for each number a player grows, per city for city numbers, nothing for the turn counter, nothing for a reserve.
# Each is paid on a NEW HIGH of that number (the in-turn counters flicker while the game rewrites its tables), buildings on
# first sight of each building in each city (a replaced Granary stays paid), cities on a new high of the own-city count.
# Per turn advanced: a penalty while total food is negative; a city lost (own count below the last turn's count) and defeat.
GOAL_W = {"pop": 1.0, "building": 1.0, "prod": 0.1, "hero": 3.0, "fame": 2.0, "city": 3.0, "spell": 1.0, "road": 0.0,
          "settlers": 2.0, "site": 2.0,     # /* CLAUDE 2026-12-14 */ Boss's two Settlers goals: a Settlers produced (2.0 until ppo21; 0 in ppo22, folded into "chain": no Settlers were ordered; back at 2.0 beside the chain since ppo23); founding on a great site (score-scaled)
          "sent": 0.0, "explore": 0.02,     # /* CLAUDE 2026-12-14 evening */ a Settlers sent out of the city; each newly explored square (Boss, Auto-MoM.md: "more visible world map squares")
          "chain": 1.0,                      # /* CLAUDE 2026-12-14 night */ the settler chain as ONE potential (binaryalgorithm's suggestion, agreed by Boss): see CHAIN_W;
                                             # "settlers" and "sent" are folded into it (weights 0 below keep the keys for older logs)   # road 0.5 -> 0 (2026-12-11 evening): a founded city adds junk road bits in DeMoM worlds (ppo17 paid road 31 for no roads)
          "food_neg": -0.5, "city_lost": -5.0, "defeat": -20.0, "step": -STEP_COST}
REWARD_MODE = os.environ.get("MOM_REWARD", "goals")               # goals (default) | turns (the 2026-12-08 reward above)


def parse_gc(s):
    """gc= payload -> {(wx,wy,wp): dict(pop, bmask, prod, gold, upkeep, food, cons)}; implausible records (a table being
    rewritten) are dropped. Powered by Claude."""
    out = {}
    if not s or s == "-":
        return out
    for rec in s.split(";"):
        try:
            parts = rec.split(":")                                                  # /* CLAUDE 2026-12-11 */ 9th field accu (older Lua: 8 fields)
            pos, pop, mask, prod, gold, upk, food, cons = parts[:8]
            accu = int(parts[8]) if len(parts) > 8 else 0
            wx, wy, wp = (int(v) for v in pos.split(","))
            pop, prod, gold, upk, food, cons, mask = int(pop), int(prod), int(gold), int(upk), int(food), int(cons), int(mask, 16)
        except ValueError:
            continue
        if not (0 <= wx < 60 and 0 <= wy < 40 and wp in (0, 1) and 0 <= pop <= 25 and 0 <= prod <= 400 and 0 <= gold <= 250 and 0 <= upk <= 250):
            continue
        out[(wx, wy, wp)] = {"pop": pop, "bmask": mask, "prod": prod, "gold": gold, "upkeep": upk, "food": food, "cons": cons, "accu": accu}
    return out


# /* CLAUDE 2026-12-11 */ Potentials (Ng, Harada & Russell 1999: reward = Phi(cur) - Phi(prev), Phi a function of state only, so no
# cycle of states pays and the optimal policy is unchanged; experiments/knowledge/reward-design-notes.md). Boss's "t minus turns":
# MILESTONES = the turn Boss had each capital building / city count in his recorded game (experiments/human/20261208-114622/
# goals.md). Phi_late = -LATE_W * sum over unmet milestones of the decisions elapsed since the game turn passed the milestone turn
# (decisions, not turns, so stalling the clock does not avoid it; meeting the milestone refunds it). Phi_prog = PROG_W * accu/cost
# of the current product when it is a building the city lacks or Settlers (0 for Housing, Trade Goods, other units), so
# the OK press that starts a real product is credited at the next turn tick instead of at completion 140-2000 decisions later.
MILESTONES = (("Granary", 29, 8), ("Sawmill", 15, 36), ("Marketplace", 26, 44), ("Farmers Market", 30, 52), ("Foresters Guild", 31, 64),
              ("Armory", 4, 68), ("Stable", 9, 72), ("Miners Guild", 34, 92), ("Library", 16, 96), ("Shrine", 22, 96),
              ("Fighters Guild", 5, 112))                               # (name, bldg_status index == construction id, Boss's turn)
CITY_MILESTONES = ((2, 104), (3, 108), (4, 112))                         # (own cities, Boss's turn: Bremen 104, Eastway 108, Oxford 112)
SETTLERS_TURN = 96                                                       # /* CLAUDE 2026-12-14 */ goal one: a Settlers produced by Boss's turn 96 (he switched Banbury to Settlers at 93-96)
SITE_SCORE_FLOOR, SITE_SCORE_FULL = 150.0, 300.0                          # goal two: the founding bonus runs from 0 at 150 to GOAL_W["site"] at 300 (Boss's sites: 297, 287, 201, 192)
CHAIN_W = {"prog": 1.0, "alive": 2.0, "walk": 2.0, "found": 4.0}          # /* CLAUDE 2026-12-14 night */ Phi_chain = prog x accu/60 while Settlers are in production
                                                                          # + found x cities founded this episode (so Phi does not fall at the Build press)
                                                                          # + alive x [a Settlers exists] + walk x (1 - dist/dist0) toward the FIXED target; paid as
GAMMA_TURN = float(os.environ.get("MOM_GAMMA_TURN", "0.99"))              # gamma^dturn x Phi(s') - Phi(s): standing still at a high value costs (1 - gamma) x Phi a turn
LATE_W = 1.0 / 3000                                                      # per decision per unmet late milestone: a whole episode late = 1.0
GARRISON_W = float(os.environ.get("MOM_GARRISON_W", "%g" % (1.0 / 75)))  # /* CLAUDE 2026-12-14 evening */ per decision per unit the capital is short of; was 1/1500
                                                                         # (inert: an empty capital cost 0.07 per 100 decisions while capitals fell, ppo17-20); x20
GARRISON_FLOOR = ((60, 2), (10**9, 3))                                    # the fixed floor of ppo17 (unused since 2026-12-12: no effect on losses)
GARRISON_MAX = 4                                                         # /* CLAUDE 2026-12-12 */ requirement = max(1, min(GARRISON_MAX, cap_threat)): units
                                                                         # not the human's within 2 squares of the capital, what the city's sight shows
PROG_W = 0.5                                                             # full progress bar = 0.5 (< the +1 completion pay, so completing stays net positive)
BUILDING_COST = {3: 30, 4: 80, 5: 200, 6: 240, 7: 500, 8: 40, 9: 80, 10: 300, 11: 600, 12: 100, 13: 200, 14: 400, 15: 100, 16: 60,
                 17: 120, 18: 500, 19: 250, 20: 300, 21: 1000, 22: 100, 23: 200, 24: 400, 25: 800, 26: 100, 27: 250, 28: 600,
                 29: 40, 30: 100, 31: 200, 32: 60, 33: 600, 34: 300, 35: 150}   # BUILDDAT costs; Boss's timeline matches (Granary 40 / 6 per turn = turn 8)
SETTLERS_COST = 60


def hc_ok(cur):
    """A settled Overland tick with an own city (the garrison count is read from the capital's tile). Powered by Claude."""
    return _num(cur.get("h_cities", 0)) >= 1 and _num(cur.get("screen", -1)) == OVERLAND_ID


def city_progress(c):
    """Phi_prog of one city record: PROG_W * accu/cost toward a building the city lacks or Settlers, else 0. Powered by Claude."""
    cons, accu = c["cons"], max(0, c["accu"])
    if 0 < cons < 100:
        cost = BUILDING_COST.get(cons, 0)
        if cost <= 0 or (c["bmask"] >> cons) & 1:
            return 0.0
    else:
        return 0.0                                                     # units, Settlers included (the chain potential pays Settlers progress)
    return PROG_W * min(1.0, accu / float(cost))


def parse_pos(s):
    """"wx,wy,wp" -> (wx, wy, wp) or None. Powered by Claude."""
    try:
        wx, wy, wp = (int(v) for v in s.split(","))
        return wx, wy, wp
    except (ValueError, AttributeError):
        return None


def cheb(ax, ay, bx, by):
    dx = abs(ax - bx); dx = min(dx, 60 - dx)
    return max(dx, abs(ay - by))


def chain_potential(cur, prev, cities, best, pay):
    """/* CLAUDE 2026-12-14 night */ The settler chain as one rising potential (binaryalgorithm): Phi = CHAIN_W.prog x accu/60
    while a Settlers is in production + CHAIN_W.alive x [a Settlers exists] + CHAIN_W.walk x (1 - dist/dist0) as the Settlers
    approaches the target fixed at its first walk order (best["chain_target"], set by the settle macro; finding better land later
    never lowers the score). Paid as GAMMA_TURN^dturn x Phi(cur) - Phi(prev): idle Settlers cost (1 - gamma) x Phi per turn.
    A repeat Settlers raises nothing (alive is a flag). The found stage is CHAIN_W.found x site score/300 per founding (2026-12-15);
    the +3 city pay and the site bonus remain the last stage. Powered by Claude."""
    phi = best.get("found_phi", 0.0)                                     # /* CLAUDE 2026-12-15 */ CHAIN_W.found x score/300 per founding (was x1 per city)
    cap = cities.get(best.get("capital")) if cities else None
    if cap is None and cities:
        cap = next(iter(cities.values()))
    if cap is not None and cap["cons"] >= 100 and (cap["cons"] - 100) in SETTLER_TYPES:
        phi += CHAIN_W["prog"] * min(1.0, max(0, cap["accu"]) / float(SETTLERS_COST))
    sv = _num(cur.get("g_settlers", 0))
    if 1 <= sv <= 20:
        phi += CHAIN_W["alive"]
        tgt = best.get("chain_target")
        pos = parse_pos(cur.get("settler", "-"))
        if tgt and pos and pos[2] == tgt[2]:
            d0 = max(1, tgt[3])
            phi += CHAIN_W["walk"] * max(0.0, 1.0 - cheb(pos[0], pos[1], tgt[0], tgt[1]) / float(d0))
    elif sv == 0:
        best.pop("chain_target", None)                                    # founded or lost: the next Settlers gets its own target
    dturn = _num(cur.get("turn", 0)) - _num(prev.get("turn", 0))
    g = GAMMA_TURN ** dturn if 0 < dturn < 50 else 1.0
    prev_phi = best.get("chain_phi", phi)                                 # first sight: no pay
    pay("chain", GOAL_W["chain"] * (g * phi - prev_phi))
    best["chain_phi"] = phi


def potentials(cur, cities, best, pay):
    """Pay Phi(cur) - Phi(prev) for the lateness and progress potentials; state kept in best. Powered by Claude."""
    cb = best.setdefault("cities", {})
    if "capital" not in best and cb:
        best["capital"] = next(iter(cb))                                   # the first own city seen
    turn = _num(cur.get("turn", 0))
    late = best.setdefault("late", {})
    phi_prev = -LATE_W * sum(late.values())
    cap = cb.get(best.get("capital"))
    if 0 < turn < 1000:
        for name, bid, t_boss in MILESTONES:
            if cap is not None and (cap["seen"] >> bid) & 1:
                late.pop(name, None)                                       # met: its term leaves Phi (the refund)
            elif turn > t_boss:
                late[name] = late.get(name, 0) + 1
        if best.get("settlers_seen") or best.get("city", 0) >= 2:        # /* CLAUDE 2026-12-14 */ goal one as a milestone
            late.pop("Settlers", None)
        elif turn > SETTLERS_TURN:
            late["Settlers"] = late.get("Settlers", 0) + 1
        if best.get("settlers_sent") or best.get("city", 0) >= 2:        # the "sent" link as a milestone (Boss walked them at 101-103)
            late.pop("Sent", None)
        elif turn > SETTLERS_TURN + 4:
            late["Sent"] = late.get("Sent", 0) + 1
        for n_cities, t_boss in CITY_MILESTONES:
            key = "cities>=%d" % n_cities
            if best.get("city", 0) >= n_cities:
                late.pop(key, None)
            elif turn > t_boss:
                late[key] = late.get(key, 0) + 1
    pay("late", -LATE_W * sum(late.values()) - phi_prev)
    g = _num(cur.get("cap_garrison", -1))                                 # units on the capital's tile (-1: no capital / table flicker)
    if 0 < turn < 1000 and g >= 0 and hc_ok(cur):
        threat = _num(cur.get("cap_threat", 0))                           # /* CLAUDE 2026-12-12 */ the visible threat sets the requirement
        floor = max(1, min(GARRISON_MAX, int(threat))) if 0 <= threat <= 50 else 1
        short = max(0, floor - int(g))
        if short:
            best["gar_short"] = best.get("gar_short", 0) + short         # decision-units short; refunded when the floor is met again
        elif best.get("gar_short"):
            best["gar_short"] = 0
    gs = best.get("gar_short", 0); gprev = best.get("gar_paid", 0.0)
    pay("garrison", (-GARRISON_W * gs) - gprev); best["gar_paid"] = -GARRISON_W * gs
    prog = best.setdefault("prog", {})
    phi_prev = sum(prog.values())
    for key, c in cities.items():
        prog[key] = city_progress(c)                                       # a city absent on a flicker tick keeps its last value
    pay("prog", sum(prog.values()) - phi_prev)


def mom_goals_reward(prev, cur, best):
    """Reward from the goal numbers (see GOAL_W); best = per-episode memory the env resets; best["_paid"] accumulates what
    each goal paid in the episode and best["_last"] holds the last step's components. Powered by Claude."""
    paid = best.setdefault("_paid", {}); last = {}
    def pay(k, amount):
        if amount:
            paid[k] = paid.get(k, 0.0) + amount; last[k] = last.get(k, 0.0) + amount
    if not prev:
        best["_last"] = last
        return 0.0
    cities = parse_gc(cur.get("gc", ""))
    cb = best.setdefault("cities", {})
    for key, c in cities.items():
        m = cb.get(key)
        if m is None:
            cb[key] = {"pop": c["pop"], "seen": c["bmask"], "prod": c["prod"]}      # first sight: the baseline, nothing paid
            continue
        if c["pop"] > m["pop"]:
            pay("pop", GOAL_W["pop"] * (c["pop"] - m["pop"])); m["pop"] = c["pop"]
        new_b = c["bmask"] & ~m["seen"]
        if new_b:
            pay("building", GOAL_W["building"] * bin(new_b).count("1")); m["seen"] |= c["bmask"]
        if c["prod"] > m["prod"]:
            pay("prod", GOAL_W["prod"] * (c["prod"] - m["prod"])); m["prod"] = c["prod"]
    settled = _num(cur.get("screen", -1)) == OVERLAND_ID and _num(cur.get("nvis", 0)) > 0
    if settled and "g_settlers" in cur:                                        # /* CLAUDE 2026-12-14 */ goal one: each Settlers produced pays once
        sv = _num(cur.get("g_settlers", 0))
        if 0 <= sv <= 20:
            prev_s = best.get("settlers_prev")
            if prev_s is not None and sv > prev_s and GOAL_W["settlers"]:
                pay("settlers", GOAL_W["settlers"] * (sv - prev_s))
            if sv >= 1:
                best["settlers_seen"] = True
            best["settlers_prev"] = sv
        so = _num(cur.get("g_settlers_out", 0))                                   # /* CLAUDE 2026-12-14 evening */ the "sent" link: a Settlers outside any own city
        if 0 <= so <= 20:
            prev_o = best.get("sent_prev")
            if prev_o is not None and so > prev_o:
                if GOAL_W["sent"]: pay("sent", GOAL_W["sent"] * (so - prev_o))
                best["settlers_sent"] = True
            best["sent_prev"] = so
    if settled and "g_explored" in cur:                                            # explored squares on the capital's plane: new highs pay
        ex = _num(cur.get("g_explored", 0))
        if 0 <= ex <= 2400:
            if "explore_hi" not in best:
                best["explore_hi"] = ex
            elif ex > best["explore_hi"]:
                pay("explore", GOAL_W["explore"] * (ex - best["explore_hi"])); best["explore_hi"] = ex
    for k, src in (("hero", "g_heroes"), ("fame", "g_fame"), ("spell", "g_spells"), ("road", "g_roads"), ("city", "h_cities")):
        v = _num(cur.get(src, 0))
        if k == "city":                                                            # /* CLAUDE 2026-12-11 evening */ the city count from the parsed,
            v = len(cities)                                                        # plausibility-checked city records, on a settled Overland tick
            if not cities or not settled or v > 30:                                # only: ppo17 launch 3 paid no city for cities founded every
                continue                                                           # episode (a junk count under the 500 guard became the baseline)
        if src not in cur or v < 0 or v > 500 or (k == "city" and v < 1):      # h_cities 0 = the table being rewritten, never a value
            continue
        if k not in best:
            best[k] = v                                                           # baseline at first sight
            if k == "city": best["city0"] = v                                     # /* CLAUDE 2026-12-14 night */ for the chain's "found" stage
        elif v > best[k]:
            pay(k, GOAL_W[k] * (v - best[k]))
            if k == "city":                                                       # /* CLAUDE 2026-12-14 */ goal two: the founding bonus by the site's survey score
                sc = best.pop("build_score", None)
                if sc is not None:
                    pay("site", GOAL_W["site"] * min(1.0, max(0.0, (sc - SITE_SCORE_FLOOR) / (SITE_SCORE_FULL - SITE_SCORE_FLOOR))))
                # /* CLAUDE 2026-12-15 */ the chain's "found" stage weighs the square: CHAIN_W.found x score/300 per city founded
                # (ppo22 founded on a score-21 square one step out because found 4 + city 3 paid the same anywhere); a founding
                # without a macro score (primitive actions) counts half
                found_scale = min(1.0, max(0.0, sc / SITE_SCORE_FULL)) if sc is not None else 0.5
                best["found_phi"] = best.get("found_phi", 0.0) + CHAIN_W["found"] * found_scale * (v - best[k])
            best[k] = v
    dt = _num(cur.get("turn", 0)) - _num(prev.get("turn", 0))
    if 0 < dt < 50:
        best["turn_pending"] = True                  # a turn advanced; its tables are still being rewritten on this tick (h_cities 0, food -2 seen)
    hc = _num(cur.get("h_cities", 0))
    if best.get("turn_pending") and hc >= 1 and cities and _num(cur.get("screen", -1)) == OVERLAND_ID and _num(cur.get("nvis", 0)) > 0:
        best["turn_pending"] = False                 # the per-turn terms, read on the first settled Overland tick of the new turn
        if _num(cur.get("food", 0)) < 0:
            pay("food_neg", GOAL_W["food_neg"])
        if "turn_cities" in best and hc < best["turn_cities"]:
            pay("city_lost", GOAL_W["city_lost"] * (best["turn_cities"] - hc))
        best["turn_cities"] = hc
    if settled and "g_settlers" in cur:
        chain_potential(cur, prev, cities, best, pay)                     # /* CLAUDE 2026-12-14 night */ the chain as one potential, after the city count moved
    potentials(cur, cities, best, pay)                                    # /* CLAUDE 2026-12-11 */ lateness + progress potentials
    pay("step", GOAL_W["step"])
    if _num(cur.get("defeated", 0)) and not _num(prev.get("defeated", 0)):
        pay("defeat", GOAL_W["defeat"])
    best["_last"] = last
    return sum(last.values())


REWARD_FNS = {"goals": mom_goals_reward, "turns": mom_field_reward}


def mom_field_done(cur):
    return bool(_num(cur.get("defeated", 0)))


class MomFieldEnv(DosBoxEnv):
    """DosBoxEnv whose observation appends the visible field table and whose actions press its fields. Powered by Claude."""

    def __init__(self, host="127.0.0.1", port=8642, max_fields=MAXF, connect_timeout=300.0, max_episode_steps=5000, grammar=False, canonical=True,
                 macros=False, settle=False):                        # /* CLAUDE 2026-12-11 */ macros: append the prod:* macro actions; settle: the settle macro
        self.macros = macros; self._gc = {}; self._macro_uses = 0; self._refused = set(); self._offered = None
        self.settle = settle; self._site = None
        # /* CLAUDE 2026-12-11 evening */ MOM_RESPAWN_PORTS="8690,8691": on these ports an episode end quits the DOSBox so the launcher
        # respawns it (a fresh load of the save); the Lua's load_state(0) of a save-started game left a state whose turn never
        # advanced in 1200 decisions (ppo17 launch 2), while a fresh load plays (iterations 1-7 founded cities).
        self.respawn_reset = str(port) in os.environ.get("MOM_RESPAWN_PORTS", "").split(",")
        self.canonical = canonical                                  # False: the game's table order (clones trained before 18:10)
        # grammar=True: UI-grammar mask (optional, off by default): on the Production popup the OK button (172,181) is
        # masked until a list row has been pressed since the popup appeared; confirming without a choice is legal but
        # pointless and is the loop the clone falls into. Powered by Claude.
        self.grammar = grammar
        self._row_pressed = False; self._unstick = 0
        actions = build_actions(max_fields, macros, settle)          # /* CLAUDE 2026-12-11 */
        self.best = {}
        super().__init__(host=host, port=port, obs_keys=MOM_OBS_KEYS_FIELD, actions=actions, screens=DEFAULT_SCREENS,
                         reward_fn=lambda prev, cur: REWARD_FNS[REWARD_MODE](prev, cur, self.best), done_fn=mom_field_done,   # /* CLAUDE 2026-12-10 */ MOM_REWARD=goals|turns
                         max_episode_steps=max_episode_steps, connect_timeout=connect_timeout)
        self.max_fields = max_fields
        self.fields = []
        self.hidden = set()                                     # hotkeys of the tick's keyboard-only fields
        self.hist = History()
        obs_dim = len(self.obs_keys) + EXTRA_SCALARS + self._n_screen + max_fields * FIELD_FEATS + MAP_COLS * MAP_ROWS * CELL_FEATS + HIST_DIM
        self.site_vis_index = len(self.obs_keys) + self._n_screen + 1          # /* CLAUDE 2026-12-14 */ where site_vis sits (after sel_settler)
        self.observation_space = spaces.Box(low=-1e6, high=1e6, shape=(obs_dim,), dtype=np.float32)

    def _make_obs(self, fields):
        # the screen one-hot keys on the tracker's NAME (as the recorded sessions do): alternate entry points of the same
        # screen carry other ids (the Overland is 5 or 205), which would land in the "other" bucket live but not in training
        sname = fields.get("sname")
        if sname is not None:
            fields = dict(fields); fields[self.screen_key] = str(SCREEN_IDS.get(sname, -1 if sname == "?" else 999))
        base = list(super()._make_obs(fields)) + extra_scalars(fields)
        raw_fields = parse_fields(fields.get("fields", ""))
        if self.canonical:
            self.fields, self._table_index = canonical_order(raw_fields)
        else:
            self.fields, self._table_index = raw_fields, list(range(len(raw_fields)))
        self.hidden = set(int(v) for v in fields.get("hidden", "").split(",") if v.strip().isdigit())
        self._screen_id = int(_num(fields.get("screen", -1)))
        self._stack_n = int(_num(fields.get("stack_n", 0)))
        self._gc = parse_gc(fields.get("gc", ""))                   # /* CLAUDE 2026-12-11 */ own cities (for the macro mask)
        self._site = parse_site(fields.get("site", "-"))             # /* CLAUDE 2026-12-11 */ the surveyed site for a selected Settlers
        sig = (fields.get("fields", ""), fields.get("screen"), fields.get("turn"), fields.get("stack_n"))
        self._same_streak = self._same_streak + 1 if sig == getattr(self, "_last_sig", None) else 0
        self._last_sig = sig
        self.hist.observe(int(_num(fields.get("turn", 0))), self._screen_id)
        return np.asarray(base + field_features(self.fields, self.max_fields) + cell_features(fields.get("cells", "")) + self.hist.features(), dtype=np.float32)

    def _step_mapped(self, action):
        """DosBoxEnv.step with field:k / rfield:k translated from the canonical index to the game's table index. Powered by Claude."""
        if self.bridge is None:
            raise RuntimeError("step() called before reset()")
        name = self.actions[action]
        if name.startswith("field:") or name.startswith("rfield:"):
            k = int(name.split(":")[1]) - 1
            ti = getattr(self, "_table_index", [])
            if 0 <= k < len(ti):
                name = ("rfield:%d" if name.startswith("r") else "field:%d") % (ti[k] + 1)
        self.bridge.send_action(name)
        line = self.bridge.recv_obs()
        self._steps += 1
        if line is None:
            return self._make_obs({}), 0.0, True, False, {"disconnected": True}
        obs, reward, done, fields = self._decode(line)
        truncated = (self.max_episode_steps is not None and self._steps >= self.max_episode_steps)
        sid = int(_num(fields.get(self.screen_key, -1)))
        self.last_info = {"raw": fields, "screen_id": sid, "screen": _SCREEN_LABEL.get(sid, "other")}
        return obs, reward, done, truncated, dict(self.last_info)

    def _macro_prod(self, name):
        """/* CLAUDE 2026-12-11 */ Set the capital's product to the macro's product by pressing the screens (mom_play.py
        cityprod): Cities -> top city row -> City screen -> Change -> the row whose payload is the product -> popup OK -> City OK,
        then re-open the city and press its garrison box + Patrol (the City screen cancels the garrison's orders). Rewards of
        the ticks inside are summed; the macro is one decision. Returns (obs, reward, done, truncated, info). Powered by Claude."""
        _, label, matcher = MACRO_LOOKUP[name]
        st = {"obs": None, "r": 0.0, "done": False, "fields": {}, "ticks": 0, "log": []}

        def tick(action_name):
            self.bridge.send_action(action_name)
            line = self.bridge.recv_obs()
            st["ticks"] += 1
            if line is None:
                raise ConnectionError("bridge closed")
            o, r, d, fl = self._decode(line)
            st["obs"], st["fields"] = o, fl; st["r"] += r; st["done"] = st["done"] or d

        def find(pred):
            for k, f in enumerate(self.fields):                        # canonical order: the first row match is the topmost row
                if pred(f):
                    return k
            return None

        def wait_for(pred, waits=6):
            k = find(pred)
            while k is None and waits > 0 and not st["done"] and st["ticks"] < MACRO_MAX_TICKS:
                tick("noop"); waits -= 1; k = find(pred)
            return k

        def press(pred, what, waits=6):
            k = wait_for(pred, waits)
            if k is None or st["done"]:
                st["log"].append("no " + what); return False
            tick("field:%d" % (self._table_index[k] + 1)); st["log"].append(what)
            return True

        is_target = lambda f: macro_matches(matcher, f[6])

        cities_btn = lambda f: f[1] < 16 and (f[0] == 140 or f[5] == 67)
        city_row = lambda f: f[0] == 30 and f[2] == 289
        at = lambda x, y: (lambda f: (f[0], f[1]) == (x, y))
        try:
            ok = press(cities_btn, "Cities") and press(city_row, "row") and wait_for(at(247, 188)) is not None
            if ok:
                garrison = any((f[0], f[1]) == (216, 103) for f in self.fields)
                ok = press(at(247, 188), "Change") and wait_for(lambda f: 0 < f[6] < 1000) is not None
                if ok:
                    pays = [f[6] for f in self.fields if 0 < f[6] < 1000]      # what the popup offers: the mask hides the rest until the
                    cap = self._gc.get(self.best.get("capital")) or next(iter(self._gc.values()), None)   # capital's building set changes
                    self._offered = ({lab for _, lab, mt in MACRO_PRODUCTS if any(macro_matches(mt, p) for p in pays)}, cap["bmask"] if cap else None)
                    k = find(is_target)
                    if k is None:
                        self._refused.add(name); st["log"].append("%s not offered" % label)
                        press(at(99, 181), "Cancel"); press(at(286, 188), "City OK")
                    else:
                        tick("field:%d" % (self._table_index[k] + 1)); st["log"].append("row " + label)
                        ok = press(at(172, 181), "popup OK") and press(at(286, 188), "City OK")
                        if ok:
                            self._macro_uses = MACRO_CAP                   # one product change per turn: a product set this turn shows no
                                                                           # progress yet, which the in-progress rule would read as "just produced"
                        if ok and garrison:
                            if press(cities_btn, "Cities") and press(city_row, "row") and press(at(216, 103), "garrison"):
                                press(at(280, 176), "Patrol")
            if st["obs"] is None:
                tick("noop")
        except ConnectionError:
            return self._make_obs({}), 0.0, True, False, {"disconnected": True}
        self._steps += 1
        truncated = (self.max_episode_steps is not None and self._steps >= self.max_episode_steps)
        sid = int(_num(st["fields"].get(self.screen_key, -1)))
        self.last_info = {"raw": st["fields"], "screen_id": sid, "screen": _SCREEN_LABEL.get(sid, "other")}
        info = dict(self.last_info); info["macro"] = "%s: %s (%d ticks)" % (label, ", ".join(st["log"]), st["ticks"])
        return st["obs"], st["r"], st["done"], truncated, info

    def _macro_settle(self):
        """/* CLAUDE 2026-12-11 */ The selected Settlers and the surveyed site (site= token): standing on it, press Build (the
        Special button at (280,186)) and accept the city name with Enter; otherwise left-press the site's map cell (the game
        walks the stack there). One decision. Powered by Claude."""
        site = self._site
        st = {"obs": None, "r": 0.0, "done": False, "fields": {}, "ticks": 0, "log": []}

        def tick(action_name):
            self.bridge.send_action(action_name)
            line = self.bridge.recv_obs()
            st["ticks"] += 1
            if line is None:
                raise ConnectionError("bridge closed")
            o, r, d, fl = self._decode(line)
            st["obs"], st["fields"] = o, fl; st["r"] += r; st["done"] = st["done"] or d

        def find(pred):
            for k, f in enumerate(self.fields):
                if pred(f):
                    return k
            return None

        def slot_field(k):                                             # slot k's icon: 21x27 at (246 + 23 * (k % 3), 78 + 29 * (k // 3))
            return find(lambda f: (f[0], f[1]) == (246 + 23 * (k % 3), 78 + 29 * (k // 3)) and f[2] - f[0] == 21 and f[3] - f[1] == 27)

        try:
            if site is None:
                st["log"].append("no site"); tick("noop")
            else:
                vx, vy, wx, wy, dist, score, act, sett = site
                tgt = self.best.get("chain_target")                        # /* CLAUDE 2026-12-14 night */ a fixed target per Settlers
                view = parse_pos((self.last_info.get("raw", {}).get("view", "0,0") + ",0"))
                pos = parse_pos(self.last_info.get("raw", {}).get("settler", "-"))
                if tgt and view and pos and pos[2] == tgt[2]:
                    tvx, tvy = (tgt[0] - view[0]) % 60, tgt[1] - view[1]
                    if 0 <= tvx < 12 and 0 <= tvy < 10:                       # the fixed target is on screen: walk to it, not to a new survey
                        vx, vy, wx, wy, dist, score = tvx, tvy, tgt[0], tgt[1], cheb(pos[0], pos[1], tgt[0], tgt[1]), tgt[4]
                if not tgt:
                    self.best["chain_target"] = (wx, wy, pos[2] if pos else 0, max(1, dist), score)   # (wx, wy, wp, dist0, score)
                for _pass in range(2):                                  # leave only the Settlers active (mom_play.py only()): press the
                    pressed = 0                                         # icons whose active flag disagrees with the settler flag, re-read
                    for k, (a_, s_) in enumerate(zip(act, sett)):
                        if a_ != s_:
                            kf = slot_field(k)
                            if kf is not None:
                                tick("field:%d" % (self._table_index[kf] + 1)); pressed += 1
                    if pressed:
                        tick("noop"); st["log"].append("slots %d pressed" % pressed)
                        if self._site is None:
                            break
                        act, sett = self._site[6], self._site[7]
                    if all(a_ == s_ for a_, s_ in zip(act, sett)):
                        break
                if not all(a_ == s_ for a_, s_ in zip(act, sett)):
                    st["log"].append("slots still %s/%s" % (act, sett))
                if dist == 0:
                    k = find(lambda f: (f[0], f[1]) == (280, 186))
                    if k is None:
                        st["log"].append("no Build button"); tick("noop")
                    else:
                        self.best["build_score"] = score                          # /* CLAUDE 2026-12-14 */ for the founding bonus (goal two)
                        tick("field:%d" % (self._table_index[k] + 1)); st["log"].append("Build at (%d,%d) score %.0f" % (wx, wy, score))
                        waits = 6
                        while waits > 0 and not st["done"] and not any(f[4] == 4 for f in self.fields):
                            tick("noop"); waits -= 1                          # the city-name prompt
                        if any(f[4] == 4 for f in self.fields):
                            tick("key:enter"); st["log"].append("name accepted")
                        else:
                            st["log"].append("no name prompt")
                else:
                    tick("mcell:%d,%d" % (vx, vy)); st["log"].append("move to (%d,%d) dist %d score %.0f" % (wx, wy, dist, score))
                    tick("noop")
        except ConnectionError:
            return self._make_obs({}), 0.0, True, False, {"disconnected": True}
        self._steps += 1
        truncated = (self.max_episode_steps is not None and self._steps >= self.max_episode_steps)
        sid = int(_num(st["fields"].get(self.screen_key, -1)))
        self.last_info = {"raw": st["fields"], "screen_id": sid, "screen": _SCREEN_LABEL.get(sid, "other")}
        info = dict(self.last_info); info["macro"] = "settle: %s (%d ticks)" % (", ".join(st["log"]), st["ticks"])
        return st["obs"], st["r"], st["done"], truncated, info

    def action_mask(self):
        m = action_mask_for(self.fields, self.hidden, getattr(self, "_screen_id", -1), getattr(self, "_stack_n", 0), self.max_fields)
        if self.macros:                                                # /* CLAUDE 2026-12-11 */ the macro slots exist on every tick (the battle
            m = np.concatenate([m, np.zeros(len(MACRO_ACTIONS), dtype=bool)])   # branch below returns early); they open further down
        if self.settle:
            m = np.concatenate([m, np.zeros(len(SETTLE_ACTIONS), dtype=bool)])
        in_combat = getattr(self, "_screen_id", -1) == COMBAT_ID
        if in_combat:
            # a battle on auto registers ONLY the full-screen Esc field and any press cancels auto (og-autopilot.lua, Boss's
            # classification): that press is masked for the first AUTO_HOLD observations of the state (the turtle sends nothing
            # there and presses anyway after 200 ticks as self-healing); waiting is never forced in a battle
            if len(self.fields) == 1 and self.fields[0][0] <= 0 and self.fields[0][2] >= 319 and self.fields[0][5] == 27 \
                    and getattr(self, "_same_streak", 0) < AUTO_HOLD:
                m[1] = False
                k = self.actions.index(DISMISS); m[k] = False
                m[self.actions.index("key:esc")] = False
            return m
        if getattr(self, "_same_streak", 0) >= IDLE_GUARD and m[1:].any():
            m[0] = False                                           # idle guard: the state has not changed for IDLE_GUARD observations
        if getattr(self, "_same_streak", 0) >= 2 * IDLE_GUARD:
            k = self.actions.index(DISMISS)                        # escalation (the autopilot's stall rule): the dismiss press did not
            if m[k] and m.sum() > 1: m[k] = False                  # end it either (a completed-construction message wants a key)
        caps = getattr(self, "_press_counts", {})                      # /* CLAUDE 2026-12-09 */ per-turn press caps (field identity = x1, y1, hotkey)
        if caps:
            for i, f in enumerate(self.fields[: self.max_fields]):
                n = caps.get((f[0], f[1], f[5]), 0)
                if n >= PRESS_CAP or (f[1] < 16 and f[4] == 0 and n >= TOPBAR_CAP):
                    if m[1:].sum() > 1: m[1 + i] = False
            for i, a in enumerate(self.actions):                           # map cells too: bc_field_claude right-pressed cell 6,5 310 times (my capital's cell on another world)
                if (a.startswith("mcell:") or a.startswith("rmcell:")) and caps.get(a, 0) >= CELL_CAP and m[1:].sum() > 1:
                    m[i] = False
        if self.settle and self._site and getattr(self, "_screen_id", -1) == OVERLAND_ID and getattr(self, "_stack_n", 0) > 0 \
                and any(f[1] < 16 and (f[0] == 140 or f[5] == 67) for f in self.fields):   # /* CLAUDE 2026-12-11 */ a Settlers is selected (site= present)
            m[len(self.actions) - 1] = True
        if self.macros:                                                # /* CLAUDE 2026-12-11 */ prod:* only on the Overland with the Cities button up,
            # under the per-turn cap, for products the capital lacks and is not building
            cities_btn = any(f[1] < 16 and (f[0] == 140 or f[5] == 67) for f in self.fields)
            if getattr(self, "_screen_id", -1) == OVERLAND_ID and cities_btn and self._macro_uses < MACRO_CAP and self._gc:
                cap = self._gc.get(self.best.get("capital")) or next(iter(self._gc.values()))
                b0 = len(self.actions) - len(MACRO_ACTIONS) - (len(SETTLE_ACTIONS) if self.settle else 0)
                offered = getattr(self, "_offered", None)                  # (products the popup offered, the capital's bmask then)
                known = offered[0] if offered and offered[1] == cap["bmask"] else None
                cons, accu, prod = cap["cons"], cap["accu"], cap["prod"]  # /* CLAUDE 2026-12-11 */ Boss's game (goals-events.tsv): 90 of 139
                building_in_progress = 2 < cons < 100 and not (cap["bmask"] >> cons) & 1   # production changes followed a completion, the
                unit_in_progress = cons >= 100 and accu > 0 and accu >= prod               # rest leave Housing or follow a produced unit (a
                if (building_in_progress or unit_in_progress) and not getattr(self, "_macro_anytime", False):   # unit just produced shows < 1 turn
                    return m                                                               # of progress): no change while a product is in progress
                for j, (aname, label, matcher) in enumerate(MACRO_PRODUCTS):
                    if aname in self._refused or (known is not None and label not in known):
                        continue
                    if isinstance(matcher, int) and ((cap["bmask"] >> matcher) & 1 or cap["cons"] == matcher):
                        continue
                    m[b0 + j] = True
        if self.grammar and getattr(self, "_screen_id", -1) == 8 and not self._row_pressed:
            for i, f in enumerate(self.fields[: self.max_fields]):
                if f[0] == 172 and f[1] == 181 and f[5] == 79:      # Production OK before any row press
                    m[1 + i] = False
        return m

    def _info(self):
        info = dict(self.last_info)
        info["action_mask"] = self.action_mask()
        info["fields"] = list(self.fields)
        return info

    def reset(self, *, seed=None, options=None):
        self.hist.reset(); self.best = {}; self._same_streak = 0; self._last_sig = None; self._last_turn_seen = -1; self._since_turn = 0
        self._row_pressed = False; self._unstick = 0; self._press_counts = {}
        self._macro_uses = 0; self._refused = set(); self._offered = None    # /* CLAUDE 2026-12-11 */
        if self.bridge is not None and self.respawn_reset and not getattr(self, "_game_over", False):
            try:
                self.bridge.send_action("quit")                            # /* CLAUDE 2026-12-11 evening */ fresh load instead of load_state
            except OSError:
                pass
            self.bridge.close(); self.bridge = None
        if self.bridge is not None and getattr(self, "_game_over", False):
            # the game process exited (defeat): the Lua exits on "reset" and the launcher respawns a DOSBox on this port
            try:
                self.bridge.send_action(self.reset_action)
            except OSError:
                pass
            self.bridge.close(); self.bridge = None; self._game_over = False
        obs, _ = super().reset(seed=seed, options=options)
        return obs, self._info()

    def step(self, action):
        action = int(action)
        st = getattr(self, "_since_turn", 0)
        if st >= UNSTICK_AT and (st - UNSTICK_AT) % 10 == 0 and getattr(self, "_screen_id", -1) != COMBAT_ID:   # unstick net: no turn progress (not in a battle)
            cycle = ("key:enter", "key:esc", DISMISS)
            action = self.actions.index(cycle[((st - UNSTICK_AT) // 10) % 3])
            self._unstick += 1
        if self.grammar:
            name = self.actions[int(action)]
            if name.startswith("field:"):
                k = int(name.split(":")[1]) - 1
                f = self.fields[k] if 0 <= k < len(self.fields) else None
                if f and f[4] == 7 and 30 <= f[2] - f[0] < 300 and 8 <= f[3] - f[1] < 100 and getattr(self, "_screen_id", -1) == 8:
                    self._row_pressed = True                           # a selectable row on the Production popup
                elif f and f[0] == 247 and f[1] == 188:
                    self._row_pressed = False                          # Change opens a fresh popup
        name = self.actions[int(action)]                          # /* CLAUDE 2026-12-09 */ per-turn press counts for the caps
        self._press_counts = getattr(self, "_press_counts", {})
        if name.startswith("field:") or name.startswith("rfield:"):
            k = int(name.split(":")[1]) - 1
            if 0 <= k < len(self.fields):
                f = self.fields[k]; key = (f[0], f[1], f[5])
                self._press_counts[key] = self._press_counts.get(key, 0) + 1
        elif name.startswith("mcell:") or name.startswith("rmcell:"):
            self._press_counts[name] = self._press_counts.get(name, 0) + 1
        self.hist.push(int(action), self.actions, self.fields)   # the action taken on the current fields, before the next observation
        paid_before = dict(self.best.get("_paid", {}))               # /* CLAUDE 2026-12-11 evening */ components paid so far in the episode
        if name.startswith("prod:"):                                   # /* CLAUDE 2026-12-11 */ macro: one decision, many ticks
            self._macro_uses += 1
            obs, r, term, trunc, info = self._macro_prod(name)
        elif name == "settle":
            obs, r, term, trunc, info = self._macro_settle()
        else:
            obs, r, term, trunc, info = self._step_mapped(int(action))
        info = dict(info); info["unstick"] = self._unstick
        self.paid_iter = getattr(self, "paid_iter", {})                 # /* CLAUDE 2026-12-10 */ reward components since the trainer last read them
        for k, v in self.best.get("_paid", {}).items():                 # /* CLAUDE 2026-12-11 evening */ as the difference of the episode totals: a macro's
            d = v - paid_before.get(k, 0.0)                              # inner ticks each overwrite _last, so a +3 city paid on the Build tick never
            if d: self.paid_iter[k] = self.paid_iter.get(k, 0.0) + d     # reached the trainer's log (the reward itself was right)
        if term and _num(info.get("raw", {}).get("defeated", 0)):
            self._game_over = True                                 # the next reset reconnects to a respawned DOSBox
        turn = int(_num(info.get("raw", {}).get("turn", -1)))
        if turn != self._last_turn_seen:
            self._last_turn_seen, self._since_turn = turn, 0
            self._press_counts = {}                                    # /* CLAUDE 2026-12-09 */ the caps are per turn
            self._macro_uses = 0; self._refused = set()                # /* CLAUDE 2026-12-11 */ so are the macro cap and the refused products
        elif self._screen_id != COMBAT_ID:                         # a battle takes hundreds of decisions without a turn: not a stall
            self._since_turn += 1
            if self._since_turn >= STUCK_LIMIT:
                trunc = True; info = dict(info); info["stuck"] = True
        if not info.get("disconnected"):
            stuck = info.get("stuck", False); macro = info.get("macro")
            info = self._info(); info["unstick"] = self._unstick          # _info() rebuilds the dict: keep the unstick count (it read 0 in every eval)   /* CLAUDE 2026-12-09 */
            if stuck: info["stuck"] = True
            if macro: info["macro"] = macro                               # /* CLAUDE 2026-12-11 */ what the macro did (traces)
        return obs, r, term, trunc, info


def rollout(host, port, episodes, steps, seed, log_every, policy=None):
    """Random masked policy (or a BCPolicy from --policy): measures steps/s and watches turn/cities/screen. Powered by Claude."""
    rng = random.Random(seed)
    env = MomFieldEnv(host, port)
    for ep in range(episodes):
        obs, info = env.reset()
        t0 = time.time(); total = 0.0
        for i in range(steps):
            valid = np.flatnonzero(info["action_mask"])
            a = policy.act(obs, info["action_mask"]) if policy else int(rng.choice(valid))
            obs, r, term, trunc, info = env.step(a)
            total += r
            raw = info.get("raw", {})
            if i % log_every == 0 or term or trunc:
                print("[ep %d step %d] turn=%s h_cities=%s cap_pop=%s screen=%s nvis=%s act=%s r=%.3f total=%.3f %.1f steps/s" % (
                    ep, i, raw.get("turn"), raw.get("h_cities"), raw.get("cap_pop"), info.get("screen"), raw.get("nvis"),
                    env.actions[a], r, total, (i + 1) / max(1e-6, time.time() - t0)), flush=True)
            if term or trunc or info.get("disconnected"):
                break
        print("[ep %d] done: steps=%d turn=%s total_reward=%.3f wall=%.1fs" % (ep, i + 1, raw.get("turn"), total, time.time() - t0), flush=True)
    env.close()


def diag(host, port, steps, seed, policy=None, dump=None):
    """Diagnostic rollout: prints the raw observation every step, noops for 10 steps first, takes a screenshot when
    the field table stays empty for 20 steps. With a policy: prints its top-3 actions with probabilities each step
    and acts with it after the first 10 steps; --dump saves the first observation vector (.npy). Powered by Claude."""
    rng = random.Random(seed)
    env = MomFieldEnv(host, port)
    obs, info = env.reset()
    if dump:
        np.save(dump, obs); print("first observation saved to %s (dim %d)" % (dump, len(obs)), flush=True)
    empty, shot = 0, False
    for i in range(steps):
        raw = info.get("raw", {})
        if policy:
            z = policy.logits(obs, info["action_mask"]); pr = np.exp(z - z.max()); pr /= pr.sum(); top = np.argsort(-pr)[:3]
            print("      policy: " + ", ".join("%s %.2f" % (env.actions[k], pr[k]) for k in top), flush=True)
        keys = ("turn", "screen", "nfields", "nvis", "stack_n", "aum", "sel_unit", "mouse_x", "mouse_y", "h_units", "cap_pop")
        print("[%3d] %s | fields: %s" % (i, " ".join("%s=%s" % (k, raw.get(k)) for k in keys), (raw.get("fields") or "")[:160]), flush=True)
        empty = empty + 1 if _num(raw.get("nvis", 0)) == 0 else 0
        if empty >= 150 and empty % 150 == 0:                   # a long stall with no fields: screenshot it (captures dir)
            env.bridge.send_action("shot"); env.bridge.recv_obs()
            print("[%3d] screenshot requested (turn %s, %d empty observations)" % (i, raw.get("turn"), empty), flush=True)
        if i < 10:
            a = 0
        elif policy:
            a = policy.act(obs, info["action_mask"])
        else:
            a = int(rng.choice(np.flatnonzero(info["action_mask"])))
        obs, r, term, trunc, info = env.step(a)
        print("      -> %s r=%.3f" % (env.actions[a], r), flush=True)
        if term or trunc or info.get("disconnected"):
            break
    env.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1"); ap.add_argument("--port", type=int, default=8642)
    ap.add_argument("--episodes", type=int, default=1); ap.add_argument("--steps", type=int, default=600)
    ap.add_argument("--seed", type=int, default=0); ap.add_argument("--log-every", type=int, default=50)
    ap.add_argument("--diag", action="store_true", help="print raw observations every step (first 10 steps noop)")
    ap.add_argument("--policy", default=None, help="bc_field.pt from mom_bc_field.py: act with the cloned policy")
    ap.add_argument("--sample", action="store_true", help="sample the policy instead of argmax")
    ap.add_argument("--dump", default=None, help="diag: save the first observation vector to this .npy")
    a = ap.parse_args()
    pol = None
    if a.policy:
        from mom_bc_field import BCPolicy
        pol = BCPolicy(a.policy, sample=a.sample, seed=a.seed)
    if a.diag:
        diag(a.host, a.port, a.steps, a.seed, pol, a.dump)
    else:
        rollout(a.host, a.port, a.episodes, a.steps, a.seed, a.log_every, pol)
