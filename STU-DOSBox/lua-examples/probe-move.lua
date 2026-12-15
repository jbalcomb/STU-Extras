-- probe-move.lua -- diagnostic: how does the overland move a selected unit?
-- Load a save where the capital holds a settler (og_style16 turn_033: capital at
-- world (20,23), view origin map_x/map_y at BD8A/BD88, stack of 4 incl. a settler).
-- Try: deselect escort icons, left-click a tile 3 east, right-click it, and read
-- the settler's position after each.
local tick, dg = 0, nil
local function s16(v) if v >= 0x8000 then return v - 0x10000 end return v end
local function dgroup_ok(ds)
	local t = {}
	for i = 0, 6 do t[#t + 1] = string.char(dosbox.readb(ds, 4 + i)) end
	return table.concat(t) == "Borland"
end
local SETTLER = { [111] = true }
local function units_at_capital()
	local off, seg = dosbox.readw(dg, 0x9EC2), dosbox.readw(dg, 0x9EC4)
	local n = dosbox.readw(dg, 0xBD92)
	local out = {}
	for i = 0, n - 1 do
		local b = off + i * 32
		if dosbox.readb(seg, b + 3) == 0 then
			out[#out + 1] = string.format("u%d t%d@(%d,%d)m%d", i, dosbox.readb(seg, b + 5), dosbox.readb(seg, b), dosbox.readb(seg, b + 1), s16(dosbox.readb(seg, b + 8)))
		end
	end
	return table.concat(out, " ")
end
local function tile(tx, ty)
	local gx, gy = s16(dosbox.readw(dg, 0xBD8A)), s16(dosbox.readw(dg, 0xBD88))
	return ((tx - gx) % 60) * 20 + 10, 20 + (ty - gy) * 18 + 9
end
local held = 0
local function press(btn, x, y, ticks) dosbox.mouse_set(x / 320, y / 200); dosbox.mouse_button(btn, true); held = ticks or 1 end
local plan = {
	{ at = 30,  what = "state",                        do_ = function() end },
	{ at = 35,  what = "click icon 1 (256,91)",       do_ = function() press(0, 256, 91) end },
	{ at = 45,  what = "click icon 2 (279,91)",       do_ = function() press(0, 279, 91) end },
	{ at = 55,  what = "click icon 3 (302,91)",       do_ = function() press(0, 302, 91) end },
	{ at = 65,  what = "LEFT click tile +3 east",      do_ = function() local x, y = tile(23, 23); press(0, x, y) end },
	{ at = 85,  what = "RIGHT click tile +3 east",     do_ = function() local x, y = tile(23, 23); press(1, x, y) end },
	{ at = 105, what = "LEFT click tile +1 east",      do_ = function() local x, y = tile(21, 23); press(0, x, y) end },
	{ at = 125, what = "LEFT click tile +1 east held 5", do_ = function() local x, y = tile(21, 23); press(0, x, y, 5) end },
	{ at = 145, what = "exit",                         do_ = function() dosbox.exit() end },
}
dosbox.track_screen(true)
dosbox.on_frame(function()
	tick = tick + 1
	if held > 0 then held = held - 1; if held == 0 then dosbox.mouse_button(0, false); dosbox.mouse_button(1, false) end end
	if not dg then
		local ds = dosbox.get_reg("ds")
		if dgroup_ok(ds) then dg = ds end
		return
	end
	for _, p in ipairs(plan) do
		if tick == p.at then
			dosbox.log(string.format("[PROBE] tick %d: %s | before: fields=%d sel=%d units: %s", tick, p.what,
				dosbox.readw(dg, 0xE8A2), s16(dosbox.readw(dg, 0xBD8E)), units_at_capital()))
			p.do_()
		elseif tick == p.at + 9 then
			local sname, sid = dosbox.current_screen()
			dosbox.log(string.format("[PROBE] tick %d: after '%s': fields=%d screen=%s sel=%d units: %s", tick, p.what,
				dosbox.readw(dg, 0xE8A2), tostring(sname), s16(dosbox.readw(dg, 0xBD8E)), units_at_capital()))
			if dosbox.screenshot then dosbox.screenshot() end
		end
	end
end)
