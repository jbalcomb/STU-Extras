# Empty routines in Master of Orion 1, Master of Magic and Master of Orion 2

Shared notes on routines that do nothing, or only return a constant, in some or all of SimTex's releases. Built by the SimTex_Styles session from the IDA exports of every release (`SimTex_Styles/tools/simtex_empty_routines.py`, `simtex_empty_routines_doc.py`).

## Why they matter

- **Naming.** A routine's name should come from what it does. An empty routine does nothing, so the name ledger (`SimTex_Styles/ledger/`) gives it no invented name; it gets a note instead (`SimTex_Styles/doc/SimTex-Tier3-Notes.tsv`). A name is given only where the callers say what the routine was for.
- **History.** Many were real routines once: a debug writer compiled out for release, a loader whose feature was cut, a hook one programmer kept. A few change between SimTex's releases.
- **SimTex kept them, with names.** MoO2's debug symbols name its empty routines (below): the only direct evidence of what SimTex called routines like these.

## How they were found

From the bytes of every function in the IDA exports (`J:\STU_DASM\IDA55_*\<EXE>.idb.ida55-functions.json`; MoO2 1.31: Piethawn `in/moo2/ORION2.idb.ida55-functions.json`):

| Shape | 16-bit (MoO1, MoM; Borland C++) | 32-bit (MoO2; Watcom) |
|---|---|---|
| empty | `55 8B EC [EB 00] [5D] CB` (`push bp / mov bp,sp / pop bp / retf`) | `C3` (`ret`) |
| constant | the same around `33 C0` (`xor ax,ax`) or `B8 nn nn` (`mov ax,n`) | `31 C0` / `B8 nn nn nn nn`, then `ret` |

`EB 00` is Borland's jump to the epilogue after `return`.

**Releases.** Only SimTex's releases count:
- MoO1: 1993-09-10, 1993-09-27, 1993-10-08, 1.2, 1.3 (reference: official 1.3).
- MoM: the demo (MAGIC only), 1.00, 1.01, 1.10, 1.20, 1.30, 1.31 (reference: official 1.31).
- MoO2: 1.1, 1.2, 1.3, 1.31, 1.31 German (reference: 1.31).

The Insecticide patch (1.40n) and the community patches (1.50.00-1.60.00) are left out: code someone added there later says nothing about what SimTex's routine was. Releases are matched by name (the release name sync gave every MoM and MoO1 release the reference release's names; every MoO2 version has its own debug symbols). Compiler runtime and overlay-manager routines (`_dummy`, `_Ovr_Placeholder1`) are left out: they are Borland's, not SimTex's. The data, with callers, is `SimTex_Styles/doc/SimTex-Empty-Routines.tsv`.

Names in the MoM and MoO1 tables are the IDA database names, for finding the routine. They are not SimTex's names; MoO2's are.

## Master of Orion 2: SimTex's own names

| Routine | Name | Module | Shape |
|---|---|---|---|
| `MOO2.ORION2.011F10` | `Save_Moo_Custom_Player_Data` | `L:\MOX\FILEDEF.C` | empty |
| `MOO2.ORION2.01307E` | `Init_Officers` | `L:\MOX\INITGAME.C` | empty |
| `MOO2.ORION2.013FB7` | `Init_Advanced_Civilization_Fleet` | `L:\MOX\ERICNET.C` | empty |
| `MOO2.ORION2.026991` | `NPC_To_Human_Diplomacy` | `D:\MOX\NPCDIPLO.C` | code |
| `MOO2.ORION2.04215B` | `Draw_Qcombat` | `D:\MOX\OTHERS\COMBAT.C` | empty |
| `MOO2.ORION2.050B56` | `Save_Last_Diplomacy_Messages` | `D:\MOX\DIPLOMAC.C` | empty |
| `MOO2.ORION2.0586D3` | `Ken_Defaults` | `D:\MOX\OTHERS\KEN.C` | empty |
| `MOO2.ORION2.063860` | `List_Of_Other_Players_With_Same_Planet` | `D:\MOX\OTHERS\ADVCIV.C` | empty |
| `MOO2.ORION2.06478C` | `Modify_Antaran_Resource_Level` | `D:\MOX\OTHERS\ANTARANS.C` | empty |
| `MOO2.ORION2.0759D3` | `Defensive_Bonus` | `D:\MOX\OTHERS\FLT2.C` | constant |
| `MOO2.ORION2.077392` | `Write_Fltscrn_Big_Icon_Data` | `D:\MOX\OTHERS\FLT2.C` | empty |
| `MOO2.ORION2.079C1C` | `Planet_Data_Screen` | `D:\MOX\OTHERS\HAROLD.C` | empty |
| `MOO2.ORION2.07A801` | `Read_Windows_Cmdline_File` | `D:\MOX\OTHERS\HAROLD.C` | empty |
| `MOO2.ORION2.07BBB6` | `Generate_Home_Worlds_1` | `D:\MOX\OTHERS\HOMEGEN.C` | constant |
| `MOO2.ORION2.07E513` | `Fiz_Game_Popup_Autofuction` | `D:\MOX\OTHERS\LOADSAVE.C` | empty |
| `MOO2.ORION2.08BB50` | `Assert_Class_To_Group` | `D:\MOX\OTHERS\MAPGEN.C` | empty |
| `MOO2.ORION2.08BC02` | `Write_Map_Gen_Data` | `D:\MOX\OTHERS\MAPGEN.C` | empty |
| `MOO2.ORION2.08CF59` | `Nebula_Data_Test` | `D:\MOX\OTHERS\MAPGEN.C` | empty |
| `MOO2.ORION2.08E27F` | `Write_Other_Mapgen_Stuff` | `D:\MOX\OTHERS\MAPGEN.C` | empty |
| `MOO2.ORION2.0919A3` | `Remove_Box_Check` | `D:\MOX\OTHERS\MOVEBOX.C` | empty |
| `MOO2.ORION2.0923BE` | `Star_Name_Popup_Screen_Center_X` | `D:\MOX\OTHERS\NAMESTAR.C` | constant |
| `MOO2.ORION2.0923C4` | `Star_Name_Popup_Screen_Center_Y` | `D:\MOX\OTHERS\NAMESTAR.C` | constant |
| `MOO2.ORION2.0923CA` | `Star_Name_Popup_Map_Center_X` | `D:\MOX\OTHERS\NAMESTAR.C` | constant |
| `MOO2.ORION2.0923D0` | `Star_Name_Popup_Map_Center_Y` | `D:\MOX\OTHERS\NAMESTAR.C` | constant |
| `MOO2.ORION2.09F53F` | `Write_Score_To_File` | `D:\MOX\OTHERS\SCORE.C` | empty |
| `MOO2.ORION2.0AF9EB` | `Colbldg_Scrap_Ship` | `D:\MOX\OTHERS\COLBLDG.C` | empty |
| `MOO2.ORION2.0B6254` | `Load_Veggie_Anims` | `D:\MOX\OTHERS\COLDRAW.C` | empty |
| `MOO2.ORION2.0BB0C3` | `Init_Colonies` | `D:\MOX\OTHERS\COLONY.C` | empty |
| `MOO2.ORION2.0BB356` | `Load_People` | `D:\MOX\OTHERS\COLONY.C` | empty |
| `MOO2.ORION2.0BB917` | `Load_PC_Bar_Anim` | `D:\MOX\OTHERS\COLONY.C` | empty |
| `MOO2.ORION2.0BB9FD` | `Load_Local_Colony_Anims` | `D:\MOX\OTHERS\COLONY.C` | empty |
| `MOO2.ORION2.0BBB89` | `Load_Colony_Info_Anims` | `D:\MOX\OTHERS\COLONY.C` | empty |
| `MOO2.ORION2.0BEBDB` | `Draw_Planet_Info` | `D:\MOX\OTHERS\COLONY.C` | empty |
| `MOO2.ORION2.0C0589` | `Allocate_Mini_Planet_Cache` | `D:\MOX\OTHERS\COLONY.C` | empty |
| `MOO2.ORION2.0C49C8` | `Load_Col_Sys_Disp` | `D:\MOX\OTHERS\COLSYSDI.C` | empty |
| `MOO2.ORION2.0C5E9F` | `Eric_Defaults` | `D:\MOX\OTHERS\ERIC.C` | empty |
| `MOO2.ORION2.0CDBC3` | `Set_New_System_Discovery_Popup_Help_List` | `D:\MOX\OTHERS\ERICHELP.C` | empty |
| `MOO2.ORION2.0CF0A6` | `Load_Troop_Anims` | `D:\MOX\OTHERS\NEWPUP.C` | empty |
| `MOO2.ORION2.0E5407` | `Rebuild_WFI_List` | `D:\MOX\OTHERS\COLCALC.C` | empty |
| `MOO2.ORION2.0FE8BD` | `Assert_Settings` | `D:\MOX\OTHERS\RUSS.C` | empty |
| `MOO2.ORION2.0FE8D4` | `Null_Autofunction` | `D:\MOX\OTHERS\RUSS.C` | empty |
| `MOO2.ORION2.108028` | `Draw_History_Subscreen` | `D:\MOX\INFO.C` | empty |
| `MOO2.ORION2.108E62` | `Draw_Race_Stats_Subscreen` | `D:\MOX\INFO.C` | empty |
| `MOO2.ORION2.108F97` | `Draw_Dummy_Turn_Summary_Subscreen` | `D:\MOX\INFO.C` | empty |
| `MOO2.ORION2.10DB16` | `Draw_Science_Room` | `D:\MOX\SCIENCE.C` | empty |
| `MOO2.ORION2.15C7E0` | `DEFSMACKTIMERDONE` | `D:\DEVEL\PROJECTS\SMACK\sndnone.c` | empty |
| `MOO2.ORION2.168692` | `nullsub_21` | `-` | empty |

By kind:

- **Per-programmer defaults:** `Ken_Defaults` (KEN.C), `Eric_Defaults` (ERIC.C).
- **Data writers emptied for release:** `Write_Map_Gen_Data`, `Write_Other_Mapgen_Stuff`, `Write_Score_To_File`, `Write_Fltscrn_Big_Icon_Data`.
- **Loaders and setup for cut or moved features:** `Load_Veggie_Anims`, `Load_People`, `Load_Troop_Anims`, `Init_Officers`, `Init_Colonies`.
- **Null callbacks:** `Null_Autofunction`, `Fiz_Game_Popup_Autofuction` (SimTex's spelling), `Draw_Dummy_Turn_Summary_Subscreen`.
- **Constants where a computation was:** `Defensive_Bonus`, `Generate_Home_Worlds_1`, the four `Star_Name_Popup_*_Center_*`.

## Master of Magic

| Routine | IDA name | Shape (reference release) | Note |
|---|---|---|---|
| `MOM.WIZARDS.0147F5` | `s01p11_empty_function` | empty | empty in every SimTex release; called by Draw_Expanding_Box_Picture |
| `MOM.WIZARDS.0147FA` | `s01p12_empty_function` | empty | empty in every SimTex release; called by Draw_Expanding_Box_Picture |
| `MOM.WIZARDS.014841` | `s01p16_empty_function` | empty | not matched (the release name sync placed no routine of that name) in 100-110; empty in 120-131; called by Load_Screen, Resolve_Wizard_Conquest, Spell_Of_Mastery, Spell_Of_Mastery_Lose, _main |
| `MOM.WIZARDS.046426` | `o52p4_empty_function` | empty | empty in every SimTex release; called by Load_WZD_Resources; its overlay stub is never called (NX_j_) |
| `MOM.WIZARDS.046AAF` | `fxn_o52p07` | empty | empty in every SimTex release; called by Load_WZD_Resources |
| `MOM.WIZARDS.046AB4` | `fxn_o52p08` | empty | empty in every SimTex release; called by Load_WZD_Resources |
| `MOM.WIZARDS.046AB9` | `fxn_o52p09` | empty | empty in every SimTex release; no reference in code (perhaps a callback stored in data) |
| `MOM.WIZARDS.046ABE` | `fxn_o52p10` | empty | empty in every SimTex release; called by Load_WZD_Resources |
| `MOM.WIZARDS.046AC3` | `fxn_o52p11` | empty | empty in every SimTex release; called by Load_WZD_Resources |
| `MOM.WIZARDS.046AC8` | `fxn_o52p12` | empty | empty in every SimTex release; called by Load_WZD_Resources |
| `MOM.WIZARDS.046AF5` | `o52p14_empty_function` | empty | empty in every SimTex release; called by Load_WZD_Resources |
| `MOM.WIZARDS.046AFA` | `Load_TERRSTAT` | empty | the TERRSTAT loader; empty in every SimTex release; called by Load_WZD_Resources |
| `MOM.WIZARDS.046B59` | `fxn_o52p18` | empty | empty in every SimTex release; called by Load_WZD_Resources; its overlay stub is never called (NX_j_) |
| `MOM.WIZARDS.047006` | `fxn_o52p24` | empty | empty in every SimTex release; no reference in code (perhaps a callback stored in data) |
| `MOM.WIZARDS.04762B` | `o52p26_empty_function` | empty | empty in every SimTex release; called by Cache_Graphics_Diplomacy; its overlay stub is never called (NX_j_) |
| `MOM.WIZARDS.047BB0` | `fxn_o53p01` | empty | empty in every SimTex release; no reference in code (perhaps a callback stored in data) |
| `MOM.WIZARDS.047BB5` | `fxn_o53p02` | empty | empty in every SimTex release; no reference in code (perhaps a callback stored in data) |
| `MOM.WIZARDS.05189E` | `o58p03_empty_function` | empty | empty in every SimTex release; called by Move_Stack |
| `MOM.WIZARDS.0518A3` | `Clear_Move_Stack_Hook_Called` | dead-store | clears the word that gates the call to the empty o058p03; the word has no other reader and the routine has only a jump-stub caller, so there is no job to name it by |
| `MOM.WIZARDS.0520D8` | `o59p10_empty_function` | empty | empty in every SimTex release; called by Move_Stack, Next_Turn_Proc |
| `MOM.WIZARDS.0520DD` | `o59p11_empty_function` | empty | empty in every SimTex release; no reference in code (perhaps a callback stored in data) |
| `MOM.WIZARDS.05245A` | `o59p17_empty_function` | empty | empty in every SimTex release; no reference in code (perhaps a callback stored in data) |
| `MOM.WIZARDS.052B04` | `o060p03_empty_function` | empty | empty in every SimTex release; its overlay stub is never called (NX_j_) |
| `MOM.WIZARDS.054E20` | `o62p01_empty_function` | constant | returns a constant in every SimTex release; called by ArmyList_Screen, Determine_Offer, GAME_NextHumanStack, Init_Overland, Main_Screen, Move_Stack, Next_Turn_Proc, Select_Stack_At_Summon, Select_Stack_At_Unit, Stack_Move_To, Unit_Statistics_Popup, WIZ_NextIdleStack |
| `MOM.WIZARDS.0553B2` | `o62p07_Empty_pFxn` | dead-test | tests troop_count >= 1, then returns 0 on both paths (a dead test); has code in every SimTex release; called by Select_Unit_Stack |
| `MOM.WIZARDS.059DF7` | `UU_IDK_Set_Var2_To_Arg0` | dead-store | copies its argument into a local nobody reads; no caller but a jump stub; nothing to name it by |
| `MOM.WIZARDS.05DF6F` | `Unit_Has_WindWalkingItem` | constant | a named predicate that always gives the same answer; its seven callers ask about a unit's wind-walking item; returns a constant in every SimTex release; called by Army_Boatriders, Check_Wont_Drown, IDK_Drown_Units, Move_Units_Draw, UNIT_GetDependants__WIP, UV_Remove_Unit_Enchantment, Update_Scouted_And_Contacted |
| `MOM.WIZARDS.07038D` | `@filebuf@terminate$qv_21` | empty | empty, no caller; SimTex code in overlay ovr084 despite the IDB's Borland name @filebuf@terminate$qv_21; empty from 1.20 on, not matched in 1.00-1.11 |
| `MOM.WIZARDS.074E2F` | `s88p04_empty_function` | constant | returns a constant in every SimTex release; called by NPC_Diplo_s74420; its overlay stub is never called (NX_j_) |
| `MOM.WIZARDS.087A90` | `o108p1_empty_function` | empty | empty in every SimTex release; its overlay stub is never called (NX_j_) |
| `MOM.WIZARDS.087A95` | `o108p2_empty_function` | empty | empty in every SimTex release; called by Init_Overland |
| `MOM.WIZARDS.087A9A` | `o108p3_empty_function` | empty | empty in every SimTex release; called by Main_Screen |
| `MOM.WIZARDS.0C7752` | `o142p03_empty_function` | empty | empty in every SimTex release; called by NOOP_Current_Player_All_City_Areas |
| `MOM.WIZARDS.0C9388` | `Record_Unknown_40H_Squares` | flag-40h | records up to 5 map squares with flag 40h set, and nothing reads the list; the flag's meaning is unknown, so there is no word to name it by |
| `MOM.WIZARDS.0D50F0` | `s146p1_empty_function` | empty | empty in every SimTex release; its overlay stub is never called (NX_j_) |
| `MOM.WIZARDS.0D50F5` | `s146p2_empty_function` | empty | empty in every SimTex release; its overlay stub is never called (NX_j_) |
| `MOM.WIZARDS.0D50FA` | `s146p3_empty_function` | empty | empty in every SimTex release; its overlay stub is never called (NX_j_) |
| `MOM.WIZARDS.0D50FF` | `s146p4_empty_function` | empty | empty in every SimTex release; called by Main_Screen |
| `MOM.WIZARDS.0D5104` | `s146p5_empty_function` | empty | empty in every SimTex release; called by City_Screen |
| `MOM.WIZARDS.0D5109` | `s146p6_empty_function` | empty | empty in every SimTex release; its overlay stub is never called (NX_j_) |
| `MOM.WIZARDS.0D5920` | `o148p01_empty_function` | constant | returns a constant in every SimTex release; no reference in code (perhaps a callback stored in data) |
| `MOM.WIZARDS.0DF580` | `o153p22_empty_function` | empty | not matched (the release name sync placed no routine of that name) in 100-101; empty in 110-131; its overlay stub is never called (NX_j_) |
| `MOM.WIZARDS.0DF80C` | `o153p24_empty_function` | empty | empty in every SimTex release; no reference in code (perhaps a callback stored in data) |
| `MOM.WIZARDS.0F291B` | `Draw_Help_Entry_Draw` | empty | empty in every SimTex release; no reference in code (perhaps a callback stored in data) |
| `MOM.WIZARDS.0F44A7` | `UU_Square_Has_MSF_UNKNOWN_40H` | flag-40h | no caller but a jump stub; tests map-square flag 40h, whose only other reader is 0C9388 (whose list nothing reads); nothing to name the flag by |
| `MOM.MAGIC.01363A` | `Play_Standard_Click_MGC` | empty | MAGIC's Play_Standard_Click: empty in MAGIC (no click sound there); not matched (the release name sync placed no routine of that name) in demo; empty in 100-131; called by Load_Screen, Warning_Message |
| `MOM.MAGIC.013E94` | `Load_TERRSTAT` | code | the TERRSTAT loader; empty in demo; has code in 100-131; called by _main |
| `MOM.MAGIC.043568` | `CRP_Empty_Dialog_Fn2` | empty | not matched (the release name sync placed no routine of that name) in demo; empty in 100-131; no reference in code (perhaps a callback stored in data) |
| `MOM.MAGIC.04356D` | `CRP_Empty_Dialog_Fn1` | empty | not matched (the release name sync placed no routine of that name) in demo; empty in 100-131; no reference in code (perhaps a callback stored in data) |
| `MOM.MAGIC.043572` | `Do_Toggle_Pages` | code | has code in demo; empty in 100-110; has code in 120-131; called by Hall_Of_Fame_Screen, UU_GUI_Confirm_Dialog, UU_GUI_ListSelect_Dlg |
| `MOM.MAGIC.04D535` | `o51p54_empty_function` | empty | not matched (the release name sync placed no routine of that name) in demo; empty in 100-131; its overlay stub is never called (NX_j_) |
| `MOM.MAGIC.05621B` | `Draw_Help_Dummy_AF` | empty | not matched (the release name sync placed no routine of that name) in demo; empty in 100-131; no reference in code (perhaps a callback stored in data) |

## Master of Orion 1

| Routine | IDA name | Shape (reference release) | Note |
|---|---|---|---|
| `MOO1.ORION.02EBF5` | `nullsub_3` | empty | empty in every SimTex release; no reference in code (perhaps a callback stored in data) |
| `MOO1.STARMAP.013208` | `nullsub_2` | empty | empty in every SimTex release; no reference in code (perhaps a callback stored in data) |
| `MOO1.STARMAP.021550` | `Event_Star_Blocked` | constant | returns a constant in every SimTex release; no reference in code (perhaps a callback stored in data) |
| `MOO1.STARMAP.04175B` | `nullsub_3` | empty | empty in every SimTex release; no reference in code (perhaps a callback stored in data) |
| `MOO1.STARMAP.085CD5` | `Empty_Fn_8465` | empty | empty in every SimTex release; no reference in code (perhaps a callback stored in data); the 12th and last routine of overlay 076 (MAINSCR2) (after the scroll hot-key routines); MoM has no routine at that place: its main-screen overlays (ovr057-ovr058) hold no descendant of any MAINSCR2 routine, and MoM's empties there (o58p03) are called, this one is not |

## Changes between SimTex's releases

- `MOM.MAGIC.013E94` `Load_TERRSTAT`: the TERRSTAT loader; empty in demo; has code in 100-131; called by _main
- `MOM.MAGIC.043572` `Do_Toggle_Pages`: has code in demo; empty in 100-110; has code in 120-131; called by Hall_Of_Fame_Screen, UU_GUI_Confirm_Dialog, UU_GUI_ListSelect_Dlg
- `MOO2.ORION2.026991` `NPC_To_Human_Diplomacy_`: the 1.31 "code" is IDA's function boundary (IDA has no function at the symbol; Piethawn review: IDA boundary), not a body; empty in 110-130; has code in 131; empty in 131D; SimTex's own name for an empty routine (debug symbol)

## Per-game notes

Each game project keeps the longer story of its own routines (what the callers did with them, what the routine was in other releases, bugs that follow from them):

- Master of Magic: `ReMoM/doc/MoM-Empty-Routines.md`
- Master of Orion 1: `moo1_130/docs/EMPTY_ROUTINES.txt`
- Master of Orion 2: `moo2_131/moo2-source/docs/EMPTY_ROUTINES.txt`
