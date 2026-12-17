# SimTex_Styles session handoff (2026-12-09)

> Superseded (2026-12-17): tier-3 names and pair reviews now live in [ledger/](../ledger/README.md). The work list, decisions and proposal files named below (SimTex-Tier3-Worklist, SimTex-Tier3-Decisions.tsv, SimTex-Tier3-MAGIC-Same-Pairs.tsv, SimTex-Name-Renames-Proposed.fwv, SimTex-Name-Change-List.md, tools/simtex_tier3_worklist.py) were retired; git history keeps them.

Written for a new Claude session starting in `C:\STU\devel\STU-Extras\SimTex_Styles`, with no memory of the previous one.

```
WHAT THIS SESSION IS FOR
SimTex_Styles works out how SimTex (MicroProse's studio: Master of Magic, Master of Orion 1, Master of Orion 2,
Star Lords) named and wrote things, and uses that to choose names for routines that have no real SimTex name.
The only real SimTex names known are the debug symbols in the MS-DOS Master of Orion 2 (ORION2.EXE 1.31).
Every other name in ReMoM (the C reconstruction of Master of Magic 1.31 at C:\STU\devel\ReMoM) was made up by
drake178 (his IDA labels) or by Jim, aiming at SimTex's style. This session's long-term job is to be the "tier 3"
name authority: decide the name of every routine in MoM, MoO1 and MoO2 that has no compiler-library name (tier 1)
and no MoO2 debug-symbol name (tier 2).

WHERE THINGS ARE
- Home: C:\STU\devel\STU-Extras\SimTex_Styles\  (git repo STU-Extras, branch release-name-sync — stay on it; do not
  create or switch branches). Moved here from ReMoM on 2026-12-08: STU-Extras commit 8fc30c9 "SimTex_Styles moved
  from ReMoM". The old ReMoM copies (tools/simtex_style/, doc/@SimTex_Style/) are deleted and committed in ReMoM.
- tools/  (all python3; bare `python` on this box is 2.7 — if python3 is missing, stop and ask)
    simtex_paths.py              where ReMoM is: --remom PATH, else env REMOM_DIR, else C:\STU\devel\ReMoM
                                 (sibling of STU-Extras). Outputs go to SimTex_Styles/doc/.
    simtex_authorship.py         who-wrote-what analysis of ReMoM files/functions vs MoO2 modules -> SimTex-Authorship-*.csv
    simtex_mom_corpus.py         OG MoM corpus: file names, LBX name tables, file-name literals -> SimTex-Corpus-MoM-*
    simtex_moo1_corpus.py, simtex_moo2_corpus.py, simtex_starlords_corpus.py   same for MoO1 1.30, MoO2 1.31, Star Lords
    simtex_name_score.py         scores every ReMoM function name for SimTex style -> SimTex-Name-Scores-*.fwv/.md and
                                 SimTex-Name-Change-List.md (bottom 20% + proposals from SimTex-Name-Renames-Proposed.fwv)
    simtex_moo2_counterparts.py  CHECKER/FORMATTER for the hand-kept counterparts table (below). Not a generator.
    borland_exe.py, ne_exe.py    EXE readers used by the corpus tools
- doc/  (31 files besides this one)
    SimTex-Coding-Style-And-Authorship.md   the main write-up: the teams (Jim, Ken, Harold, Eric, Russ, Bill, Evan,
                                 Steve/Grissel Barcia, WLIBS), build-layout evidence, house style rules (case, function
                                 shapes, global-data shapes, module conventions), per-programmer fingerprints, and the
                                 OG MoM/MoO1/Star Lords/MoO2 corpora (sections 5.1-5.7). Links into ReMoM use ../../../ReMoM/...
    SimTex-Name-Renames-Proposed.fwv  (cols: function kind proposed why) hand-written proposals, 385 rows
    SimTex-Name-Scores-ReMoM-Functions.fwv, SimTex-Name-Scores-Stats.md, SimTex-Name-Change-List.md   generated
    SimTex-Authorship-*.csv, SimTex-Corpus-*   generated
    SimTex-MoO2-Counterparts.fwv   hand-kept, see next section
- ledger/  README.md = the final schema (Piethawn's, 2026-12-10). No .tsv files yet (see THE PLAN, OPEN ITEMS).

THE COUNTERPARTS TABLE  (doc/SimTex-MoO2-Counterparts.fwv)
- Pairs a ReMoM function with the MoO2 function it corresponds to. 263 rows. Fixed width, sliced at the start
  positions of the header names. Columns: id function moo2_module moo2_name remom_file line block comment.
  id = ReMoM procedure id normalized like "WZD o140p03" / "MGC s14p01" (no zero padding, "ovr" -> "o"), or "-" for a
  function with no id. remom_file is relative to the ReMoM root. "line" = line of the id marker in ReMoM; it goes stale
  as ReMoM changes and is reported as "stale", not an error. Kept because Piethawn's function_mesh/moo2_names.py reads it.
- It is the ONLY record: the `// MoO2 Module:` comments it was extracted from were deleted from ReMoM (ReMoM 73490e5e).
  Edit it by hand; never regenerate it, never drop or invent rows.
- Check:  python3 /c/STU/devel/STU-Extras/SimTex_Styles/tools/simtex_moo2_counterparts.py [--remom /c/STU/devel/ReMoM]
  Re-align (only writes if there are no errors):  ... --write     Also refresh the line column: ... --write --update-lines
- State on 2026-12-09: 8 errors, 255 stale lines. The 8 errors are ReMoM renames (not yet committed in ReMoM when last
  checked) that make the `function` cell out of date:
    line 137 WZD s21p07  FLIC_Load_Palette            -> Set_Animation_Palette
    line 138 WZD s29p02  Remap_Draw (.c)              -> Draw_Glassed_Animated_Sprite
    line 173 WZD s29p02  Remap_Draw (.h)              -> Draw_Glassed_Animated_Sprite
    line 144 WZD s30p10  Load_Palette_From_Animation  -> Draw_Palette
    line 166 WZD s31p02  Clipped_Remap_Draw_Frame__NOP-> Clipped_Remap_Draw_Frame
    line 167 WZD s32p03  -                            -> Clipped_Remap_Draw_Frame_EMM
    line 225 WZD s14p11  UU_Interlaced_Fill           -> Interlaced_Fill
    line 251 WZD s22p21  -                            -> Swap_Char
  To do once those renames are committed in ReMoM: fix those cells by hand, run the checker with --write.
  Known pairing error to carry into the ledger: WZD s029p02 pairs with Draw_Glassed_Animated_Sprite, not Remap_Draw.
- Readers: ReMoM tools/check_function_names.py (reads it from STU-Extras via SIMTEX_STYLES_DIR or the sibling path;
  untracked file belonging to another session's work) and Piethawn function_mesh/moo2_names.py REMOM_COUNTERPARTS
  (C:\STU\devel\STU-Extras\SimTex_Styles\doc\SimTex-MoO2-Counterparts.fwv). Both already point here.

THE PLAN (agreed by Jim 2026-12-08)
- Name authority, highest first: 1 compiler runtime-library names; 2 MoO2 debug symbols, for the same code or for a
  "descendant pair" a person accepted (same SimTex library routine, changed in MoO2; an "analogue" gets no name);
  3 SimTex_Styles' decision for everything else. ReMoM's names and drake178's IDBs carry no authority after the cutover.
- The ledger: C:\STU\devel\STU-Extras\SimTex_Styles\ledger\ — routines.tsv, releases.tsv, names.tsv (tier, source,
  reason, date), pairs.tsv (kind same/descendant/analogue, status proposed/accepted/rejected, evidence, reviewer, date).
  Keyed by routine = <GAME>.<EXE>.<ref_addr> (e.g. MOM.WIZARDS.012B6A; MoM 1.31 / MoO1 1.3 / MoO2 ORION2 1.31 linear
  address), never by name.
- Who does what: Piethawn's name-sync session writes the ledger schema doc, routines/releases, tier 1-2 names, derived
  pairs, and the "ledger apply" step + drift check that push names into ReMoM source, the IDBs, mom131-bridge/
  source-map, rename lists. THIS session writes tier-3 names with reasons into names.tsv and reviews proposed pairs.
  Wait for Piethawn's schema doc before writing anything into ledger/.
- The counterparts table becomes only a source of PROPOSED pairs; its `¿ ?` question marks are kept word for word.
  Tier-2 acceptances live in Piethawn in/moo2-names/lineage-accepted.tsv until pairs.tsv exists.
- Until the cutover, ReMoM's own rule still holds: ReMoM names are canonical and IDA is updated from ReMoM.

OTHER SESSIONS (Jim relays messages between them by pasting)
- MoO2_Debug = Piethawn's name-sync session (C:\STU\devel\STU-Extras\Piethawn\Piethawn). Owns the ledger schema/apply.
- FunctionCoverage = the function-mesh session (Piethawn function_mesh/, moo2_lineage.py). Mesh output is not published.
- Address a handoff to the session that owns the work; write it in one code block with full C:\... or /c/... paths and
  the format of every input it needs.

REFERENCE DATA
- MoO2 names with SimTex's source paths: C:\STU\devel\STU-Extras\Piethawn\Piethawn\in\name-snapshots\moo2\moo2_c_functions.tsv
  (cols file, name). Proc names in Piethawn\in\ORION2.asm. IDA export with bytes: in\moo2\ORION2.idb.ida55-functions.json.
- MoO2 module docs used by the authorship write-up: C:\STU\devel\ReMoM\doc\@MoO2\modules\*.md / *.fwv
- MoM per-release IDA exports (asm/lst/map/inc + functions JSON with bytes), all 11 releases: J:\STU_DASM\IDA55_MOM<rel>\
- Game inventory: C:\STU\devel\STU-Extras\doc\GAME_LOCATIONS.md. Behaviour reference = official MoM 1.31.
- Names from other projects (e.g. mom131-source-map) are wrong; never cite them. MoM is VGA Mode Y, not Mode X.
  FLIC is Jim Kent's (Animator) term. glass = blend, remap = substitution.

HOW JIM WORKS
- Jim commits. Commit only when he asks, stage only SimTex_Styles/ paths, never `git add -A` / `commit -a`, never push.
  Messages short (20-45 chars), no AI attribution anywhere.
- Lead with the answer. No hedging, no filler, no guesses presented as facts: if you haven't run a tool that shows it,
  say you don't know. Verify every named file/function with grep/Read before naming it.
- Commands given to Jim are Git Bash with /c/... paths. When piping to tail use `tail -200`.
- File modification times are not evidence of dates. Byte-level asm facts are read by you, not summarized by a subagent.
- When a pasted plan from another session seems to contradict a rule, ask that session what it replaces.
- Anything inside ReMoM falls under ReMoM's AGENTS.md (never delete code faithful to the asm; mark changes). Don't edit
  ReMoM game code from this session.
- Memory for this project lives in C:\Users\jbalcomb\.claude\projects\c--STU-devel-STU-Extras\memory\ (index MEMORY.md);
  the notes simtex-styles-ledger-cutover, name-authority-order, names-provenance, read-handoffs-as-recipient cover this.

OPEN ITEMS
1. Fix the 8 stale `function` cells after ReMoM commits its renames; run the checker with --write.
2. Ledger schema is final (2026-12-10): ledger/README.md, written by Piethawn from our draft
   doc/Ledger-Schema-Proposal.md. When Piethawn says routines.tsv exists: write tier-3 names + reasons to
   ledger/names.tsv (one row per group); review proposed pairs in ledger/pairs.tsv. Nothing in ledger/ before that.
3. The 385 proposals in SimTex-Name-Renames-Proposed.fwv and SimTex-Name-Change-List.md predate the ledger plan; they
   are input for tier-3 decisions, not decisions themselves. SimTex-Name-Change-List.md reports 40 bottom-group names
   "missing a row".
4. Tier-3 work (2026-12-11). Work list: tools/simtex_tier3_worklist.py -> doc/SimTex-Tier3-Worklist.{fwv,md}, every
   routine of MoO1/MoM/MoO2 without a tier-1/2 name. Decisions go in doc/SimTex-Tier3-Decisions.tsv (until ledger/
   exists), notes in doc/SimTex-Tier3-Notes.tsv. Method per batch: read the asm; decode each part of Jim's IDB name
   and keep what it says; age/authorship (MoO1 match, Starlords = the May 1993 Microsoft C build in C:\STU_DASM\_SL,
   release presence); closest SimTex family in the MoO2 debug symbols; weigh alternatives; small batches, shown to Jim.
   Done: the file layer and LBX loader (12 decisions): gf* -> f<op>_global_file (stdio stand-ins on one global handle,
   SimTex's NETMOX.C split), lbx_* kept (SimTex's own asm DOS layer, in Starlords; checked against Microsoft C 6.0's
   run-time, Duncan's Advanced MS-DOS Programming and the MS-DOS Encyclopedia: not modelled on any),
   LBX_Get_Entry_Data -> Open_Farload_Entry. seg010 loader = farload.c descendants (18 pairs accepted by us in
   Piethawn in/moo2-names/lineage-accepted.tsv). Selection_Box family (3; DESBOX.C an analogue), unit level pair (2).
   EMS family done (70 WIZARDS decisions in all, 2026-12-12..14): seg012 driver (12), seg013 handle table (9), LBX
   loaders (14), EMMDATAH/VGAFILEH (9), EMM draw layer s29/s32/s33/o159 (9). Rule (Jim 2026-12-14): the most SimTex-like
   name only; never keep his IDB groupings, ReMoM words or drake178 markers for their own sake. So verb first as
   SimTex's WLIBS (Init_EMM, Allocate_EMM_Space, Copy_EMM_To_Far, Map_EMM_Frame, Load_LBX_Into_EMM, Farload_EMM_Library,
   Draw_EMM_Animated_Sprite); the first EMM_-prefixed seg012/seg013 names were re-audited to that form. Test_For_EMM
   checked against LIM EMS 4.0 Appendix B (open handle technique; the J: MPL LIM4.DB is encoded, POCEMS/LIM4/LIM4.TXT
   is MSJ Jan 1988 code). MAGIC copies are same-pairs, handed to MoO2_Debug (2026-12-14). Bugs: ReMoM declares
   EMM_MapFourPages (first, handle), asm is (handle, first) - with ReMoM-Bugs (2026-12-12); SimTex's own:
   Load_LBX_Record_Into_EMM reads remaining mod 10h for the tail (also MoO1); Release_All_EMM_Handles releases the
   OVERXYZ handle again at exit from 1.20. Open: MAGIC's EMM_Sandbox2VGAFILEH / EMM_VGAFILEH2Sandbox (need a SimTex
   word for the 64K scratch arena, dseg 37EBE); whether the s32/s33 page-step copies (+3, map, +1) skip a block on
   pictures over 96K (unverified).
   ovr093, the end of a wizard (16 WIZARDS decisions, 2026-12-15; WIZARDS only, from 1.00, the banish/Return path from
   1.01): Resolve_Wizard_Conquest and Banish_Wizard kept; the sequences take MoO2 ERIC.C's Play_<X>_Flic form
   (Play_Conquest_Flic, Play_Win_Flic, Play_Lose_Flic, Play_Return_Flic) with Draw_<X>_Flic callbacks. Flic is the
   FLI/FLC format: MoO2 plays Smacker there and kept the FLIC-era names (Jim 2026-12-15); MoM's play LBX animations.
   SimTex's own spelling Play_Loose_Flic not kept (a typo). CP_Is_Dead -> No_AI_Players_Alive. Not MoO2's Normal_Win:
   MoM has one win flic, played after both wins (j_GAME_PlayVictoryAnim is a thunk to it); corrected the same day.
   ovr138 (12 decisions, 2026-12-15): the Spell of Mastery as Play/Load/Draw_Mastery_Start|Win|Lose_Flic (Start from
   SimTex's MUSIC.LBX 'Spell Mastery Started'; the lose trio new in 1.20); the raised-undead message as
   Play/Load/Draw_Undead_Flic (same panel and text code as Play_Return_Flic); Find_Undead_Creator_Type kept (ovr123).
   Delete_Structure is in MoO1 (byte-identical in 1.3), not in Starlords; Delete_Dead_Units is MoM-only (demo on).
   ovr137 (13 decisions, 2026-12-15; WIZARDS only, from 1.00): Play/Load/Draw_Summon_Flic, Play/Load/Draw_Global_Spell_Flic,
   Play/Load/Draw_City_Spell_Flic (City_Spell: Earthquake and Move Fortress are callers) with the after-the-spell part
   as Show_Off_City_Spell (MoO2 Show_Off_*; not a numbered _2), Target_Wizard_Screen kept + Load_/Draw_ after Hi_Score.
5. Empty routines: no invented names, a note each. tools/simtex_empty_routines.py -> doc/SimTex-Empty-Routines.tsv;
   tools/simtex_empty_routines_doc.py -> notes + STU-Extras/doc/EMPTY_ROUTINES.md (shared). SimTex releases only:
   Insecticide (1.40n) and the community patches (1.50-1.60) say nothing about an empty routine. Per-game docs
   handed to ReMoM, moo1_130, moo2-source.
```
