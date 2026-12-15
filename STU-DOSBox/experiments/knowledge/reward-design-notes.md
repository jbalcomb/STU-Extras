# Reward design for the model: what the literature says (2026-12-11)

Written after Boss rejected "pay the production choice at the OK press" (2026-12-11): an action reward
would be farmed (the model keeps making the choice regardless of outcome). He proposed a
"t minus turns" penalty/reward instead and asked for the literature. Sources at the end.

## Diagnosis of ppo12-goals in these terms

- The goal reward (MOM_REWARD=goals) is state-only (new highs of city/wizard numbers). It was NOT
  hacked: every paid component was a real improvement. Its failure is credit assignment over the
  horizon, not misspecification.
- Decisions per turn: 19-25 (ppo12), 33-40 (pay5). A building ordered now completes 7-20 turns
  later = 140-800 decisions; Settlers/colonies 20-60 turns = 400-2100 decisions.
- gamma 0.995 -> half-life 138 decisions (~7 turns). gamma*lambda = 0.945 -> GAE half-life 12
  decisions. Weight of pay N decisions later: 140 -> 0.50, 400 -> 0.13, 1000 -> 0.007, 2000 -> 0.
  The OK press that starts a Sawmill never sees the Sawmill's +1.
- OpenAI Five annealed gamma 0.998 -> 0.9997 (half-life 46 s -> 5 min of game time) and still
  needed months of compute. Our episodes are 3000 decisions; a 0.9997 gamma is not the fix.

## What does not work (with precedent)

| Idea | Precedent | Failure |
|---|---|---|
| Pay the action (the choice) | Randlov & Alstrom 1998 bicycle: reward for heading toward the goal -> rides in circles; CoastRunners boat loops power-ups (Krakovna list) | Farmed by repeating the action; no outcome needed |
| Pay the clock (turns) | ppo10 here, 2026-12-09 | Presses Next Turn, builds nothing |
| Per-turn penalty alone | mirror of ppo10 | Stalls the clock to avoid it |
| Fixed-deadline bonus | "deadline-safe reach-avoid" paper warns agents exploit fixed-deadline rewards | Game the deadline, drift after it |
| Treat the step-budget cut as terminal | Pardo et al. 2018, Time Limits in RL | Value of late states taught as 0 (check mom_ppo Runner: the 3000-decision cut returns done=True) |

## What works (with precedent)

1. Potential-based shaping, Ng, Harada & Russell 1999: F(s,s') = gamma*Phi(s') - Phi(s), Phi a
   function of STATE only. Necessary and sufficient for leaving the optimal policy unchanged; no
   cycle of states is profitable, so it cannot be farmed by switching back and forth. Wiewiora
   2003: it equals initialising the value function with Phi. This is the safe way to express
   Boss's "t minus turns" and any progress term.
2. Follow the human timeline: AlphaStar's z statistic (Vinyals et al. 2019). The policy was
   conditioned on a build order sampled from human games and paid a pseudo-reward for following it
   (edit distance of build orders, Hamming distance of cumulative statistics). Boss's recorded game
   is our z: Granary 8, Sawmill 36, Marketplace 44, Farmers Market 52, Foresters Guild 64, Armory
   68, Stable 72, Miners Guild 92, Library+Shrine 96, Settlers 96, 4 cities by 112.
3. Shorten the horizon in decisions, not in gamma: options / macro actions (one decision per
   production change, hire, tax, Next Turn). 20 turns = 20 decisions, gamma^20 = 0.90. AlphaStar's
   action has a delay head for the same reason (from memory, not searched).
4. Reverse curriculum from a demonstration: Salimans & Chen 2018 reset episodes to states along one
   human run, starting near the end and moving the start back as training succeeds; exponential ->
   quadratic in the gap between rewards. Boss's game has a save per 4 turns (83 saves). Start at
   turn 92 (Settlers due at 96), then 88, 84, ... Needs the runner to start from a save (it did for
   the seed-201 save before --newgame).
5. Keep the clone KL (already in mom_ppo) and the state-only goal reward.

## Proposed reward, all potentials (state-only, cycle-neutral)

- Lateness potential (Boss's "t minus turns"): Phi_late(s) = -lam * sum over milestones g of
  [g not yet met] * max(0, t - T_g), with T_g the turn Boss had it and t in DECISIONS (not turns)
  so stalling the clock does not help. Per decision this pays -lam per unmet late milestone; the
  only way to stop the bleeding is to meet the milestone. Scale lam so one milestone late for the
  whole episode costs about its completion pay (1.0): lam ~ 1/3000 per decision.
- Progress potential: Phi_prog(city) = w * Prod_Accu / cost(cons) when cons is a building the
  city lacks or Settlers, else 0. Pays as production accrues toward a real target within the
  gamma horizon; choosing Housing/Trade Goods drops Phi (cost), switching back refunds (neutral).
  Needs Prod_Accu (+0x5E int16) added to the gc string; needs a check that MoM keeps Prod_Accu
  across a production change (ReMoM MoX/src has no use of the field outside MOM_DAT.h; unverified).
- Completion pays stay as in GOAL_W; the potentials only move credit earlier in time.
- Hack each invites: lateness -> none on state (clock neutral by construction); progress -> pick
  the cheapest missing building forever (Boss's order via T_g counters it); both -> keep STEP_COST.

## Sources

- Ng, Harada, Russell 1999: https://www.cs.utexas.edu/~shivaram/readings/b2hd-NgHR1999.html ; cycle argument restated in https://ar5iv.arxiv.org/html/2208.09570
- Randlov & Alstrom 1998: https://www.Gwern.net/doc/reinforcement-learning/model-free/1998-randlov.pdf
- Specification gaming list: https://deepmind.google/blog/specification-gaming-the-flip-side-of-ai-ingenuity/ ; https://www.lesswrong.com/posts/AanbbjYr5zckMKde7/specification-gaming-examples-in-ai
- AlphaStar z: https://www.nature.com/articles/s41586-019-1724-z ; notes https://cyk1337.github.io/notes/2019/07/21/RL/DRL/Decipher-AlphaStar-on-StarCraft-II
- OpenAI Five gamma anneal: https://openai.com/index/openai-five ; reward table https://gist.github.com/dfarhi/66ec9d760ae0c49a5c492c9fae93984a
- Salimans & Chen 2018: https://arxiv.org/abs/1812.03381 ; https://openai.com/index/learning-montezumas-revenge-from-a-single-demonstration
- Knox et al. 2021/2023 reward (mis)design checks: https://arxiv.org/pdf/2104.13906
- Time limits (Pardo et al. 2018): https://arxiv.org/pdf/1712.00378.pdf ; time-dependent potentials: https://arxiv.org/html/2501.00989v1

## Outcome of the potentials (ppo13-potentials, 2026-12-11)

Both terms implemented as designed and verified on a random policy. PPO from the pay5 clone never opened the Production screen
in 102,400 training decisions or 12,000 eval decisions (screen id 8: pay5 2,599 ticks, ppo12 0, ppo13 0), so prog paid 0.2
over the whole run and no milestone was ever met (building 0). Lesson, consistent with Ng 1999: potential shaping redistributes
credit along trajectories the policy already produces; it cannot create a trajectory the policy never samples. The bottleneck is
the three-press sequence (Change -> row -> OK, about 20 decisions, inside a screen the clone loops on). The literature's answers
are the ones that shorten or seed that sequence: macro actions / options (one decision = one target), or episode starts from
Boss's saves where a target is already set (Salimans & Chen 2018), or demonstrations concentrated on that screen (DQfD-style).

## Outcome of the macro action (ppo14-macro, 2026-12-11)

One decision = one production target (the env presses the screens). Training paid 133 building completions in 102,400 decisions
(ppo13: 0) and the pays rose through the run (18 -> 44 per 20 iterations). Sampled play on three of four held-out worlds: 12-14
buildings by turn 176-203, capital 15-18k, production 27-43. So the diagnosis held: the three-press sequence was the exploration
barrier; once a target is one sample, the potentials and goal pays shape the choice. Open issues: (1) greedy play never picks a
macro (the 37-way macro mass never beats the top field action) - the stochastic policy is the trained object; (2) target thrash
every 1-3 turns (Boss switched only on completion); (3) Settlers built, never settled (no settle macro); (4) more defeats (10 vs 3):
the City screen cancels the garrison's orders, the macro restores Patrol every time, yet worlds 611/612 lose the capital ~turn 50.

## Macro actions, day's end (ppo14-16, 2026-12-11)

Production macro + "one product at a time" (Boss's pattern): sampled play completes 6-12 buildings by turn 100-170 on held-out
worlds (ppo13: 0). Settle macro: verified on Boss's turn-96 save (founded on his square) but never sampled in 307k training
decisions: a 1/38 share of a 10% prior, open a few ticks per turn. Lesson: a macro whose mask opens rarely needs its own prior (or
a rule) or it is never explored; the goal pay (+3 city) is two decisions away (move, then Build turns later). Defeats rose with
building skill (10 -> 21 -> 37 games): the -20 arrives at turn ~60, long after the garrison decisions; a garrison term that pays
while the threat is visible is the missing shaping, in the same potential form.

## Research round two (2026-12-11 evening, Boss's request): multi-step tasks, multi-step rewards, late rewards

Problem taxonomy, matched to the symptoms seen today:

| problem | our symptom | literature | known to work / not |
|---|---|---|---|
| A task is a sequence of presses (temporally extended action) | Change -> row -> OK never completed; settle = select, walk, Build | Options / semi-MDPs (Sutton, Precup & Singh 1999: options interchangeable with primitive actions); TStarBots (Sun et al. 2018: 165 hard-coded macro actions encoding the tech tree, a learned controller over them, beat the cheating built-in SC2 AI); macro-actions extracted from expert demonstrations (Nanjing AAAI-19, order-of-magnitude smaller action space, still effective) | Works. It is what made ppo14 build. The settle macro is the same recipe; it failed on exploration, not on the macro. |
| A macro that is rarely applicable is rarely sampled | settle: 0 uses in 307k decisions; 1/38 of a 10% prior, mask open a few ticks per turn | Action priors (Rosman & Ramamoorthy 2012, 2015: a per-state prior over actions from earlier policies/demonstrations speeds learning; Biza et al. 2021 for large action spaces); SAC-X (Riedmiller et al. 2018: a scheduler executes auxiliary intentions so rare external rewards get observed) | Works: bias the sampling toward the applicable macro when it is applicable. Do not: hope a flat head finds it. |
| Reward many steps after the action | the +3 city comes turns after "move"; -20 defeat 60 turns after the garrison decisions | RUDDER (Arjona-Medina et al. 2019: redistribute the return to the steps that caused it, return-equivalent so optimal policies unchanged; Align-RUDDER uses a few demonstrations to build the redistribution); Hindsight Credit Assignment (Harutyunyan et al. 2019); Synthetic Returns (Raposo et al. 2021: state-to-reward associations across long gaps, Atari Skiing); potential shaping from demonstrations (Brys et al. 2015: demonstrations as a potential, fewer demos, robust to suboptimal ones, faster than HAT) | Works in papers; heavy to implement (LSTM return models). Our potentials are a hand-built redistribution from Boss's game, the Brys 2015 shape. The cheap, known lever is the horizon itself: gamma/lambda (OpenAI Five annealed gamma to a 5-minute half-life). |
| Reward needs several decisions in a row (settle: move then Build) | Build never followed a move | Reverse curricula: Florensa et al. 2017 (start near the goal, move the start back), Backplay (Resnick et al. 2018: start states sampled along one demonstration, window slid backwards; beat shaping and cloning on Pommerman), Salimans & Chen 2018 (Montezuma from one demo) | Works where the environment can start from a chosen state. Ours can: run-og-games.sh --save under the gym Lua, and the Lua's reset returns to that state. Boss's saves every 4 turns are the demonstration. |
| Long games, little progress | CivRealm (ICLR 2024): RL agents fine on mini-games (development, battle, diplomacy), neither RL nor LLM agents progress in the full Freeciv game | | The field has not solved the full 4X game either; the mini-game route (a phase at a time from a save) is what worked there. |

Plan (trial ppo17): (1) settle slot gets its own prior, even odds with everything else when its mask is open (action prior); production
slots keep the 10% group; (2) Backplay: two of four training environments start from Boss's saves (turn_096: Settlers in the
capital; turn_104: Bremen founded, Oxford's Settlers to come) and reset to them every episode; the other two are new games;
(3) garrison potential, Boss's doctrine (units in the capital below a floor of 2, 3 after turn 60, drains like lateness and is
refunded when met) so the defence decision is paid before the capital falls; (4) gamma 0.998, lambda 0.97 (half-life 346
decisions, about 17 turns); max 2,000 decisions per episode (100 turns).

Sources: Sutton, Precup & Singh 1999 https://people.cs.umass.edu/~barto/courses/cs687/Sutton-Precup-Singh-AIJ99.pdf ; TStarBots
https://arxiv.org/pdf/1809.07193 ; RUDDER https://arxiv.org/abs/1806.07857 ; Align-RUDDER https://arxiv.org/pdf/2009.14108 ; HCA
https://arxiv.org/pdf/1912.02503 ; Synthetic Returns https://arxiv.org/pdf/2102.12425 ; SAC-X https://arxiv.org/pdf/1802.10567 ;
Brys et al. 2015 https://ijcai.org/proceedings/2015/472 ; Rosman & Ramamoorthy https://arxiv.org/pdf/2101.04178 (Biza 2021,
citing 2012/2015) ; Florensa 2017 https://arxiv.org/abs/1707.05300 ; Backplay https://arxiv.org/pdf/1807.06919v5 ; CivRealm
https://arxiv.org/html/2401.10568v2

## Outcome of research round two (ppo17-backplay, 2026-12-12 00:25)

Tried: settle action prior, Backplay from Boss's turn 96 / 104 saves, garrison potential, gamma 0.998 / lambda 0.97.
Worked: Backplay as a training ground (3-4 cities per save-start episode; the model picked Boss's own two sites, 36,18 and
40,20, at turns 102 and 107); the longer horizon (greedy play builds for the first time: 60 macro uses, 6-10 buildings per game).
Did not transfer: settling in new games (Settlers set once per game, never presented) because the curriculum began after the
Settlers existed; Backplay's recipe is to slide the start back until the whole chain (order Settlers -> settle) is inside the
episode. Did not work: a fixed garrison floor as a drain (losses unchanged; one world, 612, supplies ~90% of the defeats and now
falls by turn 20); the defence signal must be the visible threat, and one lethal world should not be a quarter of the data.
Engineering lessons: load_state of a save-started game leaves a state that never advances (respawn instead); a macro's inner
ticks overwrite the per-step component log (log episode-total differences); the save's first ticks read junk city counts.

## ppo18 (2026-12-12 07:10): sliding the Backplay window back did not form the chain

Backplay from turn 80 / 88 (Settlers not yet ordered) + visible-threat garrison term, 6 environments, 460k decisions. Greedy play
now builds like sampled play (9/10/5/8 buildings on worlds 600-603) and settles from the turn-96 save, but in no new world and not
from turn 80 did "order Settlers -> settle" appear (Settlers ordered in 1 of 4 new games; at turn 119 from turn 80). The chain
spans 20-40 turns = 400-800 decisions, past the 346-decision half-life, and its first link (choosing Settlers among 30 products)
has no pay of its own; the lateness drain for cities starts at turn 104, too late and too diffuse to point at that link. Backplay's
premise is that the start lands inside the chain; turn 80 lands before it. Next: a Settlers-in-production milestone (Boss: 96), or
Backplay from turn 92 (Settlers already in production). Defence: the within-2-squares threat count was almost never unmet while
capitals fell in 613/614/615 and 602 - the losses need to be read from the combat logs before another reward term.

## Boss's two Settlers goals (ppo19, 2026-12-14)

Goal one (a Settlers produced pays, and is late after turn 96) and goal two (founding bonus by site score, with the best visible
site's score as an input) are auxiliary intentions in the SAC-X sense, taken from Boss's own events (Settlers at 93-96, sites
297/287/201/192). Effect in one run: Settlers ordered in 3 of 4 new sampled games (1 of 4 before), the full order->found chain from
the turn-88 save, 89 Settlers in training. The chain's last links (presented -> walk -> Build) still do not complete inside a
3,000-decision new game: produced Settlers sit in the capital. Next link to pay or prompt: the Settlers presented and sent (the
settle macro's "move to"), e.g. a milestone "Settlers walking by 100", or Backplay from a state with Settlers just produced.
Losses remain the open front: 56 defeats in training, none in the scored sampled games (chance or garrison; one sample).

## ppo20 (2026-12-14 22:15): goals that pay units for leaving the capital raise the defeats unless the garrison term weighs

The "sent" and "explore" pays worked in the save-start games (Boss's opening reproduced to the turn from turn 88) and raised
training defeats to 97: units leave, capitals fall, and the garrison term at 1/1500 per decision per missing unit was 150x too
weak to matter (an empty capital for 100 decisions = -0.07). Lesson: when a goal pays an action whose downside is a potential,
the two scales must be comparable; a potential at the wrong scale is invisible. In new worlds nothing is explored beyond the
capital's sight in 3,000 decisions (21 -> 24-47 squares), so no site is ever visible and settling cannot start; the exploration
goal at 0.02/square (0.1-0.5 per game) did not move the clone's habits. Candidates: a bigger explore weight with the garrison
term now scaled, or a scout macro (one unit, "explore toward the nearest unexplored squares" as the autopilot does).

### Outcome: ppo21 (garrison x20, 2026-12-15 00:20)

GARRISON_W 1/1500 -> 1/75. Training: defeats 97 -> 69, foundings 22 -> 40, the penalty paid per 50 iterations fell from -100 to -34.
New worlds: one capital lost in eight scored games (two under ppo20) but greedy play idles at turn 15-30 with the units still out,
paying -19 to -25 per game: at this scale the penalty is felt in training and paid in scoring, which is the classic shaping
failure mode (Ng 1999: a potential changes the optimal policy not at all, so an unlearned avoidance stays unlearned; the term only
re-ranks what the policy already samples). Next: a mask on the last garrison unit (a constraint, not a pay), or more data.

### Outcome: ppo22 (settler chain potential + per-turn discount, 2026-12-15 01:10)

Both changes in one run (binaryalgorithm's suggestions): Phi = production 1 + alive 2 + walk 2 + found 4 paid as gamma^dturn Phi' -
Phi, gamma 0.99 and lambda 0.9 per game turn, the +2 per Settlers and +1 per Settlers sent removed. Training: 48 defeats (69, 97
before), 13 foundings (40), fewer buildings, slower episodes. Scoring: no Settlers in sampled or save-start play, where the +2 had
produced them in three runs; greedy play lost nothing and founded once in a new world, on a score-21 square. Readings: (1) a
potential spread over stages pays less at the decision that matters (the production order) than a flat +2 at completion did, and
the discount eats the rest: the ordering behaviour was not re-learned; (2) a found stage that is the same on any square plus a
city pay of 3 outweighs a site bonus that is 0 below score 150: the shaping chose the square; (3) two changes in one run cannot be
split. Next: +2 per Settlers back beside the chain; found stage x site score; the discount alone.

### Outcome: ppo23 (found stage x site score, +2 Settlers back, per-turn discount kept; 2026-12-15 08:10)

Training 22 defeats, 12 foundings, 53 Settlers, mean episode turn 45 (ppo20: 79). From turn 88 one game founded the 297 square at
turn 97, the earliest yet, and sent a second Settlers toward a 198 square; new worlds ordered no Settlers in either mode and the
sampled games spent half their decisions flipping the Spellbook. Reading: the per-turn discount (Sutton & Barto's gamma, applied
per game turn as binaryalgorithm suggested) removes the only pressure against in-turn dawdling: nothing inside a turn is
discounted and the step cost is 0.001, so page flips are free and the Done press gains nothing the critic can see. Two runs with
it, two runs without new-world Settlers; the falling defeats are a pace artefact (fewer turns, fewer raids). Verdict: harmful
without an in-turn component. Next: per-decision gamma 0.998 / lambda 0.97 back with the chain, the +2 and the found stage by
site score kept (ppo24), which scores the chain alone against ppo21.

### Outcome: ppo24 (chain + per-decision discount; 2026-12-15 16:00)

One change from ppo21 (the chain, the +2 and the found stage by score, with gamma 0.998 / lambda 0.97 per decision): Settlers
ordering kept (4 of 4 sampled new worlds), 510 buildings against 358, a third of the garrison penalty, both turn-88 games founding
at 97-98. The new failure is the stockpile: greedy play makes 4-7 Settlers per game and holds the capital at 4 population. The +2
is paid on a count that the city raises by itself (it repeats the product), so repeats are paid and the "pay the choice" trap
(Boss, 2026-12-11) is reached through a state count rather than an action. The found stage by score did its part (-0.75 at a
score-34 Build) and the flat +3 city pay undid it. Rule for the ledger: a pay on a count must stop when the count no longer
reflects a decision; pay the first Settlers, not the stockpile; and every founding pay must carry the square's score.
