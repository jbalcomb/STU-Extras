-- probe-newgame.lua -- diagnostic: what WIZARDS.EXE shows when there is no SAVE9.GAM (main menu? New Game
-- screens?). Every 20 ticks: the screen name, the field table (rects + hotkeys) and a screenshot; no input
-- except Enter at tick 300 and Esc at 400 to see what they do. Exits at tick 500. Powered by Claude.
local tick, dg = 0, nil
local function s16(v) if v >= 0x8000 then return v - 0x10000 end return v end
local function dgroup_ok(ds)
	local t = {}
	for i = 0, 6 do t[#t + 1] = string.char(dosbox.readb(ds, 4 + i)) end
	return table.concat(t) == "Borland"
end
local last = nil
local function dump(tag)
	local foff, fseg = dosbox.readw(dg, 0xE8AC), dosbox.readw(dg, 0xE8AE)
	local n = dosbox.readw(dg, 0xE8A2)
	local sname, sid = dosbox.current_screen()
	local parts = {}
	if n >= 1 and n < 200 then
		for i = 1, n - 1 do
			local b = foff + i * 38
			local x1, y1, x2, y2 = s16(dosbox.readw(fseg, b)), s16(dosbox.readw(fseg, b + 2)), s16(dosbox.readw(fseg, b + 4)), s16(dosbox.readw(fseg, b + 6))
			local hk, t = dosbox.readw(fseg, b + 0x24), s16(dosbox.readw(fseg, b + 8))
			if x1 >= 0 and x2 > x1 and x2 <= 320 and y1 >= 0 and y2 > y1 and y2 <= 200 then
				parts[#parts + 1] = string.format("(%d,%d)-(%d,%d)t%dhk%d%s", x1, y1, x2, y2, t, hk, (hk >= 32 and hk < 127) and ("'" .. string.char(hk) .. "'") or "")
			end
		end
	end
	local sig = tostring(sname) .. "|" .. table.concat(parts, " ")
	if sig ~= last then
		dosbox.log(string.format("PROBE tick %d %s: screen=%s(%d) fields(%d)=%s", tick, tag, tostring(sname), sid, n, table.concat(parts, " ")))
		if dosbox.screenshot then dosbox.screenshot() end
		last = sig
	end
end
dosbox.track_screen(true)
dosbox.on_frame(function()
	tick = tick + 1
	if not dg then
		local ds = dosbox.get_reg("ds")
		if dgroup_ok(ds) then dg = ds; dosbox.log(string.format("PROBE tick %d: DGROUP found ds=%04X", tick, ds)) end
		if tick % 50 == 0 then
			local sname, sid = dosbox.current_screen()
			dosbox.log(string.format("PROBE tick %d: no DGROUP yet; ds=%04X screen=%s(%d)", tick, ds, tostring(sname), sid or -1))
			if dosbox.screenshot then dosbox.screenshot() end
		end
		if tick == 600 then dosbox.exit() end
		return
	end
	if tick % 20 == 0 then dump("poll") end
	if tick == 300 then dosbox.log("PROBE tick 300: key enter"); dosbox.tap_key("enter") end
	if tick == 400 then dosbox.log("PROBE tick 400: key esc"); dosbox.tap_key("esc") end
	if tick == 500 then dosbox.exit() end
end)
