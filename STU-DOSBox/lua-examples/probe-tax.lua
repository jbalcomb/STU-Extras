-- probe-tax.lua -- diagnostic: the human wizard's tax rate (s_WIZARD.tax_rate, +0x58) and the
-- Advisors -> Tax Collector screen (Boss 2026-12-03: "click the advisors button, then click tax
-- rate, and see for yourself"). Dumps the field table at each stage and takes screenshots.
-- Powered by Claude.
local tick, dg = 0, nil
local function s16(v) if v >= 0x8000 then return v - 0x10000 end return v end
local function dgroup_ok(ds)
	local t = {}
	for i = 0, 6 do t[#t + 1] = string.char(dosbox.readb(ds, 4 + i)) end
	return table.concat(t) == "Borland"
end
local function tax() return dosbox.readw(dg, 0x9ECA + 0x58), s16(dosbox.readw(dg, 0x9ECA + 0x356)) end
local function dump_fields(tag)
	local foff, fseg = dosbox.readw(dg, 0xE8AC), dosbox.readw(dg, 0xE8AE)
	local n = dosbox.readw(dg, 0xE8A2)
	local sname, sid = dosbox.current_screen()
	local parts = {}
	if n >= 1 and n < 200 then
		for i = 1, n - 1 do
			local b = foff + i * 38
			local x1, y1, x2, y2 = s16(dosbox.readw(fseg, b)), s16(dosbox.readw(fseg, b + 2)), s16(dosbox.readw(fseg, b + 4)), s16(dosbox.readw(fseg, b + 6))
			local hk = dosbox.readw(fseg, b + 0x24)
			if x1 >= 0 and x2 > x1 and x2 <= 320 and y1 >= 0 and y2 > y1 and y2 <= 200 then
				parts[#parts + 1] = string.format("(%d,%d)-(%d,%d)hk%d%s", x1, y1, x2, y2, hk, (hk >= 32 and hk < 127) and ("'" .. string.char(hk) .. "'") or "")
			end
		end
	end
	local t, g = tax()
	dosbox.log(string.format("PROBE tick %d %s: screen=%s(%d) tax_rate=%d gold=%d fields(%d)=%s", tick, tag, tostring(sname), sid, t, g, n, table.concat(parts, " ")))
	if dosbox.screenshot then dosbox.screenshot() end
end
local plan = {
	{ at = 20,  what = "enter (name prompt)", do_ = function() dosbox.tap_key("enter") end },
	{ at = 30,  what = "d (unit done)",       do_ = function() dosbox.tap_key("d") end },
	{ at = 45,  what = "main screen",         do_ = function() dump_fields("main") end },
	{ at = 55,  what = "key i (Info/Advisors)", do_ = function() dosbox.tap_key("i") end },
	{ at = 65,  what = "after i",             do_ = function() dump_fields("after i") end },
	{ at = 75,  what = "esc",                 do_ = function() dosbox.tap_key("esc") end },
	{ at = 90,  what = "key f7 (Tax Collector?)", do_ = function() dosbox.tap_key("f7") end },
	{ at = 100, what = "after f7",            do_ = function() dump_fields("after f7") end },
	{ at = 110, what = "esc",                 do_ = function() dosbox.tap_key("esc") end },
	{ at = 120, what = "main again",          do_ = function() dump_fields("main again") end },
	{ at = 130, what = "exit",                do_ = function() dosbox.exit() end },
}
dosbox.track_screen(true)
dosbox.on_frame(function()
	tick = tick + 1
	if not dg then
		local ds = dosbox.get_reg("ds")
		if dgroup_ok(ds) then dg = ds end
		return
	end
	for _, p in ipairs(plan) do
		if tick == p.at then dosbox.log(string.format("PROBE tick %d: %s", tick, p.what)); p.do_() end
	end
end)
