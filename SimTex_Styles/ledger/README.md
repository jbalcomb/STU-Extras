# Name ledger: schema

The agreed schema, 2026-12-10. Written by the Piethawn name-sync session (MoO2_Debug) from SimTex_Styles' draft
(`doc/Ledger-Schema-Proposal.md`, 2026-12-09), checked against Piethawn's code and the IDA folders. Changes from the
draft are listed at the end; "First build" (2026-12-15) lists what the build settled.

Build and check (Piethawn; capstone is needed, so `C:/Python314/python.exe`, not Piethawn's `.venv`):

    C:/Python314/python.exe -B function_mesh/ledger_build.py
    C:/Python314/python.exe -B function_mesh/ledger_check.py

The ledger is the one record of what every routine in Master of Orion 1, Master of Magic and Master of Orion 2 is
called, and why. At the cutover it replaces ReMoM as the source of names for SimTex's routines: the apply step
writes its names into every target, and the drift check reports any target that disagrees. Until the cutover,
nothing reads it, and ReMoM's names stay canonical (ReMoM's rule of 2026-11-26).

ReMoM is not frozen. Only the names of SimTex's routines come from the ledger. ReMoM's own code (platform layer,
helpers, anything not in the original EXEs) is outside it.

## Name authority

Highest first:

1. **Compiler runtime library**: the name in the compiler's own code (Borland C++ 3.1 for MoM and MoO1, Watcom for
   MoO2). Piethawn Part 0 (`run_library_names.py`, `run_lib_match.py`).
2. **MoO2 debug symbols**: ORION2's own routines, and every MoM / MoO1 routine joined to one by an accepted `same`
   or `descendant` pair.
3. **SimTex_Styles' decision**: everything else.

**Civizard** (Majutsu no Keifu, the PlayStation port, `IDA55_CMK`) is a hint, not a tier: SimTex handed its code
to the porting studio, which changed as little as it could, so the port's own names of things (its overlay and file
names, its strings and structure) are evidence a tier 3 decision weighs (Jim, 2026-12-19). Names the Civizard
RE project gave in Ghidra are that project's, not the port's, and carry none.

ReMoM's names, drake178's IDA labels and other projects' names carry no authority. A tier 3 name that happens to
equal an old name is still SimTex_Styles' decision; nobody records or credits the coincidence.

## Files

All in `C:\STU\devel\STU-Extras\SimTex_Styles\ledger\`.

| File | One row per | Written by |
|---|---|---|
| `routines.tsv` | routine | Piethawn (generated) |
| `releases.tsv` | routine in a release | Piethawn (generated) |
| `pairs.tsv` | pair of routines | Piethawn proposes; Jim and SimTex_Styles review |
| `names.tsv` | name given to a routine | tiers 1-2: Piethawn (generated); tier 3: SimTex_Styles (by hand) |
| `segments.tsv` | MoM / MoO1 code segment: its source file name | SimTex_Styles (by hand) |
| `dsegs.tsv` | MoM DGROUP (DS) range: the source file that owns its data | SimTex_Styles (by hand) |

### Format

- Tab-separated, UTF-8 without a BOM, header row first, no comment lines.
- LF line ends in the repository (`.gitattributes`: `SimTex_Styles/ledger/*.tsv text eol=lf`). Readers accept
  CRLF too.
- A cell never holds a tab or a line break. An empty cell means "none" (no `-`).
- Rows are sorted by their key columns, so a rebuild gives a small diff.
- Dates are `YYYY-MM-DD`, the day the row was decided. Never a file's modification time.
- Hex addresses are uppercase, without `0x`, zero-padded to 6 digits (`014B30`).

### Keys

- **Game**: `MOO1`, `MOM`, `MOO2`, in release order. Star Lords (`IDA55_SL`) is a MOO1 release, and Civizard
  (`IDA55_CMK`) a MOM release, port code included.
- **EXE**: the file name without `.EXE`, uppercase: `ORION`, `STARMAP` (MoO1); `WIZARDS`, `MAGIC`, `ITEMMAKE`
  (MoM); `ORION2` (MoO2).
- **Routine**: `<GAME>.<EXE>.<ref_addr>`, e.g. `MOM.WIZARDS.012B6A`. `ref_addr` is the routine's start in its
  game's reference database, as that database's linear address:

  | Game | Reference database | Address |
  |---|---|---|
  | MOM | official 1.31: `J:\STU_DASM\IDA55_MOM131\{WIZARDS,MAGIC,ITEMMAKE}.idb` (WIZARDS.EXE md5 `4123a5e1...`, MAGIC.EXE `aabf5c93...`) | IDA linear, load image at `10000`. The named `C:\STU_DASM\IDA55_MOM131` databases have the same addresses (their WIZARDS.EXE has a 4-byte gameplay patch). |
  | MOO1 | official 1.3: `J:\STU_DASM\IDA55_MOO1130_official\{ORION,STARMAP}.idb` | IDA linear, load image at `10000`. The named `IDA55_MOO1130` databases (C: and J:) loaded at paragraph 0: their addresses are `+10000` here. Part E halts if any segment moves by anything else. Piethawn's `in/moo2-names/{ORION,STARMAP}*` tables still use paragraph-0 addresses; the ledger build converts them. |
  | MOO2 | 1.31: `C:\STU_DASM\IDA55_MOO2131\ORION2.idb`, the database P6 named (swapped in 2026-12-02; export `Piethawn/in/moo2/ORION2.idb.ida55-functions.json`) | LE linear. `J:\STU_DASM\IDA55_MOO2131\ORION2.idb` is an older, pre-P6 database: not used. |

  A routine that no reference database holds (code only a release has: Star Lords, the demo, MoM 1.00-1.30 code
  gone by 1.31, Civizard) is keyed in the oldest release that holds it: `<GAME>.<EXE>@<release>.<addr>`, with the
  release folder name and that IDB's linear address in its releases rows' width (`MOO1.STARLORD@IDA55_SL.0023D2`,
  `MOM.WIZARDS@IDA55_MOM100.042904`, `MOM.COMBAT@IDA55_CMK.8004F474`). Its copies in later releases are releases rows,
  as for any routine; a copy in a second EXE of the same release (Star Lords' STARLORD and VORTEX) is a routine of its own,
  joined to the first by an accepted same pair (one routine has one row per release), the tier 3 name on the first. Civizard's port code (the porter's CD, pad, GPU and memory-card code) has `kind` `port`: not
  SimTex's code, but named at tier 3 in SimTex's style so the port's IDBs read as one program; Psy-Q SDK code stays
  `library` (SimTex_Styles, 2026-12-27). The community patches' own code (1.40n-1.60: Insecticide and the patches after it, by
  people other than SimTex) has `kind` `patch`, named at tier 3 in SimTex's style by its job; a 1.31 routine the patch
  rewrote in place keeps its key, with a releases row of `code` `rewritten`, and a 1.31 routine the rewrite absorbed
  has no row in that release (Jim, SimTex_Styles, 2026-12-28).

  A routine never changes its key. If its start was wrong (IDA split or joined functions), the old row is withdrawn
  (`status` in routines.tsv) and a new routine is added; rows elsewhere that name the old key are moved by hand.
- **Release**: the database folder name. For `IDA55_MOO2131` that is the C: folder (above); every other release is
  in `J:\STU_DASM`.

  | Game | Releases (oldest first) | Origin |
  |---|---|---|
  | MOO1 | `IDA55_SL` (Star Lords, May 1993), `IDA55_MOO1_1993-09-10`, `IDA55_MOO1_1993-09-27`, `IDA55_MOO1_1993-10-08`, `IDA55_MOO1120`, `IDA55_MOO1130_official` | SimTex |
  | MOM | `IDA55_MOMDEM`, `IDA55_MOM100`, `IDA55_MOM101`, `IDA55_MOM110`, `IDA55_MOM120`, `IDA55_MOM130`, `IDA55_MOM131` | SimTex |
  | MOM | `IDA55_CMK` (Civizard, PlayStation) | SimTex code, ported by the studio SimTex handed it to (a hint for names; see Name authority) |
  | MOM | `IDA55_MOM140n`, `IDA55_MOM15000`, `IDA55_MOM15100`, `IDA55_MOM15203`, `IDA55_MOM16000` | community patches (not SimTex code changes) |
  | MOO2 | `IDA55_MOO2110`, `IDA55_MOO2120`, `IDA55_MOO2130`, `IDA55_MOO2131`, `IDA55_MOO2131D` | SimTex |

  Star Lords (`IDA55_SL`) is Microsoft C 6, NE format, not Borland: no routine byte-matches MoO1. Its ledger EXEs are
  `STARLORD` and `VORTEX` (`*.fresh.idb`; Jim's hand-made IDBs beside them carry no authority); START, TEST, SETUP and
  FILES are not ledger EXEs. Addresses: IDA linear as the fresh IDB loads the NE segments, `cseg01` at 0, the
  segments in NE table order, no `+10000`; the map halts if IDA's segment count differs from the NE table's or the
  first segment is not at 0. A pair by `strings` alone needs two or more unique strings, or one that is an LBX file
  name; a single ordinary word waits for `call-target` or `shape` (SimTex_Styles, 2026-12-19).

Only routines (functions) are in the ledger. Labels (Borland heap labels, MoO2 symbols inside a function: assembly
labels, `___begtext`, constant tables in code) and data are left out for now.

### routines.tsv

Generated from the reference databases' exports. Piethawn rebuilds it; nobody edits it by hand.

| Column | Contents |
|---|---|
| `routine` | key |
| `game`, `exe` | as in the key |
| `ref_addr`, `ref_end` | start and end (exclusive) in the reference database; Piethawn's `REF_END_FIX` corrects a function IDA ended too early (MOM.WIZARDS.07C19F) |
| `segment` | the IDA segment there (`seg000`, `ovr087`; ORION2: the LE object) |
| `file_offset` | where the routine's code starts in the reference EXE |
| `kind` | `code` (SimTex's), `port` (Civizard's port-only code, the porter's, named at tier 3), `patch` (a community patch's own code, 1.40n-1.60, named at tier 3), `library` (not SimTex's to name: a compiler runtime name from Part 0, or code inside a Borland C++ 3.1 library module the code matcher places (OVERLAY.LIB's OVRINFO-class data segments too: OVRDAT's `__BootHandler`), or in AIL 2.14's AIL.OBJ; in ORION2, the Watcom runtime and the third-party libraries (Miles AIL, RAD Smacker, Greenleaf CommLib) by debug-info module, and a routine with no debug symbol between two routines of those; unnamed ones wait for a library-tier name; where the library has none and never will (OVERLAY.LIB's internals: no public, no source), SimTex_Styles names them at tier 3 in the library's own style, source `SimTex_Styles (library code, no public)`), or `stub` (an overlay stub entry, a 5-byte jmp far into its overlay: never named in the ledger; the apply step writes `j_<target's name>`; where two or more stubs of one IDB jump to one routine, each takes its slot offset as a suffix and none keeps the plain name: `j_Skip_Move_Path_Call_002A`, SimTex_Styles 2026-12-28) |
| `symbol` | MOO2 only: the Watcom linker symbol from the debug info (`main_`, `Update_Fields_`). The apply step renders ORION2 names from it. |
| `moo2_module` | MOO2 only: the module the debug info gives (`F:\WLIBS\animate\animate.c`) |
| `remom_id` | MOM only: the ReMoM procedure id in the function mesh's form (`WZD o140p03`, `MGC s014p01`: segment number 3 digits, procedure 2), from the mesh's ReMoM markers; the counterparts table's `s14p01` is read the same. A cross-reference that lets the apply step find the routine in ReMoM's C; never a key. ReMoM has ids for about 2,100 procedures; ReMoM compiles one C function per WIZARDS/MAGIC group, so one id in a group reaches all of it. |
| `mesh_key` | the function mesh's key (`WZD@007530`) |
| `status` | `active` or `withdrawn` |
| `note` | why a routine was withdrawn, and which routine replaced it; `stub of <routine>` on a stub; `in <LIB> <module>, no public` on unnamed library code (Borland C++ 3.1 modules, AIL 2.14's AIL.OBJ); ORION2: the third-party library (`Miles AIL`, `RAD Smacker`, `Greenleaf CommLib`), or `in <module>, no symbol` / `between <module> and <module>, no symbol` on library code with no debug symbol |

### releases.tsv

Where each routine is in each release. Generated from Piethawn's release maps (`out/release-maps/`: Part D for MoM,
Part E for MoO1) and, for MoO2, from each version's own debug symbols (Part F: the same symbol in the same module is
the same routine; no matching). The reference release has a row too.

A row means the release's function is that routine. A function that holds only part of a routine gets no row. Where a
port split a routine across functions, the row goes to the function the routine's callers call (its entry), code
`changed`; a piece reached only from that entry gets no row. A function that inlines what its routine calls is
still that routine (`changed`); one that merges routines where neither calls the other is neither and gets no row.

| Column | Contents |
|---|---|
| `routine` | key |
| `release` | release folder |
| `exe` | the EXE in that release (the MoM demo has only `MAGIC`, holding code from both 1.31 programs; Star Lords `STARLORD`, `VORTEX`) |
| `addr` | start in that release's database |
| `how` | `reference`; MoM / MoO1: the release map's match as it writes it (1.00-1.30 and MoO1: `unique`, `in-gap`, `similar`, `found-in-gap`, `call-target`, `stub-target`; MoM 1.00-1.30 also, from Piethawn `run_release_gap_map.py`: `gap`, a run of unplaced functions between two placed ones whose anchors' 1.31 partners bound just as many unclaimed 1.31 functions, paired in order, sizes within 2x (an overlay split across two adjacent 1.31 segments counts), and `gap-calls`, a pair inside such a gap whose calls to placed routines agree (2 or more shared, Jaccard 0.5 or more), each the other's unique best, refused when another unclaimed 1.31 routine in the gap has the same callee set, scores within 0.1 Jaccard of it, or is within 0.1 byte similarity of it (a near twin: Clipped_Print_Far / Print_Far); 1.40n-1.60.00: `same`, `matched`, `segment-shifted`; the demo: its map's `how`; Star Lords: `strings`, `call-target`, `shape`; Civizard: `cmk-repo`, a pair from the Civizard RE repo's `re/wizards_names_mom.tsv`, joined by MoM 1.31 address); the demo, Star Lords, Civizard, MoM 1.00-1.20 and the 1993 MoO1 betas also `xmatch`, a pair from Piethawn's description matcher (`out/xmatch`: both sides described without names, matched by text and placed neighbours) that a code read confirmed and SimTex_Styles accepted; release-only routines: `reference` in their own release, and `review` for a function SimTex_Styles' tier-3 review of the release-only functions placed on a routine (one name given twice, or a hold reading "placement: ... a releases row on that routine"; Piethawn `run_release_routines.py`); MoO2: `symbol` |
| `code` | compared with the reference, in the release map's own word: MoM 1.00-1.30 `same`, `operands-differ`, `changed`, `absorbed` (`gap` / `gap-calls` rows: `same` or `changed`, raw bytes); MoM 1.40n-1.60.00 `same`, `patched`, `relocation-only`, `rewritten`, `replaced`, `needs-review`, `label-only`; MoO1 `same`, `operands-differ`, `changed`; Star Lords `similar` (similarity 0.70 or more) or `changed`, a shape measure, never `same`; Civizard the repo's own mark, lower case: `checked`, `read`, else `provisional` (`xmatch` rows: `read`, our code read); the `xmatch` rows of the demo, MoM 1.00-1.20 and the 1993 MoO1 betas: `same` or `changed`, from the code read; `review` rows: `same` (identical bytes) or `changed` with the byte similarity, Civizard `read`; MoO2 `same` or `changed` (instructions with addresses blanked, capstone 32-bit) |
| `similarity` | where the release map gives one (the demo, MoO1 `changed`, MoM `gap` / `gap-calls`: a byte SequenceMatcher ratio, Star Lords: the mean of the size, call count + 1 and string Jaccard ratios) |

A routine with no row for a release is not placed there (new later, or rewritten).

### pairs.tsv (final)

Two routines that are one routine in different EXEs or games. A name given to one goes to the other through an
accepted `same` or `descendant` pair.

| Column | Contents |
|---|---|
| `a`, `b` | the two routines. `a` is the earlier: by game (MOO1, MOM, MOO2), then by EXE in the order above, then by address. |
| `kind` | `same`: the same code, apart from the compiler. `descendant`: the same SimTex routine, engine or game code alike, carried into the later game and changed there (same job, same place in the call graph; module agreement is evidence, not a condition). `analogue`: written separately for the same job. It carries no tier 2 name, but its name is SimTex_Styles' first candidate for the tier 3 name (with MoM's noun for a MoO2-only one: City for Colony, Unit for Ship); another is chosen only where that name is already another routine's in the same EXE. |
| `status` | `proposed`, `accepted` or `rejected` |
| `source` | where the pair came from: `code compare` (same code, below; `; orion_mom_match <how>` or `; starmap_mom_match <how>` added where moo1_130's match agrees), `mesh MATCH`, `moo2_lineage`, `moo2_names review` (analogue proposals), `counterparts <id>` (the counterparts table), `hand` |
| `evidence` | why: the tests' results, the code facts. A `¿ ... ?` from the counterparts table is quoted word for word. |
| `reviewer` | `Jim`, `SimTex_Styles`, or `rule`; empty while `proposed`. The person who decided (a rejection SimTex_Styles made and Piethawn recorded is `SimTex_Styles`). |
| `date` | the day of the review; while `proposed`, the day it was proposed |

Rules:
- A `same` pair proven by code (mesh MATCH, MoO1-MoM byte match, one definition linked into several EXEs) is
  `accepted`, reviewer `rule`.
- A `descendant` pair is applied only once a person accepts it.
- Piethawn's rebuild never rewrites a row a person reviewed (`reviewer` `Jim` or `SimTex_Styles`): its `status`,
  `reviewer`, `date` and `evidence` stay as they are. Rows by `rule` are derived again on every build (a better
  rule or a corrected input changes them). Rows still `proposed` keep their date and get fresh evidence.
- A rejected pair stays in the file, so it is not proposed again.
- An `analogue` pair is recorded for reference; its status says whether a person agrees it is an analogue.

### names.tsv (final)

| Column | Contents |
|---|---|
| `routine` | key |
| `name` | the name as C (or assembly) source writes it: `Set_Animation_Palette`, `isascii`, `main`. Not a linker form: no Watcom `_` suffix, no Borland `_` prefix, no `__MODULE`. The apply step renders those per target. |
| `tier` | `1`, `2` or `3` |
| `source` | tier 1: `<library> <module>` (`CM.LIB ABS`, `C0M.OBJ c0.ASM`, `AIL.OBJ AIL.ASM`). Tier 2: `ORION2 symbol <linker symbol>`. Tier 3: `SimTex_Styles`. |
| `reason` | why this name. Tier 3: required (the routine's job, the evidence for SimTex's style, the counterparts weighed). Tiers 1-2: may be empty; the source says it. |
| `date` | the day it was decided |

- Tier 2 rows are only on MOO2 routines. A MoM or MoO1 routine gets a MoO2 name through its group (below), not
  through a row of its own.
- At most one row per routine. Git is the history: a changed name replaces its row.
- Piethawn's rebuild rewrites the tier 1 and tier 2 rows and never touches tier 3 rows. SimTex_Styles writes only
  tier 3 rows.

### segments.tsv

One Borland code segment (or overlay) is one source module, so a segment's name is a file name. MoO2's debug info is
the only list of SimTex's own file names (`F:\WLIBS\fonts\fonts.c`, `D:\MOX\DIPLOMAC.C`): a segment takes the
module that holds most of its routines' carried MoO2 partners (`same` / `descendant` groups; analogues only where
nothing is carried, and the row says so). The extension is the language the rebuilds prove (mom131-bridge,
moo1_130: TASM `.ASM` or BCC `.C`), never MoO2's, which rewrote much of the 16-bit assembly in C. One stem per EXE
(one `.OBJ` per module): a second file on a stem takes SimTex's digit, cut to 8 as MoO2's `CMBTFIR2`, `MAINSCR2`,
`mouse2.asm` (Jim, 2026-12-18). The rebuilds' own file names (UTIL.C, PIC.C, HEAP.C) and ReMoM's are no evidence.
Upper case, 8.3.

Where nothing is carried, in this order: the MoO2 module of the segment's analogues, where they cluster and fit the
job (MoM's nouns, as for routines: COLCALC.C -> CITYCALC.C); SimTex's own word from the game's LBX names
(CONQUEST.C, WIZLAB.C, SPLMASTR.C); Civizard's overlay word, where one port overlay holds that segment's job
alone (OVR/LVUP.BMF: LVUP.C; OVR/SETTING.BMF: SETTING.C); ours, from the job, in MoO2's style (CMBT for combat, short 8.3 stems). A
program's main file takes the EXE's name (WIZARDS.C). A segment of empty routines only takes a location name
(OVR053.C), as Jim's empty routines do.

Civizard's overlays are the port's regrouping by screen, not SimTex's files: they cut across MoM's segments
(ovr076 went to CARTG and HISTORY, ovr127's merchant to MERCHANT, ovr136's global enchantments to GEFFECT), so a port
overlay name is a word for a job, never a file name over carried MoO2 evidence or SimTex's LBX word
(SimTex_Styles, 2026-12-19).

A stub segment (`stubNNN`, the overlay manager's entries) has no row: it belongs to overlay `ovrNNN` and takes its
file name. Library segments carry the library's name with status `library` (CM.LIB, AIL.ASM, OVERLAY.LIB).

| Column | Contents |
|---|---|
| `game`, `exe`, `segment` | the segment as routines.tsv names it |
| `start`, `end` | first routine's start, last routine's end, in the reference database |
| `file` | the file name; empty while `open` |
| `status` | `settled`, `proposed` (Jim to confirm), `open`, or `library` |
| `evidence` | the MoO2 modules and counts, the language, the collision |
| `date` | the day decided |

### dsegs.tsv

Each module's initialized data (`_DATA`) and uninitialized data (`_BSS`) sit in DGROUP in link order, one range per
module, so a DS address has one owning file, as a code address does. The ranges come from the binary rebuild
(mom131-source-map), which links byte-identical EXEs: its link order (`build/<EXE>.RSP`) and each `.OBJ`'s SEGDEFs
(lengths, alignment), checked against its detailed WIZARDS.MAP (all 286 contributions equal). A rebuild module takes
our file through the code: the module whose code starts a segment takes that segment's file (all 154 WIZARDS and
all 51 MAGIC modules). The rebuild's module names are no evidence; only its link order and lengths are.

The bytes fix the order and the total, not every edge: `_BSS` has no bytes, and a variable can move across a `_DATA`
edge without changing them. So each range is checked against the 1.31 code: what each data item is used by (IDA's
memory references, plus immediate offsets of string literals, which Borland keeps in the using module's `_DATA`).
Every WIZARDS string referenced (488) lies in a range of a file that uses it. An edge where an item is used only by
the neighbour moves to it, or is noted as open. The main file (WIZARDS.C, MAGIC.C) holds the shared game globals, so
most of its items are used elsewhere. DS offsets equal IDA's `dseg:` offsets. Names of the data items are not here.

| Column | Contents |
|---|---|
| `game`, `exe` | as in segments.tsv |
| `class` | `_DATA` or `_BSS` |
| `start`, `end` | DS offsets (hex), end exclusive |
| `file` | the owning file, as segments.tsv names it (CM.LIB for the Borland startup and runtime data) |
| `status` | `settled`, `proposed` (Jim to confirm), or `library` |
| `evidence` | the rebuild module and length, the reference counts, open edges |
| `date` | the day decided |

## How a routine's name is resolved

1. The routine's **group**: the routine and every routine joined to it through accepted `same` and `descendant`
   pairs (followed transitively).
2. The group's name is the name of its highest tier (1 before 2 before 3) among the rows on its routines.
3. A routine whose group has no name has no ledger name. The apply step leaves it as it is in each target, and the
   drift check lists it: that list is SimTex_Styles' work list.

A tier 3 row may sit on any routine of a group (usually the MoM one); it names every member. Name it once per group.

## Ledger check

Run before every commit to `ledger/`, and by the apply step. Errors stop the apply.

Errors:
- a file breaks the format (wrong header, wrong column count, unsorted, duplicate key);
- a row names a routine not in routines.tsv, or a withdrawn one;
- a pair whose `a` is not earlier than `b`, or with an unknown kind, status or reviewer;
- a group with two routines in one EXE (MoM variants copied from one routine, `Clipped_Fill` from `Fill`, are not
  pairs);
- two names of the same tier in one group;
- a tier 3 row with an empty reason;
- one rendered name on two routines of one namespace, after rendering. A namespace is one EXE, except ReMoM's C,
  where WIZARDS and MAGIC are one (see "ReMoM's C: one namespace" below).

Warnings:
- a tier 3 row in a group that also has a tier 1 or 2 name (usually a pair accepted after the tier 3 decision). The
  higher tier wins; SimTex_Styles removes the row.
- a `proposed` pair older than 30 days;
- a MoM routine with no `remom_id` (the apply step can't reach it in ReMoM's C).

## Apply step and drift check (Piethawn)

The apply step doesn't exist yet. The drift check (`function_mesh/ledger_drift.py`) covers moo1_130, the named MoM 1.31 IDBs (through their function dumps), every MoM release IDB on J: (through releases.tsv), the named MoO1 1.3 IDBs (their dumps, addresses moved up by 10000h from paragraph 0), every MoO1 release IDB on J: (through releases.tsv) and ReMoM's C (by `remom_id`, in ReMoM's rendering with `_MGC`). Piethawn
writes both. The apply step resolves every name and writes it into each target in that
target's form, through the existing parts' machinery where there is one (work copy, export and check, swap):

| Target | Form | Machinery today |
|---|---|---|
| ReMoM C (`MoM/`, `MoX/`), by `remom_id` | C name | new |
| MoM: named 1.31 (C:), official 1.31 + every release + demo (J:), ITEMMAKE | C name | Parts A, B (input replaced), D |
| mom131-bridge, mom131-source-map | C name | Part C |
| MoO1: named 1.3 (C: and J:), official 1.3, older releases | C name | Part E |
| ORION2: 1.31 (P6) and every release | the Watcom symbol from `routines.symbol` | Part F, P6 |
| moo1_130 | its owner applies the names itself and logs them (`re/name_map.tsv`, `re/function_index.tsv`, `docs/LEDGER_SYNC.txt`); the drift check reads them | `ledger_drift.py` |
| starlords_1993 (`C:\STU\devel\starlords_1993`; Star Lords rebuild, cloned from moo1_130 at bfea7b3, 2026-12-16; MS C 6.x / MS LINK, not installed) | keeps its own names, nothing written there; its Star Lords ↔ MoO1 1.3 pairs reach the ledger as `IDA55_SL` releases.tsv rows | none until its source builds STARLORD.EXE; then a name map, as moo1_130 |
| moo2-source | rename lists for its owner; nothing written there | project name maps |
| the function mesh's name inputs | C name | |

The apply step writes the rendered name and nothing else: a marker on the target's old name (the IDBs' `NX_`, as `NX_j_PreInit_Overland`) is dropped, `j_Pre_Init_Overland` (Jim, 2026-12-18).

Where a target cannot hold the ledger's name, the apply step writes a target form and the drift check accepts it
(SimTex_Styles, 2026-12-18). The ledger name does not change.
The Borland IDBs carry the source name, as every target does: no linker `_` on library names either
(`AIL_startup`, `_cleanup`, not IDA's `_AIL_startup`, `__cleanup`; SimTex_Styles, 2026-12-19). The exceptions:

| Ledger name | Target | Written there | Why |
|---|---|---|---|
| `PSTR` (MOO2 tier 2; its MoM group) | ReMoM C | `ST_PSTR` | `PSTR` is a winnt.h typedef |
| `sub_ptr` (AIL.OBJ, tier 1) | IDBs | `_sub_ptr` | IDA refuses the `sub_` dummy prefix; a leading `_`, the Borland linker's form of the name |
| a WIZARDS name whose MAGIC copy has the same name (`Toggle_Pages_Effect`, `Square_Is_Desert`) | the MoM demo's MAGIC (one EXE holding both programs' code) | the MAGIC copy takes `2`: `Toggle_Pages_Effect2`, `Square_Is_Desert2`; its stub follows its target (`j_Square_Is_Desert2`) | one name per EXE; a digit marks the second copy |

A C name that several MoO2 modules define (a static) is rendered with its module, as Piethawn does now:
- ORION2 databases: `<symbol>__<MODULE>`, P6's form (`Update_Fields___COLBLDG`); where IDA already has its own
  disambiguated name (`COLBOMB__Add_Fields_`), that name is kept. IDA's numbered duplicate (`mem_putc__0`) is not
  one: it takes P6's form (`mem_putc___VSPRINTF`). A routine has one name in every version: a symbol that several
  modules define in any version (1.10 through 1.31D) takes `__<MODULE>` in all of them. Five symbols are static in
  some versions only: `Print_Troop_Totals_`, `Print_Data_`, `Print_Best_Summary_`, `Print_Race_Summary_` (COLGCBT.C
  and NEWPUP.C from 1.30) and `Print_Scanned_String_` (COLONY.C and COLSUM.C in 1.10 and 1.20): `___COLGCBT`,
  `___COLONY` everywhere (SimTex_Styles, 2026-12-19).
- Borland databases and C: `<name>__<module stem>`, on every routine whose group carries that MoO2 name.

A tier 1 name that several Borland library modules define as a static (FARHEAP's and NEARHEAP's FreeLastBlock,
CreateHeap, ...) is rendered `<name>__<module>` (`FreeLastBlock__FARHEAP`), in every target. Release-only library routines (Psy-Q,
Microsoft C, Ad Lib, and the Borland code only a release links) are left out of that count: they neither count as such a module nor take the suffix.

**ReMoM's C: one namespace.** ReMoM links WIZARDS and MAGIC into one program, so a name can be used only once
across both. In the ledger the two EXEs stay separate, and each routine keeps its plain name (SimTex's name). The
`_MGC` suffix is a ReMoM rendering, never part of a ledger name. The apply step renders ReMoM names like this:
- A WIZARDS routine and a MAGIC routine in one group are one C function: the plain name. Where ReMoM defines the two copies separately (their `remom_id`s sit at different C definitions; one definition carrying both tags, e.g. `Load_Spell_Data`, WZD o052p16 + MGC s001p08, is one function), the MAGIC one is `<name>_MGC`; ReMoM keeps those until a frozen v1.31 of ReMoM (Jim, 2026-12-23), e.g. `Add_Comma_Or_And_MGC` (WZD o083p08, MGC o050p35).
- A WIZARDS routine and a MAGIC routine in different groups that resolve to the same name: the WIZARDS one keeps the
  plain name, the MAGIC one gets `<name>_MGC` (ReMoM's convention today, e.g. `Play_Standard_Click_MGC`, MGC s1p02;
  `Add_Comma_Or_And_MGC`, MGC o50p35).
- A name used in MAGIC only: the plain name.
- `__MODULE` goes first, then `_MGC`: `<name>__<module stem>_MGC`.
- `main` (WZD s001p01, MGC s001p01) is `MOM_main` in ReMoM: one EXE, and its own platform `main` holds the name (Jim, 2026-12-23). The binary rebuild keeps `main`.

The IDBs, mom131-bridge and mom131-source-map build each EXE on its own, so they use the plain name in both.
SimTex_Styles writes plain names in names.tsv and never `_MGC`.

The drift check compares every target with the resolved names, writes nothing, and lists:
- every difference;
- every routine with no ledger name.

A difference in ReMoM is not reverted. Piethawn keeps the names it last applied to each target, so it can tell a
stale name (the ledger changed) from a ReMoM edit (ReMoM changed). A ReMoM edit is reported as a proposed name
change: it is accepted into the ledger (and then applied everywhere) or rejected.

## Moving in what exists

| Now | Into the ledger |
|---|---|
| `Piethawn/in/library-names/*.library-names.tsv`, `*.lib-match.tsv`, `AIL214.ail-match.tsv`, `borland31m.locals.tsv` | tier 1 rows |
| `Piethawn/in/library-names/IDA55_CMK.WIZARDS.psyq-names.tsv` (Psy-Q SDK, lab313ru's signatures), `IDA55_SL.<EXE>.msc-names.tsv` (Microsoft C 6.00 MLIBCE.LIB / EM.LIB / 87.LIB), `IDA55_SL.<EXE>.adlib-names.tsv` (the 1990 Ad Lib Programmer's Manual sources, AD-PROG.ZIP, by code read), `<release>.<EXE>.bc31-names.tsv` (Borland C++ 3.1 code only a release links, MoM 1.00's conio), through `run_release_routines.py` | release-only `library` routines; tier 1 rows, source `Psy-Q <version> <LIB> <OBJ>` / `Microsoft C C600 <LIB> <module>` / `Ad Lib <file>[, changed by SimTex]` / `<LIB> <OBJ>` (Borland, as the reference's); a function inside a placed module with no public: `library`, no name. An Ad Lib row names a routine only where SimTex_Styles' review said `library` |
| `Piethawn/out/tier3-release/pair-moves.review.tsv` (release, exe, addr, routine, note), through `run_release_routines.py` as `out/release-maps/release-withdrawn.tsv` | a release-map row SimTex_Styles' pair review withdrew is left out of releases.tsv; the function takes the placement the review gave it, else it is a release-only routine with no name yet |
| ORION2's debug symbols (`in/moo2/ORION2.debug-names.tsv`, the P6 export) | MOO2 routines with `symbol`, tier 2 rows |
| `Piethawn/in/moo2-names/<EXE>.moo2-names.tsv` MATCH rows | `same` pairs, accepted by `rule` |
| `Piethawn/in/moo2-names/lineage-accepted.tsv` | `descendant` pairs with its status, reviewer, date and evidence, word for word. Retired once pairs.tsv holds them. |
| `<EXE>.moo2-names.lineage.tsv` rows still `LINEAGE` | `descendant` pairs, `proposed` |
| `<EXE>.moo2-names.review.tsv` `analogue` rows | `analogue` pairs, `proposed` |
| `SimTex_Styles/doc/SimTex-MoO2-Counterparts.fwv` | proposed pairs only, source `counterparts <id>`, its `¿ ?` text word for word. The table stays hand-kept in `doc/`. Known error: WZD s029p02 is `Draw_Glassed_Animated_Sprite`, not `Remap_Draw` (already the accepted pair). |
| moo1_130 `re/orion_mom_match.tsv`, `re/starmap_mom_match.tsv` (`C:\STU\devel\moo1_130`; MoO1-MoM byte matches, by address, used as code facts only) | a note on the `code compare` pairs they agree with |
| `SimTex_Styles/doc/SimTex-Name-Renames-Proposed.fwv`, `SimTex-Name-Change-List.md` | nothing directly: input for SimTex_Styles' tier 3 decisions |
| ReMoM's and drake178's names | nothing. Archived outside the live repos. |

## Order of work

1. Piethawn: routines.tsv and releases.tsv, the tier 1-2 rows of names.tsv, pairs.tsv; the ledger check.
2. SimTex_Styles: review the proposed pairs; write tier 3 rows.
3. Piethawn: the drift check against every target, nothing written; Jim reviews the differences.
4. Cutover (Jim decides when): the apply step replaces Part B's direction (ReMoM → IDA).

## Changes from the draft

- The six open decisions are taken as drafted, except:
  - a tier 3 row in a group with a tier 1-2 name is a **warning**, not an error (the higher tier wins). Pairs get
    accepted after tier 3 decisions, and that shouldn't block the apply.
  - `same` by rule also covers MoO1 ORION/STARMAP and the MoO1-MoM byte matches.
- MoO2 reference: C:'s P6 `ORION2.idb`. J:'s `IDA55_MOO2131\ORION2.idb` is pre-P6.
- `routines.tsv` gets `symbol` (MOO2), which the ORION2 apply renders from.
- Tier 2 rows only on MOO2 routines; the `pair <a> <b>` source is gone (the group carries the name).
- `__MODULE` forms differ by target: `<symbol>__<MODULE>` in ORION2 databases, `<name>__<module stem>` elsewhere.
- A pair's `reviewer` is empty while it's proposed; the rebuild leaves every row with a reviewer as it is. That rule is
  new: today `lineage-accepted.tsv` is hand-kept and nothing rewrites it.
- The release table, with the community patches (1.40n-1.60.00) marked as not SimTex's.
- LF line endings need a `.gitattributes` line (this repository has `core.autocrlf true`).
- ReMoM drift is reported as a proposal, not reverted (Jim, 2026-12-08).

## First build (2026-12-15)

What `ledger_build.py` does where this schema left a choice:

- **Reference exports**: MoM `J:\STU_DASM\IDA55_MOM131\{WIZARDS,MAGIC}.idb.ida55-functions.json`; MoO1
  `J:\STU_DASM\IDA55_MOO1130_official\{ORION,STARMAP}.idb.ida55-functions.json`; MoO2 Piethawn
  `in/moo2/ORION2.idb.ida55-functions.json` (P6). **ITEMMAKE is not in the ledger yet**: its database has no
  functions export.
- **Tier 1**: MoM `in/library-names/<EXE>.library-names.tsv`, MoO1 `in/library-names/<EXE>130.lib-match.tsv`
  (functions only); the Miles AIL 2.14 API module (AIL.OBJ, linked in all four 16-bit EXEs, byte for byte from
  John Miles' released AIL.ASM) `in/library-names/AIL214.ail-match.tsv` (run_ail_names.py: every assembled PROC,
  the public ones by AIL.OBJ's symbols, source `AIL.OBJ AIL.ASM`); the Borland library routines no symbol names
  (static C functions, PROCs with no PUBLIC, called labels: `FreeLastBlock`, `_fgetn`, `Hex4`), by module offset
  from the runtime sources, `in/library-names/borland31m.locals.tsv`, in all four 16-bit EXEs (run_lib_match.py
  LOCALS; the overlay manager's internals have no source: Borland's C++ RTL source v2.0 and BC++ 3.0/3.1's CRTL hold none of OVERLAY.LIB, whose TASM 1.01 objects (YALTA.ASM, YALTAMEM.ASM, YALTADAT.ASM ...) carry publics only, so SimTex_Styles names them at tier 3 in OVRMAN's style, `__` + mixed case: `__LoadOverlay`, `__LinkStubs`, `__ReadOvrEms` (Jim, 2026-12-22)); MoO2 the debug symbols of Watcom's runtime modules (no path, no extension: `cstrt386`, `clock`),
  source `Watcom <module>`. Third-party libraries in ORION2 (Miles `aila.asm`, Greenleaf `C:\GCL520\...`, RAD Smacker
  `unsmack.ASM`) keep their debug names as tier 2; their routines are kind `library`.
- **Same pairs by code** (WIZARDS/MAGIC, ORION/STARMAP, and each MoO1 EXE with each MoM EXE), source `code compare`:
  - capstone 16-bit; two routines are candidates when their instructions are equal with addresses blanked: numbers in
    memory operands (with their sign, `cs:` variables included) except `bp`-based ones (stack offsets are code facts),
    branch and call targets, hex immediates;
  - one routine of a shape on each side pairs at once; several of a shape pair by relocation-masked bytes;
  - under 8 instructions, and among look-alikes, only next to a paired neighbour (the same object-file layout); across
    games a look-alike needs paired neighbours on both sides (MoM inserted routines: `Print_Integer_Centered` after
    `Print_Integer_Right`);
  - one IDB may count a dead tail the other doesn't: equal up to a flow end (`ret`, `retf`, `iret`, `jmp`, DOS exit
    `int 21h` with `ah = 4Ch`), then 1-2 more instructions on one side, unique both ways among the unpaired routines
    (added 2026-12-16: `Quit_With_Message` / `Text_Add_CRLF_Print`, `Dither_Scramble_Seed` / `Random_LFSR8`; moo1_130's
    tags showed the missing WIZARDS/MAGIC and ORION/STARMAP pairs); or one IDB ends the function one instruction early,
    before its last `ret` / `retf` (STARMAP's `Transition_Interlace_Push`);
  - calls must agree: where a routine's k-th callee already has a partner, the other routine's k-th callee must be it.
    A callee without a partner is no evidence either way (MAGIC's `Selection_Box` calls its own `Do_Toggle_Pages` where
    WIZARDS' calls `PageFlip_FX`).
  Against moo1_130's `orion_mom_match.tsv` (ORION/WIZARDS): 536 agree, none disagree; its other rows are real changes
  (`Read_Key` `mov bx, 6` / `4`, other AIL driver builds) or not function starts.
- **A pair by rule that would put two routines of one EXE into one group is dropped** and logged; the MoM mesh MATCH
  tables go before the MoO1 ones. First case: moo1_130's comment puts `Clear_Palette_Changes` on `Palette_Clear_Range`
  (MoM `NX_VGA_ClearDAC`, which zeroes DAC colours); MoO2's `Clear_Palette_Changes` clears the upload flags, which is
  MoM 01C9DE and moo1_130's `Palette_Unmark_Range`.
- **One-time seeds** (2026-12-15): SimTex_Styles' 111 tier 3 rows from `doc/SimTex-Tier3-Decisions.tsv`, and from
  `doc/SimTex-Tier3-MAGIC-Same-Pairs.tsv` the one same pair the code compare cannot reach
  (`Draw_Glassed_EMM_Animated_Sprite`: the MAGIC IDB counts two unreachable instructions), as `hand`, reviewer
  `SimTex_Styles`. From now on SimTex_Styles writes tier 3 rows and pair reviews into the ledger itself.
- `lineage-accepted.tsv`'s three DESBOX analogue rows are pairs `analogue` / `accepted` / `hand`.

## moo1_130 sync (2026-12-16)

moo1_130 applied the ledger's names itself (its steps 136-138, `C:\STU\devel\moo1_130`; answers in
`docs\LEDGER_SYNC.txt`). What Piethawn reads from it now:

- `re/name_map.tsv`: one row per rename (routine key, old and new name, tier, scope, commit). `moo2_names.py` looks a
  `re/xmatch/gold.tsv` name up as written and then as renamed: gold.tsv stays at the names of its day.
- `re/function_index.tsv`: one row per ledger routine its source defines (name, basis 1/2/3 or `local`, file, line, its
  MoM tags). The drift check reads it: a name that differs from the ledger's (`drift`, or `stale` where moo1_130 says it
  carries the ledger name), MoM tags that disagree with the ledger group's MoM routines (`tags`), and its `local` names,
  which are proposals for SimTex_Styles, never written into the ledger by moo1_130 or Piethawn.
- Its tags (`/* ORION s006p01  STARMAP s016p01  WZD s006p01  MGC s006p01 */`) are IDA coordinates, not ledger keys;
  function_index.tsv gives the key.
- It builds with `-i40` now (TLINK keeps the 40 characters): the mesh compares moo1 map publics to 40 characters
  (`registry.json` `identifier_significance`); MoM stays at 32.
- **Its names are no longer evidence for pairs.** moo2_names makes a MoO1 MATCH row where the moo1 source name equals a
  WLIBS name. Since moo1_130 takes its names from this ledger, such a row only echoes the ledger: the build skips a
  MoO1 MATCH row when name_map shows moo1_130 renamed the routine to that MoO2 name, unless the row also cites one
  of moo1_130's own "Simtex name" comments (83 skipped on 2026-12-16; each was already in its group another way).
  `lineage-accepted.tsv` rows are found by the moo1 name before the rename too.
- Its linker maps: `work/link_ORION.MAP`, `work/link_STARMAP.MAP` (copied to Piethawn `in/moo1/`).
