# Numbers, turns and goals from Boss's game (20261208-114622)

Source: 83 saves every 4 turns (turns 4 to 332) dumped with the DeMoM engine, report-turns.tsv (per turn) and report-events.tsv from og-session-report.py. Everything under **Facts** is read from those; **Inference** is mine.

## Facts

### Start (first dumpable save, turn 4; the turn-0 save hangs the engine)

Capital Banbury at (31,17), 4k people, 3 farmers, building Granary. 2 units: Spearmen, Swordsmen. Gold 159, mana 12, tax 2.

### The capital's buildings, in the order they appeared (turn = first save that shows it; the save before is 4 turns earlier)

| turn | building | capital pop | production | gold | tax |
|---|---|---|---|---|---|
| 8 | Granary | 4k | 6 | 163 | 2 |
| 36 | Sawmill | 6k | 14 | 81 | 1 |
| 44 | Marketplace | 6k | 14 | 71 | 1 |
| 52 | Farmers Market | 7k | 14 | 31 | 1 |
| 64 | Foresters Guild | 8k | 20 | 19 | 3 |
| 68 | Armory | 9k | 24 | 32 | 3 |
| 72 | Stable | 9k | 24 | 46 | 3 |
| 92 | Miners Guild | 11k | 35 | 77 | 3 |
| 96 | Library | 11k | 40 | 83 | 3 |
| 96 | Shrine | 11k | 40 | 83 | 3 |
| 112 | Fighters Guild | 11k | 27 | 51 | 3 |
| 148 | Temple | 13k | 35 | 117 | 4 |
| 160 | Animists Guild | 14k | 35 | 255 | 4 |
| 184 | Armorers Guild | 13k | 35 | 505 | 4 |
| 188 | Sages Guild | 13k | 35 | 592 | 4 |
| 196 | Alchemists Guild | 14k | 32 | 746 | 4 |
| 208 | University | 14k | 32 | 1006 | 4 |
| 224 | Mechanicians Guild | 15k | 45 | 1552 | 4 |
| 228 | Bank | 16k | 45 | 1742 | 4 |
| 240 | Parthenon | 16k | 51 | 2587 | 4 |
| 248 | War College | 17k | 57 | 3365 | 4 |
| 256 | Oracle | 17k | 57 | 4095 | 4 |
| 272 | Cathedral | 17k | 57 | 5458 | 4 |
| 292 | Wizards Guild | 17k | 57 | 7634 | 4 |

### Capital population milestones

| pop | first save at turn | farmers then |
|---|---|---|
| 4k | 4 | 3 |
| 5k | 16 | 4 |
| 6k | 32 | 4 |
| 7k | 48 | 4 |
| 8k | 60 | 3 |
| 9k | 68 | 3 |
| 10k | 80 | 4 |
| 11k | 92 | 4 |
| 10k | 100 | 5 |
| 11k | 112 | 5 |
| 12k | 124 | 6 |
| 13k | 140 | 11 |
| 14k | 152 | 8 |
| 12k | 172 | 8 |
| 13k | 180 | 8 |
| 14k | 196 | 9 |
| 15k | 212 | 9 |
| 16k | 228 | 9 |
| 17k | 244 | 10 |

### Cities gained (founded by Settlers, or captured)

| turn (first save) | city | how | at | first production | capital pop then | units then |
|---|---|---|---|---|---|---|
| 104 | Bremen | founded | (36,18) | Housing | 10k | 9 |
| 108 | Eastway | captured, 4k, 3 buildings | (21,14) | Sawmill | 10k | 5 |
| 112 | Oxford | founded | (40,20) | Housing | 11k | 4 |
| 176 | Newcastle | founded | (25,14) | Housing | 12k | 19 |
| 176 | Coventry | founded | (29,21) | Housing | 12k | 19 |
| 184 | Birmingham | founded | (38,25) | Housing | 13k | 19 |
| 228 | Myrean | founded | (23,10) | Housing | 16k | 21 |

### Each colony's first buildings

- **Eastway**: Armory@108, Smithy@108, Builders Hall@108, Sawmill@124, Foresters Guild@144, Granary@148, Marketplace@152, Farmers Market@160
- **Bremen**: Sawmill@148, Builders Hall@156, Granary@164, Foresters Guild@188, Smithy@196, Marketplace@204, Farmers Market@216, Shrine@224
- **Oxford**: Sawmill@152, Builders Hall@160, Granary@164, Foresters Guild@188, Smithy@196, Marketplace@204, Farmers Market@212, Shipwrights Guild@224
- **Newcastle**: Sawmill@212, Foresters Guild@248, Builders Hall@256, Granary@264, Smithy@268, Marketplace@272, Farmers Market@280, Miners Guild@300
- **Coventry**: Sawmill@248, Builders Hall@264, Granary@276, Foresters Guild@312, Smithy@316, Marketplace@324, Farmers Market@332
- **Birmingham**: Sawmill@260, Builders Hall@272, Granary@284, Foresters Guild@320, Smithy@324
- **Myrean**: nothing yet

### The AI wizards

the AI wizard Ariel (Peaceful Theurgist), the AI wizard Raven (Aggressive Expansionist), the AI wizard Freya (Aggressive Militarist), the AI wizard Oberic (Peaceful Theurgist).

### Army and heroes

| turn | units | by type | heroes |
|---|---|---|---|
| 20 | 2 | 1 Spearmen, 1 Swordsmen | - |
| 40 | 3 | 1 Spearmen, 1 Swordsmen, 1 OrcWarrior | Bahgtru |
| 60 | 3 | 1 Spearmen, 1 Swordsmen, 1 OrcWarrior | Bahgtru |
| 80 | 6 | 2 Cavalry, 1 Spearmen, 1 Swordsmen, 1 OrcWarrior, 1 Sprites | Bahgtru |
| 100 | 8 | 2 Sprites, 2 Settlers, 1 Spearmen, 1 Swordsmen, 1 OrcWarrior, 1 Dwarf | Bahgtru, Brax |
| 120 | 7 | 3 Pikemen, 1 Spearmen, 1 Swordsmen, 1 OrcWarrior, 1 Dwarf | Bahgtru, Brax |
| 140 | 12 | 8 Pikemen, 1 Spearmen, 1 Swordsmen, 1 OrcWarrior, 1 Dwarf | Bahgtru, Brax |
| 160 | 13 | 8 Pikemen, 1 Spearmen, 1 Swordsmen, 1 OrcWarrior, 1 Dwarf, 1 Engineers | Bahgtru, Brax |
| 180 | 20 | 8 Pikemen, 5 Engineers, 2 Slingers, 1 Spearmen, 1 Swordsmen, 1 OrcWarrior, 1 Dwarf, 1 Settlers | Bahgtru, Brax |
| 200 | 19 | 8 Pikemen, 5 Engineers, 2 Slingers, 1 Spearmen, 1 Swordsmen, 1 OrcWarrior, 1 Dwarf | Bahgtru, Brax |
| 220 | 21 | 8 Pikemen, 5 Engineers, 2 Slingers, 1 Spearmen, 1 Swordsmen, 1 OrcWarrior, 1 Dwarf, 1 Sage, 1 Settlers | Bahgtru, Brax, Zaldron |
| 240 | 23 | 8 Pikemen, 5 Engineers, 2 Slingers, 2 Trireme, 1 Spearmen, 1 Swordsmen, 1 OrcWarrior, 1 Dwarf, 1 Sage, 1 MagicSpirit | Bahgtru, Brax, Zaldron |
| 260 | 27 | 8 Pikemen, 6 Slingers, 5 Engineers, 2 Trireme, 1 Spearmen, 1 Swordsmen, 1 OrcWarrior, 1 Dwarf, 1 Sage, 1 MagicSpirit | Bahgtru, Brax, Zaldron |
| 280 | 30 | 10 Slingers, 8 Pikemen, 5 Engineers, 2 Trireme, 1 OrcWarrior, 1 Dwarf, 1 Sage, 1 MagicSpirit, 1 Dervish | Bahgtru, Brax, Zaldron, B'Shan |
| 300 | 42 | 14 Slingers, 8 Pikemen, 5 Engineers, 5 Cavalry, 3 Magicians, 2 Trireme, 1 OrcWarrior, 1 Dwarf, 1 Sage, 1 Dervish, 1 MagicSpirit | Bahgtru, Brax, Zaldron, B'Shan |
| 320 | 54 | 18 Slingers, 8 Pikemen, 8 Magicians, 7 Cavalry, 5 Engineers, 2 Trireme, 1 OrcWarrior, 1 Dwarf, 1 Sage, 1 Dervish, 1 MagicSpirit, 1 GuardianSpirit | Bahgtru, Brax, Zaldron, B'Shan |
| 332 | 56 | 21 Slingers, 8 Pikemen, 8 Magicians, 7 Cavalry, 5 Engineers, 2 Trireme, 1 OrcWarrior, 1 Dwarf, 1 Sage, 1 Dervish, 1 MagicSpirit | Bahgtru, Brax, Zaldron, B'Shan |

### Research, casting, staves

| turn | spells known | researching | casting | mana/research/skill staves | skill (raw) | mana |
|---|---|---|---|---|---|---|
| 4 | 10 | Star Fires | - | 33/34/33 | 393 | 12 |
| 12 | 11 | Endurance | - | 33/34/33 | 417 | 36 |
| 24 | 12 | Resist Elements | - | 33/34/33 | 453 | 72 |
| 32 | 13 | Wall of Stone | - | 33/34/33 | 477 | 146 |
| 44 | 15 | Healing | - | 33/34/33 | 513 | 172 |
| 64 | 16 | Web | - | 34/34/32 | 573 | 232 |
| 80 | 16 | Web | Sprites | 34/34/32 | 621 | 177 |
| 84 | 17 | Dispel Magic | - | 62/18/20 | 632 | 40 |
| 108 | 17 | Dispel Magic | - | 30/20/50 | 688 | 167 |
| 112 | 18 | True Light | - | 30/20/50 | 712 | 179 |
| 148 | 19 | Plane Shift | - | 30/20/50 | 929 | 288 |
| 196 | 20 | Natures eye | - | 30/20/50 | 1267 | 481 |
| 216 | 21 | Giant Spiders | - | 30/20/50 | 1466 | 490 |
| 228 | 22 | Planar Seal | - | 30/20/50 | 1618 | 560 |
| 240 | 23 | Unicorns | - | 30/20/50 | 1789 | 603 |
| 252 | 24 | Raise Dead | - | 30/20/50 | 2005 | 749 |
| 264 | 26 | Raise Dead | - | 0/0/100 | 2275 | 862 |
| 268 | 27 | Prosperity | - | 0/0/100 | 2419 | 850 |
| 296 | 28 | Inspirations | - | 0/0/100 | 3558 | 766 |
| 304 | 28 | Inspirations | Guardian Spirit | 0/0/100 | 3871 | 752 |
| 312 | 29 | Inspirations | - | 0/0/100 | 4242 | 722 |
| 320 | 34 | Inspirations | - | 0/0/100 | 4752 | 617 |
| 328 | 35 | Transmute | - | 0/0/100 | 5318 | 538 |

### Economy every 20 turns

| turn | cities | pop k | buildings | production | gold income | upkeep | food surplus | tax | gold | mana | fame |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 20 | 1 | 5 | 4 | 3 | 4 | 3 | 8 | 2 | 175 | 60 | 0 |
| 40 | 1 | 6 | 5 | 14 | 3 | 5 | 5 | 1 | 61 | 170 | 0 |
| 60 | 1 | 8 | 6 | 17 | 15 | 8 | 8 | 3 | 4 | 220 | 0 |
| 80 | 1 | 10 | 8 | 20 | 18 | 14 | 9 | 3 | 45 | 177 | 0 |
| 100 | 1 | 10 | 11 | 30 | 19 | 19 | 7 | 3 | 70 | 47 | 0 |
| 120 | 4 | 18 | 15 | 49 | 35 | 26 | 18 | 3 | 55 | 203 | 1 |
| 140 | 4 | 25 | 16 | 35 | 56 | 28 | 23 | 4 | 48 | 263 | 1 |
| 160 | 4 | 31 | 24 | 66 | 76 | 47 | 34 | 4 | 255 | 336 | 1 |
| 180 | 6 | 37 | 28 | 80 | 97 | 51 | 35 | 4 | 435 | 416 | 1 |
| 200 | 7 | 48 | 37 | 101 | 117 | 74 | 54 | 4 | 802 | 501 | 1 |
| 220 | 7 | 57 | 41 | 120 | 170 | 93 | 69 | 4 | 1370 | 512 | 1 |
| 240 | 8 | 68 | 47 | 116 | 220 | 114 | 94 | 4 | 2587 | 603 | 1 |
| 260 | 8 | 79 | 57 | 139 | 250 | 140 | 98 | 4 | 4423 | 863 | 1 |
| 280 | 8 | 90 | 65 | 163 | 292 | 163 | 117 | 4 | 6332 | 814 | 1 |
| 300 | 8 | 100 | 69 | 190 | 330 | 186 | 116 | 4 | 7101 | 724 | 1 |
| 320 | 8 | 110 | 76 | 207 | 388 | 209 | 112 | 4 | 8913 | 617 | 2 |
| 332 | 8 | 116 | 81 | 221 | 442 | 228 | 116 | 4 | 8479 | 513 | 2 |

### Spending, taxes, combats (per turn, from the session report)

- turn 34: tax 2 -> 1
- turn 35: gold spent 181 -> 81 on Overland
- turn 60: tax 1 -> 3
- turn 85: gold spent 171 -> 71 on Overland
- turn 103: h_cities 1 -> 2
- turn 107: h_cities 2 -> 3
- turn 107: fame 0 -> 1
- turn 109: h_cities 3 -> 4
- turn 136: tax 3 -> 4
- turn 175: h_cities 4 -> 5
- turn 176: h_cities 5 -> 6
- turn 182: h_cities 6 -> 7
- turn 208: gold spent 1036 -> 936 on Overland
- turn 210: mana spent 525 -> 465 on Overland
- turn 225: h_cities 7 -> 8
- turn 234: mana spent 596 -> 566 on Spellbook
- turn 263: gold spent 4749 -> 4649 on Overland
- turn 264: gold spent 4792 -> 4748 on Overland
- turn 292: gold spent 7801 -> 7743 on Overland
- turn 293: gold spent 7851 -> 6501 on Overland
- turn 298: mana spent 760 -> 730 on Spellbook
- turn 304: fame 1 -> 2
- turn 307: mana spent 890 -> 807 on Overland
- turn 310: mana spent 809 -> 726 on Combat
- turn 326: gold spent 9788 -> 9688 on EnemyCity
- turn 328: gold spent 9954 -> 8054 on Overland
- combats: turn 40 x1, turn 82 x1, turn 104 x1, turn 106 x1, turn 151 x1, turn 298 x1, turn 303 x1, turn 306 x1, turn 310 x2, turn 318 x1, turn 321 x1, turn 325 x1, turn 328 x1

### All dated events

See goals-events.tsv (646 rows): window, kind, city, detail, screens used in the window.

## Inference: what the player grew, in what order, and the goals that follow

**Phase 1, one city, turns 0 to 100.** The capital went from 4k to 10k people and from 1 to 11 buildings (production 6 to 30). 2 heroes were hired (turns 36, 88; each hire shows as 100 gold leaving the reserve). The army fought at turns 40, 82 and the lair count fell 98 to 93. No Settlers were built before turn 96.

**Phase 2, expansion in waves.** Cities were gained at turns 104, 108, 112, 176, 176, 184, 228 (6 founded by Settlers, 1 captured). Between waves the colonies built, after Housing as the first production, in the most common order Sawmill -> Builders Hall -> Granary -> Foresters Guild -> Smithy -> Marketplace -> Farmers Market -> Shipwrights Guild. Roads started at turn 172 (Engineers). Tax went 2 -> 1 -> 3 -> 4.

**Never lost:** 0 cities lost in 332 turns; the capital kept a garrison throughout (see report-turns.tsv cap_garrison).

### Goals (the numbers that rose, ranked by when the player grew them)

Each is a number the model can read from the game; the pace column is this game. A reward built from these pays for each rise, per city for city numbers, and pays nothing for the turn counter or for the size of a reserve.

| # | goal | measured as | this game's pace |
|---|---|---|---|
| 1 | capital population | city.population of the capital | 4k at 4, 10k at 100, 14k at 200 |
| 2 | buildings completed, capital first | count of completions (replaced ones still count) | 11 by 100, 15 by 200; order in the table above |
| 3 | production per turn | city.production_units summed | 30 at 100, 101 at 200 |
| 4 | heroes | player hero slots filled | 4 by turn 36, 88, 212, 264 |
| 5 | fights won, lairs cleared | combats with no unit lost; fame | fame 0 -> 2; lairs 98 -> 79 |
| 6 | cities, after the capital is developed | own city count | 1 until 100, 4 at 120, 7 at 200, 8 at 332 |
| 7 | colony population and buildings | per colony, as 1 and 2 | first buildings Sawmill -> Builders Hall -> Granary -> Foresters Guild |
| 8 | spells known | player spells_list == 2 count | 10 at 4, 17 at 100, 20 at 200, 35 at 332 |
| 9 | gold income minus upkeep stays >= 0, food surplus stays >= 0 | summed city.gold_units - building_maintenance; food - units | income-upkeep 0 at 100, 43 at 200; food 7, 54 |
| 10 | roads between cities | city.road_connections bits | from turn 172, 43 connections by the end |
| 11 | no city lost | own city count never falls | 0 lost |

Levers, not goals: tax rate, staves, gold and mana reserves (spent on heroes, buying and casting), farmers per city (set to keep food >= 0).
