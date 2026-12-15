# Overnight log, 2026-12-09 -> 10 (Boss asleep; "figure something out and do something useful")

Goal ladder (from the AI wizards on the same maps): second city by turn 25, third by 50, fourth by 100.

## Done before midnight
- Rules read from the ReMoM source (CITYCALC.c production formula, terrain bonuses), the game's data files (BUILDDAT,
  SPELLDAT), the manual and the strategy guide (text pulled from Boss's PDF parser into experiments/knowledge/docs/).
  Digest: experiments/knowledge/mom-rules.md.
- Sawmill round (experiments/runs/sawmill-round): Settlers-first vs Sawmill-first, 8 worlds, 60 turns. Result above in
  mom-rules.md: both starved by the food rule; Sawmill first = production 3 instead of 2, second city 17 turns later.
- The recorder now logs the spell being cast (mom-record.lua cast_spell etc.); Boss's 2026-12-08 saves show Sprites at
  turn 80 and Guardian Spirit at turn 304; his Magic Spirits finish between autosaves.
- Round 2 (experiments/runs/round2): five build orders to turn 100 (A Settlers-first, B Sawmill-first, C Sawmill-Granary-
  Settlers, D Settlers-first capped at 2 cities, E the autopilot default). summary.tsv when done.
- Round 2 result (22:15): see mom-rules.md "Round 2". Settlers back to back starves the capital (pop 3-4, production
  2-3 for 100 turns); one Settlers then build (D) gives production 11 and 329 gold by turn 100 but only 2 cities.
  Next: round 3 = grow first, then expand (Settlers gated on capital size / turn).
- 22:15: round 3 launched (experiments/runs/round3: F/G/H pop gate 6/5/7 with Sawmill,Granary,Settlers; J Granary first). Pop gate = new OG_STYLE_SETTLERS_MIN_POP in og-autopilot.lua.
- 22:20: difficulty table found (strategy guide p412): on Normal the AI has 150% growth and 150% production/gold/food/mana; the ladder is a 1.5x-economy pace.
- 22:19: round 3 done; grow-first gates delay the 2nd city to 43-68 and bank unused gold. Next: round 4 = early Settlers + Granary, no mercenary hiring (food), buying if the autopilot has it.
- 22:25: round 4 done (buying never fired: Buy button needs the full price in gold); farmer trim implemented and verified (farmers 3->2 after the Granary, production +1-2); round 5 launched (Granary-first + trim, gates 4/5, three orders).
- 22:27: round 5 done; R (Granary, Settlers at 4k+, trim) is the best ladder: 2nd 26, 3rd 48.5, 4th 50.5 (2/8), 2.62 cities mean. Round 6 launched: R with cap 8, R gate 5, R on Easy and Hard (+ the AI pace per difficulty).
- 22:29: round 6 done; R matches the AI wizards' pace at Easy (same rules) and their median turns at Normal. Round 7 launched: lean gold-aware lists.
- 22:31: round 7 done; lean list = R; Marketplace-first trades 12 turns of the ladder for 170 gold. Night's work closed; morning report at experiments/knowledge/morning-report-2026-12-10.md. No DOSBox running.
