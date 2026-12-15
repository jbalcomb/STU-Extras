#!/usr/bin/env python3
"""mom_play.py -- macro-action player over the field-table Gym (mom-gym-env.lua v2): Claude's own game, on record.

A daemon holds the bridge to one headless DOSBox (the Lua exits when its agent disconnects, so the connection must
outlive the shell that gives each order); a client sends command lines over a Unix socket and prints the result.
Every game action is one env action (field:k, rfield:k, mcell:c,r, key:*, click:) and is written to a dosbox-session
v1 recording (session.txt + fields.tsv, teacher=claude) that field_dataset.py reads like the autopilot's and Boss's
games, plus decisions.tsv (step, turn, screen, command, action, note) for the human-readable account.

    mom_play.py serve --port 8660 --out ../experiments/claude-play/<ts> --cap <job>/cap &
    mom_play.py do "state"                     # print the decision state (no action)
    mom_play.py do "shot; note 'capital on a river'; prod Granary; ok; go 12"

Commands (";"-separated): state | shot | noop | tick N | press NAME|k | rpress NAME|k | key NAME | cell C,R |
rcell C,R | click X,Y | move DIR [N] (n ne e se s sw w nw) | done | wait | patrol | build | next | buy | change |
ok | cancel | esc | enter | dismiss | city C,R (right-press the cell) | prod ITEM (City screen: Change -> row -> OK) |
tax N (0..6, F7 Tax Collector) | go N (advance turns with the standing orders until turn N or a decision is needed) |
note TEXT | quit.
Powered by Claude."""
import argparse, glob, os, re, shutil, socket, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dosbox_bridge import DosBoxBridge                                  # noqa: E402
from mom_field_env import parse_fields, MAP_RECT, MAP_COLS, MAP_ROWS, CELL_CHARS, SETTLER_TYPES, OVERLAND_ID, COMBAT_ID   # noqa: E402

KV = re.compile(r"(\w+)=(\S*)")
# ReMoM MoX/src/MOM_DAT.h:594-628 (bt_*); the Production rows carry these ids as payloads
BUILDINGS = ("", "Trade Goods", "Housing", "Barracks", "Armory", "Fighters Guild", "Armorers Guild", "War College", "Smithy",
             "Stable", "Animists Guild", "Fantastic Stable", "Shipwrights Guild", "Ship Yard", "Maritime Guild", "Sawmill",
             "Library", "Sages Guild", "Oracle", "Alchemists Guild", "University", "Wizards Guild", "Shrine", "Temple",
             "Parthenon", "Cathedral", "Marketplace", "Bank", "Merchants Guild", "Granary", "Farmers Market", "Foresters Guild",
             "Builders Hall", "Mechanicians Guild", "Miners Guild", "City Walls")
# ReMoM MoM/src/UNITTYPE.h s_UNIT_TYPE rows in order (unit type id = row); 100 + id on the Production rows, 1000 + id in stack slots
UNITS = ("Dwarf Barbarian Sage Dervish Beastmaster Bard OrcWarrior Healer Huntress Thief Druid WarMonk WarriorMage Magician "
         "Assassin WindMage Ranger Draconian Witch GoldenOne Ninja Rogue Amazon Warlock Unknown Illusionist Swordsman Priestess "
         "Paladin BlackKnight ElvenArcher Knight Necromancer ChaosWarrior Chosen Trireme Galley Catapult Warship "
         "Spearmen Swordsmen Bowmen Cavalry Shaman Settlers Berserkers "                       # 39-45 Barbarian
         "Spearmen Swordsmen Halberdiers Bowmen Priests Magicians Engineers Settlers Centaurs Manticores Minotaurs "   # 46-56 Beastmen
         "Spearmen Swordsmen Halberdiers Cavalry Priests Settlers Nightblades Warlocks Nightmares "   # 57-65 Dark Elf
         "Spearmen Swordsmen Halberdiers Bowmen Shaman Magicians Engineers Settlers DoomDrakes AirShip "   # 66-75 Draconian
         "Swordsmen Halberdiers Engineers Settlers Hammerhands SteamCannon Golem "                 # 76-82 Dwarf (82 Settlers? see note)
         "Spearmen Swordsmen Halberdiers Bowmen Settlers WolfRiders "                              # 83-88 Gnoll
         "Spearmen Swordsmen Bowmen Shaman Settlers Slingers "                                     # 89-94 Halfling
         "Spearmen Swordsmen Halberdiers Cavalry Magicians Settlers Longbowmen ElvenLords Pegasai "   # 95-103 High Elf
         "Spearmen Swordsmen Bowmen Cavalry Priests Magicians Engineers Settlers Pikemen Paladins "   # 104-113 High Men
         "Spearmen Swordsmen Halberdiers Engineers Settlers StagBeetle "                           # 114-119 Klackon
         "Spearmen Swordsmen Halberdiers Javelineers Shaman Settlers DragonTurtle "                # 120-126 Lizardman
         "Spearmen Swordsmen Bowmen Priests Magicians Settlers Horsebowmen Pikemen Rangers Griffins "   # 127-136 Nomad
         "Spearmen Swordsmen Halberdiers Bowmen Cavalry Shaman Magicians Engineers Settlers WyvernRiders "   # 137-146 Orc
         "Spearmen Swordsmen Halberdiers Shaman Settlers WarTrolls WarMammoths "                   # 147-153 Troll
         "MagicSpirit HellHounds Gargoyles FireGiant FireElemental ChaosSpawn Chimera DoomBat Efreet Hydra GreatDrake "
         "Skeletons Ghouls NightStalker Werewolves Demon Wraiths ShadowDemons DeathKnights DemonLord Zombies "
         "Unicorns GuardianSpirit Angel ArchAngel WarBears Sprites Cockatrices Basilisk GiantSpiders StoneGiant Colossus "
         "Gorgons EarthElemental Behemoth GreatWyrm FloatingIsland PhantomBeast PhantomWarriors StormGiant AirElemental "
         "Djinn SkyDrake Nagas").split()
# The Dwarf block in UNITTYPE.h is Swordsmen(76) Halberdiers(77) Engineers(78) Hammerhands(79) SteamCannon(80) Golem(81) Settlers(82)
UNITS[76:83] = ["Swordsmen", "Halberdiers", "Engineers", "Hammerhands", "SteamCannon", "Golem", "Settlers"]

# Named fields (ReMoM registrations; Auto-MoM/og-input-names.tsv): (x1, y1) -> name
NAMES_XY = {(246, 176): "Done", (280, 176): "Patrol", (246, 186): "Wait", (280, 186): "Special",
            (248, 175): "NextTurn", (214, 188): "Buy", (247, 188): "Change", (286, 188): "OK",
            (99, 181): "Cancel", (172, 181): "OK", (285, 180): "Next", (265, 143): "Close"}
TOPBAR_HK = {71: "Game", 83: "Spells", 65: "Armies", 67: "Cities", 77: "Magic", 73: "Info", 80: "Plane"}
TOPBAR_X = {140: "Cities"}                                     # the Cities button registers without a hotkey
MOVE_DIRS = {"n": "kp8", "ne": "kp9", "e": "kp6", "se": "kp3", "s": "kp2", "sw": "kp1", "w": "kp4", "nw": "kp7"}
DISMISS_XY = (280, 65)
VERIFY = {"Done", "Patrol", "Wait", "NextTurn", "Buy", "Change", "OK", "Cancel", "Next", "Close", "Special"}   # presses that always change the screen when they land
SIMPLE = {"done": "Done", "wait": "Wait", "patrol": "Patrol", "build": "Special", "buy": "Buy", "change": "Change",
          "cancel": "Cancel", "ok": "OK", "next": "NextTurn"}


def pay_name(p):
    """Payload id -> what the player reads on the row / slot. Powered by Claude."""
    if p <= 0:
        return ""
    if p < 100:
        return BUILDINGS[p] if p < len(BUILDINGS) else "bld%d" % p
    if p < 1000:
        u = p - 100
        return UNITS[u] if u < len(UNITS) else "unit%d" % u
    u = p - 1000
    return UNITS[u] if u < len(UNITS) else "unit%d" % u


def field_name(f, k):
    """A visible field's name for the state print. Powered by Claude."""
    x1, y1, x2, y2, t, hk, pay = f
    if (x1, y1, x2, y2) == MAP_RECT and t == 12:
        return "Map"
    if y1 < 16 and hk in TOPBAR_HK:
        return TOPBAR_HK[hk]
    if y1 < 16 and x1 in TOPBAR_X:
        return TOPBAR_X[x1]
    if (x1, y1) in NAMES_XY:
        return NAMES_XY[(x1, y1)]
    if x2 - x1 == 21 and y2 - y1 == 27 and (x1 - 246) % 23 == 0 and (y1 - 78) % 29 == 0:
        return "Slot%d%s" % ((x1 - 246) // 23 + 3 * ((y1 - 78) // 29) + 1, (":" + pay_name(pay)) if pay else "")
    if x1 <= 0 and y1 <= 0 and x2 >= 319 and y2 >= 199:
        return "FullScreen"
    if pay:
        return "Row:" + pay_name(pay)
    if 32 <= hk < 127:
        return "hk:" + chr(hk)
    return "f%d" % k


class Player(object):
    """Bridge + recording + the macro vocabulary. Powered by Claude."""

    def __init__(self, port, out, cap, host="127.0.0.1"):
        self.out, self.cap = out, cap
        os.makedirs(os.path.join(out, "shots"), exist_ok=True)
        self.bridge = DosBoxBridge(host, port, connect_timeout=1800.0, recv_timeout=3600.0)
        self.step = 0; self.obs = {}; self.fields = []; self.hidden = set(); self.line = ""
        self.sigs = {}; self.note = ""
        self.sess = open(os.path.join(out, "session.txt"), "a")
        self.ftsv = open(os.path.join(out, "fields.tsv"), "a")
        self.dec = open(os.path.join(out, "decisions.tsv"), "a")
        if os.path.getsize(os.path.join(out, "fields.tsv")) == 0:
            self.sess.write("# dosbox-session v1 game=MasterOfMagic teacher=claude style=claude\n")
            self.ftsv.write("sig\tn\tidx\tx1\ty1\tx2\ty2\tcx\tcy\ttype\thotkey\tvis\tscreen\tfirst_tick\tfirst_turn\n")
            self.dec.write("step\tturn\tscreen\tcommand\taction\tnote\n")
        self.recv()

    # -- observation -------------------------------------------------------------------------------------------
    def recv(self):
        line = self.bridge.recv_obs()
        if line is None:
            raise RuntimeError("DOSBox closed the bridge")
        self.line = line
        self.obs = dict(KV.findall(line))
        self.fields = parse_fields(self.obs.get("fields", ""))
        self.hidden = set(int(v) for v in self.obs.get("hidden", "").split(",") if v.strip().isdigit())
        return line

    def n(self, k, d=0):
        try:
            return int(self.obs.get(k, d))
        except ValueError:
            return d

    def screen(self):
        return self.obs.get("sname", "?"), self.n("screen", -1)

    def sig_id(self):
        """fields.tsv signature id of the current field table (written once). Powered by Claude."""
        sname, _ = self.screen()
        key = (sname, tuple(f[:6] for f in self.fields), tuple(sorted(self.hidden)))
        sid = self.sigs.get(key)
        if sid is None:
            sid = len(self.sigs) + 1; self.sigs[key] = sid
            n = len(self.fields) + len(self.hidden)
            if not self.fields and not self.hidden:
                self.ftsv.write("%d\t0\t0\t\t\t\t\t\t\t\t\t\t%s\t%d\t%d\n" % (sid, sname, self.step, self.n("turn")))
            for i, f in enumerate(self.fields):
                self.ftsv.write("%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t1\t%s\t%d\t%d\n" % (
                    sid, n, i + 1, f[0], f[1], f[2], f[3], (f[0] + f[2]) // 2, (f[1] + f[3]) // 2, f[4], f[5], sname, self.step, self.n("turn")))
            for j, hk in enumerate(sorted(self.hidden)):
                self.ftsv.write("%d\t%d\t%d\t500\t500\t500\t500\t500\t500\t0\t%d\t0\t%s\t%d\t%d\n" % (sid, n, len(self.fields) + j + 1, hk, sname, self.step, self.n("turn")))
            self.ftsv.flush()
        return sid

    # -- acting --------------------------------------------------------------------------------------------------
    def act(self, action, alias, mx=0, my=0, command=""):
        """Send one env action; record the decision against the observation it was taken on. Powered by Claude."""
        sid = self.sig_id()
        sname, _ = self.screen()
        rec = re.sub(r" screen=-?\d+ sname=(\S+)", r" screen=\1", self.line)
        pays = ",".join(str(f[6]) for f in self.fields)
        self.sess.write("%s exe=WZD payload=%s mouse_x=%d mouse_y=%d act=%s mdx=0.000 mdy=0.000 ev= sig=%d\n" % (rec, pays, mx, my, alias, sid))
        self.dec.write("%d\t%d\t%s\t%s\t%s\t%s\n" % (self.step, self.n("turn"), sname, command, action, self.note))
        self.sess.flush(); self.dec.flush(); self.note = ""
        self.step += 1
        self.bridge.send_action(action)
        self.recv()

    def find(self, name):
        """Visible field index (1-based, table order) by name or number. Powered by Claude."""
        if name.isdigit():
            k = int(name)
            return k if 1 <= k <= len(self.fields) else None
        want = name.lower()
        for k, f in enumerate(self.fields, 1):
            if field_name(f, k).lower().split(":")[0] == want:
                return k
        for k, f in enumerate(self.fields, 1):
            if want in field_name(f, k).lower():
                return k
        return None

    def press(self, name, right=False, command=""):
        k = self.find(name)
        for _ in range(6):                                                  # screen transitions take a few ticks: wait for the field
            if k is not None or name.isdigit():
                break
            self.noop(); k = self.find(name)
        if k is None:
            return "no field %r on %s (fields: %s)" % (name, self.screen()[0], self.field_list())
        f = self.fields[k - 1]
        mx, my = (f[0] + f[2]) // 2, (f[1] + f[3]) // 2
        if f[0] <= 0 and f[1] <= 0 and f[2] >= 319 and f[3] >= 199:
            mx, my = DISMISS_XY
        fname = field_name(f, k)
        before = re.sub(r" mouse_[xy]=-?\d+", "", self.line)
        retries = 0
        for attempt in range(3):
            self.act(("rfield:%d" if right else "field:%d") % k, "%sclick_OG.f%d_%d_%d_%d" % ("r" if right else "", f[0], f[1], f[2], f[3]), mx, my, command or ("press " + name))
            if fname.split(":")[0] not in VERIFY:
                break
            if re.sub(r" mouse_[xy]=-?\d+", "", self.line) != before:
                break
            self.noop()                                                 # a dropped press (the first Patrol after a slot toggle was lost): retry
            if re.sub(r" mouse_[xy]=-?\d+", "", self.line) != before:
                break
            retries += 1
        return "%s %s%s -> %s" % ("rpress" if right else "press", fname, (" (retried %d)" % retries) if retries else "", self.where())

    def cell(self, c, r, right=False, command=""):
        if not (0 <= c < MAP_COLS and 0 <= r < MAP_ROWS):
            return "cell out of range"
        mx, my = MAP_RECT[0] + c * 20 + 10, MAP_RECT[1] + r * 18 + 9
        self.act(("rmcell:%d,%d" if right else "mcell:%d,%d") % (c, r), "%sclick_OG.f%d_%d_%d_%d" % ("r" if right else "", mx, my, mx, my), mx, my, command or "cell %d,%d" % (c, r))
        return "%scell %d,%d -> %s" % ("r" if right else "", c, r, self.where())

    def key(self, name, command=""):
        self.act("key:" + name, name, 0, 0, command or ("key " + name))
        return "key %s -> %s" % (name, self.where())

    def dismiss(self):
        self.act("click:%.3f,%.3f" % (DISMISS_XY[0] / 320.0, DISMISS_XY[1] / 200.0), "click_OG.f280_65_280_65", DISMISS_XY[0], DISMISS_XY[1], "dismiss")
        return "dismiss -> " + self.where()

    def noop(self):
        self.act("noop", "-", 0, 0, "noop")

    def shot(self):
        """Screenshot through the Lua (DOSBox capture), copied to out/shots/step_NNNN.png. Powered by Claude."""
        before = set(glob.glob(os.path.join(self.cap, "*.png")))
        self.act("shot", "-", 0, 0, "shot")
        dst = os.path.join(self.out, "shots", "step_%04d_t%03d.png" % (self.step, self.n("turn")))
        for _ in range(40):
            new = set(glob.glob(os.path.join(self.cap, "*.png"))) - before
            if new:
                time.sleep(0.3)
                shutil.copy(max(new, key=os.path.getmtime), dst)
                try:                                                    # x3 nearest-neighbour copy: the 320x200 frame is hard to read
                    from PIL import Image
                    im = Image.open(dst); big = dst.replace(".png", "_x3.png")
                    im.resize((im.width * 3, im.height * 3), Image.NEAREST).save(big); dst = big
                except Exception:
                    pass
                return "shot -> " + dst
            time.sleep(0.1)
        return "shot: no capture file appeared in " + self.cap

    # -- state ---------------------------------------------------------------------------------------------------
    def where(self):
        sname, sid = self.screen()
        return "turn %d %s(%d) nvis=%d gold=%d cities=%d units=%d stack=%d sel=%s/%d" % (
            self.n("turn"), sname, sid, len(self.fields), self.n("gold"), self.n("h_cities"), self.n("h_units"), self.n("stack_n"),
            pay_name(1000 + self.n("sel_type")) if self.n("sel_type") >= 0 else "-", self.n("sel_moves"))

    def field_list(self):
        return ", ".join("%d:%s" % (k, field_name(f, k)) for k, f in enumerate(self.fields, 1))

    def cells_map(self):
        s = self.obs.get("cells", "")
        rows = []
        for r in range(MAP_ROWS):
            row = ""
            for c in range(MAP_COLS):
                i = r * MAP_COLS + c
                v = CELL_CHARS.index(s[i]) if i < len(s) and s[i] in CELL_CHARS else 0
                ch = "." if v & 1 else " "                              # explored
                if v & 16: ch = "e"                                     # other units
                if v & 8: ch = "u"                                      # own units
                if v & 4: ch = "X"                                      # other city
                if v & 2: ch = "@" if v & 8 else "#"                    # own city (with own units: @)
                if v & 32: ch = "*"                                     # the presented stack
                row += ch
            rows.append("%d|%s|" % (r, row))
        return "\n".join(["  " + "".join(str(c) for c in range(MAP_COLS))] + rows)

    def state(self):
        o = self.n
        lines = [self.where(),
                 "mana=%d fame=%d food=%d tax=%d cap_pop=%d cap_food=%d cap_cons=%s cap_garrison=%d aum=%d defeated=%d" % (
                     o("mana"), o("fame"), o("food"), o("tax"), o("cap_pop"), o("cap_food"), pay_name(o("cap_cons")) or o("cap_cons"), o("cap_garrison"), o("aum"), o("defeated")),
                 "fields: " + self.field_list(),
                 "hidden hotkeys: " + ",".join(chr(h) if 32 <= h < 127 else str(h) for h in sorted(self.hidden)),
                 self.cells_map()]
        return "\n".join(lines)

    # -- stack slots (verified by screenshot: a slot toggle leaves no trace in the observation) --------------------
    def slot_active(self, k):
        """Sample the unit window: slot k's icon background is blue when the unit is active. Powered by Claude."""
        from PIL import Image
        r = self.shot()
        path = r.split("-> ", 1)[1].replace("_x3.png", ".png") if "-> " in r else None
        if not path or not os.path.exists(path):
            return None
        im = Image.open(path).convert("RGB")
        x = 246 + 23 * ((k - 1) % 3) + 2; y = 78 + 29 * ((k - 1) // 3) + 2
        px = im.getpixel((x, y))
        return px[2] > px[0] + 30 and px[2] > px[1]

    def toggle(self, k, want):
        """Press slot k until its active state is WANT (True/False); up to 3 presses. Powered by Claude."""
        name = "Slot%d" % k
        if self.find(name) is None:
            return "toggle: no %s" % name
        for i in range(4):
            st = self.slot_active(k)
            if st is None:
                return "toggle: no screenshot to verify"
            if st == want:
                return "%s %s after %d press(es)" % (name, "active" if want else "inactive", i)
            self.press(name, command="toggle %d %s" % (k, want))
            self.noop()
        return "toggle: %s still %s" % (name, "active" if st else "inactive")

    def only(self, k):
        """Leave only slot k active in the presented stack. Powered by Claude."""
        out = []
        slots = [j for j, f in enumerate(self.fields, 1) if field_name(f, j).startswith("Slot")]
        for j in slots:
            n = int(field_name(self.fields[j - 1], j)[4:].split(":")[0])
            out.append(self.toggle(n, n == k))
        return "; ".join(out)

    # -- macros --------------------------------------------------------------------------------------------------
    def prod(self, item):
        """City screen: Change -> the row whose payload names ITEM -> OK. Powered by Claude."""
        want = item.lower().replace(" ", "")
        if self.find("Change") is None:
            return "prod: not on the City screen (%s)" % self.where()
        self.press("Change", command="prod %s" % item)
        for _ in range(6):
            if any(0 < f[6] < 1000 for f in self.fields):                  # Production rows (stack slots carry 1000+)
                break
            self.noop()
        rows = [(k, f) for k, f in enumerate(self.fields, 1) if 0 < f[6] < 1000]
        if not rows:
            return "prod: no Production rows appeared (%s)" % self.where()
        hit = None
        for k, f in rows:
            nm = pay_name(f[6]).lower().replace(" ", "")
            if nm == want or str(f[6]) == want:
                hit = k; break
        if hit is None:
            for k, f in rows:
                if want in pay_name(f[6]).lower().replace(" ", ""):
                    hit = k; break
        avail = ", ".join(pay_name(f[6]) for _, f in rows)
        if hit is None:
            return "prod: %r not offered; rows: %s" % (item, avail)
        self.press(str(hit), command="prod %s" % item)
        ok = [k for k, f in enumerate(self.fields, 1) if (f[0], f[1]) == (172, 181)]   # the popup's OK, not the city's (286,188)
        if not ok:
            return "prod: chose %s but no popup OK (%s)" % (item, self.where())
        self.press(str(ok[0]), command="prod %s" % item)
        return "prod %s set (rows offered: %s) -> %s" % (pay_name(rows[[k for k, _ in rows].index(hit)][1][6]), avail, self.where())

    def setprod(self, c, r, item):
        """Open the city at cell c,r, set ITEM, close, then restore its garrison's Patrol (the city screen selects the
        garrison and cancels its orders). Powered by Claude."""
        out = [self.cell(c, r, right=True, command="setprod %d,%d %s" % (c, r, item))]
        self.noop()
        if self.find("Change") is None:
            return out[0] + "; setprod: no city screen"
        garrison = any((f[0], f[1]) == (216, 103) for f in self.fields)
        out.append(self.prod(item))
        out.append(self.press("OK", command="setprod %d,%d %s" % (c, r, item)))
        self.noop(); self.noop()
        if garrison:
            self.cell(c, r, right=True, command="setprod %d,%d %s (reselect garrison)" % (c, r, item)); self.noop()
            k = [k for k, f in enumerate(self.fields, 1) if (f[0], f[1]) == (216, 103)]
            if k:
                self.press(str(k[0]), command="setprod (unit box)"); self.noop(); self.noop()
                if self.find("Patrol") is not None:
                    out.append(self.press("Patrol", command="setprod (patrol)"))
        return "; ".join(out)

    def cityprod(self, row, item):
        """Cities list row ROW (1-based) -> City screen -> set ITEM -> OK -> restore the garrison's Patrol. View-independent,
        unlike setprod (cells shift when the map scrolls). Powered by Claude."""
        out = [self.press("Cities", command="cityprod %d %s" % (row, item))]
        self.noop()
        rows = [k for k, f in enumerate(self.fields, 1) if f[0] == 30 and f[2] == 289]
        if len(rows) < row:
            return out[0] + "; cityprod: only %d city rows" % len(rows)
        self.press(str(rows[row - 1]), command="cityprod %d %s" % (row, item)); self.noop()
        if self.find("Change") is None:
            return out[0] + "; cityprod: no city screen"
        garrison = any((f[0], f[1]) == (216, 103) for f in self.fields)
        out.append(self.prod(item))
        out.append(self.press("OK", command="cityprod %d %s" % (row, item)))
        self.noop(); self.noop()
        if garrison:
            self.press("Cities", command="cityprod (reselect garrison)"); self.noop()
            rows = [k for k, f in enumerate(self.fields, 1) if f[0] == 30 and f[2] == 289]
            if len(rows) >= row:
                self.press(str(rows[row - 1]), command="cityprod (reselect garrison)"); self.noop()
                k = [k for k, f in enumerate(self.fields, 1) if (f[0], f[1]) == (216, 103)]
                if k:
                    self.press(str(k[0]), command="cityprod (unit box)"); self.noop(); self.noop()
                    if self.find("Patrol") is not None:
                        out.append(self.press("Patrol", command="cityprod (patrol)"))
        return "; ".join(out)

    def tax(self, rate):
        """F7 (Tax Collector) -> tax row RATE (0..6 = 0, .5, 1, 1.5, 2, 2.5, 3 gold per population) -> close. Powered by Claude."""
        self.key("f7", command="tax %d" % rate)
        for _ in range(6):
            rows = [k for k, f in enumerate(self.fields, 1) if f[0] == 93 and f[2] == 224 and (f[1] - 53) % 14 == 0 and 53 <= f[1] <= 137]
            if len(rows) == 7:
                break
            self.noop()
        if len(rows) != 7:
            return "tax: no tax rows (%s)" % self.where()
        rows.sort(key=lambda k: self.fields[k - 1][1])
        self.press(str(rows[rate]), command="tax %d" % rate)
        for _ in range(3):
            if self.n("tax") == rate:
                break
            self.noop()
        out = "tax now %d" % self.n("tax")
        if self.find("Close") is not None:
            self.press("Close", command="tax %d" % rate)
        elif 27 in self.hidden or self.find("FullScreen") is not None:
            self.key("esc", command="tax %d" % rate)
        return out + " -> " + self.where()

    def go(self, until_turn, max_steps=600):
        """Standing orders: dismiss messages, Next Turn when nothing is presented; stop for a presented unit, a battle, a
        new city count, an unknown screen, or the target turn. Powered by Claude."""
        log = []
        start_cities, start_units = self.n("h_cities"), self.n("h_units")
        nt_presses, last_turn = 0, self.n("turn")
        blind = 0                                                           # consecutive dismissals with no field registered
        for _ in range(max_steps):
            sname, sid = self.screen()
            turn = self.n("turn")
            if turn != last_turn:
                last_turn, nt_presses = turn, 0
            if self.n("defeated"):
                log.append("DEFEATED"); break
            if turn >= until_turn:
                log.append("turn %d reached" % turn); break
            if sid == COMBAT_ID:
                log.append("battle: your call"); break
            if self.n("h_cities") != start_cities:
                log.append("city count %d -> %d" % (start_cities, self.n("h_cities"))); break
            if self.find("Map") is not None:                              # the map field exists only on the Overland (the tracker's name can lag: Outpost/Surveyor)
                if self.n("stack_n") > 0 and self.n("sel_moves") > 0 and self.n("aum") == 0:
                    log.append("unit presented: %s moves %d" % (pay_name(1000 + self.n("sel_type")), self.n("sel_moves"))); break
                if self.n("h_units") != start_units:
                    log.append("unit count %d -> %d" % (start_units, self.n("h_units"))); start_units = self.n("h_units")
                if nt_presses >= 4:
                    log.append("Next Turn pressed %d times without a turn change: your call" % nt_presses); break
                nt_presses += 1
                if self.find("NextTurn") is not None:
                    self.press("NextTurn", command="go %d" % until_turn)
                else:
                    self.key("n", command="go %d" % until_turn)
                continue
            # a message or prompt: the standing dismissals
            if not self.fields:
                blind += 1
                if blind > 8:
                    log.append("no field registered for %d dismissals: your call" % blind); break
                if 27 in self.hidden: self.key("esc", command="go %d" % until_turn)
                elif blind % 3 == 1: self.dismiss()                         # cycle: click, Esc, Enter (a field-less message wants a key)
                elif blind % 3 == 2: self.key("esc", command="go %d" % until_turn)
                else: self.key("enter", command="go %d" % until_turn)
                continue
            blind = 0
            if len(self.fields) == 1 and self.find("FullScreen") is not None:
                self.press("FullScreen", command="go %d" % until_turn); continue
            log.append("screen %s(%d) needs a decision: %s" % (sname, sid, self.field_list())); break
        else:
            log.append("go: %d steps spent" % max_steps)
        return "; ".join(log) + "\n" + self.state()

    # -- command line --------------------------------------------------------------------------------------------
    def run(self, text):
        out = []
        for raw in [c.strip() for c in text.split(";") if c.strip()]:
            tok = raw.split()
            c, args = tok[0].lower(), tok[1:]
            if c != "note" and len(args) >= 2 and args[-2].lower() == "if":   # "<cmd> ... if <unit>": only when that unit type is presented
                want = args[-1].lower(); args = args[:-2]
                have = pay_name(1000 + self.n("sel_type")).lower() if self.n("stack_n") > 0 else "-"
                if have != want:
                    out.append("skip %r: presented %s" % (raw, have)); continue
            try:
                if c in ("state", "s"): out.append(self.state())
                elif c == "shot": out.append(self.shot())
                elif c == "noop": self.noop(); out.append("noop -> " + self.where())
                elif c == "tick":
                    for _ in range(int(args[0]) if args else 1): self.noop()
                    out.append("tick -> " + self.where())
                elif c == "press": out.append(self.press(" ".join(args)))
                elif c == "rpress": out.append(self.press(" ".join(args), right=True))
                elif c == "key": out.append(self.key(args[0]))
                elif c in ("esc", "enter"): out.append(self.key(c))
                elif c == "cell": cc, rr = args[0].split(","); out.append(self.cell(int(cc), int(rr)))
                elif c in ("rcell", "city"): cc, rr = args[0].split(","); out.append(self.cell(int(cc), int(rr), right=True, command=raw))
                elif c == "click":
                    x, y = (int(v) for v in args[0].split(","))
                    self.act("click:%.3f,%.3f" % (x / 320.0, y / 200.0), "click_OG.f%d_%d_%d_%d" % (x, y, x, y), x, y, raw)
                    out.append("click %d,%d -> %s" % (x, y, self.where()))
                elif c == "move":
                    k = MOVE_DIRS[args[0].lower()]
                    for _ in range(int(args[1]) if len(args) > 1 else 1): self.key(k, command=raw)
                    out.append("move %s -> %s" % (" ".join(args), self.where()))
                elif c in SIMPLE: out.append(self.press(SIMPLE[c], command=c))
                elif c == "dismiss": out.append(self.dismiss())
                elif c == "toggle": out.append(self.toggle(int(args[0]), args[1].lower() in ("on", "1", "true")))
                elif c == "only": out.append(self.only(int(args[0])))
                elif c == "prod": out.append(self.prod(" ".join(args)))
                elif c == "setprod": cc, rr = args[0].split(","); out.append(self.setprod(int(cc), int(rr), " ".join(args[1:])))
                elif c == "cityprod": out.append(self.cityprod(int(args[0]), " ".join(args[1:])))
                elif c == "tax": out.append(self.tax(int(args[0])))
                elif c == "go":
                    r = self.go(int(args[0])); out.append(r)
                    if not (r.startswith("turn ") or r.startswith("unit presented")):   # a popup/screen stop: the rest of the chain would press blind
                        out.append("chain aborted after go"); break
                elif c == "note": self.note = " ".join(args).strip("'\""); out.append("noted")
                elif c == "quit": self.bridge.send_action("quit"); out.append("quit sent"); return "\n".join(out), True
                else: out.append("unknown command: " + raw)
            except Exception as e:                                      # keep the daemon alive on a bad order
                out.append("error in %r: %s" % (raw, e))
        return "\n".join(out), False


def serve(a):
    ctl = os.path.join(a.out, "ctl.sock")
    if os.path.exists(ctl):
        os.unlink(ctl)
    p = Player(a.port, a.out, a.cap)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); srv.bind(ctl); srv.listen(1)
    print("mom_play daemon: %s; first observation: %s" % (ctl, p.where()), flush=True)
    import importlib
    import mom_play as live                                                 # hot reload: code edits apply to the next command (the bridge must stay up)
    while True:
        conn, _ = srv.accept()
        try:
            live = importlib.reload(live); p.__class__ = live.Player
        except Exception as e:
            print("reload failed: %s" % e, flush=True)
        data = b""
        while not data.endswith(b"\n\n"):
            chunk = conn.recv(65536)
            if not chunk: break
            data += chunk
        text, stop = p.run(data.decode("utf-8", "replace").strip())
        conn.sendall((text + "\n").encode("utf-8")); conn.close()
        if stop:
            break
    os.unlink(ctl)


def do(a):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); s.connect(os.path.join(a.out, "ctl.sock"))
    s.sendall((" ".join(a.cmd) + "\n\n").encode("utf-8"))
    buf = b""
    while True:
        chunk = s.recv(65536)
        if not chunk: break
        buf += chunk
    sys.stdout.write(buf.decode("utf-8", "replace"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)
    s = sub.add_parser("serve"); s.add_argument("--port", type=int, default=8660); s.add_argument("--out", required=True); s.add_argument("--cap", required=True)
    d = sub.add_parser("do"); d.add_argument("--out", default=os.environ.get("MOM_PLAY_OUT", "")); d.add_argument("cmd", nargs="+")
    a = ap.parse_args()
    (serve if a.mode == "serve" else do)(a)


if __name__ == "__main__":
    main()
