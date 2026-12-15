#!/usr/bin/env bash
# record-human-game.sh -- launch the OG (MAGIC.EXE: a new game through its own screens) in a window with the human
# recorder (lua-examples/mom-record.lua): session.txt + fields.tsv + saves/ in experiments/human/<stamp>/, the same
# format as the autopilot's OG_RECORD sessions. Plays in a COPY of ~/STU_DBWD/MoM131 (MoM131-human) so the install
# and its MAGIC.SET stay untouched. No fast-forward, core normal, 30000 cycles. Ctrl+F10 releases the mouse.
# Usage: ./record-human-game.sh            (env: DOSBOX, MOM, COPY, OUT, CYCLES)        Powered by Claude.   /* CLAUDE */
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
DOSBOX=${DOSBOX:-/home/jbalcomb/STU/developp/dosbox-0.74-3/src/dosbox}
MOM=${MOM:-$HOME/STU_DBWD/MoM131}
COPY=${COPY:-$HOME/STU_DBWD/MoM131-human}
STAMP=$(date +%Y%m%d-%H%M%S)
OUT=${OUT:-$HERE/experiments/human/$STAMP}
CYCLES=${CYCLES:-30000}
mkdir -p "$OUT/cap"
[ -d "$COPY" ] || cp -a "$MOM" "$COPY"
cat > "$OUT/dosbox.conf" <<CONF
[sdl]
fullscreen = false
output     = surface
autolock   = true
[dosbox]
machine  = svga_s3
memsize  = 16
captures = $OUT/cap
[cpu]
core   = normal
cycles = $CYCLES
[lua]
script = $HERE/lua-examples/mom-record.lua
[autoexec]
@echo off
mount c $COPY
c:
REM JENNY skips the logos and the intro
MAGIC.EXE JENNY
CONF
echo "recording -> $OUT  (session.txt, fields.tsv, saves/, cap/); game folder $COPY"
DOSBOX_RECORD_DIR="$OUT" DOSBOX_MOM_DIR="$COPY" TERM=xterm \
  script -qfec "$DOSBOX -conf $OUT/dosbox.conf" /dev/null > "$OUT/tty.log" 2>&1 || true
echo "dosbox exited: $(wc -l < "$OUT/session.txt") session lines, $(ls "$OUT/saves" 2>/dev/null | wc -l) saves, $(($(wc -l < "$OUT/fields.tsv") - 1)) field rows"
