# ReMoM data names: the SimTex-style forms for ReMoM's globals

2026-12-31. Written by SimTex_Styles; the forms and the hybrid string rule approved by Jim the same day. Counted
against ReMoM at a7d4c319.

This is the data-names rule that ReMoM's `doc/@Devel/Frozen-Code-Layout.md` lists under *Pending from SimTex_Styles*. It
gives the form of a name for each family of globals. The names of the items themselves follow from it, family by
family (see *Next*).

## The evidence

MoO2's ORION2.EXE debug information names 2,959 data symbols (2,871 distinct names), each with its module
(`in/moo2/ORION2.debug-names.tsv`, rows of kind `data`). These are SimTex's own names: of all the names in the ledger, only MoO2's
debug symbols are SimTex's. They show one style:

- lower_snake_case, the thing first and its role last: `command_summary_msg`, `next_star_hot_key`, `pod1l_sfx`;
- no type or kind prefix: none of the 2,871 starts with `str_`, `cnst_`, `txt_`, `TBL_` or `COL_`;
- upper case only for a few constant-like names: the cheat flags (`OMNISCIENCE_CHEAT`) and the LBX file names that one
  module shares with the rest (`COLONY_LBX`).

The debug information holds no enum constants and no `#define`s, so SimTex's form for those is unknown.

MoM's own string names are not known either: Borland kept each literal unnamed in its module's `_DATA`. ReMoM names
them because it turns every literal into a `char` array (AGENTS.md). The names below give those arrays the form
SimTex gave its named strings in MoO2.

## The forms

| Family | Form | MoO2 (distinct names) | ReMoM today -> SimTex form |
|---|---|---|---|
| a message: a sentence, a label, a button's text | `<what>_msg` | `_msg` 77 (`used_msg`, `command_summary_msg`), `_message` 20 | `cnst_Disband_Msg1` -> `disband_1_msg` |
| a format string (holds `%`) | `<what>_fmt` | `_fmt` 84 (`spy_bonus_fmt`, `msg_april1_fmt`) | a `"%d"`-style `cnst_`/`str_` -> `<what>_fmt` |
| a piece: punctuation, a word joined into other text | `<text>_str` | `_str` 6 (`plural_s_str`, `plural_es_str`, `no_contact_str`) | `cnst_Space` -> `space_str`, `str_rparen__ovr054` -> `rparen_str__ovr054` |
| the empty string `""` | `empty_str` | (none named) | `str_empty` -> `empty_str` |
| a hotkey | `<action>_hot_key` | `_hot_key` 8 (`next_star_hot_key`, `exit_game_hot_key`, MAINSCR.C) | `cnst_HOTKEY_Esc5` -> `<action>_hot_key` |
| an LBX file name one module uses | `<file>_lbx_file` | `game_lbx_file` (a static copy in each of 6 modules); `_lbx_name` 6 (`fleet_lbx_name`) | `cityscap_lbx_file`: already the form (190) |
| an LBX file name in a table that other modules share | `<FILE>_LBX` | `_LBX` 27 (`COLONY_LBX`, `FONTS_LBX`, all in COLONY.C) | `rsc0C_MAPBACK_LBX` -> `MAPBACK_LBX` |
| a table of names | `<what>_names` | `_names` 9 (`race_names`, `officer_level_names`) | the table: `<what>_names` |
| one entry of a name table, as its own array | `<what>_name_NNN` | (entries unnamed) | `unit_type_name_006`: already the form |
| a loaded sound effect | `<what>_sfx` | `pod1l_sfx`, `pod2d_sfx` | `snd_left_button_click` -> `left_button_click_sfx` |
| a playing sound's handle | `<what>_sfx_handle` | `g_shield_sfx_handle`, `g_engine_sfx_handle` | the same form |
| a music track number or handle | `<context>_music`, `<context>_music_handle` | `diplomacy_good_music`, `diplomacy_current_music`, `global_music_handle` | `music_entry_number` -> `<context>_music` |
| a sound setting | `<what>_level_field`, `saved_<what>_l` | `music_level_field`, `sfx_level_field`, `saved_music_l` | the same forms |
| a loaded picture | `<what>_seg` | `_seg` 267 (`ship_icon_seg`, `sun_seg`) | already the form |
| colors | `<what>_colors`, `<what>_color` | `_colors` 70 (`confirm_text_colors`) | `COL_…` -> `<what>_colors` |
| help | `<screen>_help_list`, `<what>_help_entry` | `_help_list` 73, `_help_entry` 9 | `TBL_…` help -> these forms |
| animations | `<what>_anims` | `_anims` 20 (`planet_anims`) | the same form |

`<what>` and `<action>` are lower case, words joined with `_`, taken from what the code does with the item: the
message it shows, the field a hotkey is bound to, the screen a help list belongs to.

## Strings: the hybrid rule

This replaces AGENTS.md's rule that a string's name is `str_` and its text.

1. **A string with a job is named for the job.** A message, a format, a hotkey, an LBX file name or a name-table entry
   takes its family's form above: `disband_1_msg`, `spy_bonus_fmt`, `cancel_hot_key`, `cityscap_lbx_file`.
2. **A piece without a job of its own is named for its text, with `_str`.** Punctuation, a single word joined into
   other text, a file extension, a mode string: `space_str`, `comma_str`, `rparen_str`, `gam_str` (`".GAM"`),
   `wb_str` (`"wb"`). The text is spelled as AGENTS.md has it: each `.` or space written `_`, a leading `.` dropped.
   This is MoO2's own form for its fixed pieces: `plural_s_str` (`"s"`), `plural_es_str` (`"es"`).
3. **When both fit, the job wins.** `"Gold"` on a button is `gold_msg`; `"GP"` appended after a number is `gp_str`.
4. **The suffixes that make a name unique stay ReMoM's, after the name.** SimTex gave each module its own `static` copy
   under one name (`game_lbx_file` ×6). ReMoM keeps its strings in three shared strings files, where copies would
   clash, so AGENTS.md's rules for copies stand, moved to the end of the SimTex-style name:
   - a second copy of the same text in one module adds `_2` (`space_str_2`);
   - a WIZARDS.EXE array adds its module (`__ovr050`, `__seg038`) when another WIZARDS.EXE module has the same name;
   - a MAGIC.EXE array always adds `__MGC_` and its module (`__MGC_ovr050`).

   These suffixes are ReMoM's, not SimTex's. A note in the strings files should say so.

The rest of AGENTS.md's string rule stands as written: the strings are `char` arrays, one per address, each under its
address comment, never literals at the call site.

## Enum constants

The music and sound-effect indices (`enum MUSIC_Tracks`, `enum SOUND_FX` in `MOM_Defs.h`) keep ReMoM's `MUSIC_` and
`SFX_` prefixes, since no SimTex form is known. Their words are separated by `_` with each word capitalized, the form
the `MUSIC_` names already have: `SFX_WallofFire` -> `SFX_Wall_Of_Fire`, `SFX_CalltheVoid` -> `SFX_Call_The_Void`,
`MUSIC_Good_Arcane` stays.

## What goes

- The prefixes `cnst_` and `str_`. `cnst_` is drake178's IDA label for a literal, and `str_` is ReMoM's. Neither is
  SimTex's.
- `TBL_`, `COL_`, `rscNN_` and the other kind prefixes, for the forms above.
- drake178's markers (`UU_`, `RP_`, `CRP_`) in a data name. What they record goes in a comment.

## ReMoM's strings today (13a710d6)

| File | Arrays |
|---|---|
| `src/WIZARDS_Strings.c` | 1,385 |
| `src/MAGIC_Strings.c` | 100 |
| `src/MOX_Strings.c` | 317 |
| all | 1,802 |

By prefix: 750 `cnst_`, 381 `str_`, 121 `unit_type_name_NNN` (already the form), 550 others; 191 `_lbx_file` names
(already the form, some with a module suffix), and 475 that carry a module suffix (`__ovrNNN`, `__segNNN`, `__MGC_`).
The count first written here (1,695 at a7d4c319) missed every definition that starts with a `/* CLAUDE */` marker.

## The lists

One row per array, with its ReMoM file, address, OG file, module, current name, text, SimTex-style name and reason.
Counted against ReMoM 13a710d6.

| Family | List | Named | Set aside |
|---|---|---|---|
| hotkeys | [ReMoM-Data-Names-2026-12-31-hotkeys.tsv](../review/ReMoM-Data-Names-2026-12-31-hotkeys.tsv) | 148 | 0 |
| LBX file names | [ReMoM-Data-Names-2026-12-31-lbx-files.tsv](../review/ReMoM-Data-Names-2026-12-31-lbx-files.tsv) | 219 | 17 |

How the forms were applied:

- **Which arrays are hotkeys.** Every array passed as the hotkey of a field call (`Add_Hot_Key`, `Add_Multi_Hot_Key_Field`,
  `Add_Hidden_Field`, `Add_Button_Field` and the other `Add_*_Field` calls with a hotkey argument), with a key in it.
  The empty string passed as "no hotkey" (`armylist_hotkey_NUL`, `str_empty_string__ovrNNN`) is `empty_str`, in the
  pieces list. `str_hotkey_Y__ovr055` is set aside for the pieces list too: its only use is a debug print.
- **The action** comes from the field the key is bound to: `city_screen_buy_button` gives `buy_hot_key`,
  `hotkey_next` gives `next_hot_key`, the Magic screen's staff scroll fields give `mana_hot_key`, `research_hot_key`,
  `skill_hot_key`.
- **The key, where no action is named.** Where the field names only the key (`hotkey_X`, `hotkey_idx_F1`), or one
  array serves fields with different actions (`cnst_HOTKEY_D_4`: Dismiss and the down arrow), the name is the key:
  `x_hot_key`, `f1_hot_key`, `d_hot_key`. ESC is always `esc_hot_key`: on every screen it leaves, whatever the field
  is called (quit, cancel, close).
- **A typed sequence** (`Add_Multi_Hot_Key_Field`: `"RVL"`, `"PWR"`, `"DESTIN"`) is named for its text, as MoO2's
  MAINSCR.C names its own (`jim_hot_key`, `ken_hot_key`, `harold_1_hot_key`).
- **An array that is both a button's key and a debug Alt key** (MAINSCR.C `N`, `P`, `A`) is named for the button.
- **An LBX file name** is `<file>_lbx_file`, with `<file>` the file's stem from the text, lower case: the stem is
  the file's, whatever the old name said (`newfound_lbx_file__ovr134` holds `"NEWSOUND"`, so `newsound_lbx_file`).
- **LOADER.C's reserved-EMM list** (the 15 names passed to `Load_LBX_Into_Reserved_EMM`, `"MAIN.LBX"` ...
  `"CITYWALL.LBX"`) is `<FILE>_LBX`, MoO2's form for a run of file names in one module (COLONY.C). It also keeps those
  apart from LOADER.C's `<file>_lbx_file` names for the same files.
- **Copies.** Where one module holds the same file name twice, in any case or with or without `.LBX` (`"Scroll"` and
  `"scroll"`, `"message"` and `"message.lbx"`), the later address adds `_2`, then `_3`, the way rule 4 numbers a
  second copy. Both CMBTEND.C hotkeys `"r"` and `"R"` feed one test: `r_hot_key`, `r_hot_key_2`.
- **The module suffix** is the overlay or segment the array sits in: the one in its old name where ReMoM recorded
  one (`__ovr084` under the LAIR.C heading), else its heading's. MAGIC.EXE arrays take `__MGC_` and the MAGIC.EXE
  module from the heading (`str_hotkey_ESC__ovr106` is in MAGIC.EXE's SCORE.C, ovr061: `esc_hot_key__MGC_ovr061`).
- **Set aside from the LBX list (17).** Words that are also LBX stems but are printed text (`"Magic"`, `"Desert"`,
  `"Spells"`, `"Hire"` ...), the LBX loader's error messages, which go to the messages list, and `MOM_FONT_FILE`, which
  is ReMoM's glue in `src/ReMoM.c` and `src/DeMoM.c`, not the asm's.

For the ReMoM sessions:

- **One rename collides on the way.** `HELP_lbx_file__ovr159` becomes `help_lbx_file__ovr159`, the current name of
  `"help"`, which becomes `help_lbx_file_2__ovr159`. Rename `"help"` first.
- **Some arrays are used outside their own module** in ReMoM's code (`backgrnd_lbx_file` in HIRE.c, SPECFX.C's
  `specfx_lbx_file__ovr137` in CASTPOP.c, SPLMASTR.C's `spellscr_lbx_file__ovr138` in EMMLOAD.c). In the original each
  module has its own copy. The new names keep those uses as they are; which copy each use should take is the ReMoM
  sessions' call.
- The arrays in `MoM/src/MAINSCR.c` (`cnst_HOTKEY_Home` ... `cnst_HOTKEY_F9`, `{ ST_KEY_..., 0 }`) are hotkeys too
  and are in the list.

## Next

1. **The per-item names, by SimTex_Styles**, one row per data item, family by family: pieces (`_str`) next, then
   messages and formats, then the other globals in `MOX_Data.h` / `MOM_Data.h`. Each family's list is handed to the
   ReMoM sessions as it is finished.
2. **ReMoM's AGENTS.md string rule is rewritten to this rule**, and the arrays are renamed, by the ReMoM sessions.
