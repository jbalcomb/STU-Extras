#!/usr/bin/env python3
"""og-session-report.py - per-turn, per-screen and per-input report of ONE recorded session (human or autopilot).

Reads <dir>/session.txt and <dir>/fields.tsv (dosbox-session v1 with sig=), cuts the garbage tail written after
WIZARDS.EXE chains back to MAGIC.EXE (the turn can never decrease), joins every mouse press to the smallest field
under the pointer in that tick's signature, names fields with Auto-MoM/og-input-names.tsv, and writes
<dir>/report-turns.tsv, report-screens.tsv, report-presses.tsv, report-keys.tsv, report-events.tsv and report.md.
Usage: og-session-report.py experiments/human/<stamp> [--names ../Auto-MoM/og-input-names.tsv]
Powered by Claude."""
import argparse, collections, csv, importlib.util, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
KV = re.compile(r"(\w+)=(\S*)")
TURN_KEYS = ("gold", "mana", "fame", "h_cities", "h_units", "tax", "cap_garrison", "cap_cons", "cap_pop", "cap_food", "food", "stack_n")
NEXT_TURN = (248, 175, 313, 199)
KEYCODE = {"esc": 27, "enter": 13, "kpenter": 13, "space": 32}


def load_catalogue_helpers():
    """Import key_of/load_names/annotate from og-catalogue.py (hyphenated name, so importlib). Powered by Claude."""
    spec = importlib.util.spec_from_file_location("og_catalogue", os.path.join(HERE, "og-catalogue.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read_fields(path):
    """fields.tsv -> {sig: (screen, [(x1,y1,x2,y2,type,hk,vis), ...])}. Powered by Claude."""
    sigs = {}
    with open(path) as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            sid = int(r["sig"])
            ent = sigs.setdefault(sid, (r["screen"], []))
            if r["x1"] == "":
                continue
            v = [int(r[k]) for k in ("x1", "y1", "x2", "y2", "type", "hotkey", "vis")]
            v[5] &= 0xFF                # the hotkey is a byte; the old recorder read a word
            ent[1].append(tuple(v))
    return sigs


def read_session(path):
    """session.txt -> list of dict rows, cut at the first WZD row whose turn is below the running maximum. Powered by Claude."""
    rows, max_turn = [], -1
    with open(path, errors="replace") as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            d = dict(KV.findall(line))
            if d.get("exe") == "WZD" and "turn" in d:
                try:
                    tn = int(d["turn"])
                except ValueError:
                    continue
                if tn < max_turn:
                    break           # WIZARDS.EXE has exited; the DGROUP now belongs to MAGIC.EXE
                max_turn = max(max_turn, tn)
            rows.append(d)
    return rows


def field_under(sigs, sid, mx, my):
    """Smallest field of signature sid containing (mx,my), or None. Powered by Claude."""
    best = None
    for f in sigs.get(sid, ("", []))[1]:
        x1, y1, x2, y2 = f[:4]
        if x1 <= mx <= x2 and y1 <= my <= y2:
            area = (x2 - x1 + 1) * (y2 - y1 + 1)
            if best is None or area < best[0]:
                best = (area, f)
    return best[1] if best else None


def field_by_hotkey(sigs, sid, code):
    """First field of signature sid whose hotkey is code (letters are matched upper-case). Powered by Claude."""
    for f in sigs.get(sid, ("", []))[1]:
        if f[5] == code:
            return f
    return None


def ints(d, keys):
    out = {}
    for k in keys:
        try:
            out[k] = int(d[k])
        except (KeyError, ValueError):
            out[k] = None
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--names", default=os.path.join(HERE, "..", "Auto-MoM", "og-input-names.tsv"))
    a = ap.parse_args()
    cat = load_catalogue_helpers()
    rules = cat.load_names(a.names)
    sigs = read_fields(os.path.join(a.dir, "fields.tsv"))
    rows = read_session(os.path.join(a.dir, "session.txt"))
    wzd = [r for r in rows if r.get("exe") == "WZD" and r.get("turn", "").lstrip("-").isdigit()]

    def name_of(screen, f):
        n, _ = cat.annotate((screen, f[0], f[1], f[2], f[3], f[4], f[5]), rules)
        return n

    # ---- per-turn table -------------------------------------------------------------------------------------
    turns = collections.OrderedDict()
    prev_screen, prev_turn = None, None
    presses, keys, events = collections.Counter(), collections.Counter(), []
    press_first = {}
    advance_by = collections.Counter()
    last_input = None                   # (kind, detail) of the most recent input event, for the turn-advance check
    for r in wzd:
        tn = int(r["turn"]); screen = r.get("screen", "?")
        T = turns.get(tn)
        if T is None:
            T = turns[tn] = {"turn": tn, "F0": int(r["F"]), "F1": int(r["F"]), "screens": collections.Counter(), "combats": 0,
                             "left": 0, "right": 0, "keys": 0, **ints(r, TURN_KEYS)}
            if prev_turn is not None:
                advance_by[last_input[0] if last_input else "none"] += 1
                P = turns[prev_turn]
                for k in ("h_cities", "tax", "fame"):
                    if T[k] is not None and P[k] is not None and T[k] != P[k]:
                        events.append((tn, k, "%d -> %d" % (P[k], T[k])))
        T["F1"] = int(r["F"])
        T["screens"][screen] += 1
        if screen == "Combat" and prev_screen != "Combat":
            T["combats"] += 1
        # decision-variable changes inside the turn
        cur = ints(r, ("gold", "mana", "tax", "h_cities", "h_units"))
        if prev_turn == tn:
            for k, thr in (("gold", 40), ("mana", 30)):
                if cur[k] is not None and T.get("_" + k) is not None and T["_" + k] - cur[k] >= thr:
                    events.append((tn, "%s spent" % k, "%d -> %d on %s" % (T["_" + k], cur[k], screen)))
        for k in ("gold", "mana", "tax", "h_cities"):
            if cur[k] is not None:
                T["_" + k] = cur[k]
        # input events of this tick (pointer written at tick end = where the press landed)
        ev = r.get("ev", ""); act = r.get("act", "-")
        sid = int(r["sig"]) if r.get("sig", "").isdigit() else None
        mx, my = ints(r, ("mouse_x", "mouse_y")).values()
        kinds = []
        if act.startswith("click"): kinds.append("left")
        elif act.startswith("rclick"): kinds.append("right")
        else:
            if "mb:0:1" in ev: kinds.append("left")
            if "mb:1:1" in ev: kinds.append("right")
        for kind in kinds:
            T[kind] += 1
            f = field_under(sigs, sid, mx, my) if sid is not None and mx is not None else None
            if f is None:
                key = (screen, "-", "-", "-", "-", "-", "-", "(no field under pointer %d,%d)" % (mx, my))
            else:
                key = (screen, f[0], f[1], f[2], f[3], f[4], f[5], name_of(screen, f))
            presses[(key, kind)] += 1
            press_first.setdefault(key, tn)
            if kind == "left" and screen == "Overland" and f and f[:4] == NEXT_TURN:
                last_input = ("click Next Turn", tn)
            else:
                last_input = ("%s %s" % (kind, key[7] or "%d,%d,%d,%d" % key[1:5]), tn)
        for tok in ev.split(","):
            p = tok.split(":")
            if len(p) == 3 and p[0] == "k" and p[2] == "1":
                T["keys"] += 1
                code = KEYCODE.get(p[1], ord(p[1].upper()) if len(p[1]) == 1 else None)
                f = field_by_hotkey(sigs, sid, code) if (sid is not None and code is not None) else None
                nm = name_of(screen, f) if f else ""
                keys[(screen, p[1], nm)] += 1
                last_input = ("key N", tn) if (p[1] == "n" and screen == "Overland") else ("key %s" % p[1], tn)
        prev_screen, prev_turn = screen, tn

    # ---- outputs --------------------------------------------------------------------------------------------
    out = lambda n: os.path.join(a.dir, n)
    with open(out("report-turns.tsv"), "w") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["turn", "F0", "ticks", "secs"] + list(TURN_KEYS) + ["combats", "left", "right", "keys", "screens"])
        for tn, T in turns.items():
            w.writerow([tn, T["F0"], T["F1"] - T["F0"] + 1, "%.1f" % ((T["F1"] - T["F0"] + 1) / 10.0)] + [T[k] for k in TURN_KEYS]
                       + [T["combats"], T["left"], T["right"], T["keys"], " ".join("%s:%d" % kv for kv in T["screens"].most_common())])
    scr = collections.Counter(); scr_first = {}; scr_visits = collections.Counter()
    prev = None
    for r in wzd:
        s = r.get("screen", "?"); scr[s] += 1; scr_first.setdefault(s, int(r["turn"]))
        if s != prev: scr_visits[s] += 1
        prev = s
    with open(out("report-screens.tsv"), "w") as fh:
        w = csv.writer(fh, delimiter="\t"); w.writerow(["screen", "ticks", "secs", "visits", "first_turn"])
        for s, n in scr.most_common():
            w.writerow([s, n, "%.1f" % (n / 10.0), scr_visits[s], scr_first[s]])
    with open(out("report-presses.tsv"), "w") as fh:
        w = csv.writer(fh, delimiter="\t"); w.writerow(["screen", "x1", "y1", "x2", "y2", "type", "hotkey", "name", "left", "right", "first_turn"])
        agg = collections.defaultdict(lambda: [0, 0])
        for (key, kind), n in presses.items():
            agg[key][0 if kind == "left" else 1] += n
        for key, (l, rr) in sorted(agg.items(), key=lambda kv: -(kv[1][0] + kv[1][1])):
            w.writerow(list(key) + [l, rr, press_first[key]])
    with open(out("report-keys.tsv"), "w") as fh:
        w = csv.writer(fh, delimiter="\t"); w.writerow(["screen", "key", "field_name", "presses"])
        for (s, k, nm), n in keys.most_common():
            w.writerow([s, k, nm, n])
    with open(out("report-events.tsv"), "w") as fh:
        w = csv.writer(fh, delimiter="\t"); w.writerow(["turn", "event", "detail"])
        for e in events:
            w.writerow(e)

    # ---- markdown summary -------------------------------------------------------------------------------------
    T0, T1 = next(iter(turns.values())), list(turns.values())[-1]
    total_ticks = sum(t["F1"] - t["F0"] + 1 for t in turns.values())
    L = ["# Session report: %s" % os.path.basename(os.path.normpath(a.dir)), "",
         "Rows %d (WIZARDS.EXE rows %d, cut at the MAGIC.EXE chain-back), turns %d..%d, %.1f min of game ticks, %d signatures."
         % (len(rows), len(wzd), T0["turn"], T1["turn"], total_ticks / 600.0, len(sigs)), "",
         "Presses: left %d, right %d, keys %d. Turn advances: %s." % (
             sum(t["left"] for t in turns.values()), sum(t["right"] for t in turns.values()), sum(t["keys"] for t in turns.values()),
             ", ".join("%s %d" % kv for kv in advance_by.most_common())), "",
         "## Screens (ticks of 100 ms, visits = entries)", "", "| screen | min | visits | first turn |", "|---|---|---|---|"]
    for s, n in scr.most_common():
        L.append("| %s | %.1f | %d | %d |" % (s, n / 600.0, scr_visits[s], scr_first[s]))
    L += ["", "## Timeline every 10 turns", "", "| turn | secs | gold | mana | fame | cities | units | tax | cap gar | cap pop | combats | L/R/keys |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for tn, T in turns.items():
        if tn % 10 == 0 or tn == T1["turn"]:
            L.append("| %d | %.0f | %s | %s | %s | %s | %s | %s | %s | %s | %d | %d/%d/%d |" % (
                tn, (T["F1"] - T["F0"] + 1) / 10.0, T["gold"], T["mana"], T["fame"], T["h_cities"], T["h_units"], T["tax"],
                T["cap_garrison"], T["cap_pop"], T["combats"], T["left"], T["right"], T["keys"]))
    L += ["", "## Events (turn-to-turn changes of cities, tax and fame; gold/mana drops of 40/30 or more within a turn)", "", "| turn | event | detail |", "|---|---|---|"]
    for e in events:
        L.append("| %d | %s | %s |" % e)
    L += ["", "## Most pressed fields (left+right)", "", "| screen | rect | name | left | right | first turn |", "|---|---|---|---|---|---|"]
    agg2 = collections.defaultdict(lambda: [0, 0])
    for (key, kind), n in presses.items():
        agg2[key][0 if kind == "left" else 1] += n
    for key, (l, rr) in sorted(agg2.items(), key=lambda kv: -(kv[1][0] + kv[1][1]))[:40]:
        hk = key[6]
        hkc = ("'%s'" % chr(hk)) if isinstance(hk, int) and 32 <= hk < 127 else str(hk)
        L.append("| %s | %s,%s-%s,%s t%s hk %s | %s | %d | %d | %d |" % (key[0], key[1], key[2], key[3], key[4], key[5], hkc, key[7], l, rr, press_first[key]))
    L += ["", "## Keys by screen", "", "| screen | key | field | presses |", "|---|---|---|---|"]
    for (s, k, nm), n in keys.most_common(40):
        L.append("| %s | %s | %s | %d |" % (s, k, nm, n))
    with open(out("report.md"), "w") as fh:
        fh.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
