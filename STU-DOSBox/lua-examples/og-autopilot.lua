-- og-autopilot.lua -- play OG Master of Magic (WIZARDS.EXE) unattended for N
-- turns and log the game state every turn.
--
-- Launch WIZARDS.EXE directly (the Continue path: it loads SAVE9.GAM and lands
-- on the overland). Every policy tick the script reads the game's own input-
-- field table (p_fields / fields_count: the rectangles and hotkeys the game
-- will accept right now) and acts on it:
--   combat panel (S/W/D/A/F buttons)  -> 'a'  Auto combat
--   overland with an active unit      -> 'd'  Done, next unit
--   overland, nothing pending         -> 'n'  Next Turn
--   a choice dialog (>= 2 regions)    -> click the first region (e.g. research pick)
--   any other pop-up with buttons     -> click the first button
--   nothing registered for a while    -> esc / enter / space (press-any-key screens)
-- Every distinct field signature is written once to signatures.log with what
-- the policy did: that file is the seed of the input catalogue.
--
-- Output (in OG_OUT): turns.tsv (one row per turn, all players; Boss: TSV), game.tsv + wizards.tsv (setup), combat.tsv, signatures.log,
-- actions.hms + aliases.fwv (every action as a DeMoM Automation Driver scenario,
-- synchronised on wait_turn / wait_field so DeMoM can replay the same game),
-- saves/turn_NNN.GAM (the OG's own per-turn autosave, kept per turn), and
-- "[LUA] [OG] ..." lines on stderr.
--
-- Env (all optional):
--   OG_TURNS      turns to play (default 20)
--   OG_OUT        output directory (default ".")
--   OG_MOM_DIR    the mounted MoM folder (where SAVE9.GAM lands); enables saves/
--   OG_FF         1 = DOSBox fast-forward on (default 1)
--   OG_TAP_TICKS  policy cadence in 100 ms ticks (default 2)
--   OG_MAX_TICKS  safety cap in ticks (default 36000 = 1 h emulated time)
--
-- Play style (OG_STYLE=passive is the original "press Next Turn" behaviour):
--   OG_STYLE            passive | basic (default passive)
--   OG_STYLE_BUILD      production priority, comma list of names (buildings as in
--                       e_BUILDING_TYPE without the bt_ prefix, plus Settlers and
--                       Unit = any military unit); default see STYLE_BUILD_DEFAULT
--   OG_STYLE_MAX_CITIES no Settlers once the human owns this many cities (default 5)
--   OG_STYLE_SETTLE_STEPS squares a settler walks before giving up for the turn (default 3)
--   OG_STYLE_HIRE       1 = accept hero/mercenary offers (first button), 0 = refuse (default 1)

local H = {}   -- helper functions live here: the main chunk was at Lua's 200-local limit (MAXVARS)   /* CLAUDE */
local TURNS     = tonumber(os.getenv("OG_TURNS") or "20")
local OUT       = os.getenv("OG_OUT") or "."
local MOM_DIR   = os.getenv("OG_MOM_DIR")
local SAVE_SIZE = 123300      -- every MoM 1.31 SAVEn.GAM
local SAVE_TURN = 0x09E4      -- _turn inside the save (LOADSAVE.c write order)
local FF        = (os.getenv("OG_FF") or "1") ~= "0"
local TAP       = tonumber(os.getenv("OG_TAP_TICKS") or "2")
local REC       = { on = (os.getenv("OG_RECORD") or "0") ~= "0", f = nil, obs = nil, act = nil, mx = nil, my = nil, n = 0, ff = nil, sigs = {}, nsig = 0 }   -- OG_RECORD=1: session.txt in mom-record.lua's format (teacher data for session_dataset.py / mom_bc.py)   /* CLAUDE */
local TURNS_FOR_CAP = tonumber(os.getenv("OG_TURNS") or "20")
-- Boss: fail fast. og_style20 ran 29 ticks/turn on average, 275 at worst, so the
-- default cap is 60 ticks per turn plus a 300-tick start; extend with OG_MAX_TICKS.   /* CLAUDE */
local MAX_TICKS = tonumber(os.getenv("OG_MAX_TICKS") or tostring(TURNS_FOR_CAP * 100 + 300))   -- 100/turn: late-game turns cost ~80 ticks (exp4 seed hit the 60/turn cap at turn 315)   /* CLAUDE */

-- WZD DGROUP offsets (og_sort_trace.h OG_WZD_*; mom-gym-env.lua; ReMoM Fields.c:73)
local OFF = {
	turn = 0xBD90, units_n = 0xBD92, cities_n = 0xBD94, num_players = 0xBD9C,
	players = 0x9ECA, player_size = 0x4C8,                 -- s_WIZARD[6], DGROUP-resident
	p_name = 0x01, p_fame = 0x24, p_mana = 0x25C, p_gold = 0x356, p_tax = 0x58,   -- s_WIZARD.tax_rate (MOM_DAT.h:1484; Boss: Advisors -> Tax Rate)   /* CLAUDE */
	p_casting = 0x52,                                        -- s_WIZARD.casting_spell_idx (MOM_DAT.h:1481); 214 = Spell Of Return = banished   /* CLAUDE */
	cities_ptr = 0x9CBC, city_size = 114, city_owner = 0x12, -- far ptr -> s_CITY[]
	units_ptr = 0x9EC2, unit_size = 32, unit_owner = 0x03,   -- far ptr -> s_UNIT[]
	fields_count = 0xE8A2, fields_ptr = 0xE8AC, field_size = 38,
	-- Boss (MOM_DAT.h s_LAIR/s_NODE/s_TOWER; wizards_map.tsv): far ptrs like _UNITS   /* CLAUDE */
	lairs_ptr = 0x9CC0, lair_size = 24, lairs_n = 102,       -- +0 wx +1 wy +2 wp +3 intact +4 type
	towers_ptr = 0x9CC4, tower_size = 4, towers_n = 6,       -- +0 wx +1 wy (both planes)
	nodes_ptr = 0x9CCC, node_size = 48, nodes_n = 30,        -- +0 wx +1 wy +2 wp
	all_units_moved = 0x9444,
	dipl_order = 0xC3EC, dipl_flag = 0xC3EE,
	auto_combat = 0xC432,                                    -- _auto_combat_flag int16 (Boss: Combat.c ~738; 0 off, 1 on; stale after a battle)
	combat_turn = 0xC51C,                                    -- _combat_turn int16 (Boss: 0 at battle start, +1 per battle turn, stale after)                 -- m_IDK_diplomatic_order / _flag (IDA map; Boss: 0 greeting, 2 proposal, 6 statement)
	stack_count = 0x999C, stack_base = 0x999E,
	world_maps = 0x9CDC,                                     -- far ptr -> int16 world_map[2][40][60] (Boss)
	city_size_b = 0x13, u_mutations = 0x17,                  -- s_CITY size; s_UNIT mutations (UM_UNDEAD 0x20)               -- _unit_stack_count, _unit_stack (s_STACK {unit_idx, active} x 9)                                -- int16; the Next Turn field exists only when TRUE
	u_finished = 0x07, u_moves2 = 0x08, u_dst_wx = 0x09, u_dst_wy = 0x0A, u_status = 0x0B,   -- s_UNIT
	u_level = 0x0C, u_xp = 0x0E, u_damage = 0x11, u_ench = 0x18, u_hero = 0x06,              -- s_UNIT (MOM_DAT.h:1854)   /* CLAUDE */
	-- combat (MoM-dseg-layout.csv; s_BATTLE_UNIT MOM_DAT.h:1891, 110 bytes)   /* CLAUDE */
	battle_units_ptr = 0x922A, bu_size = 110, combat_units_n = 0xC588,
	combat_attacker = 0xC586, combat_defender = 0xC584, combat_wx = 0xC480, combat_wy = 0xC47E,
	combat_environ = 0x9284, combat_city_name = 0xC40A, combat_walls = 0xC8B4, combat_wp = 0xC47C,
	-- game settings (mom-gym-env.lua SCALARS) and s_WIZARD context (MOM_DAT.h:1453, s_WIZ_DIPL at +0x128: 1360)   /* CLAUDE */
	game_difficulty = 0xBD96, game_magic = 0xBD98, game_landsize = 0xBD9A,
	p_race = 0x15, p_banner = 0x16, p_personality = 0x18, p_objective = 0x1A, p_spellranks = 0x5A, p_skill = 0x56, p_defeated = 0x354,
	p_dipl_rel = 0x128 + 0x2A, p_dipl_status = 0x128 + 0x30, p_dipl_contact = 0x128 + 0x60, p_dipl_hidden = 0x128 + 0x78, p_hostility = 0x49E,
}
local STACK = { count = 0x999C, base = 0x999E, rec = 4 }   -- _unit_stack: s_STACK { unit_idx, active } x 9
local MAX_PLAYERS = 6

-- ------------------------------------------------------------ play style ----
local STYLE         = os.getenv("OG_STYLE") or "passive"
local STYLE_BUILD_DEFAULT = "Unit,Granary,BuildersHall,Smithy,Barracks,Unit,Settlers,Marketplace,FarmersMarket,Sawmill,Library,Shrine,CityWalls,Unit,Housing"   -- Unit first while the garrison is short (Boss: basic defends itself)   /* CLAUDE */
local STYLE_BUILD   = os.getenv("OG_STYLE_BUILD") or STYLE_BUILD_DEFAULT
local STYLE_MAX_CITIES = tonumber(os.getenv("OG_STYLE_MAX_CITIES") or "5")
local STYLE_SETTLE_STEPS = tonumber(os.getenv("OG_STYLE_SETTLE_STEPS") or "4")  -- Map_Square_Survey: no city within distance 3
local STYLE_HIRE    = (os.getenv("OG_STYLE_HIRE") or "1") ~= "0"
local STYLE_ESCORT = tonumber(os.getenv("OG_STYLE_ESCORT") or "2")     -- units that leave the city with a settler (Boss: escort)   /* CLAUDE */
local STYLE_GARRISON = tonumber(os.getenv("OG_STYLE_GARRISON") or "4")   -- "Unit" applies while a city holds fewer units (4: Boss, basic defends itself)   /* CLAUDE */
local STYLE_HOME_MIN = tonumber(os.getenv("OG_STYLE_HOME_MIN") or "2")   -- units an escort must leave behind in the city   /* CLAUDE */
local STYLE_ESCORT_PICK = os.getenv("OG_STYLE_ESCORT_PICK") or "first"   -- "strong": escorts are the strongest class / highest level in the city (Boss 2026-12-03)   /* CLAUDE */
local FOOD = {                                                            -- food gates, one table (main chunk at Lua's 200-local limit)   /* CLAUDE */
	settlers = (os.getenv("OG_STYLE_SETTLERS_FOOD") or "0") ~= "0",         -- no Settlers while total food <= 0 (they starve in the city)
	units    = (os.getenv("OG_STYLE_UNITS_FOOD") or "0") ~= "0",            -- no Unit built or bought while total food <= 0, garrison floor excepted (exp11: garrisons of 8 starve a unit a turn)
	ok       = true,                                                        -- total food > 0, refreshed each turn from food_total()
}
local STYLE_GOLD_MIN = tonumber(os.getenv("OG_STYLE_GOLD_MIN") or "0") or 0   -- >0: no Unit/Settlers while gold < this or gold fell since last turn (exp7: settlers vanish at 0 gold)   /* CLAUDE */
local gold_ok, last_gold = true, nil                                       -- refreshed each turn; gold gate state   /* CLAUDE */
local STYLE_GOLD_FALL = os.getenv("OG_STYLE_GOLD_FALL") or "1"            -- "1": gate also closes while gold falls (exp8 rule); "2x": only while gold < 2*MIN; "0": reserve only   /* CLAUDE */
local STYLE_GARRISON_FLOOR = tonumber(os.getenv("OG_STYLE_GARRISON_FLOOR") or "0") or 0   -- >0: a city with fewer units than this builds a Unit even while the gold gate is closed (exp8: capitals lost with 1 defender while the gate was shut)   /* CLAUDE */
local STYLE_REVIEW   = tonumber(os.getenv("OG_STYLE_REVIEW") or "12")    -- re-choose a city's production every N turns
local last_managed   = {}                                                -- city idx -> turn of the last production choice
local review_garrison = 0                                                -- garrison of the city under review (for want_item)
local review_pop = 0                                                     -- /* CLAUDE 2026-12-09 */ population (thousands) of the city under review
local STYLE_SETTLERS_MIN_POP = tonumber(os.getenv("OG_STYLE_SETTLERS_MIN_POP") or "0") or 0   -- /* CLAUDE 2026-12-09 */ no Settlers from a city below this size (round 2: back-to-back Settlers keep a capital at 3-4k for 100 turns)
-- e_BUILDING_TYPE (MOM_DAT.h); production items >= 100 are units (type + 100)
local BUILDING_ID = {
	TradeGoods = 1, Housing = 2, Barracks = 3, Armory = 4, FightersGuild = 5, ArmorersGuild = 6,
	WarCollege = 7, Smithy = 8, Stable = 9, AnimistsGuild = 10, FantasticStable = 11,
	ShipWrightsGuild = 12, ShipYard = 13, MaritimeGuild = 14, Sawmill = 15, Library = 16,
	SagesGuild = 17, Oracle = 18, AlchemistsGuild = 19, University = 20, WizardsGuild = 21,
	Shrine = 22, Temple = 23, Parthenon = 24, Cathedral = 25, Marketplace = 26, Bank = 27,
	MerchantsGuild = 28, Granary = 29, FarmersMarket = 30, ForestersGuild = 31,
	BuildersHall = 32, MechaniciansGuild = 33, MinersGuild = 34, CityWalls = 35,
}
-- ut_*Settlers (UNITTYPE.h); ids 35..38 are the standard (ship/engine) units
local SETTLER_TYPES = { [44]=1,[53]=1,[62]=1,[73]=1,[82]=1,[87]=1,[93]=1,[100]=1,[111]=1,[118]=1,[125]=1,[132]=1,[145]=1,[151]=1 }
local UNIT_NAME = { [0]="Dwarf", [1]="Barbarian", [2]="Sage", [3]="Dervish", [4]="Beastmaster", [5]="Bard", [6]="OrcWarrior", [7]="Healer", [8]="Huntress", [9]="Thief", [10]="Druid", [11]="War_Monk", [12]="WarriorMage", [13]="Magician", [14]="Assassin", [15]="WindMage", [16]="Ranger", [17]="Draconian", [18]="Witch", [19]="GoldenOne", [20]="Ninja", [21]="Rogue", [22]="Amazon", [23]="Warlock", [24]="Unknown", [25]="Illusionist", [26]="Swordsman", [27]="Priestess", [28]="Paladin", [29]="BlackKnight", [30]="ElvenArcher", [31]="Knight", [32]="Necromancer", [33]="ChaosWarrior", [34]="Chosen", [35]="Trireme", [36]="Galley", [37]="Catapult", [38]="Warship", [39]="BarbSpearmen", [40]="BarbSwordsmen", [41]="BarbBowmen", [42]="BarbCavalry", [43]="BarbShaman", [44]="BarbSettlers", [45]="Berserkers", [46]="BeastSpearmen", [47]="BeastSwordsmen", [48]="BeastHalberdiers", [49]="BeastBowmen", [50]="BeastPriests", [51]="BeastMagicians", [52]="BeastEngineers", [53]="BeastSettlers", [54]="Centaurs", [55]="Manticores", [56]="Minotaurs", [57]="DrowSpearmen", [58]="DrowSwordsmen", [59]="DrowHalberdiers", [60]="DrowCavalry", [61]="DrowPriests", [62]="DrowSettlers", [63]="Nightblades", [64]="Warlocks", [65]="Nightmares", [66]="DracSpearmen", [67]="DracSwordsmen", [68]="DracHalberdiers", [69]="DracBowmen", [70]="DracShaman", [71]="DracMagicians", [72]="DracEngineers", [73]="DracSettlers", [74]="DoomDrakes", [75]="AirShip", [76]="DwarfSwordsmen", [77]="DwarfHalberdiers", [78]="DwarfEngineers", [79]="Hammerhands", [80]="SteamCannon", [81]="Golem", [82]="DwarfSettlers", [83]="GnollSpearmen", [84]="GnollSwordsmen", [85]="GnollHalberdiers", [86]="GnollBowmen", [87]="GnollSettlers", [88]="WolfRiders", [89]="HflngSpearmen", [90]="HflngSwordsmen", [91]="HflngBowmen", [92]="HflngShaman", [93]="HflngSettlers", [94]="Slingers", [95]="HElfSpearmen", [96]="HElfSwordsmen", [97]="HElfHalberdiers", [98]="HElfCavalry", [99]="HElfMagicians", [100]="HElfSettlers", [101]="Longbowmen", [102]="ElvenLords", [103]="Pegasai", [104]="HMenSpearmen", [105]="HMenSwordsmen", [106]="HMenBowmen", [107]="HMenCavalry", [108]="HMenPriests", [109]="HMenMagicians", [110]="HMenEngineers", [111]="HMenSettlers", [112]="HMenPikemen", [113]="Paladins", [114]="KlckSpearmen", [115]="KlckSwordsmen", [116]="KlckHalberdiers", [117]="Klck_Engineers", [118]="KlckSettlers", [119]="StagBeetle", [120]="LizSpearmen", [121]="LizSwordsmen", [122]="LizHalberdiers", [123]="Javelineers", [124]="LizShaman", [125]="LizSettlers", [126]="DragonTurtle", [127]="NmdSpearmen", [128]="NmdSwordsmen", [129]="NmdBowmen", [130]="NmdPriests", [131]="NmdMagicians", [132]="NmdSettlers", [133]="Horsebowmen", [134]="NmdPikemen", [135]="Rangers", [136]="Griffins", [137]="OrcSpearmen", [138]="OrcSwordsmen", [139]="OrcHalberdiers", [140]="OrcBowmen", [141]="OrcCavalry", [142]="OrcShaman", [143]="OrcMagicians", [144]="OrcEngineers", [145]="OrcSettlers", [146]="WyvernRiders", [147]="TrlSpearmen", [148]="TrlSwordsmen", [149]="TrlHalberdiers", [150]="TrollShaman", [151]="TrlSettlers", [152]="WarTrolls", [153]="WarMammoths", [154]="Magic_Spirit", [155]="Hell_Hounds", [156]="Gargoyles", [157]="Fire_Giant", [158]="Fire_Elemental", [159]="Chaos_Spawn", [160]="Chimera", [161]="Doom_Bat", [162]="Efreet", [163]="Hydra", [164]="Great_Drake", [165]="Skeletons", [166]="Ghouls", [167]="Night_Stalker", [168]="Werewolves", [169]="Demon", [170]="Wraiths", [171]="Shadow_Demons", [172]="Death_Knights", [173]="Demon_Lord", [174]="Zombies", [175]="Unicorns", [176]="Guardian_Spirit", [177]="Angel", [178]="Arch_Angel", [179]="War_Bears", [180]="Sprites", [181]="Cockatrices", [182]="Basilisk", [183]="Giant_Spiders", [184]="Stone_Giant", [185]="Colossus", [186]="Gorgons", [187]="Earth_Elemental", [188]="Behemoth", [189]="Great_Wyrm", [190]="Floating_Island", [191]="Phantom_Beast", [192]="Phantom_Warriors", [193]="Storm_Giant", [194]="Air_Elemental", [195]="Djinn", [196]="Sky_Drake", [197]="Nagas" }
-- Garrison strength class of a race's unit (ReMoM UNITTYPE.h names): 1 spearmen, 2 bowmen/slingers,
-- 3 swordsmen, 4 cavalry, 5 halberdiers/pikemen, 6 elites. OG_STYLE_UNIT=strong prefers the highest
-- class <= OG_STYLE_UNIT_MAX among the rows offered; "first" (the old behaviour) takes the first row.   /* CLAUDE */
local UNIT_TIER = { [39]=1, [40]=3, [41]=2, [42]=4, [45]=6, [46]=1, [47]=3, [48]=5, [49]=2, [54]=4, [55]=6, [56]=6, [57]=1, [58]=3, [59]=5, [60]=4, [63]=6, [64]=6, [65]=6, [66]=1, [67]=3, [68]=5, [69]=2, [74]=6, [76]=3, [77]=5, [79]=6, [81]=6, [83]=1, [84]=3, [85]=5, [86]=2, [88]=4, [89]=1, [90]=3, [91]=2, [94]=2, [95]=1, [96]=3, [97]=5, [98]=4, [101]=2, [102]=6, [103]=6, [104]=1, [105]=3, [106]=2, [107]=4, [112]=5, [113]=6, [114]=1, [115]=3, [116]=5, [119]=6, [120]=1, [121]=3, [122]=5, [123]=2, [126]=6, [127]=1, [128]=3, [129]=2, [133]=2, [134]=5, [135]=6, [137]=1, [138]=3, [139]=5, [140]=2, [141]=4, [147]=1, [148]=3, [149]=5, [152]=6, [153]=6 }
local STYLE_UNIT = os.getenv("OG_STYLE_UNIT") or "first"
local STYLE_UNIT_MAX = tonumber(os.getenv("OG_STYLE_UNIT_MAX") or "5")
local PROD = { count = 0xC000, indexes_near = 0xBFF8 }  -- ProdScr globals (WZD DGROUP): build_table_field_count, product_indexes (near ptr, found by probe: -> DC48)
local MAP  = { grid_x = 0xBD8A, grid_y = 0xBD88,   -- _map_x / _map_y: the overland view origin (Surveyor.c:469; y verified at runtime, dseg csv says BD86)
               cols = 12, rows = 10, tw = 20, th = 18, x0 = 0, y0 = 20, world_w = 60 }
local MOVE_KEYS = { "right", "down", "left", "up" }     -- east, south, west, north (arrow keys = ST_KEY_*, NumLock-proof)   /* CLAUDE */
local human_cities  = 1
local settle_moves  = {}                                -- "turn:unit" -> moves issued
local style_log     = {}                                -- what the style did this turn
local city_task     = nil                               -- { city=idx, stage="open"|"pick"|"ok", since=tick }
local BUY = { min = tonumber(os.getenv("OG_STYLE_BUY_MIN") or ""), task = nil, turn = nil, count = 0, spent = 0 }   -- OG_STYLE_BUY_MIN: buy the first own city's production each turn while gold >= min (exp10: 300-700 gold idle)   /* CLAUDE */
local TAX = { want = tonumber(os.getenv("OG_STYLE_TAX") or ""), task = nil, tries = 0, logged = false }   -- OG_STYLE_TAX 0..6: tax_rate row to set once (F7; probe-tax.lua); one table: the main chunk is at Lua's 200-local limit   /* CLAUDE */
local BOSS = {   -- exp36 Boss-style switches: hypotheses from the recorded play-through of 2026-12-08, not rules (Boss)   /* CLAUDE */
	min_turn = tonumber(os.getenv("OG_STYLE_SETTLERS_MIN_TURN") or "0") or 0,   -- no Settlers item before this turn (Boss: one city until turn 102)
	wave = tonumber(os.getenv("OG_STYLE_SETTLER_WAVE") or "0") or 0,            -- settlers wait in their city until this many exist (Boss: waves of three)
	wave_open = false,
	tax_sched = {},                                                               -- OG_STYLE_TAX_SCHEDULE "1@0,3@60,4@136" = rate@turn (Boss: 2 -> 1 -> 3 -> 4)
	patrol = (os.getenv("OG_STYLE_GARRISON_PATROL") or "0") ~= "0",            -- Patrol instead of Done for a stack standing in an own city (Boss: 71 Patrol presses)
	turn_seen = -1, cur_turn = 0,
}
for r, t in (os.getenv("OG_STYLE_TAX_SCHEDULE") or ""):gmatch("(%d+)@(%d+)") do BOSS.tax_sched[#BOSS.tax_sched + 1] = { rate = tonumber(r), turn = tonumber(t) } end   -- CLAUDE
local prod_row_clicked = false                          -- production screen: row chosen, OK is next
local raze_prompt_seen = false                          -- Raze_City_Prompt answered (log once per prompt)   /* CLAUDE */
local dipl_orders_logged = {}                           -- diplomacy order code -> field list logged   /* CLAUDE */
local items_drop_tries = 0                              -- Item_Screen: vault-slot clicks made for the cursor item   /* CLAUDE */
local confirm_no_logged = false                         -- generic Confirmation_Box answered N (log once per turn)   /* CLAUDE */
local banishments   = 0                                 -- resign boxes answered No (capital lost, played on)   /* CLAUDE */
local combat_seq, combat_on, combat_last_tick, combat_start_tick = 0, false, 0, 0   -- combat log state (declared early: track_settlers reads combat_seq)   /* CLAUDE */
local captures      = 0                                 -- cities kept after a Raze_City_Prompt   /* CLAUDE */
local settlers_built, settlers_founded, settlers_lost, first_found_turn = 0, 0, 0, -1   -- declared here: finish() precedes track_settlers()   /* CLAUDE */
local track_settlers_prev, track_cities_prev, track_captures_prev = nil, 0, 0
local managed       = {}                                -- city idx -> true (this turn)
local IDLE_PRODUCTION = { [0] = true, [1] = true, [2] = true } -- none / Trade Goods / Housing

function H.s16(v) if v >= 0x8000 then return v - 0x10000 end return v end
function H.s8b(v) if v >= 0x80 then return v - 256 end return v end   -- signed byte (declared early: used by the settler and combat logs)   /* CLAUDE */
function H.read_str(seg, off, n)
	local t = {}
	for i = 0, n - 1 do
		local c = dosbox.readb(seg, off + i)
		if c == 0 then break end
		t[#t + 1] = (c >= 32 and c < 127) and string.char(c) or "."
	end
	return table.concat(t)
end
function H.dgroup_ok(ds) return H.read_str(ds, 0x0004, 7) == "Borland" end
function H.read_far(dg, off) return dosbox.readw(dg, off + 2), dosbox.readw(dg, off) end
-- The runner's line filter cuts a log line at the next '[', so messages use braces.   /* CLAUDE */
function H.log(fmt, ...) dosbox.log("[OG] " .. (string.format(fmt, ...):gsub("%[", "{"):gsub("%]", "}"))) end

dosbox.track_screen(true)
H.log("autopilot online: turns=%d ff=%s tap=%d out=%s", TURNS, tostring(FF), TAP, OUT)

local dg            = nil
local tick          = 0
local start_turn, last_turn, turns_done = nil, nil, 0
local t0, w0        = nil, nil
local finished      = false
local click_held    = 0       -- ticks left before the mouse button is released   /* CLAUDE */
local idle_ticks    = 0
local auto_cooldown = 0
local combat_auto_tick = nil   -- tick of the last Auto click (spacing while the flag is still 0)   /* CLAUDE */
local last_cturn, last_cturn_tick = nil, 0
local hall_of_fame_seen = false   -- the defeat path shows HallOfFame before WIZARDS.EXE exits   /* CLAUDE */   -- _combat_turn and the tick it last changed   /* CLAUDE */
local combat_active_tick = 0   -- last tick a combat screen was still changing (stall watchdog hold-off)   /* CLAUDE */
local last_action   = "none"
local signatures    = {}
local csv, sigf     = nil, nil
local prev_sig, sig_streak, explore_idx = nil, 0, 0   -- stuck-state explorer
local OVERLAND_ID   = 5
local shots         = 0                                -- screenshots taken (one per new signature)
local hms, aliasf   = nil, nil                         -- actions.hms / aliases.fwv
local aliases       = {}
local save_pending  = false                            -- a per-turn autosave still to capture
local finish_wait_from = nil                           -- tick when the end-of-run save wait began
local quicksaved    = {}                               -- turn -> true once F10 was pressed on it
local PROBE_PROD    = os.getenv("OG_PROBE_PROD") ~= nil -- one-off: locate product_indexes
local prod_probed   = false

-- ------------------------------------------------------- scenario writer ----
function H.hms_line(s) if hms then hms:write(s .. "\n"); hms:flush() end end
function H.alias_for(f)
	local name = string.format("OG.f%d_%d_%d_%d", f.x1, f.y1, f.x2, f.y2)
	if not aliases[name] then
		aliases[name] = true
		if aliasf then
			aliasf:write(string.format("%-28s %3d %3d\n", name,
				math.floor((f.x1 + f.x2) / 2), math.floor((f.y1 + f.y2) / 2)))
			aliasf:flush()
		end
	end
	return name
end
-- One action for the Automation Driver: a short pause (the OG cadence), then,
-- when the action depends on a field being present, wait for it, then act.
function H.hms_action(cmd, f)
	REC.act = cmd                                            -- recorder: act= of this tick   /* CLAUDE */
	H.hms_line("wait 4f")
	if f then H.hms_line("wait_field " .. H.alias_for(f) .. " 3s") end
	H.hms_line(cmd)
end

-- ---------------------------------------------------------------- state ----
function H.count_owned(ptr_off, n_off, rec, owner_off)
	local seg, off = H.read_far(dg, ptr_off)
	local n = dosbox.readw(dg, n_off)
	local per = {}
	for i = 0, MAX_PLAYERS - 1 do per[i] = 0 end
	if n > 0 and n < 2000 then
		for i = 0, n - 1 do
			local o = dosbox.readb(seg, off + i * rec + owner_off)
			if o < MAX_PLAYERS then per[o] = per[o] + 1 end
		end
	end
	return per, n
end

function H.state_row(turn)
	local np = dosbox.readw(dg, OFF.num_players)
	local cities = H.count_owned(OFF.cities_ptr, OFF.cities_n, OFF.city_size, OFF.city_owner)
	local units  = H.count_owned(OFF.units_ptr,  OFF.units_n,  OFF.unit_size,  OFF.unit_owner)
	local cols = { turn, tick, os.time() - w0, string.format("%.2f", os.clock() - t0), np }
	for p = 0, MAX_PLAYERS - 1 do
		local b = OFF.players + p * OFF.player_size
		if p < np then
			cols[#cols + 1] = H.read_str(dg, b + OFF.p_name, 20)
			cols[#cols + 1] = dosbox.readw(dg, b + OFF.p_gold)
			cols[#cols + 1] = dosbox.readw(dg, b + OFF.p_mana)
			cols[#cols + 1] = dosbox.readw(dg, b + OFF.p_fame)
			cols[#cols + 1] = cities[p]
			cols[#cols + 1] = units[p]
		else
			for _ = 1, 6 do cols[#cols + 1] = "" end
		end
	end
	return cols, cities, units
end

-- The game's setup, for logs that must compare across games (Boss): game.tsv (key/value) and
-- wizards.tsv (one row per wizard: race, personality, objective, books...).   /* CLAUDE */
local STYLE_ENV = { "OG_STYLE", "OG_STYLE_BUILD", "OG_STYLE_GARRISON", "OG_STYLE_ESCORT", "OG_STYLE_HOME_MIN", "OG_STYLE_UNIT",
	"OG_STYLE_UNIT_MAX", "OG_STYLE_MAX_CITIES", "OG_STYLE_HIRE", "OG_STYLE_REVIEW", "OG_STYLE_SETTLE_STEPS", "OG_STYLE_ESCORT_PICK", "OG_STYLE_SETTLERS_FOOD", "OG_STYLE_SETTLERS_MIN_TURN", "OG_STYLE_SETTLERS_MIN_POP", "OG_STYLE_FARMER_TRIM", "OG_STYLE_FARMER_TRIM_KEEP", "OG_STYLE_SITE", "OG_STYLE_SURVEY_W", "OG_STYLE_SURVEY_R", "OG_STYLE_EXPLORE", "OG_STYLE_EXPLORE_UNITS", "OG_STYLE_EXPLORE_KEEP", "OG_STYLE_EXPLORE_NEAR", "OG_STYLE_CAST_SPIRIT", "OG_STYLE_FINISH", "OG_STYLE_SETTLER_WAVE", "OG_STYLE_TAX_SCHEDULE", "OG_STYLE_GARRISON_PATROL", "OG_STYLE_GOLD_MIN", "OG_STYLE_GOLD_FALL", "OG_STYLE_GARRISON_FLOOR", "OG_STYLE_TAX", "OG_STYLE_BUY_MIN", "OG_STYLE_UNITS_FOOD", "OG_STYLE_GARRISON_LATE", "OG_STYLE_SITE_D", "OG_STYLE_SITE_T", "OG_STYLE_ESCORT_RULE", "OG_STYLE_ESCORT_MAX", "OG_STYLE_BUILD_COLONY", "OG_STYLE_REINFORCE", "OG_STYLE_REINFORCE_MIN", "OG_STYLE_REINFORCE_KEEP", "OG_STYLE_SCOUT", "OG_STYLE_SCOUT_TARGETS", "OG_STYLE_CLEAR", "OG_STYLE_CLEAR_PARTY", "OG_STYLE_CLEAR_KEEP", "OG_STYLE_CLEAR_TARGETS", "OG_STYLE_CLEAR_AVOID", "OG_STYLE_RAZE", "OG_STYLE_LAIR_PRIOR",
	"OG_FORCE_SEED", "OG_TURNS", "OG_MAX_TICKS", "OG_OUT" }
function H.write_game_info()
	local g = io.open(OUT .. "/game.tsv", "w")
	if g then
		g:write("key\tvalue\n")
		for _, k in ipairs(STYLE_ENV) do g:write(k .. "\t" .. tostring(os.getenv(k) or "") .. "\n") end
		g:write(string.format("difficulty\t%d\nmagic\t%d\nlandsize\t%d\nnum_players\t%d\nstart_turn\t%d\ntax_rate\t%d\n",
			H.s16(dosbox.readw(dg, OFF.game_difficulty)), H.s16(dosbox.readw(dg, OFF.game_magic)), H.s16(dosbox.readw(dg, OFF.game_landsize)),
			dosbox.readw(dg, OFF.num_players), H.s16(dosbox.readw(dg, OFF.turn)), dosbox.readw(dg, OFF.players + OFF.p_tax)))   -- tax_rate index (tax_unrest_pct_table[7])   /* CLAUDE */
		local cx, cy = H.human_capital()                                   -- Boss: luck of the draw, measured   /* CLAUDE */
		if cx then
			local dn, dw, dl = H.threat_dist(cx, cy, 0)
			g:write(string.format("capital\t%d,%d\nstart_d_neutral\t%d\nstart_d_wizard\t%d\nstart_d_lair\t%d\n", cx, cy, dn, dw, dl))
			for _, rr in ipairs({ 4, 6, 8 }) do                                   -- spawn sources by radius (Boss: lairs/nodes spawn monsters, neutral cities raiders)   /* CLAUDE */
				local l, nd, nc = H.source_counts(cx, cy, 0, rr)
				g:write(string.format("start_lairs%d\t%d\nstart_nodes%d\t%d\nstart_neutral%d\t%d\n", rr, l, rr, nd, rr, nc))
			end
		end
		g:close()
	end
	local w = io.open(OUT .. "/wizards.tsv", "w")
	if w then
		w:write("idx\tname\trace\tbanner\tpersonality\tobjective\tfame\tskill\tbooks_nature\tbooks_sorcery\tbooks_chaos\tbooks_life\tbooks_death\n")
		local np = dosbox.readw(dg, OFF.num_players)
		for i = 0, math.min(np, MAX_PLAYERS) - 1 do
			local b = OFF.players + i * OFF.player_size
			local books = {}
			for r = 0, 4 do books[#books + 1] = tostring(H.s16(dosbox.readw(dg, b + OFF.p_spellranks + r * 2))) end
			w:write(string.format("%d\t%s\t%d\t%d\t%d\t%d\t%d\t%d\t%s\n", i, H.read_str(dg, b + OFF.p_name, 20):gsub("[^%g ]", ""),
				dosbox.readb(dg, b + OFF.p_race), dosbox.readb(dg, b + OFF.p_banner), dosbox.readw(dg, b + OFF.p_personality), dosbox.readw(dg, b + OFF.p_objective),
				dosbox.readw(dg, b + OFF.p_fame), dosbox.readw(dg, b + OFF.p_skill), table.concat(books, "\t")))
		end
		w:close()
	end
end
-- OG_RECORD=1: one line per tick in mom-record.lua's "dosbox-session v1" format, so a turtle game is
-- teacher data for session_dataset.py / mom_bc.py exactly like a recorded human session. Each line
-- pairs the observation read at the START of a tick with the input injected during that tick
-- (dosbox.record_input taps KEYBOARD_AddKey / Mouse_ButtonPressed, the same path dosbox.tap_key /
-- mouse_button use: keyboard.cpp:223, ints/mouse.cpp:501). mouse_x/mouse_y = the pointer position
-- we set (the game's own copy at 78C2/78C4 lags one poll). Extra key act= names the autopilot's
-- action (spaces -> _); session_dataset.py ignores keys it does not know. Per-turn saves (saves/)
-- hold the full state; the line holds mom-record.lua's OBS_WZD scalars. Powered by Claude.   /* CLAUDE */
-- The turtle's decision variables, all visible to a player (unit window, City screen, Advisors): human city
-- and unit counts, the capital's garrison / construction / population / food, total food, the presented
-- stack size, all_units_moved, the field count (screen state) and the tax index. Powered by Claude.   /* CLAUDE */
-- The overland map view as 12 x 10 cells for the recorder (same encoding as mom-gym-env.lua map_cells: one char per
-- cell, bit0 explored (_square_explored 9CB0, byte per tile, 2400 per plane), bit1 own city, bit2 other city, bit3 own
-- units, bit4 other units, bit5 the presented stack's tile; only explored tiles carry other bits; the shown plane =
-- the first own city's). Powered by Claude.   /* CLAUDE */
local CELL_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz+/"
function H.map_cells()
	local gx, gy = H.s16(dosbox.readw(dg, MAP.grid_x)), H.s16(dosbox.readw(dg, MAP.grid_y))
	local cseg, coff = H.read_far(dg, OFF.cities_ptr)
	local nc = dosbox.readw(dg, OFF.cities_n)
	local plane, cells = 0, {}
	for i = 0, 119 do cells[i] = 0 end
	local function cell_of(wx, wy, wp)
		if wp ~= plane then return nil end
		local vx, vy = (wx - gx) % MAP.world_w, wy - gy
		if vx >= 0 and vx < MAP.cols and vy >= 0 and vy < MAP.rows then return vy * MAP.cols + vx end
		return nil
	end
	if nc > 0 and nc <= 200 then
		for i = 0, nc - 1 do
			local c = coff + i * OFF.city_size
			if dosbox.readb(cseg, c + 0x12) == 0 then plane = dosbox.readb(cseg, c + 0x11); break end
		end
	end
	local eseg, eoff = H.read_far(dg, 0x9CB0)
	for vy = 0, MAP.rows - 1 do
		for vx = 0, MAP.cols - 1 do
			local wx, wy = (gx + vx) % MAP.world_w, gy + vy
			if wy >= 0 and wy < 40 and dosbox.readb(eseg, eoff + plane * 2400 + wy * 60 + wx) ~= 0 then cells[vy * MAP.cols + vx] = 1 end
		end
	end
	if nc > 0 and nc <= 200 then
		for i = 0, nc - 1 do
			local c = coff + i * OFF.city_size
			local k = cell_of(dosbox.readb(cseg, c + 0x0F), dosbox.readb(cseg, c + 0x10), dosbox.readb(cseg, c + 0x11))
			if k and cells[k] ~= 0 then cells[k] = cells[k] | ((dosbox.readb(cseg, c + 0x12) == 0) and 2 or 4) end
		end
	end
	local useg, uoff = H.read_far(dg, OFF.units_ptr)
	local nu = dosbox.readw(dg, OFF.units_n)
	local sel = H.s16(dosbox.readw(dg, 0xBD8E))
	if nu > 0 and nu < 2000 then
		for i = 0, nu - 1 do
			local u = uoff + i * OFF.unit_size
			local k = cell_of(dosbox.readb(useg, u), dosbox.readb(useg, u + 1), dosbox.readb(useg, u + 2))
			if k and cells[k] ~= 0 then
				cells[k] = cells[k] | ((dosbox.readb(useg, u + OFF.unit_owner) == 0) and 8 or 16)
				if i == sel then cells[k] = cells[k] | 32 end
			end
		end
	end
	local out = {}
	for i = 0, 119 do local v = cells[i]; out[#out + 1] = CELL_CHARS:sub(v + 1, v + 1) end
	return table.concat(out)
end


-- Per-field payload (what the player sees in the field): on the Production popup (screen 8) the k-th selectable row
-- (type 7, 30 <= w < 300, 8 <= h < 100, registration order, as og-autopilot.lua regions) carries product_indexes[k]
-- (build_table_field_count C000, product_indexes near ptr BFF8: 1..35 buildings, 100 + unit type for units); a unit
-- window slot (246+23c, 78+29r, 21 x 27) carries 1000 + the unit type of the presented stack's unit (_unit_stack 999E,
-- 4-byte records). 0 elsewhere. Powered by Claude.   /* CLAUDE */
local function H_field_payloads(dg, list)
	local pay = {}
	for i = 1, #list do pay[i] = 0 end
	local _, sid = dosbox.current_screen()
	local n = H.s16(dosbox.readw(dg, 0xC000))
	if sid == 8 and n > 0 and n <= 40 then
		local off = dosbox.readw(dg, 0xBFF8)
		if off ~= 0 and off <= 0xFF00 then
			local k = 0
			for i, f in ipairs(list) do
				local w, h = f.x2 - f.x1, f.y2 - f.y1
				if f.vis and f.t == 7 and w >= 30 and w < 300 and h >= 8 and h < 100 and k < n then
					pay[i] = H.s16(dosbox.readw(dg, off + k * 2)); k = k + 1
				end
			end
		end
	end
	local sc = H.s16(dosbox.readw(dg, 0x999C))
	if sc > 0 and sc <= 9 then
		local useg, uoff = H.read_far(dg, 0x9EC2)
		for i, f in ipairs(list) do
			if f.vis and f.t == 7 and f.x2 - f.x1 == 21 and f.y2 - f.y1 == 27 and (f.x1 - 246) % 23 == 0 and (f.y1 - 78) % 29 == 0 then
				local s = (f.x1 - 246) // 23 + 3 * ((f.y1 - 78) // 29)
				if s >= 0 and s < sc then
					local idx = H.s16(dosbox.readw(dg, 0x999E + s * 4))
					if idx >= 0 and idx < 2000 then pay[i] = 1000 + dosbox.readb(useg, uoff + idx * 32 + 5) end
				end
			end
		end
	end
	return pay
end

-- The presented unit's type and moves left (unit window), as the player sees them. Powered by Claude.   /* CLAUDE */
local function H_sel_unit_info(dg)
	local sel = H.s16(dosbox.readw(dg, 0xBD8E))
	if sel < 0 or sel >= 2000 then return " sel_type=-1 sel_moves=0" end
	local useg, uoff = H.read_far(dg, 0x9EC2)
	local b = uoff + sel * 32
	local mv = dosbox.readb(useg, b + 8); if mv >= 128 then mv = mv - 256 end
	return string.format(" sel_type=%d sel_moves=%d", dosbox.readb(useg, b + 5), mv)
end

-- payload= for the recorder: the visible fields' payloads in table order (aligned with fields.tsv vis rows). Powered by Claude.   /* CLAUDE */
function H.record_payloads()
	local fseg, foff = H.read_far(dg, OFF.fields_ptr)
	local n = dosbox.readw(dg, OFF.fields_count)
	local list = {}
	if n >= 1 and n < 200 then
		for i = 1, n - 1 do
			local b = foff + i * 38
			local x1, y1, x2, y2 = H.s16(dosbox.readw(fseg, b)), H.s16(dosbox.readw(fseg, b + 2)), H.s16(dosbox.readw(fseg, b + 4)), H.s16(dosbox.readw(fseg, b + 6))
			list[#list + 1] = { x1 = x1, y1 = y1, x2 = x2, y2 = y2, t = H.s16(dosbox.readw(fseg, b + 8)),
				vis = x1 >= 0 and x2 > x1 and x2 <= 320 and y1 >= 0 and y2 > y1 and y2 <= 200 }
		end
	end
	local pay, out = H_field_payloads(dg, list), {}
	for i, f in ipairs(list) do if f.vis then out[#out + 1] = tostring(pay[i]) end end
	return H_sel_unit_info(dg) .. " payload=" .. table.concat(out, ",")
end

function H.record_extra()
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	local hc, cons, pop, cfood = 0, -1, -1, -1
	if n > 0 and n <= 200 then
		for i = 0, n - 1 do
			local c = off + i * OFF.city_size
			if dosbox.readb(seg, c + OFF.city_owner) == 0 then
				hc = hc + 1
				if cons == -1 then cons, pop, cfood = H.s16(dosbox.readw(seg, c + 0x1C)), dosbox.readb(seg, c + 0x14), dosbox.readb(seg, c + 0x64) end   -- first human city = the capital
			end
		end
	end
	local useg, uoff = H.read_far(dg, OFF.units_ptr)
	local nu, hu = dosbox.readw(dg, OFF.units_n), 0
	if nu > 0 and nu < 2000 then
		for i = 0, nu - 1 do if dosbox.readb(useg, uoff + i * OFF.unit_size + OFF.unit_owner) == 0 then hu = hu + 1 end end
	end
	return string.format(" h_cities=%d h_units=%d cap_garrison=%d cap_cons=%d cap_pop=%d cap_food=%d food=%d stack_n=%d aum=%d nfields=%d tax=%d cells=%s",
		hc, hu, H.capital_garrison(), cons, pop, cfood, H.food_total(), dosbox.readw(dg, OFF.stack_count), dosbox.readw(dg, OFF.all_units_moved),
		dosbox.readw(dg, OFF.fields_count), dosbox.readw(dg, OFF.players + OFF.p_tax), H.map_cells()) .. H.record_payloads()   -- cells + payloads + sel info: the RL observation (2026-12-08)   /* CLAUDE */
end
function H.record_frame()
	if not REC.f then return end
	if REC.obs then
		local events = dosbox.poll_input()
		local toks = {}
		for _, e in ipairs(events) do
			if e.type == "key" then toks[#toks + 1] = "k:" .. e.name .. ":" .. (e.pressed and "1" or "0")
			elseif e.type == "mouse_button" then toks[#toks + 1] = "mb:" .. e.button .. ":" .. (e.pressed and "1" or "0") end
		end
		-- the pointer where it stands at the END of the tick = where this tick's click landed (a human's cursor is
		-- already on the target when the button goes down; mom_action_map reads mouse_x/y on the click frame)   /* CLAUDE */
		local mx = REC.mx or H.s16(dosbox.readw(dg, 0x78C2)); local my = REC.my or H.s16(dosbox.readw(dg, 0x78C4))   -- WZD g_mouse_x/y (mom-record.lua)
		REC.f:write(REC.obs, string.format(" mouse_x=%d mouse_y=%d act=", mx, my), ((REC.act or "-"):gsub("%s+", "_")), " mdx=0.000 mdy=0.000 ev=", table.concat(toks, ","), "\n")
		REC.act = nil; REC.n = REC.n + 1
		if REC.n % 50 == 0 then REC.f:flush() end
	end
	local sname = dosbox.current_screen()
	local p = OFF.players
	REC.obs = string.format("F=%d t=%d exe=WZD screen=%s ds=%04X dg=%04X turn=%d units=%d cities=%d sel_unit=%d difficulty=%d magic=%d landsize=%d num_players=%d gold=%d mana=%d fame=%d screen_intent=%d",
		tick, dosbox.readd(0x0040, 0x006C), tostring(sname), dosbox.get_reg("ds"), dg,
		H.s16(dosbox.readw(dg, OFF.turn)), H.s16(dosbox.readw(dg, OFF.units_n)), H.s16(dosbox.readw(dg, OFF.cities_n)), H.s16(dosbox.readw(dg, 0xBD8E)),
		H.s16(dosbox.readw(dg, OFF.game_difficulty)), H.s16(dosbox.readw(dg, OFF.game_magic)), H.s16(dosbox.readw(dg, OFF.game_landsize)), dosbox.readw(dg, OFF.num_players),
		dosbox.readw(dg, p + 0x356), dosbox.readw(dg, p + 0x25C), dosbox.readw(dg, p + 0x24), dosbox.readw(dg, 0x9990)) .. H.record_extra()   -- gold/mana/fame, _current_screen intent; + decision variables
	-- Boss: the field table per tick = the input options the policy may choose from. The screen's field list
	-- (rect, type, hotkey, in registration order) is hashed to a per-game signature id; the fields of a new
	-- signature go to fields.tsv once (with the centre x,y), the line carries sig=<id>.   /* CLAUDE */
	if REC.ff then
		local list, n = H.read_fields()
		local parts = { tostring(sname), tostring(n) }
		for _, f in ipairs(list) do parts[#parts + 1] = string.format("%d,%d,%d,%d,%d,%d", f.x1, f.y1, f.x2, f.y2, f.t, f.hk) end
		local key = table.concat(parts, "|")
		local id = REC.sigs[key]
		if not id then
			REC.nsig = REC.nsig + 1; id = REC.nsig; REC.sigs[key] = id
			local nf = math.max(n - 1, 0)
			for i, f in ipairs(list) do
				REC.ff:write(string.format("%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%s\t%d\t%d\n", id, nf, i, f.x1, f.y1, f.x2, f.y2,
					math.floor((f.x1 + f.x2) / 2), math.floor((f.y1 + f.y2) / 2), f.t, f.hk, f.vis and 1 or 0, tostring(sname), tick, last_turn or -1))
			end
			if #list == 0 then REC.ff:write(string.format("%d\t%d\t0\t\t\t\t\t\t\t\t\t\t%s\t%d\t%d\n", id, nf, tostring(sname), tick, last_turn or -1)) end
			REC.ff:flush()
		end
		REC.obs = REC.obs .. " sig=" .. id
	end
end
function H.open_outputs()
	H.write_game_info()   -- CLAUDE
	csv = io.open(OUT .. "/turns.tsv", "w")   -- Boss: TSV   /* CLAUDE */
	local h = { "turn", "tick", "wall_s", "cpu_s", "num_players" }
	for p = 0, MAX_PLAYERS - 1 do
		for _, c in ipairs({ "name", "gold", "mana", "fame", "cities", "units" }) do
			h[#h + 1] = string.format("p%d_%s", p, c)
		end
	end
	csv:write(table.concat(h, "\t") .. "\tp0_pop\tp0_cap_garrison" .. H.CAP_ECON_HDR .. "\n")   -- /* CLAUDE 2026-12-09 */ capital economy columns (Sawmill round)   -- CLAUDE: human population; units on the capital's tile (exp14: garrisons found outside the city)
	sigf = io.open(OUT .. "/signatures.log", "w")
	hms = io.open(OUT .. "/actions.hms", "w")
	aliasf = io.open(OUT .. "/aliases.fwv", "w")
	if aliasf then aliasf:write("name                          cx  cy\n"); aliasf:flush() end
	H.hms_line("# OG autopilot actions (og-autopilot.lua); replay: DeMoM --continue --scenario actions.hms --alias-points aliases.fwv")
	H.hms_line("wait 10f")
	if MOM_DIR then os.execute('mkdir -p "' .. OUT .. '/saves"') end
	if REC.on then                                                          -- OG_RECORD: teacher session (see H.record_frame)   /* CLAUDE */
		REC.f = io.open(OUT .. "/session.txt", "w")
		if REC.f then REC.f:write("# dosbox-session v1 game=MasterOfMagic teacher=og-autopilot style=" .. tostring(os.getenv("OG_STYLE") or "basic") .. "\n") end
		dosbox.record_input(true)
		REC.ff = io.open(OUT .. "/fields.tsv", "w")                      -- per-game field catalogue (Boss)   /* CLAUDE */
		if REC.ff then REC.ff:write("sig\tn\tidx\tx1\ty1\tx2\ty2\tcx\tcy\ttype\thotkey\tvis\tscreen\tfirst_tick\tfirst_turn\n") end
		H.log("RECORD -> %s/session.txt + fields.tsv", OUT)
	end
end

-- Keep the OG's per-turn autosave (SAVE9.GAM, written at each turn start) once
-- it is complete and carries the current turn number.
function H.capture_save()
	if not (MOM_DIR and save_pending) then return end
	local fh = io.open(MOM_DIR .. "/SAVE9.GAM", "rb")
	if not fh then return end
	local data = fh:read("a"); fh:close()
	if #data ~= SAVE_SIZE then return end
	local t = data:byte(SAVE_TURN + 1) + 256 * data:byte(SAVE_TURN + 2)
	if t ~= last_turn then return end
	local out = io.open(string.format("%s/saves/turn_%03d.GAM", OUT, t), "wb")
	if out then out:write(data); out:close() end
	save_pending = false
end

-- Human end-of-game metrics (Boss: a goal for the basic style = expansion).   /* CLAUDE */
local max_cities_seen = 0
function H.human_metrics()
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	local cities, pop = 0, 0
	if n > 0 and n <= 200 then
		for i = 0, n - 1 do
			local c = off + i * OFF.city_size
			if dosbox.readb(seg, c + OFF.city_owner) == 0 then cities = cities + 1; pop = pop + dosbox.readb(seg, c + 0x14) end
		end
	end
	local useg, uoff = H.read_far(dg, OFF.units_ptr)
	local nu = dosbox.readw(dg, OFF.units_n)
	local units = 0
	if nu > 0 and nu < 2000 then
		for i = 0, nu - 1 do if dosbox.readb(useg, uoff + i * OFF.unit_size + OFF.unit_owner) == 0 then units = units + 1 end end
	end
	if cities > max_cities_seen then max_cities_seen = cities end
	return cities, pop, units, H.s16(dosbox.readw(dg, OFF.players + OFF.p_gold)), H.s16(dosbox.readw(dg, OFF.players + OFF.p_mana))
end
-- Human units standing on the first own city's tile (the capital while it stands): the garrison
-- as the game counts it. -1 when there is no own city. Powered by Claude.
function H.capital_garrison()
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	if n <= 0 or n > 2000 then return -1 end
	for i = 0, n - 1 do
		local b = off + i * OFF.city_size
		if dosbox.readb(seg, b + OFF.city_owner) == 0 then
			local wx, wy, wp = dosbox.readb(seg, b + 0x0F), dosbox.readb(seg, b + 0x10), dosbox.readb(seg, b + 0x11)
			local useg, uoff = H.read_far(dg, OFF.units_ptr)
			local nu, g = dosbox.readw(dg, OFF.units_n), 0
			if nu > 0 and nu < 2000 then
				for u = 0, nu - 1 do
					local ub = uoff + u * OFF.unit_size
					if dosbox.readb(useg, ub + OFF.unit_owner) == 0 and dosbox.readb(useg, ub) == wx
					   and dosbox.readb(useg, ub + 1) == wy and dosbox.readb(useg, ub + 2) == wp then g = g + 1 end
				end
			end
			return g
		end
	end
	return -1
end

-- /* CLAUDE 2026-12-09 */ The capital's economy as the game computed it this turn, straight from its s_CITY record
-- (MOM_DAT.h): production_units @+0x5D (production per turn), Prod_Accu @+0x5E (points towards the current item),
-- gold_units @+0x60, building_maintenance @+0x61, food_units @+0x64, farmer_count @+0x15, population @+0x14 (thousands),
-- construction @+0x1C (<100 building id, >=100 unit), buildings[bt_Sawmill=15] @+0x1F+0x0F. For the Sawmill round:
-- Boss's claim is that the Sawmill's production gain beats an early Settlers; these columns let a batch show it or not.
-- Powered by Claude.
H.CAP_ECON_HDR = "\tp0_cap_prod\tp0_cap_accu\tp0_cap_gold\tp0_cap_upkeep\tp0_cap_food\tp0_cap_farmers\tp0_cap_popk\tp0_cap_cons\tp0_cap_sawmill\tp0_explored"   -- p0_explored: /* CLAUDE 2026-12-10 */
function H.capital_econ()
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	if n <= 0 or n > 2000 then return "\t-1\t-1\t-1\t-1\t-1\t-1\t-1\t-1\t-1\t-1" end
	for i = 0, n - 1 do
		local b = off + i * OFF.city_size
		if dosbox.readb(seg, b + OFF.city_owner) == 0 then
			local function s16(v) if v >= 32768 then return v - 65536 end return v end
			local function s8(v) if v >= 128 then return v - 256 end return v end
			return string.format("\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d",
				dosbox.readb(seg, b + 0x5D), s16(dosbox.readw(seg, b + 0x5E)), dosbox.readb(seg, b + 0x60), dosbox.readb(seg, b + 0x61),
				dosbox.readb(seg, b + 0x64), dosbox.readb(seg, b + 0x15), dosbox.readb(seg, b + 0x14), s16(dosbox.readw(seg, b + 0x1C)),
				s8(dosbox.readb(seg, b + 0x1F + 0x0F)), H.explored_count())   -- /* CLAUDE 2026-12-10 */ explored squares
		end
	end
	return "\t-1\t-1\t-1\t-1\t-1\t-1\t-1\t-1\t-1\t-1"
end

function H.write_row(turn)
	local cols, cities, units = H.state_row(turn)
	local hc, hp = H.human_metrics()
	csv:write(table.concat(cols, "\t") .. "\t" .. hp .. "\t" .. tostring(H.capital_garrison()) .. H.capital_econ() .. "\n")   -- /* CLAUDE 2026-12-09 */   -- CLAUDE: capital garrison column; csv:flush()   -- extra column: human population   /* CLAUDE */
	return cities, units
end

function H.finish(reason)
	finished = true
	H.log("FINISHED (%s): %d turns, %d..%d, wall=%ds cpu=%.1fs ticks=%d -> %.2f s/turn wall",
		reason, turns_done, start_turn or -1, last_turn or -1, os.time() - w0, os.clock() - t0, tick,
		turns_done > 0 and (os.time() - w0) / turns_done or 0)
	H.hms_line("quit")
	-- per-game metrics for og-experiment.py / og-analyse.py   /* CLAUDE */
	local mc, mp, mu, mg, mm = H.human_metrics()
	local mf = io.open(OUT .. "/metrics.json", "w")
	if mf then
		mf:write(string.format('{"reason": "%s", "end_turn": %d, "turns_done": %d, "defeated": %s, "cities": %d, "max_cities": %d, "pop": %d, "units": %d, "gold": %d, "mana": %d, "ticks": %d, "wall_s": %d, "settlers_built": %d, "founded": %d, "lost": %d, "captures": %d, "first_found_turn": %d, "banished": %d, "bought": %d, "gold_spent": %d}\n',
			reason:gsub('"', "'"), last_turn or -1, turns_done, hall_of_fame_seen and "true" or "false", mc, max_cities_seen, mp, mu, mg, mm, tick, os.time() - w0,
			settlers_built, settlers_founded, settlers_lost, captures, first_found_turn, banishments, BUY.count, BUY.spent))   -- settler outcome counters   /* CLAUDE */
		mf:close()
	end
	if REC.f then H.record_frame(); REC.f:close(); REC.f = nil end            -- recorder: last tick, then close   /* CLAUDE */
	if REC.ff then REC.ff:close(); REC.ff = nil end
	if csv then csv:close() end
	if sigf then sigf:close() end
	if hms then hms:close() end
	if aliasf then aliasf:close() end
	dosbox.exit()
end

-- --------------------------------------------------------------- fields ----
function H.read_fields()
	local fseg, foff = H.read_far(dg, OFF.fields_ptr)
	local n = dosbox.readw(dg, OFF.fields_count)
	local list = {}
	if n >= 1 and n < 200 then                                 -- CLAUDE: one-field screens count too (og_batch2 seed 777 turn 107)
		for i = 1, n - 1 do                       -- index 0 is unused
			local b = foff + i * OFF.field_size
			local f = {
				x1 = H.s16(dosbox.readw(fseg, b)),     y1 = H.s16(dosbox.readw(fseg, b + 2)),
				x2 = H.s16(dosbox.readw(fseg, b + 4)), y2 = H.s16(dosbox.readw(fseg, b + 6)),
				t  = H.s16(dosbox.readw(fseg, b + 8)), hk = dosbox.readb(fseg, b + 0x24), -- /* CLAUDE */ byte: +0x25 held 0x14..0x1C in the human session, so readw gave 5710 for N
			}
			f.vis = f.x1 >= 0 and f.x2 > f.x1 and f.x2 <= 320 and f.y1 >= 0 and f.y2 > f.y1 and f.y2 <= 200
			list[#list + 1] = f
		end
	end
	return list, n
end

-- "Tax Per Population" (Advisor screen via F7): seven 14-px rows (93,53)-(224,66) ... (93,137)-(224,150),
-- row index = s_WIZARD.tax_rate (0, .5, 1, 1.5, 2, 2.5, 3 gold per population). Returns the rows or nil.
-- Powered by Claude.
-- The Info menu (advisors) list: nine 14-px rows (101,39+14i)-(215,52+14i); OG order Surveyor, Cartographer,
-- Apprentice, Historian, Astrologer, Chancellor, Tax Collector (row 6), Grand Vizier, Mirror (probe-menu.lua
-- 2026-12-08; row names inferred from the OG list, Tax Collector verified by the click chain). Returns the rows or nil.
-- Powered by Claude.   /* CLAUDE */
function H.advisor_rows(list)
	local rows, n = {}, 0
	for _, f in ipairs(list) do
		if f.vis and f.t == 7 and f.x1 == 101 and f.x2 == 215 and (f.y1 - 39) % 14 == 0 and f.y2 - f.y1 == 13 then
			local i = (f.y1 - 39) // 14
			if i >= 0 and i <= 8 and not rows[i + 1] then rows[i + 1] = f; n = n + 1 end
		end
	end
	if n ~= 9 then return nil end
	return rows
end
function H.tax_rows(list)
	local rows = {}
	for _, f in ipairs(list) do
		if f.vis and f.x1 == 93 and f.x2 == 224 and (f.y1 - 53) % 14 == 0 and f.y1 >= 53 and f.y1 <= 137 then rows[(f.y1 - 53) // 14 + 1] = f end
	end
	for i = 1, 7 do if not rows[i] then return nil end end
	return rows
end

function H.signature(list)
	local parts = {}
	for _, f in ipairs(list) do
		if f.vis then parts[#parts + 1] = string.format("%d,%d,%d,%d,%d,%d", f.x1, f.y1, f.x2, f.y2, f.t, f.hk) end
	end
	return table.concat(parts, ";")
end

-- hold = ticks the button stays down (default 1). Boss: a held press resolves on
-- release from the FIRST field under the pointer (Scan_Field, MoX/src/Input.c:1734-1773);
-- a press+release between two polls is a buffered click and takes the LAST field
-- (Input.c:1166-1180), so an icon overlapped by a later field needs hold >= 2.   /* CLAUDE */
function H.click(f, hold)
	-- A field that covers the whole screen (Wait_For_Input, scrolls, modals) is pressed at (280,65) on the
	-- side panel: its centre is the map centre, and with a stack selected that press is a move order to
	-- the tile there (exp16: garrisons walked to world (21,22) after "stuck: click field (0,0)-(319,199)").
	-- (280,65) sits between the minimap (y <= 50) and the unit window (y >= 79); (280,120) was unit slot 4.   /* CLAUDE */
	if f.x1 <= 0 and f.y1 <= 0 and f.x2 >= 319 and f.y2 >= 199 then
		dosbox.mouse_set(280 / 320, 65 / 200); REC.mx, REC.my = 280, 65   -- recorder: pointer position in pixels   /* CLAUDE */
	else
		dosbox.mouse_set(((f.x1 + f.x2) / 2) / 320, ((f.y1 + f.y2) / 2) / 200); REC.mx, REC.my = math.floor((f.x1 + f.x2) / 2), math.floor((f.y1 + f.y2) / 2)   -- recorder   /* CLAUDE */
	end
	dosbox.mouse_button(0, true); click_held = hold or 1
	H.hms_action("click " .. H.alias_for(f), f)
end
function H.rclick(f)   -- right button: opens a city from the overland (left does not)
	dosbox.mouse_set(((f.x1 + f.x2) / 2) / 320, ((f.y1 + f.y2) / 2) / 200); REC.mx, REC.my = math.floor((f.x1 + f.x2) / 2), math.floor((f.y1 + f.y2) / 2)   -- recorder   /* CLAUDE */
	dosbox.mouse_button(1, true); click_held = 1
	H.hms_action("rclick " .. H.alias_for(f))
end
local HMS_KEY = { esc = "escape", enter = "enter", n = "next_turn",
	kp6 = "right", kp4 = "left", kp8 = "up", kp2 = "down", right = "right", left = "left", up = "up", down = "down",
	kp9 = "upright", kp3 = "downright", kp7 = "upleft", kp1 = "downleft" }
function H.key(k, f)
	-- Boss (2026-12-08): Done and Next Turn occupy the same screen space and are never shown together; the x-247 press
	-- below was a precaution against a guessed hazard (the 2026-12-04 self-ending turns were MAGIC.SET). Dropped: Done is
	-- clicked at its centre like every other field.   /* CLAUDE */
	-- if f and f.hk == 68 and f.x1 <= 247 and f.x2 >= 247 then return H.click({ x1 = 246, y1 = f.y1 + 3, x2 = 248, y2 = f.y1 + 5 }) end
	if f then return H.click(f) end                          -- Boss: click the field when there is one   /* CLAUDE */
	dosbox.tap_key(k)
	if k == "space" then H.hms_line("# space (not expressible in .hms)") return end
	H.hms_action(HMS_KEY[k] or ("key " .. k), f)
end

-- ------------------------------------------------------ style helpers ----
-- The production screen's rows: product_indexes[0..count) (ProdScr.c), rows are
-- the first `count` hidden regions in registration order.
function H.production_items()
	local n = H.s16(dosbox.readw(dg, PROD.count))
	if n <= 0 or n > 40 then return nil end
	local off = dosbox.readw(dg, PROD.indexes_near)       -- near pointer into DGROUP
	if off == 0 or off > 0xFF00 then return nil end
	local items = {}
	for i = 0, n - 1 do
		local v = H.s16(dosbox.readw(dg, off + i * 2))
		if not ((v >= 1 and v <= 35) or (v >= 135 and v <= 298)) then return nil end
		items[#items + 1] = v
	end
	return items
end

function H.want_item(v)
	-- returns the priority rank of item v (lower is better) or nil
	local rank = 0
	local list = (STACK.reviewing_colony and MAP.build_colony) or STYLE_BUILD   -- colonies get their own order when OG_STYLE_BUILD_COLONY is set   /* CLAUDE */
	for name in list:gmatch("[^,%s]+") do
		rank = rank + 1
		if name == "Settlers" then
			if v >= 100 and SETTLER_TYPES[v - 100] and human_cities < STYLE_MAX_CITIES and (not FOOD.settlers or FOOD.ok) and gold_ok and BOSS.cur_turn >= BOSS.min_turn and review_pop >= STYLE_SETTLERS_MIN_POP then return rank end   -- /* CLAUDE 2026-12-09 */ pop gate   -- food gate, gold gate, OG_STYLE_SETTLERS_MIN_TURN (exp36)   /* CLAUDE */
		elseif name == "Unit" or name:match("^Unit:%d+$") then
			-- "Unit:N": this entry builds only while the city holds fewer than N (the floor applies as min(floor, N)), so a
			-- build order can go Unit:3, Settlers, Unit:6, ... (Boss: no Pikemen before settlers)   /* CLAUDE */
			local cap = math.min(STYLE_GARRISON, tonumber(name:match("^Unit:(%d+)$") or "") or STYLE_GARRISON)
			local floor = math.min(STYLE_GARRISON_FLOOR, cap)
			if v >= 139 and not SETTLER_TYPES[v - 100] and review_garrison < cap and ((gold_ok and (not FOOD.units or FOOD.ok)) or review_garrison < floor) then   -- a race's military unit, while the garrison is short; gold gate, food gate, garrison floor   /* CLAUDE */
				if STYLE_UNIT == "strong" then
					local t = UNIT_TIER[v - 100] or 0
					if t == 0 or t > STYLE_UNIT_MAX then return nil end   -- support units / ships / too expensive: not a garrison pick
					return rank - 0.1 * t                                 -- stronger class wins within the entry's rank   /* CLAUDE */
				end
				return rank
			end
		elseif BUILDING_ID[name] and v == BUILDING_ID[name] then
			return rank
		end
	end
	return nil
end

-- True when the build order names item v at all (Settlers, a race unit, or a building), gates ignored. Powered by Claude.
function H.list_names(v)   -- /* CLAUDE 2026-12-10 */
	local list = (STACK.reviewing_colony and MAP.build_colony) or STYLE_BUILD
	for name in list:gmatch("[^,%s]+") do
		if name == "Settlers" then
			if v >= 100 and SETTLER_TYPES[v - 100] then return true end
		elseif name == "Unit" or name:match("^Unit:%d+$") then
			if v >= 139 and not SETTLER_TYPES[v - 100] then return true end
		elseif BUILDING_ID[name] and v == BUILDING_ID[name] then
			return true
		end
	end
	return false
end

function H.choose_production(items)
	-- /* CLAUDE 2026-12-10 */ OG_STYLE_FINISH: Prod_Accu carries over to a new item (ReMoM zeroes it only at founding, ownership
	-- change, one event and completion), so when the Settlers pop gate reopened the 60-point Settlers completed at once from the
	-- City Walls' 73 points, the surplus was lost and the walls restarted from 0 (round 9, W: four restarts in 100 turns, no
	-- wall ever finished). While the item in progress is one the build order names and has points on it, keep it. The review
	-- record is for one city (city_task.city) and used once.
	-- Units repeat by themselves (the OG keeps the same unit in construction after one completes), so a unit in progress
	-- must still pass its gates (round 11 F3W: "Unit:3" built four Swordsmen in a row, the review always found points on the
	-- next one); a building cannot repeat and is finished whenever the order names it.   /* CLAUDE 2026-12-10 */
	local rv = STACK.review
	if MAP.finish.on and rv and city_task and city_task.city == rv.city and rv.accu > 0 and not IDLE_PRODUCTION[rv.cons]
	   and ((rv.cons < 100 and H.list_names(rv.cons)) or (rv.cons >= 100 and H.want_item(rv.cons))) then
		for i, v in ipairs(items) do
			if v == rv.cons then STACK.review = nil; return i end
		end
	end
	STACK.review = nil
	local best, best_rank = nil, 1e9
	for i, v in ipairs(items) do
		local r = H.want_item(v)
		if r and r < best_rank then best, best_rank = i, r end
	end
	return best
end

-- First human city whose production is idle (none / Trade Goods / Housing) and
-- not yet handled this turn; returns idx, screen x, screen y (nil if off-view).
function H.city_needing_production()
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	if n <= 0 or n > 2000 then return nil end
	local gx, gy = H.s16(dosbox.readw(dg, MAP.grid_x)), H.s16(dosbox.readw(dg, MAP.grid_y))
	if not managed.__logged then
		managed.__logged = true
		local parts = {}
		for i = 0, n - 1 do
			local b = off + i * OFF.city_size
			if dosbox.readb(seg, b + OFF.city_owner) == 0 then
				parts[#parts + 1] = string.format("city %d %s@(%d,%d) cons=%d", i, H.read_str(seg, b, 14),
					dosbox.readb(seg, b + 0x0F), dosbox.readb(seg, b + 0x10), H.s16(dosbox.readw(seg, b + 0x1C)))
			end
		end
		H.log("style: grid=(%d,%d) words@BD84..BD8C=%d,%d,%d,%d,%d human cities: %s", gx, gy,
			H.s16(dosbox.readw(dg, 0xBD84)), H.s16(dosbox.readw(dg, 0xBD86)), H.s16(dosbox.readw(dg, 0xBD88)),
			H.s16(dosbox.readw(dg, 0xBD8A)), H.s16(dosbox.readw(dg, 0xBD8C)), table.concat(parts, " | "))
	end
	STACK.first_own_city = nil                                            -- the capital for the colony build order   /* CLAUDE */
	for i = 0, n - 1 do
		if dosbox.readb(seg, off + i * OFF.city_size + OFF.city_owner) == 0 then STACK.first_own_city = i; break end
	end
	local useg, uoff = H.read_far(dg, OFF.units_ptr)
	local nu = dosbox.readw(dg, OFF.units_n)
	for i = 0, n - 1 do
		local b = off + i * OFF.city_size
		if dosbox.readb(seg, b + OFF.city_owner) == 0 and not managed[i] and dosbox.readb(seg, b + OFF.city_size_b) > 0 then   -- size 0 = Outpost screen   /* CLAUDE */
			local cons = H.s16(dosbox.readw(seg, b + 0x1C))
			local since = (last_turn or 0) - (last_managed[i] or -1000)
			-- review when idle, when a unit repeats (the OG keeps building the same
			-- unit silently), or periodically
			if IDLE_PRODUCTION[cons] or (cons >= 100 and since >= 4) or since >= STYLE_REVIEW then
				local wx, wy, wp = dosbox.readb(seg, b + 0x0F), dosbox.readb(seg, b + 0x10), dosbox.readb(seg, b + 0x11)
				local garrison = 0
				if nu > 0 and nu < 2000 then
					for u = 0, nu - 1 do
						local ub = uoff + u * OFF.unit_size
						if dosbox.readb(useg, ub + OFF.unit_owner) == 0 and dosbox.readb(useg, ub) == wx
						   and dosbox.readb(useg, ub + 1) == wy and dosbox.readb(useg, ub + 2) == wp then garrison = garrison + 1 end
					end
				end
				review_garrison = garrison
				review_pop = dosbox.readb(seg, b + 0x14)   -- /* CLAUDE 2026-12-09 */
				STACK.review = { city = i, cons = cons, accu = H.s16(dosbox.readw(seg, b + 0x5E)) }   -- /* CLAUDE 2026-12-10 */ construction and Prod_Accu (s_CITY +0x5E) of the city under review
				STACK.reviewing_colony = (i ~= STACK.first_own_city)   -- set below: the first own city in index order is the capital   /* CLAUDE */
				local vx, vy = (wx - gx) % MAP.world_w, wy - gy
				if vx >= 0 and vx < MAP.cols and vy >= 0 and vy < MAP.rows then
					return i, MAP.x0 + vx * MAP.tw + MAP.tw / 2, MAP.y0 + vy * MAP.th + MAP.th / 2
				end
				return i, nil, nil
			end
		end
	end
	return nil
end

-- Any non-human unit on a tile (the settler must not step into it).   /* CLAUDE */
function H.enemy_at(wx, wy, wp)
	local seg, off = H.read_far(dg, OFF.units_ptr)
	local n = dosbox.readw(dg, OFF.units_n)
	if n <= 0 or n >= 2000 then return false end
	for i = 0, n - 1 do
		local u = off + i * OFF.unit_size
		if dosbox.readb(seg, u + OFF.unit_owner) ~= 0 and dosbox.readb(seg, u) == wx
		   and dosbox.readb(seg, u + 1) == wy and dosbox.readb(seg, u + 2) == wp then return true end
	end
	return false
end

-- Tower / node / intact lair on a tile (Boss: the Map_Square_Survey tests).   /* CLAUDE */
function H.encounter_at(wx, wy, wp)
	local seg, off = H.read_far(dg, OFF.lairs_ptr)
	for i = 0, OFF.lairs_n - 1 do
		local r = off + i * OFF.lair_size
		if dosbox.readb(seg, r) == wx and dosbox.readb(seg, r + 1) == wy and dosbox.readb(seg, r + 2) == wp
		   and dosbox.readb(seg, r + 3) ~= 0 then return "lair" end
	end
	seg, off = H.read_far(dg, OFF.nodes_ptr)
	for i = 0, OFF.nodes_n - 1 do
		local r = off + i * OFF.node_size
		if dosbox.readb(seg, r) == wx and dosbox.readb(seg, r + 1) == wy and dosbox.readb(seg, r + 2) == wp then return "node" end
	end
	seg, off = H.read_far(dg, OFF.towers_ptr)
	for i = 0, OFF.towers_n - 1 do
		local r = off + i * OFF.tower_size
		if dosbox.readb(seg, r) == wx and dosbox.readb(seg, r + 1) == wy then return "tower" end
	end
	return nil
end

-- Index of the city on a tile, or nil (s_CITY wx 0x0F, wy 0x10, plane 0x11).   /* CLAUDE */
function H.city_index_at(wx, wy, wp)
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	if n <= 0 or n > 200 then return nil end
	for i = 0, n - 1 do
		local c = off + i * OFF.city_size
		if dosbox.readb(seg, c + 0x0F) == wx and dosbox.readb(seg, c + 0x10) == wy and dosbox.readb(seg, c + 0x11) == wp then return i end
	end
	return nil
end

-- Boss: TOTAL FOOD = sum over own cities of (food_units(+0x64, unsigned) - population(+0x14))
-- minus own units with type > 34 that are not summoned (types 154-197, UNVERIFIED shortcut)
-- and not Undead (mutations +0x17 & 0x20). The starvation box appears exactly when < 0.   /* CLAUDE */
function H.food_total()
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	local total = 0
	if n > 0 and n <= 200 then
		for i = 0, n - 1 do
			local c = off + i * OFF.city_size
			if dosbox.readb(seg, c + OFF.city_owner) == 0 then
				total = total + dosbox.readb(seg, c + 0x64) - H.s16(dosbox.readb(seg, c + 0x14))
			end
		end
	end
	local useg, uoff = H.read_far(dg, OFF.units_ptr)
	local nu = dosbox.readw(dg, OFF.units_n)
	if nu > 0 and nu < 2000 then
		for i = 0, nu - 1 do
			local u = uoff + i * OFF.unit_size
			if dosbox.readb(useg, u + OFF.unit_owner) == 0 then
				local t = dosbox.readb(useg, u + 0x05)
				if t > 34 and t < 154 and (dosbox.readb(useg, u + OFF.u_mutations) & 0x20) == 0 then total = total - 1 end
			end
		end
	end
	return total
end
-- The own city (size >= 1) with the most farmers, skipping `skip` (farmer trim).   /* CLAUDE 2026-12-09 */
function H.trim_city(skip)
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	local best, bf = nil, 0
	if n > 0 and n <= 200 then
		for i = 0, n - 1 do
			local c = off + i * OFF.city_size
			if dosbox.readb(seg, c + OFF.city_owner) == 0 and not skip[i] and dosbox.readb(seg, c + OFF.city_size_b) > 0 then
				local f = dosbox.readb(seg, c + 0x15)
				if f > bf then best, bf = i, f end
			end
		end
	end
	return best
end
-- The own city (size >= 1) with the most workers (population - farmers), skipping `skip`.   /* CLAUDE */
function H.food_city(skip)
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	local best, bw = nil, 0
	if n > 0 and n <= 200 then
		for i = 0, n - 1 do
			local c = off + i * OFF.city_size
			if dosbox.readb(seg, c + OFF.city_owner) == 0 and not skip[i] and dosbox.readb(seg, c + OFF.city_size_b) > 0 then
				local w = dosbox.readb(seg, c + 0x14) - dosbox.readb(seg, c + 0x15)
				if w > bw then best, bw = i, w end
			end
		end
	end
	return best
end
function H.city_farmers(i)
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local c = off + i * OFF.city_size
	return dosbox.readb(seg, c + 0x15), dosbox.readb(seg, c + 0x64), dosbox.readb(seg, c + 0x0F), dosbox.readb(seg, c + 0x10)
end

-- Human settlers with their order state, for the turn log (Boss: Status/dst/moves2).   /* CLAUDE */
function H.settler_states()
	local seg, off = H.read_far(dg, OFF.units_ptr)
	local n = dosbox.readw(dg, OFF.units_n)
	local out = {}
	if n <= 0 or n >= 2000 then return "" end
	for i = 0, n - 1 do
		local u = off + i * OFF.unit_size
		if dosbox.readb(seg, u + OFF.unit_owner) == 0 and SETTLER_TYPES[dosbox.readb(seg, u + 0x05)] then
			out[#out + 1] = string.format("u%d@(%d,%d) st%d dst(%d,%d) m%d fin%d", i, dosbox.readb(seg, u), dosbox.readb(seg, u + 1),
				dosbox.readb(seg, u + OFF.u_status), H.s16(dosbox.readb(seg, u + OFF.u_dst_wx)), H.s16(dosbox.readb(seg, u + OFF.u_dst_wy)),
				dosbox.readb(seg, u + OFF.u_moves2), dosbox.readb(seg, u + OFF.u_finished))
		end
	end
	return table.concat(out, " ")
end

function H.active_unit()
	local cnt = dosbox.readw(dg, OFF.stack_count)
	local sel
	if cnt > 0 and cnt <= 9 then sel = H.s16(dosbox.readw(dg, OFF.stack_base))   -- _unit_stack[0]: the presented stack   /* CLAUDE */
	else sel = H.s16(dosbox.readw(dg, 0xBD8E)) end                 -- _unit: the active stack's leader
	if sel < 0 or sel >= 2000 then return nil end
	local seg, off = H.read_far(dg, OFF.units_ptr)
	local b = off + sel * OFF.unit_size
	return sel, dosbox.readb(seg, b + 0x05), H.s16(dosbox.readb(seg, b + 0x08)), dosbox.readb(seg, b + OFF.unit_owner)
end

-- The human units on the active stack's square, ascending index (= unit-window
-- icon order), each { idx, type, moves }.
function H.active_stack(sel)
	local seg, off = H.read_far(dg, OFF.units_ptr)
	local n = dosbox.readw(dg, OFF.units_n)
	local b = off + sel * OFF.unit_size
	local wx, wy, wp = dosbox.readb(seg, b), dosbox.readb(seg, b + 1), dosbox.readb(seg, b + 2)
	local stack = {}
	local cnt = dosbox.readw(dg, OFF.stack_count)
	if cnt > 0 and cnt <= 9 then                                 -- the unit window's order = _unit_stack   /* CLAUDE */
		for k = 0, cnt - 1 do
			local i = H.s16(dosbox.readw(dg, OFF.stack_base + k * 4))
			if i >= 0 and i < n then
				local u = off + i * OFF.unit_size
				stack[#stack + 1] = { idx = i, type = dosbox.readb(seg, u + 0x05), moves = H.s16(dosbox.readb(seg, u + 0x08)),
				                      wx = dosbox.readb(seg, u), wy = dosbox.readb(seg, u + 1), wp = dosbox.readb(seg, u + 2) }
			end
		end
		return stack
	end
	if n > 0 and n < 2000 then
		for i = 0, n - 1 do
			local u = off + i * OFF.unit_size
			if dosbox.readb(seg, u + OFF.unit_owner) == 0 and dosbox.readb(seg, u) == wx
			   and dosbox.readb(seg, u + 1) == wy and dosbox.readb(seg, u + 2) == wp then
				stack[#stack + 1] = { idx = i, type = dosbox.readb(seg, u + 0x05), moves = H.s16(dosbox.readb(seg, u + 0x08)),
				                      wx = wx, wy = wy, wp = wp }
			end
		end
	end
	return stack
end

-- Unit-window icons (3 columns x 3 rows of 21x27 hidden fields at x 246/269/292,
-- y 78/107/136), in stack order.
function H.unit_icons(list)
	local icons = {}
	for _, f in ipairs(list) do
		if f.vis and f.t == 7 and (f.x1 == 246 or f.x1 == 269 or f.x1 == 292) and (f.x2 - f.x1) == 21 and f.y1 >= 78 and f.y1 <= 140 then
			icons[#icons + 1] = f
		end
	end
	table.sort(icons, function(a, b) if a.y1 ~= b.y1 then return a.y1 < b.y1 end return a.x1 < b.x1 end)
	return icons
end
local deselected = {}   -- "turn:leader:k" -> true once icon k was clicked off
-- Per-settler walking episodes, matched by POSITION because unit indexes shift when
-- units die (og_style23: two settlers shared one global state and never turned).
-- ep = { dir, origin = {wx,wy}, extra, stuck, pos = expected "x,y" now, prev = "x,y"
-- before the last order, seen = turn }   /* CLAUDE */
-- (declarations the episode rewrite had dropped)   /* CLAUDE */
local DIR_VEC = { right = { 1, 0 }, down = { 0, 1 }, left = { -1, 0 }, up = { 0, -1 } }
local settler_task = nil       -- { stage = "city"|"activate"|"move", settler = idx, since = tick, first_done = bool, recover = bool }
-- Boss (2026-12-03): heuristics for where a city goes and who escorts the settler, with a term for the turn.
-- OG_STYLE_SITE_D="neutral:lair:wizard" base distances a site must keep (Chebyshev), OG_STYLE_SITE_T=turns per
-- extra tile of required distance, OG_STYLE_ESCORT_RULE=threat (escort = base + 1 per threat class within reach of
-- the capital + 1 per 150 turns, capped by OG_STYLE_ESCORT_MAX and by what the city can spare).   /* CLAUDE */
MAP.build_colony = os.getenv("OG_STYLE_BUILD_COLONY")   -- build order for every own city but the first (colonies: small production, walls and cheap units first)   /* CLAUDE */
-- Boss's "expansion that pays" (2026-12-03): colonies cannot build their own defence; the capital sends it.
-- OG_STYLE_REINFORCE=N: when a colony holds fewer than OG_STYLE_REINFORCE_MIN units (default: the garrison
-- floor) and the capital can spare N while keeping floor+1, a party of N (strongest first) is selected
-- through the City screen like a settler party and walked to that colony by the settler path code.   /* CLAUDE */
-- Boss (2026-12-04): a player learns what guards a lair from the scouting prompt, not from the game's record.
-- OG_STYLE_SCOUT=r: one unit at a time (the capital's weakest) walks to an intact lair or node within r of any own
-- city, steps onto it, the prompt "Scouts have spotted <guard> within the <kind>. Do you wish to enter?" is read
-- through the game's own text pointer (the words on screen), answered No, remembered for the game and appended to
-- lair-reports.tsv; then the scout walks home. Positions and kinds come from what the map draws.   /* CLAUDE */
MAP.scout = tonumber(os.getenv("OG_STYLE_SCOUT") or "0") or 0
MAP.scout_targets = os.getenv("OG_STYLE_SCOUT_TARGETS") or "lairs,nodes"
MAP.lair_kind = { [0] = "Tower", "Chaos Node", "Nature Node", "Sorcery Node", "Cave", "Dungeon", "Ancient Temple", "Keep", "Monster Lair", "Ruins", "Fallen Temple" }
-- Clearing (Boss, 2026-12-04: radius 3 first, then up; the turtle razes a captured neutral city, expansion holds it).
-- OG_STYLE_CLEAR=r: a reported lair/node (scouted first) within r of an own city is attacked by a party of
-- OG_STYLE_CLEAR_PARTY units (strongest first) when the capital can spare them keeping OG_STYLE_CLEAR_KEEP; the
-- party answers Yes at the prompt, Auto resolves the fight, the loot box is logged, the party walks home. Guards
-- named in the report that are on the avoid list (OG_STYLE_CLEAR_AVOID, comma list) are left alone. OG_STYLE_RAZE=
-- raze|hold answers the raze prompt after a captured neutral city (targets "cities").   /* CLAUDE */
MAP.clear = tonumber(os.getenv("OG_STYLE_CLEAR") or "0") or 0
MAP.clear_party = tonumber(os.getenv("OG_STYLE_CLEAR_PARTY") or "3") or 3
MAP.clear_keep = tonumber(os.getenv("OG_STYLE_CLEAR_KEEP") or "")
MAP.clear_targets = os.getenv("OG_STYLE_CLEAR_TARGETS") or "lairs,nodes"
MAP.clear_avoid = os.getenv("OG_STYLE_CLEAR_AVOID") or "Drake,Hydra,Efreet,Death Knight,Demon Lord,Colossus,Behemoth,Great Wyrm,Djinn,Arch Angel,Storm Giant,Chimera,Basilisk,Gorgon,Earth Elemental,Fire Elemental,Air Elemental"
MAP.raze = os.getenv("OG_STYLE_RAZE") or "hold"
-- Rough estimates across games (Boss: remember, but only roughly): OG_STYLE_LAIR_PRIOR = a TSV written by
-- og-lairs.py (kind, guard, max_units, fights, wins) from prompts and the battles that followed them.   /* CLAUDE */
MAP.lair_prior = (function()
	local t, f = {}, os.getenv("OG_STYLE_LAIR_PRIOR") and io.open(os.getenv("OG_STYLE_LAIR_PRIOR"), "r")
	if f then
		for line in f:lines() do
			local kind, guard, mx = line:match("^([^\t]+)\t([^\t]+)\t(%d+)")
			if kind and kind ~= "kind" then t[kind .. "|" .. guard] = tonumber(mx) end
		end
		f:close()
	end
	return t
end)()
MAP.reinforce = tonumber(os.getenv("OG_STYLE_REINFORCE") or "0") or 0
MAP.reinforce_min = tonumber(os.getenv("OG_STYLE_REINFORCE_MIN") or "")
MAP.reinforce_keep = tonumber(os.getenv("OG_STYLE_REINFORCE_KEEP") or "")   -- units the capital keeps when sending a party (default: floor + 1; exp27: that stops most parties)   /* CLAUDE */
MAP.site = (function()
	local d = os.getenv("OG_STYLE_SITE_D") or ""
	local a, b, c = d:match("^(%d+):(%d+):(%d+)$")
	return { neutral = tonumber(a) or 0, lair = tonumber(b) or 0, wizard = tonumber(c) or 0, on = a ~= nil,
	         step = tonumber(os.getenv("OG_STYLE_SITE_T") or "150") or 150,
	         escort_rule = os.getenv("OG_STYLE_ESCORT_RULE") or "fixed", escort_max = tonumber(os.getenv("OG_STYLE_ESCORT_MAX") or "3") or 3 }
end)()
-- /* CLAUDE 2026-12-10 */ Boss's site doctrine (2026-12-09): max pop first (river, coast, grassland), then production
-- (hills/mountains), every city as close to the frontier as possible, a few further out for terrain specials. Scored with
-- the OG Surveyor's own arithmetic (ReMoM CITYCALC.c Compute_Base_Values_For_Map_Square; Terrain.c Square_Food_x2,
-- Square_Production_Bonus, Square_Gold_Bonus) over EXPLORED squares only: the numbers the Surveyor shows a player.
-- OG_STYLE_SITE=survey turns it on (default "ai": the nearest-square rule above). OG_STYLE_SURVEY_W="pop=10,prod=2,gold=0.2,spec=5,dist=2,unexp=3"
-- are the weights; OG_STYLE_SURVEY_R the search radius around the settler (Chebyshev, default 7).
MAP.survey = (function()
	local w = {}
	for k, v in string.gmatch(os.getenv("OG_STYLE_SURVEY_W") or "", "(%a+)=([%d%.%-]+)") do w[k] = tonumber(v) end
	return { on = (os.getenv("OG_STYLE_SITE") or "ai") == "survey", pop = w.pop or 10, prod = w.prod or 2, gold = w.gold or 0.2,
			 spec = w.spec or 5, dist = w.dist or 2, unexp = w.unexp or 3, radius = tonumber(os.getenv("OG_STYLE_SURVEY_R") or "7") or 7 }
end)()
-- /* CLAUDE 2026-12-10 */ Exploration (Boss: both starting units scout; a Magic Spirit is the cheap scout: no gold, no food, over water).
-- OG_STYLE_EXPLORE=T: until turn T, OG_STYLE_EXPLORE_UNITS (default 1) of the capital's units walk toward the nearest
-- unexplored squares (the city keeps OG_STYLE_EXPLORE_KEEP, default 1), then walk home. OG_STYLE_CAST_SPIRIT=N: keep N
-- Magic Spirits (spell 201, 30 mana) cast from the spellbook; a spirit explores for the whole game, water included.
MAP.finish = { on = (os.getenv("OG_STYLE_FINISH") or "0") ~= "0" }   -- /* CLAUDE 2026-12-10 */ finish the item in progress before any other pick (round 9: Settlers kept absorbing the walls' Prod_Accu)
STACK.explore = { until_turn = tonumber(os.getenv("OG_STYLE_EXPLORE") or "0") or 0, units = tonumber(os.getenv("OG_STYLE_EXPLORE_UNITS") or "1") or 1,
				  keep = tonumber(os.getenv("OG_STYLE_EXPLORE_KEEP") or "1") or 1, spirits = tonumber(os.getenv("OG_STYLE_CAST_SPIRIT") or "0") or 0,
				  near = tonumber(os.getenv("OG_STYLE_EXPLORE_NEAR") or "1") or 1,   -- ring-first exploring (round 8b)
				  field = {}, sent = 0, cast = nil, cast_turn = -1, cast_fail = 0, casts = 0, moved = {} }
H.MAGIC_SPIRIT, H.MAGIC_SPIRIT_SPELL = 154, 201                       -- ut_Magic_Spirit (UNITTYPE.h), spells_list index of Magic Spirit (Arcane 1)
H.MINERAL_NAME = { [1] = "Iron", [2] = "Coal", [3] = "Silver", [4] = "Gold", [5] = "Gems", [6] = "Mithril", [7] = "Adamantium", [8] = "Quork", [9] = "Crysx" }
H.MINERAL_WEIGHT = { [1] = 1, [2] = 1, [3] = 1, [4] = 1.5, [5] = 2, [6] = 2, [7] = 3, [8] = 1, [9] = 1.5 }   -- Boss's "high priority terrain specials" term, relative
STACK.garrison_late = (function() local v = os.getenv("OG_STYLE_GARRISON_LATE"); if v then local t, g = v:match("^(%d+):(%d+)$"); if t then return { turn = tonumber(t), target = tonumber(g) } end end end)()   -- OG_STYLE_GARRISON_LATE="150:7": from that turn the garrison target drops (exp20: expansion vs survival)   /* CLAUDE */
local GARRISON_HOLD = 4        -- ticks the garrison-icon press is held (>= 1 input poll)
local settler_fails = 0        -- settler-task failures this turn; 2 -> give the stack Done and move on
local last_turn_tick = 0       -- tick of the last turn change (stall watchdog)
local dipl_seen = false        -- one DIPLOMACY log line per screen visit   /* CLAUDE */
local food_task = nil          -- { stage = "open"|"farm"|"leave", city, since, last_farmers, clicked }   /* CLAUDE */
local food_maxed = {}          -- cities whose non-rebel citizens are all farmers (reset each turn)
-- /* CLAUDE 2026-12-09 */ farmer trim (OG_STYLE_FARMER_TRIM=1): the food task above only ever ADDS farmers, and the game keeps the
-- count when population falls (a Settlers) or food buildings arrive, so capitals ran 3-4 farmers of 4 citizens for 100 turns
-- (rounds 1-3). While total food >= KEEP + 2, give one farmer back to the workers in the city with the most farmers; the
-- game clamps at its own minimum (City_Minimum_Farmers), an overshoot below 0 food is clicked back at once.
local TRIM        = (os.getenv("OG_STYLE_FARMER_TRIM") or "0") ~= "0"
local TRIM_KEEP   = tonumber(os.getenv("OG_STYLE_FARMER_TRIM_KEEP") or "2") or 2   -- food surplus to keep (units join later)
local trim_maxed, trim_count = {}, 0
local STALL_TICKS = tonumber(os.getenv("OG_STALL_TICKS") or "600")    -- 60 s emulated without a turn change = stall
local EPISODES = {}
local settler_episodes = 0
function H.pos_key(wx, wy) return string.format("%d,%d", wx, wy) end
function H.new_episode(wx, wy)
	settler_episodes = settler_episodes + 1
	local ep = { dir = MOVE_KEYS[((settler_episodes - 1) % #MOVE_KEYS) + 1], origin = { wx, wy }, extra = 0, stuck = 0,
	             pos = H.pos_key(wx, wy), prev = nil, seen = 0 }
	EPISODES[#EPISODES + 1] = ep
	return ep
end
function H.turn_episode(ep, wx, wy)                     -- next compass direction; the new leg starts here
	settler_episodes = settler_episodes + 1
	ep.dir = MOVE_KEYS[((settler_episodes - 1) % #MOVE_KEYS) + 1]
	ep.origin, ep.extra, ep.stuck = { wx, wy }, 0, 0
end
function H.episode_target(ep)
	local d = DIR_VEC[ep.dir]
	local steps = STYLE_SETTLE_STEPS + ep.extra
	return (ep.origin[1] + d[1] * steps) % MAP.world_w, math.max(0, math.min(39, ep.origin[2] + d[2] * steps))
end
function H.drop_episode(ep)
	for i, e in ipairs(EPISODES) do if e == ep then table.remove(EPISODES, i); return end end
end

-- Screen centre of a world tile, nil when off view (view origin _map_x/_map_y).
function H.tile_screen(wx, wy)
	local gx, gy = H.s16(dosbox.readw(dg, MAP.grid_x)), H.s16(dosbox.readw(dg, MAP.grid_y))
	local vx, vy = (wx - gx) % MAP.world_w, wy - gy
	if vx >= 0 and vx < MAP.cols and vy >= 0 and vy < MAP.rows then
		return MAP.x0 + vx * MAP.tw + MAP.tw / 2, MAP.y0 + vy * MAP.th + MAP.th / 2
	end
	return nil
end

-- Reinforcement check: the thinnest own colony (not the first own city) below the threshold, and the
-- capital's strongest non-settler unit as the party's lead, when the capital can spare the party.
-- Returns lead idx, capital screen x, y, target wx, wy, wp, capital garrison, colony garrison; nil otherwise.
-- Powered by Claude.
function H.reinforcement_needed(party)
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	if n <= 0 or n > 2000 then return nil end
	local useg, uoff = H.read_far(dg, OFF.units_ptr)
	local nu = dosbox.readw(dg, OFF.units_n)
	if nu <= 0 or nu >= 2000 then return nil end
	local function garrison(wx, wy, wp)
		local g = 0
		for u = 0, nu - 1 do
			local ub = uoff + u * OFF.unit_size
			if dosbox.readb(useg, ub + OFF.unit_owner) == 0 and dosbox.readb(useg, ub) == wx and dosbox.readb(useg, ub + 1) == wy and dosbox.readb(useg, ub + 2) == wp then g = g + 1 end
		end
		return g
	end
	local cap, cx, cy, cp = nil, nil, nil, nil
	local best, bx, by, bp, bg = nil, nil, nil, nil, nil
	local threshold = MAP.reinforce_min or STYLE_GARRISON_FLOOR
	for i = 0, n - 1 do
		local b = off + i * OFF.city_size
		if dosbox.readb(seg, b + OFF.city_owner) == 0 and dosbox.readb(seg, b + OFF.city_size_b) > 0 then
			local wx, wy, wp = dosbox.readb(seg, b + 0x0F), dosbox.readb(seg, b + 0x10), dosbox.readb(seg, b + 0x11)
			if not cap then cap, cx, cy, cp = i, wx, wy, wp
			else
				local g = garrison(wx, wy, wp)
				if wp == cp and g < threshold and (not best or g < bg) then best, bx, by, bp, bg = i, wx, wy, wp, g end
			end
		end
	end
	if not cap or not best then return nil end
	local cg = garrison(cx, cy, cp)
	if cg - party < (MAP.reinforce_keep or (STYLE_GARRISON_FLOOR + 1)) then return nil end
	local sx, sy = H.tile_screen(cx, cy)
	if not sx then return nil end
	local lead, lt, ll = nil, -1, -1
	for u = 0, nu - 1 do
		local ub = uoff + u * OFF.unit_size
		if dosbox.readb(useg, ub + OFF.unit_owner) == 0 and dosbox.readb(useg, ub) == cx and dosbox.readb(useg, ub + 1) == cy and dosbox.readb(useg, ub + 2) == cp then
			local t = dosbox.readb(useg, ub + 0x05)
			if not SETTLER_TYPES[t] then
				local tier, lvl = UNIT_TIER[t] or 0, dosbox.readb(useg, ub + OFF.u_level)
				if tier > lt or (tier == lt and lvl > ll) then lead, lt, ll = u, tier, lvl end
			end
		end
	end
	if not lead then return nil end
	return lead, sx, sy, bx, by, bp, cg, bg, cx, cy
end

-- Scouting target: the nearest unreported intact lair/node (map-visible kinds) within MAP.scout of any own city on
-- the capital's plane, and the capital's weakest non-settler unit as the scout, when the capital can spare one.
-- Returns lead, capital screen x, y, target wx, wy, wp, kind name, capital wx, wy, capital garrison. Powered by Claude.
function H.scout_target()
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	if n <= 0 or n > 200 then return nil end
	local own, cap = {}, nil
	for i = 0, n - 1 do
		local b = off + i * OFF.city_size
		if dosbox.readb(seg, b + OFF.city_owner) == 0 and dosbox.readb(seg, b + OFF.city_size_b) > 0 then
			local c = { wx = dosbox.readb(seg, b + 0x0F), wy = dosbox.readb(seg, b + 0x10), wp = dosbox.readb(seg, b + 0x11) }
			own[#own + 1] = c; cap = cap or c
		end
	end
	if not cap then return nil end
	local want_lairs, want_nodes = MAP.scout_targets:find("lairs") ~= nil, MAP.scout_targets:find("nodes") ~= nil
	local best, bd = nil, 99
	seg, off = H.read_far(dg, OFF.lairs_ptr)
	for i = 0, OFF.lairs_n - 1 do
		local r = off + i * OFF.lair_size
		local x, y, p, intact, t = dosbox.readb(seg, r), dosbox.readb(seg, r + 1), dosbox.readb(seg, r + 2), dosbox.readb(seg, r + 3), dosbox.readb(seg, r + 4)
		if p == cap.wp and intact ~= 0 and ((t >= 4 and want_lairs) or (t >= 1 and t <= 3 and want_nodes)) then
			local key = string.format("%d,%d", x, y)
			if not (STACK.reports and STACK.reports[key]) then
				local near = false
				for _, c in ipairs(own) do
					local dx = math.abs(c.wx - x); dx = math.min(dx, MAP.world_w - dx)
					if math.max(dx, math.abs(c.wy - y)) <= MAP.scout then near = true end
				end
				if near then
					local dx = math.abs(cap.wx - x); dx = math.min(dx, MAP.world_w - dx)
					local d = math.max(dx, math.abs(cap.wy - y))
					if d < bd then best, bd = { x = x, y = y, kind = MAP.lair_kind[t] or tostring(t) }, d end
				end
			end
		end
	end
	if not best then return nil end
	local useg, uoff = H.read_far(dg, OFF.units_ptr)
	local nu = dosbox.readw(dg, OFF.units_n)
	if nu <= 0 or nu >= 2000 then return nil end
	local cg, lead, lt, ll = 0, nil, 99, 99
	for u = 0, nu - 1 do
		local ub = uoff + u * OFF.unit_size
		if dosbox.readb(useg, ub + OFF.unit_owner) == 0 and dosbox.readb(useg, ub) == cap.wx and dosbox.readb(useg, ub + 1) == cap.wy and dosbox.readb(useg, ub + 2) == cap.wp then
			cg = cg + 1
			local t = dosbox.readb(useg, ub + 0x05)
			if not SETTLER_TYPES[t] then
				local tier, lvl = UNIT_TIER[t] or 0, dosbox.readb(useg, ub + OFF.u_level)
				if tier < lt or (tier == lt and lvl < ll) then lead, lt, ll = u, tier, lvl end   -- the weakest goes scouting   /* CLAUDE */
			end
		end
	end
	if not lead or cg - 1 < (MAP.reinforce_keep or (STYLE_GARRISON_FLOOR + 1)) then return nil end
	local sx, sy = H.tile_screen(cap.wx, cap.wy)
	if not sx then return nil end
	return lead, sx, sy, best.x, best.y, cap.wp, best.kind, cap.wx, cap.wy, cg
end

-- Clearing target: a lair/node already reported this game (STACK.reports) within MAP.clear of an own city, whose
-- report names no avoided guard; plus, with "cities" in the targets, the nearest neutral city in range (no report
-- needed: a city is a city). The capital's strongest non-settler unit leads a party of MAP.clear_party when the
-- capital keeps MAP.clear_keep (default: the garrison floor). Returns lead, capital screen x, y, target wx, wy,
-- wp, kind, capital wx, wy, capital garrison, party. Powered by Claude.
function H.clear_target()
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	if n <= 0 or n > 200 then return nil end
	local own, cap, neutral = {}, nil, {}
	for i = 0, n - 1 do
		local b = off + i * OFF.city_size
		local o = dosbox.readb(seg, b + OFF.city_owner)
		local c = { wx = dosbox.readb(seg, b + 0x0F), wy = dosbox.readb(seg, b + 0x10), wp = dosbox.readb(seg, b + 0x11) }
		if o == 0 and dosbox.readb(seg, b + OFF.city_size_b) > 0 then own[#own + 1] = c; cap = cap or c
		elseif o >= 5 then neutral[#neutral + 1] = c end
	end
	if not cap then return nil end
	local function in_range(x, y)
		for _, c in ipairs(own) do
			local dx = math.abs(c.wx - x); dx = math.min(dx, MAP.world_w - dx)
			if math.max(dx, math.abs(c.wy - y)) <= MAP.clear then return true end
		end
		return false
	end
	local function dcap(x, y) local dx = math.abs(cap.wx - x); dx = math.min(dx, MAP.world_w - dx); return math.max(dx, math.abs(cap.wy - y)) end
	local best, bd, bkind = nil, 99, nil
	local want_lairs, want_nodes, want_cities = MAP.clear_targets:find("lairs") ~= nil, MAP.clear_targets:find("nodes") ~= nil, MAP.clear_targets:find("cities") ~= nil
	if STACK.reports then
		seg, off = H.read_far(dg, OFF.lairs_ptr)
		for i = 0, OFF.lairs_n - 1 do
			local r = off + i * OFF.lair_size
			local x, y, p, intact, t = dosbox.readb(seg, r), dosbox.readb(seg, r + 1), dosbox.readb(seg, r + 2), dosbox.readb(seg, r + 3), dosbox.readb(seg, r + 4)
			local rep_ = STACK.reports[string.format("%d,%d", x, y)]
			if rep_ and p == cap.wp and intact ~= 0 and ((t >= 4 and want_lairs) or (t >= 1 and t <= 3 and want_nodes)) and in_range(x, y) then
				local avoid = false
				for name in MAP.clear_avoid:gmatch("[^,]+") do if rep_:find(name) then avoid = true end end
				local key, kind = string.format("%d,%d", x, y), MAP.lair_kind[t] or tostring(t)
				local guard = rep_:match("spotted a?n? ?(.-) within") or "?"
				local mem = STACK.fights and STACK.fights[key]
				local est = (mem and mem.max_enemy) or MAP.lair_prior[kind .. "|" .. guard] or 2   -- what we saw here, else the pooled prior, else unknown   /* CLAUDE */
				if mem and (mem.attempts >= 2 or (mem.lost and MAP.clear_party <= mem.last_party)) then avoid = true end   -- beaten twice, or no bigger party available   /* CLAUDE */
				if not avoid and dcap(x, y) < bd then best, bd, bkind = { x = x, y = y, need = est + 1, guard = guard }, dcap(x, y), kind end
			end
		end
	end
	if want_cities then
		-- Boss (2026-12-04): a right-click on a neutral or enemy city opens the Enemy City window, which shows the
		-- garrison exactly. The look (H.city_look) is done first and remembered; the party must outnumber it.   /* CLAUDE */
		for _, c in ipairs(neutral) do
			local look = STACK.looks and STACK.looks[string.format("%d,%d", c.wx, c.wy)]
			if c.wp == cap.wp and in_range(c.wx, c.wy) and look and dcap(c.wx, c.wy) < bd then best, bd, bkind = { x = c.wx, y = c.wy, garrison = look.garrison }, dcap(c.wx, c.wy), "Neutral City" end
		end
	end
	if not best then return nil end
	local useg, uoff = H.read_far(dg, OFF.units_ptr)
	local nu = dosbox.readw(dg, OFF.units_n)
	if nu <= 0 or nu >= 2000 then return nil end
	local cg, lead, lt, ll = 0, nil, -1, -1
	for u = 0, nu - 1 do
		local ub = uoff + u * OFF.unit_size
		if dosbox.readb(useg, ub + OFF.unit_owner) == 0 and dosbox.readb(useg, ub) == cap.wx and dosbox.readb(useg, ub + 1) == cap.wy and dosbox.readb(useg, ub + 2) == cap.wp then
			cg = cg + 1
			local t = dosbox.readb(useg, ub + 0x05)
			if not SETTLER_TYPES[t] then
				local tier, lvl = UNIT_TIER[t] or 0, dosbox.readb(useg, ub + OFF.u_level)
				if tier > lt or (tier == lt and lvl > ll) then lead, lt, ll = u, tier, lvl end
			end
		end
	end
	local keep = MAP.clear_keep or STYLE_GARRISON_FLOOR
	local party = math.min(MAP.clear_party, cg - keep)
	if best.garrison then if party <= best.garrison then return nil end end   -- outnumber what the window showed   /* CLAUDE */
	if best.need and party < best.need then return nil end                       -- the estimate wants more than the capital can spare   /* CLAUDE */
	if not lead or party < 2 then return nil end
	local sx, sy = H.tile_screen(cap.wx, cap.wy)
	if not sx then return nil end
	return lead, sx, sy, best.x, best.y, cap.wp, bkind, cap.wx, cap.wy, cg, party
end

-- The nearest neutral city within MAP.clear of an own city, on view and not yet looked at (STACK.looks):
-- wx, wy, screen x, y. Powered by Claude.
function H.city_to_look()
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	if n <= 0 or n > 200 then return nil end
	local own, cands = {}, {}
	for i = 0, n - 1 do
		local b = off + i * OFF.city_size
		local o = dosbox.readb(seg, b + OFF.city_owner)
		local c = { wx = dosbox.readb(seg, b + 0x0F), wy = dosbox.readb(seg, b + 0x10), wp = dosbox.readb(seg, b + 0x11) }
		if o == 0 then own[#own + 1] = c elseif o >= 5 then cands[#cands + 1] = c end
	end
	for _, c in ipairs(cands) do
		if not (STACK.looks and STACK.looks[string.format("%d,%d", c.wx, c.wy)]) then
			for _, o in ipairs(own) do
				local dx = math.abs(o.wx - c.wx); dx = math.min(dx, MAP.world_w - dx)
				if o.wp == c.wp and math.max(dx, math.abs(o.wy - c.wy)) <= MAP.clear then
					local sx, sy = H.tile_screen(c.wx, c.wy)
					if sx then return c.wx, c.wy, sx, sy end
				end
			end
		end
	end
	return nil
end
-- The garrison the Enemy City window shows: the units on that tile (the window draws exactly those).
-- Returns count and a name list. Powered by Claude.
function H.city_garrison_seen(wx, wy, wp)
	local useg, uoff = H.read_far(dg, OFF.units_ptr)
	local nu = dosbox.readw(dg, OFF.units_n)
	local g, names = 0, {}
	if nu > 0 and nu < 2000 then
		for u = 0, nu - 1 do
			local ub = uoff + u * OFF.unit_size
			if dosbox.readb(useg, ub) == wx and dosbox.readb(useg, ub + 1) == wy and dosbox.readb(useg, ub + 2) == wp and dosbox.readb(useg, ub + OFF.unit_owner) ~= 0 then
				g = g + 1; local t = dosbox.readb(useg, ub + 0x05); names[#names + 1] = (UNIT_NAME[t] or tostring(t)) .. "L" .. dosbox.readb(useg, ub + OFF.u_level)
			end
		end
	end
	return g, table.concat(names, " ")
end

-- The own city on view with the smallest garrison whose production is a real item (not Housing / Trade
-- Goods): index, screen x, y, construction id; for the Buy task (Boss: the second city needs the same
-- floor; purchases go where the defence is thinnest). Powered by Claude.
function H.buy_city()
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	if n <= 0 or n > 2000 then return nil end
	local useg, uoff = H.read_far(dg, OFF.units_ptr)
	local nu = dosbox.readw(dg, OFF.units_n)
	local best, bi, bsx, bsy, bcons = nil, nil, nil, nil, nil
	for i = 0, n - 1 do
		local b = off + i * OFF.city_size
		if dosbox.readb(seg, b + OFF.city_owner) == 0 and dosbox.readb(seg, b + OFF.city_size_b) > 0 then
			local cons = H.s16(dosbox.readw(seg, b + 0x1C))
			if not IDLE_PRODUCTION[cons] and not (FOOD.units and cons >= 100 and not FOOD.ok) then   -- no unit purchases while food <= 0   /* CLAUDE */
				local wx, wy, wp = dosbox.readb(seg, b + 0x0F), dosbox.readb(seg, b + 0x10), dosbox.readb(seg, b + 0x11)
				local sx, sy = H.tile_screen(wx, wy)
				if sx then
					local g = 0
					if nu > 0 and nu < 2000 then
						for u = 0, nu - 1 do
							local ub = uoff + u * OFF.unit_size
							if dosbox.readb(useg, ub + OFF.unit_owner) == 0 and dosbox.readb(useg, ub) == wx and dosbox.readb(useg, ub + 1) == wy and dosbox.readb(useg, ub + 2) == wp then g = g + 1 end
						end
					end
					if not best or g < best then best, bi, bsx, bsy, bcons = g, i, sx, sy, cons end
				end
			end
		end
	end
	return bi, bsx, bsy, bcons
end
function H.point_rect(x, y) return { x1 = x - 1, y1 = y - 1, x2 = x + 1, y2 = y + 1 } end

-- Human settlers on the map: { idx, wx, wy, wp }.   /* CLAUDE */
function H.human_settlers()
	local seg, off = H.read_far(dg, OFF.units_ptr)
	local n = dosbox.readw(dg, OFF.units_n)
	local out = {}
	if n <= 0 or n >= 2000 then return out end
	for i = 0, n - 1 do
		local u = off + i * OFF.unit_size
		if dosbox.readb(seg, u + OFF.unit_owner) == 0 and SETTLER_TYPES[dosbox.readb(seg, u + 0x05)] then
			out[#out + 1] = { idx = i, wx = dosbox.readb(seg, u), wy = dosbox.readb(seg, u + 1), wp = dosbox.readb(seg, u + 2) }
		end
	end
	return out
end
-- exp36 settler waves (OG_STYLE_SETTLER_WAVE=N): a settler standing in an own city waits (Done) until N human settlers
-- exist; the wave then stays open until none is left (Boss founded 3 cities in turns 103-109 and 3 in 175-182). Powered by Claude.   /* CLAUDE */
function H.wave_hold(settler)
	if BOSS.wave <= 0 or BOSS.wave_open then return false end
	return H.city_index_at(settler.wx, settler.wy, settler.wp) ~= nil
end
-- Settler outcome counters for metrics.json (Boss: capture the metrics, explain the
-- pump). Count-based: unit indices shift when the game removes a unit, so per turn
-- the change in the number of human settlers is explained by cities gained through
-- founding (city delta minus captures), the rest is built (+) or lost (-). A build
-- and a loss in the same turn cancel out (rare).   /* CLAUDE */
local SETTLER_SNAP, track_combat_prev, OWN_CITY_TILES = {}, 0, {}
local CITY_OWNER_AT = {}                                  -- "x,y:p" -> owner for every city, refreshed each turn (combat_read_valid uses it)   /* CLAUDE */
function H.own_city_tiles()
	-- set of "x,y:p" for the human's cities, to tell a founding from a settler lost inside a city   /* CLAUDE */
	local set, all = {}, {}
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	if n > 0 and n <= 200 then
		for i = 0, n - 1 do
			local c = off + i * OFF.city_size
			local k = string.format("%d,%d:%d", dosbox.readb(seg, c + 0x0F), dosbox.readb(seg, c + 0x10), dosbox.readb(seg, c + 0x11))
			all[k] = H.s8b(dosbox.readb(seg, c + OFF.city_owner))
			if all[k] == 0 then set[k] = true end
		end
		CITY_OWNER_AT = all
	end
	return set
end
function H.settler_home_dist(wx, wy)
	-- Chebyshev distance (x wraps at 60) to the nearest human city; -1 without one   /* CLAUDE */
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	local best = -1
	if n <= 0 or n > 200 then return best end
	for i = 0, n - 1 do
		local c = off + i * OFF.city_size
		if dosbox.readb(seg, c + OFF.city_owner) == 0 then
			local dx = math.abs(dosbox.readb(seg, c + 0x0F) - wx); if dx > 30 then dx = 60 - dx end
			local d = math.max(dx, math.abs(dosbox.readb(seg, c + 0x10) - wy))
			if best < 0 or d < best then best = d end
		end
	end
	return best
end
-- "  stacks: (20,23)x8 (19,23)x2 ..." : every human unit grouped by tile, so a garrison walk-out
-- shows up turn by turn (exp15: p0_cap_garrison 8 -> 0 with no battle). Powered by Claude.
-- True for a few ticks after a Done was sent. A right-click on a city tile in that window lands in the
-- same input poll as the Done release and becomes a move order for the still-selected stack (exp15/16:
-- the capital's garrison walked to the second city after "open city 29"). _unit (BD8E) keeps the last
-- leader even when nothing is selected, so it cannot serve as the test (smoke: stall at turn 1). Powered by Claude.
function STACK.recent_done()
	return STACK.done_tick ~= nil and tick - STACK.done_tick < 4
end
function STACK.human_note()   -- on STACK: the main chunk is at Lua's 200-local limit   /* CLAUDE */
	local seg, off = H.read_far(dg, OFF.units_ptr)
	local n = dosbox.readw(dg, OFF.units_n)
	if n <= 0 or n >= 2000 then return "" end
	local by, order = {}, {}
	for i = 0, n - 1 do
		local u = off + i * OFF.unit_size
		if dosbox.readb(seg, u + OFF.unit_owner) == 0 then
			local k = string.format("(%d,%d,%d)", dosbox.readb(seg, u), dosbox.readb(seg, u + 1), dosbox.readb(seg, u + 2))
			if not by[k] then by[k] = 0; order[#order + 1] = k end
			by[k] = by[k] + 1
		end
	end
	local parts = {}
	for _, k in ipairs(order) do parts[#parts + 1] = k .. "x" .. by[k] end
	return #parts > 0 and ("  stacks: " .. table.concat(parts, " ")) or ""
end
function H.settler_snapshot()
	-- each human settler with its escort count (other human units on its tile) and distance home   /* CLAUDE */
	local snap = {}
	local seg, off = H.read_far(dg, OFF.units_ptr)
	local n = dosbox.readw(dg, OFF.units_n)
	for _, v in ipairs(H.human_settlers()) do
		local esc = 0
		if n > 0 and n < 2000 then
			for i = 0, n - 1 do
				local u = off + i * OFF.unit_size
				if i ~= v.idx and dosbox.readb(seg, u + OFF.unit_owner) == 0 and dosbox.readb(seg, u) == v.wx and dosbox.readb(seg, u + 1) == v.wy and dosbox.readb(seg, u + 2) == v.wp then esc = esc + 1 end
			end
		end
		snap[#snap + 1] = { idx = v.idx, wx = v.wx, wy = v.wy, wp = v.wp, esc = esc, dh = H.settler_home_dist(v.wx, v.wy) }
	end
	return snap
end
function H.track_settlers(turn)
	local snap = H.settler_snapshot()
	local ns = #snap
	if track_settlers_prev then
		local gained = (human_cities - track_cities_prev) - (captures - track_captures_prev)
		if gained < 0 then gained = 0 end
		local d = ns - track_settlers_prev + gained
		settlers_founded = settlers_founded + gained
		if d >= 0 then settlers_built = settlers_built + d else settlers_lost = settlers_lost - d end
		if d < 0 or gained > 0 then
			-- Boss: log where and how each settler ends (loss vs founding)   /* CLAUDE */
			local now, cities_now = {}, H.own_city_tiles()
			for _, v in ipairs(snap) do now[H.pos_key(v.wx, v.wy) .. ":" .. v.wp] = true end
			for _, v in ipairs(SETTLER_SNAP) do
				local k = H.pos_key(v.wx, v.wy) .. ":" .. v.wp
				if not now[k] then
					-- founded = a NEW own city stands where it was; lost in a city (d_home 0) = disbanded (food) or absorbed   /* CLAUDE */
					local founded = cities_now[k] and not OWN_CITY_TILES[k]
					H.log("SETTLER %s turn=%d at=(%d,%d,%d) d_home=%d escorts=%d combat_this_turn=%s in_city=%s", founded and "FOUNDED" or "LOST",
						turn, v.wx, v.wy, v.wp, v.dh, v.esc, tostring(combat_seq > track_combat_prev), tostring(OWN_CITY_TILES[k] == true))
				end
			end
		end
	end
	if first_found_turn < 0 and human_cities >= 2 then first_found_turn = turn end
	track_settlers_prev, track_cities_prev, track_captures_prev = ns, human_cities, captures
	SETTLER_SNAP, track_combat_prev, OWN_CITY_TILES = snap, combat_seq, H.own_city_tiles()
end
-- The episode of the settler at (wx,wy): the one expecting it there, else the one
-- whose last order started there and whose settler is not standing where expected
-- (the move failed), else a new episode with the next compass direction.   /* CLAUDE */
function H.episode_for(u)
	local pos = H.pos_key(u.wx, u.wy)
	for _, ep in ipairs(EPISODES) do if ep.pos == pos then return ep end end
	local occupied = {}
	for _, v in ipairs(H.human_settlers()) do occupied[H.pos_key(v.wx, v.wy)] = true end
	for _, ep in ipairs(EPISODES) do
		if ep.prev == pos and not occupied[ep.pos] then ep.pos = pos; return ep end
	end
	return H.new_episode(u.wx, u.wy)
end
-- Boss: Square_Is_Sailable. t = world_map[wp][wy][wx] % 762; water when
-- t <= 0xA1 (except 1), 0xC5..0xE8, 0x1C4..0x1D3, 0x1D9..0x259.   /* CLAUDE */
function H.terrain_t(wx, wy, wp)
	local seg, off = H.read_far(dg, OFF.world_maps)
	return dosbox.readw(seg, off + ((wp * 40 + wy) * 60 + wx) * 2) % 762
end
function H.is_water(t)
	return (t <= 0xA1 and t ~= 0x01) or (t >= 0xC5 and t <= 0xE8) or (t >= 0x1C4 and t <= 0x1D3) or (t >= 0x1D9 and t <= 0x259)
end
-- /* CLAUDE 2026-12-10 */ The Surveyor's arithmetic, square by square (ReMoM Terrain.c). Powered by Claude.
function H.explored(wx, wy, wp)                                -- _square_explored (9CB0): a byte per square, 0 = never seen
	local seg, off = H.read_far(dg, 0x9CB0)
	return dosbox.readb(seg, off + wp * 2400 + wy * 60 + wx) ~= 0
end
function H.terrain_special(wx, wy, wp)                         -- _map_square_terrain_specials (9CB8): low nibble mineral, 0x40 wild game, 0x80 nightshade
	local seg, off = H.read_far(dg, 0x9CB8)
	return dosbox.readb(seg, off + wp * 2400 + wy * 60 + wx)
end
-- Square_Food_x2 (Terrain.c:97): a square's food, doubled. Powered by Claude.
function H.square_food_x2(t)
	local f
	if t == 0x00 or t >= 0x259 then return 0
	elseif t == 0x01 then f = 3                                -- tt_BugGrass
	elseif t < 0xA2 then f = 1                                 -- shore (tt_Shore1 range)
	elseif t > 0x1D8 then f = 1                                -- shore3
	elseif t > 0x1D3 then f = 4                                -- 4-way rivers
	elseif t > 0x1C3 then f = 1                                -- shore2
	elseif t > 0x123 then return 0                             -- desert range
	elseif t > 0x112 then f = 1                                -- hills range
	elseif t > 0x102 then return 0                             -- mountain range
	elseif t > 0xB8 then f = 4                                 -- river mouths, lakes, forested shore, rivers
	elseif t == 0xA2 or t == 0xAC or t == 0xAD or t == 0xB4 then f = 3   -- grasslands
	elseif t == 0xA3 or t == 0xB7 or t == 0xB8 then f = 1      -- forest
	elseif t == 0xA8 then f = 4                                -- sorcery node
	elseif t == 0xA9 then f = 5                                -- nature node
	elseif t == 0xAB then f = 1                                -- hills
	else f = 0 end                                             -- mountain, desert, swamp (OG: 0), tundra, chaos node, volcano
	return f * 2
end
-- Square_Production_Bonus (Terrain.c:316): percent points. Powered by Claude.
function H.square_prod_bonus(t)
	if t > 0x1C3 then return 0 end
	if t > 0x112 then return 3 end                             -- hills range, desert range
	if t > 0x102 then return 5 end                             -- mountain range
	if t == 0xA4 or t == 0xAA then return 5 end                -- mountain, chaos node
	if t == 0xA3 or t == 0xB7 or t == 0xB8 or t == 0xA9 then return 3 end   -- forest, nature node
	if t == 0xAB or t == 0xAE or t == 0xAF or t == 0xB0 then return 3 end   -- hills, desert 2-4 (tt_Desert1 0xA5 gives 0: OGBUG)
	return 0
end
function H.square_is_river(t)                                 -- Square_Is_River (Terrain.c:513)
	return (t > 0xB8 and t <= 0xC4) or (t > 0xE8 and t <= 0x102) or (t > 0x1D3 and t <= 0x1D8)
end
-- Square_Gold_Bonus (Terrain.c:392): river 20, coast 10, river mouth 30 (percent points). Powered by Claude.
function H.square_gold_bonus(wx, wy, wp)
	local coast = false
	for dy = -1, 1 do
		for dx = -1, 1 do
			if (dx ~= 0 or dy ~= 0) and wy + dy >= 0 and wy + dy < 40 and H.is_water(H.terrain_t((wx + dx) % MAP.world_w, wy + dy, wp)) then coast = true end
		end
	end
	local river = H.square_is_river(H.terrain_t(wx, wy, wp))
	if river and coast then return 30 elseif river then return 20 elseif coast then return 10 end
	return 0
end
-- True when (wx,wy) lies in the 21-square area of an existing city on the plane (the OG's city_area_bits stand-in; such
-- a square contributes half). Powered by Claude.
function H.in_city_area(wx, wy, wp)
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	if n <= 0 or n > 200 then return false end
	for i = 0, n - 1 do
		local c = off + i * OFF.city_size
		if dosbox.readb(seg, c + 0x11) == wp then
			local dx = math.abs(dosbox.readb(seg, c + 0x0F) - wx); dx = math.min(dx, MAP.world_w - dx)
			local dy = math.abs(dosbox.readb(seg, c + 0x10) - wy)
			if dx <= 2 and dy <= 2 and not (dx == 2 and dy == 2) then return true end
		end
	end
	return false
end
-- Compute_Base_Values_For_Map_Square (CITYCALC.c:3927) over the EXPLORED squares of the 21-square area: the Surveyor's
-- "Maximum Population" (sum of food x2 with Wild Game +2, / 4, cap 25), production and gold percent bonuses, gold and
-- mana from minerals, the mineral list, and how many squares are still unexplored (they count for nothing, as in the
-- OG; row 0 is skipped as in the OG). Powered by Claude.
function H.survey(wx, wy, wp)
	local s = { food2 = 0, prod = 0, goldu = 0, manau = 0, unexp = 0, minerals = {}, wild = 0, nightshade = 0 }
	local rem = 0
	for dy = -2, 2 do
		local y = wy + dy
		if y > 0 and y < 40 then
			for dx = -2, 2 do
				if not ((dy == -2 or dy == 2) and (dx == -2 or dx == 2)) then
					local x = (wx + dx) % MAP.world_w
					if not H.explored(x, y, wp) then s.unexp = s.unexp + 1
					else
						local t, sp = H.terrain_t(x, y, wp), H.terrain_special(x, y, wp)
						local f2 = H.square_food_x2(t)
						if (sp & 0x40) ~= 0 then f2 = f2 + 2; s.wild = s.wild + 1 end
						if (sp & 0x80) ~= 0 then s.nightshade = s.nightshade + 1 end
						local pb = H.square_prod_bonus(t)
						local m = sp & 0x0F
						local gu = (m == 3 and 2) or (m == 4 and 3) or (m == 5 and 5) or 0
						local mu = (m == 6 and 1) or (m == 7 and 2) or (m == 8 and 3) or (m == 9 and 5) or 0
						if H.in_city_area(x, y, wp) then
							s.food2 = s.food2 + (f2 + rem) // 2; rem = (f2 + rem) % 2
							pb, gu, mu = pb // 2, gu // 2, mu // 2
						else s.food2 = s.food2 + f2 end
						s.prod, s.goldu, s.manau = s.prod + pb, s.goldu + gu, s.manau + mu
						if m > 0 then s.minerals[#s.minerals + 1] = H.MINERAL_NAME[m] or tostring(m) end
					end
				end
			end
		end
	end
	s.maxpop = math.min(s.food2 // 4, 25)
	s.gold = H.square_gold_bonus(wx, wy, wp)
	return s
end
-- Chebyshev distance (with wrap) from a square to the nearest human city on the plane; 99 when none. Powered by Claude.
function H.own_city_dist(wx, wy, wp)
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	local best = 99
	if n <= 0 or n > 200 then return best end
	for i = 0, n - 1 do
		local c = off + i * OFF.city_size
		if dosbox.readb(seg, c + 0x11) == wp and dosbox.readb(seg, c + OFF.city_owner) == 0 then
			local dx = math.abs(dosbox.readb(seg, c + 0x0F) - wx); dx = math.min(dx, MAP.world_w - dx)
			local d = math.max(dx, math.abs(dosbox.readb(seg, c + 0x10) - wy))
			if d < best then best = d end
		end
	end
	return best
end
-- Boss's site score: pop first, then production, gold, specials; nearer the frontier is better; unexplored squares
-- cost. Returns score, survey, distance. Powered by Claude.
function H.survey_score(wx, wy, wp)
	local s = H.survey(wx, wy, wp)
	local spec = 0
	for _, name in ipairs(s.minerals) do
		for k, v in pairs(H.MINERAL_NAME) do if v == name then spec = spec + (H.MINERAL_WEIGHT[k] or 1) end end
	end
	local d = H.own_city_dist(wx, wy, wp)
	local W = MAP.survey
	return W.pop * s.maxpop + W.prod * s.prod + W.gold * s.gold + W.spec * spec - W.dist * d - W.unexp * s.unexp, s, d
end
function H.survey_text(wx, wy, wp)
	local score, s, d = H.survey_score(wx, wy, wp)
	return string.format("(%d,%d) maxpop %d prod +%d%% gold +%d%% minerals[%s] wild %d unexplored %d dist %d score %.1f",
		wx, wy, s.maxpop, s.prod, s.gold, table.concat(s.minerals, ","), s.wild, s.unexp, d, score)
end
-- Boss: Map_Square_Survey. Rejects water, a tower/node/intact lair on the exact
-- square, and ANY city (any owner, outposts too) within Chebyshev 3 with x wrap.
-- Returns nil when the square can take an outpost, else the reason.   /* CLAUDE */
function H.site_reject(wx, wy, wp)
	if wx < 0 or wx >= MAP.world_w or wy < 0 or wy > 39 then return "edge" end
	if H.is_water(H.terrain_t(wx, wy, wp)) then return "water" end
	local e = H.encounter_at(wx, wy, wp)
	if e then return e end
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	if n > 0 and n <= 200 then
		for i = 0, n - 1 do
			local c = off + i * OFF.city_size
			if dosbox.readb(seg, c + 0x11) == wp then
				local dx = math.abs(dosbox.readb(seg, c + 0x0F) - wx); dx = math.min(dx, MAP.world_w - dx)
				if math.max(dx, math.abs(dosbox.readb(seg, c + 0x10) - wy)) <= 3 then return "city" end
			end
		end
	end
	return nil
end
-- Squares a settler must not enter: water, towers, nodes, intact lairs, non-human
-- units. Keyed by wy * 60 + wx for one plane.   /* CLAUDE */
function H.hazard_set(wp)
	local h = {}
	local seg, off = H.read_far(dg, OFF.lairs_ptr)
	for i = 0, OFF.lairs_n - 1 do
		local r = off + i * OFF.lair_size
		if dosbox.readb(seg, r + 2) == wp and dosbox.readb(seg, r + 3) ~= 0 then h[dosbox.readb(seg, r + 1) * MAP.world_w + dosbox.readb(seg, r)] = "lair" end
	end
	seg, off = H.read_far(dg, OFF.nodes_ptr)
	for i = 0, OFF.nodes_n - 1 do
		local r = off + i * OFF.node_size
		if dosbox.readb(seg, r + 2) == wp then h[dosbox.readb(seg, r + 1) * MAP.world_w + dosbox.readb(seg, r)] = "node" end
	end
	seg, off = H.read_far(dg, OFF.towers_ptr)
	for i = 0, OFF.towers_n - 1 do
		local r = off + i * OFF.tower_size
		h[dosbox.readb(seg, r + 1) * MAP.world_w + dosbox.readb(seg, r)] = "tower"
	end
	seg, off = H.read_far(dg, OFF.units_ptr)
	local n = dosbox.readw(dg, OFF.units_n)
	if n > 0 and n < 2000 then
		for i = 0, n - 1 do
			local u = off + i * OFF.unit_size
			if dosbox.readb(seg, u + OFF.unit_owner) ~= 0 and dosbox.readb(seg, u + 2) == wp then h[dosbox.readb(seg, u + 1) * MAP.world_w + dosbox.readb(seg, u)] = "enemy" end
		end
	end
	return h
end
-- /* CLAUDE 2026-12-10 */ Exploration: first step toward the nearest explored square that touches an unexplored one
-- (BFS over explored, hazard-free squares, never a foreign city; water allowed for a Magic Spirit). Returns key, goal x,
-- goal y, or nil when nothing is in reach. Powered by Claude.
function H.foreign_city_at(wx, wy, wp)
	local ci = H.city_index_at(wx, wy, wp)
	if not ci then return false end
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	return dosbox.readb(seg, off + ci * OFF.city_size + OFF.city_owner) ~= 0
end
function H.explore_step(wx, wy, wp, allow_water)
	local W, R = MAP.world_w, 15
	local hz = H.hazard_set(wp)
	local start = wy * W + wx
	local prev, queue, head = { [start] = -1 }, { start }, 1
	local dirs = { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } }
	do                                                                        -- own units' squares are not passable either (no merging into another stack)   /* CLAUDE */
		local useg, uoff = H.read_far(dg, OFF.units_ptr)
		local n = dosbox.readw(dg, OFF.units_n)
		if n > 0 and n < 2000 then
			for i = 0, n - 1 do
				local u = uoff + i * OFF.unit_size
				if dosbox.readb(useg, u + OFF.unit_owner) == 0 and dosbox.readb(useg, u + 2) == wp then
					local k = dosbox.readb(useg, u + 1) * W + dosbox.readb(useg, u)
					if k ~= start then hz[k] = hz[k] or "own" end
				end
			end
		end
	end
	local function frontier(x, y)
		for dy = -1, 1 do
			for dx = -1, 1 do
				local ny = y + dy
				if ny >= 0 and ny <= 39 and not H.explored((x + dx) % W, ny, wp) then return true end
			end
		end
		return false
	end
	-- Round 8b (2026-12-10): the nearest frontier to the unit drifts outward and leaves the settling ring (4-7 squares from the
	-- cities) dark, so founded sites were no better with the spirit alone. Score a frontier square by its walk from the unit plus
	-- OG_STYLE_EXPLORE_NEAR (default 1) times its distance from the nearest own city: the ring first, then outward.   /* CLAUDE */
	local near = STACK.explore.near
	local dist, best, bestk = { [start] = 0 }, nil, nil
	while head <= #queue do
		local cur = queue[head]; head = head + 1
		local cx, cy = cur % W, (cur - cur % W) // W
		if cur ~= start and frontier(cx, cy) then
			local sc = dist[cur] + near * H.own_city_dist(cx, cy, wp)
			if not best or sc < best then best, bestk = sc, cur end
		end
		for _, d in ipairs(dirs) do
			local nx, ny = (cx + d[1]) % W, cy + d[2]
			local ddx = math.abs(nx - wx); ddx = math.min(ddx, W - ddx)
			if ny >= 0 and ny <= 39 and ddx <= R and math.abs(ny - wy) <= R then
				local k = ny * W + nx
				if not prev[k] and H.explored(nx, ny, wp) and not hz[k] and not H.foreign_city_at(nx, ny, wp)
				   and (allow_water or not H.is_water(H.terrain_t(nx, ny, wp))) then
					prev[k] = cur; dist[k] = dist[cur] + 1; queue[#queue + 1] = k
				end
			end
		end
	end
	if bestk then
		local q = bestk
		while prev[q] ~= start do q = prev[q] end
		local px, py = q % W, (q - q % W) // W
		local sdx = px - wx
		if sdx > W / 2 then sdx = sdx - W elseif sdx < -W / 2 then sdx = sdx + W end
		local key = (sdx > 0 and "right") or (sdx < 0 and "left") or (py > wy and "down") or "up"
		return key, bestk % W, (bestk - bestk % W) // W
	end
	return nil
end
-- The explorer to send from a city stack: a Magic Spirit, else (until OG_STYLE_EXPLORE, OG_STYLE_EXPLORE_UNITS in all)
-- the weakest unit while the city keeps OG_STYLE_EXPLORE_KEEP. Returns lead idx, kind, city x, y, stack size. Powered by Claude.
function H.explore_lead(stack)
	local X = STACK.explore
	if #stack == 0 then return nil end
	local u1 = stack[1]
	if not H.city_index_at(u1.wx, u1.wy, u1.wp) then return nil end
	for _, u in ipairs(stack) do
		if u.type == H.MAGIC_SPIRIT then return u.idx, "Magic Spirit", u1.wx, u1.wy, #stack end
	end
	if X.until_turn <= 0 or (last_turn or 0) > X.until_turn or X.sent >= X.units then return nil end
	if #stack - 1 < X.keep then return nil end
	local seg, off = H.read_far(dg, OFF.units_ptr)
	local lead, lt, ll = nil, 99, 99
	for _, u in ipairs(stack) do
		if not SETTLER_TYPES[u.type] then
			local tier, lvl = UNIT_TIER[u.type] or 0, dosbox.readb(seg, off + u.idx * OFF.unit_size + OFF.u_level)
			if tier < lt or (tier == lt and lvl < ll) then lead, lt, ll = u.idx, tier, lvl end   -- the weakest explores (the scout rule)
		end
	end
	if lead then return lead, "unit", u1.wx, u1.wy, #stack end
	return nil
end
-- A field explorer standing where one is expected (tracked by square: unit indexes shift when units die). Drops the
-- entry when its unit stands in a city again. Powered by Claude.
function H.field_explorer(u)
	local X = STACK.explore
	for i, e in ipairs(X.field) do
		if e.wp == u.wp and ((u.wx == e.px and u.wy == e.py) or (u.wx == e.ox and u.wy == e.oy)) then
			e.seen = last_turn or 0
			if H.city_index_at(u.wx, u.wy, u.wp) then
				H.log("EXPLORE: %s home at (%d,%d) on turn %d", e.spirit and "Magic Spirit" or "unit", u.wx, u.wy, last_turn or 0)
				table.remove(X.field, i); return nil
			end
			return e
		end
	end
	return nil
end
-- The human's living Magic Spirits and the spell being cast (0 = none). Powered by Claude.
function H.spirit_count()
	local seg, off = H.read_far(dg, OFF.units_ptr)
	local n = dosbox.readw(dg, OFF.units_n)
	local c = 0
	if n > 0 and n < 2000 then
		for i = 0, n - 1 do
			local u = off + i * OFF.unit_size
			if dosbox.readb(seg, u + OFF.unit_owner) == 0 and dosbox.readb(seg, u + 0x05) == H.MAGIC_SPIRIT then c = c + 1 end
		end
	end
	return c, H.s16(dosbox.readw(dg, OFF.players + OFF.p_casting))
end
-- Explored squares on the human's plane (turns.tsv p0_explored). Powered by Claude.
function H.explored_count()
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	local wp = 0
	if n > 0 and n <= 200 then
		for i = 0, n - 1 do
			local c = off + i * OFF.city_size
			if dosbox.readb(seg, c + OFF.city_owner) == 0 then wp = dosbox.readb(seg, c + 0x11); break end
		end
	end
	local eseg, eoff = H.read_far(dg, 0x9CB0)
	local cnt = 0
	for k = 0, 2399 do if dosbox.readb(eseg, eoff + wp * 2400 + k) ~= 0 then cnt = cnt + 1 end end
	return cnt
end
-- The overland spellbook's fields as SBookScr.c registers them: 6 hidden rows per page at (32,29+22i)-(153,46+22i)
-- and (164,29+22i)-(284,46+22i), F (275,14) hk 70, B (29,14) hk 66, Esc (175,166) hk 27. Returns rows[0..11], fwd,
-- back, or nil when the screen is something else. Powered by Claude.
function H.spellbook_rows(list)
	local rows, fwd, back, n = {}, nil, nil, 0
	for _, f in ipairs(list) do
		if f.t == 7 and f.x1 == 32 and f.y1 >= 29 and f.y1 <= 139 and (f.y1 - 29) % 22 == 0 then rows[(f.y1 - 29) // 22] = f; n = n + 1
		elseif f.t == 7 and f.x1 == 164 and f.y1 >= 29 and f.y1 <= 139 and (f.y1 - 29) % 22 == 0 then rows[6 + (f.y1 - 29) // 22] = f; n = n + 1
		elseif f.t == 7 and f.hk == 70 and f.x1 == 275 then fwd = f
		elseif f.t == 7 and f.hk == 66 and f.x1 == 29 then back = f end
	end
	if n == 12 and fwd and back then return rows, fwd, back end
	return nil
end
-- Where a spell sits in the overland spellbook: page, slot (m_spellbook_pages: near pointer at C8FA to 0x1E-byte
-- s_SPELL_BOOK_PAGE records, spell[6] at +0x10, count at +0x1C; m_spellbook_page_count C914). Powered by Claude.
function H.spellbook_find(spell)
	local pages = dosbox.readw(dg, 0xC8FA)
	local count = H.s16(dosbox.readw(dg, 0xC914))
	if pages == 0 or count <= 0 or count > 40 then return nil, nil, count end
	for p = 0, count - 1 do
		local b = pages + p * 0x1E
		local c = H.s8b(dosbox.readb(dg, b + 0x1C))
		for s = 0, math.min(c, 6) - 1 do
			if math.abs(H.s16(dosbox.readw(dg, b + 0x10 + s * 2))) == spell then return p, s, count end
		end
	end
	return nil, nil, count
end
-- Site choice modelled on the OG AI (Boss: start from its routine). AI_Evaluate_Continents
-- (AIMOVE.c:6449-6830) rates no terrain at all: on a landmass without an own city it
-- takes the land square with evaluation-map value 0 (unthreatened) that minimises
-- Delta_XY_With_Wrap(square, centroid) + Random(20); the centroid is an uninitialised
-- stack value in the OG (ReMoM marks it Stack_Garbage). The settle itself is
-- Army_Do_Settle -> Create_Outpost wherever the settler stands once the survey passes.
-- Here: unthreatened = no foreign unit, intact lair or node within 2 squares; the
-- reference point is the human capital (a defined stand-in for the garbage centroid);
-- the Random(20) noise comes from a small LCG seeded with OG_FORCE_SEED so games stay
-- reproducible.   /* CLAUDE */
local site_rng = tonumber(os.getenv("OG_FORCE_SEED") or "1")
function H.site_random(n)                           -- Random(n): 0..n-1
	site_rng = (site_rng * 1103515245 + 12345) % 2147483648
	return (site_rng // 65536) % n
end
function H.delta_xy_with_wrap(x1, y1, x2, y2)           -- MoX/src/special.c:145
	local dx1, dy = math.abs(x2 - x1), math.abs(y2 - y1)
	local dx2 = (x2 < x1) and math.abs(x2 + MAP.world_w - x1) or math.abs(x2 - MAP.world_w - x1)
	if dx1 > dx2 then dx1 = dx2 end
	return (dx1 > dy) and dx1 or dy
end
function H.human_capital()
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	if n <= 0 or n > 200 then return nil end
	for i = 0, n - 1 do
		local c = off + i * OFF.city_size
		if dosbox.readb(seg, c + OFF.city_owner) == 0 then return dosbox.readb(seg, c + 0x0F), dosbox.readb(seg, c + 0x10) end
	end
	return nil
end
-- Chebyshev distances (with wrap) from a tile to the nearest neutral city (owner >= 5), enemy wizard city
-- (owner 1..4) and intact lair on the plane; 99 when none. Powered by Claude.
function H.threat_dist(tx, ty, wp)
	local dn, dw, dl = 99, 99, 99
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	if n > 0 and n <= 200 then
		for i = 0, n - 1 do
			local c = off + i * OFF.city_size
			if dosbox.readb(seg, c + 0x11) == wp then
				local o = dosbox.readb(seg, c + OFF.city_owner)
				local dx = math.abs(dosbox.readb(seg, c + 0x0F) - tx); dx = math.min(dx, MAP.world_w - dx)
				local d = math.max(dx, math.abs(dosbox.readb(seg, c + 0x10) - ty))
				if o >= 5 then if d < dn then dn = d end elseif o ~= 0 then if d < dw then dw = d end end
			end
		end
	end
	seg, off = H.read_far(dg, OFF.lairs_ptr)
	for i = 0, OFF.lairs_n - 1 do
		local r = off + i * OFF.lair_size
		if dosbox.readb(seg, r + 2) == wp and dosbox.readb(seg, r + 3) ~= 0 then
			local dx = math.abs(dosbox.readb(seg, r) - tx); dx = math.min(dx, MAP.world_w - dx)
			local d = math.max(dx, math.abs(dosbox.readb(seg, r + 1) - ty))
			if d < dl then dl = d end
		end
	end
	return dn, dw, dl
end
-- Intact lairs (type >= 4), nodes (types 1-3) and neutral cities (owner >= 5) within Chebyshev radius r of a tile,
-- from the OG's own tables (the lair table lists towers as type 0 too). Powered by Claude.
function H.source_counts(tx, ty, wp, r)
	local lairs, nodes, neutral = 0, 0, 0
	local seg, off = H.read_far(dg, OFF.lairs_ptr)
	for i = 0, OFF.lairs_n - 1 do
		local b = off + i * OFF.lair_size
		if dosbox.readb(seg, b + 2) == wp and dosbox.readb(seg, b + 3) ~= 0 then
			local dx = math.abs(dosbox.readb(seg, b) - tx); dx = math.min(dx, MAP.world_w - dx)
			if math.max(dx, math.abs(dosbox.readb(seg, b + 1) - ty)) <= r then
				local t = dosbox.readb(seg, b + 4)
				if t >= 4 then lairs = lairs + 1 elseif t >= 1 then nodes = nodes + 1 end
			end
		end
	end
	seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	if n > 0 and n <= 200 then
		for i = 0, n - 1 do
			local c = off + i * OFF.city_size
			if dosbox.readb(seg, c + 0x11) == wp and dosbox.readb(seg, c + OFF.city_owner) >= 5 then
				local dx = math.abs(dosbox.readb(seg, c + 0x0F) - tx); dx = math.min(dx, MAP.world_w - dx)
				if math.max(dx, math.abs(dosbox.readb(seg, c + 0x10) - ty)) <= r then neutral = neutral + 1 end
			end
		end
	end
	return lairs, nodes, neutral
end
-- Required distances at the current turn: base + turn // step (the AI's reach grows).   /* CLAUDE */
function H.site_required()
	local extra = math.floor((last_turn or 0) / MAP.site.step)
	return MAP.site.neutral + extra, MAP.site.wizard + extra, MAP.site.lair + math.floor(extra / 2)
end
function H.site_score(tx, ty, wp, dist, hz)
	local W = MAP.world_w
	for dy = -2, 2 do
		for dx = -2, 2 do
			local y = ty + dy
			if y >= 0 and y <= 39 and hz[y * W + (tx + dx) % W] then return nil end   -- threatened: the AI map value would be non-zero
		end
	end
	local cx, cy = H.human_capital()
	if not cx then cx, cy = tx, ty end
	local bonus = 0
	if MAP.site.on then                                                    -- Boss: distance terms with a turn term   /* CLAUDE */
		local dn, dw, dl = H.threat_dist(tx, ty, wp)
		local rn, rw, rl = H.site_required()
		if dn < rn or dw < rw or dl < rl then return nil end
		bonus = math.min(dn - rn, 3) + math.min(dw - rw, 3) + math.min(dl - rl, 2)   -- margin beyond the minimum, capped
	end
	if MAP.survey.on then return (H.survey_score(tx, ty, wp)) end   -- /* CLAUDE 2026-12-10 */ Boss's doctrine through the Surveyor's numbers
	return -(H.delta_xy_with_wrap(tx, ty, cx, cy) + H.site_random(20)) + 2 * bonus
end
-- Best-scoring square within Chebyshev 7 that passes Map_Square_Survey.   /* CLAUDE */
function H.nearest_site(wx, wy, wp, bad)
	bad = bad or {}
	local hz = H.hazard_set(wp)
	local best, bx, by = nil, nil, nil
	local R = MAP.survey.on and MAP.survey.radius or 7                 -- /* CLAUDE 2026-12-10 */
	for dy = -R, R do
		for dx = -R, R do
			local tx, ty = (wx + dx) % MAP.world_w, wy + dy
			if ty >= 0 and ty <= 39 and not bad[H.pos_key(tx, ty)] and not H.site_reject(tx, ty, wp) then
				local sc = H.site_score(tx, ty, wp, math.max(math.abs(dx), math.abs(dy)), hz)
				if sc and (not best or sc > best) then best, bx, by = sc, tx, ty end
			end
		end
	end
	return bx, by
end
-- First step of a shortest 4-neighbour land path from (wx,wy) to (tx,ty) inside a
-- 12-square window, around hazards. Returns a direction key or nil.   /* CLAUDE */
function H.path_step(wx, wy, wp, tx, ty)
	local W, R = MAP.world_w, 12
	local hz = H.hazard_set(wp)
	local start, goal = wy * W + wx, ty * W + tx
	if start == goal then return nil end
	local prev, queue, head = { [start] = -1 }, { start }, 1
	local dirs = { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } }
	while head <= #queue do
		local cur = queue[head]; head = head + 1
		local cx, cy = cur % W, (cur - cur % W) // W
		for _, d in ipairs(dirs) do
			local nx, ny = (cx + d[1]) % W, cy + d[2]
			local ddx = math.abs(nx - wx); ddx = math.min(ddx, W - ddx)
			if ny >= 0 and ny <= 39 and ddx <= R and math.abs(ny - wy) <= R then
				local k = ny * W + nx
				if not prev[k] and (k == goal or (not hz[k] and not H.is_water(H.terrain_t(nx, ny, wp)))) then   -- the goal itself may be a lair (scout / attack)   /* CLAUDE */
					prev[k] = cur
					if k == goal then
						local q = k
						while prev[q] ~= start do q = prev[q] end
						local px, py = q % W, (q - q % W) // W
						local sdx = px - wx
						if sdx > W / 2 then sdx = sdx - W elseif sdx < -W / 2 then sdx = sdx + W end
						if sdx > 0 then return "right" elseif sdx < 0 then return "left" elseif py > wy then return "down" else return "up" end
					end
					queue[#queue + 1] = k
				end
			end
		end
	end
	return nil
end
-- Boss's run-six log: every city on the plane with its distance, the square's
-- terrain code, the Build field, the settler's active flag and mutations.   /* CLAUDE */
function H.survey_report(u, build_btn)
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	local cs = {}
	if n > 0 and n <= 200 then
		for i = 0, n - 1 do
			local c = off + i * OFF.city_size
			if dosbox.readb(seg, c + 0x11) == u.wp then
				local cx, cy = dosbox.readb(seg, c + 0x0F), dosbox.readb(seg, c + 0x10)
				local dx = math.abs(cx - u.wx); dx = math.min(dx, MAP.world_w - dx)
				cs[#cs + 1] = string.format("c%d(%d,%d)o%ds%dd%d", i, cx, cy, dosbox.readb(seg, c + 0x12), dosbox.readb(seg, c + OFF.city_size_b),
					math.max(dx, math.abs(cy - u.wy)))
			end
		end
	end
	local t = H.terrain_t(u.wx, u.wy, u.wp)
	local useg, uoff = H.read_far(dg, OFF.units_ptr)
	local mut = dosbox.readb(useg, uoff + u.idx * OFF.unit_size + OFF.u_mutations)
	local active = "?"
	local cnt = dosbox.readw(dg, OFF.stack_count)
	for k = 0, math.min(cnt, 9) - 1 do
		if H.s16(dosbox.readw(dg, OFF.stack_base + k * 4)) == u.idx then active = tostring(dosbox.readw(dg, OFF.stack_base + k * 4 + 2)) end
	end
	return string.format("SURVEY settler %d at (%d,%d) t=0x%X%s build=%s active=%s mut=0x%X reject=%s cities[%s]", u.idx, u.wx, u.wy, t,
		H.is_water(t) and "(water)" or "", build_btn and "yes" or "no", active, mut, tostring(H.site_reject(u.wx, u.wy, u.wp)), table.concat(cs, " "))
end
-- Chebyshev distance to the nearest city on the plane (Map_Square_Survey's city test).   /* CLAUDE */
function H.nearest_city_dist(wx, wy, wp)
	local seg, off = H.read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	local best = 99
	if n <= 0 or n > 200 then return best end
	for i = 0, n - 1 do
		local c = off + i * OFF.city_size
		if dosbox.readb(seg, c + 0x11) == wp then
			local dx = math.abs(dosbox.readb(seg, c + 0x0F) - wx); dx = math.min(dx, MAP.world_w - dx)
			local d = math.max(dx, math.abs(dosbox.readb(seg, c + 0x10) - wy))
			if d < best then best = d end
		end
	end
	return best
end

-- The game's own sorted stack (_unit_stack) with active flags: list of { idx, active }.
function H.read_unit_stack()
	local n = H.s16(dosbox.readw(dg, STACK.count))
	local t = {}
	if n > 0 and n <= 9 then
		for i = 0, n - 1 do
			t[#t + 1] = { idx = H.s16(dosbox.readw(dg, STACK.base + i * STACK.rec)),
			              active = H.s16(dosbox.readw(dg, STACK.base + i * STACK.rec + 2)) }
		end
	end
	return t
end
-- Main Screen unit-window slot s (0-based, in _unit_stack order): Unit_Window_Picture_Coords
function H.slot_click_point(s)
	return 247 + (s % 3) * 23 + 10, 79 + math.floor(s / 3) * 29 + 13
end

-- --------------------------------------------------------------- policy ----
-- ---------------------------------------------------------------- combat log ----
-- Boss (2026-12-03): "log combat so you figure out why you are losing - units on both sides,
-- with levels, effects, and enchantments, actions, spells". battle_units (far ptr 922A) is read
-- at the start of each battle (once _combat_total_unit_count is up) and at its end; rows go to
-- combat.csv (one per unit per phase), a summary to the log. Spells: not yet (needs a probe).   /* CLAUDE */
local combat_snapshot, combat_csv = nil, nil
local COMBAT_COLS = "game_turn,combat,phase,tick,attacker,defender,wx,wy,plane,terrain,environ,city,walls,at_city,combat_turn,auto,difficulty,enemy,enemy_personality,enemy_objective,enemy_fame,our_fame,rel_us_to_them,rel_them_to_us,treaty_them,hostility_them,hidden_rel_them,contact_stage,i,side,unit_idx,type,name,hero,level,xp,figures,hits,melee,ranged,tohit,defense,resist,status,dmg,dmg_undeath,dmg_irrev,ench,item_ench,effects,abilities,action,cgx,cgy,mana,odmg,ench_gained,dmg_taken"
local COMBAT_FMT = (function()
	-- one specifier per column, derived from the header so they can never drift apart   /* CLAUDE */
	local specs = {}
	for name in COMBAT_COLS:gmatch("[^,]+") do
		if name == "phase" or name == "city" or name == "name" then specs[#specs + 1] = "%s"
		elseif name == "ench" or name == "item_ench" or name == "effects" or name == "abilities" or name == "ench_gained" then specs[#specs + 1] = "0x%X"
		else specs[#specs + 1] = "%d" end
	end
	return table.concat(specs, "\t") .. "\n"
end)()
function H.read_battle_units()
	local seg, off = H.read_far(dg, OFF.battle_units_ptr)
	local n = H.s16(dosbox.readw(dg, OFF.combat_units_n))
	local out = {}
	if seg == 0 or n <= 0 or n > 36 then return out, n end
	local useg, uoff = H.read_far(dg, OFF.units_ptr)
	for i = 0, n - 1 do
		local b = off + i * OFF.bu_size
		local u = { i = i }
		u.unit_idx = H.s16(dosbox.readw(seg, b + 0x30)); u.side = H.s8b(dosbox.readb(seg, b + 0x35))
		u.melee, u.ranged, u.tohit = H.s8b(dosbox.readb(seg, b)), H.s8b(dosbox.readb(seg, b + 1)), H.s8b(dosbox.readb(seg, b + 4))
		u.defense, u.resist, u.hits, u.figures = H.s8b(dosbox.readb(seg, b + 5)), H.s8b(dosbox.readb(seg, b + 6)), H.s8b(dosbox.readb(seg, b + 0x10)), H.s8b(dosbox.readb(seg, b + 0x13))
		u.status, u.dmg, u.dmg_undeath, u.dmg_irrev = H.s8b(dosbox.readb(seg, b + 0x34)), dosbox.readb(seg, b + 0x36), dosbox.readb(seg, b + 0x37), dosbox.readb(seg, b + 0x38)
		u.ench, u.item_ench = dosbox.readd(seg, b + 0x3A), dosbox.readd(seg, b + 0x2C)
		u.effects, u.abil, u.action = dosbox.readw(seg, b + 0x22), dosbox.readw(seg, b + 0x1C), H.s16(dosbox.readw(seg, b + 0x54))
		u.cgx, u.cgy, u.mana = H.s16(dosbox.readw(seg, b + 0x44)), H.s16(dosbox.readw(seg, b + 0x46)), dosbox.readb(seg, b + 0x40)
		if u.unit_idx >= 0 and u.unit_idx < 2000 then
			local ub = uoff + u.unit_idx * OFF.unit_size
			u.type, u.owner, u.hero = dosbox.readb(useg, ub + 0x05), H.s8b(dosbox.readb(useg, ub + OFF.unit_owner)), H.s8b(dosbox.readb(useg, ub + OFF.u_hero))
			u.level, u.xp, u.odmg = dosbox.readb(useg, ub + OFF.u_level), H.s16(dosbox.readw(useg, ub + OFF.u_xp)), H.s8b(dosbox.readb(useg, ub + OFF.u_damage))
		else
			u.type, u.owner, u.hero, u.level, u.xp, u.odmg = -1, -1, -1, -1, -1, -1
		end
		out[#out + 1] = u
	end
	return out, n
end
function H.combat_read_valid()
	-- the battle units with the battle header, or nil once the game has torn the battle down
	-- (after a battle the memory is freed: sides and names turn to garbage)   /* CLAUDE */
	local units, n = H.read_battle_units()
	if n <= 0 or #units == 0 then return nil end
	local nu = dosbox.readw(dg, OFF.units_n)
	local att, def = H.s16(dosbox.readw(dg, OFF.combat_attacker)), H.s16(dosbox.readw(dg, OFF.combat_defender))
	if att ~= 0 and def ~= 0 then return nil end                -- the Combat screen shows only the human's battles; else stale data
	local wx, wy = H.s16(dosbox.readw(dg, OFF.combat_wx)), H.s16(dosbox.readw(dg, OFF.combat_wy))
	local at_city = 0                                           -- 1 = a city on the battle square (the city name global is stale after a city battle)   /* CLAUDE */
	if wx >= 0 then
		-- from the per-turn city cache: the live city table/count is not reliable while a battle runs   /* CLAUDE */
		local owner = CITY_OWNER_AT[string.format("%d,%d:%d", wx, wy, 0)] or CITY_OWNER_AT[string.format("%d,%d:%d", wx, wy, 1)]
		if owner then at_city = (owner == 0) and 1 or 2 end
	end
	for _, u in ipairs(units) do
		if u.side < 0 or u.side > 5 or u.status < 0 or u.status > 6 or u.type < 0 or u.type > 198
			or u.unit_idx < 0 or u.unit_idx >= nu or u.owner ~= u.side then return nil end   -- not deployed yet / torn down
	end
	local enemy = (att == 0) and def or att
	local eb, hb = OFF.players + enemy * OFF.player_size, OFF.players
	local wp = H.s16(dosbox.readw(dg, OFF.combat_wp))
	local terrain = -1
	if wx >= 0 and wy >= 0 and wp >= 0 and wp <= 1 then
		local mseg, moff = H.read_far(dg, OFF.world_maps)
		terrain = dosbox.readw(mseg, moff + ((wp * 40 + wy) * 60 + wx) * 2) % 762   -- Boss: t = v % 762
	end
	return { units = units, n = n, att = att, def = def, plane = wp, terrain = terrain,
		difficulty = H.s16(dosbox.readw(dg, OFF.game_difficulty)), enemy = enemy,
		enemy_personality = (enemy >= 0 and enemy < MAX_PLAYERS) and dosbox.readw(dg, eb + OFF.p_personality) or -1,
		enemy_objective = (enemy >= 0 and enemy < MAX_PLAYERS) and dosbox.readw(dg, eb + OFF.p_objective) or -1,
		enemy_fame = (enemy >= 0 and enemy < MAX_PLAYERS) and dosbox.readw(dg, eb + OFF.p_fame) or -1,
		our_fame = dosbox.readw(dg, hb + OFF.p_fame),
		rel_us_to_them = (enemy >= 0 and enemy < MAX_PLAYERS) and H.s8b(dosbox.readb(dg, hb + OFF.p_dipl_rel + enemy)) or 0,
		rel_them_to_us = (enemy >= 0 and enemy < MAX_PLAYERS) and H.s8b(dosbox.readb(dg, eb + OFF.p_dipl_rel)) or 0,
		treaty_them = (enemy >= 0 and enemy < MAX_PLAYERS) and H.s8b(dosbox.readb(dg, eb + OFF.p_dipl_status)) or 0,
		hostility_them = (enemy >= 0 and enemy < MAX_PLAYERS) and dosbox.readw(dg, eb + OFF.p_hostility) or 0,
		hidden_rel_them = (enemy >= 0 and enemy < MAX_PLAYERS) and H.s8b(dosbox.readb(dg, eb + OFF.p_dipl_hidden)) or 0,
		contact_stage = (enemy >= 0 and enemy < MAX_PLAYERS) and H.s8b(dosbox.readb(dg, eb + OFF.p_dipl_contact)) or 0,
		wx = H.s16(dosbox.readw(dg, OFF.combat_wx)), wy = H.s16(dosbox.readw(dg, OFF.combat_wy)),
		env = H.s16(dosbox.readw(dg, OFF.combat_environ)), walls = H.s16(dosbox.readw(dg, OFF.combat_walls)),
		city = H.read_str(dg, OFF.combat_city_name, 14):gsub("[^%g ]", ""):gsub(",", " "),
		at_city = at_city, cturn = H.s16(dosbox.readw(dg, OFF.combat_turn)), auto = dosbox.readw(dg, OFF.auto_combat), tick = tick }
end
function H.combat_dump(phase, snap, start)
	if not combat_csv then
		combat_csv = io.open(OUT .. "/combat.tsv", "w")   -- Boss: TSV   /* CLAUDE */
		if combat_csv then combat_csv:write((COMBAT_COLS:gsub(",", "\t")) .. "\n") end
	end
	-- NOTE: while a battle runs the cities far pointer (9CBC) is relocated (seen: 6953:0000 with
	-- garbage records), so city lookups come from the per-turn cache, never the live table.   /* CLAUDE */
	local byidx = {}
	if start then
		for _, u in ipairs(start.units) do byidx[u.i] = u end
		snap.wx, snap.wy, snap.env, snap.city, snap.walls, snap.at_city, snap.plane, snap.terrain = start.wx, start.wy, start.env, start.city, start.walls, start.at_city, start.plane, start.terrain   -- the square is the start's (cleared before the units are freed; the map value moves during a battle)   /* CLAUDE */
	end
	local sides = {}
	if phase == "start" then                                   -- the enemy stack the player sees at the start of a fight   /* CLAUDE */
		local ne = 0
		for _, uu in ipairs(snap.units) do if uu.side ~= 0 then ne = ne + 1 end end
		STACK.last_enemy_count = ne
	end
	for _, u in ipairs(snap.units) do
		local s0 = byidx[u.i]
		local gained = s0 and (u.ench & ~s0.ench) or 0
		local taken = s0 and (u.dmg - s0.dmg) or 0
		if combat_csv then
			local fmt = COMBAT_FMT
			combat_csv:write(string.format(fmt,
				last_turn or -1, combat_seq, phase, snap.tick, snap.att, snap.def, snap.wx, snap.wy, snap.plane, snap.terrain, snap.env, snap.city, snap.walls, snap.at_city, snap.cturn, snap.auto,
				snap.difficulty, snap.enemy, snap.enemy_personality, snap.enemy_objective, snap.enemy_fame, snap.our_fame, snap.rel_us_to_them, snap.rel_them_to_us,
				snap.treaty_them, snap.hostility_them, snap.hidden_rel_them, snap.contact_stage,
				u.i, u.side, u.unit_idx, u.type, UNIT_NAME[u.type] or "?", u.hero, u.level, u.xp, u.figures, u.hits, u.melee, u.ranged, u.tohit, u.defense, u.resist,
				u.status, u.dmg, u.dmg_undeath, u.dmg_irrev, u.ench, u.item_ench, u.effects, u.abil, u.action, u.cgx, u.cgy, u.mana, u.odmg, gained, taken))
		end
		local sd = sides[u.side] or { n = 0, alive = 0, names = {}, dead = {} }
		sd.n = sd.n + 1
		local nm = (UNIT_NAME[u.type] or "?") .. (u.level > 0 and ("L" .. u.level) or "") .. ((u.dmg > 0) and ("d" .. u.dmg) or "")
		if u.status == 0 then sd.alive = sd.alive + 1; sd.names[#sd.names + 1] = nm else sd.dead[#sd.dead + 1] = nm .. "(s" .. u.status .. ")" end
		sides[u.side] = sd
	end
	if combat_csv then combat_csv:flush() end
	local parts = {}
	for side, sd in pairs(sides) do
		parts[#parts + 1] = string.format("p%d%s %d/%d alive {%s}%s", side, side == 0 and "(us)" or "", sd.alive, sd.n, table.concat(sd.names, " "),
			#sd.dead > 0 and (" lost {" .. table.concat(sd.dead, " ") .. "}") or "")
	end
	H.log("COMBAT #%d %s turn=%d at (%d,%d,%d) t=%d at_city=%d env=%d city='%s' walls=%d attacker=p%d defender=p%d enemy=p%d pers=%d obj=%d rel=%d/%d treaty=%d host=%d cturn=%d auto=%d units=%d: %s",
		combat_seq, phase, last_turn or -1, snap.wx, snap.wy, snap.plane, snap.terrain, snap.at_city, snap.env, snap.city, snap.walls, snap.att, snap.def, snap.enemy,
		snap.enemy_personality, snap.enemy_objective, snap.rel_us_to_them, snap.rel_them_to_us, snap.treaty_them, snap.hostility_them, snap.cturn, snap.auto, snap.n, table.concat(parts, " vs "))
end
local combat_last_good = nil
function H.combat_track()
	local cs = dosbox.current_screen()
	if cs == "Combat" or tick - last_cturn_tick < 4 then         -- _combat_turn (C51C) moved within 4 ticks: a battle is running   /* CLAUDE */
		combat_last_tick = tick
		if not combat_on then combat_on = true; combat_seq = combat_seq + 1; combat_start_tick = tick; combat_snapshot = nil; combat_last_good = nil end
		if tick % 2 == 0 then
			local snap = H.combat_read_valid()
			if snap then
				combat_last_good = snap
				if not combat_snapshot then combat_snapshot = snap; H.combat_dump("start", snap, nil) end
			end
		end
	elseif combat_on and tick - combat_last_tick > 20 then
		combat_on = false
		if combat_snapshot and combat_last_good then H.combat_dump("end", combat_last_good, combat_snapshot) end
		combat_snapshot, combat_last_good = nil, nil
	end
end

local confirm_box_seen, confirm_box_is_resign, food_box_count = false, false, 0
local banished_state, banish_pending = false, false   -- s_WIZARD.casting_spell_idx == 214 (Spell Of Return, MOM_DAT.h:1481 / Spellbook.h:240)   /* CLAUDE */

function H.policy()
	local list, n = H.read_fields()
	local menu, done, auto, buttons, regions, nvis = false, false, false, {}, {}, 0
	local ok_btn, cancel_btn, text_input = nil, nil, nil
	local done_btn, auto_btn, patrol_btn = nil, nil, nil   -- patrol_btn: exp36 (MainScr.c:2297: Patrol at (280,176), no hotkey)   /* CLAUDE */
	local has_yes, has_no, yes_btn, next_btn, reject_btn = false, false, nil, nil, nil   -- Confirmation_Box Yes/No; Next Turn field; offer Reject   /* CLAUDE */
	local wait_btn, has_r_btn, hire_btn, no_btn = nil, false, nil, nil
	local r_btn, info_btn = nil, nil                        -- 'R' raze field; the Info (advisors) top-bar button   /* CLAUDE */
	local hidden_esc = nil                                   -- a hidden (500,500) field with hotkey Esc   /* CLAUDE */
	local vault_slots, anvil_field = {}, nil                -- Item_Screen: 4 vault slots at (69/90/111/132,174)-(+19,189), anvil (26,157)-(65,191)   /* CLAUDE */
	for _, f in ipairs(list) do
		if not f.vis and f.hk == 27 then hidden_esc = f end   -- CLAUDE
		if f.t == 7 and f.y1 == 174 and f.y2 == 189 and (f.x1 == 69 or f.x1 == 90 or f.x1 == 111 or f.x1 == 132) then vault_slots[#vault_slots + 1] = f end   -- CLAUDE
		if f.t == 7 and f.x1 == 26 and f.y1 == 157 and f.x2 == 65 and f.y2 == 191 then anvil_field = f end   -- CLAUDE
		if f.vis then
			nvis = nvis + 1
			local w, h = f.x2 - f.x1, f.y2 - f.y1
			if f.t == 0 then
				buttons[#buttons + 1] = f
				if f.hk == 89 then has_yes = true; yes_btn = f end     -- 'Y'
				if f.hk == 236 and f.x1 >= 240 and f.y1 >= 100 then reject_btn = f end   -- offer popups: Reject is the hk-236 panel button; the mercenary layout has it at y 175+, the hero/item one at (257,155)-(305,166) (exp24: 8 games stalled on it)   /* CLAUDE */
				if f.x1 >= 240 and f.t == 0 and f.hk ~= 236 and f.y1 >= 130 and f.y1 < 175 and f.y2 <= 175 then hire_btn = f end   -- Hire / the first button: (246,160)-(294,171) or (257,136)-(305,147); hk 'H' enabled, 0 disabled   /* CLAUDE */
				if f.hk == 78 and f.y1 < 170 then has_no = true; no_btn = f end     -- 'N' (not the Next Turn field at y 175)
				if f.hk == 71 and f.y1 < 16 then menu = true end      -- 'G' Game: overland menu row
				if f.hk == 73 and f.y1 < 16 then info_btn = f end     -- 'I' Info: the advisors menu (Boss: tax rate lives there)   /* CLAUDE */
				if f.hk == 68 then done = true; done_btn = f end       -- 'D' Done
				if f.hk == 0 and f.x1 == 280 and f.y1 == 176 then patrol_btn = f end   -- Patrol: the hotkey-less action button (exp36)   /* CLAUDE */
				if f.hk == 87 and f.y1 >= 180 and f.x1 >= 240 then wait_btn = f end   -- 'W' Wait (246,186): the only button of a dropped-stack Main Screen   /* CLAUDE */
				if f.hk == 82 then has_r_btn = true; r_btn = r_btn or f end   -- 'R' (Combat_Results_Scroll: raze prompt); r_btn = the field, clicked only under OG_STYLE_RAZE   /* CLAUDE */
				if f.hk == 65 and f.y1 > 160 then auto = true; auto_btn = f end -- 'A' Auto: combat panel
				if f.hk == 79 and not ok_btn then ok_btn = f end       -- 'O' OK
				if f.hk == 67 or f.hk == 27 then cancel_btn = f end    -- 'C' Cancel / Esc
			elseif f.t == 7 and f.hk == 78 and f.y1 >= 170 and f.x1 >= 240 then
				next_btn = f                                           -- Next Turn: hidden 'N' field (248,175)-(313,199), only when all_units_moved   /* CLAUDE */
			elseif f.t == 4 then
				text_input = f                                         -- ft_input: a name prompt
			elseif f.t == 7 and w >= 30 and w < 300 and h >= 8 and h < 100 then
				regions[#regions + 1] = f                              -- a selectable row/choice
			end
		end
	end
	if auto_cooldown > 0 then auto_cooldown = auto_cooldown - 1 end

	-- How long has this exact field set been on screen? (policy ticks)
	local sig = H.signature(list)
	if sig == prev_sig then sig_streak = sig_streak + 1 else sig_streak, explore_idx = 0, 0 end
	if dosbox.current_screen() == "HallOfFame" then hall_of_fame_seen = true end   -- CLAUDE
	do                                                        -- banishment transitions (Banish_Wizard sets Spell Of Return before its resign box)   /* CLAUDE */
		local casting = dosbox.readw(dg, OFF.players + OFF.p_casting) == 214
		if casting and not banished_state then
			banished_state, banish_pending = true, true; banishments = banishments + 1
			H.log("BANISHED at turn %d (cities=%d units=%d): the capital fell; the resign box is next, answer No", last_turn or -1, human_cities, select(3, H.human_metrics()))
		elseif banished_state and not casting then
			banished_state = false
			H.log("RETURNED at turn %d (Spell Of Return complete)", last_turn or -1)
		end
	end
	H.combat_track()   -- CLAUDE
	prev_sig = sig
	local sname, sid = dosbox.current_screen()
	local stuck = sig_streak >= 6                 -- same state for >= 6 policy ticks
	local yes_no_box = has_yes and has_no and nvis <= 4   -- CLAUDE
	if not (has_yes and has_no) then confirm_box_seen = false end   -- CLAUDE
	if #vault_slots < 4 then items_drop_tries = 0 end   -- CLAUDE
	local full_hk27 = nil                                   -- full-screen type-7 field with the Esc hotkey   /* CLAUDE */
	for _, f in ipairs(list) do if f.vis and f.t == 7 and f.hk == 27 and f.x1 == 0 and f.x2 >= 319 then full_hk27 = f end end
	local aum = dosbox.readw(dg, OFF.all_units_moved)
	-- Boss: the 'N' key does nothing without the field; click the field when it exists   /* CLAUDE */
	-- og_style22 turn 68 / og_style31 turn 86: the presented stack was dropped (count 0)
	-- while all_units_moved stays 0; no field accepts input. Re-present a stack through
	-- the City screen and a garrison click: first a city holding an unfinished unit,
	-- else any human city of size >= 1 (the main loop then moves on to the idle stack).   /* CLAUDE */
	local function recover_dropped_stack()
		local seg, off = H.read_far(dg, OFF.units_ptr)
		local n = dosbox.readw(dg, OFF.units_n)
		local found = nil
		for i = 0, math.min(n, 1999) - 1 do
			local u = off + i * OFF.unit_size
			if dosbox.readb(seg, u + OFF.unit_owner) == 0 and dosbox.readb(seg, u + OFF.u_finished) == 0 then
				local ci = H.city_index_at(dosbox.readb(seg, u), dosbox.readb(seg, u + 1), dosbox.readb(seg, u + 2))
				if ci then
					local cseg, coff = H.read_far(dg, OFF.cities_ptr)
					if dosbox.readb(cseg, coff + ci * OFF.city_size + OFF.city_size_b) > 0 then
						found = { idx = i, wx = dosbox.readb(seg, u), wy = dosbox.readb(seg, u + 1) }; break
					end
				end
			end
		end
		if not found then
			local cseg, coff = H.read_far(dg, OFF.cities_ptr)
			local nc = dosbox.readw(dg, OFF.cities_n)
			for i = 0, math.min(nc, 199) - 1 do
				local c = coff + i * OFF.city_size
				if dosbox.readb(cseg, c + OFF.city_owner) == 0 and dosbox.readb(cseg, c + OFF.city_size_b) > 0 then
					for k = 0, math.min(n, 1999) - 1 do
						local u = off + k * OFF.unit_size
						if dosbox.readb(seg, u + OFF.unit_owner) == 0 and dosbox.readb(seg, u) == dosbox.readb(cseg, c + 0x0F)
						   and dosbox.readb(seg, u + 1) == dosbox.readb(cseg, c + 0x10) and dosbox.readb(seg, u + 2) == dosbox.readb(cseg, c + 0x11) then
							found = { idx = k, wx = dosbox.readb(seg, u), wy = dosbox.readb(seg, u + 1), fallback = true }; break
						end
					end
					if found then break end
				end
			end
		end
		local sx, sy = found and H.tile_screen(found.wx, found.wy)
		if sx then
			if STACK.recent_done() then return "wait (Done just sent; settler recovery next tick)" end   -- same race   /* CLAUDE */
			settler_task = { stage = "city", settler = found.idx, since = tick, recover = true }
			H.rclick(H.point_rect(sx, sy))
			style_log[#style_log + 1] = string.format("RECOVER dropped stack via city at (%d,%d)%s", found.wx, found.wy, found.fallback and " (fallback: no unfinished unit in a city)" or "")
			return "rclick city tile (recover the dropped stack)"
		end
		return "wait (dropped stack, no city to recover through)"
	end
	local function answer_offer()                             -- "Mercenary for Hire" / hero offer popup   /* CLAUDE */
		if STYLE_HIRE and hire_btn and hire_btn.hk == 72 then
			H.click(hire_btn); style_log[#style_log + 1] = "offer accepted (Hire)"
			return "click Hire (offer accepted)"
		end
		H.click(reject_btn); style_log[#style_log + 1] = "offer declined (Reject" .. ((hire_btn and hire_btn.hk == 0) and ", Hire disabled" or "") .. ")"
		return "click Reject (offer declined)"
	end
	-- Boss's policy: never end a turn with TOTAL FOOD < 0 while a city can still add a
	-- farmer. Open the city with the most workers; the City-screen branch adds farmers.   /* CLAUDE */
	local function start_food_task()
		local ci = H.food_city(food_maxed)
		if not ci then return nil end
		local farmers, food, wx, wy = H.city_farmers(ci)
		local sx, sy = H.tile_screen(wx, wy)
		if not sx then food_maxed[ci] = true; return nil end          -- off view: skip this turn
		food_task = { stage = "open", city = ci, since = tick, last_farmers = farmers }
		H.rclick(H.point_rect(sx, sy))
		style_log[#style_log + 1] = string.format("FOOD %d: open city %d (farmers %d, food_units %d)", H.food_total(), ci, farmers, food)
		return "rclick city tile (food deficit: add farmers)"
	end
	-- /* CLAUDE 2026-12-09 */ farmer trim: open the city with the most farmers; the City-screen branch clicks one farmer back to work
	local function start_trim_task()
		local ci = H.trim_city(trim_maxed)
		if not ci then return nil end
		local farmers, food, wx, wy = H.city_farmers(ci)
		if farmers < 1 then trim_maxed[ci] = true; return nil end
		local sx, sy = H.tile_screen(wx, wy)
		if not sx then trim_maxed[ci] = true; return nil end
		food_task = { stage = "open", city = ci, since = tick, last_farmers = farmers, dir = -1 }
		trim_count = trim_count + 1
		H.rclick(H.point_rect(sx, sy))
		style_log[#style_log + 1] = string.format("TRIM %d: open city %d (farmers %d, food_units %d)", H.food_total(), ci, farmers, food)
		return "rclick city tile (food surplus: farmer -> worker)"
	end
	local function next_turn(why)
		if reject_btn then return answer_offer() .. " (" .. why .. ")" end
		if TAX.want and next_btn and TAX.tries < 3 then                                 -- set the tax rate once (Boss: Advisors -> Tax Rate; F7 opens it)   /* CLAUDE */
			local t = dosbox.readw(dg, OFF.players + OFF.p_tax)
			if TAX.task and tick - TAX.task.since > 20 then TAX.task = nil; TAX.tries = TAX.tries + 1 end
			if t ~= TAX.want and not TAX.task then
				TAX.task = { since = tick }
				-- Boss: clicks over keys. Info (top bar) -> advisors list -> row 6 Tax Collector -> tax rows; F7 is the fallback
				-- when the chain has failed once (TAX.tries).   /* CLAUDE */
				if info_btn and TAX.tries == 0 then H.click(info_btn); return "click Info (advisors menu; Tax Collector next)" end
				H.key("f7"); return "key f7 (Tax Collector: set tax rate)"
			end
			if t == TAX.want and not TAX.logged then TAX.logged = true; H.log("TAX rate set to %d (tries %d)", t, TAX.tries) end
		end
		if MAP.clear > 0 and MAP.clear_targets:find("cities") and next_btn and not STACK.look_pending and STACK.look_turn ~= last_turn and not settler_task and not city_task and not food_task and not BUY.task then
			-- the Enemy City look: a right-click on a neutral city, here at the end of the turn with no stack selected
			-- (at the start of the turn the capital's stack is active and the click would be a move order)   /* CLAUDE */
			if STACK.recent_done() then return "wait (Done just sent; city look next tick)" end
			STACK.look_turn = last_turn
			local lx, ly, lsx, lsy = H.city_to_look()
			if lx then
				STACK.look_pending = { wx = lx, wy = ly, since = tick, turn = last_turn or 0 }
				H.rclick(H.point_rect(lsx, lsy))
				return string.format("rclick neutral city (%d,%d) (Enemy City window)", lx, ly)
			end
		end
		local X = STACK.explore                                                              -- /* CLAUDE 2026-12-10 */ Magic Spirit from the spellbook, once per turn
		if X.spirits > 0 and next_btn and not X.cast and X.cast_turn ~= last_turn and X.cast_fail < 3 and not city_task and not food_task and not settler_task and not BUY.task then
			if STACK.recent_done() then return "wait (Done just sent; spellbook next tick)" end
			X.cast_turn = last_turn
			local alive, casting = H.spirit_count()
			if casting == 0 and alive < X.spirits then
				local spells_btn = nil
				for _, f in ipairs(list) do if f.t == 0 and f.hk == 83 and f.y2 <= 16 then spells_btn = f end end
				if spells_btn then
					X.cast = { since = tick, turn = last_turn or 0, flips = 0 }
					H.click(spells_btn); return "click Spells (cast Magic Spirit)"
				end
			end
		end
		if BUY.min and next_btn and not BUY.task and BUY.turn ~= last_turn and not city_task and not food_task and not settler_task then   -- Buy once per turn   /* CLAUDE */
			if STACK.recent_done() then return "wait (Done just sent; buy next tick)" end   -- exp16: a skip here cost the turn-16 walls purchase   /* CLAUDE */
			BUY.turn = last_turn
			local g = H.s16(dosbox.readw(dg, OFF.players + OFF.p_gold))
			if g >= BUY.min then
				local ci, sx, sy, cons = H.buy_city()
				if ci then
					BUY.task = { stage = "open", city = ci, since = tick, gold = g, cons = cons }
					H.rclick(H.point_rect(sx, sy))
					return string.format("rclick city %d tile (buy: gold %d, cons %d)", ci, g, cons)
				end
			end
		end
		if next_btn and not food_task and H.food_total() < 0 then
			if STACK.recent_done() then return "wait (Done just sent; food task next tick)" end   -- /* CLAUDE */
			local a = start_food_task()
			if a then return a end
		end
		if next_btn and not food_task and TRIM and trim_count < 3 and H.food_total() >= TRIM_KEEP + 2 then   -- /* CLAUDE 2026-12-09 */ farmer trim
			if STACK.recent_done() then return "wait (Done just sent; trim task next tick)" end
			local a = start_trim_task()
			if a then return a end
		end
		if next_btn then H.click(next_btn); return "click Next Turn (" .. why .. ")" end
		return string.format("wait (no Next Turn field, all_units_moved=%d; %s)", aum, why)
	end

	-- One-off probe (OG_PROBE_PROD): on the production screen, find the DGROUP
	-- far-pointer slot of product_indexes (row -> item id) near product_fields (C00E).
	if PROBE_PROD and not prod_probed and ok_btn and cancel_btn and #regions >= 4 then
		prod_probed = true
		local cnt = H.s16(dosbox.readw(dg, 0xC000))
		H.log("PROBE_PROD: build_table_field_count@C000=%d rows(regions)=%d", cnt, #regions)
		-- (a) a run of `cnt` plausible item ids anywhere in DGROUP (near array or a
		-- far-pointer target in DGROUP); (b) near-pointer slots to such a run
		local function run_at(seg, off)
			local vals, distinct, nb, nu = {}, {}, 0, 0
			for i = 0, cnt - 1 do
				local v = H.s16(dosbox.readw(seg, off + i * 2))
				if v >= 1 and v <= 35 then nb = nb + 1 elseif v >= 135 and v <= 298 then nu = nu + 1 else return nil end
				vals[#vals + 1] = v; distinct[v] = true
			end
			local nd = 0; for _ in pairs(distinct) do nd = nd + 1 end
			if nd >= 3 and nb >= 2 and nu >= 1 then return table.concat(vals, ",") end
			return nil
		end
		local hits = 0
		for off = 0x0000, 0xFFC0, 2 do
			local r = run_at(dg, off)
			if r then hits = hits + 1; if hits <= 8 then H.log("PROBE_PROD: DGROUP run at %04X items=%s", off, r) end end
		end
		for slot = 0x0000, 0xFFFC, 2 do
			local noff = dosbox.readw(dg, slot)
			if noff < 0xFFC0 then
				local r = run_at(dg, noff)
				if r then hits = hits + 1; if hits <= 16 then H.log("PROBE_PROD: near ptr slot %04X -> %04X items=%s", slot, noff, r) end end
			end
		end
		for slot = 0x0000, 0xFFFA, 2 do
			local off, seg = dosbox.readw(dg, slot), dosbox.readw(dg, slot + 2)
			if seg > 0x1000 and seg < 0xA000 and cnt > 0 and cnt < 40 and off < 0xFF00 then
				local vals, ok, distinct, prev = {}, true, {}, -1
				for i = 0, cnt - 1 do
					local v = H.s16(dosbox.readw(seg, off + i * 2))
					vals[#vals + 1] = v; distinct[v] = true
					if not ((v >= 1 and v <= 35) or (v >= 135 and v <= 298)) then ok = false end
					if v <= prev then ok = false end          -- ascending: buildings then units
					prev = v
				end
				local nd = 0; for _ in pairs(distinct) do nd = nd + 1 end
				if ok and nd >= 3 then H.log("PROBE_PROD: slot %04X -> %04X:%04X items=%s", slot, seg, off, table.concat(vals, ",")) end
			end
		end
	end

	-- Per-turn quick save (F10 = Save_SAVE_GAM(8) on the main screen), once per
	-- turn, when the overland is accepting input; DeMoM gets `quicksave`.
	local on_overland = menu or (nvis <= 2 and sid == OVERLAND_ID)
	if on_overland and last_turn and last_turn > 0 and not quicksaved[last_turn] and MOM_DIR then
		quicksaved[last_turn] = true
		dosbox.tap_key("f10")
		H.hms_line("wait 4f")
		H.hms_line("quicksave")
		save_pending = true
		last_action = "key f10 (quick save)"
		return
	end

	local action
	local build_btn, change_btn, city_ok, city_buy = nil, nil, nil, nil
	for _, f in ipairs(buttons) do
		if f.hk == 66 and f.x1 >= 240 and f.y1 >= 170 then build_btn = f end  -- 'B' Build (found city): unit-action slot (280,186)
		if f.hk == 67 and f.y1 >= 185 and f.x1 >= 240 and f.x1 <= 255 then change_btn = f end -- City screen Change (247,188)
		if f.hk == 79 and f.y1 >= 185 and f.x1 >= 280 then city_ok = f end     -- City screen OK (286,188)
		if f.hk == 66 and f.y1 >= 185 then city_buy = f end                    -- City screen Buy (214,188)
	end
	local city_screen = change_btn and city_ok and not menu
	local prod_items = (STYLE == "basic" and ok_btn and cancel_btn and #regions >= 2 and not city_screen) and H.production_items() or nil
	local overland_idle = nvis <= 2 and (sid == OVERLAND_ID or sid == -1)   -- tracker is silent on core=dynamic
	if city_task and tick - city_task.since > 60 then           -- give up on a stuck city task
		style_log[#style_log + 1] = "city task timed out at stage " .. city_task.stage
		managed[city_task.city] = true; city_task = nil
	end

	-- Combat, driven by _auto_combat_flag (Boss, Combat.c): 0 at every battle start; the
	-- Auto button (170,178) 'A' flips it. While it is 1 the battle loop registers ONLY a
	-- full-screen hidden field with the Esc hotkey, and ANY click or Esc turns auto off
	-- again (og_batch4 seed 778: the one-field press handler did exactly that). So: on
	-- the battle screen with the flag 0, click Auto until the flag reads 1; with the flag
	-- 1 and that single field up, send nothing and hold the stall watchdog off.   /* CLAUDE */
	-- The flag stays 1 after a battle (reset only at the next battle start), and a
	-- production-screen popup also registers one full-screen hk-27 field (og_batch5 seed
	-- 778 sat on it for 4000 ticks). So "auto combat running" also needs the screen
	-- tracker on Combat, and after 200 ticks in that state the press is sent anyway: it
	-- ends a Wait_For_Input, and if it cancels a real auto battle the flag reads 0 and
	-- Auto is clicked again (self-healing).   /* CLAUDE */
	-- Boss's classification (no "battle in progress" word exists): RUNNING ON AUTO =
	-- fields_count == 2 (unused slot 0 + the full-screen auto-cancel field), C432 == 1,
	-- _combat_turn (C51C) increasing; RUNNING MANUAL = the battle field set with the Auto
	-- button and C432 == 0; RESULTS SCROLL = 4 fields ('R' x2 + full-screen Esc); BACK ON
	-- MAP = the Main Screen's fields, C432/C51C stale. A new battle shows as C51C dropping
	-- to 0. C51C unchanged for 300 ticks in the auto state = possibly hung: log, screenshot,
	-- then the press (it cancels auto; the flag reads 0 and Auto is clicked again).   /* CLAUDE */
	local auto_on = dosbox.readw(dg, OFF.auto_combat) == 1
	local cturn = H.s16(dosbox.readw(dg, OFF.combat_turn))
	if cturn ~= last_cturn then last_cturn, last_cturn_tick = cturn, tick end
	local nfields = dosbox.readw(dg, OFF.fields_count)
	-- og_s781: an overland popup with one full-screen Esc field also gives fields_count 2
	-- with the stale flag at 1 and cost 300 ticks each time. A battle is only assumed
	-- when the screen tracker is on Combat or the battle turn changed within 150 ticks.   /* CLAUDE */
	local auto_running = (nfields == 2) and auto_on and full_hk27 and (sname == "Combat" or tick - last_cturn_tick < 150)
	if auto_running and tick - last_cturn_tick < 150 then
		action = string.format("wait (auto combat running, battle turn %d)", cturn)
		combat_active_tick = tick
	elseif auto_running then
		style_log[#style_log + 1] = string.format("COMBAT possibly hung: battle turn %d unchanged for %d ticks (auto on, screen %s)", cturn, tick - last_cturn_tick, tostring(sname))
		if dosbox.screenshot then dosbox.screenshot() end
		last_cturn_tick = tick
		H.click({ x1 = 279, y1 = 64, x2 = 281, y2 = 66 }); action = "press+release (auto combat hung: cancel, Auto again)"   -- side panel, never the map   /* CLAUDE */
	elseif auto and not menu then
		if auto_on then action = "wait (auto combat, flag=1, buttons still registered)"
		elseif tick - (combat_auto_tick or -100) >= 5 then
			combat_auto_tick = tick
			H.key("a", auto_btn); action = "click Auto (combat, flag=0)"
		else action = "wait (Auto clicked, flag not yet 1)" end
		combat_active_tick = tick
	elseif STACK.explore.cast and sname == "Spellbook" and H.spellbook_rows(list) then
		-- /* CLAUDE 2026-12-10 */ the overland spellbook: find Magic Spirit's page in m_spellbook_pages, flip to it, click its row
		local X = STACK.explore
		local rows, fwd, back = H.spellbook_rows(list)
		local p, s, count = H.spellbook_find(H.MAGIC_SPIRIT_SPELL)
		local left = H.s16(dosbox.readw(dg, 0xC924))                                       -- g_spellbook_left_page (Spellbook.c:330 "WZD dseg:C924"; C8FC is the page-turn animation stage)
		if not p then
			H.log("CAST: Magic Spirit is not in the spellbook (%s pages); no more attempts", tostring(count)); X.cast = nil; X.cast_fail = 3
			H.key("esc"); action = "key esc (spellbook: no Magic Spirit)"
		elseif tick - X.cast.since > 80 or X.cast.flips > 12 then
			X.cast = nil; X.cast_fail = X.cast_fail + 1
			H.key("esc"); action = "key esc (spellbook task timed out)"
		elseif tick - X.cast.since < 3 then action = "wait (spellbook opening)"
		elseif p == left or p == left + 1 then
			-- the two open pages are left and left + 1 whatever the parity of left (smoke test 2026-12-10: left page 1 at turn 1, B refused below 2)   /* CLAUDE */
			local row = rows[(p - left) * 6 + s]
			X.cast = nil; X.casts = X.casts + 1
			H.log("CAST: Magic Spirit, spellbook page %d slot %d (left page %d of %d), turn %d, mana %d", p, s, left, count, last_turn or 0, H.s16(dosbox.readw(dg, OFF.players + OFF.p_mana)))
			H.click(row); action = string.format("click spellbook row %d (Magic Spirit)", (p - left) * 6 + s)
		elseif p > left + 1 and count - 2 > left then X.cast.flips = X.cast.flips + 1; H.click(fwd); action = "click spellbook F (page forward)"
		elseif p < left and left > 1 then X.cast.flips = X.cast.flips + 1; H.click(back); action = "click spellbook B (page back)"
		else
			H.log("CAST: Magic Spirit on page %d, left page %d of %d: no page turn reaches it; giving up this turn", p, left, count)
			X.cast = nil; X.cast_fail = X.cast_fail + 1
			H.key("esc"); action = "key esc (spellbook: page unreachable)"
		end
	elseif STACK.explore.cast and sname ~= "Spellbook" and tick - STACK.explore.cast.since > 30 then
		STACK.explore.cast = nil; STACK.explore.cast_fail = STACK.explore.cast_fail + 1       -- /* CLAUDE 2026-12-10 */
		action = "spellbook never opened; cast task dropped"
	elseif TAX.task and H.advisor_rows(list) then
		-- the Info menu (advisors list): row 6 = Tax Collector opens the Tax Per Population screen (Boss: clicks over keys)   /* CLAUDE */
		TAX.task.since = tick
		H.click(H.advisor_rows(list)[7]); action = "click Advisors row 6 (Tax Collector)"
	elseif TAX.task and H.tax_rows(list) then
		-- Tax Per Population screen: click the wanted row, which closes the screen   /* CLAUDE */
		local r = H.tax_rows(list)[TAX.want + 1]
		TAX.task = nil; TAX.tries = TAX.tries + 1
		H.click(r); action = string.format("click tax row %d (Tax Per Population)", TAX.want)
	elseif has_yes and has_no and no_btn and yes_btn then
		-- A Confirmation_Box. Read its text once: Banish_Wizard's "...Do you wish to resign?"
		-- (ReMoM CONQUEST.c:1106) ended most exp2-4 games as resignations with 2-4 cities held
		-- ("click first button" took Yes); the food box after our Next Turn gets Boss's policy
		-- (N, farmers, Y only when every city is maxed); anything else: No.   /* CLAUDE */
		-- The first box after a banishment transition is Banish_Wizard's resign box (the flag is
		-- set just before it); later boxes while still banished are ordinary (food) boxes.   /* CLAUDE */
		if not confirm_box_seen then
			confirm_box_seen = true
			confirm_box_is_resign = banish_pending
			banish_pending = false
			H.log("CONFIRM box at turn %d (cities=%d units=%d food=%d resign=%s) after '%s'", last_turn or -1, human_cities,
				select(3, H.human_metrics()), H.food_total(), tostring(confirm_box_is_resign), tostring(last_action))
		end
		local lair_text = (function() local lp = dosbox.readw(dg, 0xC2FC); return (lp > 0) and H.read_str(dg, lp, 180) or "" end)()   -- lair_message_box_text (Lair.c:181), the player's words   /* CLAUDE */
		if STACK.reinf and STACK.reinf.attack and lair_text:find("wish to enter") then
			H.log("CLEAR enter: %s", (lair_text:gsub("[%c\t]", " "):gsub("%.(%a)", " %1"):gsub("%s+", " ")))
			STACK.reinf.entered = last_turn or 0
			H.click(yes_btn); action = "click Yes (clearing party enters the lair)"
		elseif STACK.reinf and STACK.reinf.scout and not STACK.reinf.reported and lair_text:find("wish to enter") then
			local r = STACK.reinf
			r.reported = true                                                    -- the box lingers a tick: record once   /* CLAUDE */
			local key = string.format("%d,%d", r.tx, r.ty)
			STACK.reports = STACK.reports or {}
			local clean = lair_text:gsub("[%c\t]", " "):gsub("%.(%a)", " %1"):gsub("%s+", " ")   -- read_str shows the wrap markers as '.', never followed by a space   /* CLAUDE */
			STACK.reports[key] = clean
			H.log("LAIR REPORT turn %d at (%d,%d) %s: %s", last_turn or 0, r.tx, r.ty, tostring(r.kind), clean)
			local rf = io.open(OUT .. "/lair-reports.tsv", "a")
			if rf then rf:write(string.format("%d\t%d\t%d\t%s\t%s\n", last_turn or 0, r.tx, r.ty, tostring(r.kind), clean)); rf:close() end
			r.tx, r.ty = r.hx, r.hy                                              -- the scout walks home; arrival dissolves the task   /* CLAUDE */
			H.click(no_btn); action = "click No (lair prompt read; the scout does not enter)"
		elseif confirm_box_is_resign then
			H.click(no_btn); action = "click No (resign box after banishment: never resign)"
		elseif BUY.task and BUY.task.stage == "confirm" then
			BUY.task.stage, BUY.task.since = "close", tick                   -- "Do you wish to spend N Gold by purchasing ...?"   /* CLAUDE */
			H.click(yes_btn); action = "click Yes (purchase)"
		elseif last_action and (last_action:find("^click Next Turn") or last_action:find("^click No") or last_action:find("^No ")) then
			food_box_count = food_box_count + 1
			if H.food_city(food_maxed) and food_box_count <= 2 then
				H.key("n", no_btn); action = "No (food box: raise farmers first)"
				style_log[#style_log + 1] = string.format("FOOD BOX answered N (total %d)", H.food_total())
			else
				H.key("y", yes_btn); action = "Yes (food box: every city maxed, or the box came back)"
				style_log[#style_log + 1] = string.format("FOOD BOX answered Y: turn %d deficit %d (maxed=%s, count %d)", last_turn or 0, H.food_total(),
					tostring(H.food_city(food_maxed) == nil), food_box_count)
				H.log("FOOD BOX answered Y at turn %d: deficit %d, every city maxed=%s, box seen %d times this turn", last_turn or 0, H.food_total(),
					tostring(H.food_city(food_maxed) == nil), food_box_count)
			end
		else
			H.click(no_btn); action = "click No (confirmation box, unidentified: default No)"
		end
	elseif city_screen and STYLE == "basic" then
		-- City screen: Change production when that is the task, otherwise leave
		if settler_task and city_task and (settler_task.stage == "city" or settler_task.stage == "activate") then
			city_task = nil                                          -- CLAUDE: the settler's visit wins; the review is redone later
		end
		if settler_task and not city_task and (settler_task.stage == "city" or settler_task.stage == "activate") then
			-- leave via garrison slot 0 (hidden field at 215,102; click 223,109): the
			-- stack stays selected. The City screen registers its fields over a few
			-- ticks, so wait for that field; re-click if the screen lingers.
			local garrison_field = nil
			for _, f in ipairs(list) do
				if f.vis and f.t == 7 and f.x1 >= 213 and f.x1 <= 217 and f.y1 >= 100 and f.y1 <= 104 then garrison_field = f end
			end
			-- Boss: garrison slot 0 is the inclusive rectangle x 214..230, y 101..115
			-- (centre 222,108); hold the button across >= 1 poll and release inside it,
			-- else a buffered click resolves to a later overlapping field.   /* CLAUDE */
			if settler_task.stage == "city" and garrison_field then
				settler_task.stage = "activate"; settler_task.since = tick
				H.click(H.point_rect(222, 108), GARRISON_HOLD); action = "click garrison icon 0 held (leave City screen, stack selected)"
			elseif settler_task.stage == "activate" and tick - settler_task.since > 10 and garrison_field then
				settler_task.since = tick
				style_log[#style_log + 1] = string.format("garrison click FAILED: still City screen after release; point (222,108) held %d ticks; _unit_stack_count=%d",
					GARRISON_HOLD, dosbox.readw(dg, STACK.count))
				H.click(H.point_rect(222, 108), GARRISON_HOLD); action = "click garrison icon 0 held (again)"
			else
				action = "wait (City screen, settler task " .. settler_task.stage .. ")"
				if tick - settler_task.since > 60 then settler_task = nil; settler_fails = settler_fails + 1; H.key("o", city_ok); action = "key o (settler task timed out)" end
			end
		elseif food_task then
			-- Boss: one hidden field per non-rebel citizen at y 27..41, left to right; a click
			-- on figure i SETS farmer_count = i + 1, so figure index == farmer_count adds one.
			-- food_units (+0x64) is recomputed after each click; unchanged farmers = maxed.   /* CLAUDE */
			local farmers, food = H.city_farmers(food_task.city)
			local figs = {}
			for _, f in ipairs(list) do if f.vis and f.t == 7 and f.y1 == 27 and f.x1 < 230 then figs[#figs + 1] = f end end
			table.sort(figs, function(a, b) return a.x1 < b.x1 end)
			local garrison_field = nil
			for _, f in ipairs(list) do
				if f.vis and f.t == 7 and f.x1 >= 213 and f.x1 <= 217 and f.y1 >= 100 and f.y1 <= 104 then garrison_field = f end
			end
			if food_task.stage == "open" then
				food_task.stage, food_task.since = "farm", tick
				action = "City screen up (food task)"
			elseif food_task.stage == "farm" and food_task.dir == -1 then   -- /* CLAUDE 2026-12-09 */ trim: one farmer back to the workers
				if tick - food_task.since < 3 then
					action = "wait (farmer click settling)"
				elseif food_task.clicked and H.food_total() < 0 and figs[farmers + 1] then
					H.click(figs[farmers + 1]); food_task.clicked = false; food_task.since = tick; trim_maxed[food_task.city] = true
					style_log[#style_log + 1] = string.format("TRIM overshoot: city %d back to %d farmers", food_task.city, farmers + 1)
					action = "trim overshot: citizen back to farmer"
				elseif food_task.clicked and farmers == food_task.last_farmers then
					trim_maxed[food_task.city] = true; food_task.stage = "leave"; action = "trim: at the game minimum: leave"
					style_log[#style_log + 1] = string.format("TRIM: city %d at minimum %d farmers (total %d)", food_task.city, farmers, H.food_total())
				elseif food_task.clicked or H.food_total() < TRIM_KEEP + 2 or farmers < 1 then
					food_task.stage = "leave"; action = "trim done: leave"
					style_log[#style_log + 1] = string.format("TRIM done: city %d farmers %d food_units %d total %d", food_task.city, farmers, food, H.food_total())
				elseif figs[math.max(farmers - 1, 1)] then
					food_task.clicked, food_task.last_farmers, food_task.since = true, farmers, tick
					H.click(figs[math.max(farmers - 1, 1)]); action = string.format("click citizen %d (farmers %d -> %d)", math.max(farmers - 2, 0), farmers, farmers - 1)
				else
					trim_maxed[food_task.city] = true; food_task.stage = "leave"; action = "no citizen field (trim): leave"
				end
			elseif food_task.stage == "farm" then
				if tick - food_task.since < 3 then
					action = "wait (farmer click settling)"
				elseif H.food_total() >= 0 then
					food_task.stage = "leave"; action = "food fixed: leave"
					style_log[#style_log + 1] = string.format("FOOD fixed: city %d farmers %d food_units %d total %d", food_task.city, farmers, food, H.food_total())
				elseif food_task.clicked and farmers == food_task.last_farmers then
					food_maxed[food_task.city] = true; food_task.stage = "leave"
					action = "city maxed (farmers unchanged): leave"
					style_log[#style_log + 1] = string.format("FOOD: city %d maxed at %d farmers (total %d)", food_task.city, farmers, H.food_total())
				elseif figs[farmers + 1] then
					food_task.clicked, food_task.last_farmers, food_task.since = true, farmers, tick
					H.click(figs[farmers + 1]); action = string.format("click citizen %d (farmers %d -> %d)", farmers, farmers, farmers + 1)
				else
					food_maxed[food_task.city] = true; food_task.stage = "leave"
					action = string.format("no citizen field %d of %d: leave", farmers, #figs)
				end
			end
			if food_task and food_task.stage == "leave" then
				food_task = nil
				if garrison_field then H.click(H.point_rect(222, 108), GARRISON_HOLD); action = "click garrison icon 0 held (leave, food task)"
				else H.key("o", city_ok); action = "key o (leave City screen, food task; W follows)" end
			elseif food_task and tick - food_task.since > 60 then
				food_task = nil; H.key("o", city_ok); action = "key o (food task timed out)"
			end
		elseif BUY.task then
			-- Buy (214,188) 'B': City_Cost_To_Buy_Product = 4x / 3x / 2x the production cost by progress
			-- (City_ovr55.c:1469); the click does nothing unless n_turns_to_produce > 1 and the gold covers it
			-- (CityScr.c:620-623), else Confirmation_Box "Do you wish to spend N Gold by purchasing ..."   /* CLAUDE */
			local garrison_field = nil
			for _, f in ipairs(list) do
				if f.vis and f.t == 7 and f.x1 >= 213 and f.x1 <= 217 and f.y1 >= 100 and f.y1 <= 104 then garrison_field = f end
			end
			if BUY.task.stage == "open" and city_buy then
				BUY.task.stage, BUY.task.since = "confirm", tick
				H.key("b", city_buy); action = "key b (Buy)"
			elseif BUY.task.stage == "confirm" and tick - BUY.task.since < 6 then
				action = "wait (purchase box)"
			else
				local g = H.s16(dosbox.readw(dg, OFF.players + OFF.p_gold))
				if BUY.task.stage == "close" then
					BUY.count = BUY.count + 1; BUY.spent = BUY.spent + (BUY.task.gold - g)
					style_log[#style_log + 1] = string.format("BOUGHT city %d cons %d for %d gold (left %d)", BUY.task.city, BUY.task.cons, BUY.task.gold - g, g)
				else
					style_log[#style_log + 1] = string.format("BUY skipped: city %d cons %d gold %d (%s)", BUY.task.city, BUY.task.cons, g,
						city_buy and "no box: unaffordable or last turn" or "no Buy button")
				end
				BUY.task = nil
				if garrison_field then H.click(H.point_rect(222, 108), GARRISON_HOLD); action = "click garrison icon 0 held (leave, buy)"
				else H.key("o", city_ok); action = "key o (leave City screen, buy)" end
			end
		elseif not city_task and not settler_task then
			-- a finished building lands here with production reset to Housing: choose now
			city_task = { city = -1, stage = "pick", since = tick }
			H.key("c", change_btn); action = "key c (Change production, building completed)"
		elseif city_task and city_task.stage == "open" then
			city_task.stage = "pick"; city_task.since = tick
			H.key("c", change_btn); action = "key c (Change production)"
		elseif city_task and city_task.stage == "pick" then
			if tick - city_task.since < 10 then
				action = "wait (production screen opening)"
			else
				city_task.since = tick
				H.key("c", change_btn); action = "key c (Change production, again)"
			end
		else
			if city_task then managed[city_task.city] = true; city_task = nil end
			H.key("o", city_ok); action = "key o (leave city screen)"
		end
	elseif city_screen then
		H.key("o", city_ok); action = "key o (leave city screen)"
	elseif ((menu and not done) or overland_idle) and STYLE == "basic" and not city_task and last_turn and last_turn > 0
	       and aum ~= 0 and dosbox.readw(dg, OFF.stack_count) == 0 and not settler_task and STACK.recent_done() and H.city_needing_production() then
		-- a Done went out this tick or the last: a right-click on the city tile now would move that stack there
		-- (exp16 guard; the stacks note showed the garrison walking to the second city).   /* CLAUDE */
		action = "wait (Done just sent; open the city next tick)"
	elseif overland_idle and nfields <= 2 and STACK.done_tick and tick - STACK.done_tick < 10 then
		-- The overland re-registers its fields a few ticks after a Done; acting on the transient one-field state
		-- (an idle host gets here 4 ticks after the Done; a loaded host never did) ends the turn or drops the click.
		-- Seed 320: no production was ever set. Wait for the real overland.   /* CLAUDE */
		action = "wait (overland settling after Done)"
	elseif ((menu and not done) or overland_idle) and (menu or next_btn) and STYLE == "basic" and not city_task and last_turn and last_turn > 0
	       and aum ~= 0 and dosbox.readw(dg, OFF.stack_count) == 0 and not settler_task then   -- Boss: OK/Esc drop the presented stack   /* CLAUDE */
		-- no unit active: a RIGHT click on an own city opens the City screen. Only on the real overland (menu bar or
		-- Next Turn registered): in the one-field end-of-turn state the right-click ends the turn instead (seed 320:
		-- every turn, no production ever set, OG_TRACE tick 50 fields=1).   /* CLAUDE */
		local ci, cx, cy = H.city_needing_production()
		if ci and cx then
			city_task = { city = ci, stage = "open", since = tick }
			H.rclick({ x1 = cx - 1, y1 = cy - 1, x2 = cx + 1, y2 = cy + 1 })
			action = string.format("rclick city %d tile (%d,%d) to set production", ci, cx, cy)
			style_log[#style_log + 1] = string.format("open city %d at (%d,%d)", ci, cx, cy)
			if dosbox.screenshot then dosbox.screenshot() end
		elseif ci then
			managed[ci] = true                                   -- off-view this turn
			style_log[#style_log + 1] = string.format("city %d off view", ci)
			action = next_turn("city off view")
		elseif nvis == 1 and list[1] and list[1].hk == 27 and (list[1].x2 - list[1].x1) >= 300 then
			H.key("esc"); action = "key esc (modal, Esc-only)"
		elseif menu and not done and stuck and aum == 0 and dosbox.readw(dg, OFF.stack_count) == 0 and not settler_task then
			action = recover_dropped_stack()
		elseif yes_no_box and last_action and last_action:find("Next Turn") then
			-- Boss's policy: N, then farmers; Y only when every city is maxed (recorded).   /* CLAUDE */
			if H.food_city(food_maxed) and no_btn then
				H.key("n", no_btn); action = "No (food box: raise farmers first)"
				style_log[#style_log + 1] = string.format("FOOD BOX answered N (total %d)", H.food_total())
			else
				H.key("y", yes_btn); action = "Yes (food box: every city maxed)"
				style_log[#style_log + 1] = string.format("FOOD BOX answered Y: turn %d deficit %d (all cities maxed)", last_turn or 0, H.food_total())
			end
		elseif yes_no_box and no_btn then
			-- A Confirmation_Box outside the food context. The one basic meets is Banish_Wizard's
			-- "There are at least N turns remaining until you may return. Do you wish to resign?"
			-- (ReMoM CONQUEST.c:1106) after the capital falls; the stuck handler was clicking Yes,
			-- so most "defeats" in exp2-4 were resignations with 2-4 cities still held. Answer No.   /* CLAUDE */
			H.key("n", no_btn); action = "No (confirmation box outside the food context: never resign)"
			if not confirm_no_logged then
				confirm_no_logged = true
				H.log("CONFIRM box at turn %d answered N (cities=%d, units=%d); not the food box", last_turn or -1, human_cities, select(3, H.human_metrics()))
			end
		-- elseif stuck and sig_streak % 4 == 3 then                  /* CLAUDE */ Boss: never Enter to advance
		-- 	key("enter"); action = "key enter (overland idle, stuck)"
		elseif stuck and nfields == 1 then
			-- exp4 stall (baseline, turn 150): fields_count 1 is Wait_For_Input (Boss), Esc taps never end it   /* CLAUDE */
			H.click({ x1 = 279, y1 = 64, x2 = 281, y2 = 66 }); action = "press+release anywhere (Wait_For_Input, idle overland)"   -- (280,120): side panel, no field there; a release on the map tile (159,99) after the fields re-register moved the garrison out of the city (exp13 seeds 778/790: empty capital taken, no battle)   /* CLAUDE */
		elseif stuck and sig_streak % 4 == 1 then
			H.key("esc"); action = "key esc (overland idle, stuck)"
		else
			action = next_turn("overland idle")
		end
	end
	if not action and STACK.look_pending then                                   -- Enemy City window after the right-click   /* CLAUDE */
		local lk = STACK.look_pending
		if tick - lk.since >= 3 and tick - lk.since <= 40 and not lk.read then
			local parts = {}
			for _, f in ipairs(list) do if f.vis then parts[#parts + 1] = string.format("(%d,%d)-(%d,%d)t%dhk%d", f.x1, f.y1, f.x2, f.y2, f.t, f.hk) end end
			local g, names = H.city_garrison_seen(lk.wx, lk.wy, 0)
			STACK.looks = STACK.looks or {}
			STACK.looks[string.format("%d,%d", lk.wx, lk.wy)] = { garrison = g, names = names, turn = lk.turn }
			H.log("CITY LOOK turn %d at (%d,%d): %d units {%s}; screen=%s fields{%s}", lk.turn, lk.wx, lk.wy, g, names, tostring(sname), table.concat(parts, " "))
			lk.read = true
			H.key("esc"); action = "key esc (close the Enemy City window)"
		elseif tick - lk.since > 40 or (lk.read and tick - lk.since > 8) then
			STACK.look_pending = nil
		else
			action = "wait (Enemy City window)"
		end
	end
	if not action and sname == "EnemyCity" and not STACK.look_pending and tick - (STACK.enemy_city_esc or -100) >= 5 then   -- /* CLAUDE 2026-12-10 */ round 9 U4 seed 902: the window opened without a look (a route click on an enemy city) and the autopilot stalled 600 ticks
		STACK.enemy_city_esc = tick
		H.key("esc"); action = "key esc (Enemy City window, no look pending)"
		style_log[#style_log + 1] = "esc EnemyCity"
	end
	if not action and STACK.key_tick and tick - STACK.key_tick < 6 then
		action = "wait (move key settling)"                                  -- exp17 trace, seed 781 turn 265   /* CLAUDE */
	end
	if action then
		-- (already acted above)
	elseif menu and STYLE == "basic" and done then
		-- basic style: settlers walk and found; everything else is Done (garrison)
		if settler_task and settler_task.recover then settler_task = nil end   -- stack re-presented   /* CLAUDE */
		local sel, utype, moves, owner = H.active_unit()
		local stack = (sel and owner == 0) and H.active_stack(sel) or {}
		local settler, settler_pos, others = nil, nil, 0
		for k, u in ipairs(stack) do
			if SETTLER_TYPES[u.type] and not settler then settler, settler_pos = u, k else others = others + 1 end
		end
		if not settler and not STACK.reinf and MAP.reinforce > 0 and STACK.reinf_turn ~= last_turn and #stack >= 2 and not settler_task then
			-- Reinforcement is decided here, on the presented stack at the start of the turn, while its units are
			-- still active: after the Done sweep the game marks them done and the unit-slot clicks cannot switch
			-- one back on (OG_TRACE: us{18:0 62:0 ...} and twenty "settler on" clicks with no effect).   /* CLAUDE */
			local lead, sx, sy, tx, ty, tp, cg, bg, cx, cy = H.reinforcement_needed(MAP.reinforce)
			if not lead then STACK.reinf_turn = last_turn
			else
				local present = false
				for _, u in ipairs(stack) do if u.idx == lead then present = true end end
				if present then
					STACK.reinf_turn = last_turn
					-- tracked by tile, not by unit index: the game compacts its unit table when any unit is removed
					-- (OG_TRACE: lead 19 + 63 at turn 96 were 18 + 62 at turn 97). px,py = expected tile after the last
					-- step, ox,oy = the tile before it.   /* CLAUDE */
					STACK.reinf = { lead = lead, tx = tx, ty = ty, wp = tp, turn = last_turn or 0, party = MAP.reinforce, px = cx, py = cy, ox = cx, oy = cy }
					settler_task = { stage = "activate", settler = lead, since = tick, first_done = false, reinf = true, party = MAP.reinforce }
					H.log("REINFORCE: capital garrison %d -> colony at (%d,%d) garrison %d; lead unit %d, party %d (turn %d)", cg, tx, ty, bg, lead, MAP.reinforce, last_turn or 0)
				end
			end
		end
		if not settler and not STACK.reinf and MAP.scout > 0 and STACK.scout_turn ~= last_turn and #stack >= 2 and not settler_task then
			local lead, sx, sy, tx, ty, tp, kind, cx, cy, cg = H.scout_target()
			if not lead then STACK.scout_turn = last_turn
			else
				local present = false
				for _, u in ipairs(stack) do if u.idx == lead then present = true end end
				if present then
					STACK.scout_turn = last_turn
					STACK.reinf = { lead = lead, tx = tx, ty = ty, wp = tp, turn = last_turn or 0, party = 1, px = cx, py = cy, ox = cx, oy = cy, scout = true, kind = kind, hx = cx, hy = cy }
					settler_task = { stage = "activate", settler = lead, since = tick, first_done = false, reinf = true, party = 1 }
					H.log("SCOUT: unit %d leaves the capital (garrison %d) for the %s at (%d,%d), turn %d", lead, cg, kind, tx, ty, last_turn or 0)
				end
			end
		end
		if not settler and not STACK.reinf and (STACK.explore.until_turn > 0 or STACK.explore.spirits > 0) and STACK.explore_turn ~= last_turn and #stack >= 1 and not settler_task then
			-- /* CLAUDE 2026-12-10 */ an explorer leaves the city: a Magic Spirit, or one unit until OG_STYLE_EXPLORE   /* CLAUDE */
			local lead, kind, cx, cy, cg = H.explore_lead(stack)
			if not lead then STACK.explore_turn = last_turn
			else
				STACK.explore_turn = last_turn
				STACK.reinf = { lead = lead, tx = cx, ty = cy, wp = stack[1].wp, turn = last_turn or 0, party = 1, px = cx, py = cy, ox = cx, oy = cy, explore = true, kind = kind, hx = cx, hy = cy }
				if kind == "unit" then STACK.explore.sent = STACK.explore.sent + 1 end
				if #stack >= 2 then settler_task = { stage = "activate", settler = lead, since = tick, first_done = false, reinf = true, party = 1 } end
				H.log("EXPLORE: %s %d leaves the city at (%d,%d) (stack of %d) on turn %d", kind, lead, cx, cy, cg, last_turn or 0)
			end
		end
		if not settler and not STACK.reinf and MAP.clear > 0 and STACK.clear_turn ~= last_turn and #stack >= 3 and not settler_task then
			local lead, sx, sy, tx, ty, tp, kind, cx, cy, cg, party = H.clear_target()
			if not lead then STACK.clear_turn = last_turn
			else
				local present = false
				for _, u in ipairs(stack) do if u.idx == lead then present = true end end
				if present then
					STACK.clear_turn = last_turn
					STACK.reinf = { lead = lead, tx = tx, ty = ty, wp = tp, turn = last_turn or 0, party = party, px = cx, py = cy, ox = cx, oy = cy, attack = true, kind = kind, hx = cx, hy = cy }
					settler_task = { stage = "activate", settler = lead, since = tick, first_done = false, reinf = true, party = party }
					STACK.fights = STACK.fights or {}
					local fk = string.format("%d,%d", tx, ty)
					local fm = STACK.fights[fk] or { attempts = 0, lost = false, max_enemy = nil, last_party = 0 }
					fm.attempts, fm.last_party = fm.attempts + 1, party; STACK.fights[fk] = fm
					H.log("CLEAR: party of %d leaves the capital (garrison %d) for the %s at (%d,%d), turn %d, attempt %d; report: %s", party, cg, kind, tx, ty, last_turn or 0, fm.attempts,
						tostring(STACK.reports and STACK.reports[fk] or "-"))
				end
			end
		end
		if not settler and STACK.reinf then                                   -- a reinforcement party is driven like a settler party   /* CLAUDE */
			if STACK.reinf.attack and STACK.reinf.entered and (last_turn or 0) - STACK.reinf.entered >= 2 and not STACK.reinf.cleared then
				-- entered two turns ago and no party stands on the target: the fight was lost. Remember it with the
				-- enemy count the battle showed (the player watched it).   /* CLAUDE */
				local r = STACK.reinf
				local fm = STACK.fights and STACK.fights[string.format("%d,%d", r.tx, r.ty)]
				if fm then fm.lost = true; fm.max_enemy = math.max(fm.max_enemy or 0, STACK.last_enemy_count or 0) end
				H.log("CLEAR lost: the party sent on turn %d to (%d,%d) did not come out; enemy stack seen %s", r.turn, r.tx, r.ty, tostring(STACK.last_enemy_count))
				STACK.reinf = nil
			elseif (last_turn or 0) - STACK.reinf.turn > 40 then H.log("REINFORCE expired: unit %d never reached (%d,%d)", STACK.reinf.lead, STACK.reinf.tx, STACK.reinf.ty); STACK.reinf = nil
			else
				local r, u1 = STACK.reinf, stack[1]
				local at_expected = u1 and u1.wp == r.wp and u1.wx == r.px and u1.wy == r.py
				local at_previous = u1 and u1.wp == r.wp and u1.wx == r.ox and u1.wy == r.oy
				if r.explore then                                                       -- /* CLAUDE 2026-12-10 */ an explorer still in its city
					if settler_task and settler_task.reinf then                             -- being selected: the lead by index, same turn
						for k, u in ipairs(stack) do if u.idx == settler_task.settler then settler, settler_pos, others = u, k, #stack - 1; u.reinf = true end end
					elseif (at_expected or at_previous) and #stack == 1 and (not H.city_index_at(u1.wx, u1.wy, u1.wp) or u1.idx == r.lead or (r.kind == "Magic Spirit" and u1.type == H.MAGIC_SPIRIT)) then
						-- smoke test 2026-12-10: the garrison unit presented alone at the origin square was taken for the explorer and walked out too   /* CLAUDE */
						if not H.city_index_at(u1.wx, u1.wy, u1.wp) then                    -- out alone: a field explorer from now on; the slot is free
							STACK.explore.field[#STACK.explore.field + 1] = { px = u1.wx, py = u1.wy, ox = r.ox, oy = r.oy, wp = u1.wp, hx = r.hx, hy = r.hy,
								spirit = (r.kind == "Magic Spirit"), since = r.turn, idle = 0, seen = last_turn or 0 }
							H.log("EXPLORE: %s in the field at (%d,%d), turn %d (%d explorers out)", r.kind, u1.wx, u1.wy, last_turn or 0, #STACK.explore.field)
							STACK.reinf = nil
						else settler, settler_pos, others = u1, 1, 0; u1.reinf = true end    -- alone in the city: the first step out
					elseif (last_turn or 0) - r.turn > 3 then
						H.log("EXPLORE: %s %d never left (%d,%d); slot freed", r.kind, r.lead, r.hx, r.hy); STACK.reinf = nil
					end
				elseif at_expected and r.px == r.tx and r.py == r.ty then
					if r.attack and not r.cleared and (u1.wx ~= r.hx or u1.wy ~= r.hy) then
						H.log("CLEAR won: %d units stand on the %s at (%d,%d) on turn %d", #stack, tostring(r.kind), u1.wx, u1.wy, last_turn or 0)
						local fm = STACK.fights and STACK.fights[string.format("%d,%d", r.tx, r.ty)]; if fm then fm.lost = false end
						if r.kind == "Neutral City" then STACK.reinf = nil                  -- the party is the new garrison (raze/hold answered at the prompt)   /* CLAUDE */
						else r.cleared = true; r.tx, r.ty = r.hx, r.hy end                 -- walk home   /* CLAUDE */
					else
						H.log("%s: %d units at (%d,%d) on turn %d", (r.scout and "SCOUT home") or (r.attack and "CLEAR party home") or "REINFORCE arrived", #stack, u1.wx, u1.wy, last_turn or 0); STACK.reinf = nil
					end
				elseif settler_task and settler_task.reinf then                       -- still being selected at the capital: the lead by index, same turn   /* CLAUDE */
					for k, u in ipairs(stack) do if u.idx == settler_task.settler then settler, settler_pos, others = u, k, #stack - 1; u.reinf = true end end
				elseif (at_expected or at_previous) and #stack <= r.party and not H.city_index_at(u1.wx, u1.wy, u1.wp) then
					settler, settler_pos, others = u1, 1, #stack - 1; u1.reinf = true  -- the party in the field, by tile   /* CLAUDE */
				end
			end
		end
		if settler then
			local tk = string.format("%d:%d", last_turn or 0, sel)
			settle_moves[tk] = settle_moves[tk] or 0
			local ep = H.episode_for(settler)
			ep.seen = last_turn or 0
			-- one move order per turn: a direction key (Boss: ST_KEY_UP/DOWN/LEFT/RIGHT
			-- moves the ACTIVE units one tile; the left-click-on-target order did not
			-- move the settler in og_style19)   /* CLAUDE */
			local function order_move()
				settle_moves[tk] = 1
				local wx, wy = settler.wx, settler.wy
				local pos = H.pos_key(wx, wy)
				if STACK.reinf and settler.reinf then                              -- reinforcement: walk to the colony, no site search, no Build   /* CLAUDE */
					local tx, ty = STACK.reinf.tx, STACK.reinf.ty
					local step
					if STACK.reinf.explore then                                        -- /* CLAUDE 2026-12-10 */ explorer: toward the nearest unexplored squares
						step, tx, ty = H.explore_step(wx, wy, settler.wp, STACK.reinf.kind == "Magic Spirit")
						if tx then STACK.reinf.tx, STACK.reinf.ty = tx, ty else tx, ty = wx, wy end
					else step = H.path_step(wx, wy, settler.wp, tx, ty) end
					if not step then                                                  -- blocked this turn (an enemy or hazard on the way): wait, the 40-turn expiry is the limit   /* CLAUDE */
						style_log[#style_log + 1] = string.format("REINFORCE unit %d at (%d,%d): no step toward (%d,%d) this turn", settler.idx, wx, wy, tx, ty)
						H.key("d", done_btn); return "key d (reinforcement: no step this turn)"
					end
					local d = DIR_VEC[step]
					local nx, ny = (wx + d[1]) % MAP.world_w, wy + d[2]
					if H.enemy_at(nx, ny, settler.wp) and not (STACK.reinf.attack and nx == tx and ny == ty) then H.key("d", done_btn); return "key d (reinforcement: enemy on the next tile, wait)" end
					H.key(step); STACK.key_tick = tick
					STACK.reinf.ox, STACK.reinf.oy, STACK.reinf.px, STACK.reinf.py = wx, wy, nx, ny   -- where the party should stand next   /* CLAUDE */
					style_log[#style_log + 1] = string.format("REINFORCE unit %d at (%d,%d) key %s toward (%d,%d)", settler.idx, wx, wy, step, tx, ty)
					return string.format("key %s (reinforcement toward (%d,%d))", step, tx, ty)
				end
				-- Boss: walk to the nearest square that passes Map_Square_Survey; the
				-- compass episode is only the fallback when none is within reach.   /* CLAUDE */
				ep.bad = ep.bad or {}
				local tx, ty = H.nearest_site(wx, wy, settler.wp, ep.bad)
				if tx == wx and ty == wy then                             -- valid square, no Build field (unexplained)
					style_log[#style_log + 1] = H.survey_report(settler, build_btn)
					if not ep.bad_wait then
						ep.bad_wait = true
						H.key("d", done_btn)
						return "key d (valid site without Build field: wait a turn)"
					end
					ep.bad[pos], ep.bad_wait = true, nil                    -- give it up, walk on
					tx, ty = H.nearest_site(wx, wy, settler.wp, ep.bad)
				end
				if tx then
					if ep.prev == pos then ep.stuck = ep.stuck + 1 else ep.stuck = 0 end
					local step = H.path_step(wx, wy, settler.wp, tx, ty)
					if step and ep.stuck < 3 then
						ep.dir = step
					else                                                  -- no land path, or blocked 3 turns: give the site up
						ep.bad[H.pos_key(tx, ty)] = true; ep.stuck = 0
						style_log[#style_log + 1] = string.format("site (%d,%d) given up (%s)", tx, ty, step and "blocked" or "no path")
						tx, ty = H.nearest_site(wx, wy, settler.wp, ep.bad)
						step = tx and H.path_step(wx, wy, settler.wp, tx, ty)
						if step then ep.dir = step else H.turn_episode(ep, wx, wy); tx, ty = H.episode_target(ep) end
					end
				else
					tx, ty = H.episode_target(ep)
					if ep.prev == pos then
						ep.stuck = ep.stuck + 1
						if ep.stuck >= 2 then H.turn_episode(ep, wx, wy); tx, ty = H.episode_target(ep) end
					else
						ep.stuck = 0
					end
				end
				if tx and MAP.survey.on and (ep.site_x ~= tx or ep.site_y ~= ty) then   -- /* CLAUDE 2026-12-10 */ each new target with its survey
					ep.site_x, ep.site_y = tx, ty
					H.log("SITE turn %d settler %d at (%d,%d) -> %s", last_turn or 0, settler.idx, wx, wy, H.survey_text(tx, ty, settler.wp))
				end
				local d = DIR_VEC[ep.dir]
				local nx, ny = (wx + d[1]) % MAP.world_w, wy + d[2]
				local hazard = H.enemy_at(nx, ny, settler.wp) and "enemy" or H.encounter_at(nx, ny, settler.wp)
				if hazard then                                            -- do not walk into a monster/enemy stack or an encounter
					H.turn_episode(ep, wx, wy); tx, ty = H.episode_target(ep)
					d = DIR_VEC[ep.dir]; nx, ny = (wx + d[1]) % MAP.world_w, wy + d[2]
					style_log[#style_log + 1] = string.format("%s on next tile: settler %d turning %s", hazard, settler.idx, ep.dir)
				end
				-- Guard (exp15, p0_cap_garrison): the arrow key moves whatever stack is presented. When that stack
				-- is not on the settler's square, or more than 1 + escort of its units are active, the capital's
				-- garrison marches instead (7-8 -> 0 on settler-move turns in 5 of 16 games). Done, re-select.   /* CLAUDE */
				do
					local us = H.read_unit_stack()
					local n_active = 0
					for _, e in ipairs(us) do if e.active == 1 then n_active = n_active + 1 end end
					local lead = us[1] and us[1].idx
					local at_settler = false
					if lead and lead >= 0 and lead < 2000 then
						local lseg, loff = H.read_far(dg, OFF.units_ptr)
						local lb = loff + lead * OFF.unit_size
						at_settler = dosbox.readb(lseg, lb) == wx and dosbox.readb(lseg, lb + 1) == wy and dosbox.readb(lseg, lb + 2) == settler.wp
					end
					local allowed = 1 + ((settler_task and settler_task.escorts) or STYLE_ESCORT)   -- the escort count chosen at selection (threat rule: up to escort_max)   /* CLAUDE */
					local on_city = H.nearest_city_dist(wx, wy, settler.wp) == 0        -- only on a city tile can the garrison be mistaken for the party   /* CLAUDE */
					if not at_settler or (on_city and n_active > allowed) then
						settler_task = nil
						style_log[#style_log + 1] = string.format("settler %d move BLOCKED: presented stack %s, %d active (allowed %d)",
							settler.idx, at_settler and "on its square" or "elsewhere", n_active, allowed)
						H.key("d", done_btn)
						return "key d (settler move blocked: wrong stack presented)"
					end
				end
				H.key(ep.dir)
				STACK.key_tick = tick                                     -- let the move key settle before any other input (trace: a Done 2 ticks later moved the merged garrison instead)   /* CLAUDE */
				ep.prev, ep.pos = pos, H.pos_key(nx, ny)
				style_log[#style_log + 1] = string.format("settler %d at (%d,%d) key %s toward (%d,%d) build=%s city_dist=%d site=%s",
					settler.idx, wx, wy, ep.dir, tx, ty, build_btn and "yes" or "no", H.nearest_city_dist(wx, wy, settler.wp), tostring(H.site_reject(wx, wy, settler.wp)))
				return string.format("key %s (settler move toward world (%d,%d))", ep.dir, tx, ty)
			end
			if build_btn and not settler_task then
				H.key("b", build_btn); action = "click Build (found city)"
				style_log[#style_log + 1] = string.format("found city with settler %d at (%d,%d), escort %d", settler.idx, settler.wx, settler.wy, others)
				H.log("FOUND turn %d %s", last_turn or 0, H.survey_text(settler.wx, settler.wy, settler.wp))   -- /* CLAUDE 2026-12-10 */
				H.drop_episode(ep); settle_moves[tk] = 1                   -- episode over   /* CLAUDE */
			elseif others > 0 and not settler_task and H.wave_hold(settler) then
				H.key("d", done_btn); action = "key d (settler held for the wave)"   -- exp36   /* CLAUDE */
			elseif others > 0 and not settler_task and settle_moves[tk] == 0 and settler_fails >= 2 then
				H.key("d", done_btn); action = "key d (settler task failed twice this turn)"   -- CLAUDE
			elseif others > 0 and not settler_task and settle_moves[tk] == 0 and city_task then
				action = "wait (production task in progress before the settler selection)"   -- CLAUDE
			elseif others > 0 and not settler_task and settle_moves[tk] == 0 then
				-- The settler shares the city tile. Select the city's stack through the
				-- City screen (right-click the city, leave via a garrison icon: OK/Esc
				-- would drop the stack), then switch on only the settler.
				local seg, off = H.read_far(dg, OFF.units_ptr)
				local b = off + settler.idx * OFF.unit_size
				local sx, sy = H.tile_screen(dosbox.readb(seg, b), dosbox.readb(seg, b + 1))
				if not H.city_index_at(settler.wx, settler.wy, settler.wp) then
					-- Field stack = settler + escort travelling together: move the whole
					-- presented stack (Boss: Build consumes the settler, the escort stays).   /* CLAUDE */
					style_log[#style_log + 1] = string.format("settler %d with escort %d at (%d,%d)", settler.idx, others, settler.wx, settler.wy)
					action = order_move()
				elseif sx then
					if STACK.recent_done() then
						action = "wait (Done just sent; settler select next tick)"   -- exp17: the right-click became a move order for the garrison to the settler's tile   /* CLAUDE */
					else
						settler_task = { stage = "city", settler = settler.idx, since = tick, first_done = false }
						H.rclick(H.point_rect(sx, sy)); action = "rclick city tile (select the stack for the settler)"
					end
					style_log[#style_log + 1] = string.format("settler %d in a stack of %d: selecting via City screen", settler.idx, #stack)
				else
					H.key("d", done_btn); action = "key d (settler's city off view)"
				end
			elseif others > 0 and settler_task and settler_task.stage == "activate" then
				-- Update_Stack_Active: the first click after the selection switches every
				-- unit off and the clicked one on (when >1 active); later clicks toggle.
				local us = H.read_unit_stack()
				local S, A = nil, {}
				for i, e in ipairs(us) do
					if e.idx == settler.idx then S = i - 1 end
					if e.active == 1 then A[#A + 1] = i - 1 end
				end
				if tick - settler_task.since > 40 or not S then
					-- Boss's report format: _unit_stack_count and the city tile's unit list
					local names = {}
					for _, u in ipairs(stack) do names[#names + 1] = string.format("u%d/t%d", u.idx, u.type) end
					style_log[#style_log + 1] = string.format("settler selection FAILED: S=%s _unit_stack_count=%d stack=[%s] tile units=[%s] fields=%d",
						tostring(S), dosbox.readw(dg, STACK.count), table.concat(A, ","), table.concat(names, " "), #list)
					settler_task = nil; settler_fails = settler_fails + 1
					H.key("d", done_btn); action = "key d (settler selection failed)"
				else
					-- wanted active set: the settler plus up to STYLE_ESCORT non-settler units,
					-- leaving at least one unit in the city (Boss: escort the settler)   /* CLAUDE */
					local useg, uoff = H.read_far(dg, OFF.units_ptr)
					local want, n_escort = { [S] = true }, 0
					local want_escort = STYLE_ESCORT
					if MAP.site.escort_rule == "threat" then                     -- Boss: escort strength from the threats around the capital and the turn   /* CLAUDE */
						local dn, dw, dl = H.threat_dist(settler.wx, settler.wy, settler.wp)
						want_escort = STYLE_ESCORT + (dl <= 5 and 1 or 0) + (dw <= 8 and 1 or 0) + (dn <= 6 and 1 or 0) + math.floor((last_turn or 0) / 150)
						want_escort = math.min(want_escort, MAP.site.escort_max)
						style_log[#style_log + 1] = string.format("escort rule: neutral d%d wizard d%d lair d%d turn %d -> %d", dn, dw, dl, last_turn or 0, want_escort)
					end
					if settler_task and settler_task.reinf then want_escort = settler_task.party - 1 end   -- reinforcement party size, after the threat rule   /* CLAUDE */
					local max_escort = math.max(0, math.min(want_escort, others - STYLE_HOME_MIN))   -- keep STYLE_HOME_MIN at home   /* CLAUDE */
					local cands, picked = {}, {}
					for i, e in ipairs(us) do
						local k = i - 1
						local ub = uoff + e.idx * OFF.unit_size
						local t = dosbox.readb(useg, ub + 0x05)
						if k ~= S and not SETTLER_TYPES[t] then
							cands[#cands + 1] = { k = k, t = t, tier = UNIT_TIER[t] or 0, level = dosbox.readb(useg, ub + OFF.u_level) }
						end
					end
					if STYLE_ESCORT_PICK == "strong" or MAP.site.escort_rule == "threat" or (settler_task and settler_task.reinf) then
						-- Boss (2026-12-03): escort with the strongest unit, not the first spearman (exp6: field battles 48% won)   /* CLAUDE */
						table.sort(cands, function(a, b)
							if a.tier ~= b.tier then return a.tier > b.tier end
							if a.level ~= b.level then return a.level > b.level end
							return a.k < b.k
						end)
					end
					for _, c in ipairs(cands) do
						if n_escort < max_escort then want[c.k] = true; n_escort = n_escort + 1; picked[#picked + 1] = (UNIT_NAME[c.t] or tostring(c.t)) .. "L" .. c.level end
					end
					local is_active, same = {}, true
					for _, a in ipairs(A) do is_active[a] = true; if not want[a] then same = false end end
					for k in pairs(want) do if not is_active[k] then same = false end end
					if same then
						settler_task = { stage = "move", settler = settler.idx, since = tick, escorts = n_escort }   -- the move guard allows 1 + escorts active   /* CLAUDE */
						style_log[#style_log + 1] = string.format("settler %d leaves with %d escort(s) {%s}", settler.idx, n_escort, table.concat(picked, " "))
						action = order_move()
					elseif #A >= 2 and not settler_task.first_done then
						settler_task.first_done = true                       -- first click: all off, the settler on
						H.click(H.point_rect(H.slot_click_point(S))); action = string.format("click unit slot %d (settler alone first)", S)
					elseif not is_active[S] then
						settler_task.first_done = true
						H.click(H.point_rect(H.slot_click_point(S))); action = string.format("click unit slot %d (settler on)", S)
					else
						local clicked = false
						for k in pairs(want) do
							if not is_active[k] then H.click(H.point_rect(H.slot_click_point(k))); action = string.format("click unit slot %d (escort on)", k); clicked = true; break end
						end
						if not clicked then
							for _, a in ipairs(A) do
								if not want[a] then H.click(H.point_rect(H.slot_click_point(a))); action = string.format("click unit slot %d (extra off)", a); break end
							end
						end
					end
				end
			elseif settler_task then
				action = "wait (settler task in progress: " .. settler_task.stage .. ")"
				local limit = (settler_task.stage == "move") and 15 or 60   -- move: let the walk animation finish
				if tick - settler_task.since > limit then
					if settler_task.stage ~= "move" then settler_fails = settler_fails + 1 end   -- the City screen never came
					settler_task = nil
				end
			elseif build_btn then
				H.key("b", build_btn); action = "key b (found city)"
				style_log[#style_log + 1] = string.format("found city with settler %d at (%d,%d)", settler.idx, settler.wx, settler.wy)
				H.log("FOUND turn %d %s", last_turn or 0, H.survey_text(settler.wx, settler.wy, settler.wp))   -- /* CLAUDE 2026-12-10 */
				H.drop_episode(ep)                                     -- episode over
			elseif H.wave_hold(settler) then
				H.key("d", done_btn); action = "key d (settler held for the wave)"   -- exp36   /* CLAUDE */
			elseif settler.moves > 0 and settle_moves[tk] == 0 then
				action = order_move()                                -- settler alone on its tile
			else
				H.key("d", done_btn); action = "key d (settler done)"
			end
		else
			local patrolled = false
			local ex = (#stack == 1) and H.field_explorer(stack[1]) or nil   -- /* CLAUDE 2026-12-10 */ a field explorer: one step a turn
			if ex then
				local X, u1 = STACK.explore, stack[1]
				local tk = string.format("%d:%d", last_turn or 0, sel or -1)
				if u1.moves > 0 and not X.moved[tk] then
					X.moved[tk] = true
					local home = (not ex.spirit and (last_turn or 0) > X.until_turn) or ex.idle >= 3
					local step, tx, ty
					if home then tx, ty = ex.hx, ex.hy; step = H.path_step(u1.wx, u1.wy, u1.wp, tx, ty)
					else step, tx, ty = H.explore_step(u1.wx, u1.wy, u1.wp, ex.spirit) end
					if step then
						local d = DIR_VEC[step]
						local nx, ny = (u1.wx + d[1]) % MAP.world_w, u1.wy + d[2]
						if H.enemy_at(nx, ny, u1.wp) then H.key("d", done_btn); action = "key d (explorer: enemy on the next square)"
						else
							H.key(step); STACK.key_tick = tick
							ex.ox, ex.oy, ex.px, ex.py, ex.idle = u1.wx, u1.wy, nx, ny, 0
							action = string.format("key %s (explorer %s toward (%d,%d))", step, home and "home" or "out", tx, ty)
						end
					else
						ex.idle = ex.idle + 1
						H.key("d", done_btn); action = string.format("key d (explorer: nothing in reach, idle %d)", ex.idle)
					end
				else
					H.key("d", done_btn); action = "key d (explorer done)"
				end
				patrolled = true
			end
			if BOSS.patrol and patrol_btn and sel and not patrolled then   -- exp36: a stack standing in an own city patrols, so it stops asking each turn (Boss)   /* CLAUDE */
				local useg, uoff = H.read_far(dg, OFF.units_ptr)
				local ub = uoff + sel * OFF.unit_size
				if H.city_index_at(dosbox.readb(useg, ub), dosbox.readb(useg, ub + 1), dosbox.readb(useg, ub + 2)) then
					H.click(patrol_btn); action = "click Patrol (garrison)"; patrolled = true
					style_log[#style_log + 1] = string.format("p(sel %d t%d x%d m%d)", sel or -1, utype or -1, #stack, moves or -1)
				end
			end
			if not patrolled then
			H.key("d", done_btn); action = "key d (Done)"
			style_log[#style_log + 1] = string.format("d(sel %d t%d x%d m%d)", sel or -1, utype or -1, #stack, moves or -1)   -- which stacks get Done
			end
		end
	elseif menu then
		if done then H.key("d", done_btn); action = "key d (Done)"
		elseif settler_task and aum == 0 and dosbox.readw(dg, OFF.stack_count) == 0 and tick - settler_task.since > 60 then
			-- exp3 shrine seed 800, turn 74: the stack was dropped while a settler task waited for its
			-- City screen; the live task gated both the W rule and the recovery for 600 ticks. Expire it.   /* CLAUDE */
			H.log("settler task %s expired with no presented stack after %d ticks; recovering", settler_task.stage, tick - settler_task.since)
			settler_fails = settler_fails + 1; settler_task = nil
			action = "expire settler task (dropped stack)"
		elseif aum == 0 and dosbox.readw(dg, OFF.stack_count) == 0 and wait_btn and not settler_task then
			-- Boss: no selected stack, all_units_moved 0: the Main Screen registers only Wait;
			-- 'W' changes nothing and runs WIZ_NextIdleStack (next stack, or Next Turn appears).   /* CLAUDE */
			H.key("w", wait_btn); action = "click Wait (no selected stack: present the next idle stack)"
			style_log[#style_log + 1] = "W after a dropped stack"
		elseif stuck and aum == 0 and dosbox.readw(dg, OFF.stack_count) == 0 and not settler_task then action = recover_dropped_stack()   -- CLAUDE
		else action = next_turn("menu, no Done") end
	elseif prod_items then
		-- basic style: production by priority; the row index is the item index.
		-- Click the row once, then OK on the next tick (the row click changes the
		-- field set, so the generic parity trick would click the row again).
		if prod_row_clicked then
			prod_row_clicked = false
			H.click(ok_btn); action = "click OK (production)"
			if city_task then city_task.stage = "ok"; city_task.since = tick; last_managed[city_task.city] = last_turn or 0 end
		else
			local pick = H.choose_production(prod_items)
			if not (pick and regions[pick]) then pick = 1 end
			prod_row_clicked = true
			H.click(regions[pick]); action = string.format("click production row %d (item %d)", pick, prod_items[pick])
			style_log[#style_log + 1] = "build item " .. prod_items[pick]
		end
	elseif nvis <= 2 and sid == OVERLAND_ID then
		-- overland with no unit active registers only 1-2 fields but takes the hotkey
		if stuck and sig_streak % 4 == 3 then H.key("enter"); action = "key enter (overland idle)"
		elseif stuck and sig_streak % 4 == 1 and nvis == 0 and sig_streak >= 20 then
			-- /* CLAUDE 2026-12-10 */ round 10 FW seed 903 turn 162: an AI wizard's diplomacy greeting ("Welcome to my lands...")
			-- is drawn over the map with no field registered and ignores Enter; 601 ticks later the stall watchdog ended the
			-- game. A press+release on the side panel (the full-screen point, never the map) is the click that ends it.
			H.click({ x1 = 0, y1 = 0, x2 = 319, y2 = 199 }); action = "click side panel (no field registered: diplomacy greeting?)"
			style_log[#style_log + 1] = "click no-field screen"
		else action = next_turn("fallback") end
	elseif nvis == 1 and full_hk27 then
		H.click(full_hk27); action = "click full-screen message field (hk 27)"   -- a message with one field; the click ends it   /* CLAUDE */
	elseif nfields == 1 then                                  -- Wait_For_Input: only the unused slot 0 is counted
		-- Boss: Wait_For_Input (MoX/src/Input.c ~1874-1968) sets fields_count = 1 and ends on
		-- ANY mouse press followed by a release, anywhere. Not a field selection.   /* CLAUDE */
		H.click({ x1 = 279, y1 = 64, x2 = 281, y2 = 66 }); action = "press+release anywhere (Wait_For_Input)"   -- side panel, not the map (see the idle-overland rule)   /* CLAUDE */
	elseif has_r_btn and no_btn and not has_yes then
		-- Raze_City_Prompt (ReMoM Combat.c:18645): "Do you wish to completely destroy this city?"
		-- buttons 'R' raze (left) and 'N' keep (right); Esc/undefined = raze, and Esc taps did
		-- not end it anyway (exp2 garrison-3 seed 791 stalled 600 ticks on it). Keep the city.   /* CLAUDE */
		if not raze_prompt_seen then
			raze_prompt_seen = true
			captures = captures + 1
			H.log("CAPTURE: raze prompt at turn %d (cities=%d); %s", last_turn or -1, human_cities, MAP.raze == "raze" and "R = raze (OG_STYLE_RAZE)" or "clicking No = keep the city")
		end
		if MAP.raze == "raze" then H.key("r", r_btn); action = "click R (raze the captured city: OG_STYLE_RAZE)"   -- the turtle razes, expansion holds; Boss: clicks over keys   /* CLAUDE */
		else H.click(no_btn); action = "click No (Raze_City_Prompt: keep the captured city)" end
	elseif has_r_btn and full_hk27 then
		raze_prompt_seen = false
		H.click(full_hk27); action = "click Combat_Results_Scroll (full-screen field)"   -- Boss: click anywhere or Esc; 'R' = raze; clicks over keys   /* CLAUDE */
	elseif reject_btn then
		action = answer_offer()   -- CLAUDE
	elseif sname == "NpcDiplomacy" or sname == "Diplomacy" then
		local flag, order = H.s16(dosbox.readw(dg, OFF.dipl_flag)), H.s16(dosbox.readw(dg, OFF.dipl_order))
		if not dipl_orders_logged[order] then                    -- catalogue each diplomacy screen once (Boss: basic appeases; clicks need the fields)   /* CLAUDE */
			dipl_orders_logged[order] = true
			local parts = {}
			for _, f in ipairs(list) do parts[#parts + 1] = string.format("(%d,%d)-(%d,%d)t%dhk%d", f.x1, f.y1, f.x2, f.y2, f.t, f.hk) end
			H.log("DIPLOMACY screen order=%d flag=%d screen=%s fields{%s}", order, flag, tostring(sname), table.concat(parts, " "))
			if dosbox.screenshot then dosbox.screenshot() end
		end
		if not dipl_seen then
			dipl_seen = true
			local parts = {}
			for _, f in ipairs(list) do if f.vis then parts[#parts + 1] = string.format("(%d,%d)-(%d,%d)t%dhk%d", f.x1, f.y1, f.x2, f.y2, f.t, f.hk) end end
			local kind = (flag == 0) and "greeting" or (flag == 2) and "PROPOSAL auto-accepted (stub)" or (flag == 6) and "statement" or ("flag " .. flag)
			style_log[#style_log + 1] = string.format("DIPLOMACY %s: turn %d flag=%d order=%d fields{%s}", kind, last_turn or 0, flag, order, table.concat(parts, " "))
		end
		local full = nil
		for _, f in ipairs(list) do if f.vis and f.t == 7 and f.x1 == 0 and f.y1 == 0 and f.x2 >= 319 then full = f end end
		if full and (sig_streak % 3) ~= 2 then
			H.rclick(full); action = string.format("rclick diplomacy screen (flag=%d order=%d)", flag, order)   -- never a left click   /* CLAUDE */
		else
			H.key("esc"); action = string.format("key esc (diplomacy flag=%d order=%d)", flag, order)
		end
	elseif text_input then
		H.key("enter"); action = "key enter (accept text input)"                 -- Enter key, never a click on the field   /* CLAUDE */
	elseif #vault_slots == 4 and not ok_btn then
		-- Item_Screen with an item on the cursor (ReMoM ItemScrn.c:1150: OK and Alchemy are not
		-- registered while m_cursor_item_idx is set; a lair's item pool puts each item on the cursor).
		-- Esc and the portrait do nothing (exp4/exp5 stalls). Drop it: the vault slots in turn, then
		-- the anvil (26,157)-(65,191), which destroys it.   /* CLAUDE */
		items_drop_tries = items_drop_tries + 1
		if items_drop_tries == 1 then
			H.log("ITEMS screen at turn %d: item on the cursor, dropping it into the vault", last_turn or -1)
			if dosbox.screenshot then dosbox.screenshot() end
		end
		if items_drop_tries <= 8 or not anvil_field then
			H.click(vault_slots[((items_drop_tries - 1) % 4) + 1]); action = "click vault slot (item on cursor)"
		else
			H.click(anvil_field); action = "click anvil (destroy the cursor item)"
		end
	elseif #vault_slots == 4 and ok_btn then
		items_drop_tries = 0
		H.click(ok_btn); action = "click OK (Items screen)"
	elseif stuck and nvis > 0 then
		-- Explorer: the first-choice action did not change the state; try the
		-- visible fields in turn (OK, regions, other buttons, anything, Cancel
		-- last), with an Escape every 4th attempt. Each attempt is logged under
		-- the signature.
		local order = {}
		if ok_btn then order[#order + 1] = ok_btn end
		for _, f in ipairs(regions) do order[#order + 1] = f end
		for _, f in ipairs(buttons) do if f ~= ok_btn and f ~= cancel_btn then order[#order + 1] = f end end
		for _, f in ipairs(list) do if f.vis and f.t ~= 0 and f.t ~= 7 and f.t ~= 4 then order[#order + 1] = f end end
		if cancel_btn then order[#order + 1] = cancel_btn end
		explore_idx = explore_idx + 1
		if STYLE == "basic" then
			-- Boss: only catalogued inputs. Click the screen's own fields in order, but
			-- never the menu bar (og_style23/26 quit the game through it), never Enter
			-- and never blind clicks; log the field list once (og_style27: NpcDiplomacy).   /* CLAUDE */
			local function menu_bar(f) return f.t == 0 and f.y2 <= 16 end   -- Game/Spells/Armies/... buttons only
			local safe = {}
			for _, f in ipairs(order) do if f.hk == 236 and not menu_bar(f) then safe[#safe + 1] = f end end   -- offer popups: the second button first   /* CLAUDE */
			for _, f in ipairs(order) do if not menu_bar(f) and f.hk ~= 236 and (f.hk ~= 72 or STYLE_HIRE) then safe[#safe + 1] = f end end
			for _, f in ipairs(list) do if f.vis and f.t == 7 and not menu_bar(f) then safe[#safe + 1] = f end end   -- hidden hotkey fields too   /* CLAUDE */
			if explore_idx == 1 then
				local parts = {}
				for _, f in ipairs(list) do if f.vis then parts[#parts + 1] = string.format("(%d,%d)-(%d,%d)t%dhk%d", f.x1, f.y1, f.x2, f.y2, f.t, f.hk) end end
				style_log[#style_log + 1] = string.format("STUCK on %s fields[%s]", tostring(sname), table.concat(parts, " "))
				if dosbox.screenshot then dosbox.screenshot() end
			end
			if #safe > 0 then
				local f = safe[((explore_idx - 1) % #safe) + 1]
				H.click(f); action = string.format("stuck %d: click field (%d,%d)-(%d,%d) type=%d hk=%d", explore_idx, f.x1, f.y1, f.x2, f.y2, f.t, f.hk)
			else
				action = string.format("wait (stuck %d ticks, no safe field)", sig_streak)
			end
		elseif #order == 0 then
			-- nothing clickable registered: rotate the ways a modal can be dismissed
			local r = explore_idx % 4
			if r == 1 then H.key("esc"); action = string.format("explore %d: key esc", explore_idx)
			elseif r == 2 then H.key("enter"); action = string.format("explore %d: key enter", explore_idx)
			elseif r == 3 then H.click({ x1 = 279, y1 = 64, x2 = 281, y2 = 66 }); action = string.format("explore %d: click side panel", explore_idx)   -- never the map (a move order)   /* CLAUDE */
			else H.click({ x1 = 279, y1 = 69, x2 = 281, y2 = 71 }); action = string.format("explore %d: click side panel low", explore_idx) end
		elseif explore_idx % 4 == 0 then
			H.key("esc"); action = string.format("explore %d: key esc", explore_idx)
		else
			local f = order[((explore_idx - 1) % #order) + 1]
			H.click(f)
			action = string.format("explore %d: click (%d,%d)-(%d,%d) type=%d hk=%d",
				explore_idx, f.x1, f.y1, f.x2, f.y2, f.t, f.hk)
		end
		if sigf and explore_idx <= 16 then sigf:write("  " .. action .. "\n"); sigf:flush() end
	elseif #regions >= 1 and ok_btn then
		-- a list with an OK button (production, spell pick): choose a row, then OK
		if sig_streak % 2 == 0 then H.click(regions[1]); action = "click first row (list+OK)"
		else H.click(ok_btn); action = "click OK (list+OK)" end
	elseif #regions >= 2 then
		H.click(regions[1]); action = "click first region"
	elseif ok_btn then
		H.click(ok_btn); action = "click OK"
	elseif #buttons >= 1 then
		local f = nil
		if has_yes and has_no and no_btn then
			-- A Confirmation_Box reached by the fallback: never Yes. The one basic meets here is
			-- Banish_Wizard's "There are at least N turns remaining until you may return. Do you
			-- wish to resign?" (ReMoM CONQUEST.c:1106) after the capital falls; "click first button"
			-- took Yes (hk 89 is registered first), so most exp2-4 "defeats" were resignations
			-- with 2-4 cities still held (exp4 seed 783, tick 2778).   /* CLAUDE */
			f = no_btn
			if not confirm_no_logged then
				confirm_no_logged = true
				H.log("CONFIRM box at turn %d answered N by the fallback (cities=%d); never resign", last_turn or -1, human_cities)
			end
			H.click(f); action = "click No (confirmation box by fallback: never resign)"
		else
			for _, b in ipairs(buttons) do if b ~= cancel_btn and b.y1 >= 16 then f = b; break end end   -- skip the menu bar   /* CLAUDE */
			if not f then f = buttons[1] end
			if f.hk == 72 and not STYLE_HIRE and #buttons >= 2 then f = buttons[#buttons] end   -- 'H' Hire -> refuse
			H.click(f); action = string.format("click first button (hk=%d)", f.hk)
		end
	elseif nvis == 0 then
		idle_ticks = idle_ticks + TAP
		if idle_ticks >= 30 then                 -- nothing registered for 3 s: press-any-key?
			local k = ({ "esc", "enter", "space" })[(math.floor(idle_ticks / 30) % 3) + 1]
			H.key(k); action = "idle key " .. k
		else
			action = "wait (no fields)"
		end
	else
		H.key("esc"); action = "key esc (unknown)"
	end
	if nvis > 0 then idle_ticks = 0 end

	if nvis > 0 then
		if not signatures[sig] then
			signatures[sig] = true
			if shots < 40 and dosbox.screenshot then dosbox.screenshot(); shots = shots + 1 end
			sigf:write(string.format("# tick=%d turn=%s screen=%s(%d) fields=%d action=%s\n",
				tick, tostring(last_turn), tostring(sname), sid, n, action))
			for _, f in ipairs(list) do
				if f.vis then
					sigf:write(string.format("  (%3d,%3d)-(%3d,%3d) type=%2d hotkey=%3d%s\n",
						f.x1, f.y1, f.x2, f.y2, f.t, f.hk,
						(f.hk >= 32 and f.hk < 127) and (" '" .. string.char(f.hk) .. "'") or ""))
				end
			end
			sigf:flush()
		end
	end
	if action and (action:find("^key d") or action:find("^click Done")) then STACK.done_tick = tick end   -- for STACK.recent_done()   /* CLAUDE */
	if STACK.trace == nil then STACK.trace = (os.getenv("OG_TRACE") or "") ~= "" end
	if STACK.trace and nfields <= 1 and dosbox.readw(dg, OFF.all_units_moved) ~= 0 and not STACK.shot_onefield and dosbox.screenshot then STACK.shot_onefield = true; dosbox.screenshot(); H.log("TRACE screenshot: one-field state tick=%d turn=%d", tick, last_turn or -1) end   -- diagnostic   /* CLAUDE */
	if STACK.trace and action and not action:find("^wait") then                          -- OG_TRACE=1: every input with the presented stack and all our stacks   /* CLAUDE */
		local sc = dosbox.readw(dg, OFF.stack_count)
		local lead = sc > 0 and sc <= 9 and H.s16(dosbox.readw(dg, STACK.base)) or -1
		local lpos = "-"
		if lead >= 0 and lead < 2000 then
			local useg, uoff = H.read_far(dg, OFF.units_ptr); local ub = uoff + lead * OFF.unit_size
			lpos = string.format("u%d@(%d,%d)", lead, dosbox.readb(useg, ub), dosbox.readb(useg, ub + 1))
		end
		local flags = {}
		for _, e in ipairs(H.read_unit_stack()) do flags[#flags + 1] = string.format("%d:%d", e.idx, e.active) end   -- presented stack: idx:active   /* CLAUDE */
		H.log("TRACE tick=%d turn=%d screen=%s fields=%d stack_count=%d lead=%s aum=%d us[%s]%s | %s", tick, last_turn or -1, tostring(sname), nfields, sc, lpos,
			dosbox.readw(dg, OFF.all_units_moved), table.concat(flags, " "), STACK.human_note(), action)
	end
	last_action = action
end

-- ---------------------------------------------------------------- frame ----
dosbox.on_frame(function()
	if finished then return end
	tick = tick + 1
	if click_held > 0 then                                   -- CLAUDE: held press, released after N ticks
		click_held = click_held - 1
		if click_held == 0 then dosbox.mouse_button(0, false); dosbox.mouse_button(1, false) end
	end

	if not dg then
		local ds = dosbox.get_reg("ds")
		if H.dgroup_ok(ds) then
			dg = ds
			H.log("DGROUP %04X latched at tick %d", ds, tick)
			if FF then dosbox.fast_forward(true); H.log("fast-forward ON") end
		end
		return
	end

	if start_turn and not H.dgroup_ok(dg) then
		-- WIZARDS.EXE is gone (game over returns to DOS): stop before reading reused memory
		return H.finish((hall_of_fame_seen and "defeated (Hall of Fame shown, WIZARDS.EXE exited)" or "WIZARDS.EXE exited (game over?)"))
	end

	local turn = dosbox.readw(dg, OFF.turn)
	if turn ~= BOSS.turn_seen and turn >= 0 and turn < 10000 then   -- exp36 Boss-style switches, once per turn   /* CLAUDE */
		BOSS.turn_seen, BOSS.cur_turn = turn, turn
		local want = nil
		for _, e in ipairs(BOSS.tax_sched) do if turn >= e.turn then want = e.rate end end
		if want and want ~= TAX.want then TAX.want, TAX.tries, TAX.logged, TAX.task = want, 0, false, nil; H.log("TAX schedule: rate %d from turn %d", want, turn) end
		if BOSS.wave > 0 then
			local ns = #H.human_settlers()
			if ns >= BOSS.wave and not BOSS.wave_open then BOSS.wave_open = true; H.log("settler wave opens with %d settlers (turn %d)", ns, turn)
			elseif ns == 0 and BOSS.wave_open then BOSS.wave_open = false; H.log("settler wave closed (turn %d)", turn) end
		end
	end
	if not start_turn then
		if tick % 100 == 0 then
			local sname, sid = dosbox.current_screen()
			H.log("not started: tick=%d turn=%d screen=%s fields=%d num_players=%d (screenshot)",
				tick, turn, tostring(sname), dosbox.readw(dg, OFF.fields_count), dosbox.readw(dg, OFF.num_players))
			if dosbox.screenshot then dosbox.screenshot() end
		end
		-- A fresh game hands off to WIZARDS.EXE with _turn == 0 (the "Name Starting
		-- City" prompt is up); the counter becomes 1 once the first turn starts.
		local np = dosbox.readw(dg, OFF.num_players)
		if turn >= 0 and turn < 5000 and np >= 1 and np <= MAX_PLAYERS then
			start_turn, last_turn = turn, turn
			t0, w0 = os.clock(), os.time()
			H.open_outputs()
			H.write_row(turn)
			H.log("start at turn %d (tick %d)", turn, tick)
			last_turn_tick = tick                                   -- CLAUDE: watchdog armed from the start
		end
		return
	end

	if REC.on then H.record_frame() end                                         -- recorder: flush last tick, observe this one   /* CLAUDE */
	if turn ~= last_turn then
		turns_done = turns_done + 1
		local cities, units = H.write_row(turn)
		human_cities = cities[0]
		H.track_settlers(turn)                                            -- CLAUDE
		if STACK.garrison_late and turn >= STACK.garrison_late.turn and STYLE_GARRISON ~= STACK.garrison_late.target then
			STYLE_GARRISON = STACK.garrison_late.target
			H.log("GARRISON target -> %d from turn %d (OG_STYLE_GARRISON_LATE)", STYLE_GARRISON, turn)
		end
		FOOD.ok = H.food_total() > 0                             -- Boss: no Settlers while food <= 0 (they are disbanded in the city)   /* CLAUDE */
		do                                                              -- gold gate: units cost upkeep; at 0 gold the game disbands them (exp7 inference)   /* CLAUDE */
			local g = H.s16(dosbox.readw(dg, OFF.players + OFF.p_gold))
			local falling = last_gold ~= nil and g < last_gold
			if STYLE_GOLD_FALL == "0" then falling = false elseif STYLE_GOLD_FALL == "2x" then falling = falling and g < 2 * STYLE_GOLD_MIN end
			local ok = STYLE_GOLD_MIN <= 0 or (g >= STYLE_GOLD_MIN and not falling)
			if ok ~= gold_ok then H.log(string.format("GOLD gate %s: gold=%d last=%s min=%d", ok and "open" or "CLOSED", g, tostring(last_gold), STYLE_GOLD_MIN)) end
			gold_ok, last_gold = ok, g
		end
		local sst = H.settler_states()                          -- Boss: Status/dst/moves2 at turn start   /* CLAUDE */
		H.log("turn %d -> %d  tick=%d wall=%ds via=%s  human: cities=%d units=%d%s%s%s",
			last_turn, turn, tick, os.time() - w0, last_action, cities[0], units[0],
			#style_log > 0 and ("  style: " .. table.concat(style_log, "; ")) or "",
			sst ~= "" and ("  settlers: " .. sst) or "", STACK.human_note())
		style_log = {}; managed = {}; city_task = nil
		settler_fails = 0; last_turn_tick = tick; settler_task = nil; dipl_seen = false; food_task = nil; food_maxed = {}; trim_maxed = {}; trim_count = 0; confirm_no_logged = false; food_box_count = 0   -- CLAUDE: tasks never outlive the turn
		STACK.explore.moved = {}                                                                 -- /* CLAUDE 2026-12-10 */ explorers: one order a turn; drop the ones not seen for 3 turns
		for i = #STACK.explore.field, 1, -1 do
			local e = STACK.explore.field[i]
			if (e.seen or e.since or 0) < turn - 3 then H.log("EXPLORE: explorer expected at (%d,%d) not seen for 3 turns; dropped", e.px, e.py); table.remove(STACK.explore.field, i) end
		end
		last_turn = turn
		H.hms_line(string.format("wait_turn %d 120s", turn))
		save_pending = true
		if cities[0] == 0 and units[0] == 0 then return H.finish("human has no cities and no units") end
	end
	if tick >= MAX_TICKS then return H.finish("tick cap") end
	if last_turn_tick > 0 and tick - math.max(last_turn_tick, combat_active_tick) > STALL_TICKS then      -- CLAUDE: stall watchdog
		local sname = dosbox.current_screen()
		local fl, parts = H.read_fields and H.read_fields() or {}, {}
		for _, f in ipairs(fl) do parts[#parts + 1] = string.format("(%d,%d)-(%d,%d)t%dhk%d%s", f.x1, f.y1, f.x2, f.y2, f.t, f.hk, f.vis and "" or "h") end
		H.log("STALL at turn %d: %d ticks without a turn change; screen=%s fields=%d last=%s _unit_stack_count=%d settlers: %s fields[%s] style[%s]",
			last_turn or -1, tick - last_turn_tick, tostring(sname), dosbox.readw(dg, OFF.fields_count), tostring(last_action),
			dosbox.readw(dg, STACK.count), H.settler_states(), table.concat(parts, " "), table.concat(style_log, "; "))
		if dosbox.screenshot then dosbox.screenshot() end
		return H.finish("stall")
	end
	H.capture_save()
	if turns_done >= TURNS then
		-- give this turn's save (quick save or the every-4th-turn autosave) a moment to land
		if not (MOM_DIR and save_pending and tick - (finish_wait_from or tick) < 40) then
			return H.finish("turn target reached")
		end
		finish_wait_from = finish_wait_from or tick
		if tick % TAP == 0 then H.policy() end   -- the quick save is pressed from the policy
		return
	end

	if tick % 100 == 0 then
		local sname, sid = dosbox.current_screen()
		H.log("heartbeat tick=%d wall=%ds turn=%d screen=%s fields=%d last=%s",
			tick, os.time() - w0, turn, tostring(sname), dosbox.readw(dg, OFF.fields_count), last_action)
	end

	if tick % TAP == 0 then H.policy() end
end)
