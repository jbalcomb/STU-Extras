# Function Mesh Plan (proposal)

Status: **draft for review, 2026-11-16.** Nothing here is implemented. Items marked *exists* are already on disk.

Goal: account for **every function** in every target binary, in each of the four projects, with the
confidence of each mapping stated. Every tool dumps what it knows (IDA, Ghidra, linker maps, debug symbols,
source parsers). The dumps are normalized to one key per binary function and one key per source function, and
then joined into a mesh. A binary function that only one source has seen is a weak point. A function that no
source has seen at all is a hole.

This extends [NAME_SNAPSHOT_PIPELINE.md](NAME_SNAPSHOT_PIPELINE.md) (MoM names only) to all four projects and
from names to coverage.

## Status (2026-11-20)

**MoO2 identity verified.** moo2's `tools/check.sh` stages were run at `J:\claudeprojects\masteroforion2\moo2` (from a
scratch copy of `check.sh` without its `work/flat` hash gate: the package's `wlocals.py` output disagrees with its
own `tools/flat.sha256` on `locals.tsv` and `types/`, which the build does not read). Result: `FULL EXE: IDENTICAL
(sha256 4e11be14217b4aaf), 76 declared modules linked`. Set up for it:
- `C:\watcom` → the 10.0a ISO `WATCOM` folder (machine-wide; Jim approved).
- `J:\claudeprojects\masterofmagic\toolchain\dosbox-x\x` → `C:\STU_WD\dosbox-x-nightly`.
- `moo2\work\dosc\c\watcom\{binb,bin,h}` from the 10.0a ISO, for the DOS-hosted engine compiles (`tools/doscc.py`).

So OR2's recovered-module links are now MATCH: **1,053** of its 4,702 game functions (registry `identity_verified`).

**P6 applied to copies** (`function_mesh/p6_apply.py`, Jim: "you run it"). The real IDBs were not opened. Results
are in `out/function-mesh/p6/apply/<BIN>-<stamp>/3-rename-named/<idb>`, each checked against a fresh dump
(`verify.md`):

| IDB | Planned | In the result | Left over |
|---|---|---|---|
| starmap | 1,013 | 1,013 | 0 |
| orion | 547 | 547 | 0 |
| ORION2 | 2,155 | 2,151 | 4 (see below) |

ORION2's leftovers need a person:
- `NPC_To_Human_Diplomacy_`: IDA's function starts at `26991`, the symbol at `26990`.
- `Combat_Screen_` and `Phase3_Building_`: the name is already on a non-function label.
- `Clear_Beam_SFX_Handles_` at `A6A0E`: `MakeFunction` refused.

Shared Watcom static names (`Update_Fields_` ×10, `Add_Fields_` ×10, ...) keep IDA's disambiguated names; new ones
get the module (`Update_Fields___COLGCBT`).

To use a result, close IDA on that database and replace the `.idb` with the result file; the original stays as the
backup. The mesh still reads the old dumps (`in/moo1/*.json`, `in/moo2/*.json`) until new dumps are taken from the
swapped-in IDBs.

Also on 2026-11-20:
- **MoM EXE paths.** mom131-bridge's `work/game/` folder is gone, so `registry.json` WZD / MGC now use
  `mom131-source-map/play/{WIZARDS,MAGIC}.EXE` (same sha256).
- **mom131 / ReMoM P2 lists re-taken.** mom131-bridge had been rebuilt with renamed definitions since the last
  snapshot.

## Status (2026-11-17)

| Binary | Game functions | MATCH | LINKED | AGREED | CONFLICT | HOLE | Mesh output |
|---|---|---|---|---|---|---|---|
| WZD | 2,009 | 2,009 | – | – | 0 | 0 | `out/function-mesh/mesh/` |
| MGC | 725 | 725 | – | – | 0 | 0 | `out/function-mesh/mesh/` |
| STM | 1,018 | 1,016 | – | 2 | 0 | 0 | `out/function-mesh/mesh-moo1/` |
| ORI | 549 | 542 | – | 6 | 1 | 0 | `out/function-mesh/mesh-moo1/` |
| OR2 | 4,702 | – | 1,053 | – | 62 | 3,587 | `out/function-mesh/mesh-moo2/` |

OR2 with Ghidra (`J:\claudeprojects\masteroforion2\moo2\re\current\functions.tsv`, 5,335 functions):
- **Who starts each game function:** all three (IDA, Ghidra, debug symbols) 4,256; Ghidra + symbols only 445
  (missing from `ORION2.idb`); IDA + symbols only 1.
- **The 62 conflicts** now have both Ghidra and the symbols starting a function inside an IDA function.

- **MoO2 levels.** MoO2's HOLEs are routines moo2-source has not recovered yet (it is about 27% done): its to-do
  list. Its links are LINKED, not MATCH, until moo2's full-EXE identity check (`tools/check.sh`) is run here; that
  check needs a `C:\watcom` junction and SUBSTed drives.
- **MoO1 builds.** The MoO1 MAPs are kept in `in/moo1/` with `rebuild.manifest.json`, because `link_orion.py` and
  `link_starmap.py` each clear `moo1_130/work/bcc/L/`. Both rebuilds are byte-identical. The ORION link reports
  `_palette_entry_seg defined in module orion.c is duplicated in module graphics.c`, and links regardless.
- **MoO2 build layout.** `J:\claudeprojects\masteroforion2\{moo2, game\official_131, toolchain\watcom106 and
  watcom100a (junctions to the ISOs)}`. Its `work/flat` names, modules, types and image match `tools/flat.sha256`.
  Copies of the debug names and modules are in `in/moo2/`.
- **P6 plans** (`out/function-mesh/p6/`), not applied:

  | Binary | create (incl. split) | rename-auto | rename-named |
  |---|---|---|---|
  | STM | 27 | 157 | 829 |
  | ORI | 162 | 120 | 265 |
  | OR2 | 445 | 1,059 | 664 |

## Scope

| Project | Repo | Target binaries | Toolchain | Ties to the binary |
|---|---|---|---|---|
| ReMoM | `C:\STU\devel\ReMoM` | WIZARDS.EXE, MAGIC.EXE (MoM 1.31) | modern C | `// WZD o076p01` markers (no byte match) |
| MoM 1.31 recreation | `C:\STU\devel\mom131-bridge` (pinned; `mom131-source-map` is the upstream) | WIZARDS.EXE, MAGIC.EXE | Borland C++ 3.1, TLINK | `.MAP` publics, MODULES.TSV, byte match |
| MoO1 1.30 recreation | `C:\STU\devel\moo1_130` | ORION.EXE, STARMAP.EXE | Borland | `src/MATCHED.TSV`, `re/seg_ends_*.tsv`, byte match |
| Star Lords recreation (started 2026-12-16, from moo1_130 bfea7b3) | `C:\STU\devel\starlords_1993` | STARLORD.EXE, VORTEX.EXE (also START, TEST, FILES, SETUP) | Microsoft C 6.x, MS LINK (not installed) | none yet: its first deliverable is a routine map against MoO1 1.3 |
| MoO2 1.31 recreation (DOS) | `C:\STU\devel\moo2_131\moo2-source`: a source-only package of Chris's repo at commit dc08ffb (README_PACKAGE.txt); no `work/`, no `re/`, no git | ORION2.EXE (LE, DOS/4GW) | Watcom 10.0a / 10.6, WLINK | 8,598 debug-symbol names, 15,271 line entries, byte match |

IDA databases (all IDA 5.5): `C:\STU_DASM\IDA55_MOM131\{WIZARDS,MAGIC}.idb`,
`C:\STU_DASM\IDA55_MOO1130\{orion,starmap}.idb` (2026-02-16), `C:\STU_DASM\IDA55_MOO2131\ORION2.idb` (2026-11-06).

ORION95 (Windows MoO2) is out of scope.

## Evidence already on disk

| Binary | IDA | Ghidra | Linker map / symbols | Other |
|---|---|---|---|---|
| WIZARDS, MAGIC | `in/*.idb.ida55-functions.json` *exists*; drake178 IDBs `C:\STU_DASM\drake178\` | `mom131-bridge/re/current_{WIZARDS,MAGIC}/functions.tsv` *exists* | `mom131-source-map/work/{W,L}/*.MAP` *exists* | `in/name-snapshots/{remom,mom131}/` *exists*; `borland_ovrinfo_dump.py`, `exe_header_dump.py` *exist* |
| ORION, STARMAP | `C:\STU_DASM\IDA55_MOO1130\{orion,starmap}.idb` (no dump yet) | `moo1_130/re/current_{ORION,STARMAP}/functions.tsv` *exists* (792 / 1,294 rows) | `moo1_130/work/bcc/L/STARMAP.MAP` *exists*; `ORION.MAP` not built yet (`tools/link_orion.py` writes it to `work/bcc/L/`) | `re/orion_mom_match.tsv` (MoO1↔MoM by bytes, `tools/mom_xmatch.py`); `re/*_fn_census.tsv` |
| ORION2 | `C:\STU_DASM\IDA55_MOO2131\ORION2.idb`, `ORION2.asm` | **not in the package**: `tools/ghidra_run.sh export` writes `re/current/functions.tsv` from `work/ghidra_proj`, neither shipped | `ReMoM\doc\@MoO2\MasterOfOrion2-DebugSymbols.md` | WLINK map **not in the package**: `tools/standin_build.sh` writes `work/standin/standin.map` |

## The core idea: two kinds of node, typed edges

**Binary function node.** Key: `<BIN>@<image offset>`. The image offset is the function's start as a file
offset in the EXE: the load module for resident code, the overlay record for FBOV overlays, object + offset
for LE. It is tool-independent, so IDA, Ghidra, a MAP and the debug symbols all convert to it:

| Tool | Address form | Conversion (documented where) |
|---|---|---|
| IDA 5.5 (MoM) | `seg:off`, overlays `ovrNNN` | resident `seg - 0x1000`; overlay via the `stubNNN` → `ovrNNN` pairing (NAME_SNAPSHOT_PIPELINE.md) |
| Ghidra (moo1 / bridge) | `0x1000 + paragraph : off` on the flattened EXE (`tools/vroomm.py`) | flat layout → overlay record (from vroomm) |
| TLINK `.MAP` | `ssss:oooo`, overlay stub `S` | `S + 0x1000` → stub → ovr |
| Watcom debug symbols / WLINK map | `obj:offset` (32-bit) | LE object table (`le_info.py` in moo2-source) |

Each conversion gets a round-trip test: tool address → image offset → tool address, over every function in
the dump.

**Source function node.** Key: `<project>:<file>:<name>` (plus line), with the definition's kind:
`c-def`, `asm-proc`, `macro-made`, `stand-in`.

**Edges**, each with a class and a source file:

| Class | Joins | Example |
|---|---|---|
| `tool-agree` | binary ↔ binary, same EXE, different tool | IDA and Ghidra both start a function at offset X |
| `link` | source ↔ binary | MAP public `_Foo` at `2185:012F` → offset |
| `match` | source ↔ binary | module compiles to the same bytes (`MATCHED.TSV`, mom131 `map-ok`) |
| `marker` | source ↔ binary | ReMoM `// WZD o076p01` → current IDA snapshot → offset |
| `debug-sym` | source ↔ binary | MoO2 symbol `Fill_` in `graphics.c` at `01:...` |
| `same-code` | binary ↔ binary, different EXE | MGC↔WZD (body hash, *exists*); MoO1↔MoM (`orion_mom_match.tsv`) |
| `same-name` | source ↔ source | ReMoM ↔ mom131 (`mom131-remom.name-map.tsv`, *exists*); MoM/MoO1 ↔ MoO2 symbols (vocabulary only) |

## Confidence per binary function

Count **independent** evidence classes, not rows. Two IDA databases agreeing is one class. IDA plus Ghidra
plus a linker map is three.

| Level | Rule |
|---|---|
| `MATCH` | a byte-matched source definition covers it, and at least one disassembler agrees on the start |
| `LINKED` | a linker map or debug symbol places a source definition there; no byte match yet |
| `AGREED` | two or more disassemblers agree on the start and a source marker or name maps to it |
| `SINGLE` | only one source has seen it (a tool-only function, or a marker with no tool support) |
| `CONFLICT` | sources disagree: different start, different name with no rename record, or two sources claim one offset |
| `HOLE` | a start found by one tool and mapped by none of the four projects |

The words line up with moo1's CONVENTIONS.txt §3 (`MATCH` there means the same thing).

Expected classified non-game functions (seen in the MoM work already): Borland RTL `seg000`, `_AIL_`, `_OVRTEXT_`,
`stubNNN` overlay thunks. These get a `class` column and are counted separately so they do not inflate `HOLE`.

## Source-side extraction: several parsers, voting

The current extractors are regexes: `remom_name_sync/remom_index.py:38` (`DEFINITION`) and the
`IDENT_PAREN` / `split_c` path in `mom131_name_sync/mom131_functions.py:64`. A regex cannot recognize every C
function definition: nested parentheses, K&R parameter lists, macros, `#ifdef`-split headers, and
function-pointer return types all defeat one. Rather than replacing it, run four extractors and treat
disagreement as a finding:

| Extractor | Available | Strength | Weakness |
|---|---|---|---|
| existing regex | *exists* | tuned to the house style, fast | the cases listed above |
| Universal Ctags 6.2.0 (`ctags --output-format=json --kinds-C=f --fields=+neS`) | installed (`C:\mingw64\bin\ctags.exe`, on PATH) | real C parser; JSON with start and end line. Tested 2026-11-16: handles K&R definitions, function-pointer returns, `far`/`near`/`__cdecl`, braces split by `#ifdef`, and ignores comments and prototypes | misses macro-made functions unless each macro is given with `-D 'NAME(args)=body'` |
| tree-sitter-c (`pip install tree-sitter tree-sitter-c`) | to install in `.venv` | concrete syntax tree, tolerates broken or unpreprocessed code | no preprocessing |
| libclang (clang 20.1.4 installed; `pip install libclang`) | to install | the compiler front end: macros and `#ifdef` resolved | needs include paths and defines per project; Borland/Watcom keywords (`far`, `huge`, `_interrupt`, `__cdecl`) need `-D` shims |

Per project, libclang gets its configuration from: ReMoM's CMake `compile_commands.json`; mom131 and moo1's
`.CNF`/`.BAT` include paths plus a Borland shim header; moo2's `BUILD_OPTIONS.txt` plus a Watcom shim.

For ASM modules (`AIL.ASM` etc.) use ctags' Asm parser plus the existing `ASM_PROC` regex.

Output: `in/name-snapshots/<project>/<project>_c_functions.<extractor>.tsv`, then one voted
`<project>_c_functions.tsv` with an `extractors` column (`rctl` = regex, ctags, tree-sitter, libclang). Rows where
the extractors disagree go to `out/function-mesh/<project>.extractor-disagreements.md`. Each one is either a
parser bug, to fix, or unusual code, to note.

For the three byte-matched projects the linker map is the ground truth for public symbols, so the parsers
there serve to find `static` functions (MoO2 may have some; mom131 has none) and to attach file and line.

## Phases

### P0. Registry and keys
- `function_mesh/registry.json`: each binary with path, size, sha256 (MoO2: the 4e11be14... in its STATUS.txt),
  format (MZ+FBOV, LE) and the projects that target it.
- `function_mesh/addr.py`: the conversions in the table above, plus round-trip tests.
- Decide the MoO1 IDA question (see open questions).

**P0 done (2026-11-16).** Files:
- `function_mesh/registry.json`: binary codes `WZD`, `MGC`, `ORI` (MoO1 ORION), `STM` (MoO1 STARMAP), `OR2` (MoO2 ORION2).
- `function_mesh/exe_layout.py`: the MZ+VROOMM and LE file layouts.
- `function_mesh/addr.py`: the mesh key `<BIN>@<file offset>` and the converters `IdaMz`, `TlinkMap`,
  `GhidraFlat`, `LeLinear` and `WatcomDebug`.
- `function_mesh/p0_check.py`: writes `out/function-mesh/p0-address-check.{json,md}`.
- `tests/test_function_mesh_addr.py`: 14 tests.

Results, with every address each tool wrote put through the round trip:

| Binary | sha256 | IDA chunks | Ghidra starts | MAP publics (overlay) | Debug symbols | Round-trip failures |
|---|---|---|---|---|---|---|
| WZD | ok | 3,809 | 2,364 | 3,952 (1,414) | n/a | 0 |
| MGC | ok | 1,208 | 1,031 | 1,759 (159) | n/a | 0 |
| ORI | ok | no dump | 792 | no MAP yet | n/a | 0 |
| STM | ok | no dump | 1,294 | 2,290 (394) | n/a | 0 |
| OR2 | ok | no dump | no export | n/a | 5,637 code/function | 0 |

- **The layouts agree with the flat maps.** All four VROOMM EXEs parse to the same overlay set (stub, overlay offset,
  size) as their Ghidra flat maps.
- **Every overlay public in the TLINK maps lands on a function start**: 1,414 in WZD, 159 in MGC, 394 in STM.
- **IDA's bytes agree with the EXE.** Except for stub thunks, every IDA function scores at least 0.5 byte agreement
  against the EXE; most score at least 0.9, and the rest differ only in relocated segment words. The `stubNNN` overlay
  thunks (WZD 1,414, MGC 159) are scored apart, because IDA's loader rewrites each `INT 3Fh` thunk as `JMP FAR`.
- **First look at where IDA and Ghidra agree on starts:**
  - WZD: 2,361 starts in both, 1,447 IDA-only, 3 Ghidra-only.
  - MGC: 1,031 in both, 176 IDA-only, 0 Ghidra-only.
  - IDA-only is mostly the stub thunks, which Ghidra does not make functions of. P4 will classify these.
- **The Ghidra flat EXEs match the originals.** Of the Ghidra starts, 4 score under 0.5 byte agreement over 16 bytes
  (WZD 2, STM 2). P1 will look at these.

Found on the way:
- `.venv` pointed at a uv-managed Python 3.14.3 that had been removed. It was created under an older checkout path
  (`OneDrive - ID Networks, Inc\devel\Piethawn`). Rebuilt 2026-11-16 on `C:\Python314` with uv; dependencies are in
  `requirements.txt`.
- Unpacked IDA files in `C:\STU_DASM\IDA55_MOM131\` (2026-11-15 07:20) were left by an open IDA session, since closed.

**P1.1 IDA dumps done (2026-11-16).** Jim ran all five with `input_md5` added to the IDC:
- `in/{MAGIC,WIZARDS}.idb.ida55-functions.json`
- `in/moo1/{orion,starmap}.idb.ida55-functions.json`
- `in/moo2/ORION2.idb.ida55-functions.json`

New converters were needed:
- **`IdaMzNamed`:** the MoO1 IDBs show segment names (`seg002:000A`) and were loaded at paragraph 0. Names resolve
  through Borland's segment table in the EXE: `segNNN` / `stubNNN` / `ovrNNN` are table indexes, and renamed segments
  take the free entries between their neighbours. IDA's own count takes over late in the list (ORION `seg047`), so a
  numbered segment keeps its entry only when the entry is in address order.
- **`IdaLe`:** on ORION2, `cseg01:00010000` is the linear address.

Every chunk of all five dumps round-trips (WZD 3,809, MGC 1,208, ORI 718, STM 1,679, OR2 5,307).

Which EXE each IDB came from. IDA's `input_md5` was compared with the EXE, and the IDA bytes with the EXE outside
relocation slots:

| IDB | Built from | MD5 matches the official EXE | Bytes differing outside relocations |
|---|---|---|---|
| MAGIC | `C:\moo\MAGICDV\MAGIC.EXE` | yes | 0 of 231,044 |
| WIZARDS | `C:\moo\MAGICDV\WIZARDS.EXE` | no | **4** of 848,908: `Spell_Resistance_Modifier` +15 (FF→F1), `Player_Spell_Research_Bonus` +83/+C0/+FD (0F→0E); a gameplay patch |
| orion | `C:\moore\orion.exe` | yes | 0 of 127,525 |
| starmap | `C:\moore\starmap.exe` | no | **1** of 445,115: `Copyprotection_Check` +27F (00→0D); a copy-protection crack |
| ORION2 | `J:\STU\DBWD\MoO2v131\ORION2.LE` | n/a | the official EXE's LE image unbound: identical except LE header +0x80/+0x81 (`data_pages`, moved with the stub) |

Every function is where the official EXEs have it, so decision 8 stands. A rename IDC applies to these IDBs as they are.

### P1. Binary-side snapshots (one TSV per binary per tool, each with a manifest)
1. **IDA**: reuse `ida55_dump_functions.idc` for MoM (*exists*). Run it on copies of `orion.idb`, `starmap.idb`
   and `ORION2.idb`. ORION2 is 32-bit LE, so check that the IDC's address handling holds there first.
   Add `GetInputMD5()` and `GetInputFilePath()` to the dump's header lines. The manifest then records which EXE
   each IDB came from, without a separate run.
   **You run IDA; I verify the output** (IDA hangs on exit from my shell).
2. **Ghidra**: copy in `mom131-bridge/re/current_*/functions.tsv` and `moo1_130/re/current_*/functions.tsv`
   with their commit hashes. For MoO2, regenerate: `le_flat.py` (official ORION2.EXE → `work/flat/`), then
   `ghidra_run.sh import` and `export`. The Ghidra 12.1.4 + JDK kit is at `C:\claudeprojects\tools\rea`, where the
   script looks for it. Run it in a scratch copy of the package so `moo2-source` stays untouched.
3. **drake178**: milestone 1 of NAME_SNAPSHOT_PIPELINE.md.
4. **Linker maps**: TLINK `.MAP` (mom131-bridge, *exists*); moo1 `STARMAP.MAP` (*exists*) and `ORION.MAP` (run
   `link_orion.py`); moo2 `standin.map` (run `standin_build.sh`, which needs Watcom 10.6, at
   `C:\claudeprojects\Watcom CPP 10.6.7z`, unpacked).
5. **MoO2 debug symbols**: `moo2_symbols.py` (milestone 5) flattens the listing to
   `module kind name address params return_type`, with line-table ranges.
6. **Raw-EXE census (a tool-free check)**: walk MZ relocations and FBOV overlay stub tables
   (`borland_ovrinfo_dump.py`, `exe_header_dump.py` *exist*) for far-call targets and overlay entry points. LE
   fixups for ORION2. These are function starts that no disassembler heuristic chose.

### P2. Source-side snapshots
Run the four extractors per project (above). Keep ReMoM's marker extraction (`remom_index.py`) as its own
column, since markers are the only ReMoM tie to the binary.

**P2 done (2026-11-16).** Files:
- `function_mesh/c_extract.py`: the regex voters `rx_brace` (mom131's) and `rx_line` (ReMoM's), plus ctags, tree-sitter,
  `shim()` and `if0_lines()`.
- `function_mesh/clang_extract.py`: the libclang voter, with per-project configuration, stand-in headers and drive maps.
- `function_mesh/p2_extract.py`: the vote. It writes `in/name-snapshots/<project>/<project>_c_functions.tsv` plus a
  manifest, and `out/function-mesh/<project>.extractor-disagreements.md`.
- `tests/test_function_mesh_c_extract.py`: 12 tests.

Run: `.venv\Scripts\python.exe -I function_mesh\p2_extract.py --libclang` (about 2.5 minutes).

| Project | Files | Definitions | All parsers agree | Majority | Single |
|---|---|---|---|---|---|
| remom (MoM/MoX/STU/src, no tests) | 346 | 2,432 | 2,394 | 38 | 0 |
| mom131 (mom131-bridge/src) | 165 | 2,250 | 2,240 | 0 | 10 (asm) |
| moo1 (moo1_130/src) | 95 | 1,189 | 1,146 | 35 | 8 (asm) |
| moo2 (moo2-source/src) | 107 | 1,101 | 1,030 | 66 | 5 |

Each parser's weak spots, as the vote found them:
- **rx_brace** misses 33 MoO1 K&R definitions (`int f(e) register int e; {`) and the 6 empty functions in ReMoM
  `WZD_o146.c`. It also takes 5 Watcom `__based(__segname(...))` data declarations for functions; these are the 5
  `single` rows in moo2, and they are not functions.
- **rx_line** misses one-line definitions, signatures with a trailing comment, and signatures with a comment inside.
  This is the parser `remom_index.py` binds markers with, so `WZD s014p12` / `s014p13` (`UU_VGA_DrawRect`,
  `UU_VGA_WndDrawRect`, `void /* far */ ...`) are listed there as `comment` (no code), although ReMoM has both.
- **ctags** drops some assembly `NAME PROC USES ...` lines (18 PROCs in mom131 / moo1; an interaction with the file's
  earlier lines, not one line), and skips `#if 0` by design.
- **tree-sitter** needs `shim()`, which blanks Borland inline `asm`, the DOS keywords, `__based(...)` and the
  `extern "C"` guard. With it there are no misses. Parse errors are left in 25 ReMoM files (macros, `__has_include`)
  and 5 in each of the others, without losing a definition.
- **libclang** evaluates `#if` for one build: ReMoM Debug (`STU_DEBUG`) on a Windows host, Borland C++ 3.1 headers
  for mom131 / moo1, and stand-ins for the 17 Watcom headers of moo2. Its 9 ReMoM misses are POSIX-only branches.
  Two settings are needed: MoO2's `l:\simtex\...` and `\WLIBS\...` includes are mapped to `src/` (the build SUBSTs E:
  F: L:), and `-resource-dir` points at LLVM 20, because the pip libclang has no `stdint.h`.

Checked against the existing snapshots:
- All 2,962 functions in `mom131_functions.tsv` are in the voted list, at the same file and line.
- ReMoM's `remom_index.tsv` (Nov 13) differs on lines and on 3 renamed functions, because ReMoM has 161 changed files
  since then.

### P3. Normalize
One loader per snapshot type → `function_mesh/nodes.py` records. Every TSV keeps the existing columns
(`exe id segment proc ...`) so `mom_patch_diff/address_table.py` still reads them.

### P4. Edges
One small joiner per edge class, each with tests that include counterexamples: an off-by-one start, a stub
thunk mistaken for a function, a ReMoM marker with the wrong `s`/`o` letter.

### P5. Mesh, confidence, coverage
`run_function_mesh.py` → `out/function-mesh/`:
- `nodes.tsv`, `edges.tsv`, and `mesh.sqlite` for ad-hoc queries.
- `coverage.md`: per binary, counts by level (MATCH … HOLE), by class (game / RTL / AIL / overlay), and per
  project (how much of each binary each project covers).
- `holes.tsv`, `conflicts.tsv`, `singles.tsv`: the work lists.

**P3–P5 done for MoM (2026-11-16).** Files:
- `function_mesh/mesh.py`: nodes, edges, levels and classes.
- `run_function_mesh.py`: writes `out/function-mesh/mesh/{nodes,edges,holes,conflicts}.tsv`, `mesh.sqlite`,
  `coverage.md` and `remom_functions.current.tsv` (a fresh ReMoM id scan, written beside the mesh, not into `in/`).
- `tests/test_function_mesh_mesh.py`: 9 tests.

Run: `.venv\Scripts\python.exe -I run_function_mesh.py` (about 15 s).

| | WZD | MGC |
|---|---|---|
| Function starts (all tools) | 3,859 | 1,241 |
| Game functions | 2,011 | 725 |
| … MATCH (mom131 source compiles to these bytes; IDA, Ghidra and MAP all start a function there) | 2,009 | 725 |
| … CONFLICT | 2 | 0 |
| … HOLE | 0 | 0 |
| ReMoM: id (`marker`) / same name only / id without code / nothing | 1,730 / 54 / 157 / 70 | 143 / 444 / 9 / 129 |

The rest is library code with its own class: Borland RTL `seg000`, `_AIL_`, the overlay manager and the overlay thunks.

Learned on the way:
- **Truncated names.** TLINK writes 32 significant characters (`-i32`): `_City_Screen_Add_Fields_Productio` is
  `City_Screen_Add_Fields_Production_Window`. Exact name matching missed 99 WZD functions.
- **Overlay-manager code outside `_OVRTEXT_`.** Borland's overlay manager also keeps code in OVRINFO-class segments
  (`_VDISKSEG_`, `_EMSSEG_`, `_EXTSEG_`, `_STUB_`). `__BootHandler` (IDA `337E:003F` = MAP `2369:018F`) is overlay-manager
  code, not a hole.
- **MAGIC's ReMoM coverage comes by name.** ReMoM tags MAGIC's code shared with WIZARDS with `// WZD` ids only, so
  most of MAGIC's ReMoM coverage is the weaker `name` edge (444).
- **Unplaced definitions are assembler internals.** The 47 mom131 definitions with no map public are all internal
  PROCs of `src/ail/AIL.ASM`.
- **The 2 WZD conflicts are Ghidra-only starts inside an IDA function.** `Diplo_Restore_Message_Text` sits inside
  `Get_Diplomacy_Statement` (WZD@068685), and `Battlefield_Stub` inside `CMB_RiverGen` (WZD@0DA9DB). One tool has the
  function boundary wrong.
- **ReMoM gaps.** The 70 WZD game functions with no ReMoM edge are mostly `UU_` (unused) DOS / disk helpers. 461 voted
  ReMoM definitions carry no id (platform, logging, helpers, or an id not written yet).

**MoO1 STARMAP mesh (2026-11-16).** `run_function_mesh.py --binaries STM ORI --out out/function-mesh/mesh-moo1`.
The moo1 rebuild of STARMAP.EXE is byte-identical, so link edges are `match`.

| | STM |
|---|---|
| Game functions | 1,018 |
| … MATCH | 1,016 |
| … AGREED | 2 (`DOS_Disk_Free`, `Mouse_Available`: in the MAP and the source, missed by IDA *and* Ghidra) |
| … HOLE / CONFLICT | 0 / 0 |
| Game functions starting in IDA + Ghidra + MAP / Ghidra + MAP only / IDA + MAP only / MAP only | 986 / 25 / 5 / 2 |

Two class rules were added, and they also settled the 2 WZD conflicts:
- **Class from the MAP when IDA's segment name says nothing.** The MoO1 IDBs leave the overlay manager in a plain
  `segNNN`; the MAP calls it `_OVRTEXT_`. Without this, 59 STARMAP holes appeared.
- **`fragment`.** A start inside an IDA function with no map public there is a disassembler fragment, not a
  function: Ghidra's switch-case targets (`caseD_0`) and jump-table blocks (`FUN_1ea2_16b7`). STM has 38; WZD's
  `Diplo_Restore_Message_Text` and `Battlefield_Stub` are the same. With a map public there, it stays a CONFLICT.

ORION is still IDA + Ghidra only (581 game starts, all HOLE) until `ORION.MAP` exists. `tools/link_orion.py` builds it in
DOSBox-X into `moo1_130/work/bcc/L/`, which is moo1's own build, run by Jim.

**P6 plans (2026-11-16).** `function_mesh/p6_plan.py` writes `out/function-mesh/p6/<BIN>.plan.tsv` and IDCs
(`.create`, `.rename-auto`, `.rename-named`, each with a `.batch.idc`); `tests/test_function_mesh_p6.py` has 3 tests.
- **Create IDC.** It computes each address in IDA from the segment name (`MK_FP(AskSelector(SegByName("seg013")),
  0x0002)`) and checks the official EXE's first 4 non-relocated bytes before `MakeFunction`. A wrong address is
  refused, never created.
- **Rename IDCs.** These reuse `ida_proc_name_sync/generate_magic_name_sync.render_idc`: by old name, with
  collision and mismatch checks.
- **Rename authority** (`registry.json`): MoO1 = the moo1 source name on a match edge. WZD / MGC have none, because
  their renames stay with the existing ReMoM → WZD → MGC name sync; they get creates only, and there are none (IDA has
  every game function).
- **STM:** 27 creates, 157 renames of IDA auto names, 829 renames of names a person gave (mostly 1oom-style
  `ui_starmap_set_pos` → moo1's `Map_Center`). The named renames need Jim's review before any run.

### P6. Feed back (all through existing consumers, all reviewed by a person)
- Rename IDCs for all five IDBs (WIZARDS, MAGIC, orion, starmap, ORION2). Use the NAME_SYNC_PROCESS.md Part A/B
  pattern: plan JSON → reviewed → batch IDC → applied to a work copy via `idaw.py --work-dir --write-back`. Name
  sources by IDB:
  - MoM: ReMoM, mom131-bridge.
  - MoO1: `moo1_130/re/orion_names_all.tsv` and `_hand.tsv`, the MATCH modules' publics.
  - MoO2: debug symbols, which are the original names and so the strongest source of any of the five.
  A rename touches only a function whose start reaches `AGREED` or better. Each run writes its own `reconcile.json`
  of names held back on purpose, as Part B/C already do.
- ReMoM TODO (`mom131_name_sync/remom_todo.py`) gains the `HOLE` and `CONFLICT` rows.
- Name *suggestions* for moo1/moo2, written to a file in Piethawn, never into those repos (see constraints).

### P7. Repeatability
Every snapshot carries a manifest (source path, commit or tree sha256, input sha256s, timestamp), as
`in/name-snapshots/*/*.manifest.json` do today. `run_function_mesh.py --check` fails when a manifest is stale.

## Constraints

- **Read-only toward the four projects.** The mesh writes only inside Piethawn.
- **MoO2 independence.** `moo2-source/PROVENANCE.txt` and STATUS.txt rule out other MoO2 projects' source until
  the rebuild is done. MoM/MoO1 names are not MoO2 projects, but anything the mesh suggests for MoO2 must carry
  its origin and wait for the owner's call.
- **MoO1 answer keys** (1oom, community notes) are used only after the project's own reading
  (`moo1_130/CONVENTIONS.txt` §3). The mesh marks such edges with their source and never treats them as a claim.
- `moo2-source` has no git history, so its manifests record a tree hash instead of a commit.
- IDA runs are yours. Ghidra headless runs follow each repo's own scripts (`tools/ghidra_import.sh`, `ghidra_run.sh`).

## Decisions (2026-11-16)

1. MoO1 and MoO2 have IDA 5.5 databases (`IDA55_MOO1130`, `IDA55_MOO2131`). All five IDBs get dumped, and all
   five get names fixed in P6.
2. MoO2's Ghidra output and WLINK map are not in the `moo2-source` package. They are regenerated (P1.2, P1.4).
3. Linker maps: mom131-bridge `work/{W,L}/*.MAP`; moo1 `work/bcc/L/*.MAP`; moo2 `work/standin/standin.map`.
4. The pinned MoM recreation is `mom131-bridge`, which is what the existing snapshots read.
5. Order: P0 → P2 (parsers) → P1 for MoM → P3–P5 for MoM → MoO1 → MoO2.

6. Target EXEs (checked 2026-11-16):

   | Binary | Path | sha256 | IDB built from it? |
   |---|---|---|---|
   | ORION2.EXE 1.31 | `C:\STU_DASM\_MoO2v131\ORION2.EXE` | `4e11be14217b4aaf...` = moo2-source STATUS.txt target | **yes** (Jim; decision 8) |
   | ORION.EXE 1.3 | `C:\STU_DASM\_MoO1v130\ORION.EXE` | `5f7dcc46a1d9a50e...` | **yes**: `orion.idb` holds this EXE's MD5 |
   | STARMAP.EXE 1.3 | `C:\STU_DASM\_MoO1v130\STARMAP.EXE` | `449d33a6812a7313...` | **yes, by bytes**: MD5 not stored, but 128/183 32-byte samples of the EXE are in `starmap.idb`, against 28/158 for ORION.EXE (shared library code) |

   How the check worked: the IDBs are uncompressed IDA 5.x (`IDA1`). The second section holds one u32 per loaded
   byte, with the byte's value in the low 8 bits. Samples taken from the EXE are searched for there. Relocated
   bytes and data that is never loaded always miss, so only the contrast with a wrong-EXE control means anything.
   Even the MD5-confirmed `orion.idb` scores 141/158, not 158.
7. moo1_130 reports both ORION.EXE and STARMAP.EXE as relinked byte-identical (STATUS.txt; docs/LINK_TEST_ORION.txt).
   Every MoO1 function can therefore reach `MATCH` once the `.MAP` is in hand, which makes MoO1 the cleanest
   end-to-end test of the mesh.

8. ORION2.idb was built from the official 1.31 ORION2.EXE (Jim, 2026-11-16). Policy: assume every IDB matches its
   target EXE until something proves otherwise. No separate verification step. If a P1 dump's function bytes
   disagree with the EXE, that surfaces as `CONFLICT` rows, and only then is it looked into.

## Open questions

1. **MoO2 rebuild layout.** The Watcom ISOs are extracted at `J:\claudeprojects\`, and both match moo2-source's
   toolchain hash lists exactly, with no extra files (checked 2026-11-16):
   - `Watcom CPP 10.6 ISO\`: 1,531 files.
   - `Watcom CPP 10.0a ISO\WATCOM_C10A\WATCOM\`: 867 files.

   libclang now uses their `H` folders (game: 10.6; `src/WLIBS`: 10.0a), with no stand-ins. The build scripts expect
   these paths relative to the repository folder:
   - `../toolchain/watcom106` and `../toolchain/watcom100a`
   - `../game/official_131/ORION2.EXE`
   - `../../tools/rea` (Ghidra)

   The P1 outputs (`le_flat.py`, `ghidra_run.sh`, `standin_build.sh`) use only 10.6. `C:\watcom` and the
   `SUBST`ed drives are needed only to compile engine modules.

## Note (2026-11-26): inventory cross-check

- STM target `C:/STU_DASM/_MoO1v130/STARMAP.EXE` (sha256 449d33a6…, md5 fb27ca61…) is official 1.3
  (`C:/STU_DASM/MOOV13/STARMAP.EXE`, sha256 96f14fac…, MOOV13.ZIP) with one byte changed: file 0x71BE6
  `75 0D` -> `75 00` (jnz made a no-op) inside `Copy_Protection_Quiz` (STM@071967). moo1_130 rebuilds the
  patched file. Function starts are unaffected. starmap.idb's input (md5 6D109B03…) is a third variant.
- ORI target equals official 1.3 (`C:/STU_DASM/MOOV13/ORION.EXE`).
- WZD/MGC paths moved to `J:/STU_WD/MoM131CP_v131/` (same sha256 as before).
- The cracked STARMAP is deliberate (user, 2026-11-26): the rebuilds target the cracked EXEs so AI agents can run
  them without the copy-protection quiz. A one-byte crack does not affect the function match. Recorded in the
  registry's STM "note".

## MoM releases joined (2026-11-26)

- Registry: 20 more binaries, WZD/MGC x 1.00, 1.01, 1.10, 1.20, 1.30, 1.40n, 1.50.00, 1.51.00, 1.52.03, 1.60.00
  (codes WZD100 ... MGC16000). EXEs in `J:/STU_WD/MoM131CP_v<VER>/`; IDBs and dumps in `J:/STU_DASM/IDA55_MOM<VER>/`
  (release name sync); `release_of` WZD/MGC; `release_map` / `base_map` in `out/release-maps/` (run_release_maps.py).
  sha256 values equal the other session's inventory. The J: 1.31 IDBs are not added: same EXE as WZD/MGC.
- `mesh.build_release`: nodes are the release IDB's IDA functions (linear address -> file through the release's
  overlay table). Each function's chunks are byte-checked against the EXE file less relocations: all 20 agree.
  Each release-map row carries the 1.31 node's source edges with kind same / near / changed. New levels: CARRIED
  (same) and ADAPTED (near, changed). HOLE = new in that release (no 1.31 function).
- `exe_layout`: a stub with a patched entry (MGC 1.50.00-1.52.03 ovr051 entry 43) still counts as the overlay;
  before, its relocations were missed.
- `run_function_mesh.py` builds a release's 1.31 binary first. MoM run: `--binaries WZD MGC WZD100 ... MGC16000`
  into out/function-mesh/mesh.

## MoM names re-synced; MoO2 name tables (2026-11-27)

- After the name-sync session's Part 0 / ReMoM renames: P2 re-taken for mom131 (965f91b3) and ReMoM; the MoM mesh
  rebuilt with all releases. Still WZD 2009 / MGC 725 MATCH, no holes, no conflicts; P0 ok for all 25 binaries.
- Name rule 2 (Jim): MoO2 debug-symbol names for ORION2 and for MoM / MoO1 functions matched to SimTex shared code.
  `function_mesh/moo2_names.py` writes in/moo2-names/<EXE>.moo2-names{,.review}.tsv + README.md. Shared code =
  MoO2 WLIBS modules. Evidence per game in the README. MoM <-> MoO2 can't be byte-matched (Borland 16-bit vs Watcom
  32-bit); MATCH there = mesh MATCH + same C name or ReMoM's own "MoO2 Module:" comment + calls check + one-to-one.

## MoO2 names applied in MoM (2026-11-29)

- ReMoM 5c789ef0 and the name-sync commits (99800d4, 3deba25, c026278) applied the 5 MoM renames. P2 re-taken,
  MoM mesh rebuilt: WZD 2009 / MGC 725 MATCH, no holes, no conflicts; P0 ok for all 25 binaries.
- in/moo2-names rebuilt: WIZARDS 202 / MAGIC 203 MATCH, all `same`, no renames left. ORION2 and MoO1 unchanged.
- `Draw` (WZD@013913, MGC@011E55) fell to review (check failed, calls 0/1). Now that `Remap_Draw` has its MoO2 name
  it is an anchor: MoM's Draw calls it and MoO2's Draw_ does not (MoO2 draws the sprite kinds inline). Before, the
  check was 0/0. The name stays: ReMoM's s30p11 comment and the module both say Draw, and ReMoM already has it.

## MoM demo joined (2026-11-29)

- Registry MOMDEM: J:/STU_WD/MoM099/MAGIC.EXE (sha256 94b0ef41..., the same file as MAGIC.EXE in MOMDEM.ZIP's
  MAGIC.001; GAME_LOCATIONS.md's 728725c29133 is its MD5). IDB and dump in J:/STU_DASM/IDA55_MOMDEM.
- One program built from both 1.31 programs' code. `release_of` is {"WIZARDS": "WZD", "MAGIC": "MGC"} and
  `base_maps` has one 1.31 map per program; the release map is run_release_name_sync.py's
  MAGIC.demo-map-vs-131.tsv (program_131 column, linear addresses). mesh.release_rows reads both map formats.
- No overlay table for the demo: build_release places IDA's ovrNNN segments with release_name_sync's ExeLayout.
- Result: 3054 starts; game CARRIED 588, ADAPTED 855, HOLE 198 (unnamed sub_ functions no 1.31 function
  matched), no conflicts; 2646 rows from WIZARDS, 13 from MAGIC; bytes agree 1969 of 1969; the 3 map rows with no
  IDA function are the 3 the name sync reports absorbed. P0 ok (26 binaries).

## ReMoM's MoO2 comments become a table (2026-11-29)

- ReMoM is removing its `// MoO2  Module:` source comments: same-name ones are dropped, the rest move to
  ReMoM doc/@SimTex_Style/SimTex-MoO2-Counterparts.fwv (since 2026-12-08: STU-Extras\SimTex_Styles\doc\) (function, moo2_module, remom_file, comment). moo2_names.py
  now reads that table (`remom_counterparts`, `read_fwv`) plus every ReMoM function whose own name is a MoO2 code
  routine; the procedure id comes from the mesh's ReMoM marker edge (file + name). The source-comment reader is gone.
- A table row whose comment came from a `/* */` block is review only (`review: block comment`): Clipped_Copy_Bitmap's
  row is the last of four candidates in a brainstorm block, not its `//` tie (Mask_Out_Bitmap_With_Bitmap).
- Result: no MATCH rename; WIZARDS 203 same (+ Set_Animation_Frame, no longer "sources disagree": the table dropped
  its hedged second comment), MAGIC 203. Review grows with same-name analogues (WIZARDS 171, MAGIC 38).
- The table does not carry about 49 comments on 38 functions (one row per function; a function with its own MoO2
  name loses a comment naming another routine; some `//` ties missing). List:
  out/function-mesh/remom-moo2-comments-not-in-table.tsv (deleted 2026-12-02: the keyed table replaced it).
- 2026-12-02: ReMoM rebuilt the table keyed by procedure id (id, function, moo2_module, moo2_name, remom_file,
  line, block, comment; one row per comment line, same-name pairs included). The reader takes id, name, module and
  block from it (rows with id or name `-` skipped; (id, name) deduped; a name preceded by `.`/`_` in its comment is
  a fragment and skipped, e.g. `_Weapon_` of `Best_..._Weapon_()`); the own-name pass covers only ids with no row.
  Against ReMoM's out/remom-moo2-comments/mesh-readings-baseline.tsv: 190 of 198 (id, name) pairs; the 8 missing
  are ReMoM's expected 7 (s38p03-06, s38p09, o89p01, s33p07) and o68p06's old misread `code`. New MATCH renames:
  Clipped_Copy_Mask -> Mask_Out_Bitmap_With_Bitmap, Clipped_Remap_Draw_Frame__NOP ->
  Remap_Clipped_Draw_Animated_Sprite (WIZARDS and MAGIC); Set_Animation_Frame is "sources disagree" again.
  WIZARDS 204 MATCH / 193 review, MAGIC 205 / 40.
- MoO1 dumps in in/moo1 were re-exported from the P6 IDBs (linear addresses, P6-created functions present): MoO1
  mesh unchanged (ORI 549 / STM 1018 MATCH, no holes), P0 ok; no `p6-create` rows left.

## ORION2 holes, conflicts and boundary reviews (2026-12-02)

- HOLE 3587: every one is in a module moo2-source has not recovered as C (131 modules; src/RECOVERED.txt still lists
  76, same in J:/claudeprojects/masteroforion2/moo2). The byte-identical build links the original objects for
  those, so there is no definition to join; only recovering C in moo2-source closes them.
- CONFLICT 62 and moo2-names `review: IDA boundary` 475 (413 no IDA function at the symbol, 62 symbol inside an
  IDA function): the P6 create step fixes these. p6_plan.py today plans the same 2155 changes (create 445,
  rename-auto 1061, rename-named 649) as the copy P6 applied on 2026-11-20
  (out/function-mesh/p6/apply/OR2-20261120113840/3-rename-named/ORION2.idb, verified 2151 of 2155). That copy was
  never put in place: in/moo2's dump is the state before it (no function the copy lacks; the copy adds 441 and
  renames 1710).
- P6 failed 4 creates:
  - NPC_To_Human_Diplomacy_ 0x26990 and Combat_Screen_ 0x478A2: the symbol's byte is a C3 (ret); IDA has the name
    one byte later, and at 0x478A3 the debug info has Colony_Has_Defenses_.
  - Phase3_Building_ 0xEDB2D (66 3D 09 00 0F 95 C0 C3, up to Kill_Buildings_ 0xEDB35): the name is already used
    elsewhere in the IDB.
  - Clear_Beam_SFX_Handles_ 0xA6A0E (53 52 BB 28 ...): MakeFunction failed; no IDA function covers it.
- moo2-source is now read from `C:\claudeprojects\masteroforion2\moo2-source`, a read-only git clone of the imustai
  repo (registry projects.moo2.root, OR2 ghidra_functions). p2_extract.py now takes every project's root from the
  registry; c_extract.py's hardcoded moo2 root had kept the snapshot on the old source-only package.
- Parked drafts: in/moo2/routines.tsv is moo2-source's work/routines.tsv (tools/routines.py at 08439ff, built on
  imustai 2026-12-02; per module: identical / compared counts, differing names). function_mesh/moo2_drafts.py names
  the identical routines (draft definitions that are code in the module's debug info, minus the differing) and
  stops if any module's counts disagree; all 105 agree once the 7 constant tables in the code segment are counted
  (_orbit_consts, _climate_maintenance_modifiers, ...). Result in/moo2/routines.names.tsv: identical 2551, differs
  888, tables 6 + 1. The mesh gives each identical routine a "match" edge to its draft: 2546 placed (5 are aliases
  of one body). ORION2 game: MATCH 1053 -> 3554, HOLE 3587 -> 1086; 45 sit in the 62 IDA-boundary conflicts.
- P6 put in place (2026-12-02): p6_apply.py re-ran on a copy of C:\STU_DASM\IDA55_MOO2131\ORION2.idb (sha256
  e4dd116e...; same result as 2026-11-20, 2151 of 2155 verified). The old IDB is kept as ORION2-pre-p6.idb; the P6
  result (55a3f8a4...) is ORION2.idb. in/moo2's dump is the apply run's verify dump of that same file (a fresh export
  from the live path was not run). ORION2 game: CONFLICT 62 -> 0, MATCH 3614, HOLE 1088; P0 ok; P6 plan left: the 4
  failed creates. moo2-names ORION2: MATCH 5421 (5035 same + 386 rename), review 34.
- ORION2.asm (the MoO2 call graph for calls_agree) is an export of the pre-P6 database, so its names stopped matching
  the dump (WIZARDS MATCH fell 209 -> 142). in/moo2/ORION2.asm-names.tsv gives each .asm name's linear address (pre-P6
  dump 4970, auto name 49, debug symbol 4; nullsub_1 unresolved); moo2_names.py maps through it. WIZARDS and MAGIC
  are back to their committed rows.
- MoM rows paired with verified MoO2 C (2026-12-02): function_mesh/moo2_verified_c.py reads the WIZARDS and MAGIC
  moo2-names rows and gives each its MoO2 C: "recovered" (module in src/RECOVERED.txt, identity_verified; src/ file
  and line at the moo2 snapshot's commit), "routine-identical" / "routine-differs" (in/moo2/routines.names.tsv, which now
  carries the draft line), or "none"; the ReMoM definition beside it (procedure id, else a unique same-name
  definition). The parked drafts hold only game modules (D:\MOX, L:\MOX), so every WLIBS counterpart's C comes from
  the recovered modules. Result in/moo2-names/MoM.moo2-verified-c.tsv: all 419 MATCH rows recovered (WIZARDS 209,
  MAGIC 210); review rows WIZARDS recovered 54, routine-identical 72, routine-differs 46, none 23 (assembly modules and
  unresolved names); MAGIC recovered 28, routine-identical 7, routine-differs 5.
- MoO2 identity re-checked on the clone (2026-12-02): moo2-source 8c13d5d, cloned to
  C:\claudeprojects\masteroforion2\moo2-check (LF endings), work/flat rebuilt by the commit's tools, check.sh run with
  the c:\watcom junction gate replaced by a content hash check and returns.tsv (Ghidra-only) out of the flat gate.
  Result: 76 modules compiled and linked; LE file, debug block and full EXE IDENTICAL (sha256 4e11be14217b4aaf).
  Registry identity_check updated. src/ at 8c13d5d is byte-for-byte the src/ of the 2026-11-20 package.

## Descendant pairs: level LINEAGE (2026-12-07)

- Name rule 2 widened (NAME_SYNC_PROCESS.md "Which name wins"): same code (MATCH), descendant (LINEAGE, applied once
  accepted), analogue (game code, cross-reference only). function_mesh/moo2_lineage.py proposes descendants for
  WIZARDS and MAGIC from review rows naming a WLIBS routine and from call position (the one unpaired callee under a
  pair, on both sides); three tests: library (MoX/ file whose MATCH rows point into the routine's module), calls
  (Jaccard >= 0.5 over paired neighbours, candidates provisional, iterated to a fixed point), shape (loop / test /
  call count from in/<EXE>.asm and ORION2.asm). Writes <EXE>.moo2-names.lineage.tsv; reads the name-sync session's
  in/moo2-names/lineage-accepted.tsv (status accepted -> applied like MATCH; not proposed -> flag lineage-not-proposed).
- The worked example came out of the tests unaided: Load_Palette_From_Animation -> Draw_Palette (calls 1/1) and
  FLIC_Load_Palette -> Set_Animation_Palette (calls 2/2, shape: leaf, tests, loop on both). LINEAGE: WIZARDS 10 (2
  accepted), MAGIC 6, ORION / STARMAP 2 each (accepted, lineage-not-proposed: MoO1 has no call graph export).
- is_wlibs: WLIBS assembly modules (animate\shear.asm, memory\struct.asm, ...: debug-info paths relative to a WLIBS
  folder) were counted as game code, so their pairs were "analogue". Fixed: WIZARDS +16 MATCH, ORION / STARMAP +7.
- ReMoM's "¿ ?" counterparts rows are kept as "review: ReMoM guess" (LINEAGE candidates), no longer skipped.
- MoO1 rows' current_name is now the IDB's name (the name-sync session applied 149 renames, 2026-12-02): ORION /
  STARMAP same 151, rename 9.
- run_function_mesh.py takes ReMoM's working tree as it is (WZD s31p02 became "no code yet"; 7 MATCH rows came from
  the newer counterparts table).
- Mesh run with every registry binary (the runner's default is WZD MGC only).

## Every MoO1 and MoO2 release in the mesh (2026-12-07)

- Registry: 14 release binaries, from the name-sync session's new IDBs (J:\STU_DASM\<release folder>, dumps written
  beside each IDB by IDA on work copies). MoO1: ORI / STM 130o (official 1.3, MOOV13), 120, 931008, 930927, 930910.
  MoO2: OR2110, OR2120, OR2130, OR2131D (German 1.31).
- MoO1 releases join through the name-sync session's <EXE>.address-map-vs-130.tsv. Its start_130 is the official
  1.3's address, which is the named 1.3 IDB's + 0x10000; registry "base_dump" gives the 1.3 dump, EXE and shift, and
  mesh.release_rows reads the status (same / operands-differ / changed) from <EXE>.changed-vs-130.tsv.
- MoO2 releases have their own Watcom debug symbols (rename_authority debug_symbols). mesh.build_le_release pairs
  each release routine with 1.31 by linker symbol + module and grades the bytes with moo2-source's tools/le_flat
  (imported read-only): same (identical with fixups masked), operands-differ (only rel32 call / jump operands
  differ), changed.
- Game functions per release: ORI130o CARRIED 549; STM130o CARRIED 1018; ORI120 CARRIED 539 / ADAPTED 6; STM120 541
  / 469; the 1993 MoO1 patches CARRIED 380-475 / ADAPTED 135-518; OR2110 CARRIED 987 / ADAPTED 2431 / HOLE 1495;
  OR2120 1000 / 2424 / 1490; OR2130 1534 / 2066 / 1380; OR2131D 2201 / 1402 / 1380. No conflicts; the base binaries'
  levels did not change.
- MoO1 call graph: in/moo1/ORION.asm and STARMAP.asm (+ .inc, IDA's .lst / .map as *.ida.lst / *.ida.map), exported
  with ida_dasm_export/ida55_clean_export.py --game ORION / STARMAP on work copies of the named 1.3 IDBs. moo2_names.py
  now runs the LINEAGE tests on MoO1 (library: moo1_130 file under src/engine/); nothing passes yet (in/moo2-names/
  README.md, "What LINEAGE means").
- Incident: the first export wrote IDA's ORION.map / STARMAP.map over in/moo1/ORION.MAP and STARMAP.MAP (Windows
  names ignore case). Both restored to the bytes rebuild.manifest.json records: STARMAP.MAP from moo1_130's
  work/bcc/L, ORION.MAP by relinking moo1_130 at b40b68b in a scratch clone (EXE and map hashes match the manifest).
  ida55_clean_export.py now refuses an output whose name differs only in case from a file already there.
- J:\STU_DASM\IDA55_MOO2131\ORION2.idb is now the P6 database from C: (sha256 55a3f8a4...); the older one is kept
  beside it as ORION2-pre-p6.idb.

## LINEAGE: library test and accepted pairs (2026-12-08)

- Library test: the module agreement (the function's file's MATCH rows point into R's module) is now evidence, not a
  condition. moo1_130's PALUPLD.ASM is one assembled module in MoO1 and MoM (its routines share 22 code-segment
  words), but its Palette_Tint_Upload is MoO2's Tint_Palette (palstore.asm) and its Pic_Load_Palette is MoO2's
  Set_Animation_Palette (animate.c). Tried on a scratch run first: no WIZARDS or MAGIC result changed.
- The accepted list (and, for MoO1, the pairs carried through MoM) are LINEAGE candidates now, so the tests run on
  them; a failing accepted pair is still applied, flagged lineage-not-proposed, with the failed test in its evidence.
  A MATCH row that an accepted pair gives another routine moves to review ("review: replaced by accepted").
- Results: ORION / STARMAP Pic_Load_Palette -> Set_Animation_Palette (calls 1/2) and Pic_Apply_Palette ->
  Draw_Palette (1/1) pass all three tests. The name-sync session's two new WIZARDS pairs fail the calls test
  (FLIC_Draw_Frame -> Draw_No_Glassed_Animated_Sprite 0/0, Remap_Draw -> Draw_Glassed_Animated_Sprite 0/1). With
  Remap_Draw provisionally on Draw_Glassed_Animated_Sprite, WIZARDS Draw_File_Animation -> Draw_File_Animation drops
  from LINEAGE to review (calls 1/3): MoO2's Draw_File_Animation calls the glassed drawer directly, MoM's reaches
  Remap_Draw through Draw_File_Animation_Frame_ASM, which is unpaired.
- MoO1 still proposes nothing on its own: the MoO1 callers of Pic_Load_Palette (Draw_Pic_Frame, Draw_Pic_Clipped,
  Anim_EMS_Next_Frame) are unpaired. Pairing MoO1's frame drawers is the next step for MoO1 proposals.

## Ledger names applied (2026-12-16 to 2026-12-18)

- moo1_130 builds with -i40 and ledger names (its commit ba1e4d8): the mesh compares map publics with source names to
  the registry's `identifier_significance` (40 for ORI and STM, 32 for MoM). The moo1 maps and snapshot are refreshed.
- Map publics: TLINK prints "idle" in place of "Abs" for an absolute nothing references, so `p0_check.read_map_publics`
  also drops the Borland startup absolutes by name (`__AHSHIFT`, `__AHINCR`, `__setargv__`, `__setenvp__`; Abs in
  MAGIC.MAP, idle in WIZARDS.MAP and the moo1_130 maps). WZD 3,856 -> 3,854 starts, ORI 958 -> 956, STM 1,804 -> 1,802.
- ReMoM scan (`remom_name_sync/remom_index.py`): reads `platform/` too (`platform/ems/PFL_EMS.c` holds WZD
  s012p01-p12, the LIM EMS manager); a signature binds with a `/* ... */` note after it and over up to 40 lines
  (Generate_Combat_Map). The C extract reads `platform/` for ReMoM as well (`c_extract.py`).
- moo1_130's IDA tags above each function (`/* ORION s006p01 ... */`) are not read: for ORI / STM the rebuild's map
  already ties each definition to its address, and the WZD / MGC parts repeat moo1_130's gold / orion_mom_match pairs,
  which moo2_names reads. moo1 name agreement counts as no evidence across games: moo1_130's names come from the ledger.
- Function ends: a routine's end is what the compiler emitted, its dead epilogue included. MoO2_Debug extended the
  copies IDA ended at their last jmp (Remap_Draw in WIZARDS, ORION, STARMAP and 7 more; ledger_build.py REF_END_FIX
  and the IDBs). MAGIC Remap_Draw now pairs with WIZARDS Remap_Draw (WZD s029p02).
- After MoO2_Debug's apply (2026-12-18) the mesh was rebuilt over every registry binary on the renamed IDB dumps and
  ReMoM's working tree: counts unchanged (WZD 3,854 starts, 2,009 MATCH); 2,192 ReMoM ids. `run_project_name_maps.py`
  then showed MoO1 drift (ORION 152 -> 267 differ, STARMAP 151 -> 697): the MoO1 IDBs carry the ledger names,
  moo1_130's source does not yet.
- `in/moo2-names` is not rebuilt on the renamed inputs (see its README): those tables stay the pre-rename evidence
  ledger_build reads. Still open there: MAGIC Remap_Draw (01E8AC) is a name-only MATCH to MoO2 Remap_Draw_; the
  ledger already drops that pair.
- 2026-12-23: mom131-bridge builds with -i40 too (build/build.py), so WZD and MGC compare map publics at 40
  characters as well (registry `identifier_significance`). mom131 and ReMoM C snapshots refreshed after the
  OVERLAY.LIB names; with the older mom131 snapshot 4 WZD and 4 MGC routines (Toggle_Pages_Effect,
  s001p11/p12_empty_function, Remap_Clipped_Draw_Animated_Sprite) had dropped from MATCH to AGREED. Mesh rebuilt:
  WZD 2,009 / MGC 725 MATCH, as before. Tests take the ledger names (Disk_Free, Next_Noise_Seed,
  Update_Move_Map_City_Perimeter_Restrictions for the truncated public).
- 2027-01-01: moo1_130 renamed its source after the ledger (to its 24614bc); the mesh's moo1 snapshot (ba1e4d8) and
  maps were older, and a snapshot refresh alone dropped ORI to 288 and STM to 327 MATCH. With the maps recopied from
  moo1_130 `work/link_*.MAP` (in/moo1/rebuild.manifest.json) the mesh is back at ORI 549 / STM 1,018 MATCH, rebuilds
  byte-identical; ORI 962 and STM 1,808 starts (6 more non-game starts each, not traced). `run_project_name_maps.py`:
  MoO1 now differs only at AIL_start_all_timers (no IDA function there), ORION2 22.
