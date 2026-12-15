# Master of Magic 1.31 rules, verified (started 2026-12-09)

Each fact names its source. Sources: the game's data files in ~/STU_DBWD/MoM131, the ReMoM structs (MOM_DAT.h), measured
game data from batches, and Boss. The fandom wiki (masterofmagic.fandom.com) answers automated fetches with HTTP 402; the
manual is not on disk.

## Buildings (BUILDDAT.LBX, 36 records of 52 bytes, s_BLDG_DATA in MOM_DAT.h:1560)
| id | building | cost (production) | needs |
|----|----------|-------------------|-------|
| 2 | Housing | 0 (special) | |
| 3 | Barracks | 30 | |
| 8 | Smithy | 40 | |
| 15 | Sawmill | 100 | terrain 101 (forest in the city's area) |
| 16 | Library | 60 | Builders Hall |
| 22 | Shrine | 100 | Builders Hall |
| 26 | Marketplace | 100 | Smithy |
| 29 | Granary | 40 | Builders Hall |
| 30 | Farmers Market | 100 | Granary + Marketplace |
| 31 | Foresters Guild | 200 | Sawmill |
| 32 | Builders Hall | 60 | |
| 34 | Miners Guild | 300 | terrain 200 (hills/mountains) + Builders Hall |
| 35 | City Walls | 150 | Builders Hall |
Full table: `python3` parse in the session log of 2026-12-09; upkeep column of that parse not yet trusted (offset unverified).

## Spells (SPELLDAT.LBX, 36-byte records, name at 0, casting cost at +0x1A)
Arcane: Magic Spirit 30, Dispel Magic 10, Summoning Circle 50. Order in the file: Nature, Sorcery, Chaos, Life, Death
(Death Wish 500, Demon Lord 1000), then Arcane. The spells_list index of Magic Spirit is to be pinned by reading a
save/recording while it is being cast (recorder now logs cast_spell).

## City record (s_CITY, MOM_DAT.h), what the game computed this turn
population @+0x14 (thousands), farmer_count @+0x15, construction @+0x1C (<100 building id, >=100 unit), bldg_cnt @+0x1E,
buildings[] @+0x1F (one byte per building id; Sawmill at +0x2E), production_units @+0x5D (production per turn),
Prod_Accu @+0x5E (points towards the item), gold_units @+0x60, building_maintenance @+0x61, mana @+0x62, research @+0x63,
food_units @+0x64. The autopilot logs the capital's values per turn since 2026-12-09 (p0_cap_* columns of turns.tsv).

## Wizard record (s_WIZARD, MOM_DAT.h:1453), human = _players[0] at WZD DGROUP 0x9ECA
casting_cost_remaining @+0x4E, casting_cost_original @+0x50, casting_spell_idx @+0x52, Skill_Left @+0x54,
Nominal_Skill @+0x56, mana_reserve @+0x25C, gold_reserve @+0x356, fame @+0x24.

## Boss's doctrine (not rules; his play, to be tested)
Sawmill before Settlers. Both starting units scout; Magic Spirits scout (cheap, no gold/food, cross water). Site: max pop
first, then production (hills/mountains in reach), cities hug the frontier, early exceptions for high-priority specials.
Staves on default until combat casting matters.

## Open
- The production formula (worker/farmer output, terrain and building percentages) is not in the translated ReMoM sources
  checked so far; measure it from the Sawmill round (production_units before/after the Sawmill completes).
- Settlers cost and pop cost: measure (Prod_Accu at completion; population drop).

## City production per turn (ReMoM checkout, MoM/src/CITYCALC.c ~1986-2090, translated from the disassembly)
workers = population - farmers - rebels. base = ((workers * 4 + farmers) + 1) / 2 (Dwarf, Klackon: 6 instead of 4), i.e. a
worker makes 2, a farmer 1/2, rounded. modifier = 100 + sum of Square_Production_Bonus over the usable city-area squares
(terrain) + 25 Sawmill + 25 Foresters Guild + 50 Miners Guild + 50 Mechanicians Guild + 100 Inspirations.
production = base * modifier / 100 (integer); Cursed Lands halves it. So the Sawmill is +25 points on the modifier: on an
early capital's base of 5-8 that is +1 to +2 a turn for a 100-production building; its other value is as the prerequisite
of the Foresters Guild (+25 more) and the Ship Wrights Guild. To be weighed against the measured round.

Terrain production bonus per usable city-area square (CITYCALC.c Square_Production_Bonus): mountain and Chaos node 5,
forest and Nature node 3 (6 under Gaia's Blessing), hills and desert 3, everything else 0; the city area is up to 25
squares, so a forested, hilly capital runs 115-140 before buildings.

## Spell index mapping, validated against casting costs in Boss's autosaves (2026-12-08 game)
casting_spell_idx -> SPELLDAT record: Nature 1-40, Sorcery 41-80, Chaos 81-120, Life 121-160, Death 161-200, Arcane 201+
(Magic Spirit = 201, cost 30). Boss's saves (every 4 turns) caught Sprites (idx 9, 100 mana) at turn 80 and Guardian
Spirit (idx 129, 80 mana) at turn 304; his 30-mana Magic Spirits finish between autosaves (skill 20-25 a turn), so only
the live recorder (cast_spell per tick, since 2026-12-09) will show them. Save layout: players at file offset 2536,
1224 bytes each (ReMoM src/Game_Save_Dump.c).

## From the manual (experiments/knowledge/docs/manual/text.md, pages 58-60, 67-68, 130) and the strategy guide (p202-215)
- Population row: the game itself keeps the MINIMUM farmers needed to feed the populace (one food per citizen, two food
  per farmer); the rest are workers. Extra farmers exist only to feed troops (one food per normal unit per turn).
  Troops without food start dying (manual p59/"upkeep"). So every unit costs half a farmer, i.e. about one production.
- Workers 2 production each (Dwarves, Klackons 3), farmers half; terrain, Sawmill, Forester's Guild, enchantments modify
  (matches CITYCALC.c). Housing and Trade Goods yields scale with workers.
- Food buildings make food "without requiring any farmers" (strategy guide p213): Granary 40/1 upkeep, +2 food, +20 people
  per turn growth; Farmer's Market (needs Granary + Marketplace) more food; Forester's Guild 200/2, needs Sawmill, +2 food
  and +25% production. Surplus food turns to gold at 2 food = 1 gold. Beyond the food the city's max population needs,
  extra farming yields half (diminishing returns).
- Growth rate rises with the gap between current population and the food-supported maximum (p60).
- Settlers cost a townsperson (p67). A site's terrain within 2 squares (5x5 minus corners) sets max population; the
  Surveyor (Info button) shows max pop and production/gold bonuses for any visible square (p39, p67).
- Buying (strategy guide p215): from scratch the gold premium is x4 (60 PP = 240 gold); after at least one turn of
  production it drops (x3 of the remaining, x2 once half is invested). Never buy from scratch.
- Sawmill 100/2 upkeep, needs forest in the city area, +25% production, unlocks Forester's Guild and Shipyard (p130).

## What the Sawmill round actually measured (2026-12-09, autopilot basic style, 8 worlds, turns 0-60)
The autopilot follows Boss's standing rule "never end a turn with total food < 0 while a city can add a farmer"
(og-autopilot.lua food_task). With 2-4 units eating, the pop-4 capital runs 3-4 farmers out of 4 citizens: 0-1 workers,
production 2-3 (farmers only, x modifier). Sawmill first lifted production from 2 to 3 for the rest of the game and put
the second city at median turn 37 vs 20 for Settlers first; both are starved. The lever is food, not the Sawmill: a
Granary (+2 food) frees a farmer, each unit costs half a farmer.

## Round 2 (2026-12-09 night, autopilot basic style, same 8 worlds, turns 0-100; experiments/runs/round2/summary.tsv)
| variant | build order | 2nd city median (n/8) | 3rd | 4th | capital production t25/50/100 | pop t100 | gold t100 |
|---|---|---|---|---|---|---|---|
| A | Settlers first, keep expanding | 20 (7) | 45 (3) | 66 (2) | 2 / 2.5 / 3 | 4-5k | 146 |
| B | Sawmill, then Settlers forever | 37 (5) | 83 (2) | - | 6 / 3 / 3 | 3-5k | 17 |
| C | Sawmill, Granary, then Settlers | 43 (6) | 65 (3) | 76 (2) | 6 / 4 / 3 | 3-5k | 79 |
| D | Settlers first, then STOP at 2 cities and build | 20 (7) | - | - | 2 / 4 / 11 (7-18) | 7-10k | 329 (278-1152) |
| E | autopilot default (Units first) | 47 (7) | 96 (1) | - | 3 / 3 / 3 | 6-8k, 8-13 units | 98 |
Reading: a Settlers costs a townsperson, and a pop-4 capital that builds Settlers back to back never grows (pop 3-4 for
100 turns, 0-1 workers after the food rule, production 2-3). The capital that stops after one Settlers (D) grows to
8-10k and makes 7-18 production by turn 100, with 300-1100 gold banked and nothing to spend it on. Neither is the AI
wizards' pace (2nd city at 12-28, 2.5-5.6 cities by turn 100). Hypothesis for round 3: grow first, expand from strength:
Sawmill/Granary first, Settlers only once the capital is 6k+ (or from a turn), and let new cities grow before they settle.

## Growth and scouting (strategy guide p191, p210-211, p237)
- City growth per turn (people): ((max_pop - pop + 1) / 2, rounded up) x 10, + 20 with a Granary, + 30 with a Farmer's
  Market, racial modifier (High Men 0, Barbarians +20, Dwarves/High Elves/Trolls/Dark Elves -20), Housing bonus. Rounded
  down to tens; 1,000 people = one citizen. A pop-4 city with max 12: 50/turn (one citizen per 20 turns), 70 with a
  Granary. A Settlers therefore costs 14-20 turns of growth at that size, which is why back-to-back Settlers stall a capital.
- Outposts start at 300 people and grow (or shrink) by chance each turn depending on land and race (p237).
- "Hint: use magic spirits for early exploration. They're cheap, they move two" (p191; index: Magic Spirits, exploration
  with). Boss's doctrine confirmed by the guide.

## Difficulty (strategy guide Table 28.1, p412): what the AI wizards get
| | Intro | Easy | Normal | Hard | Impossible |
|---|---|---|---|---|---|
| CP population / outpost growth | 100% | 100% | 150% | 200% | 300% |
| CP production, gold, food, mana | 50% | 100% | 150% | 200% | 250% |
| CP upkeep | 100% | 90% | 75% | 60% | 50% |
| CP spell research | 100% | 100% | 100% | 110% | 125% |
So the ladder taken from the AI wizards on Normal (2nd city by 25, 3rd by 50, 4th by 100) is the pace of a 1.5x economy.
A fair same-rules benchmark is the AI on Easy. Boss's turn-103 second city on Normal is against 1.5x opponents.

## Round 3 (2026-12-09 night, grow first then expand; Settlers gated on city size; experiments/runs/round3/summary.tsv)
| variant | order, gate | 2nd city median (n/8) | 3rd | 4th | capital prod t25/50/100 | pop t100 | gold t100 |
|---|---|---|---|---|---|---|---|
| G | Sawmill, Granary, Settlers at 5k+ | 43.5 (6) | 65 (3) | 76 (2) | 6 / 4 / 3 | 5k | 52 |
| F | same, 6k+ | 57 (7) | 76.5 (2) | 83 (1) | 6 / 8 / 5 | 6k | 216 |
| H | same, 7k+ | 68 (5) | 89 (1) | 91 (1) | 6 / 9 / 8 | 7k | 209 |
| J | Granary, Sawmill, Settlers at 6k+ | 54.5 (6) | 82 (4) | 87 (1) | 5 / 7 / 6 | 6k | 120 |
Against round 2's A (Settlers first, forever): 2nd 20 (7), 3rd 45 (3), 4th 66 (2). Reading: on the ladder the early
Settlers wins; the gate buys production and gold that the autopilot then never spends (200-675 gold banked, buying unused).
World 5 (seed 904) falls to raiders at turn 33 in every Sawmill-first variant (no units built); Settlers-first survived
it to turn 78. Food is the common limiter: 2 starting units + hired mercenaries each cost half a farmer.

## Why the capital's farmers never came back (2026-12-09 night, trim test)
The game's own minimum (City_Minimum_Farmers) covers the populace only: pop - wild game - 2 (Granary) - 3 (Farmer's
Market), divided by the food per farmer. Units eat 1 food each and are NOT in that minimum. The autopilot's food task adds
farmers to feed the units, and farmer_count is a stored number the game never lowers: after a Settlers (pop -1) or a Granary
(+2 food) the extra farmer stays. Measured on worlds 900/901: 3 farmers of 4 citizens feed 4 citizens + 2 units exactly
(surplus 0), so there was nothing to trim until the Granary; with the Granary and the new trim task (OG_STYLE_FARMER_TRIM=1,
KEEP=0) farmers drop 3 -> 2 at 4k and production rises 5 -> 6-7, and 9-11 at 5k. Rule of thumb at these sizes: one unit
costs about one production; a Granary (40 PP) buys one worker back and +20 growth.

## Round 4 (2026-12-09 night; no hiring; OG_STYLE_BUY_MIN=120 did nothing: the Buy button only appears when the gold
covers the price, and 120 gold never did for a Settlers from scratch (x4 = 240))
| variant | order, gate | 2nd city median (n/8) | 3rd | 4th | capital prod t25/50/100 | gold t100 |
|---|---|---|---|---|---|---|
| K | Settlers, Granary, Sawmill; Settlers at 4k+ | 19 (6; one at 99) | 45-72 (3) | 76 (1) | 2 / 3 / 3 (Sawmill never built) | 36 |
| L | same, 5k+ | 31.5 (6) | 57 (3) | 69 (1) | 5 / 3 / 3.5 | 60 |
| M | Settlers forever, buy 120 | 19 (7) | 45 (1) | 76 (1) | 2 / 2.5 / 2 | 29 |
| N | Settlers forever | 20 (7) | 59 (2) | 76 (1) | 2 / 2.5 / 3 | 164 |

## Round 5 (2026-12-09 night; farmer trim on, no hiring; experiments/runs/round5/summary.tsv)
| variant | order, gate | 2nd city median (n/8) | 3rd | 4th | cities t100 mean | capital prod t25/50/100 | gold t100 |
|---|---|---|---|---|---|---|---|
| P | Granary, Sawmill, Settlers at 5k+ | 36 (5) | 55 (1) | - | 1.62 | 9 / 6 / 7 | 0-7 (upkeep eats it) |
| Q | same, 4k+ | 36 (5) | 70.5 (2) | - | 1.62 | 9 / 5 / 7 | 1 |
| R | Granary, Settlers at 4k+, Sawmill | 26 (7) | 48.5 (4) | 50.5 (2) | 2.62 (two games at 5) | 5.5 / 5.5 / 4 | 18 |
| S | Settlers, Granary, Sawmill, 4k+ | 20 (7) | 60 (3) | 85 (1) | 2.00 | 4 / 3 / 5 | 57 |
Reading: the Granary first (40 PP, done by turn ~8) then Settlers from 4k is the best ladder so far: close to the AI
wizards' median pace on 2nd and 3rd city despite their 1.5x economy. The trim keeps production 5-7 instead of 2-3. P/Q
show the other trap: a 4-5k city cannot carry Sawmill + Smithy + Marketplace + Library upkeep, gold goes to 0.
Open: upkeep-aware build lists; Settlers routing (the autopilot's) and site choice are untouched by these rounds.

## Round 6 (2026-12-09 night): the R economy against the AI wizards at three difficulties (experiments/runs/round6)
R = Granary first, Settlers whenever the city is 4k+, farmer trim on, no mercenaries; 8 worlds, 100 turns.
| difficulty | R: 2nd / 3rd / 4th city median turn (games reaching) | the 4 AI wizards: 2nd / 3rd / 4th median (wizard-games reaching, of 32) | AI economy |
|---|---|---|---|
| Easy | 26 (7) / 43 (4) / 70 (3) | 27 (32) / 64 (22) / 88 (11) | 100% |
| Normal | 26 (7) / 48.5 (4) / 50.5 (2) | 21 (32) / 48 (28) / 64 (18) | 150% |
| Hard | 27 (7) / 36.5 (4) / 66 (2) | 19 (32) / 46 (30) / 60 (25) | 200% |
Reading: under the same rules (Easy) the tuned autopilot matches the AI's median pace and beats it on the 3rd and 4th
city; on Normal it keeps up on the median turn but reaches the 3rd city in half the games where the AI reaches it in 7 of 8.
The city cap (6 vs 8) never bound; a 5k gate (R5) trades the ladder for production again (2nd 34.5, prod 9/6/7).

## Round 7 (2026-12-09 night): R with lean, gold-aware lists (experiments/runs/round7)
| variant | order (Settlers from 4k, trim, no mercs, cap 8) | 2nd / 3rd / 4th | cities t100 | capital PP t25/50/100 | gold t100 |
|---|---|---|---|---|---|
| Rlean | Granary, Settlers, Sawmill, Marketplace, Housing | 26 (7) / 40 (3) / 50.5 (2) | 2.38 | 5.5 / 5.5 / 5 | 24.5 |
| Rmarket | Granary, Marketplace, Settlers, Sawmill, Housing | 38.5 (6) / 57 (3) / 65.5 (2) | 2.25 | 7 / 5 / 5 | 195 |
Reading: the tail of the build list hardly matters for the ladder (the capital rarely gets past the Sawmill); a Marketplace
before the Settlers buys 170 gold at the price of 12 turns on the second city. R stands as the recipe of the night.

## Site survey: what the Surveyor computes (ReMoM, read 2026-12-10)
Sources: MoM/src/CITYCALC.c:3927 Compute_Base_Values_For_Map_Square; MoM/src/Terrain.c:97 Square_Food_x2, :232 Square_Production_Bonus,
:392 Square_Gold_Bonus, :513 Square_Is_River, :574 Square_Gold_Income, :754 Square_Magic_Power; MoM/src/TerrType.h; MoM/src/Terrain.h:33 (ts_* flags).
- The city area is the 5x5 square minus its four corners (21 squares). Row 0 of the map is skipped (OGBUG `itr_wy <= 0`).
- Unexplored squares (the human's `_square_explored`, DGROUP far ptr 9CB0, one byte per square) contribute nothing. The AI's
  own settle code uses the human's map too (OGBUG).
- Food per square (x2 in the code): grassland 3, river / river mouth / lake / forested shore 4, nature node 5, sorcery node 4,
  hills 1, forest 1, shore 1 (ocean 0), mountain / desert / swamp / tundra / chaos node / volcano 0 (manual says 1/2 for swamp:
  OGBUG). Wild Game adds +2 to the x2 sum here (+0.5 food) where the real city gets +2 food (OGBUG: the Surveyor undervalues it).
  "Maximum Population" shown = sum(food x2) / 4, capped at 25. A square inside another city's area counts half.
- Production bonus per square (percent points): mountain and chaos node 5, forest and nature node 3 (6 with Gaia's Blessing),
  hills 3, desert 3 (the single plain desert tile 0xA5 gives 0: OGBUG).
- Gold bonus for the city square itself: river 20%, coast (any adjacent sailable square) 10%, river mouth 30%.
- Minerals (`_map_square_terrain_specials`, far ptr 9CB8, low nibble): 1 Iron (-5% unit cost), 2 Coal (-10%), 3 Silver (+2 gold),
  4 Gold (+3), 5 Gems (+5), 6 Mithril (+1 mana), 7 Adamantium (+2), 8 Quork (+3), 9 Crysx (+5); 0x40 Wild Game, 0x80 Nightshade.
  Dwarves double, Miners' Guild +50%; a shared square gives half.
- Terrain codes (world_map value % 762): ocean 0, shore 2-0xA1, grassland 0xA2/0xAC/0xAD/0xB4, forest 0xA3/0xB7/0xB8, mountain 0xA4,
  desert 0xA5/0xAE-0xB0, swamp 0xA6/0xB1/0xB2, tundra 0xA7/0xB5/0xB6, sorcery/nature/chaos node 0xA8/0xA9/0xAA, hills 0xAB,
  volcano 0xB3, river mouths 0xB9-0xC4, lakes 0xC5-0xC8, forested shore 0xC9-0xE8, rivers 0xE9-0x102, mountain range 0x103-0x112,
  hills range 0x113-0x123, desert range 0x124-0x1C3, shore2 0x1C4-0x1D3, 4-way rivers 0x1D4-0x1D8, shore3 0x1D9-0x258, ocean anim 0x259,
  tundra range 0x25A-0x2F9.
Autopilot: OG_STYLE_SITE=survey scores a candidate square with this arithmetic (H.survey in og-autopilot.lua) plus Boss's doctrine
weights (pop 10, prod 2, gold 0.2, specials 5, minus 2 per square from the nearest own city, minus 3 per unexplored square);
every founding is logged as "FOUND turn T (x,y) maxpop P prod +Q% gold +G% minerals{...} wild W unexplored U dist D score S".

## The overland spellbook (SBookScr.c, Spellbook.c; probe-menu + smoke test 2026-12-10)
- Top bar "Spells" button: field (47,4)-(87,15) hotkey 83. The Spellbook screen (tracker name "Spellbook", id 12) registers 12
  hidden row fields: left page rows (32,29+22i)-(153,46+22i), right page rows (164,29+22i)-(284,46+22i), i = 0..5; Esc (175,166)
  hk 27; page forward (275,14) hk 70 (only when page_count - 2 > left page); page back (29,14) hk 66 (only when left page > 1).
- Pages: `m_spellbook_pages` near pointer at DGROUP C8FA, 0x1E-byte records { title[16], int16 spell[6] @0x10, int8 count @0x1C };
  page count at C914; the open left page at C924 (g_spellbook_left_page; the two shown pages are left and left+1, left may be odd).
  Realm order Arcane, Chaos, Death, Life, Nature, Sorcery (category order when MAGIC.SET spell_book_ordering is on).
- Clicking a row sets the human's casting_spell_idx (s_WIZARD +0x52) and leaves the screen; no mana check at that point. Magic
  Spirit (spell 201, 30 mana) clicked at turn 1 with 3 mana completed at turn 10 (3 mana a turn on the default staff): the spirit
  appeared in the capital's stack. Mana income: 3/turn at Merlin's start (turns.tsv p0_mana 0,3,6,...).
- Magic Spirit = unit type 154; non-corporeal, 1 move, crosses water; it explored 248 squares by turn 60 against 107 for a
  one-move Spearmen explorer sent out until turn 30 (smoke test, seed 900).

## Round 8 (2026-12-10 morning): site choice and scouting on the R economy (experiments/runs/round8/summary.tsv)
Same 8 worlds (seeds 900-907), 100 turns. R = Granary first, Settlers at 4k+, farmer trim, no mercenaries (round 5's recipe;
the control reproduced round 5 exactly, so the autopilot changes are neutral with the knobs off).
| variant | 2nd / 3rd / 4th city median (games reaching) | cities t100 mean | explored squares t25/50/100 | founded sites: mean Surveyor max pop, prod bonus, unexplored squares | games lost |
|---|---|---|---|---|---|
| R control | 26 (7) / 48.5 (4) / 50.5 (2) | 2.62 | 30 / 55 / 78 | 8.9, +19%, 8.0 of 21 | 1 (seed 905, turn 74) |
| V: survey site score | 25 (7) / 47 (4) / 51 (2) | 2.50 | 36 / 55 / 78 | 8.0, +19%, 8.8 | 1 |
| X: one starting unit explores to turn 30 | 28 (7) / 43 (3) / 56 (2) | 2.25 | 73 / 81 / 88 | 9.6, +28%, 3.4 | 3 (904 t73, 905 t46) |
| VX: survey + explorer | 26 (7) / 35.5 (2) / 50.5 (2) | 2.50 | 73 / 80 / 88 | 10.4, +25%, 5.1 | 3 |
| VXS: survey + explorer + Magic Spirit | 25.5 (6) / 38 (3) / 66 (2) | 2.38 | 106 / 195 / 305 | 12.1, +25%, 3.7 | 1 (904 at turn 24: one defender left, a raider took the capital) |
Reading:
- The survey alone changes nothing: with 8-9 of 21 squares unexplored it is as blind as the nearest-square rule, and the target
  moves as the settler walks. Scouting is what makes the Surveyor's numbers mean something.
- With scouting the founded cities are better: Surveyor max pop 12.1 against 8.9 (+36%), production bonus +25% against +19%.
  That is growth after turn 100, not a faster ladder: the 2nd city comes at the same turn in every variant (the limiter is the
  Settlers' production, round 5), and the 3rd/4th do not come sooner.
- A starting unit sent exploring costs games: seeds 904 and 905 fell to single raider stacks while the capital held one unit
  (X and VX lost 3 of 8; R lost 1). Boss's "both units scout" needs a garrison answer the autopilot does not have (walls, a
  second unit built first, or units recalled when a stack is seen). The Magic Spirit scouts without that cost: 8 of 8 casts
  succeeded (clicked at turn 1 with 3 mana, summoned by turn 10) and explored squares quadrupled.
- Mana was otherwise unused (180 at turn 60 in the smoke test): the spirit is free in practice.
Open: the payoff of better sites shows in population after turn 100 (round 8b runs R against survey + spirit to turn 200);
defending the capital while exploring. Hidden-information check on the explorer's path search: it walks explored squares only,
so the lairs/nodes/towers it avoids are ones the player has seen; the foreign units it avoids come from the unit table, which also
lists units on explored squares outside current sight (the same leak the settler path code has had since exp6).

## Round 8b (2026-12-10): R against survey + Magic Spirit (VS) to turn 200 (experiments/runs/round8b)
| variant | games alive t100 / t150 / t200 | cities t100 / t150 / t200 (sum over 8 worlds) | total pop t100 / t200 | founded sites: mean Surveyor max pop, prod, unexplored | explored t50 / t100 |
|---|---|---|---|---|---|
| R | 7 / 5 / 3 | 20 / 13 / 7 | 76 / 44 | 9.8, +23%, 6.7 | 55 / 78 |
| VS | 7 / 5 / 3 | 19 / 9 / 7 | 77 / 65 | 9.3, +22%, 6.0 | 165 / 297 |
Reading:
- After turn 100 the basic style loses: 5 of 8 worlds end before turn 200 in both variants (R at 74, 118, 126, 150, 184; VS at 64,
  132, 147, 157, 159), cities fall from 20 to 7. Survival, not site quality, decides any 200-turn number; that is the military
  styles' problem (Boss: eXterminate / defend), not this round's.
- The spirit alone did not improve the founded sites (9.3 against 9.8 max pop) although it tripled the explored map: the nearest-
  frontier walk drifts outward and leaves the settling ring (4-7 squares from the cities) dark; round 8's unit explorer covered that
  ring and the VXS sites were 12.1. Fix: the explorer scores a frontier square by its walk plus its distance from the nearest own
  city (OG_STYLE_EXPLORE_NEAR, default 1): the ring first. Round 8c measures survey + spirit with it.

## Round 8c (2026-12-10): survey + Magic Spirit with the ring-first explorer, 100 turns (experiments/runs/round8c/VSn)
| variant | 2nd / 3rd / 4th city median (n) | cities t100 | explored t25/50/100 | founded sites: mean Surveyor max pop, prod, unexplored; sites >= 12 pop | games lost |
|---|---|---|---|---|---|
| R (round 8) | 26 (7) / 48.5 (4) / 50.5 (2) | 2.62 | 30 / 55 / 78 | 8.9, +19%, 8.0; 5 of 15 | 1 |
| VXS (round 8: unit explorer from turn 0 + spirit) | 25.5 (6) / 38 (3) / 66 (2) | 2.38 | 106 / 195 / 305 | 12.1, +25%, 3.7; 8 of 14 | 1 |
| VSn (spirit only, ring first) | 25 (7) / 36 (3) / 59.5 (2) | 2.38 | 58 / 110 / 180 | 9.5, +23%, 5.6; 5 of 14 | 2 (904 t51, 905 t71) |
Reading: the spirit arrives at turn 10 and walks one square a turn, so when the first Settlers leaves (turn 19-20) the ring is
still half dark; the unit explorer that left at turn 0 is what gave round 8's VXS its 12-pop sites. Site quality is a function
of how much of the ring is known by turn 20. The ladder is unchanged by any scouting or site rule (2nd city turn 25-26 in every
variant: Settlers production is the limiter); the expected gain is bigger cities later, which the 100-turn window cannot show and
the 200-turn window hides behind the basic style's defeats.
What this round settles for the autopilot (and the RL teacher): cast the Magic Spirit at turn 1 (free, 8/8), score sites with the
Surveyor's arithmetic once the ring is known, and do not send a starting unit out without a garrison answer.

## City Walls: what they do (ReMoM Combat.c, CMBTAI.c, Explore.c; disassembly-derived)
- Cost 150 production, needs a Builders Hall (BUILDDAT.LBX table above).
- Melee from a unit outside the city onto a unit inside is blocked while the city is walled, unless the attacker
  flies, teleports, merges or is non-corporeal (Combat.c:12760-12775). Wall corner squares are impassable
  (Combat.c:17386); the OG attacker AI without a reachable target walks toward the gate (CMBTAI.c:276-282, OGBUG note).
- A defender inside the city hit by an attacker outside gets +3 defence on a wall square, +1 elsewhere inside
  (Combat.c:14104-14121; OGBUG comment: the +1 also applies in non-city combat through a bad flag value).
- Defenders deploy skipping the wall corner squares (Combat.c:12583-12600).
- A walled city scouts radius 3 instead of 2 (Explore.c:385-388).
- Inference: a single AI Halberdier stack (the raider that takes the basic style's capitals, round 8b) cannot melee
  two Spearmen/Swordsmen behind walls except through the gate, and takes +3 defence when it does. Measured in round 9.

## Round 9 (2026-12-10, evening): the garrison answer, first pass
Base = teacher recipe (R economy + OG_STYLE_SITE=survey + OG_STYLE_CAST_SPIRIT=1), seeds 900-907, 200 turns. Variants add
"Unit:3" / "Unit:4" after Settlers (OG_STYLE_UNIT=strong, max class Swordsmen) and/or CityWalls after Settlers.
Survival tool: og-survival-summary.py (defeats, defences won/lost, cities/units/capital garrison at 100 and 200).

| variant | defeated (turn) | own-city defences won/lost | city 2/3/4 median | units at 100 | capital garrison at 100 |
|---|---|---|---|---|---|
| C control | 5 (146,167,119,51,71) | 2/4 | 25 / 36 / 59.5 | 4.5 | 2 |
| U3 | 5 (134,171,158,51,70) | 3/15 | 25 / 36 / 78 | 13.5 | 2.5 |
| U4 | 4 (156,146,51,70) + 1 stall | 3/14 | 25 / 36 / 84 | 13.5 | 3.5 |
| W | 5 (129,159,141,51,71) | 2/5 | 25 / 36 / 62 | 6 | 1.5 |
| U4W | 4 (148,146,51,70) + 1 stall | 3/12 | 25 / 36 / 84 | 13.5 | 3.5 |

Readings (disassembly facts marked; the rest is inference from the logs):
- Seeds 904 and 905 fall at turn 51 and 70 in every variant: one Lizardmen/Orc Halberdiers stack against the two L1-L2
  starting units. In U4 the capital had built units but held 2 at the loss: the built units had left as Settlers escorts
  (OG_STYLE_ESCORT=2, OG_STYLE_HOME_MIN=2). Capital garrison in U4 seed 904: 2,2,2,2,3,2,2,2 over turns 44-51.
- The AI's turn-100+ attacks come with 2-5 units (Orc/Barbarian Swordsmen stacks, 3 Night Stalkers, Phantom Warriors);
  4-6 Spearmen (colonies have no Barracks, so "Unit" there is Spearmen) lose on auto combat every time: 12-15 defences lost.
- City Walls were never completed except once (seed 900, capital production 8: 149 points at turn 51, done turn 52).
  Cause: the review switched the capital to Settlers whenever population reached 4 (Settlers ranks above CityWalls).
  Prod_Accu carries over to the new item (disassembly: City_ovr55.c / EVENTS.c / NEXTTURN.c zero it only at founding,
  ownership change, one event, and on completion, "surplus production units will be lost"), so the 60-point Settlers
  completed at once from the walls' points, the surplus was lost, and the walls restarted from 0 (seed 901: 35/73 at
  turn 40, 211/12 at turn 44; four such restarts in 100 turns). Sawmill suffers the same way (median Sawmill turn
  111-115 in these runs: 100 points, consumed by Settlers several times). Round 10 measures whether finishing the
  building first costs the ladder (the instant Settlers from carried points disappears).
- Two games (U4/U4W seed 902) stalled at turn 144 on the Enemy City window with no look pending (a route click on an
  enemy city); the autopilot had no exit for it. Fixed (esc).
- Fixes: OG_STYLE_FINISH=1 keeps the item in progress while it has points and the build order names it;
  Enemy City window escape. Round 10 measures FINISH alone, with walls, with Unit:4 + HOME_MIN=4, and both.

## Round 10 (2026-12-10): FINISH, walls, units kept home
Base = teacher recipe + OG_STYLE_FINISH=1 (keep the item in progress), seeds 900-907, 200 turns.

| variant | defeated (turn) | defences won/lost | city 2/3/4 median | Sawmill median | walls finished (capitals) |
|---|---|---|---|---|---|
| F (FINISH only) | 5 (129,127,142,51,71) | 1/4 | 25 / 36 / 73 | 62 | - |
| FW (+ CityWalls after Settlers) | 4 (136,134,51,71) + 1 stall | 4/4 | 25 / 36 / 75.5 | 83 | 6 of 8 |
| FU4H (+ Unit:4 after Settlers, HOME_MIN=4) | 5 (137,162,138,51,70) | 3/10 | 25 / 36 / 83.5 | 178 | - |
| FU4WH (both) | 5 | 5/10 | 25 / 36 / 83.5 | - | 3 of 8 |
| FWU4H (walls before units) | 5 | 2/12 | 25 / 36 / 95 | 153 | 7 of 8 |

- FINISH moves the Sawmill from turn 111 to 62 and lets 150-point walls complete; city 2 and 3 are unchanged (pop-gated),
  city 4 later (n=2, noise-level).
- A walled city wins fights it used to lose (seed 903 Newland, turn 131: 2 units behind walls beat Ghouls + Barbarian
  Swordsmen + 2 Shamans), but the AI at war (treaty 3, relations -75..-98 from turn ~100) sends stack after stack.
- "Unit:4 after Settlers" never fires while the capital holds 4k: Settlers rank above it and FINISH keeps them. Seeds 904
  and 905 fall at 51 / 70 in every variant to one raider stack against the two starting units.
- Stall: an AI wizard's diplomacy greeting ("Welcome to my lands, Merlin...") drawn over the map with no field registered;
  Enter does not dismiss it. The autopilot now clicks the side panel after 20 ticks on a field-less screen.

## Round 11 (2026-12-10): garrison before the first Settlers
Same base, OG_STYLE_HOME_MIN=3.

| variant | order | defeated (turn) | alive at 100 | defences won/lost | city 2/3 median |
|---|---|---|---|---|---|
| F3W | Granary, Unit:3, Settlers, CityWalls | 4 (151,159,78,145) + 1 stall | 7 | 10/9 | 29 / 94 |
| F4W3 | Granary, Unit:4, Settlers, CityWalls | 4 (121,140,52,163) | 7 | 12/9 | 40 / 106 |
| FWS4 | Granary, CityWalls, Unit:4, Settlers | 5 (125-168) | 8 | 9/10 | 52 / 63 |
| F4WS | Granary, Unit:4, CityWalls, Settlers | 5 (134-186) | 8 | 20/11 | 61.5 / 95 |

- Three or more Swordsmen beat the seed-904 Halberdier raider (F3W turn 46: 2 of 3 alive; F4WS turns 42 and 55 won),
  so the early losses are a garrison-size problem, and the answer costs the ladder: city 2 at 29-61 instead of 25.
- Nobody survives 200 turns better: 4-5 of 8 lost in every variant. The AI wizards at war keep sending 2-5 unit stacks
  (Hell Hounds, Phantom Warriors, Ghouls, Night Stalkers, Orc/Barbarian Swordsmen, Cavalry); Swordsmen behind walls win
  many defences (F4WS 20 won) and still erode. Survival past turn ~130 is not a basic-style (eXpand-only) problem.
- Autopilot fault found: "Unit:3" built four Swordsmen in a row (turns 12-26, garrison 6) because the OG keeps the same
  unit in construction after one completes and the finish rule saw points on the next one. Fixed: a unit in progress must
  still pass its gates. The capital's walls after the second Settlers took 30 turns at 5 production (city 3 at 106).
- Stall (F3W seed 902, turn 138): overland with no field registered, gold -6; the side-panel click fix was not yet in
  that run.

## Round 12 (2026-12-10): one Swordsmen before the first Settlers (fixed finish rule)
Base = teacher recipe + FINISH, HOME_MIN=3, 200 turns. F3 = "Granary, Unit:3, Settlers, ..."; F3W adds CityWalls after
Settlers; F3SW puts the walls after the Sawmill. F3, F3W and F3SW are the same games to the turn: with Settlers ranked
above the walls and FINISH keeping each Settlers, the walls never start while the capital holds 4k.

| variant | defeated (turn) | alive at 100 | defences won/lost | city 2/3/4 median | Sawmill |
|---|---|---|---|---|---|
| F | 4 (128,132,51,71) + 1 stall at 147 | 6 | 2/6 | 25 / 36 / 76.5 | 57 |
| F3 (= F3W = F3SW) | 5 (149,117,170,78,162) | 7 | 12/12 | 29 / 66 / 54 | 134 |

Per game, F -> F3: city 2 comes 3-4 turns later in every world; seed 904 holds to 78 instead of 51 (the Halberdier
raider loses at 46 to 3 Swordsmen and wins at 78 against the same 3 at L2), seed 905 holds to 162 instead of 71; seed 900's
ladder is better (27/38/54 vs 24/34/90), seed 901's worse (2 cities at 100 instead of 5, colonies taken). The Sawmill
is later (134 vs 57) because the capital's production goes to the unit and the Settlers first.

Conclusions of rounds 9-12 (scope: these 8 DeMoM-generated worlds, Merlin / High Men / Normal / 4 opponents):
- Survival to 200 turns: 3 of 8 in every configuration tried (control, 1-2 extra units, City Walls, both, before or after
  the first Settlers). From turn ~100-130 the AI wizards are at war and send 2-5 unit stacks until a city falls; cheap
  High Men units on auto combat, with or without walls, win many defences and erode. This is the basic style's boundary;
  survival past turn ~130 belongs to a military (eXterminate) style, or to diplomacy.
- Survival to 100 turns: 6 of 8 on the base, 7 of 8 with one Swordsmen before the first Settlers (city 2 three to four
  turns later). Walls cannot be had by turn 50 without putting them before the first Settlers (city 2 at 52-61).
- OG_STYLE_FINISH=1 is a clear gain by itself: Sawmill at 57-62 instead of 111-115, city 2 and 3 unchanged.
- Recipe for the teacher at the 100-turn horizon: R economy + OG_STYLE_SITE=survey + OG_STYLE_CAST_SPIRIT=1 +
  OG_STYLE_FINISH=1; add "Unit:3" before Settlers with OG_STYLE_HOME_MIN=3 when a lost world costs more than 4 turns
  of ladder (Boss's call).
- Open: one field-less overland state (seed 903, turn 147, 1 city, gold negative) is not dismissed by Enter or the
  side-panel click; the stall watchdog ends such games (3 games in 4 rounds, all after turn 130).

## Boss's recorded game: numbers, turns and goals (2026-12-10, `og-goals.py`)

Source: `experiments/human/20261208-114622/` (333 turns, Merlin / High Men, Normal, 4 AI wizards: Ariel and Oberic Peaceful
Theurgists, Raven Aggressive Expansionist, Freya Aggressive Militarist). `og-goals.py SESSION_DIR` dumps every 4-turn save with
the DeMoM engine and writes goals-snapshots.tsv, goals-cities.tsv, goals-events.tsv (646 dated changes with the screens used) and
goals.md (facts, then the goal list). The turn-0 save hangs the engine and is skipped. Facts read from the saves:

| phase | turns | what rose |
|---|---|---|
| one city | 0-100 | capital 4k -> 10k, 1 -> 11 buildings (Granary 8, Sawmill 36, Marketplace 44, Farmers Market 52, Foresters Guild 64, Armory 68, Stable 72, Miners Guild 92, Library + Shrine 96), production 6 -> 30; heroes hired at 36 and 88 (100 gold each); fights at 40 and 82, lairs 98 -> 93; spells known 10 -> 17; tax 2 -> 1 (34) -> 3 (60); first Settlers at 96-100 |
| wave 1 | 103-112 | 2 Settlers + the neutral city Eastway captured (fame 0 -> 1): 4 cities; Fighters Guild, Pikemen x8 by 140 |
| build-up | 112-172 | colonies: Housing, then Sawmill -> Builders Hall -> Granary -> Foresters Guild -> Smithy -> Marketplace -> Farmers Market; tax 4 at 136; Engineers x5 by 180, roads from 172 |
| wave 2, 3 | 175-184, 225 | 7 cities, then 8; 19-23 units; income - upkeep 43 at 200 |
| late | 228-333 | army 56 (Slingers, Magicians, Cavalry), 4 heroes, Raven at war 289-320 (relations -99), 12 combats, 0 cities lost |

Goals derived (ranked by when he grew them; the reward pays for each rise, nothing for the turn counter or reserves): capital
population; buildings completed (capital first, that order); production; heroes; fights won / lairs cleared (fame); cities after
the capital is developed (1 until 100, 4 at 120, 7 at 200); colony population and buildings; spells known; income - upkeep and
food surplus >= 0; roads; no city lost. Levers, not goals: tax, staves, reserves, farmers.
