# ReMoM file plan: split and rename ReMoM's C files to match OG MoM

2026-12-25. Written by SimTex_Styles from the settled `ledger/segments.tsv`, against ReMoM at 2aa84adb; checked unchanged at main d2b4b2a8 (no tag or line moved).

**What changes.** ReMoM's 103 C files that hold MoM code become 158 files, one per OG source file. One overlay is one
OG source file (SimTex-Coding-Style-And-Authorship.md §5). The work breaks down as:

| Action | ReMoM files | What happens |
|---|---|---|
| keep | 25 | the file already is one OG file under its name; only the case changes (`Lair.c` → `LAIR.c`) |
| rename | 44 | the file already is one OG file under another name (`CityScr.c` → `CITY.c`) |
| merge | 7 | two ReMoM files make one OG file (`Fields.c` + `Input.c` → `FIELDS.c`) |
| split | 27 | the file holds several OG files (`Combat.c` → 17 files) |

The data:

- [ReMoM-File-Plan-2026-12-25-files.tsv](../review/ReMoM-File-Plan-2026-12-25-files.tsv): one row per ReMoM file,
  with its action and its target files and how many functions go to each.
- [ReMoM-File-Plan-2026-12-25-functions.tsv](../review/ReMoM-File-Plan-2026-12-25-functions.tsv): one row per tagged
  ReMoM function (2,130 rows), with its file, line, ids, ledger routines and target file.

## How it was made

1. **ReMoM to routine.** Each `// WZD oNNNpNN` / `// MGC sNNNpNN` tag in ReMoM's `.c` files is joined to the ledger
   routine with that `remom_id` (`routines.tsv`). 2,187 ids are tagged in the tree, and 2,191 ledger routines carry one.
2. **Routine to target file.** Each routine's segment is looked up in `segments.tsv`. The segment's file is the
   routine's target file.
3. **Duplicate tags.** Where ReMoM carries the same id in two files, the tagged definition wins. Where both copies are
   definitions, the mesh's `remom_functions.current.tsv` breaks the tie.
4. **Which tag is a function's.** A tag belongs to the definition directly below it, with only tags, blank lines and
   comments between. A tag followed by a comment and then by another tag, before any definition, is an id-list entry
   (`// WZD s035p17` / `// FIELDS.c  uint8_t Read_Key(void)`) and belongs to nothing. Corrected 2026-12-26: the first
   tables gave Read_Key's s035p17 to Pointer_X and Dos_Exit_With_Message's s006p02 to Reset_Video, so Read_Key went
   to `FIELDS.c` instead of `MOUSE.c`. Dos_Exit_With_Message's target, `DOS3.c`, did not change.
   A tag cut off from the next tag by a blank line, and a tag line that names a function after its id
   (`// WZD s019p01  Print_Paragraph()`), are list entries too. A prototype is not a definition.

## Rules for the move

- **File name.** Use the stem from `segments.tsv`, in upper case, with ReMoM's `.c` / `.h` extension. That is
  already ReMoM's form in `NEXTTURN.c` and `INITGAME.c`. A segment that is `.ASM` in the binary rebuild is C in ReMoM,
  so `FARMEM.ASM` becomes `FARMEM.c`. A file's header follows it: `WZD_o143.h` goes with `WZD_o143.c` to
  `TERRTYPE.h`.
- **One file for both EXEs.** Where a stem appears in both MAGIC and WIZARDS, the two copies are the same code, and
  ReMoM keeps one file. The one stem that differs between the EXEs is now split in two: WIZARDS ovr051 is `INITOVL.c`
  and MAGIC ovr056 is `INITGAME.c`.
- **Directory.** A target file goes to the directory, `MoM/src` or `MoX/src`, that holds most of its functions
  today. Only three targets draw from both directories: `GRAPHICS.c` (MoX 14, MoM 2), `WIZARDS.c` (MoX 13, MoM 2)
  and `MAGIC.c` (MoM 6, MoX 1). The directory layout is ReMoM's call. The rule only sets a default.
- **Functions with two homes.** Five ReMoM functions each serve a WIZARDS routine and a MAGIC routine that sit in
  different OG files: Load_Spell_Data, Player_Base_Casting_Skill, Fade_Out, Fade_In and Get_Weighted_Choice. ReMoM is
  one program, so each goes to its WIZARDS file, with a comment naming the MAGIC file (Jim, 2026-12-25).
- **ReMoM-only code.** A function with no tag stays with the file it is in when that file is renamed. When the file
  is split, it goes with its callers. There are about 57 such functions in 29 files. `platform/` and `src/ReMoM.c`
  (MOM_main) are not moved.
- **Moves only.** A move changes no code. The only edits allowed are `#include` lines, the `.h` files, and the build
  lists (CMake). Function names are a separate job (`ReMoM-Renames-*.tsv`).

## Order

1. **Keep and rename** (69 files): `git mv` plus include fixes. This needs no reading of the code. One commit per
   group, with a build after each.
2. **Merge** (7 files): `Init.c` → `GRAPHICS.c`, `MainMenu.c` → `MAGIC.c`, `Fields.c` + `Input.c` +
   part of `Keyboard.c` → `FIELDS.c`, `Mouse.c` → `MOUSE.c`, `Util.c` → `STRUCT.c` and `paragrph.c` →
   `PARAGRPH.c`.
3. **Split**, the small files first:
   - The small splits: `SCORE.c`, `EVENTS.c`, `MOM_SCR.c`, `Keyboard.c`, `LoadScr.c`, `random.c`, `DOS.c`,
     `EXIT.c`, `UnitView.c`, `MOX_T4.c`, `UnitMove.c`, `SPLMASTR.c`, `Spellbook.c`, `Graphics.c`, `Allocate.c` and
     `Video.c`.
   - Then the large ones: `LOADER.c`, `MainScr_Maps.c`, `NEXTTURN.c`, `DIPLOMAC.c`, `MAPGEN.c`, `CITYCALC.c`,
     `MainScr.c`, `AIMOVE.c`, `FLIC_Draw.c` and `Fonts.c`.
   - Last, `Combat.c`: 202 functions to 17 files.
   - Each split is one commit. Within a target, functions go in OG order, by ledger address. The functions table
     gives each function's routine.

## Status on ReMoM main efc19f55 (2026-12-26)

The same scan on main finds the plan done but for one function. 156 files are each one OG file under its name, and
2,102 tagged functions are in their target file.

- **Left to move:** Read_Key (`WZD s035p17`), from `FIELDS.c:2309` to `MOUSE.c`.
- **Lost tag:** the `// WZD s036p06` tag now sits above string data (`FIELDS.c:766`, `str_rb__seg036`). Load_Click_File
  (`FIELDS.c:2023`), the function that tag names, has none. It is in its target file, so it needs no move, only its
  tag back.
- **Renamed after the plan (2026-12-26):** three overlays of empty routines now have names from their callers and the
  demo. `OVR053.c` becomes `SUMMON.c`, `OVR108.c` becomes `DEBUG2.c` and `OVR146.c` becomes `DEBUG.c`, each with its `.h`.
  `TREASURE.c` becomes `RESEARCH.c`, from its job, the research list.

## ReMoM-only files (2026-12-28)

- **Names.** A ReMoM-only file never takes a stem from `segments.tsv` or `dsegs.tsv`, and never an upper-case 8.3
  stem, so it cannot be mistaken for an OG file. ReMoM-only files sit in their own folders (`platform/`, or a
  ReMoM-only tree), not in `MoM/src` or `MoX/src`.
- **String data.** ReMoM moves its character arrays out of the OG files into one file per EXE, plus one for the MoX
  code both EXEs link: `WIZARDS_Strings.c`, `MAGIC_Strings.c` and `MOX_Strings.c`, each with its `.h` (Jim,
  2026-12-28). The form follows MoO2's `D:\MOX\OTHERS\ESTRINGS.C`, SimTex's own string-data file (`_string_data`,
  `_strings`, `Load_E_Strings`). MoO2's `F:\WLIBS\memory\strings.c` is a library of string functions, so plain
  `STRINGS` is not used. The arrays' names come in the later data-names pass.
- **Shared headers** (2026-12-29). MoX and MoM each have three:

  | set | types | constants | globals |
  |---|---|---|---|
  | MoX | `MOX_Types.h` | `MOX_Defs.h` | `MOX_Data.h` |
  | MoM | `MOM_Types.h` | `MOM_Defs.h` | `MOM_Data.h` |

  - The form is `<SET>_<Word>`, as with `MOX_Strings.c`.
  - SimTex's own headers are not known: ORION2.EXE's debug info names only `.C`/`.ASM` modules.
  - `Data` is SimTex's word for a file of data. MoO2 has `L:\MOX\TECHDATA.C` (technology_fields, buildings, weapons)
    and `D:\MOX\OTHERS\AIDATA.C`, both data only.
  - `Def` is SimTex's word for a file of fixed values. MoO2 has `D:\MOX\DIPLODEF.C`: personality_* modifiers and
    threat_demand_chance, data only.
  - `Types` is our choice in SimTex's style; MoO2 shows no file for types. Its `memory\struct.asm` is a routine
    library, and `STRUCT` is a ledger stem.
  - MoO2 put its game globals in `L:\MOX\MOX.C` itself. Plain `MOX.h` is not used, because ReMoM has no `MOX.c`.

## Open items

- **Tags with no definition found: closed 2026-12-30.** The scan missed eight definitions. Each sits below a long
  comment that holds code-like lines, or inside an `#if` block. Found by hand at ReMoM 8a052fd0. Each one is already in
  its target file:

  | Tag | Definition | ReMoM file = target |
  |---|---|---|
  | `WZD o162p38` | Player_Clear_All_Unit_Orders | `MoM/src/AIORDER2.c` |
  | `MGC o051p20` | Set_Edge_Terrain_Types | `MoM/src/MAPGEN.c` |
  | `WZD o121p14` | Delete_City_Building_Messages | `MoM/src/PLAYER.c` |
  | `MGC o050p01` | Start_New_Game | `MoM/src/NEWGAME.c` |
  | `WZD o161p26` | Square_Is_Ocean | `MoM/src/TERRSTAT.c` |
  | `WZD o148p07` | Invalidate_AI_Move_Path | `MoM/src/MOVEPATH.c` |
  | `WZD s035p05` | Mouse_Button (the `__DOS16__` body and the ReMoM body) | `MoX/src/MOUSE.c` |
  | `WZD s022p08` | Random (the `#if 0` copy and the live LFSR copy) | `MoX/src/STRUCT.c` |

- **Routines missing from ReMoM's tags: closed 2026-12-30.** The four MAGIC ids are tagged, but only on header
  prototypes. Each definition carries the WIZARDS id alone. The two copies are the same code, so one file holds
  both ids (see "One file for both EXEs"). Each target matches:
  - `MGC s007p04` is Block_Is_Valid, with `WZD s007p04`, in `FARMEM`.
  - `MGC s033p16` is Keyboard_Status, with `WZD s035p16`, in `MOUSE`.
  - `MGC s033p17` is Read_Key, with `WZD s035p17`, in `MOUSE`.
  - `MGC s034p22` is Interpret_Keyboard_Input, with `WZD s036p22`, in `FIELDS`.
- **Routines with no id of their own.** 543 MoM code routines have no `remom_id`. Every target file has at least one
  tagged ReMoM function. These routines are counted in the ledger, not in this plan.
- **MoO1.** SimTex_Styles reviewed its segment rows on 2026-12-30. The 67 proposed rows stand. The four open rows
  took `DOS3.ASM` and `STRUCT.C`, as in MoM. Jim confirmed all 71, and they are settled. ReMoO1's plan is not yet
  written.
