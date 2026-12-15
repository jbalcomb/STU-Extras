# Approaches ledger: rewards, penalties, goals, decisions, and what each did

For anyone making an RL model play Master of Magic (OG 1.31 in STU-DOSBox). One line per approach: what it is, where it was
tried, what happened, verdict. Numbers come from `STU-DOSBox/experiments/rl/eval-goals.tsv` (worlds 600-603, 3,000 decisions,
labels as given; rows are append-only, take the latest of a label) and `eval-save96.tsv` (starts from the human player's saves).
Full narrative: `STU-DOSBox/lua-examples/README-og-autopilot.md`; literature and reasoning:
`STU-DOSBox/experiments/knowledge/reward-design-notes.md`; the human game the goals come from:
`STU-DOSBox/experiments/human/20261208-114622/goals.md`. Dates 2026-12-08 to 2026-12-15.

Verdicts: **works** = moved the scored behaviour in the intended direction; **inert** = correct but changed nothing measurable;
**harmful** = moved it the wrong way; **pending** = built, not yet scored.

## 1. What the model sees and does

| approach | mechanism | result | verdict |
|---|---|---|---|
| Field-table observation | the game's registered input fields (x1,y1,x2,y2,type,hotkey,payload) + numbers a player sees (turn, gold, food, cities...) + map cells + action history; 2,178 inputs, 2,179 since the site score was added | a clone of the human + a scripted turtle trains on it; PPO fine-tunes | works (the base of everything) |
| Primitive actions | noop, press field k, right-press, keys, map cells: 384 | the clone presses Next Turn / Done / Patrol and loops in menus; never completes Change -> row -> OK | works for passing turns, not for choices |
| Behaviour-cloning start + KL-to-clone penalty | PPO starts from the clone, pays 0.1 x KL(policy, clone) | keeps the policy on screens it can exit; also keeps it from new behaviour | works, with a cost |
| Production macro: one decision = one product (ppo14) | 37 actions `prod:*`; the env presses Cities -> row -> Change -> row -> OK -> OK and restores the garrison's Patrol | buildings completed per game 0 -> 12-14 sampled | **works** (the single largest gain) |
| Offered-products mask (ppo14) | after the popup is seen, only products it offered until the capital's building set changes | refused macros fell from 3 of 4 to ~10% | works |
| One product at a time (ppo15) | no production change while a building the city lacks or a unit with progress is in production (the human changed production 90 of 139 times right after a completion) | changes per game 75-97 -> 8-16, same build pace, far fewer macro ticks | **works** |
| Settle macro (ppo16) | when a Settlers is in the presented stack: deselect others, left-press the surveyed site, or Build when standing on it; site = best visible square by the human player's survey weights (pop 10, prod 2, gold 0.2, minerals 5, distance -2, unexplored -3) | correct (founded the human's own squares from his saves); never sampled in 307k new-game decisions | correct, needs a prior and a visible site |
| Macro head with a group prior (ppo14) | zero-initialised head; macro group gets 10% of the clone's mass | sampled play uses it; greedy never picks a macro until the horizon change | works for sampling only |
| Settle action prior 0.5 (ppo17) | the settle slot has even odds against everything else when open | settles twice from the turn-96 save (ppo16: once, slower) | works where a Settlers is presented |
| Greedy vs sampled | argmax never picked a macro until gamma 0.998; after it, greedy builds 6-10 per game | | see horizon |

## 2. Rewards and penalties

| approach | mechanism and weight | result | verdict |
|---|---|---|---|
| Pay turns (ppo10, 2026-12-09) | +0.05 per Next Turn | the model pressed the clock and nothing else | **harmful** (reward hacking) |
| Goal reward: new highs (ppo12) | per city: pop +1, building +1, production +0.1; wizard: hero +3, fame +2, city +3, spell +1; baseline at first sight | all pay was passive (growth, research, Hire); 0 buildings chosen; the signal is right but reaches no decision | works as a score, inert as a teacher |
| "Pay the choice" (never built) | pay the production change at the OK press | rejected before building: an action reward is farmed regardless of outcome (Randlov & Alstrom 1998; Ng, Harada & Russell 1999) | **do not** |
| Lateness potential (ppo13) | -1/3000 per decision per unmet milestone from the turn the human had it (Granary 8 ... Fighters Guild 112; 2/3/4 cities by 104/108/112; Settlers 96; Settlers sent 100), refunded when met | with primitive actions: lowered the sit-and-pass score, nothing else; with macros: the order the model builds in is not the human's | inert alone; mild with macros |
| Progress potential (ppo13) | 0.5 x accumulated production / cost toward a building the city lacks or Settlers | credits the OK press at the next turn tick once macros exist | works with macros, inert without |
| Horizon: gamma 0.998, lambda 0.97 (ppo17) | half-life 346 decisions (~17 turns) instead of 138 | greedy play started using macros (60 uses, 6-10 buildings) | **works** |
| Food negative (all runs) | -0.5 per turn with food < 0 | paid 10-100 per run; no visible behaviour change | inert |
| City lost / defeat (all runs) | -5 / -20 | dominates later runs (-1,940 in ppo20 = 97 games) as units leave the capital | the right sign; by itself it arrives 20-60 turns late |
| Road pay | +0.5 per road bit; DeMoM worlds carry junk road bits, a founded city adds more | paid 31 for no roads | **set to 0** |
| Garrison, fixed floor (ppo17) | -1/1500 per decision per unit below 2 (3 after turn 60) | -66 paid, losses unchanged | inert |
| Garrison, visible threat (ppo18) | requirement max(1, min(4, enemy units within 2 squares)) | almost never unmet (-9 to -15) while capitals fell: attackers strike from beyond 2 squares, or the garrison had walked out | inert by scale (an empty capital cost 0.07 per 100 decisions) |
| Garrison x20 (ppo21) | 1/75 per decision per unit the capital is short of | training: defeats 97 -> 69, foundings 22 -> 40, the penalty fell from -100 to -34 per 50 iterations; scored new worlds: 1 capital lost in 8 games (ppo20: 2), but greedy play idles from turn 15-30 with the units still out (-19 to -25 paid per game); saves unchanged (turn 88 founds, turn 80 does not) | **works** on losses in training; in new worlds the penalty is paid, not avoided; greedy pace worse |
| Settler chain as one potential (ppo22) | Phi = 1.0 x Settlers production progress + 2.0 x [a Settlers exists] + 2.0 x (1 - dist/dist0) toward a target fixed at the first walk order + 4.0 x cities founded; paid as gamma_turn^dturn x Phi' - Phi, so idle Settlers cost 0.02-0.04 a turn and a repeat Settlers raises nothing (binaryalgorithm's suggestion; replaces the separate Settlers and sent pays) | training 13 foundings (ppo21 40), 48 defeats (69), slower episodes; scored: no Settlers in sampled new worlds or either save start (ppo20/21 founded from turn 88), greedy: no losses, 5-8 buildings, and the FIRST new-world founding of any scored game (603, turn 97) on a square of score 21 | **harmful** as the only Settlers incentive (the +2 per Settlers was what got them ordered); greedy play gained; the found stage must weigh the site score |
| Discount per game turn (ppo22, ppo23) | gamma 0.99 and lambda 0.9 applied only across turn changes, none inside a turn (binaryalgorithm) | two runs: no Settlers ordered in new worlds in either (ppo21: 3 of 4), episodes slower each run (unstick 38 -> 50 -> 64), ppo23 spent 50% of sampled decisions in the Spellbook; defeats fell 69 -> 48 -> 22 but so did turns played | **harmful** without an in-turn component: a decision that does not advance the turn costs nothing, so dawdling is free |
| Found stage by site score (ppo23) | the chain's found stage pays 4 x site score/300 per founding instead of 4 flat; the +2 per Settlers restored beside the chain; per-turn discount kept | training 12 foundings, 53 Settlers, 22 defeats with the slowest episodes yet (mean turn 45); scored: no founding in new worlds, from turn 88 one game founded the 297 square at turn 97 (earliest of any run) and sent a second Settlers to a 198 square; new worlds ordered no Settlers and spent half of sampled decisions flipping the Spellbook | pending (untested in new worlds); the +2 restored did not bring Settlers back while the discount stayed per turn |
| Chain with the per-decision discount (ppo24) | ppo23's reward with gamma 0.998 / lambda 0.97 per decision again: the chain against ppo21 with one change between them | training: 164 Settlers, 23 foundings (ppo21 40), 510 buildings (358), garrison -190 (-546), 79 defeats (69); scored: Settlers in 4 of 4 sampled new worlds, no sampled loss, both turn-88 games founded (36,18) at 97-98 (one lost at 100 to a roaming stack); greedy play stockpiles 4-7 Settlers per game at 4 population and founded once at score 34 | **works** for ordering and building; the +2 on a count stockpiles (paid on repeats); the flat +3 city pay still founds poor squares |
| Settlers produced (ppo19, the human's goal one) | +2 per Settlers; lateness from turn 96 | Settlers ordered in 3 of 4 new games (1 of 4 before); the full order -> found chain from the turn-88 save at the human's turns | **works** |
| Founding bonus by site score (ppo19, goal two) | 0 at score 150 to +2 at 300, on top of +3; the best visible site's score is an input | paid on 15 of 22 training foundings; untestable in new worlds until one founds | pending |
| Settlers sent (ppo20) | +1 per Settlers leaving an own city; lateness from 100 | 63 sent in training; the human's opening reproduced from turn 88 | works on saves |
| Explored squares (ppo20) | +0.02 per newly explored square on the capital's plane | 1,950 squares in training, nearly all on the human's already-explored maps; new worlds 21 -> 24-47 squares | inert at this weight |

## 3. Curriculum and exploration

| approach | mechanism | result | verdict |
|---|---|---|---|
| Temperature 1.3 sampling | rollouts sample at T=1.3 | finds macros in training; greedy and sampled policies differ | works, costs stalls |
| Backplay from the human's saves (ppo17) | episodes start from turn_096 / turn_104 and respawn there | 3-4 cities every save-start episode; settles on the human's squares | **works** as a training ground |
| Backplay slid back to turn 80 / 88 (ppo18) | start before Settlers are ordered | no chain formed in 300 iterations | inert (start lands before the chain) |
| Backplay 80/88 + Settlers goal (ppo19-20) | | the chain forms from 88 (order 96, found 103) | works with the goal |
| New worlds | the model never explores past the capital's sight in 3,000 decisions, so no valid site is ever visible and the settle macro never opens | | **the open blocker for settling in new games** |
| World 612 / 614 / 616 | capitals fall at turn 20-64 to neutral raiders (one Halberdiers beat Spearmen+Swordsmen inside at turn 24) or because the garrison walked out | | the open blocker for survival |

## 4. Engineering lessons (each cost a run)

- A macro's inner ticks overwrite the per-step reward log: log differences of episode totals.
- Restoring a save-started game with load_state never advanced a turn: respawn a fresh load per episode instead.
- The city table reads junk counts on the first ticks after a load (93 population, 0 cities): plausibility bounds, settled ticks only.
- The stuck limit (400 decisions without a turn change) truncates save-start episodes before their first turn at T=1.3: 1,200.
- One lethal world can supply 90% of the defeats and a quarter of the data.
- `pkill -f` kills the shell that typed it.
- Production carries over when the product changes (ReMoM zeroes it only at founding, ownership change, one event and completion), and a city repeats a unit after completion with no new decision: a per-unit pay rewards repeats and idle units (binaryalgorithm, 2026-12-14).

## 5. Open problems, in order

1. Exploration in new worlds (no visible site -> no settling): a scout macro or a far larger explore weight once losses are priced.
2. Losses: the garrison term at scale (ppo21) cut training defeats by 29% but is paid rather than avoided in new worlds; next walls and units as the human built them, or a mask (the last garrison unit may not leave).
3. Settlers ordering is unstable across runs: ppo21 sampled 3 of 4 games, greedy 4 of 4 then idle; ppo22 sampled 0 of 4, greedy 3 of 4. The direct +2 per Settlers produced is the one pay that reliably produced them.
4. The city-name prompt after Build is not registered as a text field (the city founds anyway).
5. Settlers sent from the turn-80 save vanish the turn after the walk order (5 of 5 in one scoring, one combat seen): a lair on the path, or a gold or food disband; unverified.
6. Founding pays the same on any square (chain found stage 4 + city 3): ppo22 founded at site score 21, one square from where the Settlers stood. The found stage is scaled since ppo23; the flat +3 city pay still founded a score-34 square in ppo24. Scale the city pay too, or mask Build below a floor (the human: population first).
7. Pace: under a per-turn discount the model dawdles inside turns (Spellbook page flips, noops); the step cost of 0.001 does not price a wasted decision. Per-decision discount back, or an in-turn discount component.
8. Stockpiling: the +2 per Settlers produced is paid on every repeat, so greedy ppo24 produced 4-7 per game with no site to spend them on and the capital at 4 population (the "pay the choice" trap). Pay it only when no Settlers is alive.
