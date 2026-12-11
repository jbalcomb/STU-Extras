# Name ledger: schema (PROPOSAL)

**Draft, not the agreed schema.** Written 2026-12-09 by the SimTex_Styles session, from the plan Jim agreed
2026-12-08 and Piethawn's `NAME_SYNC_PROCESS.md`, `in/moo2-names/README.md` and data tables. The schema is the
Piethawn name-sync session's (MoO2_Debug) to write: it adopts, corrects or replaces this. Until then, nothing goes
into `SimTex_Styles\ledger\`, and the paths below that say `ledger\` describe where the files would go.

Decisions here that the 2026-12-08 plan did not make (marked for review):
1. MoO1 `ref_addr` is the official 1.3 database's address (load image at `10000`), not the named databases'
   paragraph-0 address.
2. The release list is in this doc (folder names), so `releases.tsv` holds one row per routine per release.
3. Only functions are in the ledger; labels and data are left out.
4. A routine with no ledger name is left alone by the apply step and listed by the drift check; no ReMoM name is
   carried in as a placeholder.
5. A tier 3 row in a group that already has a tier 1-2 name is an error.
6. WIZARDS / MAGIC / ITEMMAKE routines built from one mom131 definition are `same` pairs accepted by `rule`, so one
   name covers all three.

Not checked against Piethawn's code (guesses from its docs): the apply step's targets and name forms, that a rebuild
keeps reviewed pair rows as they are, that MoO2 statics get `name__MODULE` in every IDB, and which database is the
MoO2 reference (P6's 1.31 ORION2.idb vs `J:\STU_DASM\IDA55_MOO2131`).

The ledger is the one record of what every routine in Master of Orion 1, Master of Magic and Master of Orion 2 is
called, and why. At the cutover it replaces ReMoM as the source of names: the apply step writes its names into
ReMoM's C, the IDA databases, mom131-bridge / mom131-source-map and the rename lists, and the drift check reports
any target that disagrees with it. Until the cutover, nothing reads it, and ReMoM's names are still canonical.

## Name authority

Highest first:

1. **Compiler runtime library**: the name in the compiler's own code (Borland C++ 3.1 for MoM and MoO1, Watcom
   for MoO2). Built by Piethawn Part 0 (`run_library_names.py`, `run_lib_match.py`).
2. **MoO2 debug symbols**: ORION2's own routines, and every MoM / MoO1 routine joined to one by an accepted `same`
   or `descendant` pair.
3. **SimTex_Styles' decision**: everything else.

ReMoM's names, drake178's IDA labels and other projects' names carry no authority, even where a name happens to be
kept.

## Files

All files are in `C:\STU\devel\STU-Extras\SimTex_Styles\ledger\`.

| File | One row per | Written by |
|---|---|---|
| `routines.tsv` | routine | Piethawn (generated) |
| `releases.tsv` | routine in a release | Piethawn (generated) |
| `pairs.tsv` | pair of routines | Piethawn proposes; Jim and SimTex_Styles review |
| `names.tsv` | name given to a routine | tiers 1-2: Piethawn (generated); tier 3: SimTex_Styles (by hand) |

### Format

- Tab-separated, UTF-8 without a BOM, LF line ends, header row first, no comment lines.
- A cell never holds a tab or a line break. An empty cell means "none" (no `-`).
- Rows are sorted by their key columns, so a rebuild gives a small diff.
- Dates are `YYYY-MM-DD`, the day the row was decided. Never a file's modification time.
- Hex addresses are uppercase, without `0x`, zero-padded to 6 digits (`014B30`).

### Keys

- **Game**: `MOO1`, `MOM`, `MOO2`, in release order. Star Lords is left out until it has a database.
- **EXE**: the file name without `.EXE`, uppercase: `ORION`, `STARMAP` (MoO1); `WIZARDS`, `MAGIC`, `ITEMMAKE`
  (MoM); `ORION2` (MoO2).
- **Routine**: `<GAME>.<EXE>.<ref_addr>`, for example `MOM.WIZARDS.014B30`. `ref_addr` is the routine's start in
  its game's reference release, in that database's linear address:

  | Game | Reference release | Address |
  |---|---|---|
  | MOM | official 1.31 (`J:\STU_DASM\IDA55_MOM131`, MAGIC.EXE md5 `aabf5c93...`, WIZARDS.EXE `4123a5e1...`) | IDA linear, load image at `10000`. The named databases in `C:\STU_DASM\IDA55_MOM131` have the same addresses (their WIZARDS.EXE differs from the official one by a 4-byte patch). ITEMMAKE: its 1.31 EXE. |
  | MOO1 | official 1.3 (`J:\STU_DASM\IDA55_MOO1130_official`) | IDA linear, load image at `10000`, like MoM. **The named databases in `IDA55_MOO1130` loaded at paragraph 0: add `10000` to their addresses** (Part E checks that every segment moves by exactly that). The `in/moo2-names/ORION*` and `STARMAP*` tables use the paragraph-0 addresses. |
  | MOO2 | 1.31 English, the ORION2.idb P6 named (export `Piethawn/in/moo2/ORION2.idb.ida55-functions.json`) | LE linear |

  A routine never changes its key. If its start was wrong (IDA split or joined functions), the old row is withdrawn
  (`status` in routines.tsv) and a new routine is added; rows elsewhere that name the old key are moved by hand.
- **Release**: the `J:\STU_DASM` folder name: `IDA55_MOM100` ... `IDA55_MOM16000`, `IDA55_MOMDEM`,
  `IDA55_MOO1_1993-09-10` ... `IDA55_MOO1130_official`, `IDA55_MOO2110` ... `IDA55_MOO2131D`.

Only routines (functions) are in the ledger. Labels (Borland's heap labels, MoO2 code-segment symbols that are not
functions) and data are left out for now.

### routines.tsv

Generated from the reference databases' exports. Piethawn rebuilds it; nobody edits it by hand.

| Column | Contents |
|---|---|
| `routine` | key |
| `game`, `exe` | as in the key |
| `ref_addr`, `ref_end` | start and end (exclusive) in the reference release |
| `segment` | the IDA segment in the reference database (`seg000`, `ovr087`; ORION2: the LE object) |
| `file_offset` | where the routine's code starts in the reference EXE |
| `kind` | `code`, or `library` (compiler runtime, Part 0) |
| `moo2_module` | MOO2 only: the module the debug info gives (`F:\WLIBS\animate\animate.c`) |
| `remom_id` | MOM only: the ReMoM procedure id, normalized like the counterparts table (`WZD o140p03`, `MGC s14p01`). Lets the apply step find the routine in ReMoM's C. |
| `mesh_key` | the function mesh's key (`WZD@007530`) |
| `status` | `active` or `withdrawn` |
| `note` | why a routine was withdrawn, and which routine replaced it |

### releases.tsv

Where each routine is in each release. Generated from Piethawn's release maps (`out/release-maps/`, Part D for
MoM, Part E for MoO1) and, for MoO2, from each version's own debug symbols (Part F: the same symbol is the same
routine, no matching). The reference release has a row too.

| Column | Contents |
|---|---|
| `routine` | key |
| `release` | release folder |
| `exe` | the EXE in that release (the MoM demo has only `MAGIC`, holding code from both 1.31 programs) |
| `addr` | start in that release's database |
| `how` | `reference`; MoM / MoO1: the release map's match (`address`, `unique`, `in-gap`, `similar`, `found-in-gap`, `call-target`, `stub-target`); MoO2: `symbol` |
| `code` | compared with the reference: `same`, `operands-differ`, `relocations`, `changed` |
| `similarity` | for `changed`, as the release map gives it |

A routine with no row for a release is not placed there (new later, or rewritten).

### pairs.tsv

Two routines that are one routine in different EXEs or games. A name given to one goes to the other through an
accepted `same` or `descendant` pair.

| Column | Contents |
|---|---|
| `a`, `b` | the two routines. `a` is the earlier: by game (MOO1, MOM, MOO2), then by EXE in the order above. |
| `kind` | `same`: the same code, apart from the compiler. `descendant`: the same SimTex library routine, changed in the later game (same module, same job, same place in the call graph). `analogue`: written separately for the same job; a cross-reference only, never carries a name. |
| `status` | `proposed`, `accepted` or `rejected` |
| `source` | where the pair came from: `mesh MATCH`, `moo2_lineage`, `counterparts <id>` (SimTex_Styles' counterparts table), `moo1_130 gold`, `same definition` (WIZARDS / MAGIC / ITEMMAKE built from one mom131 definition), `hand` |
| `evidence` | why: the tests' results, the code facts. A `¿ ... ?` from the counterparts table is quoted word for word. |
| `reviewer` | `Jim`, `SimTex_Styles`, or `rule` (accepted by a rule, see below) |
| `date` | the day of the review, or of the proposal while `proposed` |

Rules:
- A `same` pair that the function mesh proves (mesh MATCH, or one mom131 definition linked into several MoM EXEs)
  is `accepted`, reviewer `rule`.
- A `descendant` pair is applied only once a person accepts it. Piethawn's rebuild keeps every reviewed row's
  `status`, `reviewer`, `date` and `evidence` as they are; it only adds proposals and refreshes the evidence of
  rows still `proposed`.
- A rejected pair stays in the file, so it is not proposed again.
- An `analogue` pair is recorded for reference; its status says whether a person agrees it is an analogue.

### names.tsv

| Column | Contents |
|---|---|
| `routine` | key |
| `name` | the name as C (or assembly) source writes it: `Set_Animation_Palette`, `isascii`, `main`. Not a linker form: no Watcom `_` suffix, no Borland `_` prefix, no `__MODULE`. The apply step renders those per target. |
| `tier` | `1`, `2` or `3` |
| `source` | tier 1: `<library> <module>` (`CM.LIB ABS`, `C0M.OBJ c0.ASM`). Tier 2: `ORION2 symbol <linker symbol>` on an ORION2 routine; `pair <a> <b>` on a MoM / MoO1 routine. Tier 3: `SimTex_Styles`. |
| `reason` | why this name. Tier 3: required (the evidence for SimTex's style, the routine's job, the counterparts it was weighed against). Tiers 1-2: may be empty, the source says it. |
| `date` | the day it was decided |

At most one row per routine and tier. Git is the history: a changed name replaces its row.

Piethawn's rebuild rewrites the tier 1 and tier 2 rows and never touches tier 3 rows. SimTex_Styles writes only
tier 3 rows.

## How a routine's name is resolved

1. The routine's **group**: the routine and every routine joined to it through accepted `same` and `descendant`
   pairs (followed transitively).
2. The group's name is the name of its highest tier (1 before 2 before 3) among the rows on any of its routines.
3. A routine with no name in its group has no ledger name. The apply step leaves it as it is in each target, and the
   drift check lists it: that list is SimTex_Styles' work list.

A tier 3 row may be on any routine of a group (usually the MoM one); it names every member. A tier 3 row in a group
that also has a tier 1 or 2 name is an error, not a lower-priority fallback: the decision is not needed.

## Ledger check

Run before every commit to `ledger/`, and by the apply step. Errors stop the apply.

Errors:
- a file breaks the format (wrong header, wrong column count, unsorted, duplicate key);
- a row names a routine not in routines.tsv, or a withdrawn one;
- a pair whose `a` is not earlier than `b`, or with an unknown kind, status or reviewer;
- a group with two routines in one EXE (MoM variants copied from one routine, `Clipped_Fill` from `Fill`, are not
  pairs);
- two rows of the same tier in one group with different names;
- a tier 3 row in a group that has a tier 1 or 2 name;
- a tier 3 row with an empty reason;
- one rendered name on two routines of one EXE.

Warnings:
- a `proposed` pair older than 30 days;
- a MoM routine with no `remom_id` (the apply step can't reach it in ReMoM).

## Apply step and drift check (Piethawn)

The apply step resolves every name and writes it into each target in its form:

| Target | Form |
|---|---|
| ReMoM C (`MoM/`, `MoX/`), by `remom_id` | C name |
| MoM IDBs: named 1.31, every release and the demo, ITEMMAKE (Parts A, B, D) | C name; Borland's `_` is not shown in IDA |
| mom131-bridge, mom131-source-map (Part C) | C name |
| MoO1 IDBs: named 1.3 on C: and J:, official 1.3, older releases (Part E) | C name |
| ORION2 IDBs (Part F, P6's 1.31) | Watcom linker form (`main_`) |
| MoO2 statics defined in several modules | `name__MODULE`, P6's form, in every IDB |
| rename lists, project name maps, the function mesh's name inputs | C name |

It goes through the existing parts' tools (work copies, export and check, swap), and replaces Part B's input
(ReMoM's names) with the ledger. The drift check compares each target with the resolved names and lists
every difference, and every routine with no ledger name; it writes nothing.

## Moving in what exists

| Now | Into the ledger |
|---|---|
| `Piethawn/in/library-names/*.library-names.tsv`, `*.lib-match.tsv` | tier 1 rows |
| `Piethawn/in/moo2-names/ORION2.moo2-names.tsv` (and ORION2's debug symbols) | MOO2 tier 2 rows |
| `Piethawn/in/moo2-names/<EXE>.moo2-names.tsv` MATCH rows | `same` pairs, accepted by `rule`; tier 2 rows on the MoM / MoO1 side |
| `Piethawn/in/moo2-names/lineage-accepted.tsv` | `descendant` pairs with its status, reviewer and evidence, word for word. The file is retired once pairs.tsv holds them. |
| `<EXE>.moo2-names.lineage.tsv` rows still `LINEAGE` | `descendant` pairs, `proposed` |
| `<EXE>.moo2-names.review.tsv` `analogue` rows | `analogue` pairs |
| `SimTex_Styles/doc/SimTex-MoO2-Counterparts.fwv` | proposed pairs only, source `counterparts <id>`, its `¿ ?` text kept word for word. The table stays hand-kept in `doc/`. Known error: WZD s029p02 is `Draw_Glassed_Animated_Sprite`, not `Remap_Draw` (already the accepted pair). |
| `SimTex_Styles/doc/SimTex-Name-Renames-Proposed.fwv`, `SimTex-Name-Change-List.md` | nothing directly: input for SimTex_Styles' tier 3 decisions |
| ReMoM's and drake178's names | nothing. Archived, outside the live repos. |

## Order of work

1. Piethawn: build routines.tsv and releases.tsv, the tier 1-2 rows of names.tsv and pairs.tsv; the ledger check.
2. SimTex_Styles: review the proposed pairs; write tier 3 rows.
3. Piethawn: the drift check, run against every target with nothing written; Jim reviews the differences.
4. Cutover (Jim decides when): the apply step replaces Part B's direction (ReMoM → IDA). From then on ReMoM receives
   names from the ledger and is no longer a source of them.
