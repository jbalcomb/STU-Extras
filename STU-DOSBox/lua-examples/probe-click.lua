-- probe-click.lua -- diagnostic: which click opens the City screen from the
-- idle overland (no unit selected)?  Start save: a fresh seed-201 game
-- (capital at world (20,23); view origin map_x/map_y at BD8A/BD88).
-- Sequence: Enter (name prompt) -> d (unit done) -> wait -> experiments.
local tick, dg, step, t_step = 0, nil, 0, 0
local function s16(v) if v >= 0x8000 then return v - 0x10000 end return v end
local function dgroup_ok(ds)
	local t = {}
	for i = 0, 6 do t[#t + 1] = string.char(dosbox.readb(ds, 4 + i)) end
	return table.concat(t) == "Borland"
end
local function fields() return dosbox.readw(dg, 0xE8A2) end
local function city_xy()
	local gx, gy = s16(dosbox.readw(dg, 0xBD8A)), s16(dosbox.readw(dg, 0xBD88))
	return ((20 - gx) % 60) * 20 + 10, 20 + (23 - gy) * 18 + 9
end
local held = 0
local plan = {
	{ at = 20,  do_ = function() dosbox.tap_key("enter") end, what = "enter (name prompt)" },
	{ at = 30,  do_ = function() dosbox.tap_key("d") end,     what = "d (unit done)" },
	{ at = 45,  do_ = function() local x, y = city_xy(); dosbox.mouse_set(x / 320, y / 200); dosbox.mouse_button(0, true); held = 1 end, what = "left click city, 1 tick" },
	{ at = 65,  do_ = function() dosbox.tap_key("esc") end,   what = "esc (reset)" },
	{ at = 80,  do_ = function() local x, y = city_xy(); dosbox.mouse_set(x / 320, y / 200); dosbox.mouse_button(0, true); held = 4 end, what = "left click city, held 4 ticks" },
	{ at = 100, do_ = function() dosbox.tap_key("esc") end,   what = "esc (reset)" },
	{ at = 115, do_ = function() local x, y = city_xy(); dosbox.mouse_set(x / 320, y / 200); dosbox.mouse_button(1, true); held = 1 end, what = "right click city, 1 tick" },
	{ at = 135, do_ = function() dosbox.tap_key("esc") end,   what = "esc (reset)" },
	{ at = 150, do_ = function() local x, y = city_xy(); dosbox.mouse_set(x / 320, y / 200); dosbox.mouse_button(0, true); dosbox.mouse_button(0, false); dosbox.mouse_button(0, true); held = 1 end, what = "double left click city" },
	{ at = 170, do_ = function() dosbox.tap_key("esc") end,   what = "esc (reset)" },
	{ at = 185, do_ = function() dosbox.mouse_set(130 / 320, 119 / 200) end, what = "move only to (130,119)" },
	{ at = 195, do_ = function() dosbox.mouse_button(0, true); held = 2 end, what = "press after hover, 2 ticks" },
	{ at = 215, do_ = function() dosbox.exit() end, what = "exit" },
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
			local x, y = city_xy()
			dosbox.log(string.format("[PROBE] tick %d: %s  (city screen pos %d,%d; fields before=%d)", tick, p.what, x, y, fields()))
			p.do_()
		elseif tick == p.at + 8 then
			local sname, sid = dosbox.current_screen()
			dosbox.log(string.format("[PROBE] tick %d: after '%s': fields=%d screen=%s(%d)", tick, p.what, fields(), tostring(sname), sid))
			if dosbox.screenshot then dosbox.screenshot() end
		end
	end
end)
