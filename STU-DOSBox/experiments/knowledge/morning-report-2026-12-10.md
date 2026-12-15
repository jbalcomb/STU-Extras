# Morning report for Boss, 2026-12-10

Written for: Boss, after "figure something out and do something useful, so I can wake up happy."

## What I did
Read the rules, then ran the deductive loop you asked for: change one decision in the autopilot, play 8 worlds to turn
100 in two minutes, read the per-turn tables, connect the movement to the goal, change the next thing. Seven rounds.
Goal ladder: the AI wizards' pace on the same maps, second city by turn 25, third by 50, fourth by 100.

## What the game turned out to be about (sources in experiments/knowledge/mom-rules.md)
1. **Production** (ReMoM CITYCALC.c): workers 2 PP, farmers 1/2 PP, times 100 + terrain + 25 Sawmill + 25 Forester's
   + 50 Miner's + 50 Mechanician's percent. The Sawmill alone is +1 PP a turn at a 4k capital. Not the lever.
2. **Food is the lever.** The game keeps only the farmers needed to feed citizens; every unit eats 1 food, which is half a
   farmer, which is about one production point at a small city. Your standing rule in the autopilot ("never end a turn
   with food < 0, add farmers") was being applied and the game never lowers a farmer count, so capitals ran 3-4 farmers
   of 4 citizens for 100 turns and produced 2-3.
3. **A Settlers costs a townsperson** (manual p67) and growth at 4k is one citizen per 14-20 turns (strategy guide p211
   formula), so Settlers back to back hold the capital at 3-4k forever. One Settlers then build (round 2 D) gives
   production 11 and 300 gold by turn 100 but only two cities.
4. **The AI's handicap** (strategy guide p412): on Normal the computer players get 150% growth and 150% production, gold,
   food and mana. The ladder above is a 1.5x-economy pace. Easy is the same-rules comparison.
5. Confirmed from the guide: "use magic spirits for early exploration" (p191), buying from scratch costs x4, after a
   turn of production much less (p215), Granary 40 PP +2 food +20 growth, Forester's Guild needs the Sawmill (+2 food,
   +25%).

## What I built tonight (all in og-autopilot.lua, tagged CLAUDE 2026-12-09)
- Capital economy columns in turns.tsv (production, accumulated PP, gold, upkeep, food, farmers, pop, item, Sawmill flag).
- `OG_STYLE_SETTLERS_MIN_POP=N`: no Settlers from a city below N thousand.
- `OG_STYLE_FARMER_TRIM=1`: give a farmer back to the workers whenever food allows (the game clamps at its minimum, an
  overshoot is clicked back). Verified: after the Granary, farmers 3 -> 2 and production 5 -> 7 at 4k, 9-11 at 5k.
- The recorder logs the spell being cast (your 2026-12-08 saves show Sprites at turn 80, Guardian Spirit at 304).
- `og-round-summary.py`: one table per round.

## The rounds (8 worlds, seeds 900-907, Merlin, High Men, Normal, 4 opponents; median turn, games reaching in brackets)
| round | recipe | 2nd city | 3rd | 4th | cities at 100 | capital PP at 25/50/100 |
|---|---|---|---|---|---|---|
| 1-2 A | Settlers first, forever | 20 (7) | 45 (3) | 66 (2) | 2.25 | 2 / 2.5 / 3 |
| 1-2 B | Sawmill first, then Settlers forever | 37 (5) | 83 (2) | - | 1.5 | 6 / 3 / 3 |
| 2 D | one Settlers, then build (cap 2 cities) | 20 (7) | - | - | 1.6 | 2 / 4 / 11 |
| 3 F-H | Sawmill, Granary, Settlers only at 5-7k | 43-68 | 65-89 | 76-91 | 1.75-2.1 | 6 / 4-9 / 3-8 |
| 5 R | **Granary, then Settlers from 4k, trim, no mercs** | **26 (7)** | **48.5 (4)** | **50.5 (2)** | **2.62** | 5.5 / 5.5 / 4 |
| 6 R on Easy | same, AI at 100% | 26 (7) | 43 (4) | 70 (3) | 2.5 | 5 / 4 / 5 |
| AI wizards, Easy | their own play | 27 | 64 | 88 | | 100% economy |
| AI wizards, Normal | their own play | 21 | 48 | 64 | | 150% economy |

R matches the AI's median pace under the same rules and keeps up with their median turns on Normal, but reaches the
third city in half the games where they reach it in 7 of 8. Round 7 (lean, gold-aware build lists): the tail of the
build list does not move the ladder (Rlean = R: 26 / 40 / 50.5, 2.38 cities); a Marketplace before the Settlers banks
195 gold by turn 100 but costs 12 turns on the second city (38.5). R stands.

## What I did not do
- No Settlers routing, site choice or scouting changes: the autopilot still walks settlers its old way. Your doctrine
  (Surveyor max pop, production, hug the frontier) and Magic Spirit scouting are the next rounds.
- Buying never fired: the autopilot's buy needs the Buy button, which needs the full price in gold.
- Nothing committed. The developp DOSBox binary was rebuilt earlier for the speed work (dynamic core, 20 ms tick).

## Your questions from last night, answered by data
- "Sawmill before Settlers": the Sawmill's gain is small at 4k; what your rule actually buys is a capital that grows
  instead of bleeding townspeople into Settlers. Granary first, then expand from 4k, is the version of it that also
  keeps the ladder.
- "Use both units": each unit costs the capital about one production point until a Granary exists. Both scouting is
  fine; both sitting in the city is pure cost.
- "Second city by turn 42": the tuned autopilot does 26 median; the AI at Easy does 27.
