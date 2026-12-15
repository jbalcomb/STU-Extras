#!/usr/bin/env python3
"""field_dataset.py -- teacher data for the field-table policy (RL milestone 2, 2026-12-08).

Turns recorded sessions (dosbox-session v1 with sig= and a fields.tsv: the exp35 turtle games and Boss's play-through)
into (X, Y, M, G): X = the MomFieldEnv observation rebuilt from the session line (same keys, screen one-hot, 64 x 15
field features; the pointer is the tick-START position = the previous line's, so the label does not leak through it),
Y = the action index in mom_field_env.build_actions() (noop, field:k = the smallest visible field under the press,
rfield:k, key:*), M = the tick's action mask (action_mask_for), G = game index. Noop frames are subsampled 1 in
--noop-keep. Rows whose teacher action the env cannot express (other keys, right presses off the map) are dropped
and counted. Writes an .npz plus a .json with the action names.
Usage: field_dataset.py --out ../experiments/bc/field_dataset.npz
Powered by Claude."""
import argparse, collections, csv, glob, json, os, re, sys

import numpy as np

from dosbox_gym import SCREEN_IDS, DEFAULT_SCREENS
from mom_field_env import (MOM_OBS_KEYS_FIELD, MAXF, KEY_ACTIONS, DISMISS, build_actions, field_features, action_mask_for, FIELD_FEATS,
                           cell_features, cell_of_point, is_map_field, MAP_COLS, MAP_ROWS, History, extra_scalars, canonical_order)
CELL_BASE = 1 + 2 * MAXF + len(KEY_ACTIONS)
KEY_ALIAS = {"escape": "esc", "kpenter": "enter", "return": "enter"}

KV = re.compile(r"(\w+)=(\S*)")
ACTIONS = build_actions(MAXF)
A_INDEX = {a: i for i, a in enumerate(ACTIONS)}
HERE = os.path.dirname(os.path.abspath(__file__))


def read_fields_tsv(path):
    """fields.tsv -> {sig: (visible 6-tuples in table order, hidden hotkey set)}. Powered by Claude."""
    sigs = {}
    with open(path) as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            sid = int(r["sig"])
            vis, hidden = sigs.setdefault(sid, ([], set()))
            if r["x1"] == "":
                continue
            f = tuple(int(r[k]) for k in ("x1", "y1", "x2", "y2", "type", "hotkey"))
            f = f[:5] + (f[5] & 0xFF,)
            if r["vis"] == "1":
                vis.append(f)
            elif f[5] != 0:
                hidden.add(f[5])
    return sigs


def screen_onehot(name):
    sid = SCREEN_IDS.get(name, -1 if name == "?" else None)
    idx = {s: i for i, s in enumerate(DEFAULT_SCREENS)}
    oh = [0.0] * (len(DEFAULT_SCREENS) + 1)
    oh[idx.get(sid, len(DEFAULT_SCREENS))] = 1.0
    return oh, (sid if sid is not None else -2)


def field_under(vis, mx, my):
    best = None
    for i, f in enumerate(vis[:MAXF]):
        if f[0] <= mx <= f[2] and f[1] <= my <= f[3]:
            area = (f[2] - f[0] + 1) * (f[3] - f[1] + 1)
            if best is None or area < best[0]:
                best = (area, i)
    return None if best is None else best[1]


def key_action(key, vis):
    """A key press -> the env action: the visible field with that hotkey (the autopilot's H.key conversion), else the
    key action if the env has it, else None. Powered by Claude."""
    key = KEY_ALIAS.get(key, key)
    if len(key) == 1:
        for i, f in enumerate(vis[:MAXF]):
            if f[5] == ord(key.upper()):
                return 1 + i
    return A_INDEX.get("key:" + key)


def teacher_action(d, vis):
    """Session line -> (kind, action index or None). kind in noop/left/right/key/dismiss/other. Powered by Claude."""
    act = d.get("act", "-")
    ev = d.get("ev", "")
    if act != "-":                                              # autopilot label: click_OG.fX1_Y1_X2_Y2 / rclick_... / key name
        m = re.match(r"(r?click)_OG\.f(-?\d+)_(-?\d+)_(-?\d+)_(-?\d+)", act)
        if m:
            x1, y1, x2, y2 = (int(v) for v in m.groups()[1:])
            k = field_under(vis, (x1 + x2) // 2, (y1 + y2) // 2)
            if k is not None and is_map_field(vis[k]):                     # a press on the overland map: a CELL action
                cell = cell_of_point((x1 + x2) // 2, (y1 + y2) // 2)
                return ("cell", CELL_BASE + (0 if m.group(1) == "click" else MAP_COLS * MAP_ROWS) + cell)
            if k is None:
                return ("dismiss", A_INDEX[DISMISS]) if (not vis and m.group(1) == "click") else ("other", None)
            if m.group(1) == "click":
                return "left", 1 + k
            return ("right", 1 + MAXF + k) if vis[k][4] == 12 else ("other", None)
        a = key_action(act.split("_")[0], vis)
        return ("key", a) if a is not None else ("other", None)
    mx, my = int(d.get("mouse_x", -1) or -1), int(d.get("mouse_y", -1) or -1)
    for tok in ev.split(","):                                   # human session: raw events
        p = tok.split(":")
        if len(p) != 3 or p[2] != "1":
            continue
        if p[0] == "mb" and p[1] in ("0", "1"):
            k = field_under(vis, mx, my)
            if k is not None and is_map_field(vis[k]):
                cell = cell_of_point(mx, my)
                return ("cell", CELL_BASE + (0 if p[1] == "0" else MAP_COLS * MAP_ROWS) + cell)
            if k is None:
                return ("dismiss", A_INDEX[DISMISS]) if (not vis and p[1] == "0") else ("noop", 0)   # a press on nothing
            if p[1] == "0":
                return "left", 1 + k
            return ("right", 1 + MAXF + k) if vis[k][4] == 12 else ("noop", 0)
        if p[0] == "k":
            a = key_action(p[1], vis)
            return ("key", a) if a is not None else ("noop", 0)          # keys the env has no action for (F10, F1...) = no decision
    return "noop", 0


def build(sessions, noop_keep, rng):
    X, Y, M, G = [], [], [], []
    stats = collections.Counter()
    for g, (sess, ftsv) in enumerate(sessions):
        sigs = read_fields_tsv(ftsv)
        prev_mx, prev_my, noop_i = 0, 0, 0
        hist = History()
        with open(sess, errors="replace") as fh:
            for line in fh:
                if line.startswith("#"):
                    continue
                d = dict(KV.findall(line))
                if d.get("exe") != "WZD" or not d.get("sig", "").isdigit():
                    continue
                vis, hidden = sigs.get(int(d["sig"]), ([], set()))
                pays = [int(v) for v in d.get("payload", "").split(",") if v.lstrip("-").isdigit()]   # aligned with the visible rows
                vis = [f[:6] + (pays[i] if i < len(pays) else 0,) for i, f in enumerate(vis)]
                vis, _order = canonical_order(vis)                 # the env's layout-invariant order; labels index into it
                kind, a = teacher_action(d, vis)
                stats[kind] += 1
                mx, my = int(d.get("mouse_x", 0) or 0), int(d.get("mouse_y", 0) or 0)
                oh, sid = screen_onehot(d.get("screen", "?"))
                try: turn_i = int(d.get("turn", 0) or 0)
                except ValueError: turn_i = 0
                hist.observe(turn_i, sid)                       # every tick updates the counters, like every env observation
                hist_feats = hist.features()                    # the history BEFORE this tick's action, as the env sees it
                if kind == "other":
                    prev_mx, prev_my = mx, my
                    continue
                if kind == "noop":
                    noop_i += 1
                    if noop_i % noop_keep:
                        prev_mx, prev_my = mx, my
                        continue
                base = []
                for k in MOM_OBS_KEYS_FIELD:
                    if k == "mouse_x": base.append(float(prev_mx))
                    elif k == "mouse_y": base.append(float(prev_my))
                    else:
                        try: base.append(float(d.get(k, 0) or 0))
                        except ValueError: base.append(0.0)
                try: stack_n = int(d.get("stack_n", 0) or 0)
                except ValueError: stack_n = 0
                m = action_mask_for(vis, hidden, sid, stack_n, MAXF)
                if not m[a]:
                    stats["masked-label"] += 1
                    prev_mx, prev_my = mx, my
                    continue
                X.append(np.asarray(base + extra_scalars(d) + oh + field_features(vis, MAXF) + cell_features(d.get("cells", "")) + hist_feats, dtype=np.float16))
                Y.append(a); M.append(m); G.append(g)
                hist.push(a, ACTIONS, vis)
                prev_mx, prev_my = mx, my
        print("  %s: rows so far %d (%s)" % (os.path.basename(os.path.dirname(sess)) + "/" + os.path.basename(sess), len(Y), dict(stats)), flush=True)
    return np.stack(X), np.asarray(Y, dtype=np.int64), np.stack(M), np.asarray(G, dtype=np.int32), stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--turtle", default=os.path.join(HERE, "..", "experiments", "runs", "exp35"))
    ap.add_argument("--human", default=os.path.join(HERE, "..", "experiments", "human"))
    ap.add_argument("--out", default=os.path.join(HERE, "..", "experiments", "bc", "field_dataset.npz"))
    ap.add_argument("--noop-keep", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0, help="first N turtle games only")
    ap.add_argument("--no-human", action="store_true", help="skip the human sessions (recorded before cells= existed)")
    ap.add_argument("--extra", action="append", default=[], help="more session dirs (session.txt + fields.tsv), e.g. Claude's mom_play.py games")   # /* CLAUDE 2026-12-09 */
    a = ap.parse_args()
    sessions = []
    for s in sorted(glob.glob(os.path.join(a.turtle, "**", "game_*_session.txt"), recursive=True)):
        f = s.replace("_session.txt", "_fields.tsv")
        if os.path.exists(f): sessions.append((s, f))
    if a.limit: sessions = sessions[:a.limit]
    n_turtle = len(sessions)
    for s in ([] if a.no_human else sorted(glob.glob(os.path.join(a.human, "*", "session.txt")))):
        f = os.path.join(os.path.dirname(s), "fields.tsv")
        if os.path.exists(f): sessions.append((s, f))
    for d in a.extra:                                                   # /* CLAUDE 2026-12-09 */ mom_play.py recordings (teacher=claude)
        for s in sorted(glob.glob(os.path.join(d, "session.txt"))) + sorted(glob.glob(os.path.join(d, "*", "session.txt"))):
            f = os.path.join(os.path.dirname(s), "fields.tsv")
            if os.path.exists(f) and (s, f) not in sessions: sessions.append((s, f))
    print("sessions: %d turtle + %d human/extra" % (n_turtle, len(sessions) - n_turtle), flush=True)
    X, Y, M, G, stats = build(sessions, a.noop_keep, np.random.default_rng(0))
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    np.savez_compressed(a.out, X=X, Y=Y, M=M, G=G, n_turtle=n_turtle)
    with open(a.out.replace(".npz", ".json"), "w") as fh:
        json.dump({"actions": ACTIONS, "obs_keys": MOM_OBS_KEYS_FIELD, "screens": DEFAULT_SCREENS, "maxf": MAXF, "field_feats": FIELD_FEATS,
                   "noop_keep": a.noop_keep, "sessions": [s for s, _ in sessions], "stats": dict(stats)}, fh, indent=1)
    cnt = collections.Counter(Y.tolist())
    print("rows %d, obs dim %d, actions %d; label counts: noop %d, left %d, right %d, keys %d; dropped: %s" % (
        len(Y), X.shape[1], len(ACTIONS), cnt.get(0, 0), sum(v for k, v in cnt.items() if 1 <= k <= MAXF),
        sum(v for k, v in cnt.items() if MAXF < k <= 2 * MAXF), sum(v for k, v in cnt.items() if k > 2 * MAXF),
        {k: v for k, v in stats.items() if k in ("other", "masked-label")}), flush=True)
    print("-> %s" % a.out)


if __name__ == "__main__":
    main()
