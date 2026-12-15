
## Dynamic core hook (2026-12-02)

`src/cpu/core_dynrec.cpp` calls `OG_DynBlockHook(cs, ip)` (defined in `src/misc/og_sort_trace.h`,
compiled into core_normal.cpp) at every block dispatch. It binds the active EXE on DS changes, feeds
the screen tracker with function entries (block starts), and pins `random_seed` (WZD DS:7846) by
overwriting it on its first two changes after WIZARDS.EXE binds (the two startup Randomize() calls;
`OG_DYN_SEED_PINS` overrides the count). x86-64 builds use dynrec; the same hook is also wired into
core_dyn_x86.cpp for 32-bit builds. Measured: 60 turns of the autopilot in 9-10 s on core=dynamic vs
68 s on core=normal, two pinned dynamic runs identical turn for turn.
