-- probe-menu.lua -- catalogue the Overland menu bar: click each top-bar button, dump the field table in the
-- signatures.log format (plus a screenshot), then Esc / a side-panel click to close it, dump again. Start from
-- a fresh --newgame save (turn 0, city-name prompt). Runner: OG_LUA=lua-examples/probe-menu.lua. Powered by Claude.   /* CLAUDE */
local tick, dg, held, turn0 = 0, nil, 0, nil
local function s16(v) if v >= 0x8000 then return v - 0x10000 end return v end
local function dgroup_ok(ds) local t = {} for i = 0, 6 do t[#t + 1] = string.char(dosbox.readb(ds, 4 + i)) end return table.concat(t) == "Borland" end
local function dump(what)
	local foff, fseg = dosbox.readw(dg, 0xE8AC), dosbox.readw(dg, 0xE8AE)   -- far ptr p_fields: offset, segment
	local n = dosbox.readw(dg, 0xE8A2)
	local sname, sid = dosbox.current_screen()
	dosbox.log(string.format("# tick=%d turn=%d screen=%s(%s) fields=%d action=probe %s", tick, dosbox.readw(dg, 0xBD90), tostring(sname), tostring(sid), n, what))
	if n >= 1 and n < 200 then
		for i = 1, n - 1 do
			local b = foff + i * 38
			dosbox.log(string.format("  (%3d,%3d)-(%3d,%3d) type=%2d hotkey=%3d", s16(dosbox.readw(fseg, b)), s16(dosbox.readw(fseg, b + 2)),
				s16(dosbox.readw(fseg, b + 4)), s16(dosbox.readw(fseg, b + 6)), s16(dosbox.readw(fseg, b + 8)), dosbox.readw(fseg, b + 0x24)))
		end
	end
	if dosbox.screenshot then dosbox.screenshot() end
end
local function press(x, y, btn) dosbox.mouse_set(x / 320, y / 200); dosbox.mouse_button(btn or 0, true); held = 1 end
local MENUS = { { "Game", 26 }, { "Spells", 67 }, { "Armies", 113 }, { "bar4", 161 }, { "Magic", 204 }, { "Info", 247 }, { "Plane", 291 } }
local plan = {
	{ at = 20, f = function() dosbox.tap_key("enter") end },
	{ at = 30, f = function() dosbox.tap_key("d") end },
	{ at = 40, f = function() dump("idle overland") end },
}
local T = 50
for _, m in ipairs(MENUS) do
	local name, x = m[1], m[2]
	plan[#plan + 1] = { at = T,      f = function() press(x, 9) end }
	plan[#plan + 1] = { at = T + 8,  f = function() dump("after click " .. name .. " (" .. x .. ",9)") end }
	plan[#plan + 1] = { at = T + 14, f = function() dosbox.tap_key("esc") end }
	plan[#plan + 1] = { at = T + 20, f = function() dump("after esc (" .. name .. ")") end }
	plan[#plan + 1] = { at = T + 26, f = function() press(280, 65) end }
	plan[#plan + 1] = { at = T + 32, f = function() dump("after side-panel click (" .. name .. ")") end }
	T = T + 40
end
plan[#plan + 1] = { at = T, f = function() dosbox.log("probe done"); dosbox.exit() end }
dosbox.track_screen(true)
dosbox.on_frame(function()
	tick = tick + 1
	if held > 0 then held = held - 1; if held == 0 then dosbox.mouse_button(0, false); dosbox.mouse_button(1, false) end end
	if not dg then
		local ds = dosbox.get_reg("ds")
		if dgroup_ok(ds) then dg = ds; dosbox.log("DGROUP " .. string.format("%04X", ds)) end
		return
	end
	for _, p in ipairs(plan) do if p.at == tick then p.f() end end
end)
