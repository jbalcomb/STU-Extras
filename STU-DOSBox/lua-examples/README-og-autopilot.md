# og-autopilot.lua — unattended OG Master of Magic play under STU-DOSBox

Status 2026-12-02: the `basic` style plays 120 turns unattended (run og_style36: seed-201 save,
OG_FORCE_SEED 777, core normal, 242 s wall, 4 human cities founded with 2-unit escorts, no stall).

## Run

    OG_STYLE=basic ./run-og-games.sh --save matchup-cases/seed201_rng777/start.GAM \
        --rng-seed 777 --turns 120 --jobs 1 --core normal --out /path/out

Outputs per job: `game_N_turns.csv`, `game_N.log` (turn lines carry the style log and every human
settler's Status/dst/moves2/Finished), `game_N_signatures.log` (+ screenshots per new screen),
`game_N_actions.hms` + `game_N_aliases.fwv` (DeMoM replay), `game_N_saves/turn_NNN.GAM`.

Caps (fail fast, extend when needed): tick cap `OG_MAX_TICKS` = 60 ticks/turn + 300; stall watchdog
`OG_STALL_TICKS` = 600 ticks without a turn change (ends the run with a screenshot and a state line
listing the screen's fields); runner `--timeout` = 4 s/turn + 120 s.

Style knobs: `OG_STYLE_ESCORT` (2), `OG_STYLE_GARRISON` (3), `OG_STYLE_MAX_CITIES` (5),
`OG_STYLE_REVIEW` (12), `OG_STYLE_HIRE` (off).

## Inputs: the field table is the catalogue

Every tick the policy reads the OG field table (`fields_count` E8A2, `p_fields` E8AC; rect, type,
hotkey) and acts by clicking a registered field; a key is used only where no field exists
(direction keys, Esc on Esc-only modals, Enter in the city-name prompt). Facts supplied by Boss and
verified in runs:

| Screen / situation | Field(s) | Action |
|---|---|---|
| City screen, leave with the stack selected | garrison slot g: x 214+20c..230+20c, y 101+17r..115+17r (centre 222,108) | left press HELD >= 1 input poll, release inside. A buffered click resolves to the LAST overlapping field. OK/Esc DROP the stack. |
| Unit window slot s | x1 = 247+(s%3)*23, y1 = 79+(s/3)*29, click (+10,+13) | first click after selection: all off, clicked on; later clicks toggle |
| Move the active units | none | arrow keys (`right/down/left/up`); a left click on the target tile did not move the settler |
| Build (settle) | (280,186) hk 'B', only when `Map_Square_Survey` passes for the first ACTIVE unit's square | click |
| Next Turn | hidden (248,175)-(313,199) hk 'N', exists only when all_units_moved (dseg 9444) == 1 | click; the 'N' key is a no-op without the field |
| Unit action buttons | Done (246,176) 'D', Patrol (280,176) no hotkey, Wait (246,186) 'W', Build (280,186) 'B' | never click the Next Turn area while a stack is presented; never Enter (= click under the pointer) |
| Food deficit box after Next Turn | Yes 'Y' / No 'N' | 'Y' advances (units may die); 'N' does not advance |
| "Mercenary for Hire" popup (screenshot-confirmed) | Hire (246,160)-(294,171) hk H (or 0); Reject (246,179)-(294,190) hk 236 | click Reject; hk 236 is not Next Turn |
| NPC diplomacy greeting/statement | one full-screen type-7 field (0,0)-(319,199) | RIGHT-click (left opens the player's diplomacy menu; OG ignored Esc taps) |
| NPC proposals (ReMoM) | none drawn | auto-accepted by the DIPL_sub_72DB6 stub; logged as "auto-accepted (stub)" |
| Post-combat message | full-screen type-7 field hk 27 | click (Esc taps did not close it) |
| Outposts (size 0) | Outpost screen, not City screen | skipped by the production review |

Game state read (WZD DGROUP): `_unit_stack` 999E / count 999C (the presented stack; `_unit` BD8E can
be stale), units/cities far pointers 9EC2/9CBC, `_LAIRS` 9CC0 (102 x 24: wx,wy,wp,intact,type),
`_TOWERS` 9CC4 (6 x 4), `_NODES` 9CCC (30 x 48), `_world_maps` 9CDC (int16[2][40][60], t = v % 762;
water: t<=0xA1 && t!=1, 0xC5..0xE8, 0x1C4..0x1D3, 0x1D9..0x259), `m_IDK_diplomatic_order` C3EC,
`_flag` C3EE, s_UNIT: Finished +7, moves2 +8, dst +9/+A, Status +B, mutations +17; s_CITY size +13.

Site rule (`Map_Square_Survey`): water, tower/node/intact lair on the square itself, ANY city of any
owner (outposts and unexplored included) within Chebyshev 3 with x wrap at 60. The settler walks a
shortest 4-neighbour land path (around water, encounters and foreign units) to the best square within
7 by an interim score (closer, fewer water squares in the 21-square area, no lair/node within 2).

## Wedges seen and their causes

- Random "explorer" inputs quit the game twice through the Game menu: the basic style now clicks only
  a stuck screen's own fields below the menu bar, preferring the hk-236 button and never Hire.
- Dropped stack (`_unit_stack_count` 0, all_units_moved 0, unit-window fields still registered): caused by
  OK/Esc from a City screen while a stack was presented, including a production task interleaving with
  the settler's City visit. Recovery: right-click a size>=1 city, leave via a garrison icon.
- Two settlers sharing one walking state oscillated: episodes are per settler, matched by position.
- Raze_City_Prompt (exp2, garrison-3 seed 791, turn 70): the settler's escort captured a city and the
  game asked "Do you wish to completely destroy this city?" (ReMoM Combat.c:18645; buttons 'R' raze at
  x 86-151 and 'N' keep at x 169-234, y 108-124, a 185x63 window and a full-screen Esc field). The
  R-button rule sent Esc, which this prompt ignored (and Esc/undefined means raze). Now: an 'R' button
  with an 'N' button and no 'Y' is the raze prompt; click No (keep), log CAPTURE, count `captures`.

## City-site choice: what the OG AI actually does

`AI_Evaluate_Continents` (ReMoM MoM/src/AIMOVE.c:6449-6830) rates no terrain and no minerals. For
each plane it takes landmasses classified `lmt_NoOwnCity` with zero enemy-unit cost, walks their land
squares, keeps those whose `g_ai_evaluation_map` value is 0 (unthreatened), and picks the one that
minimises `Delta_XY_With_Wrap(square, centroid) + Random(20)` (Chebyshev with x wrap,
MoX/src/special.c:145). The centroid is an uninitialised stack variable in the OG (ReMoM marks it
`Stack_Garbage()`), so the target is effectively "an unthreatened land square at a random-ish place
on a landmass without an own city". Settling itself is `Army_Do_Settle` -> `Create_Outpost` wherever
the settler stands once `Map_Square_Survey` passes (MoM/src/SETTLE.c:296-410). The autopilot mirrors
this: surveyable squares within 7 with no foreign unit, intact lair or node within 2, ranked by
`delta_xy_with_wrap` to the human capital (a defined stand-in for the garbage centroid) plus a
seeded `Random(20)`.

## Combat and the two "nothing responds" states (Boss, from source)

- Combat: click Auto once when the combat screen appears, then send nothing: a second Auto click
  switches it off, and the game plays the combat out. The stall watchdog is held off while the
  combat's field signature keeps changing.
- `Wait_For_Input` (MoX/src/Input.c ~1874-1968) sets `fields_count` = 1 while it waits (a modal drawn over
  the saved Main Screen; callers: Warn(), TEXTBOX.c, CityScr.c, AISPELL.c). It ends on ANY mouse press
  followed by a release, anywhere, or any key except F11/F12. Fields are irrelevant. The autopilot sends
  a press+release at the screen centre.
- `Combat_Results_Scroll` (MoM/src/Combat.c ~14829-14975): 3 fields ('R' twice, full-screen hidden field with
  the Esc hotkey) plus one: a click anywhere or Esc closes it, it also closes after 400 frames; 'R' is the
  raze prompt after capturing a city. Never click 'R'.
- No selected stack (`_unit_stack_count` 0, `all_units_moved` 0), after OK/Esc on the City Screen or Q/U:
  the Main Screen registers ONLY the Wait button (246,186) 'W'. The game does not present the next stack by
  itself. Press 'W': `Stack_Action(Wait)` changes nothing and `WIZ_NextIdleStack` shows the next stack, or
  `all_units_moved` becomes 1 and the Next Turn field appears. Never use Q or U.
- Combat Auto flag: `_auto_combat_flag` WZD dseg:C432, int16 (Combat.c ~738). Reset to 0 at every tactical
  battle start; the Auto button (170,178) 'A' flips it. While it is 1 the battle loop registers ONLY a
  full-screen hidden field with the Esc hotkey, and any left click or Esc sets it back to 0. The autopilot
  clicks Auto while the flag reads 0 (5-tick spacing), then sends nothing until the battle screen closes;
  the one-field press handler is gated off that cancel field. Strategic (off-screen) combats never use it.
- Battle turn counter: `_combat_turn` dseg:C51C, int16: 0 at battle-screen start, +1 per battle turn
  (Begin_Combat_Turn), never cleared afterwards (max 51). No "battle in progress" word exists. States
  (Boss): RUNNING ON AUTO = fields_count 2 (unused slot 0 + full-screen auto-cancel field), C432 1,
  C51C increasing; RUNNING MANUAL = battle field set with the Auto button, C432 0; RESULTS SCROLL =
  fields_count 4; BACK ON MAP = Main Screen fields, C432/C51C stale; a new battle = C51C dropping to 0.
  `Wait_For_Input` shows as fields_count 1 (only the unused slot 0).
- Offers ("Mercenary for Hire", heroes): `OG_STYLE_HIRE` defaults to 1 (accept). Hire (246,160)-(294,171)
  carries hotkey 'H' when affordable and 0 when disabled; Reject (246,179)-(294,190) reads 0xEC in the
  hotkey byte. The autopilot clicks Hire when allowed and enabled, else Reject. An overland popup with one
  full-screen Esc field also shows fields_count 2 while the auto flag is stale at 1, so "running on auto"
  additionally needs the screen tracker on Combat or a battle-turn change within 150 ticks.

## Early defeats: what the screenshots show (seed-201 map, seeds 779/780/785)

Around turn 15-18 a 3-unit "Raiders" stack attacks the capital. The capital builds Spearmen from turn 1
(units first), but the main screen shows "-1 Food": each new unit eats a food the city does not have, the
food Yes/No box appears at Next Turn, 'Y' lets a unit starve, and the garrison stays at 2-3 when the
raiders arrive. Defending properly therefore needs food management (farmers on the City screen's
population row, or a Granary first), not just "Unit first". Open: the wizard's food-surplus variable and
the population-row fields are not catalogued yet.

## Food (Boss's policy and data, OG v1.31)

TOTAL FOOD (what the Main Screen shows; computed) = sum over own cities of (food_units(+0x64, unsigned
byte) - population(+0x14)) minus own units with type > 34 that are neither summoned (types 154-197,
UNVERIFIED shortcut) nor Undead (mutations +0x17 & 0x20). The starvation box appears exactly when it is
< 0. food_units is recomputed after every population-row click. City record: farmer_count +0x15.

Population row (City screen): one hidden field per non-rebel citizen at y 27..41, left to right, 9 px
apart (8 if population > 19) with one 4 px gap at min_farmers or farmer_count; the autopilot reads the
registered fields instead of computing xadd. A click on figure i SETS farmer_count = i + 1 (clamped to
the city's minimum), so clicking figure index == farmer_count adds one farmer; an unchanged +0x15
after the click means the city is maxed.

Policy: the box gets N while any city can add a farmer; before Next Turn, if TOTAL FOOD < 0, open the
city with the most workers, add farmers until >= 0 or maxed, leave through a garrison icon (or OK then
'W'), then Next Turn. Y only when every city is maxed, recorded with turn and deficit.

## Re-baseline 2026-12-02 (seed-201 save, OG_FORCE_SEED 777-785, 120 turns, 9 jobs in parallel, ~4 min wall)

| seed | result | cities,units at end |
|---|---|---|
| 777 | 120 turns | 3, 13 |
| 778 | defeated turn 96 | 1, 4 |
| 779 | 120 turns | 1, 11 |
| 780 | 120 turns | 1, 8 |
| 781 | 120 turns | 2, 11 |
| 782 | defeated turn 100 | 2, 9 |
| 783 | defeated turn 113 | 4, 16 |
| 784 | defeated turn 111 | 1, 7 |
| 785 | 120 turns | 3, 16 |

No stalls, no tick caps: every run ends at the turn target or at a Hall of Fame defeat.

## Experiments and statistics

`og-experiment.py` runs variants (a JSON of OG_STYLE_* settings) across a seed range, all seeds of a
variant in parallel, and collects each game's `metrics.json` into `results.csv`. `og-analyse.py`
summarises per variant (survival, cities, population, units, P(>=2 cities), goal = cities + pop/10),
tests across variants (ANOVA, Kruskal-Wallis, Welch t-tests vs the best), fits a statsmodels Logit of
survival and expansion on build-order features, and proposes the next orders (`--propose N`). The
statistics packages live in the project venv: `STU-Extras/.venv` (numpy, pandas, scipy, statsmodels,
scikit-learn), so run `../.venv/bin/python og-analyse.py <results.csv>` from STU-DOSBox.

### Memory and disk (OOM 2026-12-02)

Thirty-six parallel DOSBoxes (~110 MB each) plus 7 GB of run outputs in the session scratchpad took a
30 GB box with ~22 GB in use to the OOM killer (it took Boss's VS Code down). Two causes: `/tmp` here is a
RAM-backed tmpfs, so every screenshot, quick-save and log written under the scratchpad is memory
(`free` showed it as 8 GB "shared"); and the job count. Rules: at most 8 games in parallel
(`run-og-games.sh` refuses when MemAvailable < jobs*160 MB + 4 GB; `og-experiment.py` runs seeds in
chunks of `--jobs`, waits for `--reserve-gb` + 0.15 GB/game, retries a refused chunk for 30 min and
records nothing for it so a re-run picks the seeds up), and experiment outputs go to disk:
`experiments/runs/<exp>/` (git-ignored; the small `results.csv` copies live in `experiments/`).

### Dead build-order entries (exp2)

The seed-201 capital starts with Barracks, Builders' Hall and Smithy, so those entries never match a
production row, and `Settlers` outranks every entry after it while the human owns fewer than
OG_STYLE_MAX_CITIES (5) cities. The capital's effective order is therefore: Unit (while the garrison is
short), the buildings listed before Settlers, then a settler pump (logged item 211 = this race's
Settlers, 204 = its first military unit). settlers-pos4 and baseline played byte-identical games on 7 of
8 seeds checked. Entries after Settlers only matter for new outposts (they lack the three buildings).
`metrics.json` now carries `settlers_built`, `founded`, `lost`, `captures`, `first_found_turn` (per-turn
settler index tracking) so the pump's losses can be analysed.

## Experiment 1 (2026-12-02): six build orders x 12 seeds (777-788), 120 turns, goal = cities + pop/10

| variant | survival | cities [95% CI] | pop | P(>=2 cities) | goal |
|---|---|---|---|---|---|
| baseline (Unit,Granary,BuildersHall,Smithy,Barracks,Unit,Settlers,...) | 0.67 | 1.67 [0.72,2.62] | 7.8 | 0.50 | 2.44 |
| granary-settlers | 0.50 | 1.33 [0.31,2.36] | 6.2 | 0.42 | 1.95 |
| walls-early | 0.83 | 1.17 [0.71,1.62] | 6.8 | 0.33 | 1.84 |
| settlers-first | 0.42 | 1.17 [0.12,2.21] | 4.1 | 0.33 | 1.57 |
| units-heavy (garrison 5) | 0.75 | 0.92 [0.49,1.34] | 5.4 | 0.17 | 1.46 |
| settlers-early | 0.58 | 0.67 [0.25,1.08] | 4.1 | 0.08 | 1.07 |

ANOVA across variants p = 0.49 (Kruskal-Wallis p = 0.39): twelve seeds do not separate the orders. The
one near-significant contrast is settlers-early vs baseline (mixed model -1.37, p = 0.051): a settler
sent out before the second unit is lost. Mixed GLMs: walls-early has the best survival (+1.05 log-odds,
sd 0.73), settlers-early the fewest cities (-0.91, sd 0.34). The seed random effect: sd 0.60 for
survival, 0.29 for cities. Conclusion: keep the baseline, raise the seed count (cheap once the dynamic
core is pinned), and vary one thing at a time (Settlers position, CityWalls position, garrison size).
Results: `experiments/exp1-results.csv` (per-game logs in `experiments/runs/exp1/`; seeds are deterministic).

## Experiment 2 (2026-12-02): one factor at a time, 8 variants x 36 seeds (777-812), 120 turns

| variant | survival | cities [95% CI] | pop | P(>=2 cities) | goal |
|---|---|---|---|---|---|
| baseline | 0.72 | 1.92 [1.42,2.41] | 8.1 | 0.61 | 2.72 |
| settlers-pos4 (identical games to baseline: dead entries) | 0.72 | 1.92 [1.42,2.41] | 8.1 | 0.61 | 2.72 |
| settlers-pos10 | 0.81 | 1.75 [1.38,2.12] | 8.6 | 0.67 | 2.61 |
| walls-pos3 (CityWalls before Granary) | 0.94 | 1.86 [1.55,2.18] | 8.6 | 0.61 | 2.72 |
| garrison-3 | 0.53 | 1.33 [0.84,1.83] | 5.9 | 0.44 | 1.92 |
| garrison-5 | 0.89 | 1.75 [1.38,2.12] | 9.0 | 0.50 | 2.65 |
| escort-1 | 0.81 | 1.83 [1.42,2.25] | 8.2 | 0.58 | 2.66 |
| escort-3 | 0.75 | 1.94 [1.50,2.39] | 9.2 | 0.72 | 2.87 |

ANOVA p = 0.14 (Kruskal-Wallis 0.35). Linear mixed model goal ~ variant + (1 | seed), reference
escort-3: garrison-3 -0.95 (se 0.41, p = 0.019); everything else within -0.26 and p > 0.5. Seed
random-intercept variance 0.10 against residual 2.97: the seed (map) explains little, the within-seed
noise (fights, settler walks) dominates. Survival (Bayesian mixed logit, log-odds vs escort-3):
walls-pos3 +1.74 (sd 0.65), garrison-5 +1.03 (0.52), garrison-3 -1.07 (0.35). Cities (mixed Poisson):
garrison-3 -0.38 (0.14), nothing else beyond -0.11. Conclusions: a garrison of 3 loses the capital; City
Walls first buys survival at no cost in expansion; the Settlers position is a no-op (see "Dead
build-order entries"); escorts of 1-3 make no measurable difference to expansion. One stall (garrison-3
seed 791: the raze prompt, fixed). Results: `experiments/exp2-results.csv`, logs `experiments/runs/exp2/`.

## Experiment 3 (2026-12-02): what the capital builds before its settler pump, 8 variants x 36 seeds

| variant (before Settlers) | survival | cities [95% CI] | P(>=2 cities) | goal | settlers built/founded/lost | 2nd city turn |
|---|---|---|---|---|---|---|
| market (Granary, Marketplace) | 0.78 | 2.11 [1.68,2.54] | 0.75 | 3.06 | 3.3 / 1.7 / 0.5 | 66 |
| baseline (Granary) | 0.72 | 1.92 [1.42,2.41] | 0.61 | 2.72 | 3.7 / 1.6 / 1.2 | 62 |
| walls-first (CityWalls, Granary) | 0.94 | 1.86 [1.55,2.18] | 0.61 | 2.72 | 2.8 / 1.0 / 1.2 | 82 |
| walls-market | 0.89 | 1.81 [1.47,2.14] | 0.64 | 2.61 | 2.4 / 1.1 / 0.4 | 94 |
| shrine (Granary, Shrine) | 0.75 | 1.78 [1.33,2.23] | 0.58 | 2.60 | 3.3 / 1.6 / 0.6 | 66 |
| walls-escort3 | 0.81 | 1.64 [1.27,2.01] | 0.56 | 2.40 | 2.5 / 1.0 / 1.0 | 81 |
| walls-garrison5 | 0.97 | 1.47 [1.27,1.68] | 0.47 | 2.27 | 2.0 / 0.6 / 0.8 | 97 |
| no-granary (Settlers at once) | 0.61 | 0.72 [0.50,0.95] | 0.11 | 1.16 | 2.3 / 0.2 / 2.0 | 52 |

ANOVA p < 0.001 (Kruskal-Wallis p < 0.001). Mixed model goal ~ variant + (1 | seed), reference market:
no-granary -1.90 (p < 0.001), walls-garrison5 -0.79 (p = 0.016), walls-escort3 -0.66 (p = 0.044), the rest
within -0.46 (p > 0.16). Survival log-odds vs market: walls-garrison5 +2.18 (sd 0.79), walls-first +1.60
(0.66), walls-market +0.86, no-granary -0.95. Seed random-intercept variance 0.30 vs residual 1.95.
Reading: the pump loses a third of its settlers (baseline 1.2 of 3.7); without a Granary nearly all of
them (2.0 of 2.3, founded 0.2), so the early settler walks into the first monster. Walls and a garrison
of 5 keep the capital alive but delay the second city by 20-35 turns, and the extra units eat the food
that would grow it. Market is the best expansion so far (goal 3.06, 75% reach a second city), not yet
separable from baseline (p 0.31). One stall (shrine seed 800, turn 74: a settler task outlived its
dropped stack and blocked the W rule; fixed by expiring the task). Results `experiments/exp3-results.csv`.

## Experiment 4 (2026-12-02): 400 turns, and the resignations

Boss: "work your way up, find some successes; 400 turns". baseline and walls-garrison5, 16 seeds each,
400 turns (`experiments/exp4-400turns.json`). First run: all 32 games "defeated" between turns 81 and
194, none alive at turn 200, and the human still held 2-4 cities in 19 of them. Cause: when the
capital falls, `Banish_Wizard` (ReMoM CONQUEST.c:1106) shows a Confirmation_Box "There are at least N
turns remaining until you may return. Do you wish to resign?"; the fallback "click first button" took
Yes (hk 89 is registered first). Across exp2-4, 85 of 153 "defeats" ended with 2+ cities held, i.e.
most were resignations. The survival figures of exp2 and exp3 therefore mean "capital never fell by
turn 120", not defeat.

Fix: the first Confirmation_Box after the banishment transition (`s_WIZARD.casting_spell_idx` at +0x52
becomes 214 = Spell Of Return, MOM_DAT.h:1481 / Spellbook.h:240) is the resign box: click No. Later
boxes while banished are ordinary. Any Yes/No box is now handled by one rule at the top of the policy:
resign box -> No; a box after our Next Turn click -> Boss's food policy (N and farmers, Y only when
every city is maxed, or when the box has come back twice); anything else -> No. The food box was also
unreachable for the basic block when the box's four fields hid the overland (nvis 4), and a No there
plus an immediate Next Turn click re-opened it forever. `metrics.json` carries `banished`.
Seed 783 baseline: died at turn 81 before, now banished at 81, plays on to 242 (last city lost).
First-run data kept in `experiments/exp4-resigning-results.csv`; the rerun is `experiments/runs/exp4/`.

Rerun with the fix (never resign), 16 seeds each, 400 turns:

| variant | alive at turn 100 / 150 / 200 / 250 / 300 | end turns (median) | max cities | settlers built/founded/lost |
|---|---|---|---|---|
| baseline | 16 / 9 / 5 / 2 / 1 | 111-315 (156) | 2.9 | 5.4 / 2.1 / 2.9 |
| walls-garrison5 | 16 / 11 / 1 / 0 / 0 | 120-216 (160) | 1.9 | 2.9 / 1.0 / 1.7 |

Baseline's capital fell at turns 81-155 (median 127) in 12 of 16 games; playing on banished adds 30-150
turns (one game reached turn 315 and the tick cap, now 100 ticks/turn). walls-garrison5 holds the
capital longer (median 130, and 8 games never saw the resign box because the capital was the only
city, so its fall ended the game outright) but with 1-2 cities it is dead by turn 216. Nobody is alive
at turn 350. Reading: the AI armies arrive around turn 110-150 whatever the capital does; a second
and third city is what keeps a game going after that. Three stalls: two on a 13-field screen with no
buttons (turns 117/156, see below), one on an idle overland with fields_count 1 (Wait_For_Input;
the basic block pressed Esc; now a press+release). Results `experiments/exp4-results.csv`.

## Experiment 5 (2026-12-03, running): toward a coin flip at turn 200

Boss: target = alive at turn 200 in half the games, then 400; escort 1 is enough; basic may appease
in diplomacy. Variants (`experiments/exp5-strong-garrison.json`, 16 seeds, 400 turns): baseline;
strong (OG_STYLE_UNIT=strong: the Unit entry takes the strongest class <= 5 offered, classes from
UNITTYPE.h names: spearmen 1, bowmen 2, swordsmen 3, cavalry 4, halberdiers/pikemen 5, elites 6);
walls-strong-e1; walls-strong-g5-e1. Smoke: strong picks High Men Swordsmen (205) over Spearmen (204).
Also new: a hidden Esc field with no buttons (hero Items / Fortress Vault screen) -> Esc; an idle
overland with fields_count 1 -> press+release (Wait_For_Input); tick cap 100 ticks/turn.

Results (16 seeds each; "alive" = the game had not ended by that turn):

| variant | alive at 100 / 150 / 200 / 250 / 300 / 400 | end turn (median) | capital falls (median) | max cities | settlers built/founded/lost |
|---|---|---|---|---|---|
| baseline | 15 / 11 / 4 / 2 / 1 / 1 | 174 | 137 | 3.0 | 5.6 / 2.2 / 3.1 |
| strong | 14 / 10 / 5 / 3 / 3 / 1 | 164 | 116 | 2.2 | 4.8 / 1.2 / 3.4 |
| walls-strong-e1 | 14 / 9 / 2 / 1 / 1 / 0 | 160 | 141 | 1.8 | 3.4 / 0.8 / 2.5 |
| walls-strong-g5-e1 | 16 / 10 / 6 / 3 / 2 / 1 | 170 | 170 | 1.7 | 3.8 / 0.7 / 2.9 |

First games to reach turn 400: one each in baseline, strong and walls-strong-g5-e1 (seeds differ). Mixed
model on the expansion goal: no variant differs from strong (p > 0.1). Walls + strong + garrison 5 moves
the capital's fall from turn 137 to 170 and gives the best turn-200 count (6 of 16 = 38%), still short
of the coin flip. Swordsmen (205) replaced Spearmen (204) as the garrison pick 1270 : 342 (outposts
without Barracks still get Spearmen). Settler losses stay at half or more of the settlers built, in every
variant: that is the expansion ceiling. Five stalls, all on the hero Items / Vault screen: Esc taps do
not leave it (same as the diplomacy screen); see the wedge list. No AI proposal screen appeared in any
of the 64 games: the four diplomacy orders seen (16, 19, 39, 41) register one full-screen field and no
choices, so appeasement means the human opening diplomacy and proposing, not answering offers.
Results `experiments/exp5-results.csv`.

## Combat and settler logs (2026-12-03)

Boss: "log combat so you figure out why you are losing - units on both sides, with levels, effects,
and enchantments, actions, spells" and "log where and how each settler dies".

- **Combat**: while the Combat screen is up the autopilot reads `battle_units` (far pointer at
  DGROUP 922A, `s_BATTLE_UNIT` 110 bytes, MOM_DAT.h:1891) every other tick and keeps the last valid
  state (after a battle the memory is freed and turns to garbage; a snapshot is valid only when the
  human is attacker or defender, every unit's controller matches its overland owner, types <= 198).
  The first valid snapshot is the start, the last one the end. Rows go to `game_N_combat.csv`: one per
  unit per phase with side, type/name (UNITTYPE.h), hero slot, level, XP, figures, hits, melee, ranged,
  to-hit, defense, resist, status (bus_: 0 active, 2 fleeing, 4 dead, 6 gone), damage (3 kinds),
  enchantments (unit, item), combat effects, abilities, action, grid position, mana, plus the
  enchantments gained and damage taken since the start. The header has attacker/defender player,
  square, `at_city` (1 ours, 2 theirs, 0 field), walls, combat turn, auto flag. A one-line summary per
  phase goes to the log (`COMBAT #n start|end`). Spells cast in combat are not captured yet: that needs
  a probe on the combat spell routine (the casting globals are at C8AC/C8B0, MoM-dseg-layout.csv).
- **Settlers**: per turn each human settler is snapshotted with its escorts (other human units on its
  tile) and distance to the nearest own city; when the count drops, every vanished settler is logged as
  `SETTLER LOST turn= at= d_home= escorts= combat_this_turn=` (or FOUNDED when a city now stands there).
- **TSV and context (Boss, 2026-12-03)**: data files are tab-separated from now on (`turns.tsv`,
  `combat.tsv`, `results.tsv`; readers still accept the older CSVs). So the combat rows compare across
  games, each carries the game's difficulty, the battle plane and terrain code, the enemy player and
  its personality and objective (e_AI_PERSONALITY / e_AI_OBJECTIVE, s_WIZARD +0x18/+0x1A), both fames,
  the relations both ways (Visible_Rel), the enemy's treaty status, hostility, hidden relation and
  contact stage toward us (s_WIZ_DIPL at +0x128). Per game, `game.tsv` holds the setup (style
  settings, seed, turns, difficulty, magic, land size, players) and `wizards.tsv` one row per wizard
  (name, race, banner, personality, objective, fame, skill, spell books per realm).
- **Analysis**: `og-combat.py <run dirs>`: per-battle lines, win rate by role (defend city / defend
  field / attack), city defence by walls, the enemy compositions that beat us, our compositions when
  we lost, settler losses by distance, escorts and battle.

First data (seed 783, 120 turns): one Orc Halberdier attacking the capital kills one Spearman each time
and dies; two Barbarian Swordsmen (L2, L3) wipe a settler and its two Spearmen escorts one square from
home. Spearmen L1 are the problem, not the escort count.

Experiment 6 (baseline vs walls-strong-g5-e1, 16 seeds, 400 turns; `experiments/exp6-results.csv`,
261 battles; roles re-derived from the logs' city lists because the live city table is relocated
during a battle): defending a city we win 77% of 136 battles (3.9 of ours vs 1.6 of theirs, 1.1 units
lost per battle) and City Walls change nothing in auto-resolve (79% with, 77% without); in the field
we win 48% of 122 battles and lose 1.7 units per battle; the three attacks we made were all lost. The
compositions that beat us: single Orc Halberdiers (L1-L2, 13 times), Barbarian Spearmen+Swordsmen L2,
War Bears, Hell Hounds; ours when we lost: lone Spearmen or Swordsmen, or Spearmen L0-L1 pairs.
Field battles are the settler expeditions: a settler with one or two level-1 units is a coin flip
against anything that wanders by.
Walls and the decision to attack (exp6): the AI attacked the walled capital 5.3 times per 100 turns
after the walls stood, against 1.6 before them and 1.4 for baseline, which never built walls. So walls
neither deter the attack nor change its outcome in auto-resolve. The exp3 survival gain of walls-first
is a side effect: walls cost early production, the first settler leaves later, and the capital keeps
its units when the raids start (walls-first built 2.8 settlers to baseline's 3.7).

Options added (2026-12-03, Boss: "go ahead with all three"): `OG_STYLE_ESCORT_PICK=strong` (escorts are
the highest class and level in the city, not the first rows), `OG_STYLE_SETTLERS_FOOD=1` (no Settlers
while total food <= 0, the condition under which they are disbanded in the city). Experiment 7
(`experiments/exp7-escort-food.json`) tested them on top of walls-strong-g5-e1 at 400 turns (results below).
Settlers: 150 ended, 45 founded a city. Of the losses, ~37 were in a battle, ~23 came with a food-box
Y (starvation disbands), and ~44 vanished without either (36 of all endings happened inside a city).
The log now marks `in_city` and labels FOUNDED only when a new own city appears on the tile.

## Experiment 7 (2026-12-03): strong escorts, food gate, and where the settlers really go

Setup: walls-strong-g5-e1 as control; `OG_STYLE_ESCORT_PICK=strong`, `OG_STYLE_SETTLERS_FOOD=1`, and both;
seeds 777-792, 400 turns, 8 jobs; 13 min wall. Results: `experiments/exp7-results.tsv`, run dir
`experiments/runs/exp7/` (TSV turn, game, wizard and combat logs per game).

| variant | alive at 200 | alive at 400 | median end turn | settlers built / founded / lost (median) | banished |
|---|---|---|---|---|---|
| control | 6/16 | 1/16 | 170 | 4 / 1 / 3 | 3 |
| escort-strong | 6/16 | 1/16 | 170 | 4 / 1 / 3 | 3 |
| food-gate | 7/16 | 1/16 | 168 | 3 / 1 / 1.5 | 3 |
| both | 7/16 | 1/16 | 168 | 3 / 1 / 1.5 | 3 |

- **escort-strong is a no-op under this build.** Every field of every game matches control. The env reached
  Lua (game.tsv shows `OG_STYLE_ESCORT_PICK strong`); the escort sets chosen are identical (Swordsmen L2 x84,
  L3 x74, L1 x18). Cause: `OG_STYLE_UNIT=strong` makes the city build Swordsmen only, and the first row of
  the unit stack is the oldest unit, which is also the highest level. "First" already was "strongest".
- **Food gate halves settler losses** (median 3 -> 1.5) and does not move survival.
- **Combat, 466 battles:** city defence 389, 79% won (no walls 84%, walls 73%: walls arrive when the
  enemy stacks are stronger); field 75, 37% won; our attacks 2, 0%. Winning enemy stacks: Barbarian
  Swordsmen L4 x2, Barbarian Shaman L2-3 pairs, Skeleton / Ghoul stacks. Our losing stacks: a lone
  Swordsmen L3 (16 times), settler + Swordsmen L3 (8).
- **Walls vs the AI's decision to attack, 64 more games:** 1.8-1.9 city battles per 100 turns before
  walls, 5.8-5.9 after, in all four variants. Same as exp6.
- **The unexplained settler losses are gold.** Control: 50 losses; 8 in a battle, 17 inside the city,
  25 in the field with no battle that turn. In the no-battle field losses the treasury is 0-2 gold
  (median 0 at t-1; 56% at <= 0) and the human unit count drops by 3 in that turn, against 10-15 gold
  at battle losses. Inference (not a confirmed rule): the game disbands units for lack of gold, and a
  garrison of 5 plus walls, escorts and settlers costs more upkeep than one city with its Marketplace
  queued after Settlers brings in. The food gate covers the in-city half; a gold gate (no new units while
  the treasury is empty or gold falls turn over turn) is the next lever.
- Harness note: the three experiment waiters (`while pgrep -f ...`) matched their own shell and spun for
  two hours after the drivers finished. Drivers now run as the plain background command.

## Experiment 8 (2026-12-03): the gold gate, and Marketplace first

Setup: control = exp7's food-gate variant (walls-strong-g5-e1 + `OG_STYLE_SETTLERS_FOOD=1`), reproduced
exactly (same 16 end turns as exp7: the runs are deterministic per seed). market-early moves Marketplace
ahead of BuildersHall/Smithy/Barracks/Settlers. gold-gate = new `OG_STYLE_GOLD_MIN=30`: no Unit or
Settlers while the treasury is below 30 gold or fell since last turn (buildings still get built).
Seeds 777-792, 400 turns, 8 jobs, 13 min. Results `experiments/exp8-results.tsv`, run dir `experiments/runs/exp8/`.

| variant | alive at 200 | alive at 300 | alive at 400 | median end turn | settlers built / founded / lost (median) | banished |
|---|---|---|---|---|---|---|
| control | 7/16 | 3/16 | 1/16 | 168 | 3 / 1 / 1.5 | 3 |
| market-early | 6/16 | 1/16 | 0/16 | 176 | 2 / 1 / 1.0 | 10 |
| gold-gate | 4/16 | 1/16 | 1/16 | 170 | 2 / 1 / 0.0 | 4 |
| both | 5/16 | 1/16 | 1/16 | 176 | 2 / 1 / 1.0 | 6 |

Settler losses by class, with the treasury one turn before the loss:

| variant | in battle (median gold) | in the city (gold, share at <= 2) | field, no battle (gold, share at <= 2) |
|---|---|---|---|
| control | 14 (113) | 7 (1, 86%) | 20 (1, 95%) |
| market-early | 11 (43) | 5 (2, 60%) | 18 (1, 61%) |
| gold-gate | 10 (184) | 0 | 2 (302, 0%) |
| both | 16 (91) | 0 | 7 (2, 71%) |

- **The gold gate removes the no-battle losses** (20 -> 2, and the two remaining happen with a full
  treasury, so they are something else, probably a missed short battle). The exp7 inference holds up under
  intervention: settlers and escorts vanish because the treasury hits zero. Founded cities are unchanged
  (median 1): the gate builds fewer settlers (2.1 vs 3.7) and the same number arrive.
- **Survival does not move.** The capital falls at median turn 168-176 in every variant; alive at 200 is
  4-7 of 16. Settler attrition was never the binding constraint on the basic style; the capital's fall is.
- **Marketplace first is worse**: 10 banishments, no game at 400. The early income buys nothing that
  holds the capital, and the garrison arrives later.
- Combat, 456 battles: city defence 74% won (walls 72% vs 76%), field 31%, attacks 3 of 7. Single Orc
  Halberdiers L1-2 took cities 14 times, always against L0 Spearmen/Swordsmen garrisons; the stacks that
  beat full garrisons are Barbarian Spearmen/Shaman L2-3 x5, Hell Hounds pairs, Demons, Ghoul/Zombie packs.
- Walls still triple the attack rate (1.7-1.8 -> 5.8-7.7 city battles per 100 turns).

## How the capital falls (exp8, 43 of 60 defeats with a logged capital battle)

`og-combat.py` now prints a "capital falls" section: the last lost battle at city 0 of each defeated
game, both sides, and the raid sequence before it. Two failure modes of about equal weight:

- **Full garrison beaten (23):** 4-7 Swordsmen/Spearmen L0-3 lose to Barbarian stacks of 2-6 at L2-4
  (Spearmen x5, Shaman pairs, Swordsmen L4 pairs, Bowmen), to undead packs (Skeletons x3 + Zombies,
  Ghouls x3) and to single Demons / Hell Hound pairs. Wizard 3 (personality 4, objective 4, Barbarians)
  took 24 of the 43 capitals. Side 5 took 10 (reading: raiders and lair monsters, not a wizard).
- **Thin garrison picked off (15):** the capital had 1-2 units, often a single L0 Swordsmen, and fell
  to one Orc Halberdiers L1-2. Two different causes:
  - control: bankruptcy. 15 of 16 control games disband units at 0 gold (median 5.5 units, first
    broke turn 100); control game 5 went gold 69 -> 0 and units 5 -> 1 between turns 60 and 85, no battle.
  - gold-gate: the gate itself. Treasury 69 -> 30 over 30 turns, falling 1-3 a turn, so the "falling"
    clause kept the gate shut while the capital held one unit (gold-gate game 6: 5 units at 83, 1 at 106
    and 116, lost 1v1). Fix: `OG_STYLE_GOLD_FALL=2x` (falling only counts below 2*MIN) and
    `OG_STYLE_GARRISON_FLOOR=2` (a city under 2 units builds a Unit regardless of the gate).
- Raids in the 20 turns before the fall: none in 21 games, one in 17. The capital is not worn down by
  a siege; one stack arrives and wins.
- Gold income is flat: median change per turn 0 in all variants over turns 50-150.

## Experiment 9 (2026-12-03): gate fix, no walls, Armory

`experiments/exp9-gate2-walls-armory.json`, seeds 777-792, 400 turns: control = exp8 gold-gate;
gate2 = `OG_STYLE_GOLD_FALL=2x` + `OG_STYLE_GARRISON_FLOOR=2`; gate2-nowalls drops CityWalls from the
build order (walls triple the raid rate and do nothing in auto-resolve); gate2-armory adds Armory after
Barracks so the strong pick can reach Halberdiers (tier 5). Smoke (seed 783, 150 turns): 6 gate flips,
0 errors, pop 15 vs 9 under the exp8 gate.

Results (`experiments/exp9-results.tsv`):

| variant | alive at 200 | alive at 300 | alive at 400 | median end turn | founded (median) | max cities (mean) | banished |
|---|---|---|---|---|---|---|---|
| control (exp8 gold-gate, reproduced) | 4/16 | 1/16 | 1/16 | 170 | 1 | 1.94 | 4 |
| gate2 | 4/16 | 2/16 | 0/16 | 178 | 1 | 1.81 | 6 |
| gate2-nowalls | 2/16 | 0/16 | 0/16 | 168 | 2 | 2.62 | 9 |
| gate2-armory | 3/16 | 2/16 | 1/16 | 154 | 0 | 1.75 | 5 |

- The gate fix removes the gate-induced thin capitals but the capital still falls at the same time:
  gate2 capital falls 5 full / 6 thin, control 5 / 5. The thin ones are now units away in the field.
- No walls: more expansion (2.6 cities, founded 2) and the worst survival. City defence 63% won
  against 72-78% with walls available, and the raid rate without walls is 3.1/100 turns over the whole
  game: the "walls triple the raids" effect is mostly time (later game, stronger AI), not the walls.
- Armory: Halberdiers do not appear in time to matter; first city founded later (turn 147).
- Ten policy variants so far (build order, garrison, unit class, walls, escorts, food gate, gold gate)
  leave survival at 200 between 2 and 7 of 16. The capital falls to one strong stack at turn 150-180
  whatever the single city builds. The lever has to be economic (tax rate, more cities earlier) or
  diplomatic. Boss (2026-12-03): units are disbanded for unpaid upkeep (end-of-turn scroll says so);
  player 5 is the neutral player (neutral cities, raiders, monsters); the tax rate is on
  Advisors -> Tax Rate. `game.tsv` now records `tax_rate` (s_WIZARD +0x58).

## Tax rate (probe-tax.lua, 2026-12-03)

Boss: "click the advisors button, then click tax rate, and see for yourself." `lua-examples/probe-tax.lua`
(run with `OG_LUA=$PWD/lua-examples/probe-tax.lua ./run-og-games.sh ... --turns 1`) reads
`s_WIZARD.tax_rate` (+0x58) and dumps the field table. On the start save the human wizard is at
**tax_rate 2 = 1 gold per population, 20% unrest** (the row marked `*`).

- Main screen top bar: Game (7,4)-(45,15) 'G', Spells 'S', Armies 'A', Cities (140,4)-(182,15) no hotkey,
  Magic 'M', **Info (226,4)-(268,15) 'I'**, Plane 'P'. Info opens "Select An Advisor" (screen Advisor, 14):
  nine rows (101,39)-(215,164), 14 px each: Surveyor F1, Cartographer F2, Apprentice F3, Historian F4,
  Astrologer F5, Chancellor F6, **Tax Collector F7**, Grand Vizier F8, Mirror F9; Esc field (0,0)-(319,199).
- **F7 from the main screen opens "Tax Per Population" directly** (screen Advisor again). Seven rows
  (93,53)-(224,66) ... (93,137)-(224,150), 14 px each, index = tax_rate: 0 gold 0% unrest, .5 gold 10%,
  1 gold 20%, 1.5 gold 30%, 2 gold 45%, 2.5 gold 60%, 3 gold 75%. `tax_unrest_pct_table[7]` (MOM_DAT.c:752).
- `game.tsv` now records `tax_rate`. `OG_STYLE_TAX=<0..6>` (below) sets it once at game start.

## Experiment 10 (2026-12-03): tax rate

`experiments/exp10-tax.json`: control = exp9 gate2 (reproduced per seed); tax3/4/5 = `OG_STYLE_TAX` 3, 4, 5
(1.5, 2, 2.5 gold per population at 30 / 45 / 60% unrest), set by F7 on the first turn (16/16 confirmed in
each variant). Seeds 777-792, 400 turns. Results `experiments/exp10-results.tsv`.

| variant | alive at 200 | alive at 400 | median end turn | founded (median) | max cities (mean) | gold at 100 / 150 (median) | units at 150 |
|---|---|---|---|---|---|---|---|
| control (1 gold) | 4/16 | 0/16 | 178 | 1 | 1.81 | 24 / 49 | 8 |
| tax3 (1.5 gold) | 4/16 | 1/16 | 165 | 1 | 2.06 | 117 / 351 | 10 |
| tax4 (2 gold) | 4/16 | 0/16 | 176 | 2 | 2.19 | 295 / 536 | 9 |
| tax5 (2.5 gold) | 0/16 | 0/16 | 126 | 0 | 1.12 | 279 / 759 | 5 |

- 2 gold per population ends the bankruptcy and doubles expansion (goal 0.57 vs 0.06, 2 cities founded
  median) but the capital still falls at the same time to the same stacks: 6 full garrisons beaten, 4 thin.
- 2.5 gold (60% unrest) is a collapse: 3 units at turn 50, no settlers, every capital picked off thin by
  turn 126, mostly by the neutral player's raiders.
- The treasury now sits unused (300-750 gold). The style never buys. Next lever: Buy on the City screen
  when the treasury is above a reserve, converting gold into the garrison and the buildings directly.

## Buy (OG_STYLE_BUY_MIN) and experiment 11 (2026-12-03): the first coin flip

`OG_STYLE_BUY_MIN=N`: once a turn, while the treasury is at least N, right-click the first own city on
view whose production is a real item, press Buy (214,188) 'B', answer the "Do you wish to spend N Gold by
purchasing ...?" box with Yes, leave. Source: the price is 4x / 3x / 2x the production cost by progress
(City_ovr55.c:1469); the Buy button is not registered when the price exceeds the treasury or one turn of
production is left (CityScr.c:620-623, 1523), which the task logs as "BUY skipped". metrics.json and
results.tsv carry `bought` and `gold_spent`. Smoke (seed 783, 120 turns): 2 purchases, 220 gold, 0 errors.

`experiments/exp11-buy.json`: control = exp10 tax4; buy = BUY_MIN 150; buy-g8 = + garrison 8 (so the
purchases are units); buy-g8-armory = + Armory after Barracks.

Results (`experiments/exp11-results.tsv`), control = exp10 tax4 (reproduced):

| variant | alive at 200 | alive at 300 | median end turn | purchases (median) | gold spent (median) | city defence won |
|---|---|---|---|---|---|---|
| control | 4/16 | 0/16 | 176 | 0 | 0 | 77% (156 battles) |
| buy (reserve 150) | 6/16 | 1/16 | 175 | 10 | 686 | 78% |
| buy-g8 | **10/16** | 1/16 | **228** | 23 | 1574 | 81%, garrison 6.2 |
| buy-g8-armory | 9/16 | **3/16** | 212 | 18 | 1212 | 85%, 0.61 units lost per battle |

- With a garrison target of 5 the purchases go to settlers and buildings (88 settlers bought) and nothing
  changes. With a target of 8 they go to Swordsmen (464 purchases) and the capital holds twice as long:
  alive at 200 goes from 4 to 10 of 16, the first time the basic style reaches Boss's coin flip.
- The Armory variant loses fewer units per battle and is the only one with 3 games past turn 300.
- The treasury is now spent (91-130 gold at turn 100-150 against 295-536 unspent in control).

- **Where the garrison goes: it starves.** The capital's food runs at -1 or -2 with the farmers maxed, the
  food box is answered Y (Boss's rule: Y only when every city is maxed), and one unit starves a turn:
  459 units lost with no battle and gold above 50 in 16/16 buy-g8 games (1356 food boxes answered Y;
  control 230 units, 164 boxes). Purchases mask it until the treasury falls below the reserve; seed 792
  then went from 8 defenders at turn 213 to 1 at 250 and fell to a single Lizardman Swordsmen.
- Correction: High Men have no Halberdiers in UNIT_NAME (104-112: Spearmen, Swordsmen, Bowmen, Cavalry,
  Priests, Magicians, Engineers, Settlers, Pikemen); the "Halberdiers" in the Armory games' logs are
  enemy Orcs. The Armory variant's garrisons are all Swordsmen; whatever it changed, it was not the unit
  class. Pikemen (112) need the Fighters Guild.
- Experiment 12 (`experiments/exp12-units-food.json`): `OG_STYLE_UNITS_FOOD=1` (no Unit built or bought
  while total food <= 0, garrison floor excepted), alone, with tax 1.5 gold, and with Granary,
  Marketplace, Farmers Market before the military buildings.

## Experiment 12 (2026-12-03): the units-food gate

`experiments/exp12-units-food.json`, control = exp11 buy-g8-armory (reproduced). Results `experiments/exp12-results.tsv`.

| variant | alive at 200 | alive at 300 | alive at 400 | median end turn | units starved (no battle, gold > 50) | food boxes Y | gold at 200 (median) |
|---|---|---|---|---|---|---|---|
| control | 9/16 | 3/16 | 0/16 | 212 | 395 | 725 | 144 |
| ufood | 8/16 | 1/16 | 1/16 | 197 | 150 | 38 | 702 |
| ufood-tax3 (1.5 gold) | 7/16 | **4/16** | **2/16** | 164 | 184 | 112 | 119 |
| ufood-foodfirst | 8/16 | 2/16 | 1/16 | 206 | 178 | 51 | 1156 |

- The gate does what it says (starvation down by 60%, food boxes by 95%) and survival at 200 does not
  move: the capital holds the same 9-10 units either way, and the saved gold piles up again (700-1150 at
  turn 200). Food, not gold, caps the garrison at about 9-11 units for one city of pop 14-17.
- tax3 is the best late game so far (4 at 300, 2 at 400: seeds 777 and 787) and the worst opening: seeds
  780, 785, 792 fell at turn 18, two L0 units against one Orc Halberdiers L0 from the neutral player,
  because the lower income shut the gold gate before the third unit (control had 4 defenders there).
- What beats the capital now: full garrisons of 6-9 Swordsmen L0-3 against Barbarian stacks of 4-7 at
  L2-4 with heroes (Thief, Bard, Beastmaster, Ranger) and summons; all Swordsmen (tier 3) on our side.

## Experiment 13 (2026-12-03): Pikemen and the opening floor

`experiments/exp13-fighters-floor.json`, base = exp12 ufood-foodfirst: fighters = FightersGuild after
Armory (High Men Pikemen, UNIT_TIER 5, so the strong pick takes them); floor4 = `OG_STYLE_GARRISON_FLOOR=4`
(units get built under 4 defenders whatever the gold gate says: the turn-18 raid); both.

Results (`experiments/exp13-results.tsv`):

| variant | alive at 200 | alive at 300 | alive at 400 | median end turn | Pikemen share of own combat rows | city defence won | units lost per city battle |
|---|---|---|---|---|---|---|---|
| control (exp12 ufood-foodfirst, reproduced) | 8/16 | 2/16 | 1/16 | 206 | 0% | 84% | 0.58 |
| fighters | 7/16 | 3/16 | 0/16 | 188 | 55% | 89% | 0.16 |
| floor4 | 7/16 | 1/16 | 0/16 | 191 | 0% | 81% | 0.74 |
| fighters-floor4 | **10/16** | 2/16 | 1/16 | 207 | 35% | 88% | 0.24 |

- The Fighters Guild works: the strong pick takes Pikemen as soon as they are offered, and a Pikemen
  garrison loses a quarter of the units per city battle that a Swordsmen garrison does. Only 3 capitals
  with 4+ defenders were beaten in each Pikemen variant against 7 in control.
- Survival barely moves because most defeats are no longer a lost capital battle (fighters: 4 logged
  capital falls for 16 defeats); see the next section for where those games end.

## The garrison walked out: the Wait_For_Input click (found 2026-12-03, exp13)

Seeds 778 and 790 ended at turns 94 and 85 with the capital intact, 6 and 4 units alive, gold in the
bank and no battle logged: the Hall of Fame came straight after an idle overland turn. The last screenshots
show the whole garrison standing on the tile north-east of the city. Cause: the idle-overland rule for the
one-field Wait_For_Input state pressed at screen (159,99), the map centre. The press lands on the one-field
screen, the fields re-register, and the release lands on the map field, which orders the active stack
(the garrison, selected on leaving the City screen through the garrison icon) to move to that tile
(Scan_Field: a held press resolves on release from the field under the pointer). The enemy then walks
into the empty city: no combat, immediate defeat. Both Wait_For_Input sites now press at (280,120) on the
side panel, where no field is registered.

Defeats with no battle in the final two turns, by variant: exp11 2-6 of 16, exp12 1-4, exp13 2-8 (fighters
8: 85, 94, 108, 116, 163, 267, 298, 371). Some of those may still be short battles the tracker missed.
Experiment 14 reruns the four exp13 variants with the fix (`experiments/runs/exp14`).

## Experiment 14 (2026-12-03): experiment 13 rerun with the click fix

Same four variants and seeds (`experiments/exp13-fighters-floor.json`), autopilot with both Wait_For_Input
presses moved to the side panel. Results `experiments/exp14-results.tsv`.

| variant | exp13 alive at 200 / 300 / 400 | exp14 alive at 200 / 300 / 400 | median end turn exp13 -> exp14 | city defence won | units lost per city battle |
|---|---|---|---|---|---|
| control (food-first, garrison 8, buy, tax 2) | 8 / 2 / 1 | 9 / 5 / 2 | 206 -> 236 | 83% | 0.69 |
| fighters | 7 / 3 / 0 | **10 / 7 / 1** | 188 -> **280** | 90% | 0.54 |
| floor4 | 7 / 1 / 0 | 7 / 1 / 0 | 191 -> 198 | 83% | 0.76 |
| fighters-floor4 | 10 / 2 / 1 | **12** / 3 / 1 | 207 -> 214 | 88% | 0.22 |

- The fix is worth about 30-90 turns of median life. fighters now reaches turn 300 in 7 of 16 games,
  the first near coin flip at 300; fighters-floor4 is 12 of 16 at 200.
- What still takes the Pikemen capitals: Barbarian Shaman stacks at L3-4 (4-6 of them) and hero-led
  stacks (Beastmaster L4, Bard L4, Sage L4) against Pikemen L1-2; the neutral player is gone from the list.
- Defeats with no battle in the final two turns remain at 1-5 per variant (see below).

## Remaining no-battle defeats and the garrison column (2026-12-03)

After the click fix, 1-5 defeats per exp14 variant still end with no battle in the final two turns
(fighters-floor4: seeds 780, 782, 785, 786, 791 at turns 168-213). Seed 782's last screenshot again shows
the stack one tile south-east of the city, but its action log has no stray map click: every left click
maps to a field (Auto, Buy, the purchase Yes at (169,114)-.., the garrison icon, citizens), and `key(k, f)`
clicks the field when there is one. The remaining mover candidates are the settler arrow keys with the
wrong stack active and the explore rule; neither shows in those games' notes. Instrument instead of
guess: `turns.tsv` now has `p0_cap_garrison`, the human units on the first own city's tile each turn, so
the walk-out turn is visible directly. Experiment 15 (`experiments/exp15-tax3-g9.json`: fighters base,
tax 1.5, garrison 9, both) is the first run with it.

## Experiment 15 (2026-12-03): garrison 9, and the walk-outs caught

`experiments/exp15-tax3-g9.json`, base = exp14 fighters (control reproduced it seed for seed). Results
`experiments/exp15-results.tsv`.

| variant | alive at 200 | alive at 300 | alive at 400 | median end turn | purchases (median) |
|---|---|---|---|---|---|
| control (fighters) | 10/16 | 7/16 | 1/16 | 280 | 18 |
| g9 (garrison target 9) | **12/16** | **9/16** | **3/16** | **335** | 12 |
| tax3 (1.5 gold) | 8/16 | 2/16 | 0/16 | 188 | 6 |
| tax3-g9 | 8/16 | 5/16 | 3/16 | 199 | 8 |

- Garrison 9 is the first coin flip at turn 300. tax 1.5 again loses seeds 780, 785 and 792 at turn 18
  (two defenders, gold gate shut) and is dropped.
- `p0_cap_garrison` catches the walk-outs: control 5 games, tax3 5, g9 1, tax3-g9 1. In most the turn's
  notes show a settler moving by arrow key ("settler 117 ... key up toward (19,21)") while the capital's
  garrison goes 7-8 -> 0: the arrow key moved the whole stack, not the settler and its escort. The rest
  coincide with "city 0 off view; open city N; city task timed out". Guard: no arrow key unless the
  presented stack is on the settler's tile and at most 1 + escort units are active.

## The second walk-out path: a right-click on a city right after Done (2026-12-03)

The turn line now ends with `stacks: (20,23,0)x8 (19,23,0)x2 ...` (every human unit grouped by tile). On
seed 784 (garrison 8) it shows the eight-stack leaving the capital at turn 135 and walking (21,23),
(22,22), (23,22), (24,21): straight to the second city, which the policy had just right-clicked to open
("open city 29 at (210,83)", then "city task timed out at stage open"). In that turn three Done clicks
went to the presented eight-stack and the right-click followed in the next tick: the Done release and the
right-click press land in the same input poll, the stack is still selected, and the right-click on a
tile is a move order for it. The settler arrow keys were innocent (the guard on them never fired).

Guards: `STACK.recent_done()` is true for 4 ticks after any "key d" / Done action; the city-open rule
waits instead of right-clicking, and the food and buy tasks skip the turn. `_unit` (BD8E) cannot serve
as "something is selected": it keeps the last leader when nothing is, and a Done-until-clear loop
stalled the game at turn 1. Experiment 16 (`experiments/exp16-g9-guard.json`, garrison-9 base: control,
floor4, escort0, buy100) is the first run with both guards; its logs carry `p0_cap_garrison` and the
stacks note, so any remaining walk-out can be read turn by turn.

## Experiment 16 (2026-12-03): a regression that found the real mover

`experiments/exp16-g9-guard.json` (garrison-9 base + the Done-timing guard; floor4, escort0, buy100).
Results `experiments/exp16-results.tsv`: control 8/16 at 200, 5/16 at 300, median 203, against 12 / 9 /
335 for the same settings in exp15. Seeds 780, 785 and 792 fell at turn 18 in all four variants.

- The regression: the guard *skipped* the buy and food tasks when a Done had just been sent, and the
  end-of-turn check always follows the turn's Done click, so no purchase ever fired. In exp15 the
  capital bought City Walls at turn 16 and two Spearmen held the turn-18 raid behind them. The guard now
  *waits* a few ticks instead ("wait (Done just sent; buy next tick)").
- The real walk-out mover: `stuck N: click field (0,0)-(319,199)` presses a full-screen field at its
  centre, (160,100), the map centre, world (21,22) under the usual view origin; with a stack selected
  that is a move order. Every remaining walk-out (floor4 seed 781, buy100 seeds 786/789/791) moved the
  garrison to (21,22), and the action log of the turn starts with `click OG.f0_0_319_199`. `click()` now
  presses any full-screen field at (280,65) on the side panel (between the minimap and the unit window;
  (280,120) was unit slot 4 of a presented stack), and the explore and combat-hung presses go there too.
  No map-centre literal is left in the script.
- Smokes: seed 780 buys walls at 16 and survives 18 again; seed 789 (buy100) shows no walk-out through
  195 turns with 668 full-screen presses. Experiment 17 reruns the exp16 variants with these fixes.

## Experiment 17 (2026-12-03): experiment 16 rerun with the fixes

`experiments/exp16-g9-guard.json` again (garrison-9 base; floor4, escort0, buy100), autopilot with the
full-screen presses on the side panel and the buy/food/city-open waits. Results `experiments/exp17-results.tsv`.

| variant | alive at 200 | alive at 300 | alive at 400 | median end turn | purchases (median) |
|---|---|---|---|---|---|
| exp15 g9 (same settings, older script) | 12/16 | 9/16 | 3/16 | 335 | 12 |
| exp16 control (skipping guard) | 8/16 | 5/16 | 2/16 | 203 | 6 |
| exp17 control | 12/16 | 5/16 | 1/16 | 270 | 12 |
| exp17 floor4 | **14/16** | **9/16** | 2/16 | **306** | 16 |
| exp17 escort0 | 12/16 | 4/16 | 0/16 | 262 | 12 |
| exp17 buy100 | 10/16 | 5/16 | 0/16 | 261 | 14 |

- The opening is back (no turn-18 losses) and floor 4 is the best line yet at 200 and 300.
- The same settings give 9/16 at 300 in exp15 and 5/16 in exp17: any change in action timing re-rolls the
  games, so 16 seeds separate variants at 200 but not at 300. Experiment 18 uses 24 seeds.
- Walk-outs left: 1-3 games per variant. The ones that are moves (not units vanishing in place, which are
  starvation events the detector also flags) end with the garrison on the settler's tile right after a
  Done: the settler re-selection right-click ("rclick city tile (select the stack for the settler)") and
  the settler recovery right-click raced a Done like the city open did. Both now wait when
  `STACK.recent_done()`.
- Capital falls are now 6 thin (<= 2 defenders) to 3 full in both control and floor4: late-game garrisons
  thin out without battles, which points at starvation again (units vanish in place at the capital).

## Script layout (2026-12-03): helpers moved into table H

og-autopilot.lua's main chunk had exactly 200 top-level locals (71 `local function` helpers, 52 constant
tables, 77 state variables), Lua's MAXVARS. The 71 helpers now live in one table (`H.read_fields()`,
`H.click()`, ...), done by `refactor-helpers.py` (token-aware: strings and comments untouched), checked
by luac (no undefined globals) and a smoke. Boss asked whether to fork Lua: no; the limit is per function
and the fix is in the script.

## The third walk-out path: a move key consumed after the selection changed (OG_TRACE, 2026-12-03)

`OG_TRACE=1` logs every input with tick, screen, the presented stack and its leader's tile, and all our
stacks. Seed 781 (floor4) turn 265 read: tick 15216 settler stack (2 units) at (19,24), `key left`;
tick 15218 the presented stack is the merged six at the capital (20,23) and a Done goes out; tick 15222
the six-stack stands at (19,23). The arrow key was consumed by the game after the presented stack had
changed, so the garrison took the step. The earlier guard (check the presented stack *before* the key)
cannot see that. Fix: `STACK.key_tick`; for 6 ticks after a settler move key the policy sends nothing
("wait (move key settling)"). Traced rerun: the key moves only the settler stack, no walk-out in 271 turns.

Rule of thumb from the three walk-out paths: on the overland every press on the map area and every key
is an order for whatever is selected *when the game reads it*, not when the policy decided. Press on the
side panel, and let keys settle before the next input.

Experiment 18 (`experiments/exp18-floor-24seeds.json`, seeds 777-800): garrison 9 with floor 2 / 4 / 6
and floor 4 with buy reserve 100; 96 games, about 20 minutes.

## Experiment 18 (2026-12-03): the garrison floor at 24 seeds

`experiments/exp18-floor-24seeds.json`, seeds 777-800 (793-800 never used for tuning), 400 turns, 96 games
in 20 minutes. Results `experiments/exp18-results.tsv`.

| variant | alive at 200 | alive at 300 | alive at 400 | median end turn | new seeds 793-800: 200 / 300 / 400 | units starved |
|---|---|---|---|---|---|---|
| garrison 9, floor 2 | 17/24 (71%) | 7/24 (29%) | 1/24 | 269 | 5 / 2 / 1 of 8 | 238 |
| floor 4 | 21/24 (88%) | 14/24 (58%) | 3/24 | 318 | 7 / 5 / 1 | 299 |
| **floor 6** | **23/24 (96%)** | **19/24 (79%)** | **6/24 (25%)** | **342** | **8 / 6 / 3** | 400 |
| floor 4, buy reserve 100 | 20/24 (83%) | 9/24 (38%) | 2/24 | 280 | 7 / 4 / 1 | 283 |

- The floor (units built below N defenders whatever the gold and food gates say) is the lever: 2 -> 4 -> 6
  is monotonic at every horizon and holds on the untuned seeds. Turn 300 is now better than a coin flip
  and turn 400 is one game in four. The lower buy reserve does not help.
- The cost: starvation rises with the floor (238 -> 400 units), and the style founds no cities at all
  (founded median 0, max cities 1.06): the eXpand style has become a turtle that buys Pikemen. Survival
  first, per Boss's "work your way up"; expansion is the next trade-off to put back.
- Walk-outs after the settling wait: 0-2 games per variant flagged as moves, 0-1 as vanishings (starvation).
- Capital falls (floor 6): 6 full garrisons beaten, 4 thin; attacker wizard 3 (Barbarians) in 8 of 11.

Experiment 19 (`experiments/exp19-floor8-9.json`, 24 seeds): floor 6 / 8 / 9 and floor 6 without the
units-food gate.

## Experiment 19 (2026-12-03): floors 8 and 9, and the food gate at floor 6

`experiments/exp19-floor8-9.json`, seeds 777-800, 96 games, 36 minutes (survivors play all 400 turns and
late turns are slower; the 20-minute estimate was wrong). Results `experiments/exp19-results.tsv`.
floor6 reproduced exp18 seed for seed.

| variant | alive at 200 | alive at 300 | alive at 400 | median end turn | units starved | food boxes Y | capital falls full / thin |
|---|---|---|---|---|---|---|---|
| floor 6 | 23/24 | 19/24 | 6/24 | 342 | 400 | 116 | 6 / 4 |
| floor 8 | 23/24 | 17/24 | 6/24 | 321 | 469 | 320 | 5 / 5 |
| floor 9 | 13/24 | 10/24 | 5/24 | 219 | 587 | 814 | 5 / 8 |
| floor 6, no units-food gate | 17/24 | 11/24 | 4/24 | 276 | 652 | 1006 | 10 / 3 |

- Floor 6 with the food gate is the optimum. Above it, units are built into a food deficit, starve, and
  the garrison that remains is thinner, not thicker (floor 9: 8 thin falls). Without the gate the same
  happens at floor 6.
- Turn 400 stays at one game in four. The capitals that fall at floor 6 fall to Barbarian stacks from
  wizard 3 (8 of 11), six of them against full garrisons.
- Expansion is still zero (founded median 0). Experiment 20 (`experiments/exp20-expand.json`): garrison
  targets 7 and 8 under floor 6, and 7 without escort, to see what survival costs when two or three
  fewer mouths leave food for settlers.

## Experiment 20 (2026-12-03): buying expansion back with food

`experiments/exp20-expand.json`, seeds 777-800, 35 minutes. Base = floor 6 (g9 reproduced exp19 seed for
seed). Results `experiments/exp20-results.tsv`.

| variant | alive at 200 | alive at 300 | alive at 400 | median end turn | cities founded (mean) | games with a 2nd city | settlers built / lost (mean) | units starved |
|---|---|---|---|---|---|---|---|---|
| garrison 9 | 23/24 | 19/24 | 6/24 | 342 | 0.25 | 25% | 0.8 / 0.3 | 400 |
| garrison 8 | 21/24 | 11/24 | 2/24 | 286 | 0.88 | 54% | 2.9 / 1.4 | 395 |
| garrison 7 | 17/24 | 10/24 | 1/24 | 274 | 1.38 | 54% | 4.2 / 1.9 | 390 |
| garrison 7, no escort | 17/24 | 8/24 | 1/24 | 238 | 1.33 | 62% | 7.4 / 5.1 | 329 |

- The curve: every unit off the garrison target buys about half a city and costs 15-30 points of
  survival at turn 300 and most of the turn-400 games. Settlers without escort found no more cities and
  lose five a game.
- Starvation does not fall with the smaller garrison (390-400 either way): the freed food goes to
  settlers and growth, and the capital still runs at the food edge.
- Decision for Boss: where on this curve "basic" sits. Experiment 21 tests a phased target (9 until a
  turn, then 7 or 8) so the capital is full before any settler leaves.

## Experiment 21 (2026-12-03): the phased garrison target

`experiments/exp21-late.json`, seeds 777-800, 36 minutes. `OG_STYLE_GARRISON_LATE=turn:target` keeps the
target at 9 until the turn, then lowers it. Results `experiments/exp21-results.tsv`.

| variant | alive at 200 | alive at 300 | alive at 400 | median end turn | cities founded (mean) | games with a 2nd city | max cities |
|---|---|---|---|---|---|---|---|
| garrison 9 (turtle) | 23/24 | 19/24 | 6/24 | 342 | 0.25 | 25% | 1.25 |
| 9 until 120, then 7 | 20/24 | 14/24 | 3/24 | 308 | 0.62 | 42% | 1.54 |
| 9 until 160, then 7 | 21/24 | 12/24 | 3/24 | 298 | 0.42 | 29% | 1.38 |
| 9 until 120, then 8 | 20/24 | 14/24 | 4/24 | 310 | 0.62 | 38% | 1.46 |

- The phase lands between the turtle and garrison 8 (exp20), not above both: about +0.4 cities for -20
  points at turn 300. On the untuned seeds every phased variant is 5/8 at 300 against 6/8.
- Second cities rarely last (max cities 1.5, cities at the end 1-2): the settler's city has no garrison
  policy of its own beyond the same build order, and it is taken by the same Barbarian stacks.

## Where the basic style stands (end of 2026-12-03)

Best line = walls-strong build with Armory and Fighters Guild, garrison target 9, garrison floor 6, buy at
150, tax 2 gold, gold gate 30/2x, settler and unit food gates, escort 1 (`experiments/exp21-late.json`
"g9"): alive at 200 in 96%, at 300 in 79%, at 400 in 25% of 24 seeds, median end turn 342, and it holds on
seeds never tuned on. It founds a second city in one game in four. The day's gains came mostly from
removing the autopilot's own self-inflicted losses (resignations, raze prompts, bankruptcy, starvation,
three garrison walk-out paths) and then from converting gold into Pikemen behind a hard floor.

Open directions, Boss's call:
1. Turn 400: the capital falls to Barbarian (wizard 3) stacks of 4-7 at L2-4 with heroes, six of eleven
   against a full Pikemen garrison. Levers not yet tried: diplomacy/appeasement with wizard 3 (needs the
   player's diplomacy screen catalogued), unit quality past Pikemen, Shrine/Temple/unrest, combat tactics
   instead of Auto.
2. Expansion that pays: a garrison policy for the second city (the same floor), site choice away from
   wizard 3, escort of 2 Pikemen rather than 1.
3. RL data: the policy now survives 300 turns in 4 games of 5; the Gymnasium stack
   (`dosbox_gym.py`, `mom_gym.py`, `mom-record.lua`) has recorded nothing yet, and this policy is a
   usable behaviour-cloning teacher for the basic style.

## Expansion with threat heuristics (Boss, 2026-12-03 evening)

Boss: luck of the draw must be measured and accommodated; no Pikemen before settlers; read the in-game
AI's data to see how we track; a heuristic for how far a city must be from a neutral city, a lair or
another wizard with a term for the turn; a similar one for the escort strength; the second city gets the
same garrison floor (later a frontier term: interior cities need less).

- **How we track the AI** (`og-progress.py RUN_DIR`, from turns.tsv p1..p5): the turtle holds 1 city and
  7-9 units all game while the AI players average 2.8 cities / 10 units at turn 50, 4.2 / 28 at 100,
  6.5 / 60 at 200 and 11.8 / 122 at 400. We never reach the AI mean in any game at any turn. The 400-turn
  survival of the turtle is the luck of which stack arrives, not strength.
- **Start profile** (game.tsv `capital`, `start_d_neutral`, `start_d_wizard`, `start_d_lair`): Chebyshev
  distances from the capital at the start, for the luck-of-the-draw regression once a run has them.
- **`Unit:N` build entries**: the entry builds only while the city holds fewer than N; the floor applies
  as min(floor, N). Expansion build: `Unit:2,Barracks,Unit:4,Granary,Settlers,Unit:5,Settlers,CityWalls,
  Marketplace,FarmersMarket,Unit:7,BuildersHall,Smithy,Armory,FightersGuild,Settlers,Unit,Housing`.
- **Site heuristic** (`OG_STYLE_SITE_D=neutral:lair:wizard`, `OG_STYLE_SITE_T`): `H.threat_dist` gives
  the distances to the nearest neutral city (owner >= 5), enemy wizard city and intact lair; a site must
  keep base + turn/T tiles from each (lairs half that), and the score adds the margin beyond the minimum
  (capped) on top of the old nearest-to-capital rule.
- **Escort heuristic** (`OG_STYLE_ESCORT_RULE=threat`, `OG_STYLE_ESCORT_MAX`): escort = base + 1 if a
  lair is within 5 of the capital + 1 if an enemy wizard city is within 8 + 1 if a neutral city is within 6
  + turn/150, capped, strongest units first, never below one unit left at home.
- **Buy** goes to the own city with the smallest garrison. The floor and `Unit:N` rules apply to every
  city through the same build order.
- Move guard: the active-count limit (1 + the escorts chosen at selection) applies only while the
  settler stands on a city tile; outside, a stack on the settler's square is the party (smoke: a party
  of four was blocked 54 turns one tile from the capital).
- Smoke seed 783 to 200: first city at 59 (turtle: never), three cities by 125, nineteen units at 150;
  then two cities lost by 175. Experiment 22 (`experiments/exp22-expand-heur.json`, 24 seeds): turtle,
  expansion build with the old rules, with the heuristics, with base escort 2.

## Experiment 22 (2026-12-03): early expansion, with and without the heuristics

`experiments/exp22-expand-heur.json`, seeds 777-800, 30 minutes. Results `experiments/exp22-results.tsv`.

| variant | alive at 200 | alive at 300 | alive at 400 | median end turn | cities founded (mean) | max cities (mean) | settlers built / lost |
|---|---|---|---|---|---|---|---|
| turtle | 23/24 | 20/24 | 5/24 | 332 | 0.33 | 1.25 | 0.9 / 0.3 |
| expand (Unit:2,Barracks,Unit:4,Granary,Settlers,... old site/escort rules) | 10/24 | 1/24 | 0/24 | 187 | 2.58 | 2.96 | 7.1 / 4.2 |
| expand + heuristics (site 4:3:5, escort threat max 3) | 7/24 | 2/24 | 0/24 | 155 | 0.96 | 1.92 | 5.0 / 3.6 |
| same, base escort 2 | identical to the line above | | | | | | |

- Early expansion works as expansion (2.6 cities founded, 3 at peak, the AI's pace at turn 100) and
  fails as survival: the colonies and then the capital fall by turn 190.
- The heuristics as parameterized hurt both: on this map the nearest neutral city is 4 tiles from the
  capital and the nearest lair 3, so `OG_STYLE_SITE_D=4:3:5` rejects most of the nearby sites, settlers walk
  far and die (3.6 lost of 5.0), and the escort rule (always 3 here: lair within 5, neutral within 6) drains
  the capital. Base escort 2 changes nothing because the threat rule overrides it.
- **The map is the same in every game.** game.tsv shows d_neutral 4 / d_wizard 12 / d_lair 3 for all 24
  seeds: every run loads the seed-201 start save and `OG_FORCE_SEED` only varies the RNG from there. Luck
  of the draw across maps needs new-game starts (`run-og-games.sh --newgame`), which the driver does not
  pass yet. The OLS in `og-draw.py` is meaningless on one map (the distance columns are constant).
- Against the AI (`og-progress.py`): the expansion line reaches 2 cities at turn 100 (AI mean 4.2) and is
  back to 1 by 150.

## Multi-map runs (luck of the draw across maps)

`og-experiment.py --newgame "--wizard Merlin --race High_Men --opponents 4 --difficulty Normal --landsize Medium"`
replaces `--save`: the runner generates one start per seed with `make-og-save.py` (DeMoM's new-game path, the
same arguments the seed-201 save was made with), so each seed is a different map and RNG. Tested: seed 300
generates in a few seconds. `og-draw.py RUN_DIR` then has varying start distances to regress on. First
multi-map run planned after experiment 23: the turtle and the better expansion variant on seeds 300-323.

## Experiment 23 (2026-12-03): expansion retuned on the fixed map

`experiments/exp23-expand-tuned.json`, seeds 777-800, 56 minutes. Results `experiments/exp23-results.tsv`.

| variant | alive at 200 | alive at 300 | median end turn | cities founded | peak cities | settlers built / lost | first colony lost (median turn) |
|---|---|---|---|---|---|---|---|
| turtle | 23/24 | 20/24 | 332 | 0.33 | 1.25 | 0.9 / 0.3 | 296 (6 games) |
| expand, site 3:2:6, escort max 2 | 8/24 | 1/24 | 162 | 1.17 | 2.13 | 5.3 / 3.8 | 157 (17) |
| same, buy reserve 60 | 4/24 | 0/24 | 157 | 1.00 | 2.00 | 4.7 / 3.5 | 126 (18) |
| **six Swordsmen first** (Unit:3,Barracks,Unit:6,Granary,Settlers,...) | **13/24** | 4/24 | **210** | **1.46** | **2.25** | 4.9 / 3.1 | 162 (22) |

- The tuned site rule stops rejecting the neighbourhood (24 sites given up in 24 games) and the escort
  rule settles at 2; expansion is back to 1.2-1.5 cities. The cheaper buy reserve hurts: the gold goes to
  cheap colony items and the capital's purchases stop.
- Six Swordsmen before the first settler is the best expansion line so far: 54% at 200, 1.46 cities,
  6 of 8 on the untuned seeds. The colonies still fall at median turn 160: a size-2 colony builds a
  Swordsmen every eight turns and faces the same Barbarian stacks as the capital.
- Next for colonies: units moved from the capital (a frontier doctrine), not more purchases.

## Experiment 24 (2026-12-03): the first multi-map run

`experiments/exp24-multimap.json` with `--newgame "--wizard Merlin --race High_Men --opponents 4 --difficulty
Normal --landsize Medium" --seeds 300-323`: one generated map per seed, 48 games, 20 minutes. Results
`experiments/exp24-results.tsv`; start profiles in each game.tsv (neutral 4-16, wizard 10-20, lair 1-4).

| variant | alive at 200 | alive at 300 | alive at 400 | median end turn | cities founded | 2nd city | peak cities |
|---|---|---|---|---|---|---|---|
| turtle | 23/24 | 16/24 | 8/24 | 354 | 0.29 | 17% | 1.21 |
| six Swordsmen then expand | 16/24 | 11/24 | 5/24 | 270 | 1.50 | 71% | 2.33 |

- The turtle generalises: 96 / 67 / 33% on maps it was never tuned on (seed 201: 96 / 83 / 21).
- Expansion does better off the tuning map (67 / 46 / 21 against 54 / 17 / 0 on seed 201, which has a
  neutral city 4 tiles and a lair 3 tiles from the capital).
- Luck of the draw (`og-draw.py`, OLS of end turn on variant and the three start distances, n=48,
  R^2 0.28): turtle +74 turns (p=0.004); per tile of distance to the nearest lair +21 turns (p=0.15),
  wizard city +9 (p=0.07), neutral city +6 (p=0.11). Signs as expected, not yet significant at 48 games;
  the lair term is the largest and lairs sit within 3 tiles of the capital on 21 of 24 maps.
- Six turtle games and two expansion games ended in a stall or the tick cap, not a defeat; survival is
  understated by that much.

## The late-game stall: an offer popup with a different layout (exp24)

Six turtle games and two expansion games in exp24 ended as "stall" at turns 250-400: screen Overland with
three fields, two of them panel buttons at (257,136)-(305,147) hk 0 and (257,155)-(305,166) hk 236, Esc
ignored, the Next Turn button drawn but not registered. That is an offer popup (hero / item) whose buttons
sit higher than the mercenary one; the Reject classifier required y >= 175, so `answer_offer()` never ran.
Fix (applied after exp25, prepared in `og-autopilot.offer.lua`): Reject = any hk-236 panel button, Hire =
the type-0 panel button above it. Two more turtle games hit the tick cap at 0.6 s/turn late game; 400-turn
runs now pass `OG_MAX_TICKS=70000`. Both count as "not alive at 400" in exp24's table.

## Experiment 25 (2026-12-03): colony build orders on the generated maps

`experiments/exp25-colony-build.json`, the exp24 maps (seeds 300-323), 29 minutes. Results `experiments/exp25-results.tsv`.

| variant | alive at 200 | alive at 300 | alive at 400 | median end turn | cities founded | first colony lost (median) | cities held at 300 |
|---|---|---|---|---|---|---|---|
| late6 (colonies use the capital's order) | 15/24 | 11/24 | 4/24 | 270 | 0.83 | 192 | 1.73 |
| colony order walls-first | 17/24 | 11/24 | 6/24 | 251 | 1.38 | 132 | 2.09 |
| colony order units-first | 16/24 | 11/24 | 5/24 | 272 | 1.21 | 174 | 1.73 |

No material difference: a colony's own production is too small for its build order to matter; what
holds a colony is what arrives from the capital. The control reproduced its exp24 games on 71% of seeds
only (the colony code changed input timing). 1-4 games per variant stalled on the offer popup (fix now
applied).

## Scope of every result above (Boss, 2026-12-03 night)

- Experiments 1-23: one map, one start position (the seed-201 save); seeds varied the RNG only.
- Every start save, seed 201 included, was generated by DeMoM's new-game path (make-og-save.py), then
  loaded by WIZARDS.EXE through its Continue path. The OG never generated a world in any run. On the
  seed-320 map the OG's own lair table holds three intact lairs at distance 1 from the capital in the
  start save (probe-lairs.lua); 21 of 24 generated maps have one within 3. Boss: the OG does not place
  lairs that close. Until a map generated by the OG itself (its New Game screens) is diffed against
  DeMoM's for the same seed, the generator's fidelity, and therefore the difficulty of every map played,
  was questioned. Boss (2026-12-04): ReMoM/DeMoM matches the OG, another agent triple-checked world
  generation, the seed-320 world was bad luck. DeMoM-generated starts stay; experiments run with
  `--newgame` from here on, and the start profile is a covariate in every analysis.
- The volcano in the seed-320 screenshot is a mid-game Raise Volcano at (50,21), terrain 180 -> 179
  between the start and the turn-287 save.

## Lair placement: DeMoM-generated maps against OG-made saves (probe-lairs.lua, 2026-12-03 night)

`lua-examples/probe-lairs.lua` (run with `OG_LUA=... run-og-games.sh --save X.GAM --turns 1`) dumps the OG's
own lair table around the human capital. The table holds every encounter site: type 0 = tower, 1-3 =
nodes (they coincide with the node and tower tables), 4 and up = lairs proper. `game.tsv start_d_lair`
counted all of them; the numbers below count only types >= 4.

Nearest real lair to the capital, 24 DeMoM-generated start saves (exp24 maps 300-323):

| distance | 1 | 2 | 3 | 4 | 5 | 6 | none within 6 |
|---|---|---|---|---|---|---|---|
| maps | 5 | 6 | 7 | 2 | 2 | 1 | 1 |

Maps 307 and 320 have three real lairs at distance 1-2 (types 6/7/7 and 6/9/10). Real lairs within 2 of
the capital on 11 of 24 maps.

OG-made saves in `~/STU_DBWD/MoM131` (provenance to confirm with Boss): `SAVE1-MinimalTurn0.GAM` (turn 0):
none within 6; `20211205_SAVE9.GAM` (turn 1): nearest 4; `SAVE1/2/3.GAM` (mid-game, cleared lairs excluded
so biased sparse): nearest 3, 2, 3, one each within 3.

Reading: the OG does put a lair within 2-3 tiles of a start, but the DeMoM maps are denser near the
start and twice show an adjacent cluster that the two OG turn-0/1 saves do not. Five saves against 24 is
thin; the clean test is a set of OG New Game turn-0 saves (MAGIC.EXE's screens; the seed hook already
pins MAGIC's Randomize, `og_sort_trace.h` "MGC"), or the same seed generated both ways and diffed.
`run-og-games.sh --save none` launches WIZARDS.EXE without a save: black screen, no DGROUP, so the
New Game path is MAGIC.EXE's.

## Colony reinforcement from the capital (OG_STYLE_REINFORCE, 2026-12-04)

Boss's suggestion that colonies cannot defend themselves held up (exp23/25: colonies fall at median
turn 130-190 whatever they build), so the capital now sends units. `OG_STYLE_REINFORCE=N` with
`OG_STYLE_REINFORCE_MIN=M`: once a turn, if an own colony on the capital's plane holds fewer than M units
(default: the garrison floor) and the capital can send N while keeping floor+1, the capital's strongest
non-settler unit leads a party of N selected through the City screen exactly like a settler party (the
same garrison-icon leave and unit-slot clicks), and the settler path code walks it to that colony with a
fixed target instead of a site search; it dissolves on arrival or after 40 turns. `STACK.reinf` is the
persistent task; while it stands, a presented stack containing the lead is driven as if the lead were
the settler. Smoke (seed 783, 220 turns): triggered at turn 101 (capital 9, colony 2), arrived at 109.
Experiment 27 (`experiments/exp27-reinforce.json`, 24 fresh worlds): late6 against parties of 2 and 3
with threshold 4.

## Experiment 26 (2026-12-04): 48 more worlds, and the draw regression at 72

`experiments/exp26-48worlds.json`, seeds 324-371 (one generated world each), 96 games, 39 minutes,
`OG_MAX_TICKS=70000`. Results `experiments/exp26-results.tsv`.

| line | 48 worlds: alive 200 / 300 / 400 | median end | founded / peak cities | pooled 72 worlds (exp24+26): alive 200 / 300 / 400, 95% CI |
|---|---|---|---|---|
| turtle | 85% / 73% / 46% | 378 | 0.17 / 1.17 | 89% (82-96) / 71% (60-81) / **42% (30-53)** |
| six Swordsmen, then expand | 60% / 44% / 31% | 280 | 1.21 / 2.08 | 62% (51-74) / 44% (33-56) / 28% (17-38) |

- Across worlds the turtle reaches turn 400 in two games of five; the seed-201 map (21-25%) was a hard
  one for it. The expansion line founds 1.3 cities per game and reaches 400 in 28%.
- Draw regression, OLS of end turn on variant and start distances, n = 144 games on 72 worlds, R^2 0.20:
  turtle +65 turns (p < 0.001); per tile of distance from the capital to the nearest enemy wizard city
  +11.7 turns (p < 0.001); to the nearest neutral city +4.3 (p = 0.06); to the nearest real lair +2.1
  (p = 0.82: the lair effect seen at n = 48 was noise). The wizard distance is the luck of the draw.

## Experiment 27 (2026-12-04): colony reinforcement on 24 fresh worlds

`experiments/exp27-reinforce.json`, seeds 372-395, 32 minutes. Results `experiments/exp27-results.tsv`.

| variant | alive 200 / 300 / 400 | median end | founded / peak cities | colonies held at 300 | parties sent / arrived / expired |
|---|---|---|---|---|---|
| six Swordsmen, then expand | 75% / 62% / 33% | 320 | 1.83 / 2.50 | 1.73 | 0 |
| + reinforcement party of 2, threshold 4 | 75% / 62% / 38% | 343 | 1.67 / 2.42 | 1.80 | 17 / 11 / 5 |
| + party of 3 | identical to the control | | | | 0 |

- A party of 3 never fires: the capital at 9 cannot spare 3 while keeping floor + 1 = 7. A party of 2
  fired in 17 of 24 games, 11 arrived; five worlds changed, four for the better (+30 to +70 turns), one
  for the worse. Small and positive, within noise at 24 worlds.
- This batch of worlds was friendlier for every line (the control at 75 / 62 / 33 against 60-67 / 44-46 /
  21-31 on the other 72 worlds): world-to-world variance dominates at this sample size.

## Reinforcement, second pass (2026-12-04): two facts about the OG that the trace exposed

1. **Unit indices are not stable.** The OG compacts its unit table when any unit is removed, so every
   higher index shifts down by one: the party sent as units 19 and 63 at turn 96 was units 18 and 62 at
   turn 97. The settler code never noticed because it finds settlers by type. Reinforcement parties are
   now tracked by tile (expected tile after the last step, and the tile before it), with arrival defined
   as the expected tile reaching the target. Anything else that stores a unit index across turns is
   suspect; the settler task stores one only within a turn.
2. **Done units cannot be re-selected.** At Next Turn time every unit in the capital has been given Done
   and the unit-slot clicks no longer switch one on (`us{18:0 62:0 ...}` and twenty clicks with no
   effect); at the start of the turn the presented stack has every unit active and the exclusive-select
   click works. The reinforcement decision therefore happens when the capital's stack is first presented
   in a turn, before the Done sweep. `OG_STYLE_REINFORCE_KEEP=N` lets the capital keep exactly N (default
   floor + 1), which is what let parties of 3 fire never and parties of 2 rarely in exp27.
3. A blocked step (no path this turn) waits instead of dissolving the party; the 40-turn expiry is the limit.

Smoke (seed 783, keep 6): party sent at turn 96, seven steps, arrived at 103. Experiment 28
(`experiments/exp28-reinforce-48.json`): 48 fresh worlds, the expansion line against parties of 2 with
keep 7 and keep 6, about 55 minutes.

## Spawn sources, not distances (2026-12-04, Boss: lairs and nodes spawn monsters, neutral cities spawn raiders)

The attacker split on 2,760 city defences across the fresh worlds: the neutral player's monster stacks
(Phantom Warriors, Skeletons, War Bears, Zombies, Hell Hounds, Sprites) attacked 451 times and took the
city in 22% (99 cities, a third of all city losses); its raider stacks of race units 552 times at 3%;
wizards' stacks 1,757 times at 8-15%. The earlier "lairs do not matter" came from using the nearest
distance as the covariate.

`probe-lairs.lua` now counts intact lairs (type >= 4), nodes (1-3), towers, neutral cities and wizard
cities within radii 3, 4, 5, 6 and 8 of the capital; `experiments/world-profiles.tsv` has the counts for
the 96 played worlds (mean within 6: 3.4 lairs, 2.0 nodes, 0.7 neutral cities). OLS of end turn on the
line and the counts, 168 games (turtle 72, expansion 96):

| radius | per lair | per node | per neutral city | per tower | R^2 |
|---|---|---|---|---|---|
| 4 | -6 (p 0.29) | +8 (0.46) | +17 (0.35) | +8 (0.71) | 0.09 |
| 6 | **-12 (0.003)** | +5 (0.55) | -11 (0.23) | +11 (0.44) | 0.13 |
| 8 | **-12 (< 0.001)** | -1 (0.85) | **-29 (< 0.001)** | -2 (0.89) | 0.21 |

Each intact lair within 8 of the capital costs about 12 turns of life and each neutral city about 29;
nodes and towers cost nothing measurable. Pooled, worlds with 0-2 sources within 6 reach turn 300 in
88% and 400 in 62%; worlds with 7 or more, 53% and 26%. The turtle on worlds with at most one lair
within 6: 91% at 300, 73% at 400 (n = 11). Next: attribute each neutral attack to its source (nearest
lair/node for a monster stack, nearest neutral city for raiders) for spawn rates and decay with
distance, and a city-level hazard model for the frontier shapes.

## Experiment 28 (2026-12-04): reinforcement at 48 worlds, a net loss

`experiments/exp28-reinforce-48.json`, seeds 396-443, 65 minutes. Results `experiments/exp28-results.tsv`.

| variant | alive 200 / 300 / 400 | median end | colonies held at 300 | parties sent / arrived / expired | paired vs control, per world: mean turns, better / worse / same |
|---|---|---|---|---|---|
| six Swordsmen, then expand | 75% / 58% / 44% | 364 | 1.75 | 0 | |
| + party of 2, capital keeps 7 | 67% / 54% / 38% | 336 | 1.88 | 21 / 9 / 9 | -19, 3 / 12 / 33 |
| + party of 2, capital keeps 6 | 69% / 46% / 38% | 290 | 2.00 | 40 / 23 / 13 | -22, 6 / 16 / 26 |

- Colonies are held a little better (1.75 -> 2.00 at turn 300) and the wizard lives less: the units
  that leave the capital are the units that would have held it. Half the parties never arrive. On the
  paired worlds the feature loses 2-3 times as often as it wins. Reinforcement stays off.
- The lesson matches the frontier data: the capital's garrison is the survival asset, and anything
  that spends it has to buy more than it costs. Clearing a source at radius 3 is the next test of that.

## Scouting lairs the player's way (OG_STYLE_SCOUT, 2026-12-04)

Boss: the lair record's guards, loot and flags are not information a player has. A player sends a scout,
reads the prompt, and builds an intuition for what each kind of lair holds; the autopilot must do the
same and remember only rough estimates. So the record is read only for what the map draws (position,
kind, intact), and the rest comes from the game's own prompt:

> You have found a Cave.  Scouts have spotted Sprites within the Cave.  Do you wish to enter?

(Lair.c:496 Do_Lair_Confirm: one guard kind, singular when the unit has one figure, no counts, the
second guard kind never named; Yes/No buttons like any Confirmation_Box.)

`OG_STYLE_SCOUT=r`: one scout at a time, the capital's weakest non-settler unit, selected like a party of
one when the capital's stack is first presented, walks to the nearest unreported intact lair or node
(`OG_STYLE_SCOUT_TARGETS`, default lairs and nodes, never towers) within r of any own city; `path_step`
may now end on a hazard tile. The step onto the lair raises the prompt; the policy reads it through the
game's text pointer (`lair_message_box_text`, DGROUP C2FC: the words on screen), logs `LAIR REPORT`,
remembers it for the game (`STACK.reports`, so the lair is not scouted twice), appends it to
`game_N_lair-reports.tsv`, clicks No, and turns the scout home. Smoke (seed 320, lairs adjacent to the
capital): four scouts, four reports in 20 turns, three home; the fourth expired on the walk back.

The intuition table comes next: reports (kind, named guard) joined to the battle log when a lair is
later attacked, giving the full guard composition per report as rough estimates, pooled across games
and worlds. Clearing then sizes its party from the estimate, not from the record. Experiment 29
(`experiments/exp29-scout3.json`, 24 worlds) harvests reports and measures what scouting costs the
turtle and the expansion line.

## Experiment 29 (2026-12-04): scouting at radius 3, the report harvest

`experiments/exp29-scout3.json`, seeds 444-467, 36 minutes. Results `experiments/exp29-results.tsv`.

| variant | alive 200 / 300 / 400 | median end | scouts sent / reports / home / expired | paired vs its base (turns; better / worse / same) |
|---|---|---|---|---|
| turtle | 83% / 71% / 46% | 396 | | |
| turtle + scout 3 | 83% / 71% / 46% | 396 | 59 / 29 / 38 / 21 | +2, 6 / 7 / 11 |
| expansion | 67% / 46% / 33% | 288 | | |
| expansion + scout 3 | 67% / 54% / 25% | 314 | 39 / 19 / 12 / 25 | +15, 8 / 11 / 5 |

Scouting costs the turtle nothing measurable and the expansion line nothing clear either way. One in
three scouts fails to walk home within 40 turns (expired), which is the next thing to look at in the
party code. 48 reports from 28 games (`og-lairs.py`): the first intuition table, by what the prompt named:

| lair kind | guards named (n) |
|---|---|
| Cave | Stone Giant 2 |
| Dungeon | Basilisk, Giant Spiders, Great Wyrm, Sprites |
| Ancient Temple | Shadow Demons 2 |
| Fallen Temple | Skeletons 2, Unicorns 2, Zombies 2, Guardian Spirit |
| Keep | (none yet) |
| Monster Lair | Cockatrices 2, War Bears 2 |
| Ruins | Zombies 3, Ghouls, Skeletons |
| Chaos Node | Hell Hounds 3, Efreet 2, Doom Bat, Gargoyles |
| Nature Node | Earth Elemental 2, Giant Spiders 2, Sprites 2, Cockatrices, Stone Giant |
| Sorcery Node | Nagas 2, Phantom Beast 2, Phantom Warriors 2, Sky Drake 2, Zombies |

No lair was attacked, so the prompt-to-composition join is still empty; experiment 30 fills it.

## Clearing at radius 3 (OG_STYLE_CLEAR), and the settings-file hazard (2026-12-04)

`OG_STYLE_CLEAR=r`, `OG_STYLE_CLEAR_PARTY=N`, `OG_STYLE_CLEAR_KEEP` (default: the floor), `OG_STYLE_CLEAR_TARGETS`
(lairs, nodes, cities), `OG_STYLE_CLEAR_AVOID` (guard names never attacked: drakes, hydras, elementals,
death knights ...), `OG_STYLE_RAZE=raze|hold`. A lair or node is attacked only after a scout reported it;
a neutral city only after the Enemy City look (a right-click, done at the end of the turn with no stack
selected; its garrison is what the window shows) and only by a party that outnumbers that garrison. The
party is selected like a settler party with the strongest units, walks on the settler path code, enters
on Yes at the prompt, Auto resolves the fight, the loot box is logged, and the party walks home or
garrisons the capture; the turtle answers the raze prompt with R, expansion keeps the city.

Smoke (seed 320, turtle + scout 3 + clear 3, 200 turns): 4 scouts, 4 reports; turn 91 a party of 3
(capital at 9) entered the Fallen Temple reported as Skeletons, won at 93 with 2 units standing, home at
96; turn 112 a party of 2 entered the Ruins reported as Zombies and did not come back. The battle log
gives the prompt-to-composition join for the intuition table (`og-lairs.py`).

**The settings-file hazard.** Three hours of today's smokes failed the same way on every script version:
the turn ended by itself five ticks after the last Done, the city was never opened, no production was
set. The cause was `~/STU_DBWD/MoM131/MAGIC.SET`, the OG's options file, rewritten at 16:30:20 with every
option off; the runner copies the folder into each job. `make-og-save.py` symlinked every data file into
DeMoM's scratch folder, `MAGIC.SET` included, so the engine's settings write went through to the real
folder; the write time matches the end of experiment 29. Now `.SET` files are real copies in the scratch
folder and the runner installs `MAGIC-Defaults.SET` as `MAGIC.SET` in every job; the rewritten file is
kept as `MAGIC-20261204-1630-rewritten.SET`. Rule learned: when every run breaks the same way across
script versions, check the game folder's mtimes before the code.

## Experiment 30 (2026-12-04): scout and clear at radius 3

`experiments/exp30-clear3.json`, seeds 468-491, 36 minutes. Results `experiments/exp30-results.tsv`.

| variant | alive 200 / 300 / 400 | median end | scouts / reports | parties sent / won / home | paired vs base |
|---|---|---|---|---|---|
| turtle | 83% / 62% / 33% | 345 | | | |
| turtle + scout and clear 3 (razes) | 75% / 58% / 33% | 364 | 45 / 29 | 43 / 9 / 9 | -0.2 turns (10 / 7 / 7) |
| expansion | 79% / 29% / 17% | 246 | | | |
| expansion + scout and clear 3 (holds) | 67% / 42% / 21% | 250 | 36 / 22 | 2 / 0 / 0 | +0.3 (4 / 8 / 12) |

- Survival unchanged either way; the turtle lost 34 parties of up to three for 9 lairs cleared. The
  same lair was attacked five or six times at 41-turn intervals: a lost party was not remembered, the
  report stood, and the next party went. No neutral city came within 3 tiles of an own city in 24 worlds,
  so the look and the raze branch did not run (the two "captures" in expansion are settler stacks that
  walked into cities).
- The intuition table from 29 fights (`og-lairs.py`): the prompt names one kind, the lair holds more.
  "Ghouls" at Ruins: a Demon and 5-7 Ghouls, or 4 Ghouls and 3 Skeletons; "Ghouls" at an Ancient Temple:
  7-8 Ghouls and a Zombie; "Giant Spiders" at a Nature Node: 3 Spiders and 2 War Bears; "Stone Giant" at a
  Keep: 6 Sprites and a Stone Giant; "Gargoyles" at a Chaos Node: a Fire Giant and 2-4 Gargoyles; "War
  Bears" at a Keep: 1-3 War Bears; "Zombies" / "Sprites": one unit, won. A party of three wins only
  against the one-unit lairs.
- Next: fights remembered per lair (attempts, losses, largest stack seen), parties sized to the estimate
  from this game's memory or the pooled prior (`experiments/lair-prior.tsv`), no repeat attack with a
  party no larger than the one that lost, two attempts at most.

## Experiment 31 (2026-12-04): clearing with the player's memory

`experiments/exp31-clear3-memory.json`, seeds 492-515, 35 minutes. Results `experiments/exp31-results.tsv`.

| variant | alive 200 / 300 / 400 | median end | parties sent / won / lost | units sent | paired vs base |
|---|---|---|---|---|---|
| turtle | 92% / 62% / 38% | 312 | | | |
| turtle + clear 3 with memory and prior | 83% / 50% / 21% | 298 | 21 / 4 / 15 | 62 | **-32 turns** (5 / 12 / 7) |
| expansion | 58% / 33% / 17% | 231 | | | |
| expansion + clear 3 | 58% / 25% / 17% | 232 | 2 / 0 / 2 | 5 | -7 (6 / 4 / 14) |

- Memory halves the parties sent (21 against 43 in exp30) and the losses still dominate: the prior at
  launch knew 13 prompt kinds and the lairs met were mostly new to it; "Phantom Beast" meant 9 units,
  "Hell Hounds" 8, "Phantom Warriors" 8, "Sprites" 3-5, "Cockatrices" 4 with a War Bear. The four wins
  were single War Bears and Zombies. A party of three basic units clears only one-unit lairs.
- The prior is now 25 prompt kinds (`experiments/lair-prior.tsv`); with it, parties of three would be
  sent only to prompts whose largest seen stack is 2 or fewer. Experiment 32 runs that on new worlds.
- Standing conclusion: at radius 3 and with what the capital can spare, clearing costs more than it
  returns. The sources that cost turns sit at 6-8 tiles and hold 3-9 units; clearing them is an army's
  job, not a garrison's.

## Experiment 32 (2026-12-04): clearing with the 25-kind prior, and the clearing verdict

`experiments/exp32-clear3-prior25.json`, seeds 516-539, 38 minutes. Results `experiments/exp32-results.tsv`.

| variant | alive 200 / 300 / 400 | median end | parties sent / won / lost | paired vs base |
|---|---|---|---|---|
| turtle | 96% / 83% / 58% | 400 | | |
| turtle + clear 3, prior of 25 kinds | 96% / 79% / 54% | 400 | 10 / 4 / 4 | -15 (6 / 7 / 11) |
| expansion | 83% / 46% / 29% | 270 | | |
| expansion + clear 3 | 79% / 46% / 38% | 284 | 0 | +1 (4 / 2 / 18) |

Verdict over exp30-32 (72 worlds): clearing at radius 3 with the units a garrison can spare is at best
neutral. Without memory it loses 34 parties for 9 lairs; with memory on new prompts it costs 32 turns a
world; with a prior of 25 prompt kinds it sends 10 parties for 4 lairs and changes nothing. The lairs
that cost turns (the regression: 12 turns per lair within 8 tiles) hold 3-9 units behind a one-kind
prompt and need an army, not a party of three. Scouting itself is free and builds the prior, so it
stays available; clearing stays off for basic. The prior (`experiments/lair-prior.tsv`, 30 prompt kinds
from 48 fights) is the reusable result: what each prompt has meant, by lair kind.

## Open questions for Boss

- OG-native new game: does WIZARDS.EXE without SAVE9.GAM show the main menu, or is MAGIC.EXE needed?
  Does OG_FORCE_SEED make the OG's world generation reproducible? What is the OG's lair-to-start distance rule?
- Survival vs expansion (exp20): garrison 9 = 79% alive at 300 and no second city; garrison 7 = 42% and
  1.4 cities. Which point is "basic"? Or a phased target (exp21)?
- Upkeep disbanding: which units does the game pick first, and does it sell buildings before units?
- Is it worth playing on after the capital is sacked? Banished, the wizard cannot cast, Spell Of Return
  needs mana the basic style rarely has, and the AI armies that took the capital take the rest within
  ~100 turns (seed 783: banished at 81, last city at 242). Current rule: never resign (keeps the game
  and the data going). Alternative: treat the capital's fall as the end of a basic episode.
- Diplomacy: the autopilot right-clicks every NPC diplomacy screen away. What does that do to an AI
  proposal (peace, pact, alliance) in OG: refused, or left pending? Accepting treaties is the one
  untested survival lever. Observed orders: 16/19 first-contact greetings (DIPLODEF.h:68-72),
  39 = war declaration (Declare_War, DIPLOMAC.c:7223), 41 unknown.
- What decides when an AI wizard marches on the human capital (relations, strength ratio, turn)?

## Speed (2026-12-02)

core=dynamic is now the runner default: 0.15-0.20 s/turn wall (60 turns in 9-10 s) against 1.1-1.9 s
on core=normal, with the seed pin and screen tracker kept by the block-dispatch hook in STU-DOSBox
(see README-STU.md). cycles stays 30000: 10000 starves the game (more emulated time per turn, stalls).
Not yet done: perf profiling (kernel.perf_event_paranoid is 4), and the OG animation settings.

## Recording the turtle as teacher data (`OG_RECORD=1`, experiment 33, 2026-12-07)

The project's consumer is the behavioural-cloning / Gymnasium stack in this directory (`mom-record.lua`,
`session_dataset.py`, `mom_gym.py`, `mom_bc.py`), which had no data. `OG_RECORD=1` makes the autopilot write
`session.txt` in `mom-record.lua`'s `# dosbox-session v1` format, so an autopilot game is a session exactly
like a recorded human one (`H.record_frame`, `/* CLAUDE */`):

- one line per tick (100 ms emulated): `F=<tick> t=<BIOS ticks> exe=WZD screen=<tracker label> ds= dg= turn= units=
  cities= sel_unit= difficulty= magic= landsize= num_players= gold= mana= fame= screen_intent= mouse_x= mouse_y=
  act=<autopilot action, spaces as _> mdx=0.000 mdy=0.000 ev=<k:name:1,k:name:0,mb:0:1,...>`;
- the scalars are read at the START of the tick (the state the action was chosen on); the pointer is written
  at the END of the tick (where that tick's click landed; a human's cursor is already on the target when the
  button goes down, and `mom_action_map` reads `mouse_x/y` on the click frame);
- `ev=` comes from `dosbox.record_input` + `poll_input`: the bridge's taps sit in `KEYBOARD_AddKey` /
  `Mouse_ButtonPressed` (keyboard.cpp:223, ints/mouse.cpp:501), the path `dosbox.tap_key` / `mouse_button`
  also use, so injected input is captured like real input. The release of a one-tick press is issued at the
  top of the next callback before the poll, so press and release land on the same line (harmless: the
  labeller keys on the press);
- `act=` is an extra key (`session_dataset.py` ignores unknown keys) naming the autopilot's own action
  (`click_OG.f246_179_248_181` = the Done button, `key_f7`, `rclick_...`), for a field-level labeller later;
- the per-turn saves (`saves/turn_NNN.GAM`, 123,300 B each) are copied to `game_N_saves/` when `OG_RECORD`
  is set: the full state behind every recorded turn, for richer observations than the line's scalars.

Smoke (seed 540, 30 turns, 6 s wall): 902 lines, 245 with input, 29 saves; `build_dataset(..., MOM_OBS_KEYS,
mom_action_map, GAMEPLAY_SCREENS)` -> 885 gameplay frames, 206 action frames, 8-dim observation. Build:

    cd lua-examples && ../../.venv/bin/python -c "from session_dataset import *; from mom_gym import *; \
      xs, ys = build_dataset('../experiments/runs/exp33/turtle-rec/seeds_540-547/game_1_session.txt', \
      obs_keys=MOM_OBS_KEYS, action_map=mom_action_map, keep_screens=GAMEPLAY_SCREENS); print(len(ys))"
    ../../.venv/bin/python mom_bc.py --glob '../experiments/runs/exp33/turtle-rec/*/game_*_session.txt'

Caveats: `MOM_OBS_KEYS` (turn, units, cities, gold, mana, selected unit, pointer) plus the screen one-hot is
far thinner than what the turtle decides on (garrison count, food, gold gate, city screen fields); a policy
cloned from it learns click frequencies per screen, not the doctrine. The saves and `act=` are there so a
richer observation/label extractor can be written without replaying. `.venv` has numpy but no torch or
gymnasium: `mom_bc.py` prints the dataset summary and the majority-class baseline only.

Experiment 33 = `experiments/exp33-record-turtle.json`: the exp32 turtle settings + `OG_RECORD=1`, seeds
540-563 (24 fresh worlds), 400 turns, 8 jobs, output `experiments/runs/exp33/` (~50 MB of saves and ~15 MB of
session per 400-turn game).

**Experiment 33 result (23:15-23:25, 10 min wall):** 24 worlds, turtle recorded: alive at 200/300/400 = 83/71/54%,
median end turn 400 (13 reached the target, 11 defeated), in line with the 72-world turtle figures (89/71/42%).
Recording cost nothing measurable in play. Data: 24 sessions, 134 MB, 530,105 lines; 7,433 per-turn saves
(`game_N_saves/`). Pooled with `build_dataset`: 528,225 gameplay frames, 148,299 action frames, 51 distinct
actions of the 173-way space. The dominant label is the side-panel press at grid cell (14,3) = (280,65),
67,199 frames = 45% of all actions: it is the "press anywhere" that dismisses one-field screens, not a
decision. Next labels: the end-turn-area clicks (Done cell (12,9), Next Turn (14,9), the City OK row), Enter 12,637.
Grid-cell clashes (8 sessions, `act=` labels per 16x10 cell): 18 of 50 cells carry more than one field. Done
(12,9) and Next Turn (14,9) do NOT clash (an earlier draft of this note said they did). Real clashes: cell
(9,9) = the combat Auto button (170,178)-(195,187) 1,542 vs the City Buy button (172,181)-(220,192) 2,610;
cell (13,9) = the City OK row 4,909 vs Hire (246,179)-(294,190) 32; cell (1,1) = four list rows; (13,3) and
(10,6) = two rows each. A field-level labeller from `act=` (mom_bc.py --labels field) removes them.
Summary row added to `experiments/summary-all-variants.tsv`.

## First behavioural-cloning runs (experiment 34, 2026-12-07)

Experiment 34 = `experiments/exp34-record-turtle-ext.json`: exp33 re-recorded with the turtle's decision
variables appended to every line by `H.record_extra` (`h_cities h_units cap_garrison cap_cons cap_pop cap_food
food stack_n aum nfields tax`, all visible to a player: unit window, City screen, Advisors). Same seeds 540-563,
identical games (24 of 24 end turns equal to exp33). `mom_gym.MOM_OBS_KEYS_EXT` names them.

`mom_bc.py` gained `--labels grid|field` (field = the `act=` label, vocabulary from the data, 85 actions here),
`--obs base|ext`, and a screen one-hot appended to every observation (`SCREEN_ONEHOT`; the live DosBoxEnv has
one, the cloning path had none, so the policy could not tell the Overland from the City screen). Torch (CPU
wheels) is in `.venv`. 24 sessions, 528,225 gameplay frames, balanced 1:1 noop, 80/20 split, 2x128 MLP,
full-batch Adam, 600 steps, `OMP_NUM_THREADS=4`, ~5 min a run:

| labels | observation | val accuracy, all frames | val accuracy, action frames |
|---|---|---|---|
| grid (173) | 8 scalars + screen | 0.442 | 0.875 |
| field (85) | 8 scalars + screen | 0.411 | 0.821 |
| grid (173) | 19 scalars + screen (ext) | 0.557 | **0.971** |
| field (85) | 19 scalars + screen (ext) | 0.526 | 0.894 |

Reading: the decision variables are what the actions depend on (grid action frames 0.875 -> 0.971). The
all-frames figure is low because the trainer's class weights (count^-1, normalised) nearly erase the noop
class: the clone predicts an action on most noop frames. For a runnable policy the WHEN (noop vs act, the
autopilot acts every 2 ticks) needs its own treatment (a weaker weight, or a separate act/wait head); the
WHICH is largely solved on this teacher. Field labels are harder than grid cells at equal observation
because production rows and city-screen fields are many and rare. Commands:

    cd lua-examples && OMP_NUM_THREADS=4 ../../.venv/bin/python mom_bc.py \
        --glob '../experiments/runs/exp34/turtle-rec/*/game_*_session.txt' --epochs 600 --obs ext [--labels field]

## The catalogue of inputs and the field table per tick (Boss, 2026-12-08)

Boss asked where the catalogue of inputs was. It was spread over this README, 2,881 per-game `signatures.log`
files, the offset table in the script and memory. It is now one artefact under `Auto-MoM/`:

- `Auto-MoM/og-input-catalogue.tsv` and `Auto-MoM/OG-INPUT-CATALOGUE.md`, generated by `STU-DOSBox/og-catalogue.py`
  from every `game_N_signatures.log` (legacy), every `game_N_fields.tsv` (new) and probe logs (`--extra`): one row per
  (screen, rectangle, type, hotkey) with the rectangle `(x1,y1)-(x2,y2)` in screen pixels, the **centre** `floor((x1+x2)/2),
  floor((y1+y2)/2)` (the point pressed; Boss: the simplest action representation for the RL model), type, hotkey, games
  seen, presses (left/right, joined to the field under the pointer in that tick's signature), name, meaning, hazard and
  source. First build: 2,289 fields on 11 screens, 373 named.
- `Auto-MoM/og-input-names.tsv`: the hand-maintained annotations (match by rect, hotkey, point or formula: unit slots,
  garrison slots, citizen figures, production rows, tax rows, advisor rows, Game menu rows/buttons), each with a source
  (Boss / verified in runs / inferred-unverified). Add rows there, rerun the script.
- `lua-examples/probe-menu.lua`: opened each Overland top-bar button once and dumped the fields (`experiments/runs/probe-menu/
  game_1.log`): Game = an overlay of 8 type-11 rows + 5 buttons + an off-screen Esc field; Spells = Spellbook screen;
  Armies, Cities, Magic = their screens; Info = the Advisors list, nine rows (101,39+14i)-(215,52+14i); Plane = toggle.

**Field table per tick (recorder):** with `OG_RECORD=1` the autopilot now writes `fields.tsv` (one row per field of every
new screen signature: `sig n idx x1 y1 x2 y2 cx cy type hotkey vis screen first_tick first_turn`) and puts `sig=<id>` on
every session line, so the input options the policy could choose from at that tick are recoverable exactly (`og-catalogue.py`
joins presses through it). Smoke, 30 turns: 52 signatures, 1,282 field rows, `sig=` on all 901 lines.

**Clicks over keys (Boss: the sessions will become demo videos):** `H.key(k, f)` already clicks the field when one exists.
Converted now: tax rate = click Info (top bar, hotkey I) -> click advisors row 6 (Tax Collector; the OG list order was the
inference, verified by the chain setting the rate) -> click the tax row; F7 remains the fallback after one failed try.
The raze answer clicks the 'R' field; the combat results scroll is dismissed by clicking its full-screen field. Keys
that remain: direction keys for unit movement (no field; a right-click on a tile is a move ORDER with its own semantics,
not converted), Enter for the city-name prompt (text entry), Esc for Esc-only modals and the idle fallbacks.
Experiment 35 = `experiments/exp35-record-turtle-fields.json`: the exp34 turtle re-recorded with all of this.

**Experiment 35 result (11:05-11:15):** the input path changed (tax by clicks, raze/results clicked), so the games diverged
from exp34 after the first tax click: 16 of 24 end turns identical, paired -10.0 turns (better 4, worse 4), survival
79/71/54% vs exp34 83/71/54%, median 400 vs 400: the same turtle within noise. Recording: 24 field tables, 207199 field rows, 5488 signatures;
506496 session lines, all 506472 with `sig=`. Catalogue rebuilt with exact presses: 81 fields pressed, 93581 presses joined; the
unnamed pressed fields (26) are the next rows for `og-input-names.tsv`.

## Boss's recorded play-through (2026-12-08, 11:46-14:00)

`STU-DOSBox/record-human-game.sh` runs the OG windowed from a copy of the install (`~/STU_DBWD/MoM131-human`, so the
real install and its MAGIC.SET stay untouched) with `mom-record.lua`, which now writes the same dosbox-session v1 lines as
the autopilot's recorder (decision variables, `fields.tsv` + `sig=`, a save every 4 turns). Recording:
`experiments/human/20261208-114622/` (session.txt 80,598 rows, 68,989 of them WIZARDS.EXE gameplay; 882 signatures; 29,692
field rows; 84 saves). Boss's game continues from SAVE1.GAM in the copy. `og-session-report.py <dir>` writes
`report-turns.tsv` (per turn: seconds, gold, mana, fame, cities, units, tax, capital variables, presses), `report-screens.tsv`,
`report-presses.tsv` (press -> smallest field under the pointer, named), `report-keys.tsv`, `report-events.tsv`, `report.md`.
Two artefacts to know: after WIZARDS.EXE chains back to MAGIC.EXE the recorder keeps writing `exe=WZD` rows with garbage
(the report cuts at the first turn decrease), and the in-turn city/unit counters flicker to 0 while the game rewrites its
tables (events are therefore turn-to-turn, from the first row of each turn).

**What Boss did (333 turns, 115 min of ticks; mean 20.7 s per turn, median 10.7, p90 55):** one city until turn 102 with
2-3 units and one combat (turn 40); tax 2 -> 1 at turn 34 -> 3 at 60 -> 4 at 136; cities 2/3/4 at turns 103/107/109 (a wave
of three settlers), 5/6/7 at 175/176/182, 8 at 225, then no more; units 6-9 around turns 80-104, 19-21 from 168 to 230,
42-56 from 300; gold under 100 until turn ~150 then banked to 9,954 by turn 328 with two large spends (1,350 at 293, 1,900 at
328); mana to ~900; fame 1 at 107, 2 at 304; 13 combats, 8 of them after turn 298. Screens: Overland 67.5 min, Production
17.6 (126 visits), Combat 11.2 (14), City 6.1 (191), Surveyor 2.3 (10 visits, 32 right-clicks on its map), EnemyCity 2.3,
Magic 2.2, Spellbook 1.6, Diplomacy 1.4, Advisor 1.3, NpcDiplomacy 0.7, RoadBuild 0.5 (30 visits, 28 OK presses from turn
160), SpellCasting, Mirror, Outpost, Cities. Inputs: 1,979 left presses, 530 right, 1,153 keys. The turn was advanced by the
N key 169 times and by clicking Next Turn 111 times (the rest followed popups). Units were moved with the numeric keypad
(577 presses) far more than by map clicks (165); the map was right-clicked 421 times (inspection). Patrol 71 presses
(garrisons), Build 36, Wait 19; Production OK 126 with buildings-list rows 0-5 pressed 46/54/33/37/24/20 times; City Change
118, City OK 38.

**Catalogue after the play-through:** 2,838 fields on 18 screens (was 2,309 on 12), 683 named (was 419), 208 fields pressed
(was 81), 67 pressed fields still unnamed. New screens with fields: Surveyor 55, Diplomacy 16, NpcDiplomacy 10, RoadBuild 4,
Magic 17, Spellbook 16, SpellCasting 18, Cities 6. Names now also come from the ReMoM source: `og-remom-fields.py` extracts
the 319 `Add_*_Field` registrations (87 buttons, 183 hidden fields, 17 multi-hotkeys, 13 grids, 12 scrolls; 121 with literal
coordinates) from `~/STU/devel/ReMoM/MoM/src/*.c` into `Auto-MoM/remom-fields.tsv`, and `og-catalogue.py` matches a field by
its screen's source file, x1,y1 (x2,y2 for hidden fields) and hotkey; the C identifier becomes the name and the source column
cites file:line (21 fields named this way, 48 cited). Facts from the source (MainScr.c:2296-2311, 2271; CityScr.c:1541-1548;
ProdScr.c:576-580): the fourth action slot is `_special_button` = Purify (special_action_flag 2, no hotkey), Meld (flag 9, no
hotkey) or Build (hotkey B); Patrol has no hotkey; Next Turn is a hidden field (248,175)-(313,199) with hotkey N; Production
Cancel (99,181) C and OK (172,181) O; City Buy (214,188) B, Change (247,188) C, OK (286,188) O; the Production popup leaves
the City buttons registered, which is why City buttons appear under the Production screen label.

**Hotkey byte:** the human run showed the field record's +0x25 byte non-zero (0x14..0x1C), so `readw` at +0x24 gave 5710 for
'N'; both recorders now read a byte (`readb`), the Python readers mask to 8 bits, and a 2-turn smoke run confirmed byte values.

## The turtle on Boss's map, and experiment 36 (Boss-style switches)

**Turtle on Boss's map (`experiments/runs/exp36-bossmap`, 4 RNG seeds 540-543, 333 turns from the recording's
`saves/turn_000.GAM`, 6 min):** survived 4/4, but with ONE city in every game: settlers_built 0, pop 18, 9-11 units,
2,010-2,912 gold banked, 6-7 units bought. The log shows why: the capital's food went to -1 by turn 14 with 5 units
("FOOD BOX answered Y: deficit -1, every city maxed"), and the settlers food gate (`OG_STYLE_SETTLERS_FOOD=1`) then never
opened, because a garrison of 9 eats more than this capital grows. Boss kept 2-3 units for 75 turns on the same start and
reached 8 cities. Ariel reached 7 cities and 51 units by turn 333 on this map.

**Experiment 36 (`experiments/exp36-boss-style.json`, launched 15:24, 5 variants x 24 seeds x 400 turns):** four
hypotheses from the play-through, each a single switch on the exp35 turtle (baseline = exp35 turtle-rec), plus all four:
`OG_STYLE_SETTLERS_MIN_TURN=90` (late-expand: no Settlers item before turn 90), `OG_STYLE_SETTLER_WAVE=3` (settler-wave:
a settler standing in an own city gets Done until three human settlers exist, then the wave stays open until none is left;
`H.wave_hold`), `OG_STYLE_TAX_SCHEDULE=1@0,3@60,4@136` (tax-sched: rate@turn, re-arms the tax task when the target
changes), `OG_STYLE_GARRISON_PATROL=1` (patrol: a presented stack standing in an own city gets Patrol, the hotkey-less
button at (280,176), instead of Done; `p(sel ...)` in the style log). State lives in the `BOSS` table. Boss: his play is
not assumed right, best or the only way; these are tests. Smoke (6 turns, boss-all): tax 1 set at turn 0, Patrol fired
twice, no errors.

## RL milestone 1: the environment over the field table (2026-12-08)

Goal restated (Boss): a trained RL model that plays the OG; everything else is an input to it. Critical path:
environment (reset/step, observation, action space, reward) -> teacher data -> behavioural cloning -> RL training ->
evaluation against the turtle. Status: `mom-gym-env.lua` v2 + `mom_field_env.py` give the environment its real
action space. Observation = the decision variables a player sees (mom_gym MOM_OBS_KEYS_EXT + the human's defeated flag),
the screen one-hot, and the visible field table of the tick (`nvis=K fields=x1,y1,x2,y2,type,hotkey;...`, 64 slots x
15 features: centre, size, hotkey, present, type one-hot). Action = noop or "press visible field k" (`field:k`;
`rfield:k` and `key:NAME` exist for later); `action_mask()` hides the Game-menu button. Reward = new human cities +
0.01 x capital population + 0.001 per turn, -10 on defeat; done = defeated. Episode start = the runner's seed save
(`OG_LUA=lua-examples/mom-gym-env.lua ./run-og-games.sh --newgame ... --jobs 1 --core normal`), snapshot at the first
stable Overland, reset = `load_state(0)`. Smoke (seed 540, random masked policy, 2 x 400 steps): fields pressed on
Overland, Magic, Spellbook and City; turn 4 reached in episode 0; episode 1 restarted at turn 0; ~28 steps/s per
DOSBox at one step per 100 ms tick (the screen tracker's id is not part of the snapshot, so the first observation
after a reset can show the previous screen name). Next: event-driven stepping (`DOSBOX_GYM_SKIP`: a step ends when
the field table changes or 10 ticks pass) so one step is one decision; then a BC policy over this action space from
the exp35 and human sessions as the first learned agent in the loop.

## RL milestone 2 in progress: cloning over the field action space (2026-12-08)

`field_dataset.py` turns the recorded sessions into (X, Y, M): the MomFieldEnv observation rebuilt from each line (pointer =
tick start, so the label cannot leak), the teacher's action as an index of `build_actions()` (a press -> the smallest
visible field under it; a key -> the visible field with that hotkey, else the key action; the autopilot's (280,65) press
when nothing is registered -> `click:0.875,0.325`), and the tick's mask. exp35 (24 turtle games) + Boss's game, noop
frames 1 in 4: 252,449 rows, 319 teacher frames unexpressible. `mom_bc_field.py` (MLP 512-256, masked class-weighted
CE, 6 epochs, 4.7 min CPU): 0.905 action accuracy on 3 held-out turtle games (noop recall 0.09 by design).
First rollout in the environment (seed 560): the clone accepted the city name with Enter, then looped at turn 0
right-pressing the map field: the teacher's per-turn city review is "right-click the city TILE", and a field-level
action can only press the map's centre, which is not the city on that world. Fix: the overland map (0,20)-(239,199) is
now 12 x 10 CELL actions (`mcell:c,r` / `rmcell:c,r`, 240 actions; 384 in all) and the observation carries one code per
cell (explored from `_square_explored` 9CB0, own/other city, own/other units, the presented stack; only explored tiles
carry bits, Boss: no hidden information; plane = the first own city's). The teacher sessions lacked the cells, so the
autopilot's recorder writes `cells=` too (`H.map_cells`) and the turtle is being re-recorded (`experiments/runs/exp37-rec`,
24 seeds, 3 jobs beside experiment 36r). Then: rebuild, retrain, roll out again on held-out worlds.

**Experiment 36r result (12 worlds 540-551, 400 turns; same-world exp35 turtle: alive 0.92/0.75/0.58, mean end 341):**
patrol 0.92/0.92/0.58, mean end 361, paired +20.2 turns (better 4, worse 1, same 7): the one positive switch. tax-sched
(1@0, 3@60, 4@136) 0.83/0.83/0.42, paired -18.8. boss-all 0.83/0.75/0.58, paired -11.6. boss-economy (garrison 3 until
turn 100 then 9, floor 2, the tax schedule) 0.83/0.58/0.33, paired -34.5 (worse in 8 of 12) although it built 2.0
settlers and founded 0.5 cities per game against the turtle's 0.3/0.1; boss-economy-all 0.83/0.75/0.50, paired -25.0.
Reading: Boss's early game (few units, low tax, expansion later) is not a set of knobs the script can adopt; with a
small garrison the human relies on judgment about sites and threats that the turtle lacks, and the AI wizards vary by
world. Patrol is worth keeping as a default candidate (re-test on 24 worlds). This is the case for the learned policy.

**Re-record and retrain (16:05):** `experiments/runs/exp37-rec` = the exp35 turtle with `cells=` per tick (24 worlds; 15 of
24 end turns identical to exp35, paired -5.4: the recorder's extra work does not change the game logic, the input timing
still diverges some games). Dataset with cells (`field_dataset_cells.npz`, turtle only): 199,327 rows, obs dim 1713,
384 actions. Clone `bc_field_cells.pt`: 0.846 action accuracy on 3 held-out worlds; the city-review tile press
(`rmcell:6,5`, the turtle centres the view on the city) 0.91 recall.
**Baselines on 4 held-out worlds 600-603 (3000 decisions each, `mom_eval.py`, `experiments/rl/eval.tsv`):** random masked
policy: turns 72 / 6 / 50 / 79 (mean 51.8), cities 0.75, 2-5.5 decisions/s per DOSBox. The clone's run on the same
worlds follows; then `mom_ppo.py` (4 envs, KL leash to the clone) is the RL loop proper.

**Clone rollouts and the loop (16:25-16:45):** the clone with map cells, argmax, reached turn 2-5 in 3000 decisions on
worlds 600-603 (random: mean 51.8): it loops. Sampling the policy instead of argmax gives turn 20 in 1500 decisions,
parity with random. Trace (`mom_eval.py --trace-dir`, `experiments/rl/traces/`): on the Production popup it presses a
list row, OK, the dismiss press, then Change on the City screen again, never the City OK that the turtle presses after
confirming. Two causes: the teacher's choice depends on what it already did (so the observation now carries the last
eight non-noop actions with their pressed positions, decisions since the turn and the screen changed, and the repeat
count: `History` in mom_field_env.py, same code in the dataset builder; clone `bc_field_hist.pt` 0.902 held-out action
accuracy, rollout turn 11.2, then the same loop), and the rows all look alike (the turtle picks a row by its ITEM, which
the policy could not see). So every visible field now carries a payload: production rows the item id (product_indexes,
C000/BFF8, paired with the selectable rows in registration order as the autopilot does), unit window slots 1000 + the
unit type; plus `sel_type` / `sel_moves` of the presented unit and a settler flag. 21 features per field. The turtle is
being re-recorded with all of it (`experiments/runs/exp38-rec`), then rebuild, retrain, roll out.
**PPO plumbing (ppo1):** 10 iterations x 1024 decisions on 4 envs from the cell clone, 7-11 decisions/s; the policy
drifted (KL to the clone 0.29 after a -1 reward spike, value loss 3.5) and recovered to 0.05; reward/step ~0. The loop
runs; the real run waits for the payload clone and a tighter leash (kl-bc 1.0, lr 1e-5).

**Payload clone (17:00):** `exp38-rec` (24 worlds with cells, payloads, sel_type/sel_moves) -> `bc_field_pay.pt`, 0.921
held-out action accuracy, yet argmax sat at the city-name prompt for 1500 decisions (the most frequent teacher action in
that unchanged state is to wait; a deterministic policy then waits forever) and sampling reached only turn 3.5. Added:
an idle counter in the history (observations since the last non-noop action) so the policy sees how long it has waited,
and an environment idle guard that masks noop after 30 unchanged observations (the autopilot's stall watchdog, as an
action mask). `bc_field_pay2.pt`; evaluation running. Eval table so far (worlds 600-603): random 51.8 turns / 3000
decisions; cells clone argmax 3.2 / 3000, sampled 20.2 / 1500; history clone 11.2 / 1500; payload clone 0.0 / 1500,
sampled 3.5 / 1500. The clone does not yet operate the screens on its own; PPO with a sampled policy and the new-maxima
reward is the next lever, with the clone as the leash.

**Diagnosis of the idle-aware clone (17:10-17:25):** `mom_field_env.py --diag --policy --dump` prints the clone's top-3
actions per step. At the city-name prompt the wait probability decays with the idle counter and Enter rises (as the
teacher does); the argmax clone then pressed a move key once waiting was masked, so move keys are now masked while a text
prompt is up. The sampled run (turn 3.0 / 1500) stalled on screen id 205 = the Surveyor (og_sort_trace.h), which the
turtle never visits: the one-hot had it in the "other" bucket and the clone right-pressed map cells there forever. A
direct test confirmed the mechanics: a right-press on the own city's cell opens the City screen. Fixes: the gym sends the
screen NAME (`sname=`) and the one-hot keys on it like the recorder; the one-hot now has 22 screens (Combat, Surveyor,
EnemyCity, NpcDiplomacy, Outpost, Mirror, SpellCasting, HallOfFame, Settings, ItemMake added). Clone `bc_field_pay3.pt`:
0.903 action / 0.730 all-frame accuracy. PPO: Dropout must be off in the trainer (model.eval()); with it on, the first
run showed KL 0.54 to its own start. `ppo2` (dropout off, kl-bc 0.5, lr 2e-5, 30 iterations) is running on worlds 610-613.

**First clone that plays (17:40):** `bc_field_pay4.pt` = the pay3 observation (22-screen one-hot, payloads, history with
idle) trained on the 24 re-recorded turtle games PLUS Boss's game (its cells/payload features are zero, but it holds the
only examples of leaving the Surveyor, Diplomacy and the other screens the turtle never enters): 0.896 held-out action
accuracy. Argmax on worlds 600-603, 1500 decisions: turns 143 / 28 (stuck-truncated after 400 decisions without a turn) /
and the two others listed in `experiments/rl/eval.tsv`, mean 58.0 turns, capital pop up to 10; about 3 decisions per
turn when flowing, the Production popup handled (Change, row, OK, dismiss, City OK). Random: 51.8 turns in 3000 decisions.
Environment changes with it: turn reward 0.05, 0.001 cost per decision, episode truncated after 400 decisions without a
turn change (`STUCK_LIMIT`). `ppo4` runs from this clone (temp 1.3, ent 0.02, kl-bc 0.2, lr 5e-5, 40 iterations).

**Sampled pay4 clone, 3000 decisions (17:55):** world 600 reached turn 132 before losing the capital in a battle at
turn 132 (the clone presses the dismiss point during combat where the turtle presses Auto) and the Hall of Fame; the
environment then kept reading MAGIC.EXE's memory as the recorder's garbage tail did (turn 12, no cities) and the
episode never terminated. Fix: after the snapshot a different Borland DGROUP means the game process exited; the env
sends `defeated=1` (terminal) until a reset restores the snapshot. World 603 reached turn 74. `ppo4` was stopped for
the same bug (its defeated environments would have fed garbage); `ppo5` restarts from pay4 with the fix.

**Generalisation (18:00):** the same clone, argmax, on four worlds it never saw (620-623, 3000 decisions): turns 46 / 97 /
12 / 120, mean 68.8, every episode but one ended by the stuck limit in the Change-OK loop (the clone confirms production
without choosing a row, then re-opens Change). Reading: the first learned agent plays about 70 turns of the OG on unseen
worlds from screens and tables alone; its ceiling is one UI loop, which the reward loop (`ppo5`) is now being asked to
break (the loop costs -0.001 per decision and resets the episode after 400).

**Grammar mask (18:05):** masking Production OK until a row is chosen changed nothing on worlds 620-623 (38 / 93 / 12 / 128
turns vs 46 / 97 / 12 / 120): the stuck episodes end in other states (a City screen with an empty field table and the
dismiss press repeated; a Production popup likewise). The mask stays off; the loops are for the reward loop to break.
PPO run five restarted at 18:05 after the Python bridge's 5-second observation timeout killed it under load (now 600 s).

**Layout-invariant field indices (18:10):** the trace of a stuck episode showed the clone pressing "field 18" = the City OK
button in the teacher's usual City screen but the Change button when the garrison had a different size: the index of a
field followed the game's registration order. Fields are now sorted canonically (type, y1, x1) in the environment
(`canonical_order`; presses are mapped back to the table index for the Lua) and in the dataset, so the common buttons
keep stable indices. Clone `bc_field_pay5.pt`: 0.918 held-out action accuracy (pay4: 0.896). Evaluation on worlds
620-623 running; `ppo5` (from pay4) continues meanwhile and is superseded if pay5 plays better.

**Canonical-order clone and the construction message (18:20):** `bc_field_pay5.pt` (canonical indices) on worlds 620-623:
33 / 33 / 59 / 54 turns in 3000 decisions (pay4: 46 / 97 / 12 / 120): no early Production loop, but slower per turn and
three episodes stalled on the Overland with an empty field table. Screenshot: the "<city> has completed the construction
of <building>" message, which ignores the dismiss press; the turtle's data shows it waiting there and sometimes pressing
Enter (its stall rule). The environment's mask now escalates like the autopilot: after 60 unchanged observations the
dismiss press is masked too, leaving the keys. `--table-order` keeps the older clones comparable. `ppo6` runs from pay5.

**Unstick net (18:30):** the escalation alone left the clone stuck (35 / 35 / 59 / 61 on worlds 620-623) and `ppo6`'s
episodes ended stuck at turn 3-5, so the reward loop had no signal. The environment now carries the autopilot's stall
rule as a last resort: after 30 unchanged observations it cycles Enter, Esc and the dismiss press itself (one every 10),
counts the interventions (`info["unstick"]`, an eval column and a PPO episode statistic to drive to zero), and the idle
guard masks waiting after 10 unchanged observations (the clone's waiting at the Next Turn state cost 30 decisions a
turn). This is game grammar handling, not strategy. Both clones are being re-scored on worlds 620-623 with it
(`--table-order` for pay4); the better one seeds the next PPO run.

**Idle guard 10 + unstick, worlds 620-623, 3000 decisions (18:29):** pay4 (table order): turn 291 on world 623 (the longest
learned game so far) and three DEFEATS on the others (755-2486 decisions: the capital falls in a battle the clone
"dismisses" where the turtle presses Auto); pay5 (canonical): 60 / 69 / 83 / 47, no defeats, mean 64.8. The unstick
counter read zero everywhere: its trigger (identical consecutive observations) never fires because the stalls alternate
between two states; it is now keyed to turn progress (no turn change for 100 decisions, then Enter / Esc / dismiss every
10), the autopilot's own stall rule. `ppo7` seeds from pay4 (`--table-order`, the higher upside, and defeats are a -10
signal); a pay4 baseline with the retargeted net runs on 620-623 for the unstick-count metric.

**Why the clone lost its capital (18:40):** in the three defeats on worlds 620-622 the clone had pressed Auto in combat like
the turtle, then kept pressing the dismiss point and the full-screen field during the battle (70-208 presses). On auto
the battle loop registers only a full-screen Esc field and ANY press cancels auto (og-autopilot.lua's combat rule), so the
units stood still and died. The environment's own guards caused most of those presses: the idle guard forced a press
after 10 unchanged observations and the stall net after 100 decisions without a turn, both inside a battle. Now the
Combat screen (tracker id 204) suspends the idle guard, the unstick net and the stall counter (a battle takes hundreds
of decisions without a turn). `ppo8` restarts from pay4 with this; the clone is re-scored on 620-623 (`bc-pay4-combat-620`).

**Auto-battle hold (18:42):** suspending the guards in combat changed nothing (the same three defeats on 620-622), so the
cancelling presses are the policy's own: the teacher's combat data mixes three states that only the field count tells
apart (auto running = one full-screen Esc field; the results scroll = four fields; wait prompts = none), and the clone
presses in the first. The environment now masks the full-screen press, the dismiss and Esc for the first 150
observations of the auto-battle state (`AUTO_HOLD`, the turtle's own rule, with its press-anyway self-healing after
that). Re-scoring pay4 on 620-623 (`bc-pay4-autohold-620`); `ppo8` runs without it and is restarted if the defeats vanish.

**Auto-hold result (18:44):** with the hold the clone waits through its auto battles (109-251 noops at the one-field state)
and still loses the same battles at the same turns (129 / 57 / 183 on worlds 620-622; world 623: turn 295). The defeats
are strategic, not environmental: by those turns its garrison cannot hold the capital (the turtle builds to a garrison
of 9; the clone's production choices are its own). That is the reward loop's job. Environment rules now in force, all
game grammar: Game-menu button masked; right presses only on map cells; move keys only with a presented stack on the
Overland and no text prompt; Enter always; Esc with a hidden Esc field or nothing clickable; dismiss only with nothing
registered; idle guard 10 and dismiss escalation 20 outside combat; unstick net after 100 decisions without a turn
outside combat; auto-battle hold 150; episode reset after 400 decisions without a turn; process exit = defeat.

## DOSBox headless mode and the OOM incident (2026-12-08, 18:48-21:10)

At 18:48 the kernel's OOM killer took a `sed` of mine at 9.5 GB RSS (and the editor with it). The sed was reading a gym
environment's live pty log: the developp DOSBox is a debug build (`C_DEBUG`, `C_HEAVY_DEBUG`), its every log line goes
through the ncurses debugger window (`debug_gui.cpp DEBUG_ShowMsg` refreshes the screen into the pty: escape sequences,
no line ends), and a failing-overlay loop (the gym had restored a snapshot into an exited game process; DOSBox's host file
handles are not in a snapshot) logged millions of FILES lines: 4.9 GB with 300 newlines per 50 MB. An exp23 job had a
15 GB one. Fixes: (1) DOSBox: `DOSBOX_HEADLESS=1` (`DEBUG_IsHeadless`, debug_gui.cpp/debug.cpp, mirrored in
`STU-DOSBox/dosbox-0.74-3/src/debug/`): plain newline-terminated log lines on stdout, no ncurses UI, no terminal setup, a
debugger request exits cleanly; the screen tracker hook is outside the heavy-debug block so nothing is lost. (2) The
runner: no `script` pty, `[log] files/exec/fcb/ioctl/dosmisc = false`, tty.log capped at 200 MB without signalling
DOSBox, read line-safely. A 2-turn smoke: 5 KB plain log, 0 escape bytes, Lua lines intact. (3) The gym: after the game
process exits a reset makes DOSBox exit and `run-gym-envs.sh` respawns the environment on the same port (verified: back in
4 s, the client reconnects); the Python env reconnects at reset after a defeat. (4) PPO logs line-buffered. `ppo9`
(pay4, table order, 4 envs, 40 iterations) restarted at 21:10 on this stack.

## Claude's own game through a macro layer (mom_play.py, 2026-12-09)

`lua-examples/mom_play.py` is a macro-action player over the field-table Gym (`mom-gym-env.lua` v2) built so that Claude
could play a game itself, decision by decision, on record. A daemon holds the bridge (the Lua exits when its agent
disconnects unless `DOSBOX_GYM_KEEP=1`, which now re-listens after a disconnect so the player can be restarted with
new code); a client sends `;`-separated commands over a Unix socket.

    RESPAWNS=1 GYM_TIMEOUT=43200 DOSBOX_GYM_KEEP=1 DOSBOX_GYM_RECV=3600000 DOSBOX_GYM_LISTEN=3600 ./run-gym-envs.sh 1 8660 700 experiments/runs/claude-play
    python3 -u lua-examples/mom_play.py serve --port 8660 --out experiments/claude-play/<game> --cap experiments/runs/claude-play/env_0_run0/job_1/cap &
    MOM_PLAY_OUT=experiments/claude-play/<game> python3 lua-examples/mom_play.py do "state; shot; cityprod 1 Settlers; go 12"

Commands: `state` (scalars, named fields, hidden hotkeys, a 12x10 cell map), `shot` (screenshot, x3 copy), `press NAME|k`,
`rpress`, `key`, `cell C,R`, `rcell`/`city C,R`, `click X,Y`, `move DIR [N]` (keypad), `done|wait|patrol|build|next|buy|change|ok|cancel|esc|enter|dismiss`,
`only K` / `toggle K on|off` (stack slots, verified by a screenshot pixel), `prod ITEM` (City screen: Change, row by payload name, popup OK),
`setprod C,R ITEM` and `cityprod ROW ITEM` (through the Cities list; restores the garrison's Patrol), `tax N`, `go N` (standing
orders until turn N: Next Turn, dismiss messages with click/Esc/Enter, stop for a presented unit, a battle, a new city count or an
unknown screen; a chain aborts after a non-routine stop), `note TEXT`, `<cmd> ... if <unit>` (only when that unit type is presented).
Every action is recorded as a dosbox-session v1 line (`teacher=claude`, `sig=` into `fields.tsv`, `payload=`), so
`field_dataset.py --extra <dir>` can use the game as teacher data. Code edits hot-reload on the next command.

What the game taught about the bridge (facts, not game rules): about one press in three is dropped (named buttons are retried
until the observation changes); map clicks never moved a unit (keypad only); a city screen visit cancels the garrison's Patrol;
field-less messages need a key; the research book interrupts with 8 unnamed fields; the tracker's screen name lags (the map field
is the Overland's reliable sign). Game: `experiments/claude-play/game1-seed700/report.md` (3 cities by turn 60, no battles).

### Dropped presses: the settle debounce (2026-12-09)

Measured on seed 700 with `mom_play.py`: a press sent on the first tick after the field table changed landed 16/30 times at
`DOSBOX_GYM_HOLD=1` and 18/30 at hold 2; the same press sent two ticks later landed 30/30 at both holds. The button hold was
not the cause: the gym sent its observation on the first tick of a screen change and the agent's next press hit a screen still
being drawn. `mom-gym-env.lua` now waits until the changed field table has been the same for `DOSBOX_GYM_SETTLE` ticks
(default 2) before observing; verified 30/30 back-to-back Spells presses and 9/10 clean Patrol presses right after a slot
toggle (the toggle changes no field, so that one case keeps a residual drop; `mom_play.py` retries it). `DOSBOX_GYM_HOLD`
stays at 1. Every clone and PPO run before this was trained and judged on presses the game lost about half the time when
they followed a screen change. `mom_ppo.py` now reconnects to a respawned environment instead of dying (ppo9's iteration-39
ConnectionResetError), and `mom_field_env.py` reports the unstick count (it read 0 before) and caps presses per turn
(20 per field, 3 per top-bar button, 5 per map cell). `ppo10` = pay5, canonical order, 4 envs, 40 iterations, temp 1.3, on this stack.

## PPO run ten from the pay5 clone: faster clock, not better play (2026-12-09)

Setup: `mom_ppo.py` from `experiments/bc/bc_field_pay5.pt`, 4 environments (worlds 600-603), 40 iterations x 1,024
decisions, sampling temperature 1.3, KL to the clone, settled bridge (`DOSBOX_GYM_SETTLE=2`). Trainer 10:08-11:42,
7.1 decisions/s. Checkpoints `experiments/rl/ppo10/ppo_iter001..040.pt`, log `train.log`.

Like-for-like evaluation (argmax, 1,500 decisions, same four worlds, `experiments/rl/eval.tsv`, traces in `traces/`):

| label               | mean turn | cities | cap_pop | reward | decisions/turn | screens visited          |
|---------------------|-----------|--------|---------|--------|----------------|--------------------------|
| bc-pay5-600 (10:0x) | 44.8      | 1.00   | 5.8     | 0.755  | ~33            | Overland, Production, City |
| bc-pay5-settle-600  | 45.5      | 1.00   | 6.0     | 0.795  | 27-39          | Overland 81%, Production 16%, City 3% |
| ppo10-last-600      | 108.5     | 1.00   | 9.5     | 3.980  | 13.4-14.4      | Overland 100%            |

Reading: the settle fix did not change the clone's score (44.8 -> 45.5, noise). PPO more than doubled the turn count
by collapsing to three actions (noop 72%, field:8 15%, click:0.875,0.325 12%) and never opening Production or the
City screen again. With reward = +1 per new city (never reached by either policy) + 0.01 per capital pop + 0.05 per
turn - 0.001 per decision, ending a turn in 14 decisions instead of 33 is worth ~0.02 per decision and nothing else
pays, so the optimiser found the clock. cap_pop 9.5 is more turns elapsed, not better management.

Consequence for the RL path: the reward has to pay for development per turn (population, production actually set,
cities founded, the four X) before more PPO is worth running; raw turn advancement must not dominate. Throughput
levers measured the same morning (dynamic core via respawn instead of load_state, async per-env stepping, more
environments, shorter bridge tick) are independent of this and still untouched.

## Throughput: four levers, measured (2026-12-09 evening)

Boss approved all four levers from the morning's breakdown. Changes:

1. **Dynamic core.** `state_restore()` in `dosbox_lua.cpp` now calls `CPU_Core_Dynrec_Cache_Reset()` (new, `core_dynrec.cpp`:
   releases every code page through `ClearRelease()`), so a raw RAM restore no longer leaves stale translations behind.
   The screen tracker and seed pin already ran on the dynamic core (`OG_DynBlockHook`). `run-gym-envs.sh` defaults to
   `GYM_CORE=dynamic`.
2. **Bridge tick.** `LUA_FRAME_INTERVAL_MS` is a runtime value: `DOSBOX_LUA_TICK_MS` (1..1000, default 100 so
   og-autopilot.lua is unchanged), exposed to scripts as `dosbox.tick_ms`. `mom-gym-env.lua` takes HOLD/SKIP/SETTLE in
   emulated ms (`DOSBOX_GYM_HOLD_MS` 100, `_SKIP_MS` 1000, `_SETTLE_MS` 100) and converts to ticks; the gym launcher
   defaults to a 20 ms tick (hold 5, skip 50, settle 6 ticks).
3. **Asynchronous collection.** `mom_ppo.py` `Runner.collect()`: every environment runs its 256 decisions in its own
   thread at its own pace; the lockstep `step()` (slowest environment gated every step) is kept but unused.
   `torch.set_num_threads(1)` during collection, `--torch-threads` (8) for the update.
4. **16 environments.** `run-gym-envs.sh` has a set-wide memory guard (N x 160 MB + 4 GB must be available).

Micro-benchmark, `bench_bridge.py` (one environment, world 700, median host ms per decision; `experiments/perf/bench.tsv`):

| core, tick      | noop | Spells press | Esc back | ignored key (1 s emulated timeout) | presses landed | restore, then presses |
|-----------------|------|--------------|----------|------------------------------------|----------------|-----------------------|
| normal, 100 ms  | 18   | 209          | 173      | 429                                | 30/30          | ok, 10/10             |
| normal, 20 ms   | 4    | 180          | 150      | 398                                | 30/30          | ok, 10/10             |
| dynamic, 100 ms | 3    | 19           | 18       | 44                                 | 30/30          | ok, 10/10             |
| dynamic, 20 ms  | 1    | 17           | 16       | 43                                 | 30/30          | ok, 10/10             |

The dynamic core is the lever (10x on anything the game has to do); the short tick only lowers the floor, because a
press is dominated by the game's own emulated reaction time (the Spellbook takes most of an emulated second to open)
and the ignored-key timeout is one emulated second by design.

Like-for-like clone evaluation, pay5, argmax, 1,500 decisions, worlds 600-603 (`eval.tsv`):

| stack                     | mean turn (per world)  | cities | reward | wall per env   | decisions/s per env |
|---------------------------|------------------------|--------|--------|----------------|---------------------|
| normal/100 (settle)       | 45.5 (42, 56, 45, 39)  | 1.00   | 0.795  | 174-202 s      | 7.4-8.6             |
| dynamic/20 (new default)  | 41.0 (45, 42, 35, 42)  | 1.00   | 0.567  | 15-22 s        | 68-98               |

Same behaviour within the four-world spread (screens and action mix below), 9x the speed.

PPO throughput, `mom_ppo.py --envs 16 --steps 256 --temp 1.3` from pay5, 3 iterations (`experiments/rl/ppo11-speed`):
343, 364, 368 decisions/s; 12,288 decisions in 34 s. Run ten (4 environments, lockstep, normal/100) did 7.1/s: a 52x
gain, so run ten's 40,960 decisions now take about 2 minutes instead of 94. 16 DOSBoxes took ~1.6 GB.

Not done: `stu-dosbox-stock-changes.patch` was not regenerated (recipe unknown); the overlay copies of
`dosbox_lua.cpp` and `core_dynrec.cpp` are current.

## Learning the game by rounds (2026-12-09 night): knobs and columns added
- `turns.tsv` gained the capital's economy as the game computed it each turn: `p0_cap_prod` (production per turn),
  `p0_cap_accu`, `p0_cap_gold`, `p0_cap_upkeep`, `p0_cap_food`, `p0_cap_farmers`, `p0_cap_popk`, `p0_cap_cons`,
  `p0_cap_sawmill` (s_CITY offsets in og-autopilot.lua H.capital_econ).
- `OG_STYLE_SETTLERS_MIN_POP=N`: no Settlers from a city below N thousand (round 2 showed back-to-back Settlers hold a
  capital at 3-4k for 100 turns).
- `og-round-summary.py DIR VARIANT...`: per-game and per-variant table of 2nd/3rd/4th city turns, Sawmill turn, capital
  production at 25/50/100, gold, pop, units, defeats; writes DIR/summary.tsv.
- Rounds and findings: experiments/knowledge/mom-rules.md (rules with sources) and experiments/knowledge/overnight-2026-12-09.md.
Night of 2026-12-09: seven rounds, findings and the best recipe (Granary first, Settlers from 4k, `OG_STYLE_FARMER_TRIM=1`,
`OG_STYLE_HIRE=0`) in experiments/knowledge/morning-report-2026-12-10.md and mom-rules.md.

## 2026-12-10: site choice by the Surveyor's numbers, explorers, a Magic Spirit from the spellbook

Boss's doctrine (2026-12-09): max pop first (river, coast, grassland), then production (hills, mountains), every city as close
to the frontier as possible, a few further out for terrain specials; both starting units scout; a Magic Spirit is the cheap
scout (no gold, no food, crosses water). Three knob groups implement it; all default off.

| knob | effect |
|---|---|
| `OG_STYLE_SITE=survey` | a settler's target square is the best Surveyor score within `OG_STYLE_SURVEY_R` (default 7) that passes Map_Square_Survey and the threat filter; default `ai` keeps the nearest-square rule |
| `OG_STYLE_SURVEY_W="pop=10,prod=2,gold=0.2,spec=5,dist=2,unexp=3"` | weights: score = pop x maxpop + prod x production% + gold x gold% + spec x minerals - dist x distance to the nearest own city - unexp x unexplored squares (unexplored squares count for nothing, as the Surveyor shows them) |
| `OG_STYLE_EXPLORE=T` | until turn T, `OG_STYLE_EXPLORE_UNITS` (1) of the capital's units walk one step a turn toward the nearest explored square touching an unexplored one, then walk home; the city keeps `OG_STYLE_EXPLORE_KEEP` (1) |
| `OG_STYLE_EXPLORE_NEAR=w` | an explorer's next goal is the frontier square with the smallest walk + w x distance from the nearest own city (default 1: the settling ring first, then outward; 0 = nearest frontier to the unit, which drifts away) |
| `OG_STYLE_CAST_SPIRIT=N` | keep N Magic Spirits: the Spells button, the spellbook page holding spell 201, its row; a summoned spirit explores for the whole game, water included |

Log lines: `SITE turn T settler U at (x,y) -> (tx,ty) maxpop P prod +Q% gold +G% minerals{..} wild W unexplored U dist D score S`
for each new target, `FOUND turn T (x,y) ...` at every founding, `EXPLORE: ...` when an explorer leaves, reaches the field, comes
home or is lost, `CAST: Magic Spirit, spellbook page P slot S ...` when the row is clicked. turns.tsv gained `p0_explored`
(explored squares on the human's plane); og-round-summary.py reports it at turns 25/50/100.

Where the numbers come from: ReMoM CITYCALC.c Compute_Base_Values_For_Map_Square and Terrain.c (food x2 per square / 4, production
percent per square, river 20 / coast 10 / mouth 30 gold percent, minerals from `_map_square_terrain_specials` 9CB8), read only for
squares the human has explored (`_square_explored` 9CB0). The spellbook layout is SBookScr.c's (12 hidden row fields, F/B page
turns, `m_spellbook_pages` at C8FA, `g_spellbook_left_page` at C924). Details in experiments/knowledge/mom-rules.md.

Smoke test (seed 900, 60 turns, all three on): explorer out at turn 0 and home at 33; Magic Spirit clicked at turn 1 with 3 mana,
summoned at turn 10; explored squares 21 -> 248 by turn 60 (107 with the unit alone, 79 in round 5's R); cities founded at
Surveyor max pop 17 (+23%) turn 25, 16 (+24%) turn 37, 6 (+21%) turn 57. Round 8 (experiments/runs/round8) measures the
variants on the eight worlds.

## 2026-12-10 (evening): finish what the city started; Enemy City window escape

Round 9 (experiments/runs/round9) showed two autopilot faults. (1) The review switched the capital from City Walls to
Settlers every time population reached 4; the accumulated production (s_CITY Prod_Accu, +0x5E) carries over, so the
60-point Settlers completed at once from the walls' points, the surplus was lost on completion, and the 150-point walls
restarted from 0 every time (seed 901: four restarts in 100 turns; Sawmill suffers the same way, median completion turn 111). (2) A route click on an enemy city opened the Enemy
City window with no look pending, and the autopilot stalled on it (two games at turn 144).

| knob | default | effect |
|---|---|---|
| OG_STYLE_FINISH | 0 | 1: at a production review, keep the item in progress while it has points on it and the build order names it (Settlers, Unit, or a building); gates are ignored for that one pick. The review record (`STACK.review`: city, construction, Prod_Accu) is taken in `H.city_needing_production` and used once by `H.choose_production` for that city only. |

The Enemy City window is now closed with Esc whenever the screen tracker reports it and no city look is pending
(`esc EnemyCity` in the style log). Sources: ReMoM NEXTTURN.c City_Apply_Production (Prod_Accu accumulates and zeroes on
completion; City_ovr55.c zeroes it at founding and ownership change, EVENTS.c:841 in one event; no reset on a change),
round 9 turns.tsv p0_cap_cons / p0_cap_accu columns.

Two follow-ups the same evening. (a) The finish rule and units: the OG keeps the same unit in construction after one
completes, so a unit "in progress" always has points on it; round 11's "Unit:3" built four Swordsmen in a row. A unit in
progress is now kept only while `H.want_item` still accepts it (garrison cap, pop and gold gates); a building in progress
is kept whenever the order names it. (b) Field-less screens: an AI wizard's diplomacy greeting ("Welcome to my lands,
Merlin...") and one other overland state (gold at -6) are drawn with no field registered and ignore Enter; the stall
watchdog ended two games on them. The overland fallback now presses and releases on the side panel (the full-screen click
point, never the map) once a field-less screen has sat for 20 ticks (`click no-field screen` in the style log).

Garrison findings (rounds 9-12, experiments/knowledge/mom-rules.md): City Walls complete only with OG_STYLE_FINISH=1
and win defences; three Swordsmen before the first Settlers beat the early raider that takes seed 904 at turn 51; no
cheap garrison survives the AI wizards' war stacks past turn ~130 in the basic style.

## 2026-12-10 (late): the goal reward, built from Boss's recorded game

Boss: the reward was to come from his game (find what he did that changed the numbers, judge which changes are improvements,
set those as goals, check the model moves toward them). `og-goals.py SESSION_DIR` extracts them (goals.md + goals-*.tsv under
`experiments/human/20261208-114622/`): one city for 100 turns (capital 4k -> 10k, 11 buildings, 2 heroes, lairs cleared), then
settler waves and one capture (4 cities at 112, 7 at 200, 8 at 225), colonies Housing -> Sawmill -> Builders Hall -> Granary,
roads from 172, 0 cities lost in 333 turns.

`mom-gym-env.lua` now appends to every observation line (reward only; the observation vector and the clones' input layer are
unchanged): `g_heroes g_spells g_roads g_fame` and `gc=wx,wy,wp:pop:bmask:prod:gold:upkeep:food:cons;...` per own city.
`mom_field_env.py` `MOM_REWARD=goals` (default; `turns` = the 2026-12-08 reward) pays on a new high of each number, per city:

| goal | pay | read from |
|---|---|---|
| population +1k (any own city) | +1 | gc pop |
| building completed (first sight of each building in each city; a replaced Granary stays paid) | +1 | gc bmask |
| production +1 (per city) | +0.1 | gc prod |
| hero hired | +3 | g_heroes |
| fame +1 | +2 | g_fame |
| new city (own count new high; 0 = table flicker, ignored) | +3 | h_cities |
| spell known | +1 | g_spells |
| road connection | +0.5 | g_roads |
| per turn with total food < 0 | -0.5 | food |
| city lost (own count below the last turn's) | -5 | h_cities |
| defeat | -20 | defeated |
| per decision | -0.001 | |
| turn counter | 0 | |

Per-turn terms are read on the first settled Overland tick after a turn change (the change tick shows h_cities 0 / food -2
while the game rewrites its tables). Baselines are taken at first sight, nothing paid for the start state. `mom_ppo.py` logs
per iteration what the reward paid for (`paid ...`) and where each game stands (`now turn/cities/cap_pop`).
Caveat: in DeMoM-generated worlds the capital's road_connections bytes are non-zero at turn 0 (40 bits; Boss's OG-generated
game has 0): junk that the first-sight baseline absorbs.

`ppo12-goals` = pay5 clone, 4 envs (ports 8680-8683, worlds 610-613), 100 iterations x 1024 decisions, temp 1.3, max 6000
decisions per episode, dynamic core: 124-165 decisions/s (ppo10: 7/s). Log `experiments/rl/ppo12-goals/train.log`.

**ppo12-goals result (2026-12-10 22:16).** 100 iterations, 102,400 decisions, 817 s. What the reward paid over the run: pop 94,
spell 73, hero 51 (17 hires), building 5, prod 8, food_neg -42 (84 turns), defeat -60 (3 games). No game reached a second city.
Eval on worlds 600-603, 3,000 decisions, argmax, goal reward (`experiments/rl/eval-goals.tsv`, traces in `traces-goals/`):

| policy | mean turn | goal return | cap pop | buildings completed | heroes | spells | cities | screens used |
|---|---|---|---|---|---|---|---|---|
| bc_field_pay5 (clone) | 84 | 3.4 | 7.8 | 0.25 | 0.5 | 13.8 | 1 | Overland, Production (loops), City |
| ppo12-goals iter 100 | 143 | 12.3 | 9.5 | 0 | 1.25 | 13.8 | 1 | Overland and Combat only |
| ppo10 iter 40 (clock reward) | 120 | 12.9 | 9.3 | 0 | 1.5 | 14.8 | 1 | Overland only |

Reading: the reward pays for the right things (its components are population, spells and heroes, all verified), but every point
the model earned came from development that happens by itself when turns pass (population grows, research completes, heroes
knock and the model learned to press Hire). It never completed a building and never changed production: the trace is 2,046
noops, 618 dismiss clicks, 156 Next Turn, 156 Done, 2 Hire out of 3,000 decisions, the Production screen never opened. The
clock-pressing ppo10 scores the same under the goal reward. The active goals (buildings in Boss's order, Settlers, colonies)
sit behind a Change -> row -> OK sequence whose pay arrives 20-60 turns later; exploration at temp 1.3 from a clone that loops on
that screen never collects it. Throughput is no longer the limit: 115 decisions/s per environment, a 150-turn game in 26 s.
Next lever: pay the choice, not the completion (a production change to a building the city lacks, in Boss's order, paid at the
OK press), or decide at the level Boss's game is recorded at (mom_play.py macro actions: prod ITEM, Settlers, Hire, tax).

### 2026-12-11: lateness and progress potentials (Boss's "t minus turns")

Boss rejected paying the production choice at the OK press (an action reward is farmed regardless of outcome: the 1998 bicycle
that rode in circles). Literature and reasoning: `experiments/knowledge/reward-design-notes.md`. ppo12 was not hacked; it is
a horizon problem: gamma 0.995 has a half-life of 138 decisions (7 turns) and a building pays 140-800 decisions after the press.

Both new terms are potentials (Ng, Harada & Russell 1999: reward = Phi(cur) - Phi(prev), Phi of state only, so no cycle pays
and the optimal policy is unchanged), in `mom_field_env.py` `potentials()`:

- Lateness: `MILESTONES` = the turn Boss had each capital building in his recorded game (Granary 8, Sawmill 36, Marketplace 44,
  Farmers Market 52, Foresters Guild 64, Armory 68, Stable 72, Miners Guild 92, Library 96, Shrine 96, Fighters Guild 112) and
  `CITY_MILESTONES` (2 cities by 104, 3 by 108, 4 by 112). Phi_late = -1/3000 per decision per unmet milestone whose turn has
  passed (decisions, not turns: stalling the clock does not avoid it; meeting the milestone refunds it). A whole episode late
  on one milestone costs 1.0, the same as its completion pay.
- Progress: Phi_prog = 0.5 x accu/cost toward the current construction when it is a building the city lacks or Settlers
  (0 for Housing, Trade Goods, other units). `mom-gym-env.lua` appends `:accu` (s_CITY +5E Prod_Accu) to each `gc=` city
  record. Credit for the OK press arrives at the next turn tick (about 20 decisions) instead of at completion. `BUILDING_COST`
  = the BUILDDAT costs; Boss's timeline matches them (Granary 40 at 6 per turn = turn 8).

Smoke (random masked policy, world 611, 600 decisions): accu 0,2,4,...,12 over turns 2-8 on a Sawmill the policy picked at turn 2,
prog paid 0.01 per turn, late counters empty until turn 8. `ppo13-potentials` = same setup as ppo12 (pay5 clone, 4 envs ports
8690-8693, worlds 610-613, 100 x 1024 decisions, temp 1.3, max 6000), log `experiments/rl/ppo13-potentials/train.log`.

**ppo13-potentials result (2026-12-11 12:56).** 100 iterations, 102,400 decisions, 964 s. What the reward paid over the run:
pop 67, spell 53, hero 60 (20 hires), prod 5.4, prog 0.2, building 0, food_neg -44, late -121.5, defeat -60 (3 games). Many
training episodes ended by the 400-decision stuck limit (unstick 30-187 per episode), as in ppo12.

Scored on worlds 600-603, 3,000 decisions each, argmax, all three under the new reward (eval-goals.tsv labels `*-pot`):

| policy | turn | return | cap pop | buildings in capital (3 at start) | heroes | cities | Production screen (id 8) ticks |
|---|---|---|---|---|---|---|---|
| bc-pay5 | 84 | 0.5 | 7.8 | 3.25 (one Sawmill-class completion in world 603) | 0.5 | 1 | 2,599 of 12,000 |
| ppo12 iter 100 | 143 | 4.5 | 9.5 | 2.25 | 1.25 | 1 | 0 |
| ppo13 iter 100 | 124 | 7.0 | 10.3 | 3 | 1.5 | 0.75 (world 602 lost its capital at turn 95, not defeated) | 0 |

ppo13 pressed, over 12,000 decisions: 7,050 noop, 2,865 dismiss click, 1,003 field 8, 511 field 2, 493 field 1, 15 Enter. It never
opened the Production screen; neither did ppo12. The potentials are correct (the random-policy smoke earned prog on a Sawmill) but
PPO exploration from the pay5 clone never produced the Change -> row -> OK sequence in 102,400 decisions, so there was nothing for
the progress term to credit, and the lateness term only lowered the score of the sit-and-pass policy (as intended) without a
reachable alternative. This is an exploration problem, not a reward problem; a potential cannot fix it (Ng 1999: it leaves the
optimal policy unchanged, and here the policy never samples the sequence). Known gap: losing the last city pays no city_lost
(the per-turn terms settle only on a tick with h_cities >= 1).

Next lever (recommendation, not built): one decision = one production target (the env presses Change -> row -> OK itself), so
exploration over 36 targets is one sample instead of a three-press sequence 20 decisions long; the progress potential then
credits the choice at the next turn tick. Alternative: reverse curriculum from Boss's per-turn saves (Salimans & Chen 2018).

### 2026-12-11: the macro production action (Boss: "Go ahead")

One decision = one production target for the capital. `mom_field_env.py` `MACRO_TARGETS` = Housing, the 33 buildings and
Settlers / Spearmen / Swordsmen (37 actions `prod:*`, appended to the 384 when the env is built with `macros=True`). The env
presses the screens itself (`_macro_prod`, after `mom_play.py` cityprod): Cities -> top city row -> Change -> the row whose
payload is the target -> popup OK -> City OK, then re-opens the city and presses the garrison box + Patrol when the city had a
garrison (the City screen cancels its orders). 8-9 game ticks; the policy sees one decision; rewards of the ticks are summed.
Mask: Overland with the Cities button up, at most `MACRO_CAP` 2 per turn, not a building the capital has or is building, not a
target the popup refused this turn, and once the popup has been seen only the targets it offered (until the capital's building
set changes). Smoke (world 610, random policy): Stable set in 9 ticks, accu 10 by turn 3, prog paid; Foresters Guild /
University / Parthenon refused in 8 ticks each (prerequisites), which is why the offered filter was added.

`mom_ppo.py --macros`: `ActorCritic(bc, n_macro)` appends a zero-initialised macro head over the clone's trunk plus
logsumexp(clone logits) + log(eps/(1-eps)) - log(n_macro), eps 0.1, so the extended clone gives the macro group 10% of its mass
before masking (checked: 0.100) and the KL-to-clone penalty measures the drift from there. Checkpoints carry `macro`;
`mom_eval.py` builds the matching head and env (`--macros` implied). `ppo14-macro` = pay5 clone, 4 envs ports 8690-8693, worlds
610-613, 100 x 1024 decisions, temp 1.3, max 6000, goal reward + potentials; log `experiments/rl/ppo14-macro/train.log`.
First launch (14:18) died 14 s in: `action_mask()` returns early in a battle, before the macro slots were appended, so the first
battle handed the trainer a 384-long mask against 421 logits. The slots are now appended right after the base mask on every
tick (a battle offers none); relaunched 14:2x as `ppo14-macro` (first log kept as train-crash1.log).

**ppo14-macro result (2026-12-11 14:44).** Second launch died at iteration 5: world 612 lost its capital, the game ended and the
trainer's reset hit the closed socket (`Runner._step_env` now retries the reset against the respawn). Third launch 14:25-14:40:
100 iterations, 102,400 decisions, 882 s. Paid over the run: building 133 (ppo13: 0; by block of 20 iterations 18, 23, 15, 33,
44), pop 169 (67), prod 30 (5.4), spell 119, hero 75, prog 14.9, late -157, food_neg -66, defeat -200 = 10 games (ppo12/13: 3),
mostly worlds 611 and 612 losing the capital.

Scored on worlds 600-603, 3,000 decisions (eval-goals.tsv):

| policy | turn | return | cap pop | buildings completed | prod | cities | macros used |
|---|---|---|---|---|---|---|---|
| ppo14 argmax | 141 | 6.5 | 10 | 0 | 9 | 1 | 1 in 12,000 decisions (failed) |
| ppo14 sampled, world 600 | 203 | 24.6 | 15 | 12 | 27 | 1 | 86 (75 set, 11 refused) |
| ppo14 sampled, world 601 | 176 | 26.1 | 15 | 13 | 29 | 1 | 83 (78 set, 5 refused) |
| ppo14 sampled, world 602 | defeated at 2,846 decisions | -12.1 | - | 3 | - | 0 | 54 (52 set) |
| ppo14 sampled, world 603 | 195 | 38.8 | 18 | 14 | 43 | 1 | 112 (97 set, 9 refused, 7 failed) |
| Boss (recorded game) | 148 / 176 | - | 10 / 11 | 13 / 15 | 30 | 1 / 6 | - |

Reading. Sampled, the model builds: 12-14 buildings in 176-203 turns against ppo13's 0 and Boss's 13 by turn 148; capital pop
15-18 (Boss 10-11); production 27-43 (Boss 30). Argmax never picks a macro: 37 targets share the macro mass and none beats the top
field action, so the greedy policy is ppo13 again. The macro itself is reliable: 302 of 335 macros set a target (15 ticks each
with the garrison restored, Patrol restored in all 273 cases where the city had a garrison; 0 restore failures; 6 "no row" when the
Cities list did not open in 7 ticks, 1 "no popup OK"). What the model does badly: it switches targets every 1-3 turns (world 601:
Settlers at turn 0, Shrine 2, Stable 2, Marketplace 3, Granary 5, Marketplace 7, City Walls 9, ...; favourites over the four games
Shrine 26, Marketplace 21, Armory 21, Stable 20, Settlers 20, City Walls 19) where Boss changed production only when the previous
item completed; it set Settlers 20 times and founded no city (never moved them); world 602 lost its capital (18 unit-move keys in
that game). Known gap: the eval row for world 602 reads turn -1 after the game process exited.
Next levers, not built: train longer (the building pays were still rising at iteration 100); mask a macro while a real target
is in progress (Boss's rule: change production when it completes); a settle macro for a Settlers stack (Boss: move to the site,
Build). The 10 defeats need the garrison question answered from a trace of world 611/612.

### 2026-12-11 (15:00): product, not target; no production change while a product is in progress; 300 iterations

Boss: what a city builds is its **product** (an item is an in-game artefact). `MACRO_TARGETS` -> `MACRO_PRODUCTS`, comments
reworded. New mask rule from his game (goals-events.tsv: 139 production changes in 333 turns, 90 right after a building completed,
the rest leaving Housing or following a produced unit): the production actions are all masked while the capital works on a
building it lacks, or on a unit with at least one turn of progress (a unit just produced shows less than one turn). Housing and
Trade Goods may be changed any time. Checked offline: Housing 33 open, Granary in progress 0, Settlers in progress 0, Settlers just
produced 34. `ppo15-macro-rule` = ppo14's setup for 300 iterations (ports 8690-8693, worlds 610-613), log
`experiments/rl/ppo15-macro-rule/train.log`; expected 45 min.

### 2026-12-11 (15:50): the settle macro

One decision for a Settlers stack. `mom-gym-env.lua` `site_info()` adds `site=vx,vy,wx,wy,dist,score,ACT,SET` to every observation
whose presented stack holds a Settlers: the best square of the visible 12x10 map window by Boss's survey arithmetic ported from
og-autopilot.lua (H.survey / H.survey_score: the Surveyor's maximum population, production and gold bonuses, minerals, unexplored
squares, distance to the nearest own city; weights pop 10, prod 2, gold 0.2, spec 5, dist 2, unexp 3) over explored squares only,
rejecting water, squares within 3 of any city and squares with a lair or node. ACT/SET = one digit per stack slot (active flag,
is-a-Settlers). `mom_field_env.py` `_macro_settle()`: press the slot icons until only the Settlers are active, then left-press
the site's cell (the game walks the stack) or, standing on it, press Build (280,186) and accept the name with Enter. Masked unless
the token is present on the Overland. `--settle` in mom_ppo.py / implied by the checkpoint in mom_eval.py (422 actions).
Also: one product change per turn (a product set this turn shows no progress, which the in-progress rule read as "just produced").

Smoke 1-3 (new games, random driver): no Settlers survived to be presented in 47-77 turns (the random player starves its units),
so the test moved to Boss's own save. Smoke 4, `run-og-games.sh --save experiments/human/20261208-114622/saves/turn_096.GAM`
under the gym Lua (port 8711): turn 97 "move to (36,18) dist 5 score 297", repeated at 99 and 101 as the settler walked, turn 102
"Build at (36,18)", cities 1 -> 2, +3 paid. Boss founded Bremen on (36,18) at turn 101-104. The name prompt did not register as a
text field within 6 ticks; the city was founded regardless (noted, not understood). Starting a gym game from a save is now a known
path (the reverse-curriculum lever).

**ppo15-macro-rule result (2026-12-11 19:58).** Started 19:20 (not 14:55: the launch waited on Boss's reply), died at iteration 128
of 300: world 612 used up its 20 respawns (the capital falls and the wizard is defeated at turn ~60-64 under a sit-and-pass policy;
final save of env_2_run17: turn 64, Merlin 0 cities 0 units) and `Runner` gave up after 3 failed resets. 131,072 decisions in 38
min. Paid: building 154 (ppo14: 133 in 100 iterations), pop 148, prod 28, spell 116, hero 66, prog 9.4, late -108, food_neg -19,
defeat -420 = 21 games (world 612 most of them). Per 50 iterations: building 17 / 59 / 78 (iterations 101-128 alone), defeat
-80 / -280 / -60. Checkpoints to ppo_iter128.pt; scored below as `ppo15-rule-128` / `-sample`.
`ppo16-settle` launched 20:0x: ppo15's setup plus `--settle` (422 actions), RESPAWNS=200, 300 iterations; log
`experiments/rl/ppo16-settle/train.log`; expected 45 min.

Scored (worlds 600-603, 3,000 decisions, eval-goals.tsv `ppo15-rule-128*`): argmax = turn 137, return 7.7, 0 buildings, 0 macros
in 12,000 decisions (unchanged: no single product ever beats the top field action). Sampled: products set 11-16 per game (ppo14:
75-97), one at a time and held to completion (world 600: Shrine 0, Library 20, Stable 33, Settlers 46, City Walls 55, Swordsmen 85,
Housing 88, Spearmen 89, Shipwrights Guild 100, Granary 111, Armory 117, ...); buildings completed 7 / 10 / 8 / 12; worlds 601
and 603 reached turns 148 / 155 with capital 13k and production 22 (return 19.8 / 24.6); worlds 600 and 602 were DEFEATED (602
with 488 unit-move keys: the sampled policy walks its units out). The rule removed the thrash; the build pace per game is ppo14's
with a fifth of the macro ticks; the losses are the garrison question, now the largest term in the return (-20 each).

**ppo16-settle result (2026-12-11 20:39).** 300 iterations, 307,200 decisions, 2,412 s, 5 reconnects. Paid: building 394 (per 50
iterations 19 / 22 / 45 / 60 / 140 / 108), pop 305, prod 78, spell 288, hero 138, prog 15, late -257, food_neg -49, defeat -740
= 37 games (per 50 iterations -60 / 0 / -100 / -140 / -140 / -300), city 0: no city founded in the whole run, and the "now"
lines never showed a second city. Scored below as `ppo16-settle-300` / `-sample`.

Scored (worlds 600-603, 3,000 decisions, `ppo16-settle-300*`). Sampled: products set 14 / 11 / 8 / 11 per game, held to completion
(world 603: Shipwrights Guild 0, Sawmill 21, Granary 39, City Walls 45, Shrine 62, Stable 70, Armory 79, Swordsmen 88, Foresters
Guild 92, Library 109, Miners Guild 119); buildings completed 8 / 10 / 6 / 11; world 600 DEFEATED, 601 turn 173 capital 14k return
25.0, 602 turn 111 capital 4k, 603 turn 131 production 37 return 21.8. Settlers set 2 / 1 / 0 / 0 times; **settle actions taken: 0
in all four games**, as in training (city 0 in 307,200 decisions). Argmax: 12 macro uses in 12,000 decisions (the first greedy
macro use), buildings 3 / 1 / 1 / 1, world 602 lost its capital.

Reading. The production macro with the one-product-at-a-time rule is now the model's way of building: 6-11 completions by turn
100-170 in every sampled game. The settle macro is correct (Boss's save: founded on his own square) but was never sampled: it is
one slot of a 38-way macro head with a 10% group prior (0.26% per slot), and its mask opens only on the few ticks per turn when
a Settlers stack is presented, so the whole run offered perhaps a few thousand such ticks and a handful of samples, none followed
by the second decision (Build) that pays. Defeats rose with training (ppo14 10, ppo15 21 in 128 iterations, ppo16 37): the model
builds and does not garrison; the -20 arrives at turn 60. Next levers, not built: a prior of its own for the settle slot when its
mask is open (or the autopilot's rule: a presented Settlers stack settles), Boss's garrison doctrine as a reward term that pays
before the capital falls (units in the capital vs the threat seen), and the argmax question.

Summary table (worlds 600-603, 3,000 decisions):

| policy | games lost | buildings completed per game | capital pop at end | cities |
|---|---|---|---|---|
| ppo13 argmax (no macros) | 0 (one capital lost) | 0 0 0 0 | 10 | 1 |
| ppo14 sampled (macros) | 1 | 12 13 - 14 | 15-18 | 1 |
| ppo15 iter 128 sampled (+ rule) | 2 | 7 10 8 12 | 13 | 1 |
| ppo16 iter 300 sampled (+ settle) | 1 | 8 10 6 11 | 14 / 4 / 12 | 1 |
| ppo16 iter 300 argmax | 0 (one capital lost) | 3 1 1 1 | 10-12 | 1 |
| Boss, turn 148 | 0 | 13 | 10 | 1 (6 by 176) |

### 2026-12-11 (21:00): research round two and trial ppo17 (Boss: research, plan, implement, trial)

Taxonomy and sources in `experiments/knowledge/reward-design-notes.md` ("Research round two"). Four changes, all from it:
1. Action prior for the settle slot (Rosman & Ramamoorthy 2012; SAC-X's scheduler in spirit): `mom_ppo.py` `SETTLE_PRIOR` 0.5, the
   settle logit = logsumexp(clone logits) + 0 so it has even odds against everything else whenever its mask is open (checked:
   0.474 unmasked); the 37 production slots keep the 10% group. `ActorCritic(bc, n_macro, settle)`, prior stored as a buffer.
2. Backplay / reverse curriculum (Resnick et al. 2018; Florensa et al. 2017; Salimans & Chen 2018): `run-gym-envs.sh` `OG_SAVES`
   starts environment i from a save; ppo17 env 0 = Boss's turn_096.GAM (Settlers in Banbury), env 1 = turn_104.GAM (Bremen
   founded, Oxford's Settlers to come), envs 2-3 new games (worlds 612, 613). The Lua's reset returns to the save every episode.
3. Garrison potential (Boss's doctrine, my reading of the floor): `GARRISON_W` 1/1500 per decision per unit the capital is short of
   2 (3 after turn 60), refunded when met; `cap_garrison` from the gym. Unit test: 1 short for 2 decisions = -0.0013, refunded.
4. Horizon: `--gamma 0.998 --lam 0.97` (half-life 346 decisions, ~17 turns; GAE half-life 32); `--max-steps 2000` (~100 turns).
`ppo17-backplay`: 300 iterations, ports 8690-8693, log `experiments/rl/ppo17-backplay/train.log`; expected 40-45 min.
First ppo17 launch (22:44) stalled in the two save-start environments: their episodes ended by the 400-decision stuck limit
without a single turn change and reset to turn 96 / 104 again (6 units awaiting orders at Boss's turn 96, the clone at temp 1.3
dawdles in the Spellbook). A probe of its iteration-10 checkpoint on a fresh turn_096 game at temp 1.0 took 100 decisions to the
first turn change and then settled: "move to (36,18)" at turns 97-101, "Build at (36,18)" at 102, cities 1 -> 2, +3 paid, 8
settle uses in 600 decisions (the prior works). `STUCK_LIMIT` is now `MOM_STUCK_LIMIT` (default 400); relaunched 22:5x with 1200.
Second ppo17 launch (22:48, stuck limit 1200): the save-start games played their FIRST episode (turn_096: city founded within 800
decisions, 96 -> 116; turn_104: third city, 104 -> 110) and never advanced a turn after their first reset (`load_state(0)` of a
save-started game; the new-game environments reset fine). Fix for tonight: `MOM_RESPAWN_PORTS` lists ports whose episode end
sends "quit" so the launcher respawns a fresh load (about 40 s per episode). Third launch 23:0x.
Third ppo17 launch (22:58) ran: each turn_096 episode founded a city by turn 102-104, the turn_104 game reached 3 cities by 110,
respawns clean. Its totals at iteration 104 showed **no `city` pay at all** (and `road` 31 for no roads): the city baseline was
taken from `h_cities` on the first tick after a load, where the half-written table reads a junk count under the 500 guard, so the
founding never counted as a new high. Fix: the city count is the number of plausibility-checked city records on a settled
Overland tick (cap 30); `road` weight 0 (a founded city adds junk road bits in DeMoM worlds). Unit test: junk 93 -> baseline 1,
a second record -> +3. Fourth launch 23:17 (`train-nocitypay.log` kept).
Correction (23:25): the fourth launch still logged no `city` while its turn_096 game stood at 3 cities by turn 113. The reward WAS
paid: the trainer's `paid` log summed `best["_last"]` after each decision, and a macro's inner ticks each overwrite `_last`, so a
+3 paid on the Build tick (followed by the name-prompt ticks) never reached the log; the eval's `paid` column (episode totals) had
shown city=3.0 all along. `step()` now logs the difference of the episode totals. The city-baseline fix stands (robustness) and
the fourth launch continues (its log under-reports what macros paid inside; the policy is unaffected).

Baseline for the save-start scoring (`experiments/rl/eval-save96.tsv`, traces in `traces-save96/`): ppo16 iteration 300 (settle
macro, no prior), sampled, 1,200 decisions from turn_096.GAM, two games: both founded a city (turns 106 and 112; Boss: 101-104),
2 settle uses per game, return 4.3. So with a Settlers stack actually presented, even the 1/38 slot gets sampled within a few
turns; the new-game failure was upstream (Settlers rarely produced and presented). ppo17's comparison follows.

**ppo17-backplay result (2026-12-12 00:19, fourth launch 23:17).** 300 iterations, 307,200 decisions, 3,698 s (the two save-start
games respawn each episode), 66 reconnects. Paid (the log under-reports what macros paid on their inner ticks, see the correction
above): building 341, pop 349, spell 280, hero 84, prod 53, prog 31.6 (ppo16: 15), late -183, garrison -66, food_neg -53, defeat
-880 = 44 games (ppo16: 37), rising per 50 iterations -120 / -80 / -160 / -140 / -160 / -220. Cities seen: turn_096 game 3,
turn_104 game 4, world 612 game 2 (a new game founded a city, the first time), world 613 game 1.

Scored (2026-12-12 00:19-00:23). From turn_096.GAM, sampled, 1,200 decisions (`eval-save96.tsv`): game 1 founded TWO cities, at
(36,18) on turn 102 and at (40,20) on turn 107, the squares Boss founded Bremen (101-104) and Oxford (109-112) on; 3 cities by
turn 108, +6 paid (ppo16: 1 city each at 106 / 112). Game 0 ordered the walk at 97 and again at 108 from the same distance (the
first move order did not take; cause not established) and founded nothing by turn 128.
New worlds 600-603, 3,000 decisions (`eval-goals.tsv` `ppo17-backplay-300*`):

| policy | games lost | buildings completed per game | capital pop | production | macros used |
|---|---|---|---|---|---|
| ppo17 sampled | 1 defeated + 1 capital lost | 15 7 5 14 | 12 / - / - / 13 | 26 / 13 / 9 / 45 | products 17 / 10 / 6 / 16, Settlers 1 / 1 / 0 / 0, settle 0 |
| ppo17 greedy | 1 defeated + 1 capital lost | 10 8 6 7 | 13 / 11 / - / - | 14 / 13 / 7 / 18 | 60 (ppo16 greedy: 12; ppo15: 0) |
| ppo16 sampled (yesterday) | 1 | 8 10 6 11 | 14 / 4 / 12 | 21 / 5 / 37 | settle 0 |

Verdict on the four changes (one run each, worlds 600-603 and Boss's saves): (1) settle prior: works where a Settlers stack is
presented (both save games settle; ppo17 faster and twice than ppo16), moot in new games where Settlers were set once per game
and never presented; (2) Backplay from turn 96 / 104: the save-start games founded 3-4 cities every episode and world 612's
new game founded a city during training (first new-game city in any run), but no new-world eval game settled: the curriculum
started AFTER the Settlers were built, so "order Settlers, then settle" was never the lesson; (3) garrison potential: no effect
visible on losses (44 defeats, nearly all world 612, which now falls within 20 turns of each restart; the floor drain was paid
-1 to -4 per game and ignored); (4) gamma 0.998 / lambda 0.97: the greedy policy now uses production macros (60 in 12,000
decisions) and completes 6-10 buildings per game, the first greedy play that builds; sampled play completed 15 and 14 in two
worlds (Boss: 13 by 148). Next (Backplay's own recipe): slide the start back to turn_088 / turn_080 saves where the Settlers are
not yet ordered, so the lesson includes the production choice; replace the fixed garrison floor with the visible threat; keep
world 612 as the defence test but not as a quarter of the training signal.

### 2026-12-12 (00:30): ppo18 (Boss: "go ahead" on the next steps)

1. Backplay window slides back: environments from Boss's turn_080.GAM and turn_088.GAM (Settlers not yet ordered; his first
   Settlers came at 96) and turn_096.GAM, plus three new games on worlds 610, 611, 613. World 612 (falls by turn 20-60 under every
   policy) leaves the training set and stays a defence test. Six environments.
2. Garrison term by the visible threat: `mom-gym-env.lua` adds `cap_threat` = units not the human's within Chebyshev 2 of the
   capital on its plane (the city's own sight); `potentials()` requires max(1, min(4, cap_threat)) units in the capital and drains
   GARRISON_W per decision per missing unit, refunded when met. Unit test: threat 3 with 2 units -> short 1 per decision; 3 units
   -> refund; threat 9 with 1 unit -> short 3.
3. Otherwise ppo17's setup (settle prior, gamma 0.998 / lambda 0.97, max 2000 decisions, respawn for the save-start ports,
   stuck limit 1200). `ppo18-backplay80`, ports 8690-8695, 300 iterations x 1536 decisions; expected 70 min.

**ppo18-backplay80 result (2026-12-12 07:05).** 300 iterations x 1,536 decisions = 460,800 in 2,901 s, 61 reconnects (save-start
respawns and defeats). Paid (log now complete): building 813, pop 720, spell 443, hero 264, prod 254, city 186 = 62 cities
founded, prog 52, late -339, food_neg -97, city_lost -15, garrison -8.7 (the visible-threat requirement was rarely unmet),
defeat -860 = 43 games. Per 50 iterations: building 70 / 131 / 112 / 144 / 155 / 201, city 33 / 33 / 24 / 30 / 24 / 42, defeat
-80 / -120 / -120 / -140 / -200 / -200. Cities seen: turn_080 game 2, turn_088 game 2, turn_096 game 3, world 614 game 2 (a new
game founded a city), worlds 613 / 615 1. Capital lost (sightings in the per-iteration state): world 614 83, turn_080 game 29,
world 613 22, world 615 18, turn_088 game 2, turn_096 game 0. So the losses are not one world's: 613-615 all lose capitals, and
the threat count within 2 squares does not announce them (garrison requirement met almost always, -8.7 paid in 460k decisions):
either the attackers arrive from beyond sight in one turn, or the garrison is there and loses. Scored below.

Scored from Boss's saves (sampled, `eval-save96.tsv`). From turn_080.GAM, 2,000 decisions: neither game founded a city; game 0
ordered Settlers at turn 119 (Boss: 96) and the episode ended at 120, game 1 never ordered them (13 and 8 buildings completed,
production 40 and 7). From turn_096.GAM, 1,200 decisions: game 0 founded on (36,18) at turn 102 (Bremen's square), game 1 never
used settle (1 city at turn 120). Across the save-start scorings so far: ppo16 2 of 2 games founded (turns 106, 112); ppo17 1
of 2 (two cities, turns 102 and 107); ppo18 1 of 2 (turn 102); from turn 80 none. The chain "order Settlers, then settle" did
not form in 300 iterations from turn 80 in the scored games, although the turn_080 training game reached 2 cities at times.

New worlds 600-603, 3,000 decisions (`eval-goals.tsv` `ppo18-backplay80-300*`):

| policy | lost | buildings completed per game | capital pop | production | macros |
|---|---|---|---|---|---|
| ppo18 sampled | 602 defeated | 8 11 3 12 | 12 / 12 / - / 13 | 14 / 30 / 5 / 25 | products 9 / 15 / 5 / 9, Settlers 1 / 0 / 1 / 0, settle 0 |
| ppo18 greedy | 602 defeated | 9 10 5 8 | 13 / 12 / - / 10 | 18 / 19 / 12 / 14 | 56, Settlers 0, settle 0 |
| ppo17 greedy (yesterday) | 602 defeated, 603 capital lost | 10 8 6 7 | | | 60 |

The day's new-world greedy line: ppo13 0 0 0 0 -> ppo16 3 1 1 1 -> ppo17 10 8 6 7 -> ppo18 9 10 5 8 (Boss: 13 by turn 148).
Greedy and sampled play now score alike (returns 19-22 in the three surviving worlds). Settling has still not appeared in a new
world: Settlers ordered in 1 of 4 sampled games, never under greedy. Verdict on the ppo18 changes: the slid-back Backplay window
(turn 80 / 88) did not form "order Settlers, then settle" in 300 iterations (in training the turn_080 game reached 2 cities at
times; in the scored games none); the visible-threat garrison term was almost never unmet and did not reduce losses (43 defeats,
spread over 613 / 614 / 615 and the turn_080 game); removing world 612 shifted the losses to 614. Recommendation: the chain is
too long for exploration in new games even at gamma 0.998 (order -> 12-30 turns of production -> presented -> walk 5 turns ->
Build); make Settlers-in-production a milestone of its own (Boss ordered them at 96) so the lateness drain starts there, and/or
Backplay from turn_092 (Settlers in production, not yet built); for defence, look at what actually takes the capitals (combat
logs of 602 / 612 / 614) before another term.

### 2026-12-14: Boss's two Settlers goals (ppo19)

Boss: "two different goals regarding settlers: one, you need to expand, so build a Settlers and pick the best area; two, you
found a great area, so build a Settlers." Built as:
- Goal one. `g_settlers` (the human's Settlers units) from the gym; `GOAL_W["settlers"]` 2.0 per Settlers produced (each increase
  of the count on a settled tick); a lateness milestone "Settlers" at `SETTLERS_TURN` 96 (Boss switched Banbury to Settlers at
  93-96), met by a Settlers seen or a second city. The first link of the chain now pays within one production cycle.
- Goal two. `site_vis` from the gym: the best visible site's survey score on the capital's plane whether or not a Settlers is
  selected (cached per view/turn), as a new observation scalar (index 46, /300). Founding pays `GOAL_W["site"]` 2.0 scaled from
  0 at score 150 to full at 300 on top of the +3 city pay (the macro records the Build's score). A bonus, not a drain: a drain on
  a visible great site would teach the model not to look.
- The observation grows 2178 -> 2179; `pad_checkpoint()` (mom_bc_field.py) inserts a zero column in an older clone's first layer
  (checked: identical outputs with the new input ignored). Unit test: Settlers drain from turn 97, +2 when a Settlers appears
  with the drain refunded, founding on a 297 site pays 3 + 1.96.

**ppo19-settlers result (2026-12-14 20:10, launched 19:17).** 300 iterations x 1,536 = 460,800 decisions in 3,137 s; six games:
turn_080, turn_088, new worlds 613-616. Paid: settlers 178 = 89 Settlers produced (per 50 iterations 12 / 28 / 30 / 30 / 34 /
44: goal one fires and grows), city 66 = 22 cities founded (6 / 3 / 9 / 9 / 27 / 12), site 29.7 (the founding bonus on about
15 of them), fame 148, building 405, pop 447, prod 155, prog 54, late -227, garrison -15, city_lost -10, defeat -1,120 = 56
games (-120 / -140 / -240 / -200 / -200 / -220), the most of any run. Cities seen: turn_080 game 2, turn_088 game 3, the four
new worlds 1 each. Capital lost (sightings): world 616 77, turn_080 game 51, world 614 39, 613 15, turn_088 game 6, 615 1.
So goal one works as a pay (89 Settlers), the chain to a city completed 22 times in the save-start games, and the losses rose
again with the Settlers: a Settlers costs a population point and the garrison term still did not bite (-15). Scored below.

Scored from Boss's saves (sampled, `eval-save96.tsv`, `ppo19-settlers-300-save80/88`). From turn_088.GAM, 1,500 decisions: game 0
ordered Settlers at turn 100 (Boss: 93-96), had them produced, walked them at 102 and founded on (36,18), Bremen's square, at
turn 107: +2 settlers, +3 city, +2 site bonus. The whole chain "order Settlers -> settle" in one scored game for the first time.
Game 1 ended at 878 decisions (turn 110) without ordering Settlers. From turn_080.GAM, 2,000 decisions: game 1 ordered Settlers
at turn 125, had them produced and walking at 127 when the episode ended at 128; game 0 did not order them.

New worlds 600-603, 3,000 decisions (`eval-goals.tsv` `ppo19-settlers-300*`):

| policy | lost | buildings completed | Settlers ordered (turn) | Settlers produced | settle |
|---|---|---|---|---|---|
| ppo19 sampled | none | 8 9 10 8 | 3 of 4 games (2; 82; 73 and 96) | 2 in world 603 | 0 |
| ppo19 greedy | 602 defeated, 603 capital lost | 7 7 6 7 | 0 | 0 | 0 |
| ppo18 sampled (12-12) | 602 | 8 11 3 12 | 1 of 4 | 0 | 0 |

Verdict. Goal one does what Boss meant: Settlers are ordered in 3 of 4 new sampled games (one at his turn 96, one at 73) against 1
of 4 before, 89 were produced in training, and from the turn-88 save the whole chain ran (ordered 100, founded 107 on Bremen's
square, with goal two's bonus). In new worlds the chain still stops after production within the 3,000-decision window (two
Settlers produced in world 603, never presented and settled before the end); greedy play orders none. Goal two paid on 15 of
the 22 training foundings and on the scored one; it cannot be judged on new worlds until they found. Losses: 56 defeats in
training on worlds 613-616, none in the four sampled scored games, two capitals under greedy; the garrison term stays inert.

### 2026-12-14 (20:30): the "sent" link, the explored-squares goal, and what the defeats are (ppo20)

World 603 under ppo19 produced Settlers at turns 101 and 117 and never moved them: after the first appeared the model set a
Marketplace and looped in the Spellbook; no Patrol or Done was pressed on them. In a new game at turn 100 the explored map is the
capital's own sight, so the survey finds no valid square beyond the 3-ring and the settle macro stays masked (site "-").
Two additions, both from Boss's own notes (Auto-MoM.md: "More cities? More population? More visible world map squares?"):
- `g_settlers_out` (Settlers not standing on an own city tile): `GOAL_W["sent"]` 1.0 per Settlers sent, and a lateness milestone
  "Sent" from turn 100 (Boss walked them at 101-103), met by a Settlers out or a second city.
- `g_explored` (explored squares on the capital's plane, 21 at turn 0): `GOAL_W["explore"]` 0.02 per newly explored square.
- The eval trace gets four diagnostic columns: site present, site_vis, explored, settlers.
Defeats re-read: every scored game that ended "defeated" ended on screen 206 = the Hall of Fame (the game's end screen) after
12 dismiss clicks and Esc/Enter; the last autosave (turn start) still shows the capital held (world 616 at turn 24, pop 5; world
612 at turn 64, Coventry with 2 units), so the capital fell during that turn's AI phase. Real defeats; the autosave precedes
them by less than a turn. `ppo20-sent-explore`: ppo19's setup, launched 21:17, expected 55 min.
Who took the capitals (last autosave before the fall, DeMoM dump, units within 4 squares): world 616 turn 24, Newland pop 5 with
Merlin's Spearmen and Swordsmen INSIDE and one neutral Halberdiers adjacent (a raider stack beats the starting pair; Boss's basic
order had City Walls and more units); world 612 turn 64, Coventry pop 5 with Merlin's Spearmen and Swordsmen THREE SQUARES OUT
and a neutral Swordsmen at four (the model walked the garrison out; the city stood empty). So two kinds of loss: the garrison
leaves, or the garrison is too weak for a turn-24 raider. The garrison term saw the first kind (0 units on the tile, requirement
1) but `GARRISON_W` 1/1500 makes an empty capital cost 0.0007 per decision, 0.07 per 100 decisions: inert by scale, not by signal.
Next run: GARRISON_W x 20 (an empty capital for an episode then costs about a defeat), or Boss's rule as a mask (the last
garrison unit may not leave).

**ppo20-sent-explore result (2026-12-14 22:10, launched 21:18).** 300 iterations, 460,800 decisions, 52 min. Paid: settlers 290 =
145 Settlers produced (34 / 44 / 50 / 52 / 52 / 58 per 50 iterations), sent 63 = 63 Settlers walked out (11 / 5 / 9 / 9 / 11 /
18), city 66 = 22 founded (6 / 9 / 6 / 12 / 15 / 18), explore 39 = 1,950 squares, site 31, building 751, pop 672, late -326,
garrison -13, defeat -1,940 = 97 games, the most of any run (-60 / -280 / -540 / -460 / -280 / -320). Cities seen: turn_080 game
2, turn_088 game 3, worlds 613 and 615 2 (new games founded cities in training), 614 / 616 1. Capital lost (sightings): 616 98,
turn_080 game 55, 614 46, 615 29, 613 16, turn_088 1. Reading before the scores: the two goals do what they name (145 Settlers, 63
sent, 1,950 squares) and units leaving the capital is exactly what loses it; the garrison term at 1/1500 did not weigh against
that (-13 in 460k decisions). Next run: GARRISON_W 1/75 (x20).

Scored from Boss's saves (sampled, `ppo20-sent-300-save80/88`). From turn_088, game 0: Settlers ordered at turn 96 (Boss 93-96),
produced, walked at 98 and 102, founded (36,18) at 103 (Boss 104), Settlers ordered again at 103, produced, walked toward (40,20)
at 106 (Oxford's square), a third ordered at 106: 2 cities by 107, return 19.0. From turn_080, game 0: Settlers ordered at 94 and
96, one produced by turn 96 when the episode ended (2,000 decisions, 125 per turn). The second game of each pair ended early
(565 and 861 decisions, unstick 30-39): the evaluator ran with the default stuck limit of 400 decisions without a turn change,
not training's 1,200; save-start scorings need MOM_STUCK_LIMIT=1200 too (noted, not yet rerun).

New worlds 600-603, 3,000 decisions (`ppo20-sent-300*`), with the four new trace columns:

| policy | lost | buildings completed | Settlers ordered | site ever visible | explored squares, start -> end |
|---|---|---|---|---|---|
| ppo20 sampled | none (3 games cut by the 400 stuck limit at 1,342-2,142 decisions) | 11 5 6 4 | world 600 at 58 and 123 | never, in any game | 21 -> 24 / 47 / 30 / 39 |
| ppo20 greedy | 602 defeated, 603 capital lost | 5 3 2 3 | none | never | 21 -> 21 |
| ppo19 sampled | none | 8 9 10 8 | 3 of 4 games | (not logged) | |

Verdict. A regression in new worlds: fewer buildings, greedy play nearly idle (1-2 product changes), and the two new terms did not
take there: 3-26 squares explored in 3,000 decisions against 1,950 in training (which happened in the save-start games, whose
maps Boss had explored), and no valid site was ever visible in any of the eight scored games, so the settle macro never opened.
In the save-start games the same model played Boss's opening to the turn (above). The training run's 97 defeats (units leaving
the capital, now paid to leave) are the likely cause of the greedy collapse. `ppo21-garrison`: ppo20's setup with GARRISON_W
1/75, launched 22:16, expected 52 min. Evaluations should run with MOM_STUCK_LIMIT=1200 from now on.

### 2026-12-14 (22:50): binaryalgorithm's suggestions, built for ppo22

A community member (binaryalgorithm) read the ledger: production carries over on a change (confirmed; the "unverified" is
closed), a city repeats a unit after completion with no new decision (so the Settlers pay rewarded repeats and idle Settlers),
discount per game turn rather than per decision, score the settler chain as one rising potential paid as gamma x Phi(s') - Phi(s)
so idle Settlers cost a little every turn, fix the site when the Settlers appear so better land never lowers the score. Boss:
"go ahead". Built:
- `mom_ppo.py --gamma-turn 0.99 --lam-turn 0.9`: no discount inside a turn, gamma_turn^dturn across turn changes (the rollout
  records the game turn per decision).
- `chain_potential()` in mom_field_env.py: Phi = 1.0 x Settlers production progress + 2.0 x [a Settlers exists] + 2.0 x (1 -
  dist/dist0) toward the target fixed at the first walk order + 4.0 x cities founded this episode (so Phi does not fall at Build);
  paid as GAMMA_TURN^dturn x Phi(cur) - Phi(prev) (MOM_GAMMA_TURN 0.99): idle Settlers cost 0.02-0.04 a turn. A repeat Settlers
  raises nothing. The gym sends `settler=wx,wy,wp` and `view=gx,gy`; the settle macro walks to the fixed target while it is on
  screen (`best["chain_target"]`), else to the survey's square. The separate "settlers" and "sent" pays are off (weights 0);
  Settlers progress left the generic progress potential. Unit test: production 0.12, produced +1.27, idle -0.02, 2 of 5 squares
  +0.75, arrival +1.12, founding: chain -0.04 (Phi stays 4 through the found stage), city +3, site +1.96.

### 2026-12-15 (00:20): ppo21 scored (garrison x20); ppo22 launched

**ppo21-garrison result (launched 22:16, done 00:07, 111 min; ppo20 took 52 min, the ppo20 scorings ran alongside the first
iterations).** 300 iterations, 460,800 decisions. Paid: settlers 346 = 173 produced (13 / 13 / 34 / 49 / 27 / 37 per 50
iterations), sent 135 (11 / 10 / 23 / 41 / 19 / 31), city 120 = 40 founded (3 / 3 / 6 / 10 / 6 / 12), site 40, explore 54 = 2,720
squares, building 358, pop 485, garrison -546 (-100 / -83 / -79 / -188 / -62 / -34), defeat -1,380 = 69 games (7 / 13 / 11 / 13
/ 17 / 8), city_lost -30 = 6. Against ppo20: defeats 97 -> 69, foundings 22 -> 40, Settlers 145 -> 173, sent 63 -> 135. A second
city was seen in every environment, the new worlds 613-616 included (14 / 8 / 3 / 12 sightings). The garrison penalty fell
through the run and the last 50 iterations had the fewest defeats.

Scored, all with MOM_STUCK_LIMIT=1200 (the reward column now includes the chain term; the sampled and save rows were scored
before the "settlers" weight went to 0, the greedy rows after):
- From turn_088 (1,500 decisions): game 0 produced a Settlers, walked it and founded the second city by turn 105 (chain 8.8, city
  3, site 2; 11 buildings); game 1 stayed at one city, 11 buildings, turn 103.
- From turn_080 (2,000 decisions): game 0 reached turn 90 with 9 buildings; game 1 produced FIVE Settlers (turns 97, 100, 104,
  112, 117: the city repeats the product), the settle macro ordered each to (36,18) at distance 5, and each was gone the next
  turn: one through a combat at turn 102 (screen 204), the other four with no combat screen. Population 10 -> 8, no founding.
  Cause unverified (the scoring run keeps no autosaves): a lair on the path, or a gold or food disband.
- New worlds sampled (3,000 decisions): 600 defeated at turn 106 (Settlers from turn 45, 4 buildings); 601 cut at turn 37 by the
  stuck limit (garrison -17.6; a site was visible for 9 decisions; 48 squares explored); 602 cut at turn 21; 603 ran to turn 148
  with 10 buildings (garrison -8.4, Settlers in hand, no site).
- New worlds greedy: no defeat in four games (ppo20 greedy: one defeat, one capital lost) but idle: turns 15 / 22 / 84 / 30 before
  the stuck limit, 3 buildings each, garrison -19.7 / -18.7 / -2.9 / -24.6, a Settlers in hand in all four, two settle presses in
  603 (site visible for 10 decisions).

Verdict: the term at 1/75 is felt in training (defeats -29%, foundings +80%, the penalty shrinking through the run) and the eight
scored new-world games lost one capital where ppo20's lost two, but in new worlds the penalty is paid, not avoided: the units
stay out of the capital while the model idles, and greedy play now stalls at turn 15-30. The save-start games are unchanged in
kind (turn 88 founds, turn 80 does not). `ppo22-chain`: the same six games with `--gamma-turn 0.99 --lam-turn 0.9` and the
settler chain potential, "settlers" weight 0 (it was still 2.0 when ppo21 trained; set to 0 at 00:09), launched 00:11, expected
60-110 min (done between 01:15 and 02:05).

### 2026-12-15 (01:10): ppo22 scored (settler chain potential + per-turn discount)

**ppo22-chain result (launched 00:11, done 01:01, 50 min).** 300 iterations, 460,800 decisions, the same six games as ppo20/21
(turn_080, turn_088, worlds 613-616), `--gamma-turn 0.99 --lam-turn 0.9`, "settlers" and "sent" weights 0, chain on. Paid: chain
101 (positive in 103 iterations, 134.5; negative in 31, -33.2), city 39 = 13 founded (1 / 4 / 5 / 0 / 1 / 2 per 50 iterations;
ppo21 40, ppo20 22), site 22, building 270 (ppo21 358), pop 363 (485), garrison -546 (-546), defeat -960 = 48 games (ppo21 69,
ppo20 97; 9 / 5 / 7 / 4 / 10 / 13 per 50), city_lost 0, explore 39. Episodes 253; mean unstick per episode 50 (ppo21 38, ppo20
28) and mean episode turn 57 (64, 79): the games got slower. Second cities seen: turn_088 33 sightings (3 cities twice), turn_080
4, world 615 4, worlds 613 / 614 / 616 none. Note: ppo21 trained on the code before the chain (settlers 2.0, no chain); the chain
appears in ppo21's scoring rows only because the scorer ran the new code.

Scored (MOM_STUCK_LIMIT=1200):
- From turn_088 (1,500 decisions): no Settlers in either game, turns 97 and 95 (unstick 94 / 103), 11 and 10 buildings. ppo20
  and ppo21 both founded the second city from this save.
- From turn_080 (2,000 decisions): no Settlers, turns 85 (cut by the stuck limit at 1,678) and 91, 8 and 9 buildings.
- New worlds sampled (3,000 decisions): no Settlers in any game; 601 defeated at turn 24 (the raider world); 600 to turn 126 with 7
  buildings; 603 to turn 124 with 4; 602 stuck at turn 29 (unstick 202).
- New worlds greedy: all four ran the full 3,000 decisions, no capital lost (ppo21 greedy stalled at turn 15-30; ppo20 greedy lost
  two); turns 76 / 125 / 121 / 99, buildings 6 / 8 / 5 / 7, a Settlers in hand in 600 (idle 1,632 decisions, garrison -21.7) and
  601; and **world 603 founded a second city at turn 97, the first new-world founding in any scored game**: Settlers ordered at
  89 by the production macro, produced by 93, the settle macro walked at 96 to (29,25) one square away with a site score of 21
  (27 squares explored), Build at 97. Chain paid 2.0 + 2.9 and city 3.0; the site bonus paid 0 (floor 150).

Verdict. The two changes were run together, so the training numbers (defeats 97 -> 69 -> 48 across ppo20/21/22) cannot be split
between them. The chain as the only Settlers incentive: harmful for sampled play and the save starts (no Settlers anywhere; the
+2 per Settlers produced was the pay that got them ordered in ppo19-21), while greedy play gained (no losses, 5-8 buildings, one
founding). The founding was on a poor square because the chain's found stage and the city pay (4 + 3) are the same on any square
and the site bonus (0 at score 150 and below) does not weigh against them: Boss's doctrine is population first. The per-turn
discount: pending, confounded; a run with the discount alone (settlers 2.0 back, chain off) would settle it. Next: the +2 per
Settlers back beside the chain, the found stage scaled by the site score (or Build masked below a floor), then the discount alone.

### 2026-12-15 (07:15): ppo23 (Boss: "go ahead"): the +2 per Settlers back, the found stage by the site score

Two changes in mom_field_env.py: `GOAL_W["settlers"]` 2.0 again (0 in ppo22 produced no Settlers in any scored game), and the
chain's found stage is `CHAIN_W["found"] x score/300` per founding (`best["found_phi"]`, accumulated where the site bonus is paid;
a founding without a macro score counts half) instead of 4 per city. Unit test (Settlers appears, walks 3 squares, founds, idles
a turn): score 21 pays settlers 2.0, chain +1.94 at the Settlers, -3.72 at the founding (alive and walk end, found 0.28 begins),
city 3.0, site 0; score 297 pays the same up to the founding, then chain -0.08, city 3.0, site 1.96. A poor founding is worth
5.2, a great one 8.7; holding the Settlers costs 0.04 a turn. `ppo23-site`: ppo22's setup otherwise (per-turn discount 0.99 /
0.9, the same six games), launched 07:13, expected 50-110 min.

**ppo23-site result (launched 07:13, done 08:02, 49 min).** 300 iterations, 460,800 decisions. Paid: settlers 106 = 53 produced
(ppo21 173), chain 108, city 36 = 12 founded (ppo22 13, ppo21 40), site 22, building 194 (270, 358), pop 238 (363, 485), garrison
-549, defeat -440 = 22 games (48, 69, 97), city_lost -5. Episodes 228, mean episode turn 45 (57, 64, 79), mean unstick 64 (50, 38,
28): each run with the per-turn discount is slower than the one before. Second cities seen only from turn_088 (33 sightings), in
no new world.

Scored (MOM_STUCK_LIMIT=1200):
- From turn_088 (1,500 decisions): game 1 ordered Settlers at turn 90, walked at 92 and founded (36,18), score 297, at turn 97,
  the earliest of any run (ppo20 103, ppo21 105, Boss 104; chain 6.2, site 2.0, settlers 4.0), then ordered a second Settlers at
  98 and walked it at 100 toward (26,15), score 198. Game 0 ordered none (10 buildings, turn 102).
- From turn_080 (2,000 decisions): no Settlers; turns 84 (unstick 134) and 103, 8 and 10 buildings.
- New worlds sampled (3,000 decisions): no capital lost, no Settlers, 3 / 4 / 3 / 6 buildings, turns 24 / 71 / 31 / 71, and HALF of
  all decisions on screen 12, the Spellbook (ppo21 sampled 7%, ppo22 9%, ppo20 13%): world 600 spent 1,966 of 3,000 decisions
  flipping its pages (fields hk66 / hk70, the same two the ppo19 world-603 loop pressed).
- New worlds greedy: fast Done-pressing (turns 103 / 140 / 91 / 133, unstick 0), 3 / 3 / 1 / 3 buildings, 0-1 production macro
  per game, no Settlers; world 602 shows no own city at turn 91 (capital lost or a junk read; no defeat flag). ppo22 greedy had
  5-8 buildings and the one founding.

| run (new worlds, sampled) | Settlers ordered | lost | buildings | Spellbook share |
|---|---|---|---|---|
| ppo21 (per-decision discount) | 3 of 4 | 1 | 4 2 4 10 | 7% |
| ppo22 (per-turn discount, chain only) | 0 of 4 | 1 | 7 2 3 4 | 9% |
| ppo23 (per-turn discount, chain + settlers 2 + found x score) | 0 of 4 | 0 | 3 4 3 6 | 50% |

Verdicts. The found stage by site score: untestable in new worlds (no founding), and on the turn-88 save the one founding took
the 297 square at the earliest turn yet; pending. The +2 per Settlers back: did not restore ppo21's new-world ordering (0 of 4 in
both modes) while the discount stayed per turn; it worked on the save. The per-turn discount, two runs in: no Settlers in new
worlds in either, episodes slower each run, and now the Spellbook loop. The reading is mechanical: with no discount inside a
turn and a step cost of 0.001, a decision that does not advance the turn costs nothing, so dawdling (page flips, noops) is free
and the Done press that ends the turn brings the discounted future one turn closer for no gain the critic can see. Under the
per-decision discount every wasted decision delayed all future reward. Verdict: harmful at 0.99 / 0.9 with no in-turn component.
The falling defeat counts (97 -> 69 -> 48 -> 22) are confounded by pace: fewer turns per episode means fewer raids. Next (ppo24):
the per-decision discount back (gamma 0.998, lambda 0.97) with the chain, the +2 per Settlers and the found stage by site score
kept, so the chain is scored on its own against ppo21.

### 2026-12-15 (15:00): ppo24 (Boss: "go ahead"): the per-decision discount back, the chain kept

`ppo24-chain-dec`: ppo23's reward (chain, +2 per Settlers, found stage by site score, settlers/sent milestones) with the trainer's
discount per decision again (`--gamma 0.998 --lam 0.97`, ppo17-21's horizon), no `--gamma-turn`. The chain's own GAMMA_TURN 0.99
(idle Settlers cost per turn) stays inside the reward. Same six games, 300 iterations, launched 14:58, expected 50 min. This is the
chain scored against ppo21 with one change between them.

**ppo24-chain-dec result (launched 14:58, done 15:53, 54 min).** 300 iterations, 460,800 decisions. Paid: settlers 328 = 164
produced (ppo21 173), chain 186, city 69 = 23 founded (ppo21 40), site 37, building 510 (358), pop 558 (485), garrison -190
(-546), defeat -1,580 = 79 games (69), city_lost -10. Episodes 232, mean episode turn 67 (64), mean unstick 44 (38): the pace is
back. Second cities seen in turn_088 (60 sightings), turn_080 (4), worlds 613 (6) and 614 (2).

Scored (MOM_STUCK_LIMIT=1200):
- From turn_088 (1,500 decisions): BOTH games founded (36,18), score 297, at turns 98 and 97 (chain 6.7 / 3.7, site 2.0). Game 0
  lost the new city at turn 100 with no combat shown (taken empty in the AI phase), ordered another Settlers at 106 and walked it
  back toward the same square at 109. The square is contested around turns 97-103: ppo21's turn_080 Settlers vanished there at
  99-119; Boss founded it at 104 and kept it.
- From turn_080 (2,000 decisions): game 0 ordered Settlers at 92, had two alive by 98, walked them (the slot toggling looped at
  99: "slots still 0/1" four times), no founding by turn 99; game 1 ended in a combat read at turn 91 (cities 0), 9 buildings.
- New worlds sampled (3,000 decisions): Settlers ordered in 4 of 4 games (ppo21 3 of 4, ppo22/23 0 of 4); no capital lost (602
  ended inside a combat at its capital at turn 124); turns 103 / 146 / 124 / 144; buildings 7 / 3 / 5 / 7; Spellbook share 0-9%;
  no site ever visible, no settle press.
- New worlds greedy: 600 defeated at turn 74 after 4 Settlers; 601 stuck at turn 95 (unstick 117) after 5 Settlers; 602 to turn
  128 with 7 Settlers (settlers 14.0), population 4, 3 buildings; 603 ordered Settlers at turn 0, produced by 26, walked at 29
  and founded (25,30) at turn 30 with a site score of 34 (chain -0.75 at the Build: the found stage paid little), then stalled
  on the Overland for 1,200 decisions with the units out (garrison -16.9). The second new-world founding of any scored game, and
  again on a poor square: the flat +3 city pay still made it worth founding.

| run (new worlds) | sampled: Settlers / lost / buildings | greedy: Settlers / lost / buildings / foundings |
|---|---|---|
| ppo21 (per-decision, no chain) | 3 of 4 / 1 / 4 2 4 10 | 4 of 4 then idle / 0 / 3 3 3 3 / 0 |
| ppo22 (per-turn, chain only) | 0 of 4 / 1 / 7 2 3 4 | 3 of 4 / 0 / 6 8 5 7 / 1 (score 21) |
| ppo23 (per-turn, chain + 2 + found x score) | 0 of 4 / 0 / 3 4 3 6 | 0 of 4 / 0 / 3 3 1 3 / 0 |
| ppo24 (per-decision, chain + 2 + found x score) | 4 of 4 / 0 / 7 3 5 7 | 4 of 4, 4-7 each / 1 / 2 3 3 3 / 1 (score 34) |

Verdicts. The chain with the per-decision discount, against ppo21 with one change between them: Settlers ordering kept (4 of 4
sampled), more buildings and a third of the garrison penalty in training, both turn-88 games founding at 97-98, no new-world
loss in sampled play. The cost is the stockpile: greedy play produces 4-7 Settlers per game and keeps the capital at 4
population, because the +2 per Settlers is paid on every repeat (the city repeats the product) while the chain's alive stage pays
once and no site is ever visible to spend them on. That is Boss's "pay the choice" trap (reward-design-notes), reached by the
pay on a count. The found stage by site score worked as built (chain -0.75 at a score-34 Build) but the flat +3 city pay
still made the founding worth it. Next (ppo25): pay the +2 only when no Settlers is alive (a stockpile earns nothing), scale the
+3 city pay by the site score like the found stage (or mask Build below 150), everything else as ppo24.
