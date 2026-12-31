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

## ReMoM's strings today (a7d4c319)

| File | Arrays |
|---|---|
| `src/WIZARDS_Strings.c` | 1,320 |
| `src/MAGIC_Strings.c` | 84 |
| `src/MOX_Strings.c` | 291 |
| all | 1,695 |

By prefix: 703 `cnst_`, 328 `str_`, 121 `unit_type_name_NNN` (already the form), 190 `_lbx_file` names (already the
form, some with a module suffix), and 406 that carry a module suffix (`__ovrNNN`, `__segNNN`, `__MGC_`).

## Next

1. **The per-item names, by SimTex_Styles**, one row per data item, family by family: hotkeys and LBX file names
   first (the most mechanical), then pieces (`_str`), then messages and formats, then the other globals in
   `MOX_Data.h` / `MOM_Data.h`. Each family's list is handed to the ReMoM sessions as it is finished.
2. **ReMoM's AGENTS.md string rule is rewritten to this rule**, and the arrays are renamed, by the ReMoM sessions.
