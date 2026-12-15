#!/usr/bin/env bash
# run-og-games.sh -- play K OG Master of Magic games in parallel, unattended,
# each for N turns from the same save, and collect per-turn state logs.
#
# Each job gets its own copy of the MoM folder (the game autosaves SAVE9.GAM),
# a generated DOSBox conf, and runs the STU-DOSBox build headless under a pty
# (the heavy-debug build's ncurses TUI needs one; timeout must be --foreground
# or the process is stopped by SIGTTIN before it starts).
#
# Usage:
#   run-og-games.sh --save FILE --turns N [--jobs K] [--out DIR] [--ff 0|1]
#                   [--core normal|dynamic] [--cycles N|max] [--timeout SEC] [--keep]
#   run-og-games.sh --newgame "MAKE-OG-SAVE ARGS" [--seed-base N] --turns N [--jobs K] ...
#       generates one save per job with make-og-save.py (seed = seed-base + job - 1),
#       e.g. --newgame "--wizard Rjak --race Orc --opponents 4 --difficulty Hard"
#   --rng-seed N|auto|0   pin the OG's startup RNG (OG_FORCE_SEED; default auto = seed-base+job-1,
#                         0 = leave the clock seed). Recorded in game_<i>_rngseed.txt.
#
# Output per job in OUT: game_<i>_start.GAM, game_<i>_turns.tsv (Boss: TSV), game_<i>_game.tsv, game_<i>_wizards.tsv, game_<i>_combat.tsv,
# game_<i>_signatures.log, game_<i>_shots/ (a PNG per new signature),
# game_<i>_actions.hms + game_<i>_aliases.fwv (the DeMoM replay scenario),
# game_<i>_saves/turn_NNN.GAM (the OG's per-turn autosaves),
# game_<i>_final.GAM, game_<i>.log (the [LUA] lines).
# Compare against ReMoM afterwards with og-vs-demom.py.

set -u
MOM=/home/jbalcomb/STU_DBWD/MoM131
DOSBOX=/home/jbalcomb/STU/developp/dosbox-0.74-3/src/dosbox
HERE=$(cd "$(dirname "$0")" && pwd)
LUA=${OG_LUA:-$HERE/lua-examples/og-autopilot.lua}   # OG_LUA: run another script (probes)   /* CLAUDE */

SAVE=""; NEWGAME=""; SEED_BASE=1; RNG_SEED=auto
# core=dynamic (default since 2026-12-02): the STU block-dispatch hook in core_dynrec.cpp keeps the
# screen tracker and OG_FORCE_SEED working on the fast core (~7x the normal core: 0.15 s/turn wall,
# two pinned runs identical turn for turn). The pin overwrites random_seed on its first two changes
# (Init_Drivers calls Randomize() twice; OG_DYN_SEED_PINS overrides). core=normal keeps the
# per-instruction probes for byte-level matchup work. cycles below 30000 starve the game.
TURNS=20; JOBS=1; OUT=./og_games; FF=1; CORE=dynamic; CYCLES=30000; TIMEOUT=""; KEEP=0   # TIMEOUT: default derived from --turns (fail fast)
while [ $# -gt 0 ]; do
    case "$1" in
        --save) SAVE=$2; shift 2;;      --turns) TURNS=$2; shift 2;;
        --newgame) NEWGAME=$2; shift 2;; --seed-base) SEED_BASE=$2; shift 2;;
        --rng-seed) RNG_SEED=$2; shift 2;;   # OG_FORCE_SEED: N for all jobs, auto = seed-base+job-1, 0 = off
        --jobs) JOBS=$2; shift 2;;      --out) OUT=$2; shift 2;;
        --ff) FF=$2; shift 2;;          --core) CORE=$2; shift 2;;
        --cycles) CYCLES=$2; shift 2;;  --timeout) TIMEOUT=$2; shift 2;;
        --keep) KEEP=1; shift;;
        -h|--help) sed -n 2,16p "$0"; exit 0;;
        *) echo "unknown option: $1" >&2; exit 2;;
    esac
done
[ -f "$SAVE" ] || [ "$SAVE" = none ] || [ -n "$NEWGAME" ] || { echo "need --save FILE (a MoM SAVEn.GAM), --save none (no SAVE9.GAM: the OG's own start path) or --newgame \"ARGS\"" >&2; exit 2; }   # /* CLAUDE */
[ -x "$DOSBOX" ] || { echo "DOSBox not found: $DOSBOX" >&2; exit 2; }
[ -n "$TIMEOUT" ] || TIMEOUT=$(( TURNS * 4 + 120 ))
# Memory guard (2026-12-02: 36 parallel DOSBoxes at ~107 MB each pushed a 30 GB box into the OOM killer,
# which took the user's editor down): refuse to start when the jobs would leave < 4 GB available.
avail_kb=$(awk '/MemAvailable:/ {print $2}' /proc/meminfo 2>/dev/null || echo 0)
need_kb=$(( JOBS * 160 * 1024 + 4 * 1024 * 1024 ))
if [ "$avail_kb" -gt 0 ] && [ "$avail_kb" -lt "$need_kb" ]; then
    echo "run-og-games: refusing: $JOBS jobs need ~$((need_kb/1024)) MB available, only $((avail_kb/1024)) MB (lower --jobs)" >&2
    exit 3
fi   # ~2.4 s wall per turn observed; a stall ends the run earlier (OG_STALL_TICKS)
mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)

run_job() {
    local i=$1 w=$OUT/job_$1
    rm -rf "$w"; mkdir -p "$w/cap"
    local src=$SAVE
    if [ -n "$NEWGAME" ]; then
        # shellcheck disable=SC2086  # NEWGAME is a word-split argument list on purpose
        python3 "$HERE/make-og-save.py" --out "$w/start.GAM" --seed $((SEED_BASE + i - 1)) $NEWGAME \
            > "$OUT/game_${i}_newgame.log" 2>&1 || { echo "game $i: save generation failed (see game_${i}_newgame.log)"; return 1; }
        src=$w/start.GAM
    fi
    cp -a "$MOM" "$w/mom"
    # Known game settings per job: MAGIC.SET in the real folder was rewritten (2026-12-04 16:30, options all off)
    # and every job since copied it; the OG then ended turns on its own after the last Done.   /* CLAUDE */
    [ -f "$MOM/MAGIC-Defaults.SET" ] && cp "$MOM/MAGIC-Defaults.SET" "$w/mom/MAGIC.SET"
    if [ "$src" = none ]; then
        rm -f "$w/mom/SAVE9.GAM"                       # no Continue save: WIZARDS.EXE takes its own start path (probe-newgame.lua)   /* CLAUDE */
    else
        cp "$src" "$w/mom/SAVE9.GAM"
        cp "$src" "$OUT/game_${i}_start.GAM"
    fi
    cat > "$w/dosbox.conf" <<EOF
[sdl]
fullscreen = false
output     = surface
[dosbox]
machine  = svga_s3
memsize  = 16
captures = $w/cap
[mixer]
nosound = true
[log]
files = false
exec = false
fcb = false
ioctl = false
dosmisc = false
[cpu]
core   = $CORE
cycles = $CYCLES
[lua]
script = $LUA
[autoexec]
@echo off
mount c $w/mom
c:
WIZARDS.EXE
EOF
    mkdir -p "$w/saves"
    # Pin the OG's startup Randomize() (WIZARDS.EXE random_seed) so a game is reproducible and
    # DeMoM can replay it with --seed1/--seed2 of the same value (og-vs-demom.py reads the file).
    local rng=$RNG_SEED
    [ "$rng" = auto ] && rng=$((SEED_BASE + i - 1))
    if [ "$rng" != 0 ]; then echo "$rng" > "$OUT/game_${i}_rngseed.txt"; export OG_FORCE_SEED=$rng; else unset OG_FORCE_SEED; fi
    # /* CLAUDE 2026-12-08 */ DOSBOX_HEADLESS=1: the debug build writes plain log lines to stdout and never starts its
    # ncurses UI (debug_gui.cpp DEBUG_IsHeadless), so no pty (script) is needed and the log is line-safe. The log is still
    # capped (head fills, cat drains: no SIGPIPE to DOSBox): the UI's screen dump once wrote 15 GB with no newlines and a
    # sed on it took 9.5 GB of RAM and triggered the OOM killer.
    ( cd "$w" && OG_TURNS=$TURNS OG_OUT=$w OG_FF=$FF OG_MOM_DIR=$w/mom DOSBOX_HEADLESS=1 \
        SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
        timeout --foreground -k 5 $TIMEOUT $DOSBOX -conf $w/dosbox.conf 2>&1 < /dev/null | { head -c ${TTY_CAP:-200000000} > "$w/tty.log"; cat > /dev/null; } )
    tr '\r' '\n' < "$w/tty.log" | sed 's/\x1b\[[0-9;?]*[a-zA-Z]//g' | grep -a -o "\[LUA\] \(\[OG\] \)\?[^[]*" > "$OUT/game_${i}.log"
    [ -f "$w/turns.tsv" ] && cp "$w/turns.tsv" "$OUT/game_${i}_turns.tsv"; for x in game wizards; do [ -f "$w/$x.tsv" ] && cp "$w/$x.tsv" "$OUT/game_${i}_$x.tsv"; done; [ -f "$w/metrics.json" ] && cp "$w/metrics.json" "$OUT/game_${i}_metrics.json"
    [ -f "$w/signatures.log" ] && cp "$w/signatures.log" "$OUT/game_${i}_signatures.log"
    [ -f "$w/combat.tsv" ] && cp "$w/combat.tsv" "$OUT/game_${i}_combat.tsv"   # CLAUDE: battle units at start/end of each battle
    [ -f "$w/lair-reports.tsv" ] && cp "$w/lair-reports.tsv" "$OUT/game_${i}_lair-reports.tsv"   # CLAUDE: scouting prompts read per lair (OG_STYLE_SCOUT)
    [ -f "$w/actions.hms" ] && cp "$w/actions.hms" "$OUT/game_${i}_actions.hms"
    [ -f "$w/aliases.fwv" ] && cp "$w/aliases.fwv" "$OUT/game_${i}_aliases.fwv"
    [ -f "$w/session.txt" ] && cp "$w/session.txt" "$OUT/game_${i}_session.txt"   # CLAUDE: OG_RECORD=1 teacher session (mom-record.lua format)
    [ -f "$w/fields.tsv" ] && cp "$w/fields.tsv" "$OUT/game_${i}_fields.tsv"   # CLAUDE: per-game field catalogue (signature id -> fields), Boss
    if [ "${OG_RECORD:-0}" != 0 ] && [ -d "$w/saves" ]; then rm -rf "$OUT/game_${i}_saves"; cp -r "$w/saves" "$OUT/game_${i}_saves"; fi   # CLAUDE: per-turn saves = the full state behind each recorded turn
    if ls "$w/saves"/*.GAM >/dev/null 2>&1; then rm -rf "$OUT/game_${i}_saves"; mv "$w/saves" "$OUT/game_${i}_saves"; fi
    cp "$w/mom/SAVE9.GAM" "$OUT/game_${i}_final.GAM"
    if ls "$w/cap"/*.png >/dev/null 2>&1; then
        rm -rf "$OUT/game_${i}_shots"; cp -r "$w/cap" "$OUT/game_${i}_shots"   # one PNG per new field signature
    fi
    [ "$KEEP" = 1 ] || rm -rf "$w/mom"
}

echo "run-og-games: ${NEWGAME:+newgame=\"$NEWGAME\" seed-base=$SEED_BASE }${SAVE:+save=$SAVE }turns=$TURNS jobs=$JOBS ff=$FF core=$CORE cycles=$CYCLES out=$OUT"
T0=$(date +%s)
for i in $(seq 1 "$JOBS"); do run_job "$i" & done
wait
pkill -9 -f "[d]osbox-0.74-3/src/dosbox -conf $OUT/" 2>/dev/null
echo "all jobs done in $(( $(date +%s) - T0 )) s"
for i in $(seq 1 "$JOBS"); do
    echo "--- game $i: $(grep -a -o "FINISHED.*" "$OUT/game_${i}.log" | head -1)"
    [ -f "$OUT/game_${i}_turns.tsv" ] && echo "    rows: $(( $(wc -l < "$OUT/game_${i}_turns.tsv") - 1 ))  last: $(tail -1 "$OUT/game_${i}_turns.tsv" | cut -d, -f1-5)"
done
