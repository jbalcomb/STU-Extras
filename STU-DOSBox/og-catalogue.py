#!/usr/bin/env python3
"""og-catalogue.py -- the catalogue of OG Master of Magic inputs (Boss, 2026-12-08).

Every input the autopilot can give is a FIELD the game registered: a rectangle on the 320x200 screen with a
type and a hotkey (fields_count E8A2, p_fields E8AC, 38-byte records). This script merges every field ever
seen into one table with the screen it belongs to, the rectangle (x1,y1)-(x2,y2) in screen pixels, the
centre (cx,cy) = floor((x1+x2)/2), floor((y1+y2)/2) (the point the autopilot presses, and the simplest action
representation for the RL model), type, hotkey, how often it was seen and pressed, and a name / meaning /
hazard / source from the hand-maintained Auto-MoM/og-input-names.tsv.

Inputs (all optional, globbed under --runs):
  game_N_signatures.log   legacy: every new screen signature with its visible fields (all runs since exp7)
  game_N_fields.tsv       OG_RECORD: the per-game field catalogue (signature id -> fields, hidden ones too)
  game_N_session.txt      OG_RECORD: presses (act=click_OG.f.. / rclick_OG.f.. with mouse_x/y) joined to the
                          field under the pointer in that tick's signature (needs sig= on the line, exp35+)
  --extra FILE            probe logs in the signatures.log format ([LUA] prefix stripped)
Outputs: Auto-MoM/og-input-catalogue.tsv and Auto-MoM/OG-INPUT-CATALOGUE.md.
Powered by Claude.
"""
import argparse, collections, csv, glob, os, re, sys

HDR = re.compile(r"^(?:\[LUA\] )?# tick=(\d+) turn=(-?\d+) screen=([^\s(]+)(?:\(([^)]*)\))? fields=(\d+)(?: action=(.*))?$")
ROW = re.compile(r"^(?:\[LUA\] )?\s+\(\s*(-?\d+),\s*(-?\d+)\)-\(\s*(-?\d+),\s*(-?\d+)\) type=\s*(-?\d+) hotkey=\s*(\d+)")


def key_of(screen, x1, y1, x2, y2, t, hk):
    return (screen, int(x1), int(y1), int(x2), int(y2), int(t), int(hk) & 0xFF)   # hotkey is a byte; +0x25 is another record byte


class Cat(object):
    def __init__(self):
        self.fields = {}            # key -> dict(games=set, sigs=set, first=str, vis=int)
        self.sig_count = collections.Counter()   # screen -> distinct signatures

    def add(self, key, game, sig, first, vis=1):
        f = self.fields.get(key)
        if f is None:
            f = self.fields[key] = {"games": set(), "sigs": set(), "first": first, "vis": vis, "left": 0, "right": 0}
        f["games"].add(game); f["sigs"].add(sig)
        if vis: f["vis"] = 1


def parse_signatures(path, cat, game):
    """Legacy signatures.log / probe log: header + field rows; one signature per header."""
    screen, rows, first = None, [], None
    def flush():
        if screen is None: return
        sig = (screen,) + tuple(rows)
        for r in rows:
            cat.add(key_of(screen, *r), game, sig, first)
        cat.sig_count[screen] += 0
    with open(path, errors="replace") as fh:
        for line in fh:
            m = HDR.match(line.rstrip("\n"))
            if m:
                flush()
                screen, rows = m.group(3), []
                first = "%s tick %s turn %s" % (game, m.group(1), m.group(2))
                continue
            m = ROW.match(line)
            if m and screen is not None:
                rows.append(tuple(int(v) for v in m.groups()))
    flush()


def parse_fields_tsv(path, cat, game):
    """OG_RECORD fields.tsv: sig n idx x1 y1 x2 y2 cx cy type hotkey vis screen first_tick first_turn.
    Returns {sig id: (screen, [(x1,y1,x2,y2,t,hk,vis), ...])} for the press join."""
    sigs = collections.defaultdict(lambda: [None, []])
    with open(path) as fh:
        rd = csv.DictReader(fh, delimiter="\t")
        for r in rd:
            if not r.get("x1"): continue
            sid = int(r["sig"]); sigs[sid][0] = r["screen"]
            sigs[sid][1].append((int(r["x1"]), int(r["y1"]), int(r["x2"]), int(r["y2"]), int(r["type"]), int(r["hotkey"]) & 0xFF, int(r["vis"])))
    for sid, (screen, rows) in sigs.items():
        sig = (screen,) + tuple(rows)
        for (x1, y1, x2, y2, t, hk, vis) in rows:
            cat.add(key_of(screen, x1, y1, x2, y2, t, hk), game, sig, "%s tick ? (fields.tsv sig %d)" % (game, sid), vis)
    return {sid: (v[0], v[1]) for sid, v in sigs.items()}


KV = re.compile(r"(\w+)=(\S*)")


def join_presses(session, sigs, cat):
    """Each press -> the SMALLEST field of that tick's signature containing the pointer. A press is the autopilot's
    act=click/rclick label, or for a human session a mouse-button-down event in ev= (mb:0:1 left, mb:1:1 right)."""
    with open(session, errors="replace") as fh:
        for line in fh:
            if " sig=" not in line or ("mb:" not in line and "act=click" not in line and "act=rclick" not in line):
                continue
            d = dict(KV.findall(line))
            act, ev = d.get("act", "-"), d.get("ev", "")
            kinds = []
            if act.startswith("click"): kinds.append("left")
            elif act.startswith("rclick"): kinds.append("right")
            else:
                if "mb:0:1" in ev: kinds.append("left")
                if "mb:1:1" in ev: kinds.append("right")
            if not kinds: continue
            try:
                sid, mx, my = int(d["sig"]), int(d["mouse_x"]), int(d["mouse_y"])
            except (KeyError, ValueError):
                continue
            if sid not in sigs: continue
            best = None
            for (x1, y1, x2, y2, t, hk, vis) in sigs[sid][1]:
                if x1 <= mx <= x2 and y1 <= my <= y2:
                    area = (x2 - x1 + 1) * (y2 - y1 + 1)
                    if best is None or area < best[0]: best = (area, (x1, y1, x2, y2, t, hk))
            if best:
                f = cat.fields.get(key_of(sigs[sid][0], *best[1]))
                if f:
                    for k in kinds: f[k] += 1


def load_names(path):
    rules = []
    if not os.path.exists(path): return rules
    with open(path) as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            rules.append(r)
    return rules


def formula_name(screen, x1, y1, x2, y2, t, hk, rule):
    v = rule["value"]
    if v == "unit_slot" and screen == "Overland" and (x1 - 246) % 23 == 0 and (y1 - 78) % 29 == 0 and x2 - x1 == 21 and y2 - y1 == 27:
        s = (x1 - 246) // 23 + 3 * ((y1 - 78) // 29)
        return "Unit window slot %d" % s if 0 <= s < 9 else None
    if v == "garrison_slot" and screen == "City" and (x1 - 214) % 20 == 0 and (y1 - 101) % 17 == 0 and x2 - x1 == 16 and y2 - y1 == 14:
        return "Garrison slot c%d r%d" % ((x1 - 214) // 20, (y1 - 101) // 17)
    if v == "citizen" and screen == "City" and y1 == 27 and y2 == 41:
        return "Citizen figure (x %d)" % x1
    if v == "prod_row" and screen == "Production" and (y1 - 52) % 8 == 0 and y2 - y1 == 7 and 52 <= y1 <= 150:
        return "Production item row %d" % ((y1 - 52) // 8)
    if v == "build_row" and screen == "Production" and x1 == 0 and x2 == 73 and (y1 - 32) % 14 == 0 and y2 - y1 == 10 and t == 7:
        return "Buildings list row %d" % ((y1 - 32) // 14)
    if v == "unit_row" and screen == "Production" and x1 == 240 and x2 == 313 and (y1 - 4) % 14 == 0 and y2 - y1 == 10 and t == 7:
        return "Units list row %d" % ((y1 - 4) // 14)
    if v == "advisor_row" and screen == "Advisor" and x1 == 101 and x2 == 215 and (y1 - 39) % 14 == 0 and y2 - y1 == 13:
        i = (y1 - 39) // 14
        names = ["Surveyor", "Cartographer", "Apprentice", "Historian", "Astrologer", "Chancellor", "Tax Collector", "Grand Vizier", "Mirror"]
        if 0 <= i <= 8: return "Advisors list row %d (%s, inferred)" % (i, names[i])
    if v == "game_row" and screen == "Overland" and x1 == 43 and x2 == 303 and (y1 - 47) % 15 == 0 and y2 - y1 == 9 and t == 11:
        return "Game menu row %d" % ((y1 - 47) // 15)
    if v == "game_btn" and screen == "Overland" and y1 == 171 and y2 == 184 and x1 in (43, 83, 122, 172, 231):
        return "Game menu button %d" % ((43, 83, 122, 172, 231).index(x1))
    if v == "offscreen" and x1 == 500 and y1 == 500 and x2 == 500 and y2 == 500:
        c = chr(hk) if 32 <= hk < 127 else ("Esc" if hk == 27 else "code %d" % hk)
        return "Off-screen hotkey field (%s)" % c
    if v == "tax_row" and screen == "Advisor" and x1 == 93 and x2 == 224 and (y1 - 53) % 14 == 0 and y2 - y1 == 13:
        i = (y1 - 53) // 14
        if 0 <= i <= 6: return "Tax rate row %d (%g gold/pop)" % (i, i * 0.5)
    return None


# screen -> ReMoM source files that register its fields (Production is a popup over the City screen, so City's fields stay)
SCREEN_FILES = {
    "Overland": ("MainScr.c", "MainScr_Maps.c", "NEXTTURN.c", "SETTLE.c", "HIRE.c", "EVENTS.c", "REPORT.c", "Explore.c", "UnitMove.c", "MovePath.c", "MOM_SCR.c", "OverSpel.c"),
    "City": ("CityScr.c",), "Production": ("ProdScr.c", "CityScr.c"), "Combat": ("Combat.c", "CMBMAGIC.c", "COMBINIT.c"),
    "Surveyor": ("Surveyor.c",), "Advisor": ("AdvsrScr.c",), "Magic": ("MagicScr.c",), "Spellbook": ("SBookScr.c", "Spellbook.c"),
    "SpellCasting": ("SCastScr.c", "OverSpel.c"), "Cities": ("CityList.c",), "Armies": ("ArmyList.c", "UnitList.c"),
    "Diplomacy": ("DIPLOMAC.c", "DIPLODEF.c"), "NpcDiplomacy": ("DIPLOMAC.c", "DIPLODEF.c"), "RoadBuild": ("Roads.c",),
    "Outpost": ("Outpost.c",), "Mirror": ("WIZVIEW.c",), "EnemyCity": ("City_ovr55.c", "CityScr.c"), "HallOfFame": ("SCORE.c",),
}


def load_remom(path):
    """Auto-MoM/remom-fields.tsv (og-remom-fields.py): registrations with literal coordinates, by (file, x, y)."""
    by_xy = collections.defaultdict(list)
    if not os.path.exists(path): return by_xy
    with open(path) as fh:
        for r in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r["x"] == "" or r["y"] == "":
                if r["kind"] == "Multi_Hot_Key" and r["hk"] != "": by_xy[(r["file"], 500, 500)].append(r)
                continue
            by_xy[(r["file"], int(r["x"]), int(r["y"]))].append(r)
    return by_xy


def remom_match(key, by_xy):
    """ReMoM registration for a catalogue field: same screen source file, same x1,y1 (and x2,y2 for hidden fields), same
    hotkey when the source gives one. Returns (name, citation) or (\"\", \"\")."""
    screen, x1, y1, x2, y2, t, hk = key
    files = SCREEN_FILES.get(screen, ())
    best = None
    for f in files or sorted(set(k[0] for k in by_xy)):
        for r in by_xy.get((f, x1, y1), ()):
            if r["hk"] != "" and int(r["hk"]) != hk: continue
            if r["kind"] == "Hidden" and r["x2"] != "" and r["y2"] != "" and (int(r["x2"]), int(r["y2"])) != (x2, y2): continue
            score = (r["hk"] != "", bool(r["label"]), bool(r["var"]))
            if best is None or score > best[0]: best = (score, r)
    if best is None: return "", ""
    r = best[1]
    name = r["label"] or r["var"].lstrip("_") or ("%s field" % r["kind"].lower())
    return name, "ReMoM %s:%s %s" % (r["file"], r["line"], r["var"] or r["kind"])


def annotate(key, rules):
    """Priority: exact rectangle > formula > hotkey > point (a point rule must not steal a field that has an exact
    rectangle row, e.g. Patrol's point lies inside the Next Turn rectangle). Within a level, file order."""
    screen, x1, y1, x2, y2, t, hk = key
    found = {}
    for r in rules:
        if r["screen"] not in ("*", screen): continue
        m, v = r["match"], r["value"]
        if m == "rect" and "rect" not in found and [int(a) for a in v.split(",")] == [x1, y1, x2, y2]:
            found["rect"] = (r["name"], r)
        elif m == "formula" and "formula" not in found:
            n = formula_name(screen, x1, y1, x2, y2, t, hk, r)
            if n: found["formula"] = (n, r)
        elif m == "hk" and "hk" not in found and hk != 0 and int(v) == hk:
            found["hk"] = (r["name"], r)
        elif m == "point" and "point" not in found:
            px, py = [int(a) for a in v.split(",")]
            if x1 <= px <= x2 and y1 <= py <= y2 and (x2 - x1) * (y2 - y1) < 4000:
                found["point"] = (r["name"], r)
    for level in ("rect", "formula", "hk", "point"):
        if level in found: return found[level]
    return "", None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", default="STU-DOSBox/experiments/runs")
    ap.add_argument("--extra", action="append", default=[], help="probe logs in signatures.log format")
    ap.add_argument("--names", default="Auto-MoM/og-input-names.tsv")
    ap.add_argument("--tsv", default="Auto-MoM/og-input-catalogue.tsv")
    ap.add_argument("--md", default="Auto-MoM/OG-INPUT-CATALOGUE.md")
    ap.add_argument("--remom", default="Auto-MoM/remom-fields.tsv", help="og-remom-fields.py output: names from the ReMoM sources")
    args = ap.parse_args()
    cat = Cat()
    sig_logs = sorted(glob.glob(os.path.join(args.runs, "**", "game_*_signatures.log"), recursive=True))
    for p in sig_logs: parse_signatures(p, cat, os.path.relpath(p, args.runs))
    for p in args.extra: parse_signatures(p, cat, os.path.basename(p))
    ftsv = sorted(glob.glob(os.path.join(args.runs, "**", "game_*_fields.tsv"), recursive=True)) + sorted(glob.glob(os.path.join(args.runs, "..", "human", "*", "fields.tsv")))   # + human play-throughs
    for p in ftsv:
        sigs = parse_fields_tsv(p, cat, os.path.relpath(p, args.runs))
        sess = p.replace("_fields.tsv", "_session.txt") if p.endswith("_fields.tsv") else p.replace("fields.tsv", "session.txt")
        if os.path.exists(sess): join_presses(sess, sigs, cat)
    # distinct signatures per screen (from all sources)
    per_screen_sigs = collections.defaultdict(set)
    for key, f in cat.fields.items():
        for s in f["sigs"]: per_screen_sigs[key[0]].add(s)
    rules = load_names(args.names)
    remom = load_remom(args.remom)
    rows = []
    for i, key in enumerate(sorted(cat.fields, key=lambda k: (k[0], k[2], k[1], k[3], k[4], k[5], k[6]))):
        screen, x1, y1, x2, y2, t, hk = key; f = cat.fields[key]
        name, rule = annotate(key, rules)
        rname, cite = remom_match(key, remom)
        source = rule["source"] if rule else ""
        if cite: source = (source + "; " if source else "") + cite
        if not name and rname: name = rname + " (ReMoM)"
        rows.append(dict(id=i + 1, screen=screen, x1=x1, y1=y1, x2=x2, y2=y2, w=x2 - x1 + 1, h=y2 - y1 + 1,
                         cx=(x1 + x2) // 2, cy=(y1 + y2) // 2, type=t, hotkey=hk, hk_char=chr(hk) if 32 <= hk < 127 else ("Esc" if hk == 27 else ""),
                         vis=f["vis"], name=name, meaning=rule["meaning"] if rule else "", hazard=rule["hazard"] if rule else "",
                         source=source, games_seen=len(f["games"]), sigs_seen=len(f["sigs"]),
                         pressed_left=f["left"], pressed_right=f["right"], first_seen=f["first"]))
    cols = ["id", "screen", "x1", "y1", "x2", "y2", "w", "h", "cx", "cy", "type", "hotkey", "hk_char", "vis", "name", "meaning", "hazard", "source",
            "games_seen", "sigs_seen", "pressed_left", "pressed_right", "first_seen"]
    with open(args.tsv, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t"); w.writeheader(); w.writerows(rows)
    # Markdown
    out = []
    out.append("# OG Master of Magic: catalogue of inputs (fields)\n")
    out.append("Every input the game accepts on a screen is a **field** it registers: a rectangle on the 320x200 screen with a type and a\n"
               "hotkey (`fields_count` E8A2, `p_fields` E8AC, 38-byte records; MoX `Input.c`). The autopilot acts by pressing the centre of a\n"
               "field; keys are used only where no field exists (direction keys, Esc-only modals, text entry). This catalogue merges every\n"
               "field seen in %d signature logs, %d recorded field tables and %d probe logs. Columns: rectangle `(x1,y1)-(x2,y2)` in screen\n"
               "pixels (inclusive), **centre** `floor((x1+x2)/2), floor((y1+y2)/2)` = the pressed point, type and hotkey as registered,\n"
               "games = distinct games the field appeared in, pressed L/R = autopilot presses joined to the field under the pointer\n"
               "(recorded sessions with `sig=` only). Names, meanings, hazards and sources come from `og-input-names.tsv`; a blank name\n"
               "means nobody has named the field yet. Generated by `STU-DOSBox/og-catalogue.py`; regenerate after every run.\n"
               % (len(sig_logs), len(ftsv), len(args.extra)))
    out.append("\n**Field types seen** (the registered `type` word; meanings beyond what the runs showed are not asserted): "
               + ", ".join("%d (%d fields)" % (t, n) for t, n in sorted(collections.Counter(r["type"] for r in rows).items())) + ".\n")
    out.append("\n**Coordinates for a policy:** the centre is enough to press a field; the rectangle is kept for hit-testing a recorded pointer.\n")
    screens = sorted(set(r["screen"] for r in rows), key=lambda s: -sum(1 for r in rows if r["screen"] == s))
    out.append("\n| Screen | fields | distinct signatures |\n|---|---|---|\n")
    for s in screens:
        out.append("| %s | %d | %d |\n" % (s, sum(1 for r in rows if r["screen"] == s), len(per_screen_sigs[s])))
    for s in screens:
        out.append("\n## %s\n\n| id | name | rect (x1,y1)-(x2,y2) | centre | type | hotkey | games | pressed L/R | meaning; hazard | source |\n|---|---|---|---|---|---|---|---|---|---|\n" % s)
        for r in rows:
            if r["screen"] != s: continue
            hk = ("%d %s" % (r["hotkey"], ("'" + r["hk_char"] + "'") if r["hk_char"] and r["hk_char"] != "Esc" else r["hk_char"])).strip() if r["hotkey"] else "-"
            mh = r["meaning"] + (("; **" + r["hazard"] + "**") if r["hazard"] else "")
            out.append("| %d | %s | (%d,%d)-(%d,%d) | %d,%d | %d | %s | %d | %d/%d | %s | %s |\n" % (
                r["id"], r["name"], r["x1"], r["y1"], r["x2"], r["y2"], r["cx"], r["cy"], r["type"], hk, r["games_seen"],
                r["pressed_left"], r["pressed_right"], mh.replace("|", "/"), r["source"].replace("|", "/")))
    with open(args.md, "w") as fh: fh.write("".join(out))
    named = sum(1 for r in rows if r["name"])
    print("catalogue: %d fields on %d screens (%d named) from %d signature logs, %d field tables, %d extra -> %s, %s"
          % (len(rows), len(screens), named, len(sig_logs), len(ftsv), len(args.extra), args.tsv, args.md))
    for s in screens: print("  %-14s %4d fields  %6d signatures" % (s, sum(1 for r in rows if r["screen"] == s), len(per_screen_sigs[s])))


if __name__ == "__main__":
    main()
