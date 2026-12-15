-- bench-turns.lua -- time OG MoM turns in DOSBox.
--
-- Launch WIZARDS.EXE directly (the Continue path: it loads SAVE9.GAM and lands
-- on the overland), then keep pressing Next Turn and log the wall/CPU time
-- between changes of _turn. Pop-ups are dismissed blind (esc / enter / a
-- centre click) so the script does not depend on the screen tracker, which is
-- silent under core=dynamic (the CS:IP hook lives in core_normal only).
--
-- Output: "[LUA] [BENCH] ..." lines on stderr.
-- Env:    BENCH_TURNS (default 10), BENCH_TAP_FRAMES (default 10)

local TURN_OFF   = 0xBD90                          -- WZD DGROUP: _turn (int16)
local MAX_TURNS  = tonumber(os.getenv("BENCH_TURNS") or "10")
local TAP_EVERY  = tonumber(os.getenv("BENCH_TAP_FRAMES") or "10")
local OVERLAND   = 5

local function read_str(seg, off, n)
	local t = {}
	for i = 0, n - 1 do t[#t + 1] = string.char(dosbox.readb(seg, off + i)) end
	return table.concat(t)
end
local function dgroup_ok(ds) return read_str(ds, 0x0004, 7) == "Borland" end
local function s16(v) if v >= 0x8000 then return v - 0x10000 end return v end

dosbox.track_screen(true)
dosbox.log("[BENCH] bench-turns online; target " .. MAX_TURNS .. " turns")

local dgroup, frames      = nil, 0
local last_turn, t0, t_last = nil, nil, nil
local w0                  = nil
local turns_done, done    = 0, false
local cycle               = 0
local click_held          = false
local last_sid, sid_since = nil, 0
local n_tap_frame         = nil     -- frame of the most recent Next Turn tap
local last_change_frame   = 0       -- frame of the last _turn change
local last_action         = "none"  -- what the policy did last (logged on turn change)
local shots               = 0       -- screenshots taken while stalled
local STALL_FRAMES        = 140     -- ~2 s without a turn change = stalled

dosbox.on_frame(function()
	frames = frames + 1
	if click_held then dosbox.mouse_button(0, false); click_held = false end

	if not dgroup then
		local ds = dosbox.get_reg("ds")
		if dgroup_ok(ds) then
			dgroup = ds
			dosbox.log(string.format("[BENCH] DGROUP %04X latched at frame %d", ds, frames))
		end
		return
	end

	local sname, sid = dosbox.current_screen()
	if frames % 50 == 0 then
		dosbox.log(string.format("[BENCH] heartbeat tick=%d wall=%ds screen=%s turn=%d fields_count=%d",
			frames, os.time() - (w0 or os.time()), tostring(sname),
			dosbox.readw(dgroup, TURN_OFF), dosbox.readw(dgroup, 0xE8A2)))
	end
	if sid ~= last_sid then
		dosbox.log(string.format("[BENCH] screen %s(%d) at frame %d (prev held %d frames)",
			tostring(sname), sid, frames, frames - sid_since))
		last_sid, sid_since = sid, frames
	end

	local turn = dosbox.readw(dgroup, TURN_OFF)
	if last_turn == nil then
		if turn > 0 and turn < 5000 then
			last_turn, t0, w0 = turn, os.clock(), os.time()
			t_last = t0
			dosbox.log(string.format("[BENCH] start turn=%d frame=%d", turn, frames))
		end
		return
	end

	if turn ~= last_turn then
		local now = os.clock()
		turns_done = turns_done + 1
		dosbox.log(string.format("[BENCH] turn %d -> %d  dt=%.2fs  cum=%.2fs  tick=%d  ticks_since_next_turn=%s  via=%s",
			last_turn, turn, now - t_last, now - t0, frames,
			n_tap_frame and tostring(frames - n_tap_frame) or "?", last_action))
		last_turn, t_last = turn, now
		last_change_frame = frames
		if turns_done >= MAX_TURNS and not done then
			done = true
			dosbox.log(string.format("[BENCH] DONE %d turns: cpu=%.2fs wall=%ds -> %.2f s/turn",
				turns_done, now - t0, os.time() - w0, (now - t0) / turns_done))
		end
	end
	-- After the run is done, or when stalled (no turn change for STALL_FRAMES),
	-- take a screenshot every 20 ticks (up to 6) so the screen can be seen.
	if ((done and turns_done > 0) or (last_change_frame > 0 and frames - last_change_frame >= STALL_FRAMES))
	   and frames % 20 == 0 and shots < 6 and dosbox.screenshot then
		shots = shots + 1
		dosbox.screenshot()
		dosbox.log(string.format("[BENCH] screenshot #%d at tick %d (turn %d, screen %s, fields_count=%d)",
			shots, frames, last_turn, tostring(sname), dosbox.readw(dgroup, 0xE8A2)))
		if shots == 1 then
			-- Dump the game's own input-field table: what is clickable right now.
			-- p_fields is a far pointer at WZD dseg:E8AC (Fields.c:73); records are
			-- 38 bytes: x1,y1,x2,y2 @0..6, type @8, hotkey @0x24 (Fields.h).
			local fseg, foff = dosbox.readw(dgroup, 0xE8AE), dosbox.readw(dgroup, 0xE8AC)
			local n = dosbox.readw(dgroup, 0xE8A2)
			dosbox.log(string.format("[BENCH] fields: p_fields=%04X:%04X count=%d", fseg, foff, n))
			for i = 0, math.min(n, 80) - 1 do
				local b = foff + i * 38
				local hk = dosbox.readw(fseg, b + 0x24)
				dosbox.log(string.format("[BENCH]  field %2d: (%3d,%3d)-(%3d,%3d) type=%d hotkey=%d%s", i,
					s16(dosbox.readw(fseg, b)), s16(dosbox.readw(fseg, b + 2)),
					s16(dosbox.readw(fseg, b + 4)), s16(dosbox.readw(fseg, b + 6)),
					s16(dosbox.readw(fseg, b + 8)), hk,
					(hk >= 32 and hk < 127) and (" '" .. string.char(hk) .. "'") or ""))
			end
		end
	end

	if done then return end

	if frames % TAP_EVERY == 0 then
		-- Field-driven policy: read the game's own input-field table and act on
		-- what it offers (the same table a human's clicks are matched against).
		local fseg, foff = dosbox.readw(dgroup, 0xE8AE), dosbox.readw(dgroup, 0xE8AC)
		local n = dosbox.readw(dgroup, 0xE8A2)
		local next_turn, has_done, combat_auto, overland_menu = nil, false, false, false
		local first_region, first_button = nil, nil
		if n > 0 and n < 200 then
			for i = 1, n - 1 do
				local b = foff + i * 38
				local x1, y1 = s16(dosbox.readw(fseg, b)), s16(dosbox.readw(fseg, b + 2))
				local x2, y2 = s16(dosbox.readw(fseg, b + 4)), s16(dosbox.readw(fseg, b + 6))
				local ft, hk = s16(dosbox.readw(fseg, b + 8)), dosbox.readw(fseg, b + 0x24)
				local visible = x1 >= 0 and x2 > x1 and x2 <= 320 and y1 >= 0 and y2 > y1 and y2 <= 200
				if visible then
					local c = { (x1 + x2) / 2, (y1 + y2) / 2 }
					if x1 >= 279 and x1 <= 282 and y1 >= 185 and y1 <= 188 then next_turn = c end -- Next Turn slot
					if ft == 0 and hk == 68 then has_done = true end                 -- 'D' Done button
					if ft == 0 and hk == 65 and y1 > 160 then combat_auto = true end  -- 'A' Auto (combat panel)
					if ft == 0 and hk == 71 and y1 < 16 then overland_menu = true end -- 'G' Game (overland menu row)
					if ft == 7 and not first_region and (x2 - x1) >= 40 and (y2 - y1) >= 20 and (y2 - y1) < 100 then
						first_region = c                                            -- a choice region (e.g. research pick)
					end
					if ft == 0 and not first_button then first_button = c end
				end
			end
		end
		local function click(c, what)
			dosbox.mouse_set(c[1] / 320, c[2] / 200)
			dosbox.mouse_button(0, true); click_held = true
			last_action = what
		end
		if combat_auto then
			dosbox.tap_key("a"); last_action = "key a (Auto combat)"
		elseif next_turn then
			click(next_turn, "click NextTurn"); n_tap_frame = frames
		elseif overland_menu and has_done then
			dosbox.tap_key("d"); last_action = "key d (Done)"
		elseif not overland_menu and first_region then
			click(first_region, "click first region")
		elseif not overland_menu and first_button then
			click(first_button, "click first button")
		else
			-- no overland buttons (dialog up, or no field table yet): cycle dismissals
			cycle = (cycle + 1) % 4
			last_action = "dismiss cycle " .. cycle
			if cycle == 0 then dosbox.tap_key("n"); n_tap_frame = frames
			elseif cycle == 1 then dosbox.tap_key("esc")
			elseif cycle == 2 then dosbox.tap_key("enter")
			else
				dosbox.mouse_set(0.5, 0.5)
				dosbox.mouse_button(0, true)
				click_held = true
			end
		end
	end
end)
