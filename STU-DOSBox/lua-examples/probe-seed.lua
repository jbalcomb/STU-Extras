-- probe-seed.lua -- diagnostic: watch WIZARDS.EXE's random_seed during startup
-- and check the code bytes the OG_FORCE_SEED fast-path hook keys on.
--   random_seed: WZD DGROUP 0x7846 (4 bytes)
--   Randomize() final seed store: seg022 IDA 0x1D4DE + 0x00D1, bytes A3 48 78
--   base_offset = runtime DGROUP linear - IDA DGROUP linear (0x36AA0)
local dg, tick, last = nil, 0, nil
local function dgroup_ok(ds)
	local t = {}
	for i = 0, 6 do t[#t + 1] = string.char(dosbox.readb(ds, 4 + i)) end
	return table.concat(t) == "Borland"
end
dosbox.on_frame(function()
	tick = tick + 1
	if not dg then
		local ds = dosbox.get_reg("ds")
		if dgroup_ok(ds) then
			dg = ds
			local base = dg * 16 - 0x36AA0
			local store = 0x1D5AF + base
			-- scan from the Randomize entry (IDA 0x1D57D) for the A3 48 78 store
			local entry = 0x1D57D + base
			for off = -0x40, 0x100 do
				local l = entry + off
				if dosbox.read_phys_b(l) == 0xA3 and dosbox.read_phys_b(l + 1) == 0x48 and dosbox.read_phys_b(l + 2) == 0x78 then
					dosbox.log(string.format("[PROBE] A3 48 78 found at lin=0x%05X = Randomize entry %+d (IDA 0x%05X)", l, off, l - base))
				end
			end
			dosbox.log(string.format("[PROBE] DGROUP %04X at tick %d; base_offset=%d; Randomize store lin=0x%05X bytes=%02X %02X %02X (want A3 48 78); seg022 runtime seg=%04X",
				dg, tick, base, store, dosbox.read_phys_b(store), dosbox.read_phys_b(store + 1), dosbox.read_phys_b(store + 2),
				math.floor((0x1D4DE + base) / 16)))
		end
		return
	end
	local seed = dosbox.readw(dg, 0x7846) + 65536 * dosbox.readw(dg, 0x7848)
	if seed ~= last then
		dosbox.log(string.format("[PROBE] tick %d: random_seed=0x%08X turn=%d", tick, seed, dosbox.readw(dg, 0xBD90)))
		last = seed
	end
	if tick >= 80 then dosbox.exit() end
end)
