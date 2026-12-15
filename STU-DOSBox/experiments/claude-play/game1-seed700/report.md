# Claude's own game: seed 700, turns 0 to 60 (2026-12-09)

Played by Claude through `lua-examples/mom_play.py` (a macro layer over the field-table Gym), one decision at a time,
with a screenshot read before every non-routine choice. Recording: `session.txt` + `fields.tsv` (dosbox-session v1,
teacher=claude, readable by `field_dataset.py --extra`), `decisions.tsv` (step, turn, screen, command, action, note),
`shots/` (129 screenshots, `_x3` copies are the ones I read), `session.raw.txt` (before the blind-click clean-up).

## Setup

| item | value |
|---|---|
| world | seed 700 via DeMoM, Medium land, Normal difficulty, Normal magic |
| me | Merlin, High Men, blue banner; capital Reading on a south coast with a river |
| opponents | 4 AI wizards (never met in 60 turns) |
| start | 2 units (Swordsmen, Spearmen), 75 gold, capital pop 4 building Housing |

## Outcome at turn 60

| city | founded | pop | gold | prod | building |
|---|---|---|---|---|---|
| Reading (capital) | turn 0 | 5 | 3 | 2 | Sawmill, 40 turns |
| Newcastle | turn 13 | 5 | 7 | 6 | Housing |
| Birmingham | turn 45 | 2 | 3 | 4 | Housing |

Gold 161 (+12 a turn), mana 96 banked, tax 1.5 a head, 3 units, 0 battles, 0 losses, research Summoning Circle.
Against the clone's baseline (1 city, passive) and the turtle (1 city, 0 settlers on Boss's map) this is the expanding style the RL agent has never shown.

## My play style, as I played it

1. **Expand first.** The capital built Settlers before anything else and I bought the tail with gold both times (56 gold at turn 8, 32 gold at turn 40). A city 7 turns earlier is worth more than the gold.
2. **One scout, one garrison.** The Swordsmen scouted a loop around the capital; the Spearmen stayed on Patrol. Every lair prompt ("Do you wish to enter?") was answered No: Giant Spiders, a chaos node with a Hydra, the northern lairs. A lone Swordsmen does not fight.
3. **Sites by what I could see.** Newcastle at a lake and the sea, four rows from the capital, after the game refused the tile three rows away. Birmingham on river grassland by the deer, over the mountain pass to the west.
4. **Growth buildings after the Settlers.** Granary in the capital, Housing in the new cities, Spearmen first in Newcastle as its own garrison, Sawmill when no site was left in reach.
5. **Economy late.** Tax to 1.5 a head at turn 45 (no rebels at these sizes, +4 gold a turn). Research staff to the top at turn 32 because nothing was worth casting. Research picks: Endurance, Giant Strength, Summoning Circle.
6. **Mistakes.** The turn-0 research book was dismissed blind. A chained press landed on the turn-35 research book and picked the first spell. The scout wasted turns 20 to 26 bumping into lairs in the north because I misread the map view, which scrolls when a unit nears the edge. The capital ended at 2 production (pop 5, mostly farmers); Newcastle is the better production city.

## What the macro layer learned about the bridge

These are facts about `mom-gym-env.lua` presses, not about the game, and they explain part of the clone's helplessness:

- **Presses are dropped about one time in three.** A Patrol press and a unit-window slot toggle both failed and then worked on retry. `mom_play.py` now retries named buttons until the observation changes, and verifies slot toggles by sampling the icon's background colour from a screenshot (a toggle leaves no trace in the observation).
- **Map clicks never moved a unit.** Left pressing a destination cell with the stack selected did nothing, twice. Units move by keypad keys only. Right pressing a city cell opens the city screen.
- **Opening a city screen cancels its garrison's Patrol** (the screen selects the stack). After every city visit the garrison needs Patrol again, or the turn cannot end. `cityprod` does the visit through the Cities list and restores the Patrol.
- **The Cities list is the view-independent road to a city.** Cell coordinates shift when the map scrolls; the list rows do not.
- **Field-less messages ("outpost grew into a hamlet") take a key, not a click.** The standing dismissal clicked at (280,65) 599 times at turn 18 before I noticed. Those lines are commented out of `session.txt` (kept in `session.raw.txt`).
- **The research book interrupts** whenever research completes (8 unnamed fields); the chain now aborts on any unexpected screen.
- **Game-state lag:** the tracker's screen name can stay at Outpost or Production after the screen is gone; the map field (0,20,239,199) is the reliable sign of the Overland.

## Cost

| item | count |
|---|---|
| real decisions (presses, keys, macros) | 272 |
| wall time | about 4 h 40 min including the macro layer, a restart at turn 0 and the bridge fixes |
| screenshots read | about 45 |

## What the game bought the model (measured the same morning)

`field_dataset.py --extra experiments/claude-play/game1-seed700` adds this game as a third teacher (turtle, Boss, Claude): 425 of 252,877 rows.
`bc_field_claude.pt` was trained on it and evaluated like for like against `bc_field_pay5.pt` (worlds 600 to 603, 1,500 decisions each).

| clone | mean turn | cities | what it did |
|---|---|---|---|
| pay5 (turtle + Boss) | 44.8 | 1 | Overland, City, Production screens only |
| claude (turtle + Boss + this game) | 0.0 | 1 | opened the Spellbook at turn 0, flipped a page 356 times |
| claude, with per-turn press caps | 0.0 | 1 | left the Spellbook, then right-pressed cell 6,5 (my capital's cell) 310 times |
| claude, caps on fields, top bar and cells | 2.2 | 1 | reached turn 2, then tapped the north-east move key 313 times with no unit presented |

So one game of this style did not move the clone toward expansion; it gave the imitator two new loops. My cell presses are
view-dependent (cell 6,5 means nothing on another world), the Spells press comes from Boss's game, and the retrain reshuffled
what the clone copies at turn 0. The environment gained three per-turn caps from this (20 presses of one field, 3 of one
top-bar button, 5 of one map cell) and the unstick count is now reported (it read 0 before).

## Next on the RL path

1. Done the same day: the dropped presses were a timing fault, not the hold. A press on the first tick after a screen change landed about half the time; two ticks later, always. The gym now settles the observation for 2 ticks (`DOSBOX_GYM_SETTLE`), verified 30/30.
2. More games of this style are cheap now (about 25 tool calls per 60 turns), but the clone needs cell presses expressed relative to the capital or the presented unit, not as screen cells, before they transfer across worlds.
3. The alternative is reward-driven PPO from pay5 with the caps, rather than more imitation.
