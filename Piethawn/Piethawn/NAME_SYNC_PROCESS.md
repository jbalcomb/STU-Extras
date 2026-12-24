# Name Sync Process

Last checked against the code: 2026-12-02.

## Purpose

Make the names agree across the three places that hold them:

- `C:\STU_DASM\IDA55_MOM131\WIZARDS.idb` (WZD)
- `C:\STU_DASM\IDA55_MOM131\MAGIC.idb` (MGC)
- ReMoM C sources (`C:\STU\devel\ReMoM\MoM`, `\MoX`) and the TODO list generated from them

and carry them to every other database we keep: every MoM release and the demo (Part D), every MoO1 release (Part
E) and every MoO2 release (Part F). All of these are our IDA databases. The rebuild projects, moo1_130,
starlords_1993 (Star Lords, started 2026-12-16 from moo1_130) and moo2-source, don't use IDA and aren't renamed from
here; their names are mapped (see "Project name maps").

The name sync is its own process. It is a **preprocess for the name mapping** described in
[NAME_SNAPSHOT_PIPELINE.md](NAME_SNAPSHOT_PIPELINE.md): the "current IDA" and "current C" name snapshots
are taken after it. It is also a prerequisite for the color sync, described in
[COLOR_SYNC_PROCESS.md](COLOR_SYNC_PROCESS.md), because that sync matches functions by name.

## Which name wins (2026-11-27; rule 2 widened 2026-12-07)

The goal is to track the code's progression from MoO1 to MoM to MoO2, so a routine keeps one name through the
games that carry it, even where its code changed.

1. **Compiler runtime-library functions:** the name in the compiler's code (Part 0).
2. **MoO2 debug-symbol names:** for ORION2.EXE, and for every MoM / MoO1 function in the same lineage as a MoO2
   routine. A MoM / MoO1 function pairs with a MoO2 routine in one of three ways:

   | Kind | What it is | Gets the MoO2 name |
   |---|---|---|
   | **Same code** | the same routine, unchanged apart from the compiler (16-bit Borland vs 32-bit Watcom) | yes |
   | **Descendant** | the same SimTex library routine, carried into the later game and changed there (another header layout, another palette format, a path added or dropped); same module, same job, same place in the call graph | yes, after a person reviews it |
   | **Analogue** | written separately for the same job, usually game code (a MoO2 screen doing what a MoM screen does) | no; recorded as a cross-reference only |

   Example of a descendant pair: MoM `Load_Palette_From_Animation` (WZD s030p10) and MoO2 `Draw_Palette`. Both
   point at the picture's header, test "has a palette" (MoM: `palette_header_offset != 0`; MoO2: `mask & 0x10`), and
   call the copier: MoM `FLIC_Load_Palette`, MoO2 `Set_Animation_Palette`. That copier is a descendant pair too.

   They outrank ReMoM: ReMoM is given them to adopt, and Part B must not revert them. The pairs come from the
   function mesh (`function_mesh/moo2_names.py` → `in/moo2-names/<EXE>.moo2-names.tsv`). Same-code pairs are MATCH
   rows. Descendant pairs are proposed for review and applied only once accepted. The reviewed pairs are kept in
   `in/moo2-names/lineage-accepted.tsv`:
   - `status` is `accepted` (apply) or `proposed` (waiting for review);
   - the `evidence` column says why;
   - ReMoM's counterparts table keeps its original `¿ ?` comments word for word, so the review status lives here.

   `.review.tsv` is not applied. For
   MoM:
   - apply the `rename` rows with `run_rename_plan.py` (a plan of current_name → moo2_name), then swap;
   - Part B marks records on those addresses class `moo2` (`library_names/protect.py` `moo2_protected`), so ReMoM's
     name is not written back;
   - Part A does not rename a MAGIC function that already has its MoO2 name;
   - Part C takes the MoO2 name for the row's `remom_id` (`moo2_overrides`: an automatic `"action": "name"`
     reconcile entry, unless reconcile.json has one for the id).

   For MoO1, the same `rename` rows go into the named 1.3 IDBs (Part E, step 1). ORION2's own IDBs take the
   symbols directly (Part F, and P6 for 1.31).
3. **ReMoM** for the rest of MoM (Parts B, A, C, D).
4. **The moo1_130 source names** (P6 wrote them into the MoO1 1.3 IDBs) for the rest of MoO1.

A full run reaches every copy:
- both 1.31 IDBs, mom131-bridge and mom131-source-map;
- every MoM release and the demo;
- the MoO1 1.3 IDBs (C: and J:) and every MoO1 release;
- every MoO2 release;
- the J: exports, the color sync, the function mesh and the project name maps.

## Parts

| Part | Direction | Tooling | State |
|---|---|---|---|
| 0. Compiler → library functions | the compiler's own names for its runtime-library functions, before any other part; the other parts never rename them | `run_library_names.py`; `run_lib_match.py` without a map | MoM 1.31 (from the maps), ITEMMAKE all releases and MoO1 1.3 ORION / STARMAP (by code) exist |
| A. WZD → MGC | WZD names → MGC duplicates of the same code | `run_ida55_dump_and_split.py`, then `run_rename_sync.py` | exists |
| B. ReMoM → WZD | ReMoM C names → WIZARDS.idb (then MGC through A) | `run_remom_name_sync.py` | exists |
| C. ReMoM → mom131-source-map | ReMoM C names → BinAlgo's recovered source (bridge branch) | `run_mom131_name_sync.py` | exists |
| D. 1.31 → other releases | named 1.31 IDBs → fresh IDBs of the other releases: patched in place (1.40n–1.60.00) by address, earlier builds (1.00–1.30) by code | `run_release_name_sync.py` | groups 1 and 2, the demo and ITEMMAKE exist |
| E. MoO1 | MoO2 names → the named 1.3 IDBs; then 1.3 → fresh IDBs of the official 1.3 and of every earlier release, by code | `run_rename_plan.py --moo2-names`; `run_release_name_sync.py --game moo1` | exists (2026-12-02) |
| F. MoO2 | each release's own Watcom debug symbols → its fresh IDB (no matching) | `run_moo2_versions.py` | 1.1, 1.2, 1.3, 1.31 German exist (2026-12-02); 1.31 is P6's |
| Project name maps | moo1_130 / moo2-source function names beside our IDB names, for later | `run_project_name_maps.py` | exists (2026-12-02) |

### 0. Library functions keep the compiler's names (MoM 1.31 exists)

Library functions (Borland's C runtime and VROOMM overlay manager in MoM) are named what they are in the code, not
by ReMoM: ReMoM's usage prefixes (`UU_`, `RP_`, `CRP_`, `RU_`) differ per program and do not belong on them.
`run_library_names.py` builds `in/library-names/<EXE>.library-names.tsv` for WIZARDS and MAGIC 1.31:

- which functions: the publics of mom131-bridge's TLINK maps (`work/W/WIZARDS.MAP`, `work/L/MAGIC.MAP`) that
  Borland C++ 3.1's `CM.LIB` (medium-model runtime) or `OVERLAY.LIB` defines (`J:\STU_WD\BCC\BCPP31\BORLANDC\LIB`,
  read by `library_names/omf_lib.py`), in a CODE segment;
- the name: from Borland's runtime sources (`C:\STU_DASM\drake178\BORLANDC`, `library_names/rtl_source.py`). A C
  function loses the one underscore the compiler adds (`_isascii` -> `isascii`, `__dos_findnext` ->
  `_dos_findnext`); a pascal function gets its declared case (`__DOSCMD` -> `__DOScmd`); an assembly routine keeps
  its name, and of several names on one address the first one in the source is the name (`SCOPY@`, alias
  `F_SCOPY@`). The startup code is `STARTX` (C0.ASM). Overlay-manager routines (no sources) keep the linker symbol.
  Heap pointers and group labels in code segments are named as labels only, by their symbol as written in the
  assembly source (`___first`, `___rover` in FARHEAP.ASM; not the near heap's `__first` variables in DGROUP).
  A library name that already belongs to another, non-library address is a `conflict` and is not applied; `--apply`
  also stops if the IDC took a name from an address outside the table.

`--apply` runs `library_names/apply_idc.py`'s IDC on a work copy of each named 1.31 IDB: it creates missing
functions, sets each name (a name held elsewhere is cleared there first, and listed), marks them library functions
(FUNC_LIB) and puts aliases in a repeatable comment. A second entry point that IDA folded into the function before
it (`N_LUMOD@` runs into `LUMOD@`; `abort` in a tail chunk of the startup code) ends that function there; a body
two or more routines jump to (`H_LDIV.ASM`'s `common:`) becomes a function of its own, unnamed; a jump from one
routine into another's middle (`PADD@` / `PSUB@`) splits nothing. It works from the highest address down and
repeats after IDA's analysis settles, because a stub's re-analysis can take back the entry it runs into. It checks
every name in the packed copy and keeps it as `out/library-names/IDA55_MOM131/<EXE>.idb`; swap it in by hand.

**Without a linker map** (`run_lib_match.py`): `library_names/omf_obj.py` reads the code and fixups of every module
in the libraries, and `library_names/lib_match.py` finds each module's code in the EXE (fixup bytes masked; a module
under 24 fixed bytes only next to code already placed, and one with fixups and under 8 fixed bytes only between
placed code on both sides, so READU's `jmp ????` does not land on a jump table; modules with identical code are twins, named as TLINK linked
them in all four maps). `--check` first compares it with the 1.31 map tables (exact). Tables:
`in/library-names/<TARGET>.lib-match.tsv` (ITEMMAKE 1.00 / 1.31 / 1.40n, ORION and STARMAP 1.3). One local label
is added by its offset in the module: `H_LDIV.ASM`'s `common:`, named `_DIV_common` as in the 1.31 databases.
`--probe` runs an IDC on a work copy that checks IDA's bytes at every table address against the EXE (the load
base); `--apply` does the same check, runs the IDC above, re-opens the result to see that every name and function
start holds, and `--swap` puts it in place (backup `ITEMMAKE-<yyyymmddhhmm>.idb`). The ITEMMAKE databases are
every `J:\STU_DASM\IDA55_MOM*\ITEMMAKE.idb`, matched to a table by the input_md5 in `ITEMMAKE.create.txt`.
The MoO1 databases are `IDA55_MOO1130\{orion,starmap}.idb` on C: and J: (identical copies: renamed once, swapped into
both). IDA loaded them at paragraph 0, not 0x1000, so their tables use the image offset as the IDA address; they
come from the 1.3 EXEs in `J:\STU_WD\MoO1_v130` (identical to `C:\STU_DASM\_MoO1v130`). A function IDA
made inside a library module (an overlay manager helper) may be ended at the module's next entry.

Afterwards Part B marks every ReMoM record on a library address as class `library` (not renamed), and Part A's
handoff skips any rename from or to a MAGIC library name (`library_names/protect.py`).

```powershell
c:/python314/python.exe -B .\run_library_names.py            # tables only
c:/python314/python.exe -B .\run_library_names.py --apply    # + renamed copies to swap in
c:/python314/python.exe -B .\run_lib_match.py --check        # tables for the EXEs without a map
c:/python314/python.exe -B .\run_lib_match.py --apply --swap      # every ITEMMAKE and MoO1 database
```

### A. WZD → MGC (exists)

**Rule:** WZD is the naming authority and MGC is the rename target. Nothing renames WZD from MGC
(`WZD_TO_MGC_PROCEDURE_NAME_SYNC_PRD.md`). The only hand-maintained input is
`ida_proc_name_sync_prereq/MGC-vs-WZD.segment-map.json`.

**How procedures are paired:** each mapped MGC/WZD segment pair is walked by `procedure_ordinal`, the
1-based position of the procedure in its segment (`compare_procedure_evidence.py`, `procedure_key`).
Body-hash evidence is attached to each pair. Only pairs whose names differ become renames.

**Chain** (dumps and split by `run_ida55_dump_and_split.py`; inventory through apply and verify by `run_rename_sync.py`):

```mermaid
flowchart TD
    IDB[".idb"]
    EXP1["dump files"]
    SPLIT["split .asm"]

    IDB --> EXP1 --> SPLIT
```

```mermaid
flowchart TD
    IDB[".idb"]
    EXP1["dump files"]
    EXP2["function info"]
    SPLIT["split .asm"]
    INV["inventory"]
    BODY["evidence"]
    JOIN["join"]
    SEGMAP["segment map"]
    CMP["compare"]
    HAND["build_magic_name_sync_handoff.py<br/>→ magic_sync_names_from_wzd.json"]
    GEN["generate_magic_name_sync.py<br/>→ ida_proc_name_sync/magic_sync_names_from_wzd.idc"]
    APPLY["run_rename_sync.py: batch IDC on a work copy of MAGIC.idb<br/>(idaw.py --work-dir --write-back)"]
    VERIFY["re-export MAGIC, re-run chain<br/>→ 0 renames"]

    IDB --> EXP1 --> SPLIT
    IDB --> EXP2 --> INV
    EXP1 --> BODY
    INV --> JOIN
    BODY --> JOIN
    JOIN --> CMP
    SEGMAP --> CMP
    CMP --> HAND --> GEN --> APPLY --> VERIFY
```

**Commands** (repo root):

```powershell
# 1. IDA dumps (ASM + function data) into in/, then the ASM split. Close every IDA window first.
c:/python314/python.exe -B .\run_ida55_dump_and_split.py
# 2. Build the IDCs, apply them to MAGIC.idb, verify. Close every IDA window first.
c:/python314/python.exe -B .\run_rename_sync.py
#    --no-apply: stop after building the IDCs.  --no-verify: skip the re-export check.
```

**How the apply step works** (`run_rename_sync.py`, step 7):
- It is skipped when the handoff lists 0 renames, so IDA is not started at all.
- `generate_magic_name_sync.py --batch` writes `magic_sync_names_from_wzd.batch.idc`. It is the same rename logic as
  the GUI IDC, plus `Exit(0)` when every entry is `renamed` or `already-synced`, `Exit(1)` when any entry failed, and
  `Exit(2)` when `SaveBase` failed.
- `IDA55-Py/ida55py/idaw.py --work-dir out/ida55-work/MAGIC-rename-<stamp> --write-back --backup-dir C:\STU_DASM\IDA55_MOM131`
  runs it on a copy of MAGIC.idb. The real MAGIC.idb is backed up and replaced only when IDA exits with code 0, the copy
  is healthy, no IDA is running, and the real MAGIC.idb has not changed since it was copied.
- The IDA log (`out/ida55-rename-sync-logs/MAGIC-rename-<stamp>.ida.log`) must contain the summary and
  `magic-name-sync-saved`, and no `collision`, `name-mismatch`, `not-found` or `rename-failed` line.
- On any failure the real MAGIC.idb is left alone and the work folder is kept for inspection; delete it when done.

**Verify** (step 8): `ida55_export_function_data.py --game MAGIC` and `ida55_clean_export.py --game MAGIC` (both on
work copies) refresh `in/`, the chain runs again, and the handoff must list 0 renames.

The GUI IDC (`magic_sync_names_from_wzd.idc`) is still written for applying by hand: open MAGIC.idb, File > IDC file....
It calls `SaveBase` but not `Exit()`, so IDA stays open. `ReMoM-ReSync.md` says the script's "Exit(0) then closes IDA";
that is out of date.

**What the IDC does** (`magic_sync_names_from_wzd.idc`):
- Looks up each old name with `LocByName`.
- Logs one of `renamed`, `already-synced`, `collision`, `name-mismatch` or `not-found`.
- Prints `magic-name-sync-summary,attempted=N,ok=N,failed=N`.
- Calls `SaveBase`.

`already-synced` counts as success, so running the IDC again is safe.

**Current numbers** (`MGC-vs-WZD.procedure-evidence-comparison.json` summary, and the handoff):

| | Count |
|---|---|
| Segment pairs | 37 |
| Procedure pairs | 668 |
| Same normalized body hash | 126 |
| Same mnemonic-sequence hash | 329 |
| Different names = renames in the handoff | 20 |

Examples of the renames: `LBX_IMG_VShiftRect → Shear_Bitmap_Y` and `Vanish_Bitmap__WIP → Vanish_Bitmap`.

**Verify:** `run_rename_sync.py` does this itself after applying (step 8). The split `out/MAGIC/` still has the old
names until the next `run_ida55_dump_and_split.py`.

### B. ReMoM → WZD (exists)

**Rule:** ReMoM is the naming authority for WZD. WZD then stays the authority for MGC (Part A), so a ReMoM name
reaches MAGIC.idb through WIZARDS.idb.

**Join:** each ReMoM id comment (`// WZD o076p01`, just above the C definition) names IDA segment `ovr076`, procedure 1:
the 1-based position in the segment by address, the same ordinal Part A uses. `s` ids name `segNNN`. Segments IDA names
differently are mapped in `remom_name_sync/reconcile.json` `segment_aliases` (`_AIL_` = `s037`, `SOUND` = `s038`); MAGIC's are in `MGC_segment_aliases` (`_AIL_` = `s035`, `SOUND` = `s036`).
Checked on real data (2026-11-11): 1,395 of 1,630 joinable WZD ids already had the same name.

**Binding an id comment to its function** (`remom_index.scan_remom`, rules as of 2026-11-13):
- An id comment is a **tag for the function signature directly below it**. Only comments (`//` lines, `/* */`
  blocks, a one-line `/* HACK */` prefix), blank lines and preprocessor lines may come between. A multi-line signature
  is fine.
- Mark an *area* of code with BEGIN/END notes, not with the tag. A tag with code or data after it binds nothing; the
  tool never guesses past it (it once tied `o147p01` to the helper `Check_Cost`, and `o162p36` to a gd_ dumper).
  - On its own, such a tag means "no code yet" (evidence `comment`).
  - If another tag of the same id binds, it is a misplaced area tag. It is listed in the index manifest
    (`misplaced_tags`), printed by `run_mom131_name_sync.py`, and put under "Fix first" in `REMOM_TODO.md`.
- Tags are read in `.c` **and** `.h` files, on definitions and on prototypes, and **every tag of one id must name the
  same function**. Otherwise the id is `conflict?`, an `ambiguous` problem that halts the sync, with every tag listed.
  Example: `s36p08`/`s36p09` were on swapped Enable/Disable_Cancel prototypes in Fields.c against their definitions.
- A function tagged by two ids of the same EXE is also `ambiguous` (`definition?`/`prototype?`). Example: `// s13p16`
  without `WZD` in EMS.h let `// WZD s13p15` fall through to EMM_ReleaseAll__STUB's prototype.
- An ambiguous row's file:line is the **tag**, not the function, so it shows which comment to fix.
- WZD and MGC tags stacked on one signature both name it.
- Tags of one EXE on **consecutive lines** are a list (an index table, like Mouse.h's `// WZD s35p30 ...` rows), not a
  tag: none of them binds. A second tag of one EXE after a note line still replaces the first.
- `// === // WZD s01p07 ...` under an MGC id comment means "same code": the MGC id takes the WZD id's function
  (evidence `same-as`). `remom_name_sync/reconcile.json` `same_as` does the same from the Piethawn side. Check the asm
  first: MAGIC's load screen (o050p03/04/28) is *not* WIZARDS' o160p01-03.
- Mistyped id comments (`// WZD s14o03`, or `// s13p16` at column 0 with no `WZD`/`MGC`) are listed in the manifest (`malformed_ids`), printed, and put under "Fix first".

**Tooling** (`remom_name_sync/`, owned here; the scanner is copied from ReMoM-Mod `tools/mom_patch_diff`, commit f08ee954,
changed since to skip `/* */` block comments, where pasted ids and prose misled the original scanner):

| File | Does |
|---|---|
| `remom_name_sync/remom_index.py` | ReMoM snapshot → `in/name-snapshots/remom/remom_index.tsv` + `.manifest.json` (ReMoM commit) |
| `remom_name_sync/compare_remom_wzd.py` | Join, classify, validate, plan → `out/remom-name-sync/remom-vs-wzd.report.{json,md}`, `wzd_renames_from_remom.json` |
| `remom_name_sync/reconcile.json` | Hand-maintained: `segment_aliases`, and per-id `entries` (`skip`, `name`, `accept-letter`) |
| `run_remom_name_sync.py` | End to end, below |

**Command** (repo root; close every IDA window first):

```powershell
c:/python314/python.exe -B .\run_remom_name_sync.py
#    --report-only: stop after the report.  --use-existing-export: skip the WIZARDS export.
#    --no-verify / --no-mgc / --no-refresh: skip the re-check / the WZD -> MGC follow-up / the final re-dump.
```

Steps: export WIZARDS function data (work copy) → ReMoM snapshot → compare → **halt on problems** → write
`ida_proc_name_sync/wzd_sync_names_from_remom.idc` (GUI) and `.batch.idc` → apply with `idaw.py --work-dir --write-back`
on WIZARDS.idb → re-export and re-compare, 0 renames required → `run_rename_sync.py` (WZD → MGC) →
`run_ida55_dump_and_split.py` (re-dump both IDBs into `in/` and re-split `out/MAGIC`, `out/WIZARDS`).

**Halts (exit code 3)** — any of these not reconciled stops the run before IDA is started:

| Problem | Meaning | Fix in ReMoM, or reconcile |
|---|---|---|
| ambiguous | the scanner tied the id to a function another id also claims (e.g. `gd_dump_units` between comments and functions) | `skip`, or `name` |
| multiple-functions | several C functions found for one id (e.g. `X` and `X__STUB`) | `skip`, or `name` |
| no-ida-proc | the id names no WZD procedure | add a `segment_aliases` entry, or `skip` |
| wrong-letter | `s` for an overlay or `o` for a segment | `accept-letter`, or `skip` |
| invalid-name | not `[A-Za-z_][A-Za-z0-9_]*` | `name`, or `skip` |
| duplicate-target | two WZD procedures would get the same name | `skip`/`name` all but one |
| collision | the new name belongs to a WZD procedure that keeps it | rename that one in ReMoM too, or `skip`/`name` |
| temp-name-taken | a swap's temporary name `<old>__rnsync_tmp` already exists | `skip` one member |

On a halt, every problem is printed with its options, and `out/remom-name-sync/problems.reconcile-template.json`
has a ready-to-fill entry per problem (`"action": "?"`); copy the ones you decide into `reconcile.json`. Entries for ids
that no longer exist in ReMoM are reported as stale.

Handled without a halt: chains (A→B while B→C: B is renamed first) and swaps (A↔B: one side goes through
`<old>__rnsync_tmp`). `__STUB`/`__WIP` suffixes are copied as ReMoM has them. At apply time the IDC still checks each
current name, so a stale export fails as `name-mismatch` and nothing is written back.

Still in ReMoM-Mod, not copied: `fix_remom_ids.py`, `link_remom.py`, `address_table.py`.
`C:\STU\devel\ReMoM\tools\todolist\generate_stub_wip_todo.py` follows ReMoM's C names, so it is unaffected.

### C. ReMoM → mom131-source-map (exists)

**Rule:** ReMoM is the naming authority for BinAlgo's recovered source too. The renames go into a checkout of their repo:
by default the ReMoM repo's `binaryalgorithm-bridge` branch in its own worktree, `C:\STU\devel\mom131-bridge`
(`git -C C:\STU\devel\ReMoM worktree add C:\STU\devel\mom131-bridge binaryalgorithm-bridge`). ReMoM's
`tools/upstream_bridge.py` keeps that branch as their `main` + ONE bridge commit, with pushing to them disabled. Their
repo has no license: pushing the branch to a public remote republishes their work.

**Names out of mom131-source-map, from the source:** their repo is a fixed, byte-exact recreation of v1.31, so the
source says where every function is:

| Source | Gives |
|---|---|
| `src/wizards/MODULES.TSV`, `src/magic/MODULES.TSV` | each module of the program and its code segment = the IDA segment's paragraph (`4558 SAVELOAD.C` = `ovr050`) |
| `src/ail/AIL.ASM` | IDA segment `_AIL_` (not in MODULES.TSV) |
| the module's function definitions, in file order | the procedures of that IDA segment by address (Borland C++ and TASM emit code in source order) |

The procedure's position in its segment is the id ReMoM uses (`WZD o050p01`). IDA supplies only the segment layout and
the procedure starts (`in/{WIZARDS,MAGIC}.idb.ida55-functions.json`). The build's `.MAP` (`work/W/WIZARDS.MAP`,
`work/L/MAGIC.MAP`) is a check: every public function placed by source order is where the linker put it (2026-11-12:
WZD 2,076 / MGC 792 agree, 0 differ). Only AIL.ASM has more PROCs than IDA has procedures (114 to 107): its publics
are placed by the `.MAP`, the procs between two of them by order where the counts agree, and 18 internal procs stay
without an address. The repo's `re/*.tsv` tables are not used: 217 of their WZD names no longer occur in the source.

| `.MAP` | IDA |
|---|---|
| resident `ssss:oooo` | `(ssss + 1000h):oooo`, in `segNNN` / `_AIL_` / `SOUND` |
| overlay: `ssss` is a STUBSEG | `stubNNN` starts at paragraph `ssss + 1000h`; the code is in `ovrNNN` at offset `oooo` |

**The function lists and the name map** (each with a `.manifest.json`: checkout, commit, IDA export sha256):

| File | One row per | Columns |
|---|---|---|
| `in/name-snapshots/mom131/mom131_functions.tsv` | mom131 function per program it is linked into | exe, id, segment, proc, function, file, line, linkage, ida_address, map_address, ida_name, located, check |
| `in/name-snapshots/remom/remom_functions.tsv` | ReMoM function with an id comment | exe, id, segment, proc, function, file, line, evidence, ida_address, map_address, ida_name, located |
| `in/name-snapshots/mom131-remom.name-map.tsv` | procedure (both sides joined on exe + id) | exe, id, segment, proc, ida_address, map_address, ida_name, mom131_function/file/line, remom_function/file/line/evidence, names |

`names`: same, different, remom-no-code (ReMoM has only the id comment), mom131-only (no ReMoM id), remom-only. The
map is in EXE order; sort by `mom131_file` or `remom_file` to go from either source. `ida_name` is the name in the IDA
database when the export was taken.

**Programs:** WIZARDS.EXE and MAGIC.EXE are linked from one tree (`src/*/MODULES.TSV`; 48 files are in both). A function
defined in a shared module is one function: its rename applies to both programs. A function each program defines
for itself may get a different name per program (MAGIC's `Unit_Create` in `src/magic/WORLDGEN.C` is ReMoM's
`Create_Unit_NewGame`, WIZARDS' is `Create_Unit`), unless the name is also used in a shared file.

**Tooling** (`mom131_name_sync/`):

| File | Does |
|---|---|
| `mom131_name_sync/mom131_functions.py` | source + IDA export → `mom131_functions.tsv` (the `.MAP` only checks) |
| `remom_name_sync/remom_functions.py` | ReMoM id comments + IDA export → `remom_functions.tsv` |
| `mom131_name_sync/name_map.py` | joins the two → `mom131-remom.name-map.tsv` (`--use-existing`: no new scans) |
| `mom131_name_sync/mom131_names.py` | `.MAP` reading and address conversion (used by the check) |
| `mom131_name_sync/programs.py` | which program(s) link each source file (MODULES.TSV, includes, `src/ail`, `WIZDECL.H`/`MAGDECL.H`) |
| `mom131_name_sync/compare_mom131_remom.py` | join with the ReMoM snapshot, classify, validate → `out/mom131-name-sync/` report, `mom131_renames_from_remom.json` |
| `mom131_name_sync/apply_mom131_renames.py` | whole-word renames in every tracked text file; never inside string literals |
| `mom131_name_sync/reconcile.json` | hand-maintained per-id `entries`: `skip`, or `name` |
| `run_mom131_name_sync.py` | end to end, below |

**Command** (repo root; the IDA exports in `in/` must be current, see Part A step 1):

```powershell
c:/python314/python.exe -B .\run_mom131_name_sync.py
#    --report-only: stop after the report (the function lists and the name map are written).
#    --no-verify: skip the rebuild check.  --commit: fold the renames into the bridge commit.
```

Steps: mom131 functions → ReMoM functions → name map → compare → **halt on problems** → apply (the checkout must have no
uncommitted changes) → build again, **both EXEs must stay identical to v1.31** (names are not in the EXE bytes; a string
literal is never renamed) → lists, map and compare again, 0 renames must remain (the map then has the new names) → `--commit`: `upstream_bridge.py commit`.
On a failed verify the renamed checkout is kept; `git -C C:\STU\devel\mom131-bridge checkout -- .` undoes it.

**Halts (exit code 3):**

| Problem | Meaning | Fix in ReMoM, or reconcile |
|---|---|---|
| ambiguous | ReMoM's scanner tied the id to a function another id also claims | `skip`, or `name` |
| multiple-functions | several ReMoM functions for the id | `skip`, or `name` |
| invalid-name | not a C identifier | `name`, or `skip` |
| not-in-source | the mom131 name is not in the source's code (a function list older than the source) | rerun |
| conflicting-targets | ids disagree about one function, or a name used in a shared file would differ between WZD and MGC | make ReMoM agree, or `skip`/`name` |
| duplicate-target | two functions of one program would get the same name | `skip`/`name` all but one |
| collision | the new name is already an identifier in the program's code that stays | `name`, or `skip` |
| significance-clash | the new name and another identifier agree in their first 32 characters (`-i32`) | `name` (shorter), or `skip` |
| library-name | the new name is a C keyword or a name in the code of the Borland C++ 3.1 headers the source includes (`_fstrcpy` in `STRING.H`; comments and headers no module includes do not count) | `name`, or `skip` |

**Twins.** A function in a file both programs link is one definition with a WZD and an MGC id; ReMoM often tags only
one. The report counts it once: the other id is `twin` (renamed with it), `twin-no-code` or `twin-no-remom`, so
`no-code` and `no-remom` count functions. The name map shows the twin's ReMoM name with `remom_via` = its id.

**Outside the source** (docs, `tools/`, `re/`, `index.html`) a name with one meaning is renamed everywhere. A name the
two programs rename differently (`Unit_Create`: WZD `Create_Unit`, MGC `Create_Unit_NewGame`) is decided per mention:
`re/magic_names.tsv` and `re/current_MAGIC/` are MGC, `re/names.tsv` and `re/current_WIZARDS/` WZD; else the nearest
IDA address within 80 characters that is one program's definition (`Unit_Create (4358:95d5)`); else a `mentions`
entry of `mom131_name_sync/reconcile.json` (`file`, `name`, `near` = text within 120 characters, `program` WZD / MGC /
`keep`); else MAGIC / WIZARDS in the file name or alone on the line. Undecided mentions are left and printed with
file:line; add a `mentions` entry for each.

The `.MAP` check is skipped when the `.MAP` is not from this source (a public C function of the source is missing from
it): build/build.py dates its output 1995-03-03, so file times cannot tell.

### D. 1.31 → other releases (group 1 exists)

**Inputs:** the fresh databases `J:\STU_DASM\<release>\{MAGIC,WIZARDS}.idb`, all built by IDA55-Py
`ida55py/create_idb.py --profile borland16` (one disassembly profile for every release; check one with
`ida55py/disassembly_settings.py`), and the named 1.31 databases' export `in/{MAGIC,WIZARDS}.idb.ida55-functions.json`
(the ReMoM-synced names: run Part B first).

**Group 1, by segment and offset.** 1.40n, 1.50.00, 1.51.00, 1.52.03 and 1.60.00 were patched in place: same EXE
size and MZ header as 1.31 (checked; otherwise the release is group 2; only the relocation count may differ: 1.50.00-1.52.03
WIZARDS.EXE have 4 fewer). That does not make IDA's addresses the same: IDA lays WIZARDS.EXE's overlays end to end,
so an overlay that grows or shrinks moves every later overlay in IDA's address space, although the code did not move
inside them (the game loads overlays by number). 1.52.03 and 1.60.00 WIZARDS do this (1.60.00: `ovr115` +0x70, so
`ovr116`-`ovr147` move +0x70 and `ovr148`-`ovr164` +0x60). So the unnamed release database is exported first and its
segments must match 1.31's by count and name (otherwise HALT); a 1.31 function keeps its offset in its segment when
the segment kept its size; in a segment that changed size it is matched to a function IDA found there, by order and
bytes (similarity >= 0.5); a function that matches nothing is `unplaced` (1.60.00 `ovr115` item making and `ovr147`
`Move_Path_Find`, 1.52.03 `ovr147`: rewritten overlays) and gets no name. The check after the run compares names at
the mapped addresses, so a wrong shift is not caught there: the segment check is what guards it.

**Changed code is judged from the EXE files** (`release_name_sync/exe_layout.py`), not from IDA's bytes. IDA
relocates with its own paragraphs, so a dropped MZ relocation shows up as changed bytes. It also rewrites every overlay
stub entry (`CD 3F off 00` in the file) as `EA off <IDA paragraph>`, so every stub of a moved overlay looks patched.
The comparison is over 1.31's ranges for the function: the load image at header + (address - 0x10000), overlay code at
end of load image + 0x10 (`FBOV`) + the stub header's `fileoff`, plus the relocations there (MZ table; each overlay's
fixup words after its code). A function is `code` changed or `relocations` changed (same file bytes).

For each placed function the generated IDC
clears the range, creates the function (and tails) or fixes its end, copies the name (not IDA's `sub_XXXX`), and
gives a changed function the repeatable comment `<release>: code differs from 1.31` (or `relocations differ`).
For 1.31 itself, the check is still IDA's checksum against the named database's export. It runs on a copy (`idaw.py --work-dir`), saves a packed copy under a new
name and is killed once its marker exists; the copy is exported and checked (every function there, every name right);
then the fresh IDB is kept as `<EXE>.fresh.idb` and the named copy becomes `<EXE>.idb`, with `<EXE>.release-names.txt`,
`<EXE>.changed-vs-131.tsv` and `<EXE>.address-map-vs-131.tsv` (1.31 start -> release start, and how) beside it.
`run_release_maps.py` gathers them into `out/release-maps/` (one table per EXE across releases, one map per release).

```powershell
c:/python314/python.exe -B .\run_release_name_sync.py --release IDA55_MOM131 IDA55_MOM140n IDA55_MOM15000 IDA55_MOM15100 IDA55_MOM15203 IDA55_MOM16000
#   IDA55_MOM131 runs first: its result's export (out/release-name-sync/IDA55_MOM131/) is the official 1.31 code the
#   others are compared with (the named WIZARDS.idb was built from a 4-byte gameplay patch of 1.31).
#   --exe MAGIC / WIZARDS, --no-swap (leave the target alone), --redo (again from <EXE>.fresh.idb).
```

Known: `LUDIV@` (Borland's 5-byte long-division entry; `N_LUDIV@` falls into it) is removed by IDA's analysis each
time the database opens; it is allowed missing (`--allow-missing`) and its name stays as a label. IDA re-splits
`_AIL_register_driver` around a 9-byte gap (a "wrong end", reported, not fatal).

Inside a segment the patches replace code in place, but from 1.51.00 on some rewritten functions no longer start
an instruction at 1.31's boundary: such a function is `patched_missing` (code differs and no function fits 1.31's
range; review by hand) and one IDA's analysis folds into its neighbour is `absorbed`; both keep the name as a label
where IDA allows it, neither is fatal. A missing function whose code is unchanged still stops the run.
`<EXE>.changed-vs-131.tsv` classifies every changed function: `patched` (similarity >= 0.5), `replaced` (NOP fill,
or a far call/jump to new code then NOP fill), `rewritten` (other code in the slot), `range-differs` (IDA cut the
function differently; not compared).

**Group 2, by code.** 1.00, 1.01, 1.10, 1.20 and 1.30 are earlier builds: another EXE size and header, code moved,
and other overlays (1.00 WIZARDS has 111, 1.31 has 115). The same script takes them: a release whose EXE fails the
layout check is matched by code (`release_name_sync/code_match.py`) instead of halting. Each function's code is read
from both EXE files and disassembled with capstone (16-bit). A loose signature masks every operand (immediates,
displacements, branch / call targets, far pointers, relocated words) and is used to match. A strict one masks only
what moves with the code (relocated words, near call / jump targets, far pointers, `[disp16]` addresses) and gives
the status: `same`, `operands-differ` (same instructions, another constant or address) or `changed` (with a
similarity). Matching, in order:
1. `unique`: loose signatures of 8 bytes or more that occur once on each side, anywhere;
2. between the unique pairs that keep their order: `in-gap` (unique inside the gap), then `similar` (aligned in order,
   similarity >= 0.6);
3. `found-in-gap`: a 1.31 function IDA did not create in the release (unreferenced code) is looked for in the
   release's bytes between where its matched neighbours went, first at the expected distance, and is created there;
4. `call-target`: a matched pair with as many calls on each side; a callee not yet matched goes where the release's
   call at the same position goes (through overlay stubs);
5. `stub-target`: overlay stub entries follow the function they load.
Steps 3 and 4 repeat until nothing new is found. Each match also gets `calls_agree` (calls that go to functions
matched to each other); `matches_with_no_call_agreeing` in `<EXE>.release-names.txt` counts the ones worth checking.
1.31 functions with no match are `unplaced` there (`not-found` in the maps): new after that release, or rewritten
(1.31 `ovr158`, AI stack orders, is 26,107 bytes against 17,108 in 1.00). The IDC, verify and swap are group 1's; a
changed function gets the comment `<release>: code differs from 1.31` or `same instructions as 1.31, other operands`.

```powershell
c:/python314/python.exe -B .\run_release_name_sync.py --release IDA55_MOM100 IDA55_MOM101 IDA55_MOM110 IDA55_MOM120 IDA55_MOM130
#   needs out/release-name-sync/IDA55_MOM131/ (run IDA55_MOM131 first). The unnamed export in
#   out/release-name-sync/<release>/<EXE>/fresh-export/ is reused when present (--redo exports again).
```

**The demo** (`J:\STU_DASM\IDA55_MOMDEM\MAGIC.idb`, MAGIC.EXE md5 `728725c29133`, `MOMDEM.ZIP` 1994-08-07): one
combined program with code from both 1.31 programs. `--release IDA55_MOMDEM` matches it by code against 1.31 WIZARDS
and against 1.31 MAGIC (as group 2). A demo function claimed by both takes the name of the better match: `unique` >
`in-gap` > `stub-target` > `call-target` > `found-in-gap` > `similar`, then similarity; on a tie the WIZARDS name
(Jim's choice, 2026-11-26). Names stay exactly as in the 1.31 IDBs, so library functions keep their program's usage
prefix (`UU_isascii` from WIZARDS, not `RP_isascii` from MAGIC). A name is never given to two demo functions.
Reports next to the IDB: `MAGIC.release-names.txt`, `MAGIC.demo-map-vs-131.tsv` (every named demo function, the 1.31
program and address it came from, how, status, the losing claims) and `MAGIC.not-in-demo.tsv`.

```powershell
c:/python314/python.exe -B .\run_release_name_sync.py --release IDA55_MOMDEM
```

**ITEMMAKE** (`--itemmake --release <each MoM release>`; three EXEs: 1.00; 1.01–1.31; 1.40n–1.60.00): matched like
the demo against 1.31 WIZARDS and MAGIC, after Part 0. The lib-match library addresses keep their names and no other
function takes a library name; a `similar` match needs similarity 0.80 (another program, not another build: 1.31's
`Load_SPELLDAT` 0.65 and `PageFlip_FX` 0.70 were other routines), a non-unique match with changed code 0.85 (1.31's
`Add_Item` 0.83), and a non-unique match that runs on into a function IDA has is not used (1.00's
`Redraw_Expanding_Box_Lines` was the tail of the routine before it). The database before these names
is kept as `ITEMMAKE.fresh.idb`; reports `ITEMMAKE.release-names.txt`, `ITEMMAKE.itemmake-map-vs-131.tsv`,
`ITEMMAKE.not-in-itemmake.tsv`.

```powershell
c:/python314/python.exe -B .\run_release_name_sync.py --itemmake --release IDA55_MOM100 IDA55_MOM101 IDA55_MOM110 IDA55_MOM120 IDA55_MOM130 IDA55_MOM131 IDA55_MOM140n IDA55_MOM15000 IDA55_MOM15100 IDA55_MOM15203 IDA55_MOM16000
```

### E. MoO1: MoO2 names, then 1.3 → other releases (2026-12-02)

**The named databases** are `IDA55_MOO1130\{orion,starmap}.idb`, byte-identical on C: and J:. Their names come
from three places:
- the moo1_130 source names, which P6 wrote in;
- Part 0's library names;
- the MoO2 names, applied in step 1 below.

IDA loaded them at paragraph 0, not 0x1000. starmap.idb was built from another crack of 1.3 (`C:\moore\starmap.exe`,
no longer on disk).

**1. MoO2 names.** The `rename` rows of `in/moo2-names/{ORION,STARMAP}.moo2-names.tsv` (149 each on 2026-12-02)
go in through a work copy. The plan is built from the table and written to
`out/rename-plan/<EXE>.moo2-names.plan.json`. The renamed copy is exported and every new name is checked at its
`ida_start`. `--copy` names the J: twin, which gets the same result on `--swap`. Afterwards, re-export `in/moo1`, then
rebuild the MoO2 tables (their rows turn to `same`) and the mesh.

```powershell
c:/python314/python.exe -B .\run_rename_plan.py --moo2-names in/moo2-names/ORION.moo2-names.tsv --idb C:\STU_DASM\IDA55_MOO1130\orion.idb --copy J:\STU_DASM\IDA55_MOO1130\orion.idb --swap
c:/python314/python.exe -B .\run_rename_plan.py --moo2-names in/moo2-names/STARMAP.moo2-names.tsv --idb C:\STU_DASM\IDA55_MOO1130\starmap.idb --copy J:\STU_DASM\IDA55_MOO1130\starmap.idb --swap
c:/python314/python.exe -B -c "import run_release_name_sync as rs; from pathlib import Path; [rs.export(Path(rf'C:\STU_DASM\IDA55_MOO1130\{n}.idb'), Path('in/moo1')) for n in ('orion', 'starmap')]"
```

**2. The official 1.3 (the base).** `J:\STU_DASM\IDA55_MOO1130_official\{ORION,STARMAP}.EXE` are the MOOV13 EXEs
(STARMAP uncracked). Their fresh `--profile borland16` IDBs have the named ones' segments, every address +0x10000.
`run_release_name_sync.py --game moo1` does the following:
1. Moves the named export onto those addresses (`<EXE>.named-source.json`). It halts if any segment does not move
   by exactly 0x10000.
2. Copies functions and names as for MoM 1.31. Code is not compared: IDA's relocated bytes differ at paragraph 0,
   and STARMAP's named input is gone.

That database is then the reference for the older releases, as MoM's `IDA55_MOM131` is.

**3. The older releases**, all matched by code (Part D group 2): no older release has 1.3's size.

| Folder (J:\STU_DASM) | Release | ORION placed / 904 | STARMAP placed / 1,713 |
|---|---|---|---|
| `IDA55_MOO1120` | 1.2 (MOOV12) | 863 | 1,668 |
| `IDA55_MOO1_1993-10-08` | patch of 1993-10-08 | 856 | 1,642 |
| `IDA55_MOO1_1993-09-27` | patch of 1993-09-27 (MOO0927A) | 840 | 1,630 |
| `IDA55_MOO1_1993-09-10` | first release | 833 | 1,623 |

The unplaced ones are new in 1.3 or rewritten. The reports beside each IDB:
- `<EXE>.release-names.txt`
- `<EXE>.changed-vs-130.tsv`
- `<EXE>.address-map-vs-130.tsv`

The unnamed database is kept as `<EXE>.fresh.idb`. Changed functions get the repeatable comment
`<release>: code differs from 1.3` (or `same instructions as 1.3, other operands`).

```powershell
c:/python314/python.exe -B ..\..\IDA55-Py\ida55py\create_idb.py --profile borland16 J:\STU_DASM\<folder>\ORION.EXE J:\STU_DASM\<folder>\STARMAP.EXE   # once per new folder
c:/python314/python.exe -B .\run_release_name_sync.py --game moo1 --release IDA55_MOO1130_official IDA55_MOO1120 IDA55_MOO1_1993-10-08 IDA55_MOO1_1993-09-27 IDA55_MOO1_1993-09-10
#   IDA55_MOO1130_official runs first and rebuilds <EXE>.named-source.json from in/moo1 each time; --redo to rerun.
```

### F. MoO2: every release from its own debug symbols (2026-12-02)

Every MoO2 ORION2.EXE carries its own Watcom debug information, ending in the `0x8386` trailer. That gives the
original linker symbols for every routine, so **no release is matched to another**. Each is named from its own
symbols, as 1.31's ORION2.idb was by P6.

`run_moo2_versions.py` takes each version through these steps:
1. **The EXE.** ORION2.EXE is pulled from its archive and md5-checked. It reads the symbols with moo2-source's
   `tools/wdbg.py` and `le_info.py`, imported from the read-only clone; nothing is written there.
2. **The LE image.** It writes `ORION2.LE`: the application MZ + LE, without the DOS/4GW loader in front and without
   the debug info.
3. **The IDB.** It creates `ORION2.idb` with IDA55-Py `create_idb.py --profile watcom32le` (1.31's settings,
   `ORION2-pre-p6.idb`).
4. **The names** go in on a work copy:
   - Every code symbol becomes a named function, at its object base + offset.
   - A register-call routine (`Name_`) inside an IDA function splits it off.
   - Any other symbol inside a function (`___begtext`, assembly labels, constant tables in the code segment) is only
     named.
   - A name several modules define gets `__MODULE`, P6's form (`Update_Fields___COLBLDG`).
5. **Check and swap.** It exports the result and checks that every symbol's name is at its address. The unnamed
   database is kept as `ORION2.fresh.idb`. `ORION2.symbols.tsv` and `ORION2.version-names.txt` are written beside it.

| Folder (J:\STU_DASM) | Version | ORION2.EXE | Functions named | Labels only |
|---|---|---|---|---|
| `IDA55_MOO2110` | 1.1 | `bef5dfc21965` | 5,482 | 104 (57: MSG.C format strings in code) |
| `IDA55_MOO2120` | 1.2 | `212fd0303f81` | 5,483 | 103 |
| `IDA55_MOO2130` | 1.3 | `a15258bd05c5` | 5,551 | 37 |
| `IDA55_MOO2131D` | 1.31 German | `921969283f9c` | 5,554 | 38 |

**1.2** exists only as the 1.1 → 1.2 updater `MOO2V12.EXE` (RTPatch). Its ORION2.EXE was made by running the updater
in DOSBox-X over a copy of 1.1's ORION2.EXE, BEAMS.LBX, FONTS.LBX and HELP.LBX. The result says "Version 1.2",
built Nov 21 1996, with its debug info intact. `J:\STU_DASM\IDA55_MOO2120\ORION2.EXE` is that file.

```powershell
c:/python314/python.exe -B .\run_moo2_versions.py                      # every version; --version ..., --redo, --no-swap
```

### Project name maps (moo1_130, moo2-source; starlords_1993 later)

starlords_1993 has no map yet: until it has Star Lords source that builds to STARLORD.EXE, the mesh has no `match`
edges for it. Its inputs from here are the ledger's `IDA55_SL` rows (`run_starlords_map.py`) and the Ghidra export
(`J:\STU_DASM\IDA55_SL\ghidra-export\`, `run_ghidra_decomp.py`).


The rebuild projects keep their own names until they are finished and frozen; then copies of them can take ours
(or ours theirs). Until then `run_project_name_maps.py` maps them. It writes
`in/project-name-maps/<project>.<EXE>.name-map.tsv`, built from two sources:
- the function mesh's `match` edges: the project definition compiles to exactly these bytes;
- the current IDB dumps.

Each row gives:
- the project's name, file and line;
- our IDB's name and address now;
- `same` (y/n);
- the mesh level.

`same` allows Watcom's trailing `_`, Borland's leading `_` and a shared static's module suffix. The counts on
2026-12-02:

| Map | Project functions | Same | Differ |
|---|---|---|---|
| moo1 ORION | 616 | 464 | 152 (149 of them the MoO2 names of step E1) |
| moo1 STARMAP | 1,085 | 934 | 151 |
| moo2 ORION2 | 3,621 | 3,598 | 23 (linker aliases, renamed statics) |

Rebuild after the mesh is rerun: `.venv\Scripts\python.exe -B run_project_name_maps.py`.

## Order

0. Part 0, once per database (again only if the libraries or the maps change): `run_library_names.py --apply`, swap
   the renamed copies in, then refresh `in/` (`run_ida55_dump_and_split.py`).
1. Part B: `run_remom_name_sync.py`. It runs Part A (`run_rename_sync.py`, so MGC follows), then
   `run_ida55_dump_and_split.py`, so `in/*.asm` and the split `out/` see the new names.
2. Part A alone, when only WZD/MGC changed: `run_ida55_dump_and_split.py` → `run_rename_sync.py` →
   `run_ida55_dump_and_split.py` again.
3. Part C: `run_mom131_name_sync.py`, after the IDA exports in `in/` are current.
4. Part D: `run_release_name_sync.py --redo --release ...`, after Part B, so the releases get the new names.
5. Part E, when the MoO2 tables or the MoO1 1.3 names change: step 1, re-export `in/moo1`, then
   `run_release_name_sync.py --game moo1 --redo --release ...` (base first).
6. Part F only for a new MoO2 version: the symbols do not change.
7. The function mesh, then `run_project_name_maps.py`.
8. Then run the color sync ([COLOR_SYNC_PROCESS.md](COLOR_SYNC_PROCESS.md)) and/or take the name snapshots ([NAME_SNAPSHOT_PIPELINE.md](NAME_SNAPSHOT_PIPELINE.md)).
