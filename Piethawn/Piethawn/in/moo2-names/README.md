# Names from MoO2's debug symbols

Built by Piethawn `function_mesh/moo2_names.py` (2026-11-27), for name rule 2: MoO2 debug-symbol names for ORION2, and
for every MoM and MoO1 function matched to MoO2's SimTex shared-library code (`F:\WLIBS\...` and `E:\WLIBS\...`
modules). Rebuild with `.venv\Scripts\python.exe -I function_mesh/moo2_names.py`.

## Files

`<EXE>.moo2-names.tsv` holds the MATCH-level rows. `<EXE>.moo2-names.review.tsv` holds the rest, for review.

| EXE | MATCH rows (same + rename) | review rows |
|---|---|---|
| ORION2 | 4980 (2884 + 2096) | 475 |
| WIZARDS | 202 (202 + 0) | 160 |
| MAGIC | 203 (203 + 0) | 33 |
| ORION | 151 (2 + 149) | 18 |
| STARMAP | 151 (2 + 149) | 18 |

## Columns

- `ida_start`: the function's IDA address. For MoM, the linear address, the same form as
  `in/library-names` uses. For ORION2, the LE linear address. For MoO1, IDA's own `seg013:0084`, because the MoO1
  dumps carry no linear addresses.
- `current_name`: the name the IDB has now. Sources:
  - MoM: the re-exported `in/{WIZARDS,MAGIC}.idb.ida55-functions.json`.
  - ORION2: `in/moo2/ORION2.idb.ida55-functions.json`, from before P6.
  - MoO1: the moo1 source name, which P6 writes into the IDB.
- `moo2_name`: the name to write.
  - ORION2: the Watcom linker symbol (`main_`), as IDA shows Watcom names.
  - Borland IDBs: the C name (`Copy_Bitmap_To_Bitmap`).
  - A MoO2 static that several modules define gets `name__MODULE`. If IDA already has its own disambiguated name, that
    name is kept.
- `moo2_module`: the module the debug info gives for the routine.
- `evidence`: how the row was matched.
- `confidence`: `MATCH`, or `review: <why>`.
- `action`:
  - `same`: the name is already right. Protect it from Part B.
  - `rename`: write `moo2_name`.
  - `create` (ORION2 review only): IDA has no function at the symbol.
- `moo2_symbol`: the linker symbol.
- `remom_id`: MoM only. The ReMoM procedure id, for ReMoM to adopt the name.
- `calls_agree` (MoM): `a/b`. Of the `b` callees of the MoM function that are matched to a MoO2 routine, `a` are
  also called by the MoO2 routine.
- `key`: the function-mesh key, `<BIN>@<file offset>`.

## What MATCH means

- **ORION2**: the debug symbol starts exactly at IDA's function start. The symbol is the original program's own name.
- **MoM**: MoO2 is 32-bit Watcom and MoM is 16-bit Borland, so no function body can be byte-identical between them.
  A row is MATCH when all of these hold:
  - the mesh puts the MoM function at MATCH: its mom131 source compiles to exactly these bytes;
  - it is tied to exactly one WLIBS routine, in one of two ways:
    - its name is that routine's C name, or
    - ReMoM's own comment names it (`// MoO2  Module: bitmap  Copy_Bitmap_To_Bitmap()` under `// WZD s030p..`);
  - at least half of `calls_agree` holds;
  - it is one-to-one: no other function in the IDB claims the routine or already has the name.

  In MAGIC, a function built from the same mom131 definition as a WZD MATCH row takes that row. ReMoM's ids for
  the code both programs link are WZD ids.
- **MoO1**: moo1_130's own source comment (`; Simtex name Fill (MoO2 symbols, module graphics)` above `Fill_Rect`),
  or the same C name, with the MoO1 function at mesh MATCH and one-to-one. Flag `p6-create` marks a function that P6
  created: it isn't in the old dump, so its address comes from the file offset. It exists once the P6 IDB is swapped
  in.

## Review reasons

- `IDA boundary` (ORION2): IDA starts no function at the symbol (a create), or the start falls inside an IDA function
  (one of the mesh's 62 conflicts).
- `analogue`: the MoO2 counterpart is MoO2 game code, not WLIBS: the same job in another game (ReMoM's comments,
  moo1_130's `re/xmatch/gold.tsv`). It isn't shared code, so no name is proposed for adoption.
- `check failed`: the name matches, but the mesh level, `calls_agree` or a library-name collision says no.
- `not one-to-one`: several functions point at one routine, or the name is taken. ReMoM points variants at the routine
  they were copied from (`Clipped_Fill` → `Fill`, `City_Screen_Allocate_First_Block` → `Allocate_First_Block`). That
  is a lineage, not a name.
- `sources disagree`: the same name and ReMoM's comment point at different routines.
- `call graph`: proposed only from shared, already-matched callers and callees (Jaccard ≥ 0.5, mutual best).
- `unresolved`: the comment names a routine that the symbols don't have exactly once.

## Flags

- `library-name`: the address or name is in `in/library-names/<EXE>.library-names.tsv`. Compiler names win.
- `name-in-use`: another function in the same IDB already has `moo2_name`.
- `moo2-static`: the C name is a static in several MoO2 modules; `moo2_name` is the tie name.
- `moo2-routine-twice`: several functions point at the routine.
- `compiler-runtime` (ORION2): Watcom runtime.
- `p6-create` (MoO1): see above.
