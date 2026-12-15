#!/usr/bin/env python3
"""make-og-save.py -- create a Master of Magic save (SAVE9.GAM) for a new game
without going through the New Game screens.

Uses ReMoM's headless build (DeMoM, formerly HeMoM) and its --newgame INI:
seed, difficulty, magic, land size, opponents, wizard, name, race, banner,
books and retorts. The engine runs in a scratch folder of symlinks to the MoM
data files, writes SAVE9.GAM there, and this script copies it to --out. The
OG game (WIZARDS.EXE launched directly) then loads that file as its Continue
save, so run-og-games.sh can play it.

The save is ReMoM-generated: world generation and wizard setup are as faithful
to the original as the matchup work has made them (byte-identical for the
matchup seeds), not an original-binary new game.

Examples:
    make-og-save.py --out s101.GAM --seed 101
    make-og-save.py --out s7.GAM --seed 7 --wizard Rjak --race Orc --opponents 4 \\
        --difficulty Hard --landsize Large --books death=5,chaos=4 --retorts Warlord
Multi-word names take underscores: --race High_Men, --wizard Lo_Pan.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile

MOM_DIR_DEFAULT = "/home/jbalcomb/STU_DBWD/MoM131"
REMOM_DIR = "/home/jbalcomb/STU/devel/ReMoM"
REMOM_MAIN = "/home/jbalcomb/STU/devel/ReMoM-main"   # git worktree of origin/main (DeMoM)
DEMOM_CANDIDATES = [
    REMOM_MAIN + "/out/build/clang-release/bin/Release/DeMoM",
    REMOM_DIR + "/build/bin/Debug/DeMoM",
    REMOM_DIR + "/build/bin/Release/DeMoM",
    REMOM_DIR + "/build/bin/Debug/HeMoM",
    REMOM_DIR + "/build/bin/Release/HeMoM",
]
SAVE_SIZE = 123300        # every MoM 1.31 SAVEn.GAM
RETORTS = ["Alchemy", "Warlord", "Chaos Mastery", "Nature Mastery", "Sorcery Mastery",
           "Infernal Power", "Divine Power", "Sage Master", "Channeler", "Myrran",
           "Archmage", "Mana Focusing", "Node Mastery", "Famous", "Runemaster",
           "Conjurer", "Charismatic", "Artificer"]
REALMS = ["nature", "sorcery", "chaos", "life", "death"]


def find_demom(explicit):
    if explicit:
        return explicit
    for c in DEMOM_CANDIDATES:
        if os.access(c, os.X_OK):
            return c
    return None


def build_ini(a):
    lines = ["[Game]",
             "difficulty = %s" % a.difficulty, "magic = %s" % a.magic,
             "landsize = %s" % a.landsize, "opponents = %d" % a.opponents,
             "seed = %d" % a.seed, "save_slot = 0"]
    if a.home_city_name:
        lines.append("home_city_name = %s" % a.home_city_name)
    lines += ["", "[Wizard]", "wizard = %s" % a.wizard.replace("_", " "),
              "race = %s" % a.race.replace("_", " "), "banner = %s" % a.banner]
    if a.name:
        lines.append("name = %s" % a.name)
    if a.books:
        lines += ["", "[Books]"]
        for item in a.books.split(","):
            realm, _, n = item.partition("=")
            realm = realm.strip().lower()
            if realm not in REALMS or not n.strip().isdigit():
                sys.exit("bad --books item %r (want realm=count, realms: %s)" % (item, ", ".join(REALMS)))
            lines.append("books_%s = %s" % (realm, n.strip()))
    if a.retorts or a.clear_retorts:
        lines += ["", "[Retorts]"]
        wanted = set()
        for r in (a.retorts or "").split(","):
            r = r.strip().replace("_", " ")
            if not r:
                continue
            match = [x for x in RETORTS if x.lower() == r.lower()]
            if not match:
                sys.exit("unknown retort %r (choices: %s)" % (r, ", ".join(RETORTS)))
            wanted.add(match[0])
        for r in RETORTS:
            if r in wanted:
                lines.append("%s = T" % r)
            elif a.clear_retorts:
                lines.append("%s = F" % r)
    return "\n".join(lines) + "\n"


def make_scratch(mom_dir, work):
    """Symlink every MoM data file into work; saves and CONFIG.MOM become real copies."""
    for name in os.listdir(mom_dir):
        src = os.path.join(mom_dir, name)
        dst = os.path.join(work, name)
        if not os.path.isfile(src):
            continue
        up = name.upper()
        if up.startswith("SAVE") and up.endswith(".GAM"):
            continue                      # the engine writes these
        if (up.startswith("CONFIG") and up.endswith(".MOM")) or up.endswith(".SET"):
            shutil.copy2(src, dst)        # may be rewritten by the engine (MAGIC.SET was, through the symlink, 2026-12-04)   /* CLAUDE */
        else:
            os.symlink(src, dst)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, help="where to write the generated SAVE9.GAM")
    ap.add_argument("--seed", type=int, required=True, help="world/RNG seed")
    ap.add_argument("--difficulty", default="Normal", help="Intro|Easy|Normal|Hard|Impossible")
    ap.add_argument("--magic", default="Normal", help="Weak|Normal|Powerful")
    ap.add_argument("--landsize", default="Medium", help="Small|Medium|Large")
    ap.add_argument("--opponents", type=int, default=4, help="0..4")
    ap.add_argument("--wizard", default="Merlin", help="preset wizard (Lo_Pan for Lo Pan)")
    ap.add_argument("--name", default=None, help="custom wizard name (<= 19 chars)")
    ap.add_argument("--race", default="High_Men", help="race (High_Men, Dark_Elf, High_Elf, ...)")
    ap.add_argument("--banner", default="Blue", help="Blue|Green|Purple|Red|Yellow|Brown")
    ap.add_argument("--books", default=None, help="realm=count,... e.g. nature=5,life=5")
    ap.add_argument("--retorts", default=None, help="comma list set to T, e.g. Warlord,Alchemy")
    ap.add_argument("--clear-retorts", action="store_true", help="set every retort F first")
    ap.add_argument("--home-city-name", default=None)
    ap.add_argument("--demom", default=None, help="DeMoM/HeMoM binary (default: first found in ReMoM build dirs)")
    ap.add_argument("--mom-dir", default=MOM_DIR_DEFAULT, help="MoM 1.31 data folder")
    ap.add_argument("--work", default=None, help="scratch folder (default: temp, deleted unless --keep)")
    ap.add_argument("--keep", action="store_true", help="keep the scratch folder (logs, ini)")
    ap.add_argument("--timeout", type=int, default=120)
    a = ap.parse_args()

    demom = find_demom(a.demom)
    if not demom:
        sys.exit("no DeMoM/HeMoM binary found; pass --demom PATH")
    if not os.path.isdir(a.mom_dir):
        sys.exit("MoM data folder not found: %s" % a.mom_dir)

    work = a.work or tempfile.mkdtemp(prefix="og-newgame-")
    os.makedirs(work, exist_ok=True)
    make_scratch(a.mom_dir, work)
    ini = os.path.join(work, "newgame.ini")
    with open(ini, "w") as fh:
        fh.write(build_ini(a))

    env = dict(os.environ, REMOM_DATA_DIR=work)
    with open(os.path.join(work, "demom_stderr.log"), "w") as log:
        try:
            rc = subprocess.run([demom, "--newgame", ini], cwd=work, env=env,
                                stdout=log, stderr=subprocess.STDOUT, timeout=a.timeout).returncode
        except subprocess.TimeoutExpired:
            sys.exit("new-game run timed out after %ds (work: %s)" % (a.timeout, work))

    save = os.path.join(work, "SAVE9.GAM")
    if rc != 0 or not os.path.isfile(save) or os.path.getsize(save) != SAVE_SIZE:
        sys.exit("new game failed: rc=%d save=%s (work kept: %s)" %
                 (rc, "missing" if not os.path.isfile(save) else "%d bytes" % os.path.getsize(save), work))

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    shutil.copy2(save, a.out)
    print("wrote %s  (seed=%d wizard=%s race=%s opp=%d %s/%s/%s via %s)" %
          (a.out, a.seed, a.wizard, a.race, a.opponents, a.difficulty, a.magic, a.landsize,
           os.path.basename(demom)))
    if not a.keep and not a.work:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
