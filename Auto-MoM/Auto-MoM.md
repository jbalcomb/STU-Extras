
Claude learns to play 'Master of Magic'
(Fable 5.1 Extra High)



## Goal: Make training data to train a model to play OG-MoM in DOSBox

Consequent Effort: Create Input Field Catalogue for use by the R-L Model



`/home/jbalcomb/STU/devel/STU-Extras/STU-DOSBox/lua-examples/og-autopilot.lua` (basic style)


try different build orders, capture the metrics, perform statisical analysis, predict likelihood, optimize build tree.

## *Goals* per Play-Style?
*basic* syle ~== expansion?
...More cities? More population? More visible world map squares?





/home/jbalcomb/STU/devel/STU-Extras/Auto-MoM/Auto-MoM.md



STU-DOSBox/lua-examples/mom-gym.conf
/home/jbalcomb/STU/devel/STU-Extras/STU-DOSBox/lua-examples/dosbox_gym.py
/home/jbalcomb/STU/devel/STU-Extras/STU-DOSBox/lua-examples/mom_bc.py
/home/jbalcomb/STU/devel/STU-Extras/STU-DOSBox/lua-examples/mom_gym.py
/home/jbalcomb/STU/devel/STU-Extras/STU-DOSBox/lua-examples/mom-gym-env.lua
/home/jbalcomb/STU/devel/STU-Extras/STU-DOSBox/lua-examples/mom-record.lua
/home/jbalcomb/STU/devel/STU-Extras/STU-DOSBox/lua-examples/session_dataset.py

Woof. Boss, found it. The Gymnasium work is in lua-examples/, committed 2026-11-13, and I had not connected it to the autopilot. Files I read: dosbox_gym.py, mom_gym.py, mom-gym-env.lua, mom-record.lua, session_dataset.py, mom_bc.py, the two confs, the ReMoM brief at ReMoM/doc/@AI_Plans/BRIEF-RL-Agent-Groundwork.md, and CONQUEST.c for the win path.

What exists

A Gymnasium env over the DOSBox Lua bridge. Lockstep over TCP, one observation and one action per emulated frame. Observation is 8 scalars (turn, units, cities, gold, mana, selected unit, mouse x/y) plus a one-hot of the current screen. Action space is 12 keys plus 160 grid-cell clicks. Reward and done are placeholders (city and unit deltas; done when cities reach 0). Reset restores a DOSBox savestate, which requires the normal core.
A recording and imitation pipeline. mom-record.lua writes a human session as per-frame state plus input events, session_dataset.py turns that into (observation, action) pairs, and mom_bc.py trains a small MLP by behavioural cloning.
A venv for it at ~/STU/devel/momrl-venv (July), containing numpy only. No gymnasium, no torch.
The ReMoM brief (2026-11-18) targets a different environment, DeMoM windowless, and says nothing there is built yet: it needs a simulated clock and an agent interface first.
What does not exist. No recorded sessions anywhere on the machine, no datasets, no training runs. The RL side is plumbing with placeholders. Both tracks stop before the first byte of training data.

How the autopilot fits. It is the piece that was missing: a scripted policy that can generate trajectories at 0.2 s per turn, deterministically per seed, from a save. Its per-run outputs are already most of a trajectory: quick-saves, the .hms action log and the per-turn CSV. What it does not do is write the session format the dataset code reads, and its observation is far richer than the env's 8 scalars (stack, cities, map, fields).

Game end, military win. OG ends the game when the last rival wizard's capital falls: Resolve_Wizard_Conquest (CONQUEST.c:191) runs the conquest animation and WIZARDS.EXE exits back to MAGIC.EXE. The harness already sees the exit and the Hall of Fame, so win versus loss is "human still holds cities at exit". The autopilot cannot win today: it never attacks anything.

Recommendation

Stay on the DOSBox track for data generation. It runs now, pinned and fast. DeMoM needs two pieces of groundwork before it can run an episode.
Reset from saves, not savestates. A seed plus start.GAM gives identical episodes and works with the dynamic core, which the savestate path forbids. That is 7x throughput.
Decision-level actions from the field catalogue (click field k, hotkey) instead of 160 grid cells, with the legal set given by the registered fields. Smaller space, no illegal clicks, and the autopilot's existing clicks map onto it directly.
Make the autopilot emit the session format per decision, with the full observation, so session_dataset and mom_bc consume its runs unchanged. The experiment runs then double as behavioural-cloning data.
Give basic a military endgame: after the settler pump, build an army and march on the nearest enemy capital, repeat until the exit. That is what gets runs to the end of the game.



Woof. Basic stays eXpand. The four X's are eXplore, eXpand, eXploit, eXterminate, and each is its own style. Recorded as a standing decision.

The styles, then:

eXplore: scouts and the map. Metric: visible squares, lairs and cities found.
eXpand (basic, exists): settlers and cities. Metric: cities and population.
eXploit: economy and magic. Buildings, farmers versus workers, research, casting. Metric: gold, mana, research, production.
eXterminate: armies and rival capitals. Metric: cities taken, wizards banished, the win.

Getting to the end of the game is the eXterminate style's job. A full game needs all four in sequence, and that sequencing is the decision an RL agent would learn: which style to run and when, with the four scripted styles as the actions, or as the teachers for behavioural cloning. Each style alone gives clean statistics; the chain gives deep trajectories.

What I would do next, in order: finish experiment three for basic, then build eXterminate, since it is the one that ends games. eXplore and eXploit are smaller and feed it. Your call on the order.



https://en.wikipedia.org/wiki/4X

The term "4X" originates from a 1993 preview of Master of Orion in Computer Gaming World by game writer Alan Emrich where he rated the game "XXXX" as a pun on the XXX rating for pornography. The four Xs were an abbreviation for "EXplore, EXpand, EXploit and EXterminate".[7] Emrich wrote, "Quadruple-X - I give MOO a XXXX rating because it features the essential four X's of any good strategic conquest game: EXplore, EXpand, EXploit and EXterminate. In other words, players must rise from humble beginnings, finding their way around the map while building up the largest, most efficient empire possible. Naturally, the other players will be trying to do the same, therefore their extermination becomes a paramount concern. A classic situation, indeed, and when the various parts are properly designed, other X’s seem to follow. Words like EXcite, EXperiment and EXcuses (to one’s significant others) must be added to a gamer’s X-Rating list."[8]

7.  Emrich, Alan (September 1993). "MicroProse's Strategic Space Opera is Rated XXXX". Computer Gaming World (Issue #110). pp. 92–93. Archived from the original on 2014-07-16. Retrieved 2014-07-30.
8.  Alan Emrich (September 1993). "MicroProse' Strategic Space Opera is Rated XXXX! A Revealing Sneak Preview". Computer Gaming World (Issue #110).



Woof. It took 15 minutes, Boss, and it is done. 64 games of 400 turns at eight jobs: about 2 minutes per chunk of eight, late-game turns included.

Experiment five (400 turns, 16 seeds each; "alive" = game not yet over):

variant                                 alive at 100 / 150 / 200 / 300 / 400  capital falls (median)  max cities
baseline                                          15 /  11 /   4 /   1 /   1  137                     3.0
strong unit                                       14 /  10 /   5 /   3 /   1  116                     2.2
walls + strong + escort 1                         14 /   9 /   2 /   1 /   0  141                     1.8
walls + strong + garrison 5 + escort 1            16 /  10 /   6 /   2 /   1  170                     1.7

First successes. Three games reached turn 400, one each in baseline, strong, and the full defensive setup. Different seeds each time.
The full defensive setup moves the capital's fall from turn 137 to 170 and gives the best turn-200 count, 6 of 16. That is 38%, not yet your coin flip.
Swordsmen replace Spearmen as the garrison pick 1270 to 342, with no clear effect on its own. Units are not the bottleneck.
Settler losses are the ceiling. Every variant loses half or more of the settlers it builds. Fewer cities means a shorter life after the capital falls, so this limits both goals at once.
No AI wizard ever proposes anything. All four diplomacy screen types seen in 64 games are statements with one full-screen field. Appeasement means basic opening diplomacy and proposing treaties itself, which needs the player's menu catalogued.



What the 261 battles say (baseline and the full defensive setup, 16 seeds, 400 turns):
role                   battles    won  our units lost per battle  ours vs theirs
defending a city       136        77%  1.1                        3.9 vs 1.6
attacked in the field  122        48%  1.7                        3.1 vs 2.0
attacking                3         0%  3.0                        3.0 vs 2.3
The field is where we bleed. Those are the settler expeditions. A settler with one or two level-1 units is a coin flip against anything that wanders past: single Orc Halberdiers beat us 13 times, Barbarian Spearmen plus Swordsmen at level 2 five times, War Bears four.
City Walls do nothing in auto-resolve: 79% won with walls, 77% without. Their survival effect in experiment three must come from the AI choosing not to attack walled cities, not from the fight. Worth confirming from the per-game attack counts.
City defence is fine until it is not. The 23% we lose are the capital falls, and they come from the same single strong units against level-0 Spearmen.
Settlers, 150 endings: 45 founded a city. About 37 were lost in a battle, 23 next to a starvation Y answer, and 44 vanished with no battle seen. The battle detector now also watches the combat-turn counter, so the next batch will tell whether those were short battles the screen tracker missed or starvation without a box.



## Notes on 'defense' in the face of Raiders and Monsters  (preemptive counter-strike)
Woof. Ideas, Boss, in the order I would use them.

1. Start from what the data says, because it constrains the caveat. The 144-game regression found no survival effect from lair distance (2 turns per tile, p = 0.82) while wizard distance was worth 12 turns per tile. The battle logs agree: the capital falls to wizards' stacks and the neutral player's raiders, not to lair monsters, and lairs' guards stayed home in every logged battle. So lair removal has no defensive case in our evidence. Its honest case is room: the site rule rejects settler sites near lairs, so a lair inside the land you want costs a city site. The caveat should say that plainly, or the doc implies a defensive benefit we cannot show.

2. Define the frontier in the game's own units, not in prose. A city works a radius-2 square; the approach ring is one more. So: a city's ground is radius 3; the empire's frontier is the union of its cities' ground; interior is any tile whose own radius-3 square lies entirely inside the union; border is the rest. Three things follow at once and read cleanly: interior cities carry the smaller garrison you mentioned, settler sites are judged against the frontier they would extend, and "clearing" means removing encounter sites inside the frontier, nothing beyond it. The radius can grow with the turn like the site rule, since the AI's reach does.

3. Separate the three site kinds, because the tenets treat them differently.

Lairs: a standing threat and a treasure. Clearing one inside the frontier is securing ground you already claim. Defensible under basic.
Nodes: a resource. Clearing the guards is defence or room; melding is eXploit and belongs to the next style. Basic may clear a node inside its frontier and must not meld it, or the style quietly becomes something else.
Neutral cities: taking one is conquest, however much it looks like expansion. Basic does not attack them, inside the frontier or not; the frontier only keeps settler sites away from them. That is the line that keeps basic at peace with its tenet.
4. Keep it off by default and name it when on. Clearing needs a stack to leave the city and start a fight, which basic never does; it is also exactly the movement that produced three garrison walk-outs. If we build it, it is an option with a radius, off by default, and a run with it on is reported as "basic with frontier clearing to radius r", never folded into the basic numbers. The style's core stays: hold what you have, found what you can, start no war.

5. Suggested wording for the document, for you to cut:

Basic never starts a war. It does not attack wizards or neutral cities, and it leaves lairs and nodes alone, so the survival and expansion figures above were earned without clearing anything. Lairs cost the style settler sites, not lives: in 144 games the distance to the nearest lair had no measurable effect on how long a wizard lived, while the distance to the nearest enemy wizard did. A frontier variant may clear lairs and node guards inside the empire's own ground, defined as the squares its cities work plus one ring, and never beyond it; it must not meld nodes or take neutral cities, which belong to the eXploit and eXterminate styles. Runs with clearing on are reported separately.

If you want the frontier as code, the radius-3 union is a dozen lines on the existing city and threat tables, and the garrison floor can read interior or border from it before any clearing exists.

...

Needs, privately: the probe loop's completion for the count regression, and experiment 28's results; nothing else is independent now. Feedback on your four points:

Monsters and raiders. They were missing. My covariates were nearest distances, and the combat side 5 lumped raiders with monsters, so I concluded lairs did not matter; the split above shows the neutral player's monster stacks took 99 cities on the fresh worlds, a third of all city losses, at a 22 percent success rate per attack, while raider stacks took 3 percent. Two corrections are under way: every world's start now records the counts of lairs, nodes, towers, neutral cities and wizard cities within radii 3, 4, 5, 6 and 8 of the capital, and the probe is collecting the same counts for the 96 worlds already played so the regression can rerun on counts tonight. The next step after that is attribution: tag each neutral attack with its likeliest source, the nearest intact lair or node for a monster stack and the nearest neutral city for a raider stack, so the spawn rate per source and its decay with distance come out of the logs rather than being assumed.

Square count. Agreed, and I would bet with you. Two counts matter and both are cheap: sources inside the frontier, which is the attack rate, and tiles inside it, which is the perimeter to defend per garrison unit. Both go into the regression as soon as the probe finishes.

Frontier shapes. Treat them as competing feature sets and let the city-level data choose, not the wizard-level data: one row per own city per turn with the features, and the outcome "lost within the next 20 turns". Candidates, in the order I would build them: radius union, which exists; Voronoi, which is ownership by nearest city and needs only the city tables; a radial influence field, own cities positive and sources negative with inverse-square weights; a flood fill over land with terrain movement cost, which is the one that knows a mountain wall from a plain; and an attractor term for what the AI targets, where our own data already says thin garrisons and nearness, and the AI code can say the rest. The flood fill is the one most likely to beat the radius, because attackers walk.

Razing neutral cities. I would capture rather than raze when the city sits inside the frontier and can be garrisoned to the floor: it removes the raider source the same way, and it is expansion in the plainest sense, so it sits inside basic's tenet if the tenet is "no war on wizards". Raze only when it cannot be held, outside the frontier or beyond the garrison the capital can spare, which is your lair-and-node treatment exactly. The practical caveat is that the autopilot has never attacked anything on purpose; the seven attacks in the logs were stacks walking into enemies. Clearing a source means a party walking onto its tile with Auto resolving the fight, which the reinforcement code can do with a different target, but it is the same movement that produced the garrison walk-outs, so it goes in behind the same guards, off by default, and reported as its own variant.





Woof. Boss, there is no single catalogue file. The material exists in four places, and I have not consolidated it.

The written catalogue is the README section Inputs: the field table is the catalogue: one table of screen, field rectangle, hotkey and the action that works, built from your facts and verified in runs. Later discoveries were appended as dated sections rather than merged into that table: the Tax screen rows, Buy, the two offer-popup layouts, the three walk-out paths, the lair prompt, the Enemy City window.
The raw machine catalogue is written by every game: a signatures.log with the full field list of every new screen signature (rectangle, type, hotkey, and the action taken on it) and a shots/ folder with one screenshot per new signature. Across all runs that is 2,881 logs and 2,609 screenshot folders, with 2,438 distinct signature headers, most of them City-screen variants differing only in field count.
In code, the offset table and the field-recognition rules live in og-autopilot.lua, each with the source comment.
In memory, the OG facts you supplied are in my status note, so they survive sessions.
The gap is a consolidated catalogue: one row per screen and field with name, rectangle, type, hotkey, what pressing it does, how it was confirmed, and the hazards. I can generate the field inventory from the signature logs and annotate it from the README, as a TSV plus a Markdown page under Auto-MoM, where the play-styles document is. Say so and I will build it.



Woof. Boss, you have not misunderstood. The clone was not given the input options, and that is a real hole in what I ran.

What it is. A supervised classifier: 19 scalars plus a screen one-hot in, one of 173 grid cells or 85 field labels out. It has no goal and no notion of what is pressable. It copies which label the turtle produced when those scalars looked like this.

Why the 97% is deceptive. The turtle is itself a deterministic function of those scalars and the field table. With garrison, food, gold, stack size, the all-units-moved flag and the field count in the observation, the turtle's choice is almost fully determined, so the classifier recovers it. It never sees which fields exist on the screen. The field count is the only proxy. On a screen state outside the training set it has no way to know that the field it wants is not there, or that a new one is. It is a lookup table over the turtle's habits, not an agent choosing among options.

What the right structure is. The autopilot already works the way you describe: every tick it reads the field table, the registered rectangles with type and hotkey, and chooses one of them or a key. The policy should be given the same thing. Observation = game state plus the candidate set, the fields present this tick. Action = pick one candidate, or a key where no field exists. The network scores each candidate from its rectangle, type, hotkey, screen and the state, rather than emitting a fixed cell index. The label is already recorded: the action key names the field pressed. What is missing from the session is the candidate set per tick.

What that takes. The field list changes rarely within a turn, so the recorder writes it only when the signature changes, as a list of field ids into a catalogue, and the dataset joins them. This is the consolidated catalogue from your previous question with a purpose: a table of every field ever seen, with id, rectangle, type, hotkey and the name and meaning from the README, and the session referring to ids. The goals come in afterwards, either by conditioning on the style's targets or by the reward the gym already computes from city and unit deltas. The current clone is a baseline only, and the README now says so.



Privately, what I need next: only the recording run's completion, which arrives as a notification; the comparison with the earlier run and the catalogue rebuild with press counts depend on it, and nothing else is pending. So the interim report now.

Woof. Boss, the catalogue exists and the recorder now writes the field table every tick.

The catalogue, in the Auto-MoM directory:

OG-INPUT-CATALOGUE.md and og-input-catalogue.tsv: one row per screen, rectangle, type and hotkey, with the rectangle corners in screen pixels, the centre as floor of the midpoint, games seen, presses, name, meaning, hazard and source. The first build merged every signature log since experiment 7 plus a menu probe.
og-input-names.tsv: the hand-written annotations, matched by rectangle, hotkey, point or formula, each row carrying its source: you, verified in runs, or inferred and marked so. Add rows there and rerun og-catalogue.py.
fields	screens	named	signature logs merged
2,289	11	373	3,018
Most unnamed rows are City-screen and Production-row variants that differ only by list length. The probe opened each top-bar button once: Game is an overlay with eight rows and five buttons, one of which quits, so it stays untouched; Spells, Armies, Cities and Magic open their screens; Info opens the advisors list of nine rows.

Field table per tick. Each new screen signature's fields go to a per-game table with the centre included, and every session line carries the signature id, so the options the policy had at any tick are recoverable exactly. That is the join the clone needs: candidate fields in, chosen field out.

Clicks over keys. The tax rate is now set by clicking Info, then advisors row 6, then the rate row. Row 6 being Tax Collector was an inference from the OG list order; the smoke verified it by setting the rate. The raze answer and the combat results scroll are clicked too. Direction keys for movement remain, since a right-click on a tile is a move order with different semantics, as does Enter for the city-name prompt.

Running: experiment 35 re-records the 24 turtle worlds with all of this, launched at 11:05, expected done about 11:17. The input path changed, so I will compare survival against the previous run and rebuild the catalogue with exact press counts when it finishes.

/home/jbalcomb/STU/devel/STU-Extras/Auto-MoM/OG-INPUT-CATALOGUE.md
/home/jbalcomb/STU/devel/STU-Extras/Auto-MoM/og-input-catalogue.tsv
/home/jbalcomb/STU/devel/STU-Extras/Auto-MoM/og-input-names.tsv
/home/jbalcomb/STU/devel/STU-Extras/STU-DOSBox/og-catalogue.py
