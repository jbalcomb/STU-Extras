# ReMoO1 file plan: moo1_130's files under the ledger's MoO1 file names

2027-01-02. Written by SimTex_Styles from the settled `ledger/segments.tsv` (120 MOO1 rows, all settled or library),
against moo1_130 `24614bc` (`re/function_index.tsv`, 1567 functions).

**What changes.** Each moo1_130 source file already holds exactly one code segment, so no file is split or merged.
Every file takes its segment's name from the ledger:

| Action | Files | What happens |
|---|---|---|
| keep | 29 | the file already has the ledger name (`TIMER.ASM`, `DIPLOMAC.C`) |
| rename | 60 | 52 code files and 8 engine headers (`HEAP.C` → `ALLOCATE.C`, `DESIGNUI.C` → `DESBOX.C`) |
| open | 5 | the shared headers in `include/`: no segment, so no ledger name yet |

The data: [ReMoO1-File-Plan-2027-01-02-files.tsv](../review/ReMoO1-File-Plan-2027-01-02-files.tsv), one row per
moo1_130 file. It gives the file's segments, function count, ledger file, path in `frozen/moo1_130/` and path in
ReMoO1's ported tree.

## Rules

- **Frozen copy.** `frozen/moo1_130/` keeps moo1_130's folders (`engine`, `include`, `orion`, `starmap`) and takes
  the ledger file names exactly, extension included (`.ASM` stays `.ASM`), so the reference copy reads like the
  ledger.
- **Ported tree.** A ported file uses the ledger stem in upper case with a lower-case `.c` / `.h`, as ReMoM does
  (`ALLOCATE.c`). A segment that is `.ASM` in the rebuild becomes C (`MOUSE.c`). Engine files go to `MoX/src`;
  ORION and STARMAP files go to `MoO1/src`.
- **One engine file for both EXEs.** ORION seg002-038 and STARMAP seg012-048 are the same files under the same
  names. Each engine file appears once.
- **Headers follow their C file.** `HEAP.H` goes with `HEAP.C` to `ALLOCATE.H`, `UI.H` to `FIELDS.H`, and so on.
- **No clashes in the merge.** The ORION and STARMAP game files have no name in common, so both sets can sit in
  one `MoO1/src`.
- **Functions defined in both programs with the same code** (`Load_Game`, `Save_Game`, `Draw_Load_Game_Menu`,
  `Draw_Menu_Background`) keep one definition, in the STARMAP copy's file: `Save_Game` and `Load_Game` in
  `STARMAP.c`, the two menu functions in `LOADSAVE.c`. Each has a comment that names ORION's `NEWGAME.C`. This is
  the same rule ReMoM uses: the game's file holds the definition.
- **Functions defined in both programs with different code.** The STARMAP copy keeps the plain name and the ORION
  copy takes a trailing `2`. The two `main`s are `ORION_Main` and `STARMAP_Main` (sent 2027-01-02). Each stays in
  its own file.
- **Moves only.** Besides the renames, a move may change only `#include` lines and the build lists.
- **moo1_130 is not changed.** This table is its map from its own names to the ledger's.

## Lineage: MoO1 to MoM to MoO2

Checked 2027-01-02 over the ledger's accepted same and descendant pairs (the function groups). For each MoO1 file, I
looked at the MoM file and the MoO2 module that its carried routines land in:

- **The engine files keep the MoM name exactly.** In 35 of the 36, most of the carried routines are in the MoM file
  of the same name (`FIELDS.C` 256, `FONTS.C` 232, `MOUSE.ASM` 156, and so on). The 36th, `HELP.C`, has no carried
  routine, but it takes the same name as MoM's `HELP.C`, from the same `HELP.LBX`. `ANIMATE.ASM` ties between MoM's
  `ANIMATE.ASM` and `FILE_ANI.ASM` (8 each) and keeps the name it shares.
- **Where the MoO2 name differs, MoO2 merged or rewrote the file.** The MoO1 and MoM name is the older one, and the
  segment's evidence gives the MoO2 module. Examples: `DOS2.ASM` went into `dos\dos.c`, `GRAPHIC2.ASM` into
  `graphics\graphics.c` and `line.c`, and `FONTDRAW.ASM` mostly into `fonts\fonts.c`. `STRUCT.C` spreads over
  `memory\struct.asm`, `strings.c` and `random.c`.
- **Game files with carried code match MoM.** `DIPLOMA2.C` and `DIPLOMA3.C` are MoM's names for the same code, and
  MoO2 folded both into `DIPLOMAC.C`. `DIPLOMAC.C` is `DIPLOMAC.C` in all three games. `COUNCIL.C` and
  `INVASION.C` match MoO2's modules.
- **Game files with no carried code** take the MoO2 module of their analogues where one fits (`RACESEL.C`,
  `NEWGAME.C`, `HOMEGEN.C`, `LOADSAVE.C`), or else SimTex's own LBX word (`INTRO.C`, `WINLOSE.C`).
- **Single routines that later moved files** don't rename a MoO1 file, because one segment is one file:
  - `Save_Game` and `Load_Game` are in MoO1's `STARMAP.C` and ORION's `NEWGAME.C`, and in `FILEDEF.C` in MoM and
    MoO2.
  - `Fade_In` and `Fade_Out` are in `STARMAP.C` and ORION's `NEWGAME.C`, which carry on in MoM as `WIZARDS.C` and
    MAGIC's `NEWGAME.C`.
  - ORION.C and WINLOSE.C each have one routine that went to MoM MAGIC's `NEWGAME.C` and `INTRO.C`.

In the ported tree the engine files take the same names as ReMoM's (`ALLOCATE.c`, `FIELDS.c`), so both projects
share one engine vocabulary.

## Order in the frozen copy

Three renames take a name that another file in the same folder holds now. Move the holder first:

1. `orion/NEWGAME.C` → `RACESEL.C`, then `orion/LOADSAVE.C` → `NEWGAME.C`.
2. `starmap/NEXTTURN.C` → `COLCALC.C`, then `starmap/TURN.C` → `NEXTTURN.C`.
3. `starmap/MAINSCR.C` → `GALAXY.C`, then `starmap/MAINMAP.C` → `MAINSCR.C`.

Then the other renames, and the `#include` lines for the 8 headers.

## Open items

- **The 5 shared headers:** `CONSTS.H`, `MOO1.H`, `ORIONDCL.H`, `STARDECL.H` and `STRUCTS.H`. They have no
  segment, so they keep their names for now. Naming them belongs with the MoO1 data names.
- **moo1_130's `MODULES.TSV` and `MATCHED.TSV`** are moo1_130's records. They are not part of the frozen copy.
