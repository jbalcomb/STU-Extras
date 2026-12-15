-- mom-gym-env.lua
-- Master of Magic Gym environment (DOSBox side). Pairs with mom_gym.py.
--
-- Flow:
--   1. Observe MoM state each frame (latched DGROUP, WIZARDS.EXE offsets).
--   2. Snapshot the episode-start machine state (slot 0) the first time we reach
--      a stable Overland screen -- or immediately (once a DGROUP is latched) if
--      DOSBOX_GYM_NOWAIT is set, for headless plumbing tests.
--   3. Open the bridge and serve a synchronous lockstep loop: send observation,
--      block for the agent's action, inject it. "reset" -> load_state(0) (back to
--      the episode-start snapshot); "quit" -> close; any other string -> tap_key.
--
-- Env vars: DOSBOX_GYM_PORT (default 8642), DOSBOX_GYM_NOWAIT (test mode).
--
-- /* CLAUDE */ v2 (2026-12-08, RL milestone 1): the observation carries the decision variables a player sees
-- (og-autopilot.lua H.record_extra / mom-record.lua record_extra), the human's defeated flag, and the VISIBLE
-- FIELD TABLE of this tick (nvis=K fields=x1,y1,x2,y2,type,hotkey;...), so the policy's action space is "press
-- field k" (Boss: the catalogue of inputs; clicks over keys). Actions: "field:k" left-press the centre of visible
-- field k (1-based, in the order sent; full-screen fields are pressed at (280,65) like the autopilot), "rfield:k"
-- right-press, "key:NAME" tap a key, the old "click:xf,yf" and key names, "noop", "reset", "quit". A press is held
-- one step and released at the start of the next (MoM polls INT 33 once per tick). OG_FF=1 fast-forwards.

local PORT          = tonumber(os.getenv("DOSBOX_GYM_PORT") or "8642")
local NOWAIT        = os.getenv("DOSBOX_GYM_NOWAIT") ~= nil
local STABLE_FRAMES = 5          -- Overland must persist this long before snapshot
local OVERLAND_ID   = 5          -- current_screen() id for the overland/main game

-- ---- MoM WZD memory map (see mom-record.lua / project offsets) ----
local HUMAN_BASE = 0x9ECA        -- _players[0] (human) s_WIZARD record base
local SCALARS = {                -- direct DGROUP int16
	{ "turn", 0xBD90 }, { "units", 0xBD92 }, { "cities", 0xBD94 },
	{ "sel_unit", 0xBD8E }, { "difficulty", 0xBD96 }, { "magic", 0xBD98 },
	{ "landsize", 0xBD9A }, { "num_players", 0xBD9C },
	{ "mouse_x", 0x78C2 }, { "mouse_y", 0x78C4 },
}
local RESOURCES = {              -- in _players[0], uint16
	{ "gold", 0x356 }, { "mana", 0x25C }, { "fame", 0x24 },
}

local function read_str(seg, off, n)
	local t = {}
	for i = 0, n - 1 do t[#t + 1] = string.char(dosbox.readb(seg, off + i)) end
	return table.concat(t)
end
local function dgroup_ok(ds) return read_str(ds, 0x0004, 7) == "Borland" end
local function s16(v) if v >= 0x8000 then return v - 0x10000 end return v end
local SETTLER_TYPES = { [44]=true, [53]=true, [62]=true, [73]=true, [82]=true, [87]=true, [93]=true, [100]=true, [111]=true, [118]=true, [125]=true, [132]=true, [145]=true, [151]=true }   -- ut_*Settlers (shared by record_extra and the site survey)   /* CLAUDE 2026-12-14 */
local function read_far(seg, off) return dosbox.readw(seg, off + 2), dosbox.readw(seg, off) end   -- far ptr (segment, offset)   /* CLAUDE */
local MAXF = tonumber(os.getenv("DOSBOX_GYM_MAXF") or "64")   -- visible fields sent per observation   /* CLAUDE */
local FF   = (os.getenv("OG_FF") or "1") ~= "0"                 -- /* CLAUDE */
local last_fields = {}                                           -- visible fields of the last observation sent   /* CLAUDE */

-- Visible fields of the OG field table (fields_count E8A2, p_fields E8AC, 38-byte records; hotkey is a BYTE at +0x24).
-- Same reader as mom-record.lua read_fields. Powered by Claude.   /* CLAUDE */
local function read_fields(dg)
	local fseg, foff = read_far(dg, 0xE8AC)
	local n = dosbox.readw(dg, 0xE8A2)
	local list = {}
	if n >= 1 and n < 200 then
		for i = 1, n - 1 do
			local b = foff + i * 38
			local x1, y1, x2, y2 = s16(dosbox.readw(fseg, b)), s16(dosbox.readw(fseg, b + 2)), s16(dosbox.readw(fseg, b + 4)), s16(dosbox.readw(fseg, b + 6))
			list[#list + 1] = { x1 = x1, y1 = y1, x2 = x2, y2 = y2, t = s16(dosbox.readw(fseg, b + 8)), hk = dosbox.readb(fseg, b + 0x24),
				vis = x1 >= 0 and x2 > x1 and x2 <= 320 and y1 >= 0 and y2 > y1 and y2 <= 200 }
		end
	end
	return list, n
end

-- The decision variables a player can see, as og-autopilot.lua H.record_extra / mom-record.lua record_extra:
-- human cities and units, the capital's garrison / construction / population / food, total food, stack count,
-- all_units_moved, field count, tax rate; plus the human's defeated flag (s_WIZARD +0x354). Powered by Claude.   /* CLAUDE */
local function record_extra(dg)
	local cseg, coff = read_far(dg, 0x9CBC)
	local n = dosbox.readw(dg, 0xBD94)
	local hc, cons, pop, cfood, food, cx, cy, cp = 0, -1, -1, -1, 0, nil, nil, nil
	if n > 0 and n <= 200 then
		for i = 0, n - 1 do
			local c = coff + i * 114
			if dosbox.readb(cseg, c + 0x12) == 0 then
				hc = hc + 1
				food = food + dosbox.readb(cseg, c + 0x64) - dosbox.readb(cseg, c + 0x14)
				if cons == -1 then
					cons, pop, cfood = s16(dosbox.readw(cseg, c + 0x1C)), dosbox.readb(cseg, c + 0x14), dosbox.readb(cseg, c + 0x64)
					cx, cy, cp = dosbox.readb(cseg, c + 0x0F), dosbox.readb(cseg, c + 0x10), dosbox.readb(cseg, c + 0x11)
				end
			end
		end
	end
	local useg, uoff = read_far(dg, 0x9EC2)
	local nu, hu, g = dosbox.readw(dg, 0xBD92), 0, 0
	if nu > 0 and nu < 2000 then
		for i = 0, nu - 1 do
			local u = uoff + i * 32
			if dosbox.readb(useg, u + 3) == 0 then
				hu = hu + 1
				local t = dosbox.readb(useg, u + 5)
				if t > 34 and t < 154 and (dosbox.readb(useg, u + 0x17) & 0x20) == 0 then food = food - 1 end
				if cx and dosbox.readb(useg, u) == cx and dosbox.readb(useg, u + 1) == cy and dosbox.readb(useg, u + 2) == cp then g = g + 1 end
			end
		end
	end
	-- /* CLAUDE 2026-12-10 */ the goal numbers of Boss's game (og-goals.py, experiments/human/20261208-114622/goals.md), for the
	-- reward only (not in the observation vector, so the clones keep their input layer): per own city "wx,wy,wp:pop:bmask:prod:
	-- gold:upkeep:food:cons" (s_CITY +14 population, +1F bldg_status[36] == 1 built, +5D production_units, +60 gold_units,
	-- +61 building_maintenance, +64 food_units, +1C construction; MOM_DAT.h), and the wizard's heroes (s_WIZARD +76, 6 x 0x1C,
	-- unit_idx >= 0), spells known (+264, 240 bytes == 2) and road connections (s_CITY +65, 13 bytes, bits) and fame (+24).
	local gc, roads = {}, 0
	if n > 0 and n <= 200 then
		for i = 0, n - 1 do
			local c = coff + i * 114
			if dosbox.readb(cseg, c + 0x12) == 0 then
				local mask = 0
				for b = 0, 35 do if dosbox.readb(cseg, c + 0x1F + b) == 1 then mask = mask | (1 << b) end end
				for j = 0, 12 do
					local v = dosbox.readb(cseg, c + 0x65 + j)
					while v ~= 0 do roads = roads + (v & 1); v = v >> 1 end
				end
				-- /* CLAUDE 2026-12-11 */ ":accu" appended (s_CITY +5E Prod_Accu, int16) for the progress potential in mom_field_env.py
				gc[#gc + 1] = string.format("%d,%d,%d:%d:%x:%d:%d:%d:%d:%d:%d", dosbox.readb(cseg, c + 0x0F), dosbox.readb(cseg, c + 0x10),
					dosbox.readb(cseg, c + 0x11), dosbox.readb(cseg, c + 0x14), mask, dosbox.readb(cseg, c + 0x5D), dosbox.readb(cseg, c + 0x60),
					dosbox.readb(cseg, c + 0x61), dosbox.readb(cseg, c + 0x64), s16(dosbox.readw(cseg, c + 0x1C)), s16(dosbox.readw(cseg, c + 0x5E)))
			end
		end
	end
	-- /* CLAUDE 2026-12-12 */ cap_threat: units not owned by the human within Chebyshev 2 of the capital (first own city) on its
	-- plane: what the city's own sight shows the player (Boss: no hidden information). For the garrison term in mom_field_env.py.
	local threat = 0
	if cx then
		local useg, uoff = read_far(dg, 0x9EC2)
		local nu = dosbox.readw(dg, 0xBD92)
		if nu > 0 and nu < 2000 then
			for i = 0, nu - 1 do
				local u = uoff + i * 32
				if dosbox.readb(useg, u + 3) ~= 0 and dosbox.readb(useg, u + 2) == cp then
					local ddx = math.abs(dosbox.readb(useg, u) - cx); ddx = math.min(ddx, 60 - ddx)
					if math.max(ddx, math.abs(dosbox.readb(useg, u + 1) - cy)) <= 2 then threat = threat + 1 end
				end
			end
		end
	end
	-- /* CLAUDE 2026-12-14 */ g_settlers: the human's Settlers units (Boss's goal one: a Settlers produced is a milestone of its own)
	local settlers, settlers_out, explored_n, spos = 0, 0, 0, "-"                 -- spos: a Settlers' position (one out of a city first)   /* CLAUDE 2026-12-14 */
	do
		local useg, uoff = read_far(dg, 0x9EC2)
		local nu = dosbox.readw(dg, 0xBD92)
		local own = {}                                                            -- own city tiles "wx,wy,wp"
		if n > 0 and n <= 200 then
			for i = 0, n - 1 do
				local c = coff + i * 114
				if dosbox.readb(cseg, c + 0x12) == 0 then own[string.format("%d,%d,%d", dosbox.readb(cseg, c + 0x0F), dosbox.readb(cseg, c + 0x10), dosbox.readb(cseg, c + 0x11))] = true end
			end
		end
		if nu > 0 and nu < 2000 then
			for i = 0, nu - 1 do
				local u = uoff + i * 32
				if dosbox.readb(useg, u + 3) == 0 and SETTLER_TYPES[dosbox.readb(useg, u + 5)] then
					settlers = settlers + 1
					local key = string.format("%d,%d,%d", dosbox.readb(useg, u), dosbox.readb(useg, u + 1), dosbox.readb(useg, u + 2))
					if not own[key] then settlers_out = settlers_out + 1; spos = key                       -- /* CLAUDE 2026-12-14 */ a Settlers sent
					elseif spos == "-" then spos = key end
				end
			end
		end
		if cp then                                                                 -- /* CLAUDE 2026-12-14 */ Boss (Auto-MoM.md): "more visible world map squares" as a goal
			local eseg, eoff = read_far(dg, 0x9CB0)
			for sq = 0, 2399 do if dosbox.readb(eseg, eoff + cp * 2400 + sq) ~= 0 then explored_n = explored_n + 1 end end
		end
	end
	local heroes, spells = 0, 0
	for k = 0, 5 do if s16(dosbox.readw(dg, HUMAN_BASE + 0x76 + k * 0x1C)) >= 0 then heroes = heroes + 1 end end
	for i = 0, 239 do if dosbox.readb(dg, HUMAN_BASE + 0x264 + i) == 2 then spells = spells + 1 end end
	return string.format(" h_cities=%d h_units=%d cap_garrison=%d cap_cons=%d cap_pop=%d cap_food=%d food=%d stack_n=%d aum=%d nfields=%d tax=%d defeated=%d g_heroes=%d g_spells=%d g_roads=%d g_fame=%d cap_threat=%d g_settlers=%d g_settlers_out=%d g_explored=%d settler=%s view=%d,%d gc=%s",
		hc, hu, cx and g or -1, cons, pop, cfood, food, dosbox.readw(dg, 0x999C), dosbox.readw(dg, 0x9444), dosbox.readw(dg, 0xE8A2),
		dosbox.readw(dg, HUMAN_BASE + 0x58), dosbox.readw(dg, HUMAN_BASE + 0x354), heroes, spells, roads, dosbox.readw(dg, HUMAN_BASE + 0x24),
		threat, settlers, settlers_out, explored_n, spos, s16(dosbox.readw(dg, 0xBD8A)), s16(dosbox.readw(dg, 0xBD88)), #gc > 0 and table.concat(gc, ";") or "-")
end

-- The overland map view as 12 x 10 cells (og-autopilot.lua MAP: origin _map_x BD8A / _map_y BD88, tiles 20 x 18 px at (0,20),
-- world 60 wide). One base64-ish char per cell: bit0 explored (_square_explored 9CB0, byte per tile, 2400 per plane:
-- MOX_DEF.h UNEXPLORED = no bits), bit1 own city, bit2 other city, bit3 own units, bit4 other units, bit5 the presented
-- stack's tile. Only explored tiles carry any other bit (Boss: no hidden information); the shown plane is taken as the
-- plane of the first own city (the autopilot's assumption). Powered by Claude.   /* CLAUDE */
local CELL_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz+/"
local function map_cells(dg)
	local gx, gy = s16(dosbox.readw(dg, 0xBD8A)), s16(dosbox.readw(dg, 0xBD88))
	local cseg, coff = read_far(dg, 0x9CBC)
	local nc = dosbox.readw(dg, 0xBD94)
	local plane, cells = 0, {}
	for i = 0, 119 do cells[i] = 0 end
	local function cell_of(wx, wy, wp)
		if wp ~= plane then return nil end
		local vx, vy = (wx - gx) % 60, wy - gy
		if vx >= 0 and vx < 12 and vy >= 0 and vy < 10 then return vy * 12 + vx end
		return nil
	end
	if nc > 0 and nc <= 200 then
		for i = 0, nc - 1 do                                   -- the first own city fixes the plane
			local c = coff + i * 114
			if dosbox.readb(cseg, c + 0x12) == 0 then plane = dosbox.readb(cseg, c + 0x11); break end
		end
	end
	local eseg, eoff = read_far(dg, 0x9CB0)
	for vy = 0, 9 do
		for vx = 0, 11 do
			local wx, wy = (gx + vx) % 60, gy + vy
			if wy >= 0 and wy < 40 and dosbox.readb(eseg, eoff + plane * 2400 + wy * 60 + wx) ~= 0 then cells[vy * 12 + vx] = 1 end
		end
	end
	if nc > 0 and nc <= 200 then
		for i = 0, nc - 1 do
			local c = coff + i * 114
			local k = cell_of(dosbox.readb(cseg, c + 0x0F), dosbox.readb(cseg, c + 0x10), dosbox.readb(cseg, c + 0x11))
			if k and cells[k] ~= 0 then cells[k] = cells[k] | ((dosbox.readb(cseg, c + 0x12) == 0) and 2 or 4) end
		end
	end
	local useg, uoff = read_far(dg, 0x9EC2)
	local nu = dosbox.readw(dg, 0xBD92)
	local sel = s16(dosbox.readw(dg, 0xBD8E))
	if nu > 0 and nu < 2000 then
		for i = 0, nu - 1 do
			local u = uoff + i * 32
			local k = cell_of(dosbox.readb(useg, u), dosbox.readb(useg, u + 1), dosbox.readb(useg, u + 2))
			if k and cells[k] ~= 0 then
				cells[k] = cells[k] | ((dosbox.readb(useg, u + 3) == 0) and 8 or 16)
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
local function field_payloads(dg, list)
	local pay = {}
	for i = 1, #list do pay[i] = 0 end
	local _, sid = dosbox.current_screen()
	local n = s16(dosbox.readw(dg, 0xC000))
	if sid == 8 and n > 0 and n <= 40 then
		local off = dosbox.readw(dg, 0xBFF8)
		if off ~= 0 and off <= 0xFF00 then
			local k = 0
			for i, f in ipairs(list) do
				local w, h = f.x2 - f.x1, f.y2 - f.y1
				if f.vis and f.t == 7 and w >= 30 and w < 300 and h >= 8 and h < 100 and k < n then
					pay[i] = s16(dosbox.readw(dg, off + k * 2)); k = k + 1
				end
			end
		end
	end
	local sc = s16(dosbox.readw(dg, 0x999C))
	if sc > 0 and sc <= 9 then
		local useg, uoff = read_far(dg, 0x9EC2)
		for i, f in ipairs(list) do
			if f.vis and f.t == 7 and f.x2 - f.x1 == 21 and f.y2 - f.y1 == 27 and (f.x1 - 246) % 23 == 0 and (f.y1 - 78) % 29 == 0 then
				local s = (f.x1 - 246) // 23 + 3 * ((f.y1 - 78) // 29)
				if s >= 0 and s < sc then
					local idx = s16(dosbox.readw(dg, 0x999E + s * 4))
					if idx >= 0 and idx < 2000 then pay[i] = 1000 + dosbox.readb(useg, uoff + idx * 32 + 5) end
				end
			end
		end
	end
	return pay
end

-- The presented unit's type and moves left (unit window), as the player sees them. Powered by Claude.   /* CLAUDE */
local function sel_unit_info(dg)
	local sel = s16(dosbox.readw(dg, 0xBD8E))
	if sel < 0 or sel >= 2000 then return " sel_type=-1 sel_moves=0" end
	local useg, uoff = read_far(dg, 0x9EC2)
	local b = uoff + sel * 32
	local mv = dosbox.readb(useg, b + 8); if mv >= 128 then mv = mv - 256 end
	return string.format(" sel_type=%d sel_moves=%d", dosbox.readb(useg, b + 5), mv)
end

-- /* CLAUDE 2026-12-11 */ Boss's site doctrine for the settle macro (mom_field_env.py): when the selected unit is a Settlers, the
-- best square of the VISIBLE map window by the Surveyor's arithmetic (og-autopilot.lua H.survey / H.survey_score; ReMoM Terrain.c
-- Square_Food_x2 / Square_Production_Bonus / Square_Gold_Bonus, CITYCALC.c Compute_Base_Values_For_Map_Square) over EXPLORED
-- squares only (what the player sees), rejecting water, squares within 3 of any city and squares with a lair or node drawn on
-- them. Weights = OG_STYLE_SURVEY_W defaults (pop 10, prod 2, gold 0.2, spec 5, dist 2, unexp 3). Token "site=vx,vy,wx,wy,dist,
-- score,ACT,SET" (vx,vy = cell in the 12x10 view; dist = Chebyshev from the settler; ACT/SET = one digit per stack slot: active
-- flag, is-a-Settlers flag, so the macro can leave only the Settlers active) or "site=-". Powered by Claude.
local SURVEY_W = { pop = 10, prod = 2, gold = 0.2, spec = 5, dist = 2, unexp = 3 }
local MINERAL_WEIGHT = { [1] = 1, [2] = 1, [3] = 1, [4] = 1.5, [5] = 2, [6] = 2, [7] = 3, [8] = 1, [9] = 1.5 }
local function terrain_t(dg, wx, wy, wp)
	local seg, off = read_far(dg, 0x9CDC)                                  -- int16 world_map[2][40][60]
	return dosbox.readw(seg, off + ((wp * 40 + wy) * 60 + wx) * 2) % 762
end
local function is_water(t) return (t <= 0xA1 and t ~= 0x01) or (t >= 0xC5 and t <= 0xE8) or (t >= 0x1C4 and t <= 0x1D3) or (t >= 0x1D9 and t <= 0x259) end
local function explored(dg, wx, wy, wp) local seg, off = read_far(dg, 0x9CB0); return dosbox.readb(seg, off + wp * 2400 + wy * 60 + wx) ~= 0 end
local function terrain_special(dg, wx, wy, wp) local seg, off = read_far(dg, 0x9CB8); return dosbox.readb(seg, off + wp * 2400 + wy * 60 + wx) end
local function square_food_x2(t)
	local f
	if t == 0x00 or t >= 0x259 then return 0
	elseif t == 0x01 then f = 3
	elseif t < 0xA2 then f = 1
	elseif t > 0x1D8 then f = 1
	elseif t > 0x1D3 then f = 4
	elseif t > 0x1C3 then f = 1
	elseif t > 0x123 then return 0
	elseif t > 0x112 then f = 1
	elseif t > 0x102 then return 0
	elseif t > 0xB8 then f = 4
	elseif t == 0xA2 or t == 0xAC or t == 0xAD or t == 0xB4 then f = 3
	elseif t == 0xA3 or t == 0xB7 or t == 0xB8 then f = 1
	elseif t == 0xA8 then f = 4
	elseif t == 0xA9 then f = 5
	elseif t == 0xAB then f = 1
	else f = 0 end
	return f * 2
end
local function square_prod_bonus(t)
	if t > 0x1C3 then return 0 end
	if t > 0x112 then return 3 end
	if t > 0x102 then return 5 end
	if t == 0xA4 or t == 0xAA then return 5 end
	if t == 0xA3 or t == 0xB7 or t == 0xB8 or t == 0xA9 then return 3 end
	if t == 0xAB or t == 0xAE or t == 0xAF or t == 0xB0 then return 3 end
	return 0
end
local function square_is_river(t) return (t > 0xB8 and t <= 0xC4) or (t > 0xE8 and t <= 0x102) or (t > 0x1D3 and t <= 0x1D8) end
local function square_gold_bonus(dg, wx, wy, wp)
	local coast = false
	for dy = -1, 1 do for dx = -1, 1 do
		if (dx ~= 0 or dy ~= 0) and wy + dy >= 0 and wy + dy < 40 and is_water(terrain_t(dg, (wx + dx) % 60, wy + dy, wp)) then coast = true end
	end end
	local river = square_is_river(terrain_t(dg, wx, wy, wp))
	if river and coast then return 30 elseif river then return 20 elseif coast then return 10 end
	return 0
end
local function read_cities(dg)
	local cseg, coff = read_far(dg, 0x9CBC); local n = dosbox.readw(dg, 0xBD94); local t = {}
	if n > 0 and n <= 200 then
		for i = 0, n - 1 do local c = coff + i * 114; t[#t + 1] = { dosbox.readb(cseg, c + 0x0F), dosbox.readb(cseg, c + 0x10), dosbox.readb(cseg, c + 0x11), dosbox.readb(cseg, c + 0x12) } end
	end
	return t
end
local function cheb(ax, ay, bx, by) local dx = math.abs(ax - bx); dx = math.min(dx, 60 - dx); return math.max(dx, math.abs(ay - by)) end
local function in_city_area(cities, x, y, wp)
	for _, c in ipairs(cities) do
		if c[3] == wp then local dx = math.abs(c[1] - x); dx = math.min(dx, 60 - dx); local dy = math.abs(c[2] - y); if dx <= 2 and dy <= 2 and not (dx == 2 and dy == 2) then return true end end
	end
	return false
end
local function nearest_city_dist(cities, x, y, wp, own_only)
	local best = 99
	for _, c in ipairs(cities) do if c[3] == wp and (not own_only or c[4] == 0) then local d = cheb(c[1], c[2], x, y); if d < best then best = d end end end
	return best
end
local function encounter_at(dg, wx, wy, wp)                                   -- lairs (0x9CC0, 24 bytes x 102: +0 wx +1 wy +2 wp +3 intact), nodes (0x9CCC, 48 x 30)
	local seg, off = read_far(dg, 0x9CC0)
	for i = 0, 101 do local r = off + i * 24; if dosbox.readb(seg, r) == wx and dosbox.readb(seg, r + 1) == wy and dosbox.readb(seg, r + 2) == wp and dosbox.readb(seg, r + 3) ~= 0 then return true end end
	seg, off = read_far(dg, 0x9CCC)
	for i = 0, 29 do local r = off + i * 48; if dosbox.readb(seg, r) == wx and dosbox.readb(seg, r + 1) == wy and dosbox.readb(seg, r + 2) == wp then return true end end
	return false
end
local function survey(dg, wx, wy, wp, cities)
	local food2, prod, unexp, spec, rem = 0, 0, 0, 0, 0
	for dy = -2, 2 do
		local y = wy + dy
		if y > 0 and y < 40 then
			for dx = -2, 2 do
				if not ((dy == -2 or dy == 2) and (dx == -2 or dx == 2)) then
					local x = (wx + dx) % 60
					if not explored(dg, x, y, wp) then unexp = unexp + 1
					else
						local t, sp = terrain_t(dg, x, y, wp), terrain_special(dg, x, y, wp)
						local f2 = square_food_x2(t)
						if (sp & 0x40) ~= 0 then f2 = f2 + 2 end
						local pb, m = square_prod_bonus(t), sp & 0x0F
						if in_city_area(cities, x, y, wp) then food2 = food2 + (f2 + rem) // 2; rem = (f2 + rem) % 2; pb = pb // 2
						else food2 = food2 + f2 end
						prod = prod + pb
						if m > 0 then spec = spec + (MINERAL_WEIGHT[m] or 1) end
					end
				end
			end
		end
	end
	return math.min(food2 // 4, 25), prod, square_gold_bonus(dg, wx, wy, wp), spec, unexp
end
local site_cache = { key = nil, best = nil, bx = nil, by = nil, bvx = nil, bvy = nil }
local function best_visible_site(dg, up)                                      -- best square of the visible window (cached per view, turn, plane)
	local gx, gy = s16(dosbox.readw(dg, 0xBD8A)), s16(dosbox.readw(dg, 0xBD88))
	local key = string.format("%d:%d:%d:%d:%d", gx, gy, up, s16(dosbox.readw(dg, 0xBD90)), dosbox.readw(dg, 0xBD94))
	if site_cache.key == key then return site_cache.best, site_cache.bx, site_cache.by, site_cache.bvx, site_cache.bvy end
	local cities = read_cities(dg)
	local best, bx, by, bvx, bvy
	for vy = 0, 9 do
		for vx = 0, 11 do
			local wx, wy = (gx + vx) % 60, gy + vy
			if wy >= 1 and wy < 40 and explored(dg, wx, wy, up) and not is_water(terrain_t(dg, wx, wy, up))
			   and nearest_city_dist(cities, wx, wy, up, false) > 3 and not encounter_at(dg, wx, wy, up) then
				local maxpop, prod, gold, spec, unexp = survey(dg, wx, wy, up, cities)
				local sc = SURVEY_W.pop * maxpop + SURVEY_W.prod * prod + SURVEY_W.gold * gold + SURVEY_W.spec * spec
				           - SURVEY_W.dist * nearest_city_dist(cities, wx, wy, up, true) - SURVEY_W.unexp * unexp
				if not best or sc > best then best, bx, by, bvx, bvy = sc, wx, wy, vx, vy end
			end
		end
	end
	site_cache.key, site_cache.best, site_cache.bx, site_cache.by, site_cache.bvx, site_cache.bvy = key, best, bx, by, bvx, bvy
	return best, bx, by, bvx, bvy
end
-- /* CLAUDE 2026-12-14 */ site_vis: the best visible site's score on the capital's plane whether or not a Settlers is selected
-- (Boss's goal two: "you found a great area, so build a Settlers"); for the observation vector. 0 when none.
local function site_vis_info(dg)
	local cseg, coff = read_far(dg, 0x9CBC); local n = dosbox.readw(dg, 0xBD94); local up = nil
	if n > 0 and n <= 200 then
		for i = 0, n - 1 do local c = coff + i * 114; if dosbox.readb(cseg, c + 0x12) == 0 then up = dosbox.readb(cseg, c + 0x11); break end end
	end
	if up == nil then return " site_vis=0" end
	local best = best_visible_site(dg, up)
	return string.format(" site_vis=%d", best and math.max(0, math.floor(best)) or 0)
end
local function site_info(dg)
	-- the selected STACK (_unit_stack 0x999E: {unit_idx, active} x 9, count 0x999C): any Settlers in it (the selected unit
	-- 0xBD8E is the stack's lead unit, usually a garrison soldier when the Settlers were just produced)
	local n = s16(dosbox.readw(dg, 0x999C))
	if n <= 0 or n > 9 then return " site=-" end
	local useg, uoff = read_far(dg, 0x9EC2)
	local b, act, set = nil, {}, {}
	for k = 0, n - 1 do
		local idx = s16(dosbox.readw(dg, 0x999E + k * 4))
		local is_set = idx >= 0 and idx < 2000 and SETTLER_TYPES[dosbox.readb(useg, uoff + idx * 32 + 5)]
		act[#act + 1] = (dosbox.readw(dg, 0x999E + k * 4 + 2) ~= 0) and "1" or "0"     -- the slot's active flag (s_STACK.active)
		set[#set + 1] = is_set and "1" or "0"
		if is_set and not b then b = uoff + idx * 32 end
	end
	if not b then return " site=-" end
	local ux, uy, up = dosbox.readb(useg, b), dosbox.readb(useg, b + 1), dosbox.readb(useg, b + 2)
	local best, bx, by, bvx, bvy = best_visible_site(dg, up)
	if not best then return " site=-" end                               -- token: cell, square, distance, score, slot active flags, slot settler flags
	return string.format(" site=%d,%d,%d,%d,%d,%.0f,%s,%s", bvx, bvy, bx, by, cheb(ux, uy, bx, by), best, table.concat(act), table.concat(set))
end

-- Press map cell (c, r) of the overland view (left 0 / right 1). Powered by Claude.   /* CLAUDE */
local function press_cell(c, r, btn)
	if c < 0 or c > 11 or r < 0 or r > 9 then return false end
	dosbox.mouse_set((c * 20 + 10) / 320, (20 + r * 18 + 9) / 200)
	dosbox.mouse_button(btn, true)
	return true
end

-- Press field k of the last observation (left button 0 / right button 1); full-screen fields at (280,65). Powered by Claude.   /* CLAUDE */
local function press_field(k, btn)
	local f = last_fields[k]
	if not f then return false end
	if f.x1 <= 0 and f.y1 <= 0 and f.x2 >= 319 and f.y2 >= 199 then dosbox.mouse_set(280 / 320, 65 / 200)
	else dosbox.mouse_set(((f.x1 + f.x2) / 2) / 320, ((f.y1 + f.y2) / 2) / 200) end
	dosbox.mouse_button(btn, true)
	return true
end

dosbox.track_screen(true)
dosbox.log("mom-gym env online (port " .. PORT .. (NOWAIT and ", NOWAIT test mode)" or ")"))

local dgroup, first_dgroup, wzd_dgroup, exe = nil, nil, nil, nil
local snap_ready, bridge_open   = false, false
local overland_frames           = 0
local click_held                = false   -- a grid-click's button held into the next step
-- /* CLAUDE 2026-12-09 */ tick-aware timing: the bridge's observation tick is DOSBOX_LUA_TICK_MS emulated ms (dosbox.tick_ms, default
-- 100). HOLD, SKIP and SETTLE are given in emulated ms (DOSBOX_GYM_HOLD_MS 100, _SKIP_MS 1000, _SETTLE_MS 100) and converted to
-- ticks, so a 20 ms tick keeps the game-time semantics the 100 ms tick was measured with (1 / 10 / 2 ticks there). The old
-- tick-count variables (DOSBOX_GYM_HOLD / _SKIP / _SETTLE) still win when set.
local TICK_MS                   = tonumber(dosbox.tick_ms or 100)
local function ms_ticks(ms) return math.max(1, math.floor(ms / TICK_MS + 0.5)) end
local HOLD                      = tonumber(os.getenv("DOSBOX_GYM_HOLD") or ms_ticks(tonumber(os.getenv("DOSBOX_GYM_HOLD_MS") or "100")))   -- /* CLAUDE 2026-12-09 */ steps the button stays down
local click_left                = 0
local held_btn                  = 0       -- which button is held (0 left, 1 right)   /* CLAUDE */
local ff_on                     = false   -- /* CLAUDE */
local game_over                 = false   -- /* CLAUDE */ WIZARDS.EXE exited (defeat: Hall of Fame, or a resign): a second Borland DGROUP appeared
local game_dgroup               = nil     -- /* CLAUDE */ the DGROUP of the game process the snapshot was taken in
-- /* CLAUDE */ event-driven stepping (DOSBOX_GYM_SKIP=N, default 10): after an action the env runs up to N ticks
-- without asking the agent, and sends the next observation as soon as the visible field table changes (the game
-- reacted: a screen, popup or button set appeared) or N ticks passed. One step then is one decision, not one tick.
local SKIP      = tonumber(os.getenv("DOSBOX_GYM_SKIP") or ms_ticks(tonumber(os.getenv("DOSBOX_GYM_SKIP_MS") or "1000")))   -- /* CLAUDE 2026-12-09 */ ms form
local EXIT_ON_QUIT = (os.getenv("DOSBOX_GYM_KEEP") or "0") == "0"   -- /* CLAUDE */ DOSBox exits when the agent quits or vanishes (runner jobs)
local skip_left = 0                       -- ticks still allowed before the next observation
local last_sig  = nil                     -- field-table signature of the last observation sent
-- /* CLAUDE 2026-12-09 */ DOSBOX_GYM_SETTLE=N (default 2): after the field table changes, the observation waits until the new
-- table has been the same for N consecutive ticks. Measured on seed 700 (mom_play.py): a press sent on the first tick after a
-- screen change landed 16/30 and 18/30 times (hold 1 and 2); sent two ticks later, 30/30 at both holds. The button hold length
-- (DOSBOX_GYM_HOLD) was not the cause.
local SETTLE    = tonumber(os.getenv("DOSBOX_GYM_SETTLE") or (math.floor(tonumber(os.getenv("DOSBOX_GYM_SETTLE_MS") or "100") / TICK_MS) + 1))   -- /* CLAUDE 2026-12-09 */ ms form
if SETTLE <= HOLD then SETTLE = HOLD + 1 end   -- /* CLAUDE 2026-12-09 */ the button is always released before the observation goes out
dosbox.log(string.format("timing: tick %g ms, hold %d, skip %d, settle %d ticks", TICK_MS, HOLD, SKIP, SETTLE))
local settle_sig, settle_n = nil, 0
local function fields_sig()
	local list = read_fields(dgroup)
	local parts = {}
	for _, f in ipairs(list) do parts[#parts + 1] = string.format("%d,%d,%d,%d,%d,%d", f.x1, f.y1, f.x2, f.y2, f.t, f.hk) end
	local _, sid = dosbox.current_screen()
	return sid .. "|" .. table.concat(parts, ";")   -- includes hidden fields: a modal that registers only an Esc field still changes the signature
end

local function build_obs()
	local parts = {}
	for _, o in ipairs(SCALARS) do
		parts[#parts + 1] = string.format("%s=%d", o[1], s16(dosbox.readw(dgroup, o[2])))
	end
	for _, o in ipairs(RESOURCES) do
		parts[#parts + 1] = string.format("%s=%d", o[1], dosbox.readw(dgroup, HUMAN_BASE + o[2]))
	end
	local sname, sid = dosbox.current_screen()
	parts[#parts + 1] = string.format("screen=%d sname=%s", sid, tostring(sname):gsub("%s", "_"))   -- /* CLAUDE */ the name too: the recorder keys on it
	-- /* CLAUDE */ decision variables + the visible field table (the action space of this tick)
	parts[#parts + 1] = record_extra(dgroup):sub(2)
	local list, n = read_fields(dgroup)
	local pay = field_payloads(dgroup, list)
	parts[#parts + 1] = sel_unit_info(dgroup):sub(2)
	parts[#parts + 1] = site_info(dgroup):sub(2)                         -- /* CLAUDE 2026-12-11 */ settle macro: best visible site for a selected Settlers
	parts[#parts + 1] = site_vis_info(dgroup):sub(2)                     -- /* CLAUDE 2026-12-14 */ best visible site score (observation)
	last_fields = {}
	local fs, hidden, seen, nvis = {}, {}, {}, 0
	for i, f in ipairs(list) do
		if f.vis then
			nvis = nvis + 1
			if nvis <= MAXF then last_fields[nvis] = f; fs[#fs + 1] = string.format("%d,%d,%d,%d,%d,%d,%d", f.x1, f.y1, f.x2, f.y2, f.t, f.hk, pay[i]) end
		elseif f.hk ~= 0 and not seen[f.hk] then
			seen[f.hk] = true; hidden[#hidden + 1] = tostring(f.hk)   -- keyboard-only fields (the (500,500) block, Esc-only modals)
		end
	end
	parts[#parts + 1] = string.format("nvis=%d fields=%s hidden=%s cells=%s", nvis, table.concat(fs, ";"), table.concat(hidden, ","), map_cells(dgroup))
	return table.concat(parts, " ")
end

dosbox.on_frame(function()
	-- Find the game's DGROUP, then LOCK to WIZARDS.EXE's (globals always live there;
	-- MAGIC's old segment still passes the Borland check, so an unlocked latch grabs
	-- it and reads garbage). Same scheme as mom-record.lua.
	local ds = dosbox.get_reg("ds")
	if snap_ready then
		-- /* CLAUDE */ after the episode-start snapshot the game process is fixed: a DIFFERENT Borland DGROUP means WIZARDS.EXE
		-- exited (defeat -> Hall of Fame -> MAGIC.EXE). Its memory is not the game's: report defeated=1 until the agent resets.
		if not game_over and ds ~= game_dgroup and dgroup_ok(ds) then game_over = true; dosbox.log("game process exited (new DGROUP " .. string.format("%04X", ds) .. "): defeated") end
		dgroup = game_dgroup
	elseif wzd_dgroup then
		dgroup = wzd_dgroup
	elseif dgroup_ok(ds) then
		dgroup = ds
		if first_dgroup == nil then first_dgroup = ds; exe = "MGC"
		elseif ds ~= first_dgroup then exe = "WZD"; wzd_dgroup = ds end
	elseif dgroup and not dgroup_ok(dgroup) then
		dgroup = nil
	end

	-- Phase 1: reach the episode-start snapshot (needs a latched DGROUP to read state)
	if not snap_ready then
		if not dgroup then return end
		local _, sid = dosbox.current_screen()
		if NOWAIT or sid == OVERLAND_ID then
			overland_frames = overland_frames + 1
		else
			overland_frames = 0
		end
		if overland_frames >= (NOWAIT and 1 or STABLE_FRAMES) then
			if dosbox.save_state(0) then
				snap_ready = true; game_dgroup = dgroup
				dosbox.log("episode-start snapshot captured (slot 0)")
			end
		end
		return
	end

	-- Phase 2: open the bridge once, at the ready position (blocks until the agent connects)
	if not bridge_open then
		bridge_open = true
		if not dosbox.bridge_listen(PORT, tonumber(os.getenv("DOSBOX_GYM_LISTEN") or "300")) then
			dosbox.log("no agent connected within timeout; idling")
		end
	end
	if not dosbox.bridge_connected() then
		if EXIT_ON_QUIT and bridge_open then dosbox.exit() end   -- /* CLAUDE */ no agent came within DOSBOX_GYM_LISTEN: free the job slot
		return
	end

	-- Release a grid-click held from the previous step (the button was held one
	-- full step so MoM's INT-33 poll registers the click at the set position).
	-- /* CLAUDE 2026-12-09 */ DOSBOX_GYM_HOLD=N: the button stays down N steps (default 1 = the old behaviour). mom_play.py saw about
	-- one press in three dropped at hold 1 (Patrol, slot toggles); the autopilot's H.click uses hold 2 for overlapped icons.
	if click_held then
		click_left = (click_left or 1) - 1
		if click_left <= 0 then dosbox.mouse_button(held_btn, false); click_held = false; held_btn = 0 end
	end
	if FF and not ff_on then ff_on = true; dosbox.fast_forward(true); dosbox.log("fast-forward ON") end   -- /* CLAUDE */

	-- /* CLAUDE */ event-driven stepping: wait for the game to react to the last action (field table change) or SKIP ticks
	if skip_left > 0 then
		skip_left = skip_left - 1
		local sig = fields_sig()
		if sig == last_sig then return end
		if SETTLE > 1 then                                                  -- /* CLAUDE 2026-12-09 */ debounce the change (see SETTLE)
			if sig ~= settle_sig then settle_sig = sig; settle_n = 1; if skip_left > 0 then return end
			else settle_n = settle_n + 1; if settle_n < SETTLE and skip_left > 0 then return end end
		end
	end
	settle_sig, settle_n = nil, 0
	-- Phase 3: synchronous lockstep -- observe, act
	local obs
	if game_over then
		obs = "turn=-1 defeated=1 screen=-1 sname=? nvis=0 fields= hidden= cells= h_cities=0"   -- /* CLAUDE */ terminal line, no memory reads
		last_fields = {}
	else
		obs = build_obs()
		last_sig = fields_sig()
	end
	if not dosbox.bridge_send(obs) then return end
	local action = dosbox.bridge_recv(tonumber(os.getenv("DOSBOX_GYM_RECV") or "120000"))   -- /* CLAUDE */ ms to wait for the agent's action (training pauses)
	if action == nil then
		dosbox.log("agent gone (recv timeout/closed); closing bridge")
		dosbox.bridge_close()
		if EXIT_ON_QUIT then dosbox.exit() end   -- /* CLAUDE */ the runner's job ends with the agent
		bridge_open = false                       -- /* CLAUDE 2026-12-09 */ DOSBOX_GYM_KEEP=1: listen again for the next agent (mom_play.py restarts keep the game)
	elseif action == "reset" then
		if game_over then
			-- /* CLAUDE */ the game process exited: load_state would restore RAM but not DOSBox's host file handles (the
			-- overlay reads then fault and DOSBox drops into its debugger, which dumped gigabytes to the pty). Exit; the
			-- launcher respawns this environment on the same port and the agent reconnects.
			dosbox.log("reset after the game process exited: exiting for a respawn")
			dosbox.bridge_close(); dosbox.exit()
			return
		end
		dosbox.load_state(0)                 -- back to the episode-start snapshot
		skip_left = 0                        -- /* CLAUDE */
	elseif action == "quit" then
		dosbox.log("agent requested quit")
		dosbox.bridge_close()
		if EXIT_ON_QUIT then dosbox.exit() end   -- /* CLAUDE */
		bridge_open = false                       -- /* CLAUDE 2026-12-09 */ KEEP: re-listen
	elseif action:sub(1, 6) == "field:" or action:sub(1, 7) == "rfield:" then   -- /* CLAUDE */ press visible field k
		local btn = (action:sub(1, 1) == "r") and 1 or 0
		local k = tonumber(action:match(":(%d+)$") or "")
		if k and press_field(k, btn) then click_held = true; click_left = HOLD; held_btn = btn; skip_left = SKIP end   -- /* CLAUDE */ HOLD
	elseif action == "shot" then                                                -- /* CLAUDE */ diagnostic screenshot (captures dir)
		dosbox.screenshot(); dosbox.log("screenshot taken (agent request)")
	elseif action:sub(1, 6) == "mcell:" or action:sub(1, 7) == "rmcell:" then   -- /* CLAUDE */ press map cell c,r
		local btn = (action:sub(1, 1) == "r") and 1 or 0
		local c, r = action:match(":(%d+),(%d+)$")
		if c and press_cell(tonumber(c), tonumber(r), btn) then click_held = true; click_left = HOLD; held_btn = btn; skip_left = SKIP end   -- /* CLAUDE */ HOLD
	elseif action:sub(1, 4) == "key:" then                                      -- /* CLAUDE */ explicit key tap
		dosbox.tap_key(action:sub(5)); skip_left = SKIP
	elseif action:sub(1, 6) == "click:" then
		local xf, yf = action:match("click:([%-%d%.]+),([%-%d%.]+)")
		dosbox.mouse_set(tonumber(xf), tonumber(yf))  -- move cursor to the cell center
		dosbox.mouse_button(0, true)                  -- press; released next step
		click_held = true; click_left = HOLD           -- /* CLAUDE */ HOLD
	elseif action ~= "noop" then
		dosbox.tap_key(action)                        -- key-name action -> tap
	end
end)
