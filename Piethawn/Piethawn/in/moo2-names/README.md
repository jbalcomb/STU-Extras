# Names from MoO2's debug symbols

Built by Piethawn `function_mesh/moo2_names.py` (2026-11-27; ReMoM counterparts table, keyed by procedure id,
2026-12-02; descendant pairs, `function_mesh/moo2_lineage.py`, 2026-12-07), for name rule 2: MoO2 debug-symbol names
for ORION2, and for every MoM and MoO1 function in the same lineage as a routine of MoO2's SimTex shared library
(WLIBS: the `F:\WLIBS\...` and `E:\WLIBS\...` C modules, and the assembly modules in the same library folders,
`animate\shear.asm`, `timer\timer.asm`, ...). Rebuild with `.venv\Scripts\python.exe -I function_mesh/moo2_names.py`.

## Three kinds of pair

The goal is one name for a routine through the games that carry it, MoO1 to MoM to MoO2, even where its code changed
(NAME_SYNC_PROCESS.md, "Which name wins"). A MoM or MoO1 function pairs with a MoO2 routine in one of three ways:

| Kind | What it is | Level here | Gets the MoO2 name |
|---|---|---|---|
| Same code | the same routine, unchanged apart from the compiler | MATCH | yes |
| Descendant | the same SimTex library routine, carried into the later game and changed there; same module, same job, same place in the call graph | LINEAGE | once a person accepts it |
| Analogue | written separately for the same job: MoO2 game code | review: analogue | no; a cross-reference only |

## Files

- `<EXE>.moo2-names.tsv`: the rows to apply: MATCH rows, and LINEAGE rows a person accepted.
- `<EXE>.moo2-names.lineage.tsv`: the descendant pairs, for review: `LINEAGE` (proposed) and `LINEAGE accepted`.
- `<EXE>.moo2-names.review.tsv`: the rest, for review. Not applied.
- `lineage-accepted.tsv`: the reviewed descendant pairs, kept by the name-sync session (one row per exe, IDA name
  before the rename, MoO2 name; `status` `accepted` or `proposed`). The build reads it: an `accepted` row's pair is
  applied like a MATCH row, and any MATCH row that gives the same function another routine moves to review. The
  LINEAGE tests run on accepted pairs too; one they don't pass is applied all the same, flagged
  `lineage-not-proposed`, with the tests' results in its evidence.
  `kind` `analogue` rows (reviewed analogues, held here until the ledger's `pairs.tsv` exists) are never applied: the
  build reads only `descendant` rows. `status` `rejected` keeps a refused proposal from being offered again.

| EXE | MATCH rows (same + rename) | LINEAGE rows (accepted) | review rows |
|---|---|---|---|
| ORION2 | 5421 (5035 + 386) | - | 34 |
| WIZARDS | 232 (217 + 15) | 21 (20) | 200 |
| MAGIC | 237 (222 + 15) | 16 (15) | 38 |
| ORION | 198 (150 + 48) | 28 (28) | 63 |
| STARMAP | 198 (150 + 48) | 28 (28) | 62 |

The MATCH counts include the accepted LINEAGE rows. Last built 2026-12-16 (commit 4ce20d1), before the ledger names
were applied.

## Not rebuilt since the ledger names were applied (2026-12-18)

These tables are the evidence from before the rename: `function_mesh/ledger_build.py` reads them. MoO2_Debug applied
the ledger names (`SimTex_Styles/ledger/names.tsv`) to the IDBs, mom131-bridge, mom131-source-map and ReMoM on
2026-12-18. A rebuild on those inputs is not evidence:
- every source then carries the ledger name, so "same name as a WLIBS routine" only echoes the ledger;
- the call graphs and shapes come from the IDA assembly exports (`in/WIZARDS.asm`, `in/MAGIC.asm`,
  `in/moo1/<EXE>.asm`, `in/moo2/ORION2.asm`), which still have the old names, while the function dumps have the new
  ones.

A trial rebuild on 2026-12-18 left WIZARDS with 20 MATCH rows and 422 review rows; it was discarded. A rebuild would
have to read the pre-rename inputs (`in/{WIZARDS,MAGIC}.idb.pre-ledger-names.ida55-functions.json` and the old
exports).

## Columns

- `ida_start`: the function's IDA address. For MoM, the linear address, the same form as
  `in/library-names` uses. For ORION2, the LE linear address. For MoO1, the linear address (the
  re-exported P6 dumps carry it; an older dump without it gives IDA's own `seg013:0084`).
- `current_name`: the name the IDB has now. Sources:
  - MoM: the re-exported `in/{WIZARDS,MAGIC}.idb.ida55-functions.json`.
  - ORION2: `in/moo2/ORION2.idb.ida55-functions.json`, the dump of the P6 database swapped in on 2026-12-02.
  - MoO1: the re-exported `in/moo1/{orion,starmap}.idb.ida55-functions.json`: the moo1 source name P6 wrote, or the
    MoO2 name where the name-sync session applied it (2026-12-02). The matching itself uses the moo1 source names.
- `moo2_name`: the name to write.
  - ORION2: the Watcom linker symbol (`main_`), as IDA shows Watcom names.
  - Borland IDBs: the C name (`Copy_Bitmap_To_Bitmap`).
  - A MoO2 static that several modules define gets `name__MODULE`. If IDA already has its own disambiguated name, that
    name is kept.
- `moo2_module`: the module the debug info gives for the routine.
- `evidence`: how the row was matched.
- `confidence`: `MATCH`, `LINEAGE`, `LINEAGE accepted`, `LINEAGE rejected` (a reviewer rejected it in
  `lineage-accepted.tsv`; kept so it isn't offered again), or `review: <why>`.
- `action`:
  - `same`: the name is already right. Protect it from Part B.
  - `rename`: write `moo2_name`.
  - `create` (ORION2 review only): IDA has no function at the symbol.
- `moo2_symbol`: the linker symbol.
- `remom_id`: MoM only. The ReMoM procedure id, for ReMoM to adopt the name.
- `calls_agree` (MoM): `a/b`. MATCH and review rows: of the `b` callees of the MoM function that are matched to a MoO2
  routine, `a` are also called by the MoO2 routine. LINEAGE rows: of the `b` paired neighbours (callers and callees)
  of the two, `a` are on both sides.
- `key`: the function-mesh key, `<BIN>@<file offset>`.

## What MATCH means

- **ORION2**: the debug symbol starts exactly at IDA's function start. The symbol is the original program's own name.
- **MoM**: MoO2 is 32-bit Watcom and MoM is 16-bit Borland, so no function body can be byte-identical between them.
  A row is MATCH when all of these hold:
  - the mesh puts the MoM function at MATCH: its mom131 source compiles to exactly these bytes;
  - it is tied to exactly one WLIBS routine, in one of two ways:
    - its name is that routine's C name, or
    - ReMoM names it: a row of `SimTex_Styles/doc/SimTex-MoO2-Counterparts.fwv` (in ReMoM's `doc/@SimTex_Style/` until 2026-12-08) (one row per
      `// MoO2  Module:` comment line ReMoM removed from its source, keyed by procedure id), or, for an id with no
      table row, the ReMoM function's own name is the MoO2 routine's (id from the mesh's ReMoM definition);
  - at least half of `calls_agree` holds;
  - it is one-to-one: no other function in the IDB claims the routine or already has the name.

  In MAGIC, a function built from the same mom131 definition as a WZD MATCH row takes that row. ReMoM's ids for
  the code both programs link are WZD ids.
- **MoO1**: moo1_130's own source comment (`; Simtex name Fill (MoO2 symbols, module graphics)` above `Fill_Rect`),
  or the same C name, with the MoO1 function at mesh MATCH and one-to-one. Flag `p6-create` marks a function that P6
  created but the dump doesn't have yet (none since the P6 IDBs were swapped in and re-exported).

## What LINEAGE means

A descendant pair: the code changed between the games, so the MATCH tests can't hold, but the routine is the same
library routine. `function_mesh/moo2_lineage.py` proposes a pair from the code and the call graph:

- **Candidates**:
  - review rows that point at a WLIBS routine: a same name that fails the MATCH checks, ReMoM's counterparts rows
    (its `¿ ?` guesses included, as supporting evidence), call-graph proposals, moo1_130 gold pairs;
  - the pairs in `lineage-accepted.tsv`, and for MoO1 the pairs carried through MoM (below): tested like the rest,
    so the evidence says whether the tests agree with the person;
  - call position: when a paired function and its MoO2 partner each have exactly one callee not yet paired (compiler
    runtime left out), those two callees are a candidate.
- **All three tests must hold**:
  1. **Library**: the MoO2 routine is WLIBS code; the function's definition is library code (MoM: its ReMoM file is
     under `MoX/`; MoO1: its moo1_130 file is under `src/engine/`). The evidence also says whether that file's
     MATCH rows point into the routine's module (`none in ANIMATE`). Until 2026-12-08 that was a condition. It isn't
     now, because a library file's routines can land in different modules of the later game: moo1_130's
     `PALUPLD.ASM` is one assembled module in MoO1 and MoM, but its `Palette_Tint_Upload` is MoO2's `Tint_Palette` in
     `palstore.asm` and its `Pic_Load_Palette` is MoO2's `Set_Animation_Palette` in `animate.c`. Dropping it changed
     no WIZARDS or MAGIC result at the time.
  2. **Calls**: callers and callees of both, mapped through the pairs, share at least one routine at Jaccard ≥ 0.5.
     Other candidates count as provisional pairs; a candidate that fails drops out and the rest are re-tested until
     nothing changes, since descendants support each other.
  3. **Shape**, from the two disassemblies (`in/<EXE>.asm` or `in/moo1/<EXE>.asm`, and `ORION2.asm`): both have
     a loop or neither, both test something or neither, and they make a comparable number of calls (both none, or within one or half).
- **One-to-one**: a function or routine in two passing candidates leaves both in review.

The evidence column gives each test's result and where the candidate came from. Example (WIZARDS):
`FLIC_Load_Palette` → `Set_Animation_Palette` (library: `MoX/src/FLIC_Draw.c` → animate; calls agree 2/2 through
`Draw_File_Animation` and `Draw_Palette`; shape: no calls, tests, loop on both sides; from ReMoM's `¿ ?` row s21p07 and
the call position under `Load_Palette_From_Animation` → `Draw_Palette`).

- **MoO1** runs the same tests on `in/moo1/ORION.asm` / `STARMAP.asm` (IDA exports of the named 1.3 IDBs,
  2026-12-07). Besides, a MoO1 engine function (`src/engine/`) that moo1_130's gold pairs (SAME) with a MoM function
  in a LINEAGE pair gets that pair as LINEAGE too. MoO1's review rows are all analogues, so its candidates so far
  are the accepted pairs: `Pic_Load_Palette` → `Set_Animation_Palette` (calls 1/2 through `Draw_Palette`) and
  `Pic_Apply_Palette` → `Draw_Palette` (calls 1/1 through `Set_Animation_Palette`) pass all three tests, in ORION
  and STARMAP. The tests can't find these on their own yet: none of MoO1's routines that call `Pic_Load_Palette`
  (`Draw_Pic_Frame`, `Draw_Pic_Clipped`, `Anim_EMS_Next_Frame`) is paired, and MoO2's `Draw_Picture_To_Bitmap` no
  longer calls the palette loader.

## Review reasons

- `IDA boundary` (ORION2): IDA starts no function at the symbol. Since the P6 database went in (2026-12-02): the 4
  creates P6 could not make (NPC_To_Human_Diplomacy_, Combat_Screen_, Clear_Beam_SFX_Handles_, Phase3_Building_) and
  30 Watcom runtime / network library routines P6 does not create (`__exit_`, `gmtime_`, `IPX_Present_`, ...).
- `analogue`: the MoO2 counterpart is MoO2 game code, not WLIBS: the same job in another game (ReMoM's comments,
  moo1_130's `re/xmatch/gold.tsv`). It isn't shared code, so no name is proposed for adoption. A WLIBS counterpart,
  assembly modules included, is never an analogue (before 2026-12-07 the assembly modules were wrongly counted as
  game code).
- `ReMoM guess`: the counterparts-table row is a `¿ ... ?` guess. It never makes or breaks a MATCH; it is a
  candidate for LINEAGE.
- A review row that was a LINEAGE candidate and failed a test says which in its evidence (`lineage test failed
  (shape): ...`).
- `replaced by accepted`: a MATCH row for a function that `lineage-accepted.tsv` pairs with another routine (WIZARDS
  `Remap_Draw`: the same-name MATCH to MoO2 `Remap_Draw` gave way to the accepted `Draw_Glassed_Animated_Sprite`).
- `check failed`: the name matches, but the mesh level, `calls_agree` or a library-name collision says no.
- `not one-to-one`: several functions point at one routine, or the name is taken. ReMoM points variants at the routine
  they were copied from (`Clipped_Fill` → `Fill`, `City_Screen_Allocate_First_Block` → `Allocate_First_Block`). That
  is a lineage, not a name.
- `sources disagree`: the same name and ReMoM's comment point at different routines.
- `call graph`: proposed only from shared, already-matched callers and callees (Jaccard ≥ 0.5, mutual best).
- `unresolved`: ReMoM names a routine that the symbols don't have exactly once.
- `block comment`: the counterparts-table row has block `y`: a line inside a `/* */` note, where ReMoM often weighs
  several candidate routines (`Clipped_Copy_Bitmap`'s names four) or quotes an old header.

## Flags

- `library-name`: the address or name is in `in/library-names/<EXE>.library-names.tsv`. Compiler names win.
- `name-in-use`: another function in the same IDB already has `moo2_name`.
- `moo2-static`: the C name is a static in several MoO2 modules; `moo2_name` is the tie name.
- `moo2-routine-twice`: several functions point at the routine.
- `compiler-runtime` (ORION2): Watcom runtime.
- `p6-create` (MoO1): see above.
- `lineage-not-proposed`: an accepted pair the LINEAGE tests did not pass; its evidence says which test failed
  (WIZARDS `FLIC_Draw_Frame` and `Remap_Draw`: calls 0/0 and 0/1, the frame drawers' neighbours are not paired).

## MoM.moo2-verified-c.tsv

Built by `function_mesh/moo2_verified_c.py` (2026-12-02). Every WIZARDS and MAGIC row above (MATCH, LINEAGE and review), with
the MoO2 C that moo2-source has for its routine, and the ReMoM definition beside it, for checking ReMoM's C against
C that compiles to the original MoO2 bytes.

- `remom_id`, `remom_file`, `remom_line`: the ReMoM definition, by procedure id, else by a unique same-name definition.
- `moo2_routine`: the routine's C name (the linker symbol without Watcom's `_`).
- `c_status`:
  - `recovered`: the module is one of moo2-source's recovered modules (`src/RECOVERED.txt`), which link into the
    byte-identical ORION2.EXE. `moo2_file` is under `src/`.
  - `routine-identical`: the module is unfinished (its C file is in `trials/`), but this routine already compiles to the original bytes (`in/moo2/routines.names.tsv`).
    `moo2_file` is under `trials/`.
  - `routine-differs`: the module is unfinished and this routine does not compile to the original bytes yet. Not verified C.
  - `none`: no C for it (assembly modules, unresolved names).
- `moo2_commit`, `moo2_file`, `moo2_line`: where the C is, in the moo2-source clone.

| EXE | MATCH | LINEAGE | review |
|---|---|---|---|
| WIZARDS | recovered 216, none 16 | recovered 8, none 2 | recovered 51, routine-identical 78, routine-differs 55, none 10 |
| MAGIC | recovered 217, none 19 | recovered 5, none 1 | recovered 22, routine-identical 10, routine-differs 5 |

`none` in MATCH and LINEAGE: the routine is in a WLIBS assembly module, which has no C.
