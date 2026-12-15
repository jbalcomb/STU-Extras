#!/bin/bash
# run-gym-envs.sh - start N headless OG games as Gym environments (mom-gym-env.lua) on ports PORT0..PORT0+N-1,
# each from its own generated world (seed-base + i), through run-og-games.sh (per-job MoM copy, memory guard).
# Usage: ./run-gym-envs.sh N [PORT0=8650] [SEED_BASE=600] [OUT=experiments/runs/gym-envs]
# The DOSBoxes exit when their agent quits or vanishes (DOSBOX_GYM_KEEP unset). Powered by Claude.   /* CLAUDE */
# Env knobs (2026-12-09): GYM_CORE=dynamic|normal (default dynamic: the restore flushes the dynrec cache), DOSBOX_LUA_TICK_MS
# (default 20), DOSBOX_GYM_HOLD_MS/_SKIP_MS/_SETTLE_MS (100/1000/100 emulated ms), RESPAWNS (20), DOSBOX_GYM_LISTEN (1800 s).
N=${1:-4}; PORT0=${2:-8650}; SEED_BASE=${3:-600}; OUT=${4:-experiments/runs/gym-envs}
HERE=$(cd "$(dirname "$0")" && pwd)
NEWGAME=${OG_NEWGAME:-"--wizard Merlin --race High_Men --opponents 4 --difficulty Normal --landsize Medium"}
# /* CLAUDE 2026-12-11 evening */ OG_SAVES="FILE0,FILE1,..." : environment i starts from FILE_i (a MoM SAVEn.GAM, e.g. one of Boss's
# per-turn saves) instead of a new game; an empty entry keeps the new game. The gym's reset returns to that save's state
# (the Lua snapshots the episode start), which is the reverse-curriculum / Backplay start (reward-design-notes.md).
IFS=',' read -r -a SAVES <<< "${OG_SAVES:-}"
mkdir -p "$OUT"
# /* CLAUDE 2026-12-09 */ memory guard for the whole set (run-og-games.sh checks only its own single job): refuse when N
# environments would leave less than 4 GB available. 16 environments at once approved by Boss on 2026-12-09 (~100 MB each).
avail_kb=$(awk '/MemAvailable:/ {print $2}' /proc/meminfo 2>/dev/null || echo 0)
need_kb=$(( N * 160 * 1024 + 4 * 1024 * 1024 ))
if [ "$avail_kb" -gt 0 ] && [ "$avail_kb" -lt "$need_kb" ]; then
    echo "run-gym-envs: refusing: $N envs need ~$((need_kb/1024)) MB available, only $((avail_kb/1024)) MB" >&2; exit 3
fi
for ((i = 0; i < N; i++)); do
    port=$((PORT0 + i)); seed=$((SEED_BASE + i))
    # a DOSBox from an earlier launch may still hold the port (its agent-wait or recv-wait): wait up to 120 s for it   /* CLAUDE */
    for ((w = 0; w < 24; w++)); do ss -ltn 2>/dev/null | grep -q ":$port " || break; echo "port $port busy, waiting"; sleep 5; done
    rm -rf "$OUT"/env_${i}_run* "$OUT/stop"
    # respawn loop: a DOSBox that exits (defeat -> the game process ends; a reset then asks for a fresh one) comes back on the
    # same port until $OUT/stop exists or RESPAWNS runs are used up   /* CLAUDE 2026-12-08 */
    if [ -n "${SAVES[$i]:-}" ]; then RUNARGS=(./run-og-games.sh --save "$(readlink -f "${SAVES[$i]}")"); else RUNARGS=(./run-og-games.sh --newgame "$NEWGAME"); fi   # /* CLAUDE 2026-12-11 evening */
    ( cd "$HERE"; for ((r = 0; r < ${RESPAWNS:-20}; r++)); do
        [ -f "$OUT/stop" ] && break
        OG_LUA=$HERE/lua-examples/mom-gym-env.lua DOSBOX_GYM_PORT=$port DOSBOX_LUA_TICK_MS=${DOSBOX_LUA_TICK_MS:-20} DOSBOX_GYM_LISTEN=${DOSBOX_GYM_LISTEN:-1800} DOSBOX_GYM_RECV=${DOSBOX_GYM_RECV:-600000} \
          "${RUNARGS[@]}" --seed-base $seed --turns 400 --jobs 1 --core ${GYM_CORE:-dynamic} --timeout ${GYM_TIMEOUT:-14400} \
          --out "$OUT/env_${i}_run$r" > "$OUT/env_${i}_run$r.log" 2>&1
        echo "env $i: run $r ended $(date +%H:%M:%S)"
      done ) &
    echo "env $i: port $port seed $seed -> $OUT/env_$i"
done
wait
echo "all gym environments exited"
