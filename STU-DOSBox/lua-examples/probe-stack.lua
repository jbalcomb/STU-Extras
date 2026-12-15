-- probe-stack.lua -- diagnostic: locate _unit_stack (s_STACK {unit_idx, active} x 9)
-- near _unit_stack_count (DGROUP 999C) and watch `active` flip on unit-window
-- icon clicks. Load og_style16 turn_033 (capital stack: units 0, 5, 33, 42).
local tick, dg, base = 0, nil, nil
local function s16(v) if v >= 0x8000 then return v - 0x10000 end return v end
local function dgroup_ok(ds)
	local t = {}
	for i = 0, 6 do t[#t + 1] = string.char(dosbox.readb(ds, 4 + i)) end
	return table.concat(t) == "Borland"
end
local function stack_str(b)
	local n = s16(dosbox.readw(dg, 0x999C))
	local t = {}
	for i = 0, math.min(n, 9) - 1 do
		t[#t + 1] = string.format("[%d]=u%d/a%d", i, s16(dosbox.readw(dg, b + i * 4)), s16(dosbox.readw(dg, b + i * 4 + 2)))
	end
	return string.format("count=%d %s", n, table.concat(t, " "))
end
local held = 0
local function press(x, y) dosbox.mouse_set(x / 320, y / 200); dosbox.mouse_button(0, true); held = 1 end
dosbox.on_frame(function()
	tick = tick + 1
	if held > 0 then held = held - 1; if held == 0 then dosbox.mouse_button(0, false) end end
	if not dg then
		local ds = dosbox.get_reg("ds"); if dgroup_ok(ds) then dg = ds end; return
	end
	if tick == 30 then
		-- find the base: a 4-byte-record run whose unit_idx values are {0,5,33,42}
		for cand = 0x9940, 0x99E0, 2 do
			local seen, ok = {}, true
			for i = 0, 3 do
				local u, a = s16(dosbox.readw(dg, cand + i * 4)), s16(dosbox.readw(dg, cand + i * 4 + 2))
				if not (u == 0 or u == 5 or u == 33 or u == 42) or (a ~= 0 and a ~= 1) then ok = false end
				seen[u] = true
			end
			if ok and seen[0] and seen[5] and seen[33] and seen[42] then
				base = cand; dosbox.log(string.format("[PROBE] _unit_stack base = %04X: %s", cand, stack_str(cand)))
			end
		end
		if not base then dosbox.log("[PROBE] base not found near 999C") ; dosbox.exit() end
	elseif base and tick == 40 then dosbox.log("[PROBE] click icon 1"); press(256, 91)
	elseif base and tick == 48 then dosbox.log("[PROBE] after icon 1: " .. stack_str(base))
	elseif base and tick == 55 then dosbox.log("[PROBE] click icon 2"); press(279, 91)
	elseif base and tick == 63 then dosbox.log("[PROBE] after icon 2: " .. stack_str(base))
	elseif base and tick == 70 then dosbox.log("[PROBE] click icon 3"); press(302, 91)
	elseif base and tick == 78 then dosbox.log("[PROBE] after icon 3: " .. stack_str(base))
	elseif base and tick == 85 then dosbox.log("[PROBE] click icon 4 (row 2, col 1)"); press(256, 120)
	elseif base and tick == 93 then dosbox.log("[PROBE] after icon 4: " .. stack_str(base)); if dosbox.screenshot then dosbox.screenshot() end
	elseif tick == 100 then dosbox.exit()
	end
end)
