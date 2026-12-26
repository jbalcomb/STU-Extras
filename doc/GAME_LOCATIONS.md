# Game installs, versions and where they are

Where each game version's files are, what each copy is used for, and the dates the files themselves state. Checked
2026-11-25. md5 values are the first 12 hex digits.

**Dates.** Only dates written inside the files count:
- *exe*: a string in the EXE (compiler build stamp, version, copyright year). See "Inside the EXEs".
- *archive*: the date and time a zip stores for each entry (part of the archive's content, so a copy keeps it).
  Our extracted file is tied to the entry by CRC-32.
- *readme*: a date in the release's own readme or patch notes.
- *unknown*: neither. Fill in from an outside source and name the source.

Filesystem modification times are not used anywhere in this doc. Windows changes them on copies and moves, so they
prove nothing.

**Inside the EXEs** (searched 2026-11-25 for date, time, copyright and version strings):
- MoO2 ORION2.EXE: build date `Mar 26 1997`, "Version 1.31" (also `May 19 1994`, from the DOS/4GW extender, and
  `14:44:26`, which is the same in the 1.1 and 1.3 EXEs, so not a build time). ORION95.EXE: `Mar 26 1997`,
  "Version 1.31". The 1.1 and 1.3 EXEs carry `Nov 09 1996` and `Mar 03 1997` the same way.
- MoM MAGIC.EXE (and WIZARDS.EXE from 1.30): no build date, only version and copyright year: `V1.0` (1.00 and 1.01),
  `V1.1`, `V1.2` with "Copyright Simtex Software, 1994"; `V1.3`, `V1.31` with "... 1995"; `v1.40n`, `v1.5`,
  `v1.51`, `v1.52` (1.52.03), `v1.60`. ITEMMAKE.EXE has none. "Copyright 1991" in every MoM and MoO1 EXE is
  Borland's runtime library, not the game.
- MoO1 (every version): no date or version string. The 1.2 and 1.3 readmes say the version is shown on the main menu
  screen, so it is in the game data, not the EXE.
- Starlord (all six EXEs): "MS Run-Time Library - Copyright (c) 1990, Microsoft Corp" and the `R6000`-series runtime
  errors: built with **Microsoft C**, not Borland like MoO1. The 1990 is the runtime library's year, not the game's.
- Civizard WIZARDS.EXE: RCS stamps `1995/11/10`, `1995/12/01` (library source revisions, not the build).

## Drives and links

| Path | What it is |
|---|---|
| `J:\STU_J\STU-Games\` | **The downloaded and archived originals**: release and patch archives (with their own entry dates), install disk sets, mirror downloads. The source of every install below. See "Downloaded and archived copies". |
| `J:\STU_WD\` | **Complete game installs, one folder per version.** Start here for "our copy" of a game. |
| `J:\STU_DASM\` | IDA 5.5 databases per version (`IDA55_<GAME><VER>\`), with a copy of each EXE, the name-sync reports and the exported `.asm` / `.lst` / `.map` / `.inc` / functions JSON. |
| `C:\STU_DASM\` | Older IDA workspace: the original named IDBs (`IDA55_MOM131`, with timestamped backups), MoO1 version folders, `CMK` (Civizard), `drake178` (his MoM disassembly and Borland CLIB). A separate folder, not a link. |
| `C:\STU_WD\` | Caster of Magic installs and scratch copies, DOSBox-X nightly, the GOG MoM community-patch files. A separate folder from `J:\STU_WD`. |
| `C:\claudeprojects` | **Junction to `J:\claudeprojects`**: one folder, two paths. |
| `C:\watcom` | Junction to `J:\claudeprojects\Watcom CPP 10.0a ISO\WATCOM_C10A\WATCOM`. |
| `C:\STU\devel\` | Source repos (ReMoM, mom131-bridge, moo1_130, starlords_1993, moo2_131, STU-Extras, ...). |
| imustai `~/devel/` | The Linux "AI Workstation" on the tailnet (SSH as `imustai`): moo1_130, moo2_131, momime, ReMoM tests. |

## Master of Magic (MoM)

**Used by:**
- *Name sync* (Piethawn `run_remom_name_sync.py`, `run_rename_sync.py`, `run_mom131_name_sync.py`): the named 1.31
  IDBs in `C:\STU_DASM\IDA55_MOM131` (built from `C:\moo\MAGICDV`, not the official 1.31).
- *Release name sync and release maps* (`run_release_name_sync.py`, `run_release_maps.py`): every
  `J:\STU_DASM\IDA55_MOM<VER>\` and its EXE (= `J:\STU_WD\MoM131CP_v<VER>\`), the 1.31 exports in
  `Piethawn\in\`. Output: `Piethawn\out\release-maps\` and the reports and `.asm` / `.map` next to each IDB.
- *Function coverage* (Piethawn function mesh): the 1.31 IDBs, the mom131-bridge `.MAP` / MODULES.TSV, ReMoM's
  `// WZD` markers.
- *ReMoM* (`C:\STU\devel\ReMoM`): behaviour is checked against the official 1.31 (`aabf5c934234` /
  `4123a5e17b78`); test saves and configs in `J:\STU_WD\MoM131`.
- *Modding* (ReMoM-Mods): which version fixed what: the release maps, the per-version `.asm`, the community-patch
  installs, `J:\STU_DASM\mom_patch_diffs`, the change logs (MOMDIFFP.TXT, the wiki).
- *Binary recreation* (`C:\STU\devel\mom131-bridge`, Borland C++ in `J:\STU_WD\BCC`): target = the official 1.31
  EXEs.

`J:\STU_WD\MoM131CP_v<VER>\` is a full 1.31 install converted to `<VER>` with drake178's Differential Patcher
(`MOMDIFFP.EXE`, `MOMDP_32.EXE`, `MOMDIFFP.TXT`). Every `J:\STU_DASM\IDA55_MOM<VER>\{MAGIC,WIZARDS}.EXE` is
byte-identical to the one in `J:\STU_WD\MoM131CP_v<VER>\` (checked for all 11).

| Version | Kind | Install | MAGIC.EXE | WIZARDS.EXE | Date |
|---|---|---|---|---|---|
| demo | official demo | `J:\STU_WD\MoM099` (MAGIC.EXE only: one combined program) | 686,912 `728725c29133` | – | archive: `MOMDEM.ZIP` installer entries 1994-08-07 |
| 1.00 | official, first release | `J:\STU_WD\MoM131CP_v100` | 298,992 `cf63f685e6f1` | 925,584 `a1acfc642799` | archive: install set `mpslabs.001`: WIZARDS 1994-09-27 11:01:38, MAGIC 11:05:32; exe: "V1.0", "Simtex Software, 1994" |
| 1.01 | official patch | `..._v101` | 295,040 `d496e846e4a3` | 925,200 `17322fafb9f0` | archive: `MOMUPD.ZIP` / `MOM1_01.ZIP`: WIZARDS 1994-10-01 19:54:32, MAGIC 19:54:36; readmes 1994-10-04, 1994-10-08; exe: "V1.0" |
| 1.10 | official patch | `..._v110` | 295,248 `6acee8f1275e` | 949,552 `a6a3f24d5177` | archive: `MOMV11.ZIP`: MAGIC 1994-10-14 11:22:48, WIZARDS 16:55:14; README 1994-10-15; exe: "V1.1" |
| 1.20 | official patch | `..._v120` | 300,576 `b74dec087409` | 979,488 `3fc0a7471db4` | archive: `momv12.zip` / `partup.zip`: WIZARDS 1994-11-18 11:52:54, MAGIC 11:53:00; README 1994-11-21 (`MOMV12.ZIP`: same EXEs, repacked with MOMV12.TXT 1994-12-07); exe: "V1.2" |
| 1.30 | official patch | `..._v130` | 302,512 `e01defd9edf7` | 998,272 `d174e0fc83fc` | exe: "V1.3", "1995" (no 1.30 archive in STU-Games) |
| 1.31 | official, last | `J:\STU_WD\MoM131` (with our saves and test configs) and `..._v131` | 303,264 `aabf5c934234` | 1,001,232 `4123a5e17b78` | archive: `mom131.zip`: WIZARDS 1995-03-03 15:08:36, MAGIC 15:08:42, ITEMMAKE 1995-02-17, README 1996-02-08 (a later repack); exe: "V1.31"; readme: "Distributed by MicroProse On-Line 1995" |
| 1.40n | unofficial patch | `..._v140n` | 303,264 `c8dc86c57585` | 1,001,232 `55c324daf1dd` | unknown (exe: "v1.40n") |
| 1.50.00 | unofficial patch | `..._v15000` | 303,264 `56724d43cb6b` | 1,001,232 `3216c8d8cf6b` | unknown (exe: "v1.5") |
| 1.51.00 | unofficial patch | `..._v15100` | 303,264 `6e4245eba8a4` | 1,001,232 `035f1c5f5aff` | unknown (exe: "v1.51") |
| 1.52.03 | unofficial patch | `..._v15203` | 303,264 `1d94cb0bd172` | 1,001,232 `901ce90777a6` | unknown (exe: "v1.52") |
| 1.60.00 | Community Patch (current) | `..._v16000` | 303,264 `5810323b8ee5` | 1,001,232 `7700b989590c` | unknown (exe: "v1.60") |

ITEMMAKE.EXE has three versions: 169,992 `a24433f258d2` (1.00); 177,226 `6e787482849b` (the 1.31 one: dated
1995-02-17 in `mom131.zip`); 177,226 `134c8e885b2c` (1.40n-1.60.00). The patcher's 1.01-1.30 folders carry the
1.31 ITEMMAKE, which is newer than those releases: their own ITEMMAKE is not in any archive we have.

The 1.31 README.TXT (25,930 bytes) has the change lists for 1.2 and 1.3.1; its only date is the year 1995.
`MOMDIFFP.TXT` names the versions and points to masterofmagic.fandom.com for the unofficial patches' change logs
(1.40n-1.51).

**The named 1.31 databases** (`C:\STU_DASM\IDA55_MOM131\{MAGIC,WIZARDS}.idb`, ReMoM-synced names) were built from
`C:\moo\MAGICDV`. Its WIZARDS.EXE carries a 4-byte gameplay patch over the official 1.31.

The original archives are in `J:\STU_J\STU-Games\MoM\` (see "Downloaded and archived copies"). Not MoM releases:
`MMOM30S.EXE` (a shareware multiplayer shell, v3.0s, for MoM 1.2; entries 1995-01..03), `MOM200.zip` (the 2009 fan
mod "MoM 2.0", with `MOM2.0.pdf`), `MOMCHEAT.ZIP` (a 1994 trainer), `MoMv131_Wizards_FlagDebug` (a modified 1.31
WIZARDS.EXE, md5 `ad0c3541bf40`; whether it is the `C:\moo\MAGICDV` build is not known, that folder is not on this
machine).

Other MoM material:
- `C:\STU_WD\GoG Master of Magic Patches\{140,151,152,Optional}`: community-patch data files.
- `J:\STU_DASM\mom_patch_diffs\`: diffs 1.31 -> 1.40n -> 1.50.00 -> 1.51.00 -> 1.52.03 -> 1.60.00, and 1.31 -> 1.60.00.
- `J:\STU_DASM\mom131_export`, `C:\STU_DASM\mom131_export`: the mom131 export.
- `C:\STU_DASM\drake178\`: drake178's material (Borland C++ CLIB sources, his email with Jim).

## Caster of Magic (CoM, Windows remake)

**Used by:** *modding and AI research* (the CasApi recorder in `casapi_build` / `casapi_recorder_src`): run in the
`*_scratch` copies, never in the install.

| Folder | What |
|---|---|
| `C:\STU_WD\Master of Magic Caster Windows` | install |
| `C:\STU_WD\CoM2_scratch` | scratch copy, with our `casapi_recorder.exe` |
| `C:\STU_WD\CoM2_Warlord`, `CoM2_Warlord_scratch` | Warlord mod installed (another Caster.exe build from the install's) |
| `C:\STU_WD\CoM2ModWarlord1.5.12.6.2` | Warlord mod 1.5.12.6.2 package |
| `C:\STU_WD\casapi_build`, `casapi_recorder_src` | our CasApi recorder |

## Master of Orion (MoO1)

**Used by:**
- *Binary recreation* (`C:\STU\devel\moo1_130`, imustai `~/devel/moo1_130`, Borland): target = 1.3 ORION.EXE
  `b3d04fca` and the cracked 1.3 STARMAP.EXE (sha256 `449d33a6…`, see the table).
- *Function coverage* (Piethawn function mesh): `in/moo1/` dumps from the 1.30 IDBs, moo1_130's `MATCHED.TSV`, its
  MAPs (`in/moo1/rebuild.manifest.json`); the MoO1 <-> MoM byte matches (`re/orion_mom_match.tsv`).
- *Star Lords binary rebuild* (`C:\STU\devel\starlords_1993`): started by Jim from moo1_130 (a clone at bfea7b3,
  2026-12-16); Star Lords worked out as differences from the MoO1 1.3 rebuild. See Starlord below.
- *ReMoO1* (`C:\STU\devel\ReMoO1`): behaviour reference = 1.3.
- *Version history* (bugs fixed between releases): the first release, the 1993-10-08 patch, 1.2 and 1.3 EXEs below,
  with the 1.2 / 1.3 readmes.

Versions come from the readmes (MOOV12, MOOV13) and from the archives; no EXE states its version.

| Version | Folder | ORION.EXE | STARMAP.EXE | Evidence |
|---|---|---|---|---|
| Starlord (pre-release) | `J:\STU_WD\MoO1_v099`, `C:\STU_DASM\_SL` | – (STARLORD.EXE 377,930 `0e4fa3c2269b`; also START, TEST, VORTEX, SETUP, FILES) | – | exe: Microsoft C runtime (c) 1990; no date of its own |
| first release (1.0) | `J:\STU_WD\moo1_i`: the original install set, `ORION.001`-`.004` (split zip) + INSTALL.EXE, STARMAP.EXE loose | inside `ORION.001`: 207,008, CRC `694DDA8D` | 544,272 `da51092b3532` (loose; no archive date) | archive: ORION.EXE 1993-09-10 02:57:26; data files 1993-09-06..09 |
| first release (1.0) | `J:\STU_WD\MoO1_1993-09-10` (the full install; until 2026-12-01 it was the content of `J:\STU_WD\MoO1_v130`) | 207,008 `8cb3b0e5d8e1` (CRC `694DDA8D`: the `ORION.001` entry) | 544,272 `da51092b3532` (same as `moo1_i`) | as above |
| patch of 1993-09-27 (number not stated) | `J:\STU_J\STU-Games\MoO1\MOO0927A.ZIP`, extracted in `MOO0927A\` (not in `J:\STU_WD` or `C:\STU_DASM`) | 207,216 `20df822f1477` | 544,640 `411eda1c641f` | archive: ORION.EXE 1993-09-27 12:19:50, STARMAP.EXE 12:20:06, MOO0927A.TXT 1993-10-09 |
| patch of 1993-10-08 (number not stated) | `C:\STU_DASM\MOO1008.ZIP`, extracted in `MOO1008\` | 209,712 `cc4e76ae7a6e` | 546,624 `58dea0d48d8c` | archive: ORION.EXE 1993-10-08 04:36:42, STARMAP.EXE 04:36:54; no readme |
| 1.2 | `C:\STU_DASM\MOOV12.ZIP`, extracted in `MOOV12\` | 210,640 `464dbf8852ad` | 558,160 `ad3dce62fb71` | archive: ORION.EXE 1993-11-12 14:53:04, STARMAP.EXE 14:53:28, README 15:09:54; README "Version 1.2 Changes" |
| 1.3 | `C:\STU_DASM\MOOV13.ZIP`, extracted in `MOOV13\`; `MPS_ORION` (full install) | 211,008 `b3d04fca9a77` | 563,328 `9f430289b141` | archive: ORION.EXE 1993-12-31 09:13:10, STARMAP.EXE 1994-01-04 13:31:26, README.TXT 1993-12-27, README.1ST 1994-01-05; README "Version 1.3 Changes" |
| 1.3, STARMAP cracked | `C:\STU_DASM\_MoO1v130`, `J:\STU_WD\MoO1_v130` (identical: the first-release install with the MOOV13 files over it; the uncracked STARMAP kept as `STARMAP.EXE.quiz_bak`) | 211,008 `b3d04fca9a77` | 563,328 `fb27ca6143eb` (sha256 `449d33a6…`): the 1.3 STARMAP with copy protection removed on purpose, one byte at file 0x71BE6 (`75 0D` -> `75 00`, in Copy_Protection_Quiz), so agents can run it | the rebuild / mesh target |

The 1.2 and 1.3 patches also replace LBX files (V11, RESEARCH, STARMAP, SPACE, DIPLOMAT; 1.3 adds HELP, INTRO2,
WINLOSE). `V11.LBX` in both was once read as a hint that the 1993-10-08 patch was 1.1, but that patch's ORION.EXE
does not load it. The version shows only as a
picture: `V11.LBX` entry 0 is the title with "PROGRAM VERSION 1.3 (c) 1993 SIMTEX SOFTWARE" (in 1.3) drawn in. The
first release has no `V11.LBX`, and its main menu shows no version (run in DOSBox, 2026-12-02).

- IDBs: `C:\STU_DASM\IDA55_MOO1130\{orion,starmap}.idb` and `J:\STU_DASM\IDA55_MOO1130\`. orion.idb was built
  from the 1.3 ORION.EXE (`b3d04fca`). starmap.idb's input (`C:\moore\starmap.exe`, md5 `6d109b03`) matches none of
  the STARMAP copies above: **open question**.
- IDBs of every release (2026-12-02; Piethawn NAME_SYNC_PROCESS.md Part E), each with its two EXEs:
  - `J:\STU_DASM\IDA55_MOO1130_official`: the MOOV13 EXEs, STARMAP uncracked; named from the 1.3 IDBs above.
  - `IDA55_MOO1120`, `IDA55_MOO1_1993-10-08`, `IDA55_MOO1_1993-09-27` and `IDA55_MOO1_1993-09-10`: named by code
    from 1.3.

  The unnamed database is kept beside each as `<EXE>.fresh.idb`.
- `J:\STU_DASM\IDA55_SL\`: the six Starlord EXEs and Jim's hand-made IDBs (`STARLORD-hand`, `START-hand`,
  `TEST-hand`, `VORTEX-hand`; no authority). `STARLORD.fresh.idb` and `VORTEX.fresh.idb` (2026-12-19, IDA55-Py
  `create_idb.py --profile msc16ne`) are the name ledger's release `IDA55_SL`, kept unnamed; `STARLORD.idb` is the
  fresh one with the ledger's names written in (2026-12-22); `VORTEX.idb` likewise (2026-12-23, when the description
  cross-match first placed VORTEX routines). The databases before that apply are kept as `<EXE>-pre-xmatch-20261223.idb`, and before the held pairs' apply (the
  same day) as `<EXE>-pre-heldread-20261223.idb`.
  `<EXE>.moo1-map.tsv` is its pairing with MoO1 1.3 (Piethawn `run_starlords_map.py`); the description cross-match's
  accepted pairs are Piethawn `out/release-maps/<EXE>.IDA55_SL.xmatch-map.tsv` (`run_sl_xmatch_map.py`). Starlord is Microsoft C 6 in MS LINK's NE overlay format, so nothing byte-matches MoO1.
  `ghidra\` and `ghidra-export\<EXE>\` (2026-12-23, Piethawn `run_ghidra_decomp.py`): Ghidra projects and their
  decompiled C for STARLORD and VORTEX, one function per IDA function start (`<EXE>.ghidra-map.tsv`).
- Rebuild repo: `C:\STU\devel\starlords_1993`, Jim's binary rebuild of Star Lords, based on the MoO1 1.3 rebuild
  (moo1_130 cloned at bfea7b3, 2026-12-16; its brief is `STARLORDS.txt`). Microsoft C 6.x and MS LINK, which aren't
  installed (`J:\STU_WD\MSC\` has the kits); the first deliverable is a map of every Star Lords routine against MoO1
  1.3. Game files it reads: `C:\STU_DASM\_SL` (read only).
- Rebuild repo: `C:\STU\devel\moo1_130` (and imustai `~/devel/moo1_130`), MoO1 1.3.

## Master of Orion II (MoO2)

**Used by:**
- *Binary recreation* (moo2_131, Watcom 10.0a / 10.6, WLINK, built under Wine on imustai): target = ORION2.EXE
  `da0de07f9b2e`; the game folder `game/official_131` on both machines; `tools/check.sh` proves byte identity.
- *Function coverage* (Piethawn function mesh): `in/moo2/` (ORION2.idb dump, the debug-symbol names and modules),
  moo2-source's `re/current/functions.tsv` (Ghidra).
- *ReMoO2* and any MoO2 modding: behaviour reference = 1.31 DOS (ORION2.EXE). ORION95.EXE is out of scope.

| Version | Folder | ORION2.EXE (DOS) | ORION95.EXE (Win95) | Date |
|---|---|---|---|---|
| 1.1, the release | `J:\STU_J\STU-Games\MoO2\Master Of Orion 2 Battle At Antares (1996)(Microprose Software Inc).zip` (401 entries), extracted in `_Master Of Orion 2 ... (1996)...\` and `_MoO2-v110 Files\` | 2,593,723 `bef5dfc21965` | – (none in the zip) | exe: "Version 1.1", built `Nov 09 1996`; archive: every entry 1996-12-24 23:32:00 (one stamp for all: a repack, not per-file dates) |
| 1.2 patch | `...\MoO2\ftp.atari.com patches moo2\moo2v12.zip` (one `Moo2v12.exe`, 1,647,392: an RTPatch 1.1 → 1.2 updater, not an archive) | 2,598,945 `212fd0303f81` (made by running the updater on 1.1; in `J:\STU_DASM\IDA55_MOO2120`) | – | exe: "Version 1.2", built `Nov 21 1996`; archive: 1996-12-20 08:54:04 |
| 1.3 patch | `...\moo2v13.zip` | 2,606,047 (CRC `B29B268C`) | 1,562,624 (CRC `E78428C9`) | exe: "Version 1.3", built `Mar 03 1997`; archive: ORION2 1997-03-03 14:12:12, ORION95 14:11:58, README 1997-02-11 |
| 1.31 patch | `...\moo2v131.zip` (29 entries); also `MoO2\moo2v131.zip`, `_moo2v131\`, `moo2v131 (update)\` | = the CD 1.31 below (CRC `4EBDC5F0`) | = below (CRC `6EFED6B7`) | archive: ORION2 1997-03-26 14:06:42, ORION95 14:11:00, Readme 1997-04-11 10:03:10 |
| 1.31 German patch | `...\moo2131d.zip` (19 entries, German LBXs) | 2,612,010 `921969283f9c` | 1,564,160 `cd89463917aa` | exe: "Version 1.31", built `Mar 26 1997`; archive: ORION2 1997-03-26 15:52:16, ORION95 15:56:56 |
| 1.31, CD release | `J:\STU_WD\MoO2_v131`, `C:\STU_DASM\_MoO2v131` (410 files, 262 MB) | 2,612,010 `da0de07f9b2e` | 1,564,160 `53244deb787d` | exe: built `Mar 26 1997`; readme: "Version 1.31, 11 April 1997"; same EXEs as `moo2v131.zip` |

- It is the CD release: `orioncd.ini`, both the DOS and the Windows 95 EXEs. Readme.txt has the 1.31, 1.3 and 1.2
  change lists; the 1.31 update was shipped as `MOO2V131.ZIP`. `file_id.di` is a 1997 BBS distribution banner, not
  MicroProse's.
- Before 2026-11-25 the imustai game folder held 29 files: ORION2.EXE, ORION95.EXE, Readme.txt and 26 text/data LBXs
  (GAME, HELP, RACES, TECHNAME, PATCH13, ...). They are the 29 entries of `moo2v131.zip`: the 1.31 patch alone.
- The `14:44:26` in every ORION2.EXE (1.1, 1.3, 1.31) is the same in all three builds, so it is not a build time;
  only the dates differ.
- Copies for the rebuild (all 410 files, md5-checked 2026-11-25): `J:\claudeprojects\masteroforion2\game\official_131`
  (= `C:\claudeprojects\...`, the same folder) and imustai `~/devel/moo2_131/game/official_131`.
- IDBs: `C:\STU_DASM\IDA55_MOO2131\{ORION2,ORION95}.idb`, `J:\STU_DASM\IDA55_MOO2131\`,
  `J:\STU_DASM\IDA55_MOO2131_FUMS_20250611\`.
  - The two 1.31 ORION2.idb files differ:
    - C: is the P6 database, swapped in 2026-12-02.
    - J:'s is an older one, from before P6.
- IDBs of the other DOS releases (2026-12-02; Piethawn NAME_SYNC_PROCESS.md Part F): `J:\STU_DASM\IDA55_MOO2110`,
  `IDA55_MOO2120`, `IDA55_MOO2130` and `IDA55_MOO2131D` (the German 1.31).
  - Each holds `ORION2.EXE`, `ORION2.LE` (the IDB's input) and `ORION2.idb`, named from that EXE's own debug
    symbols (every MoO2 ORION2.EXE has them).
  - The 1.3 ORION2.EXE is md5 `a15258bd05c5`.
  - **The 1.2 ORION2.EXE** (2,598,945 bytes, `212fd0303f81`, "Version 1.2", built `Nov 21 1996`) exists only in
    `IDA55_MOO2120`. It was made by running the 1.2 updater `moo2v12.exe` (RTPatch) in DOSBox-X over a copy of 1.1's
    ORION2.EXE and its BEAMS, FONTS and HELP LBXs. It has no ORION95.EXE, because 1.1 has none.
- Rebuild repo: imustai `~/devel/moo2_131/moo2-source` (git; the working copy). Copies on this machine:
  `C:\claudeprojects\masteroforion2\moo2-source` (= `J:\...`; a read-only git clone, refreshed 2026-12-23 to 344597f5:
  the 1,550 tracked files incl. src/, tools/, trials/, ref/, analysis/, re/current/ (Ghidra export) and the tracked
  part of work/; untracked work/ and the Ghidra project are not copied; don't edit or commit there; refresh with
  `git fetch imustai:devel/moo2_131/moo2-source main && git merge --ff-only FETCH_HEAD`) and `...\moo2` (an older
  copy with local Ghidra and build work). `C:\STU\devel\moo2_131\moo2-source` is a source-only package (commit
  dc08ffb). Piethawn's function mesh reads the clone (2026-12-02).
- Toolchain: `J:\claudeprojects\masteroforion2\toolchain\watcom100a`, `watcom106` (junctions to the Watcom ISOs in
  `J:\claudeprojects\Watcom CPP 10.0a ISO`, `...10.6 ISO`).

## Downloaded and archived copies (`J:\STU_J\STU-Games`)

Scanned 2026-11-25: 11,307 files, every zip (including self-extracting EXEs and split volumes) read for its entry
dates and CRCs, every EXE hashed. Many archives are kept two or three times (`name (2).zip`, `name (3).zip`):
same content.

| Folder | What | Key archives (entry dates) |
|---|---|---|
| `MoM\__old_scraps\_MoM Versions Archive\` | MoM official patches | `MOMUPD.ZIP`, `MOM1_01.ZIP` (1.01, 1994-10-01), `MOMV11.ZIP` (1.10, 1994-10-14), `MOMV12.ZIP` (1.20, 1994-11-18; repacked 1994-12-07), `MOMDEM.ZIP` (demo, 1994-08-07), `MMOM30S.EXE` (not MoM: a multiplayer shell), `Master of Magic V1.31 (1995) [ORIG]\` |
| `MoM\__old_scraps\ftp.atari.com patches mom\` | the official patch mirror | `mom131.zip` (1.31, 1995-03-03), `partup.zip` (1.20, 1994-11-18) |
| `MoM\__old_scraps\Master of Magic Enhanced (1993)...\`, `MoM\MoMv131_Wizards_FlagDebug\` | install disk set `mpslabs.001` | 1.00 MAGIC / WIZARDS, 1994-09-27 |
| `MoM\MOMV11_`, `momv12_`, `mom131_` | the patches, extracted | |
| `MoM\MoM131_LBX` | 1.31 LBX files | |
| `MoM\_MOMDEM\` | demo | `MOMDEM.ZIP` |
| `MoO1\_MoO Versions Archive\` | MoO1 patches | `MOO0927A.ZIP` (1993-09-27), `MOO1008.ZIP` (1993-10-08), `MOOV12.ZIP` (1.2, 1993-11-12), `MOOV13.ZIP` (1.3, 1993-12-31 / 1994-01-04) |
| `MoO1\ftp.atari.com patches moo\` | patch mirror | `moov13.zip`, `mooindex.zip` (docs MOOINDEX / MOOREF12, 1993-11-08) |
| `MoO1\__20211010\archive_org\000605-MasterOfOrion\...\disk1\` | first-release install disks | `ORION.001`: ORION.EXE 1993-09-10 |
| `MoO1\_MOO1-v120 Files`, `_MOO1-v130 Files`, `MoO1-*_LBX*` | 1.2 / 1.3 files sorted by type | |
| `MoO2\` | MoO2 release and patches | `Master Of Orion 2 Battle At Antares (1996)(Microprose Software Inc).zip` (1.1), `ftp.atari.com patches moo2\{moo2v12, moo2v13, moo2v131, moo2131d}.zip` (1.2, 1.3, 1.31, 1.31 German), `moo2v131.zip`; extracted: `MoO2\`, `MoO2_v131\`, `_moo2v131\`, `_MoO2-v110 Files\` |
| `MoO3\` | Master of Orion 3 | `Moo3 Patch_v125.exe` only (the 1.25 patch, no game) |
| `SL\` | Star Lords (SimTex, 1993) | `starlords.zip`: all six EXEs 1993-05-06 (= `J:\STU_WD\MoO1_v099`); `_20211010\fileplanet ... Star-Lords-Demo` |
| `ML\`, `_20201203\MetalLords\` | Metal Lords: The Inner Circle demo (SimTex) | `mlords.zip`: INTRO.EXE, SOUND.EXE 1995-05-01, MLORDS2.TXT 1995-05-06 (Borland C++) |
| `RRB\` | 1830: Railroads & Robber Barons (SimTex) | many mirror zips, all repacks (entries 2004-2014; archive.org's: one stamp 1996-12-24). 1830.EXE 489,440 `ca4863cbe1bd` (every copy the same): exe `Mar 17 1995`, Borland C++ |
| `CMK\` | Civizard: Majutsu no Keifu, **PlayStation** (SLPS-00618) | disc images (`.zip`, `.7z`), emulator (ePSXe 1.9.0, BIOS SCPH1000), fan assets (`Assets_Marzepain_Discord_20210725`) |
| `MP\` | Metroid Prime | both folders empty |
| `_MicroProse Files\` | MicroProse installer and utilities | `RUNME.001` (entries 1991-07..1994-01-05), MPSCOPY, PKUNZJR, BOOTDISK |
| `_20201203\` | downloads of 2020-12-03 from game sites | MoM (Abandonia, archive.org, DOS Games Archive, GamesNostalgia, ...): `mom131.zip`, `Patch 1.31.zip`, `momdemo.zip`, `MOMCHEAT.ZIP`, `msdos_mom.zip` (a 1.31 install repack); MoO `MOO_GUS.ZIP` (Gravis Ultrasound patch, 1993-12-29) |
| `_patches\MoM-Fandom\` | community patch tools | `fileset.zip` (FILESET, REVERSE: 2015-2019) |
| `_MoM_Mod`, `_audio`, `_graphics`, `_Sources` | mod notes, saved web pages, links | |

**Used by:** every effort that needs to prove which release a binary is: the archive entry dates and CRCs are the
evidence for the version tables above. Start from these archives, not from an extracted copy, when building a new
install or a new IDB.

## Civizard: Majutsu no Keifu (Japanese MoM)

A PlayStation game (SLPS-00618). The archived discs are in `J:\STU_J\STU-Games\CMK\`.

**Used by:** *Civizard RE* (`J:\claudeprojects\civizard`) and the *font project* (remom-fonts, via
`J:\STU_WD\Civizard_handoff`); *ReMoM*, for comparison with a Japanese port of MoM.

- `C:\STU_DASM\CMK\`: files from the disc; WIZARDS.EXE 1,368,064 (exe: RCS stamps from 1995-11/12, see above).
- `J:\STU_DASM\Civizard - Majutsu no Keifu (Japan).zip`, `J:\claudeprojects\Civizard - Majutsu no Keifu (Japan).zip`.
- RE repo: `J:\claudeprojects\civizard\{cmk,game,ref,toolchain}`, with its Ghidra project
  (`cmk\re\ghidra_cmk\cmk.gpr`: WIZARDS.EXE and its 28 code overlays) and its MoM pairs
  (`cmk\re\wizards_names_mom.tsv`). Hand-off package for the font project: `J:\STU_WD\Civizard_handoff`.
- `J:\STU_DASM\IDA55_CMK\`: the name ledger's release `IDA55_CMK` (2026-12-19). `WIZARDS.EXE` (copy of the disc's),
  `WIZARDS.fresh.idb` (IDA55-Py `create_idb.py --profile psx`: IDA's psx loader, Psy-Q signatures) and
  `WIZARDS.idb`: the fresh database plus 84 functions at the Ghidra project's starts, IDA's wrong "does not return"
  flags cleared and the functions they cut short extended to their epilogues (Piethawn `run_civizard_*.py`; the
  steps before are kept as `WIZARDS-pre-ends.idb`, `WIZARDS-pre-noreturn.idb`), then the ledger's names
  (2026-12-22; before that, `WIZARDS-pre-names-20261222.idb`). `WIZARDS.mom-map.tsv` joins the
  Civizard repo's pairs to MoM 1.31 by address; `overlays.mom-pairs.tsv` lists the code overlays.
  The 28 code overlays have one database each, `<STEM>.idb` named by the BMF (COMBAT, MAGIC, SPELLS, ...; 2026-12-24,
  Piethawn `run_civizard_overlays.py`): `<STEM>.EXE` is the Civizard repo's decompressed BMF entry wrapped as a
  PS-X EXE at its load address (IDA's input, not a file of the game), `<STEM>.fresh.idb` its fresh database,
  `<STEM>.idb` that plus functions at the Ghidra project's overlay starts and WIZARDS.idb's names as labels on the
  main EXE's range, then the same "does not return" fix (`run_civizard_overlay_fix_ends.py`; before it
  `<STEM>-pre-ends.idb`) and, for COMBAT, MAGIC and NEWGAME, the ledger's names (before them
  `<STEM>-pre-names-20261224.idb`, COMBAT also `-pre-names2-20261224`). `<STEM>.mom-map.tsv` holds each overlay's
  pairs (`run_civizard_overlay_map.py`), `overlays.summary.txt` their counts.

## Compilers and tools

| What | Where |
|---|---|
| Borland C++ (MoM, MoO1) | `J:\STU_WD\BCC` |
| Microsoft C (Starlord) | `J:\STU_WD\MSC\{C600, MSC, MSC30, MSC30i, MSC60A, MSC60AX}`. Starlord's runtime is (c) 1990, which fits C 6.0; which version built it is not proven. |
| Watcom C/C++ 10.0a, 10.6 (MoO2) | `J:\claudeprojects\Watcom CPP 10.0a ISO`, `...10.6 ISO`; `C:\watcom` |
| IDA Pro 5.5 | `C:\STU_DASM\IDA55`, `J:\STU_DASM\IDA55` |
| DOSBox-X nightly | `C:\STU_WD\dosbox-x-nightly` (linked from `J:\claudeprojects\masterofmagic\toolchain\dosbox-x\x`) |
| Ghidra 12.1.4 | `J:\claudeprojects\ghidra_12.1.4_PUBLIC_20260921.zip` |

## Open questions

- MoM 1.30's release date: no 1.30 archive in STU-Games (the EXE says only "1995"). The unofficial patches'
  dates (1.40n-1.60.00): none in our files.
- MoO1: the version number of the 1993-10-08 patch (`MOO1008`). The game can't tell: its ORION.EXE never loads
  `V11.LBX` (only the 1.2 and 1.3 EXEs do), and its main menu shows no version (run in DOSBox, 2026-12-02). The first
  release shows none either (hence the dated folder name).
- MoO1 starmap.idb's input EXE (`6d109b03`) is not one of our STARMAP copies, nor the cracked 1.3 one.
- Rebuild targets are cracked on purpose where the game asks a copy-protection question (agents must be able to run
  them). A target whose hash differs from the official file is expected: find the bytes and note why.
