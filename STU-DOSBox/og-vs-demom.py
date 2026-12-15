#!/usr/bin/env python3
"""og-vs-demom.py -- replay an OG autopilot game in ReMoM's headless build and
diff the two games' saves at chosen turns.

Input is one game from run-og-games.sh: its start save, its actions.hms +
aliases.fwv (every input the OG received, synchronised on wait_turn /
wait_field) and its per-turn OG autosaves. For each checkpoint turn T:
  1. DeMoM/HeMoM --continue from the same start save runs the scenario prefix
     up to "wait_turn T" and quits; its SAVE9.GAM is then its turn-T autosave.
  2. Both saves (OG turn_T.GAM, DeMoM SAVE9.GAM) are dumped to text with the
     engine's own --dump-save (Game_Save_Dump) and compared field by field with
     compare_save_text; a raw byte-difference count is printed as well.

Usage:
    og-vs-demom.py --game-dir DIR --game N [--turns 1,5,10,20] [--max-diffs 40]
                   [--demom PATH] [--mom-dir DIR] [--work DIR] [--keep]
"""

import argparse
import glob
import os
import shutil
import struct
import subprocess
import sys
import tempfile

MOM_DIR_DEFAULT = "/home/jbalcomb/STU_DBWD/MoM131"
REMOM_DIR = "/home/jbalcomb/STU/devel/ReMoM"
REMOM_MAIN = "/home/jbalcomb/STU/devel/ReMoM-main"   # git worktree of origin/main (DeMoM)
DEMOM_CANDIDATES = [REMOM_MAIN + "/out/build/clang-release/bin/Release/DeMoM"] + [REMOM_DIR + p for p in ("/build/bin/Debug/DeMoM", "/build/bin/Release/DeMoM",
                                            "/build/bin/Debug/HeMoM", "/build/bin/Release/HeMoM")]
COMPARE_CANDIDATES = [REMOM_MAIN + "/out/build/clang-release/bin/Release/compare_save_text"] + [REMOM_DIR + p for p in ("/build/bin/Debug/compare_save_text",
                                              "/build/bin/Release/compare_save_text",
                                              "/out/build/clang-release/bin/Release/compare_save_text")]
SAVE_SIZE = 123300
TURN_OFF = 0x09E4


def first_executable(cands, what, explicit=None):
    if explicit:
        return explicit
    for c in cands:
        if os.access(c, os.X_OK):
            return c
    sys.exit("no %s binary found (looked in %s)" % (what, ", ".join(cands)))


def make_scratch(mom_dir, work):
    if os.path.isdir(work):
        shutil.rmtree(work)          # a fresh scratch per call (reruns with --work reuse the dir)
    os.makedirs(work, exist_ok=True)
    for name in os.listdir(mom_dir):
        src = os.path.join(mom_dir, name)
        if not os.path.isfile(src):
            continue
        up = name.upper()
        if up.startswith("SAVE") and up.endswith(".GAM"):
            continue
        dst = os.path.join(work, name)
        if up.startswith("CONFIG") and up.endswith(".MOM"):
            shutil.copy2(src, dst)
        else:
            os.symlink(src, dst)


def save_turn(path):
    with open(path, "rb") as fh:
        data = fh.read()
    if len(data) != SAVE_SIZE:
        return None
    return struct.unpack_from("<H", data, TURN_OFF)[0]


def run_engine(demom, scratch, args, timeout, logname):
    env = dict(os.environ, REMOM_DATA_DIR=scratch)
    with open(os.path.join(scratch, logname), "w") as log:
        try:
            return subprocess.run([demom] + args, cwd=scratch, env=env, stdout=log,
                                  stderr=subprocess.STDOUT, timeout=timeout).returncode
        except subprocess.TimeoutExpired:
            return -1


def dump_save(demom, mom_dir, gam, work, tag, timeout):
    """Text dump of a .GAM via the engine's --dump-save (load it, quit, dump)."""
    scratch = os.path.join(work, "dump_" + tag)
    make_scratch(mom_dir, scratch)
    shutil.copy2(gam, os.path.join(scratch, "SAVETEST.GAM"))
    with open(os.path.join(scratch, "quit.hms"), "w") as fh:
        fh.write("wait 5f\nquit\n")
    rc = run_engine(demom, scratch, ["--load", "SAVETEST.GAM", "--scenario", "quit.hms",
                                     "--dump-save", "SAVETEST.GAM"], timeout, "engine.log")
    for cand in ("SAVETEST.txt", "SAVETEST.GAM.txt"):
        p = os.path.join(scratch, cand)
        if os.path.isfile(p) and os.path.getsize(p) > 0:
            return p
    sys.exit("dump of %s failed (rc=%d); see %s/engine.log" % (gam, rc, scratch))


def replay_to_turn(demom, mom_dir, start_gam, actions, aliases, turn, work, timeout, rng_seed=None):
    """Run the scenario prefix up to wait_turn <turn> in DeMoM; return its SAVE9.GAM and the turn reached."""
    scratch = os.path.join(work, "replay_%03d" % turn)
    make_scratch(mom_dir, scratch)
    shutil.copy2(start_gam, os.path.join(scratch, "SAVE9.GAM"))
    shutil.copy2(aliases, os.path.join(scratch, "aliases.fwv"))
    # The prefix ends after this turn's `quicksave` (the F10 the OG pressed on the
    # overland at turn T), or at `wait_turn T` when the scenario has no quicksave.
    prefix, found, after_turn = [], False, False
    with open(actions) as fh:
        for line in fh:
            s = line.rstrip("\n")
            if s.strip() == "quit":
                break
            if after_turn and (s.startswith("wait_turn ") or s.startswith("wait_field ") or s.startswith("click ")
                               or s.startswith("key ") or s in ("next_turn", "enter", "escape")):
                break                      # next action of turn T: no quicksave was recorded
            prefix.append(s)
            if s.startswith("wait_turn %d " % turn) or s == "wait_turn %d" % turn:
                found, after_turn = True, True
            elif after_turn and s.strip() == "quicksave":
                break
    if not found:
        return None, None
    prefix.append("wait 20f")
    prefix.append("quit")
    with open(os.path.join(scratch, "prefix.hms"), "w") as fh:
        fh.write("\n".join(prefix) + "\n")
    seed_args = ["--seed1", str(rng_seed), "--seed2", str(rng_seed)] if rng_seed else []
    rc = run_engine(demom, scratch, ["--continue"] + seed_args + ["--scenario", "prefix.hms",
                                     "--alias-points", "aliases.fwv"], timeout, "engine.log")
    gam = os.path.join(scratch, "SAVE9.GAM")
    if rc != 0 or not os.path.isfile(gam):
        return None, "engine rc=%d (see %s/engine.log)" % (rc, scratch)
    return gam, save_turn(gam)


def byte_diff(a, b):
    with open(a, "rb") as fa, open(b, "rb") as fb:
        da, db = fa.read(), fb.read()
    n = sum(1 for x, y in zip(da, db) if x != y) + abs(len(da) - len(db))
    return n



# Fields that differ for reasons other than game logic: ReMoM's uninitialised bytes
# (0xCC fill where the OG has 0) and anything in unused player slots.
IGNORE_PATTERNS = [
    r"^city\[\d+\]\.road_connections\[\d+\]$",
]


def read_dump(path):
    d = {}
    with open(path, encoding="latin-1") as fh:
        for line in fh:
            if " = " in line:
                k, v = line.rstrip("\n").split(" = ", 1)
                d[k] = v
    return d


def diff_dumps(og_txt, dm_txt, extra_ignore):
    """Return (real_diffs, ignored_count, groups): real = [(field, og, demom)]."""
    import re
    from collections import Counter
    a, b = read_dump(og_txt), read_dump(dm_txt)
    try:
        num_players = int(a.get("game.num_players", "6"))
    except ValueError:
        num_players = 6
    pats = [re.compile(p) for p in IGNORE_PATTERNS + list(extra_ignore)]
    slot = re.compile(r"^player\[(\d+)\]")
    real, ignored = [], 0
    for k in a:
        if k not in b or a[k] == b[k]:
            continue
        m = slot.match(k)
        if (m and int(m.group(1)) >= num_players) or any(p.match(k) for p in pats):
            ignored += 1
            continue
        real.append((k, a[k], b[k]))
    groups = Counter(".".join(re.sub(r"\[\d+\]", "[]", k).split(".")[:2]) for k, _, _ in real)
    return real, ignored, groups


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game-dir", required=True, help="output dir of run-og-games.sh")
    ap.add_argument("--game", type=int, default=1, help="job number N (game_N_*)")
    ap.add_argument("--turns", default="1,5,10,20", help="checkpoint turns, comma list")
    ap.add_argument("--max-diffs", type=int, default=40)
    ap.add_argument("--ignore", action="append", default=[], help="extra field regex to ignore (repeatable)")
    ap.add_argument("--demom", default=None)
    ap.add_argument("--compare", default=None, help="compare_save_text binary")
    ap.add_argument("--mom-dir", default=MOM_DIR_DEFAULT)
    ap.add_argument("--work", default=None)
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--rng-seed", type=int, default=None,
                    help="seed passed to DeMoM as --seed1/--seed2 (default: game_N_rngseed.txt written by run-og-games.sh)")
    ap.add_argument("--timeout", type=int, default=600)
    a = ap.parse_args()

    g = os.path.join(a.game_dir, "game_%d_" % a.game)
    start, actions, aliases = g + "start.GAM", g + "actions.hms", g + "aliases.fwv"
    for p in (start, actions, aliases):
        if not os.path.isfile(p):
            sys.exit("missing %s" % p)
    demom = first_executable(DEMOM_CANDIDATES, "DeMoM/HeMoM", a.demom)
    compare = a.compare or next((c for c in COMPARE_CANDIDATES if os.access(c, os.X_OK)), "(none)")
    work = a.work or tempfile.mkdtemp(prefix="og-vs-demom-")
    os.makedirs(work, exist_ok=True)
    rng_seed = a.rng_seed
    if rng_seed is None and os.path.isfile(g + "rngseed.txt"):
        rng_seed = int(open(g + "rngseed.txt").read().strip() or 0) or None
    print("engine: %s   compare: %s   work: %s   rng seed: %s" % (demom, compare, work, rng_seed))

    for t in [int(x) for x in a.turns.split(",") if x.strip()]:
        og = g + "saves/turn_%03d.GAM" % t
        if not os.path.isfile(og):
            print("turn %3d: no OG autosave captured, skipped" % t)
            continue
        dm, reached = replay_to_turn(demom, a.mom_dir, start, actions, aliases, t, work, a.timeout, rng_seed)
        if dm is None:
            print("turn %3d: DeMoM replay unavailable (%s)" % (t, reached or "scenario has no wait_turn for it"))
            continue
        if reached != t:
            print("turn %3d: DeMoM reached turn %s instead -> the replay diverged before this point"
                  % (t, reached))
            continue
        nb = byte_diff(og, dm)
        og_txt = dump_save(demom, a.mom_dir, og, work, "og_%03d" % t, a.timeout)
        dm_txt = dump_save(demom, a.mom_dir, dm, work, "dm_%03d" % t, a.timeout)
        real, ignored, groups = diff_dumps(og_txt, dm_txt, a.ignore)
        print("turn %3d: %d real differing fields (%d ignored as uninitialised/unused), %d bytes"
              % (t, len(real), ignored, nb))
        if groups:
            print("    by group: " + ", ".join("%s x%d" % (g, n) for g, n in groups.most_common(8)))
        for k, x, y in real[: a.max_diffs]:
            print("    %-44s OG %-12s DeMoM %s" % (k, x[:12], y[:12]))
    if not a.keep and not a.work:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
