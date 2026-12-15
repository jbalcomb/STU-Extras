# Play styles of the OG Master of Magic autopilot

The autopilot is a Lua script (`STU-DOSBox/lua-examples/og-autopilot.lua`) that plays the original Master of Magic 1.31
(WIZARDS.EXE in DOSBox) unattended. It reads the game's own data tables through DOSBox, acts through the
game's input fields like a player, and never touches the game's code. Worlds are generated per seed by
DeMoM, the headless build of the ReMoM re-implementation, which matches the original's world generation.
Every game writes per-turn, per-battle and per-settler logs (TSV) so that policies can be compared with
ordinary statistics.

## The 4X frame

Master of Magic is a 4X game: eXplore, eXpand, eXploit, eXterminate. The styles are organised around that.

- **passive**: presses Next Turn and answers prompts. The original behaviour; a baseline that measures how
  long a wizard lasts doing nothing. It does not reach turn 200.
- **basic** is the eXpand style: hold the capital, build a city, send settlers, found more cities. It makes
  no attacks, casts no spells, and answers every diplomatic approach with a refusal. Within basic, two
  settings of the same options have been tuned and measured:
  - **the turtle**: the capital first and almost only. Walls, food buildings, Barracks, Armory and
    Fighters Guild; the garrison target is nine units with a hard floor of six, Pikemen as soon as the
    Fighters Guild stands; the tax rate is two gold per citizen and the treasury buys a unit a turn while
    it holds more than 150 gold; settlers go out only when the garrison is full and food is positive.
  - **expansion**: six Swordsmen, then settlers. A capped build entry ("Unit:N") lets the city build N
    units, then a settler, then more units; colonies get their own short build order; settler sites must
    keep a distance from neutral cities, lairs and enemy wizards that grows with the turn; the escort is
    sized by the threats around the capital; the capital sends reinforcement parties to a colony that
    falls under four defenders.
- eXploit and eXterminate styles are not written. A military endgame (eXterminate) is the next style
  after basic, not a variant of it.

## What the two basic settings achieve

Measured on 72 generated worlds each (Merlin, High Men, four opponents, Normal difficulty, Medium land;
400-turn games; 95% intervals in brackets):

| setting | alive at turn 200 | alive at turn 300 | alive at turn 400 | median end turn | cities founded per game |
|---|---|---|---|---|---|
| turtle | 89% (82-96) | 71% (60-81) | 42% (30-53) | 364 | 0.2 |
| expansion | 62% (51-74) | 44% (33-56) | 28% (17-38) | 270 | 1.3 |

The trade is one city for about 65 turns of life. Neither comes near the AI players, who average 2.8
cities by turn 50 and 6.5 by turn 200 against our 1 to 2; the original's AI plays with advantages a
scripted human cannot match, and the question the styles answer is how long and how wide a human-side
policy can live, not whether it can win.

Luck of the draw is measurable: across those 144 games, each tile of distance from the capital to the
nearest enemy wizard's city is worth about 12 turns of life; the nearest neutral city about 4 turns per
tile; the nearest lair nothing. The start position explains about a fifth of the variance in the end turn.

## What the tuning found, in order

1. Most early losses were the script's, not the game's: it resigned when asked, razed captured cities,
   went bankrupt and watched the game disband its units, starved its garrison, and three different input
   races marched the garrison out of the capital. Each was found in the logs and fixed.
2. The economy decides the garrison. Two gold per citizen ends bankruptcy; a treasury that buys units
   turns gold into defence; a hard floor on the garrison beats every build-order change.
3. Units of a better class matter: a Pikemen garrison loses a quarter of the units per city battle that a
   Swordsmen garrison does.
4. Expansion before the capital is secure loses the colonies first and then the capital. Expansion after
   six Swordsmen keeps most of the survival; the colonies still fall to the same enemy stacks that
   threaten the capital, and what holds a colony is what arrives from the capital, not what it builds.
5. Build orders beyond those points move little: Marketplace first, walls first, colony build orders and
   the position of Settlers in the list all land within noise once the economy and the floor are set.

## Lairs, nodes and neutral cities: what basic does and does not do

Basic never starts a war. It does not attack wizards or neutral cities, and it leaves lairs and nodes
alone; the survival and expansion figures above were earned without clearing anything. The sources do
cost it: across 168 games on 96 worlds, each intact lair within 8 tiles of the capital shortened the
game by about 12 turns and each neutral city by about 29, through the monster and raider stacks they
send; nodes and towers showed no measurable cost.

What a player can know about a lair is what the game shows: its kind on the map, and, when a unit
tries to enter, a prompt that names one guard kind, "Scouts have spotted Sprites within the Cave", with
no count and no second kind. Basic may scout that way (it costs nothing measurable) and remembers the
reports; across games the reports joined to the battles that followed form a rough intuition by lair
kind: "Ghouls" at Ruins have meant a Demon and seven Ghouls, "Stone Giant" at a Keep six Sprites and the
Giant, "Phantom Beast" at a Sorcery Node nine units. The lair's actual contents are never read.

Clearing was tried with the units a garrison can spare, parties of up to three, within 3 tiles of a
city, on 72 worlds: at best neutral, usually a loss, because almost every lair holds three to nine units
behind its one-kind prompt. Clearing the sources that matter is an army's job and belongs to a style
that raises one. If a later variant clears, the frontier is the empire's own ground, the squares its
cities work plus one ring, never beyond; it does not meld nodes; a captured neutral city is razed by the
turtle and held by the expansion line; and such runs are reported separately from basic.

## What is not in any style yet

Spells, diplomacy beyond refusal, combat tactics instead of Auto, attacks on anyone, and the frontier
idea (interior cities need smaller garrisons than border ones). Each is a candidate for the next style.

## Reproducing a run

    cd STU-DOSBox
    OG_STYLE=basic OG_STYLE_BUILD=... ./run-og-games.sh --newgame "--wizard Merlin --race High_Men \
        --opponents 4 --difficulty Normal --landsize Medium" --seed-base 300 --turns 400 --jobs 8 --out RUN

The option sets for the two settings are in `STU-DOSBox/experiments/exp26-48worlds.json`; `og-experiment.py`
runs a variant file over a seed range and `og-analyse.py`, `og-combat.py`, `og-progress.py` and
`og-draw.py` summarise survival, battles, progress against the AI and the start-position regression.
