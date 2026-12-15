-- probe-lairs.lua -- diagnostic: what surrounds the human capital in a start save. Dumps every lair
-- (with intact flag and type), node and tower within 6 tiles of the capital, and the terrain code of
-- the 13x13 square around it, from the OG's own tables (same offsets as og-autopilot.lua).
-- Boss (2026-12-03): lairs are not allowed that close to a starting city; where did the volcano come
-- from? Run: OG_LUA=$PWD/lua-examples/probe-lairs.lua ./run-og-games.sh --save X.GAM --turns 1 ...
-- Powered by Claude.
local tick, dg = 0, nil
local OFF = { cities_ptr = 0x9CBC, city_size = 114, city_owner = 0x12, cities_n = 0xBD94,
              lairs_ptr = 0x9CC0, lair_size = 24, lairs_n = 102, nodes_ptr = 0x9CCC, node_size = 48, nodes_n = 30,
              towers_ptr = 0x9CC4, tower_size = 4, towers_n = 6, world_maps = 0x9CDC }
local function s16(v) if v >= 0x8000 then return v - 0x10000 end return v end
local function dgroup_ok(ds)
	local t = {}
	for i = 0, 6 do t[#t + 1] = string.char(dosbox.readb(ds, 4 + i)) end
	return table.concat(t) == "Borland"
end
local function read_far(seg, off) return dosbox.readw(seg, off + 2), dosbox.readw(seg, off) end
local function cheb(ax, ay, bx, by) local dx = math.abs(ax - bx); dx = math.min(dx, 60 - dx); return math.max(dx, math.abs(ay - by)) end
local function dump()
	local seg, off = read_far(dg, OFF.cities_ptr)
	local n = dosbox.readw(dg, OFF.cities_n)
	local cx, cy, cp = nil, nil, 0
	for i = 0, n - 1 do
		local c = off + i * OFF.city_size
		if dosbox.readb(seg, c + OFF.city_owner) == 0 then cx, cy, cp = dosbox.readb(seg, c + 0x0F), dosbox.readb(seg, c + 0x10), dosbox.readb(seg, c + 0x11); break end
	end
	if not cx then dosbox.log("PROBE no human city"); return end
	dosbox.log(string.format("PROBE capital at (%d,%d,%d); cities=%d", cx, cy, cp, n))
	seg, off = read_far(dg, OFF.lairs_ptr)
	for i = 0, OFF.lairs_n - 1 do
		local r = off + i * OFF.lair_size
		local x, y, p = dosbox.readb(seg, r), dosbox.readb(seg, r + 1), dosbox.readb(seg, r + 2)
		if p == cp and cheb(x, y, cx, cy) <= 6 then
			dosbox.log(string.format("PROBE lair %d at (%d,%d) d=%d intact=%d type=%d bytes=%s", i, x, y, cheb(x, y, cx, cy), dosbox.readb(seg, r + 3), dosbox.readb(seg, r + 4),
				(function() local b = {} for k = 0, 23 do b[#b + 1] = string.format("%02X", dosbox.readb(seg, r + k)) end return table.concat(b, " ") end)()))
		end
	end
	seg, off = read_far(dg, OFF.nodes_ptr)
	for i = 0, OFF.nodes_n - 1 do
		local r = off + i * OFF.node_size
		local x, y, p = dosbox.readb(seg, r), dosbox.readb(seg, r + 1), dosbox.readb(seg, r + 2)
		if p == cp and cheb(x, y, cx, cy) <= 6 then dosbox.log(string.format("PROBE node %d at (%d,%d) d=%d", i, x, y, cheb(x, y, cx, cy))) end
	end
	seg, off = read_far(dg, OFF.towers_ptr)
	for i = 0, OFF.towers_n - 1 do
		local r = off + i * OFF.tower_size
		local x, y = dosbox.readb(seg, r), dosbox.readb(seg, r + 1)
		if cheb(x, y, cx, cy) <= 6 then dosbox.log(string.format("PROBE tower %d at (%d,%d) d=%d", i, x, y, cheb(x, y, cx, cy))) end
	end
	-- Boss (2026-12-04): lairs and nodes spawn monsters, neutral cities spawn raiders; count the sources by radius
	local counts = {}
	for _, r in ipairs({ 3, 4, 5, 6, 8 }) do counts[r] = { lair = 0, node = 0, tower = 0, neutral = 0, wizard = 0 } end
	seg, off = read_far(dg, OFF.lairs_ptr)
	for i = 0, OFF.lairs_n - 1 do
		local r = off + i * OFF.lair_size
		local x, y, p, intact, t = dosbox.readb(seg, r), dosbox.readb(seg, r + 1), dosbox.readb(seg, r + 2), dosbox.readb(seg, r + 3), dosbox.readb(seg, r + 4)
		if p == cp and intact ~= 0 then
			local d = cheb(x, y, cx, cy)
			for _, rr in ipairs({ 3, 4, 5, 6, 8 }) do
				if d <= rr then
					if t == 0 then counts[rr].tower = counts[rr].tower + 1 elseif t <= 3 then counts[rr].node = counts[rr].node + 1 else counts[rr].lair = counts[rr].lair + 1 end
				end
			end
		end
	end
	seg, off = read_far(dg, OFF.cities_ptr)
	for i = 0, n - 1 do
		local c = off + i * OFF.city_size
		if dosbox.readb(seg, c + 0x11) == cp then
			local o = dosbox.readb(seg, c + OFF.city_owner)
			local d = cheb(dosbox.readb(seg, c + 0x0F), dosbox.readb(seg, c + 0x10), cx, cy)
			for _, rr in ipairs({ 3, 4, 5, 6, 8 }) do
				if d <= rr and d > 0 then
					if o >= 5 then counts[rr].neutral = counts[rr].neutral + 1 elseif o ~= 0 then counts[rr].wizard = counts[rr].wizard + 1 end
				end
			end
		end
	end
	for _, rr in ipairs({ 3, 4, 5, 6, 8 }) do
		local c = counts[rr]
		dosbox.log(string.format("PROBE counts r=%d lairs=%d nodes=%d towers=%d neutral=%d wizard=%d", rr, c.lair, c.node, c.tower, c.neutral, c.wizard))
	end
	local mseg, moff = read_far(dg, OFF.world_maps)
	for dy = -6, 6 do
		local row = {}
		for dx = -6, 6 do
			local x, y = (cx + dx) % 60, cy + dy
			if y >= 0 and y <= 39 then
				local v = dosbox.readw(mseg, moff + ((cp * 40 + y) * 60 + x) * 2)
				row[#row + 1] = string.format("%4d", v % 762)
			else row[#row + 1] = "   -" end
		end
		dosbox.log(string.format("PROBE terrain y=%2d: %s", cy + dy, table.concat(row, " ")))
	end
end
dosbox.on_frame(function()
	tick = tick + 1
	if not dg then
		local ds = dosbox.get_reg("ds")
		if dgroup_ok(ds) then dg = ds end
		return
	end
	if tick == 20 then dosbox.tap_key("enter") end
	if tick == 40 then dump() end
	if tick == 50 then dosbox.exit() end
end)
