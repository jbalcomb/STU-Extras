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
| a message: a sentence, a label, a button's text | `<what>_msg` | `_msg` 77 (`used_msg`, `command_summary_msg`), `_message` 20 | `cnst_Disband_Msg1` -> `disband_unit_msg` |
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
   takes its family's form above: `disband_unit_msg`, `spy_bonus_fmt`, `cancel_hot_key`, `cityscap_lbx_file`.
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
| pieces | [ReMoM-Data-Names-2026-12-31-pieces.tsv](../review/ReMoM-Data-Names-2026-12-31-pieces.tsv) | 334 | 4 |
| messages | [ReMoM-Data-Names-2026-12-31-messages.tsv](../review/ReMoM-Data-Names-2026-12-31-messages.tsv) | 708 | 2 |
| messages, addendum (against ReMoM e769d2b4) | [ReMoM-Data-Names-2026-12-31-messages-addendum.tsv](../review/ReMoM-Data-Names-2026-12-31-messages-addendum.tsv) | 15, and `spells_msg` -> `spells_msg__ovr085` | 0 |
| name-table entries | [ReMoM-Data-Names-2026-12-31-name-tables.tsv](../review/ReMoM-Data-Names-2026-12-31-name-tables.tsv) | 264 (133 more already the form) | 0 |
| the other globals (`MOX_Data.h`, `MOM_Data.h`) | [ReMoM-Data-Names-2026-12-31-globals.tsv](../review/ReMoM-Data-Names-2026-12-31-globals.tsv) | 437 (603 more already the form) | 16 kept (the game-data group) |
| the globals in no header (against ReMoM fa3ad06c) | [ReMoM-Data-Names-2026-12-31-noheader-globals.tsv](../review/ReMoM-Data-Names-2026-12-31-noheader-globals.tsv) | 336 | 1 kept (`_ITEM_POWERS`), 50 to delete (local initializers) |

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

The pieces list (`<text>_str`, `empty_str`):

- **Which arrays are pieces.** Strings with no job of their own: the empty string (51); punctuation and numbers;
  fopen modes (`rb_str`, `wb_str`); file names and parts of file names that are not LBX files (`magic_set_str`,
  `config_mom_str`, `save_str` + `gam_str`, `figure_str` + `s_str`, `scrdmp_str` + `fli_str`); EMM handle names
  (`vgafileh_str`, `figurex_str`); and words or fragments joined into other text with `strcpy`/`strcat` (`" of "`,
  `" gold"`, `"The "`, `"Hall"` + `"Of"` + `"Fame"`).
- **Not pieces, left for the later lists.** A whole word or label printed or stored on its own is a message
  (`"Relations:"`, the advisor names, the months); a word that is an entry of a table of names is a name-table entry
  (the realm names, the race and retort names, the event minerals `" coal"` ... `" crysx"`, the item and attribute
  names).
- **The spelling.** As AGENTS.md: the text in lower case, each `.` or space written `_`, a leading `.` dropped,
  leading and trailing spaces dropped. Punctuation, which an identifier cannot hold, is spelled by its name:
  `space`, `comma`, `period`, `colon`, `question`, `lparen`/`rparen`, `lbracket`/`rbracket`, `rbrace`, `plus`, `minus`,
  `star`, `underscore` (`", "` is `comma_space_str`, `" ("` is `space_lparen_str`, `" (Plague)"` is
  `lparen_plague_rparen_str`). Numbers are spelled as words (`"10"` is `ten_str`, `"1.5"` is `one_point_five_str`,
  `"2)"` is `two_rparen_str`). The text-colour and tab codes are named for what they do: `"\x01."` is
  `highlight_off_period_str`, `" \x02"` is `space_highlight_on_str`, `"\x1D\x3B"` is `tab_59_str`.
- **Where a job shows, it goes in the name, as MoO2's `plural_s_str`:** `"s"` after a count is `plural_s_str`, and
  `"'s "` / `"' "` after a name are `possessive_s_str` / `possessive_str`.
- **Copies** follow rule 4 and the LBX list: the same text in one module, in either case or with different spacing,
  takes `_2` by address (LAIR.C `" gold"` twice: `gold_str__ovr083`, `gold_str_2__ovr083`).
- **Set aside (4).** `secondary_drive_path` and `remom_load_file` are buffers, not strings; `CONFIG_FILE` and
  `str_SAVETEST_GAM__LOADSAVE` are ReMoM's glue, not the asm's.
- In the list's text column, `·` marks a leading or trailing space, and `SPACE` a string that is only spaces.

The messages list (`<what>_msg`):

- **Which arrays are messages.** Every string left after the hotkeys, LBX file names, pieces and name-table entries:
  sentences, labels, button texts, titles, the parts of a message built with `strcpy`/`strcat`, the spell names passed
  to `Spell_Casting_Screen` and `Fizzle_Spell_Popup`, the advisor names and the months.
- **No formats.** None of ReMoM's arrays holds a printf conversion: MoM builds its numbers into text with `itoa` and
  `strcat`. The ten arrays with a `%` hold a percent sign (`"+20% gold"`), so there is no `_fmt` list.
- **`<what>` is the text, as MoO2 names its messages** (`total_command_points_used_msg`, `you_have_following_treaties_msg`,
  `really_risk_war_msg`, the COLCALC.C parts `from_imperium_msg`, `taxed_msg`): the words in lower case, joined by `_`;
  `the`, `a` and `an` dropped when the text has more than three words, kept in a short title (`call_the_void_msg`);
  a leading "Do you wish to" or "Do you want to" dropped (`"Do you wish to disband the unit of"` is `disband_unit_msg`);
  at most six words. A longer sentence is condensed to its point (`"You can only sell back one building each turn."` is
  `one_sell_back_each_turn_msg`); the reason column says *condensed from the text*.
- **Spelling.** `+` is `plus`, `%` is `percent`, `-3` is `minus_3`, a leading number is a word (`"2 food"` is
  `two_food_msg`); the game's misspellings are corrected in the name (`"Ressurect"`, `"succesfully"`, `"completly"`,
  `"Dispells"`); a part that is only a highlight end and a word takes the punctuation (`"\x01 spell?"` is
  `spell_question_msg`).
- **Units after a number are pieces**, as rule 3 says: `"GP"`, `"MP"`, `"PP"`, `"mp"`, `"ammo"` printed after a value
  are `gp_str`, `mp_str`, `pp_str`, `mp_str`, `ammo_str`. So are `"%"`, `"%)"`, `" x"` and the twenty `"\r\n"` printed
  before the exit message (`newlines_str`), and `"YO MOMA"`, an EMM handle name (`yo_moma_str`). These are in the
  messages list, not the pieces list, because they were found here.
- **The module suffix counts across the lists.** ITEMMAKE.C's `" x"` and UNITSPEC.C's (pieces list) are `x_str__ovr115`
  and `x_str__ovr078`; the pieces list now says so.
- **The addendum** names the 15 words the LBX list set aside for the messages list, which the first messages list
  missed (`"Magic"`, `"Desert"`, `"Spells"`, `"Hire"`, the LBX loader's error parts ...). Two more `"Spells"` put `spells_msg`
  in three WIZARDS modules, so the applied `spells_msg` (DIPLOMAC.C) becomes `spells_msg__ovr085`.
- **Set aside (2).** `default_string` (`"NOT IN USE"`, a `char[12]` global in `MOX_Data.h`) goes with the other globals;
  `driver_alias_points_path` is ReMoM's automation driver, not the asm's.

The name-table entries list (`<what>_name_NNN`):

- **Which arrays are name-table entries.** The entries of the tables of names in ReMoM's code: `_race_type_names`,
  `_unit_type_names`, `_wizard_abilities_names`, `_city_enchantment_names`, `_magic_building_names`, `_city_size_names`,
  the UNITFIG.C / UNITSPEC.C unit tables (`unit_enchantment_names`, `unit_ability_names`, `unit_attribute_1_names`,
  `unit_attribute_2_names`, `unit_attack_flag_names`, `unit_sr_attack_names`, `unit_mutation_names`,
  `battle_unit_combat_effect_names`, `USW_UnitLevels`, `USW_HeroLevels`), the item tables (`ITEM_ViewTexts`'s name
  column, `USW_Item_UEs`, and ITEMMAKE.C's `Base_Item_Names`, `Misc_Item_Names`, `Attrib_Suffixes`), LAIR.C's
  `TBL_EZ_Names`, EVENTS.C's `TBL_EVNT_OreNames`, MIRROR.C's `diplo_state` and `_treaty_type_names`, and WIZARDS.C's
  `_personality_type_names` and `_objective_type_names`. `ITEM_ViewTexts`'s text column (`", as bless spell"`) is in the
  messages list.
- **`<what>` is the table's thing in the singular, `NNN` the entry's index**, the form `unit_type_name_006` and
  `race_type_name_001` already have: `city_enchantment_name_000` (`"Wall of Fire"`), `unit_level_name_004`
  (`"Ultra Elite"`). The table names that are ReMoM's or drake178's give the thing by what the table holds:
  `diplo_state` is `relation_name_NNN`, `TBL_EZ_Names` `lair_name_NNN`, `TBL_EVNT_OreNames` `mineral_name_NNN`,
  `ITEM_ViewTexts` `item_power_name_NNN`, `USW_Item_UEs` `item_enchantment_name_NNN`, `Attrib_Suffixes`
  `attribute_suffix_name_NNN`, `USW_UnitLevels`/`USW_HeroLevels` `unit_level_name_NNN`/`hero_level_name_NNN`.
- **One string in several tables** (the asm shares it: `"Bless"` is in `unit_enchantment_names`, `ITEM_ViewTexts` and
  `USW_Item_UEs`) takes the first of its tables in the order above; the reason lists the others. An entry that already
  has its form for one of its tables keeps it (`unit_type_name_001`, `"Barbarian"`, is also `_race_type_names[0]`).
  The realm names are entries 15 to 20 of `_race_type_names` (`race_type_name_015`, `"Arcane"`), which is where
  ReMoM's commented names already put them.
- **MAGIC.EXE's copy of the retort names** (`cnst_Alchemy__NEWGAME` ..., the table at MGC dseg:1F96 that NEWGAME.c
  keeps commented out) is `wizard_ability_name_NNN__MGC_seg001`: the module is ReMoM's MAGIC.C heading the strings sit
  under, though the old names say NEWGAME.
- 133 entries already have the form (121 `unit_type_name_NNN`, 12 `race_type_name_NNN`) and are not in the list.

The other globals list (every `extern` in `MOX_Data.h` and `MOM_Data.h` that is not a string; columns header,
address, current name, declaration, name, reason):

- **603 already have the form** (lower_snake_case, no prefix, no marker) and are not in the list. The 116 strings
  declared there are in the string lists.
- **The leading `_` goes** (221). MoO2's debug names have none: the `_` is the compiler's, added to every C name.
  `_screen_seg` is `screen_seg`, `_combat_turn` `combat_turn`.
- **ReMoM's `m_` goes** (67). SimTex gave a module's own globals no mark. `m_diplomacy_message` is MoO2's
  `diplomacy_message`, `m_current_font_style` MoO2's `current_font_style`.
- **The `niu_`/`uu_`/`UU_`/`IDK_`/`DBG_` markers go**; what they say belongs in a comment.
- 18 of the new names are MoO2's own names for the same global (`cursor_position`, `cursor_count`, `cursor_on` in the
  field globals, `diplomacy_message`, `combat_turn`, `auto_combat_flag` ...); the reason says so.
- **Where the bare name is already an identifier in ReMoM** (a local, a parameter or a function's name), the global takes
  `g_`, MoO2's form for a global with a common name (`g_x`, `g_y`, `g_player_n`): `_map_x` is `g_map_x`, `_difficulty`
  `g_difficulty`, `m_missile_count` `g_missile_count`.
- **The game-data group keeps its names, by Jim's choice (2026-12-31)**: `_CITIES`, `_UNITS`, `_players`, `_ITEMS`,
  `_HEROES2`, `_LAIRS`, `_TOWERS`, `_FORTRESSES`, `_NODES`, their counts `_units`, `_cities`, `_num_players`, the active
  unit `_unit`, the current stack `_unit_stack` and `_unit_stack_count`, `_turn`, and (no-header list) `_ITEM_POWERS`. Their rows give name = current name, "kept". The MoO2 forms
  ([MoO2-Data-Naming-Rules.md](MoO2-Data-Naming-Rules.md) §4) would be the singular array (`city`, `unit`, as `planet`,
  `ship`), the count `NUM_<PLURAL>` (`NUM_UNITS`, `NUM_CITIES`, `NUM_PLAYERS`) and `PLAYER_NUM` for the human player;
  the singular names clash with ReMoM's common locals, which is one reason they wait.
- **The kind prefixes become the family forms above**: `COL_` is `<what>_colors` (`help_text_colors`), `IMG_` `<what>_seg`
  (`combat_dirt_tile_seg`; the overland ones `map_<what>_seg`), `SND_` `_sfx` or `_seg`, `TBL_` `<what>_table` as MoO2's
  `planet_size_table` (`experience_table`, `race_unrest_table`) or `<what>_names` for a table of names (`lair_names`,
  `hero_level_names`), the EMM handles `<what>_emm_handle` as MoO2's `global_music_handle`, `MSG_` `msg_<what>`.
- **The IDA names were read** where the code says what they hold: the `byte_42E..` arrays are the spell-exchange
  lists (`exchange_ai_spells`, `exchange_offer_spells`, `exchange_counter_offer_spells` ...), `word_42E66` is
  `reparations_amount`, `word_42E7E` `old_diplomacy_message_group`. `GUI_InHeroNaming` holds the item a merchant offers,
  not a hero-naming flag: `hire_item_idx`.
- **The two unused alchemy slots, guessed jobs**: `UU_IMG_NewG_OKBtn` (dseg:9490) becomes `alchemy_gold2pow_seg` and
  `IDK_Alchemy_Pict` (dseg:9492) `alchemy_bar_flipped_seg`. No build from the demo to 1.60 uses them and MAGIC.LBX
  never had their pictures. The popup lacks exactly two pictures: the label for the gold-to-power direction (only
  "alchemy pow2gold" exists) and a reversed bar (it flips `alchemy_bar_pict_seg` at run time). Which slot held which is
  a guess too.
- **Named from older releases**: `word_00EC` is `NPC_TRACE`, a debug switch that 1.00 tests in `Make_Monsters` and
  `Make_Raiders` (it shows "Rampage" / "Raid " and waits for a key) and 1.31 no longer reads; MoO2's form for such a
  switch is `<MODULE>_TRACE` (`MAPGEN_TRACE`). The four `Wiz5_Spell_..` pointers are
  `ai_landmass_war_targets_wx_array[NUM_PLANES]` (`_28h`, `_3Ch`) and `ai_landmass_war_targets_wy_array[NUM_PLANES]`
  (`_50h`, `_64h`): 1.20 reads them beside `ai_landmass_war_targets` for the war target's x and y; from 1.30 the AI
  takes those from `ai_continents`, and the pointers are only set.
- **Named from their context**: `GAME_MP_SpellVar_2` is `global_spell_mask_seg` (SPECFX.LBX MASK1/MASK2);
  `Some_AI_Turn_Var_2`/`_3` are `ai_turn_var_2`/`_3` (zeroed each AI turn, never read).

The no-header globals list (file-scope variables of MoM/src and MoX/src that `MOX_Data.h` and `MOM_Data.h` do not
declare; columns file, line, address comment, current name, declaration, name, reason; counted against ReMoM
fa3ad06c, after the globals list was applied):

- 806 such globals, by a parse of the C files: 604 with an address comment, 135 without, 67 in `src/` (ReMoM's pool,
  automation driver and video code, not the asm's, so not in the list). 363 already have the form.
- The rules are the globals list's: the leading `_` and `m_` go, the markers go into comments, a bare name already
  used in ReMoM takes `g_`, the kind prefixes become the family forms (`COL_` -> `_colors`, `IMG_` -> `_seg`, `TBL_` ->
  `_table` or the plain thing for a list, `USW_`/`UV_` -> `unit_`/`unit_view_`). 8 land on MoO2's own names
  (`game_button`, `done_button`, `current_mouse_list`, `event_message` ...).
- The `CS0NN_`/`CS_` names are the asm's code-segment variables; they keep the segment as a lower-case prefix
  (`cs031_width`, `cs032_emm_handle`), since each module's are separate. FONTDRAW.C's `_CS_height`/`_CS_width` are
  `g_cs_height`/`g_cs_width`, apart from SHEAR.C's `cs_height`/`cs_width`.
- The IDA names read from the code: the six `off_3B7..`/`off_3B9..` pointers are `<message>_msg_ptr`, `word_4336C` is
  `spell_list_first`; CITYBLDG.C's production-screen values are `product_box_width`/`_height`, `product_offset_x`/`_y`.
- Kept as they are: `AIL_mdi_driver`, `AIL_dig_driver` (MoO2's sound.c names, Miles AIL's), `GTL`, `GTL_filename` (AIL's
  timbre library).
- **The select box (12), from MoO2's DESBOX.C** (the code match is
  [selectbox-desbox-match.tsv](../review/selectbox-desbox-match.tsv)). The routines were already
  `Generic_Replacement_Box` and its draw and dimensions routines; the data now follows them. Three values are MoO2's:
  `repl_fields[10]`, `replacement_box_base_x`, `replacement_box_base_y`. The other nine have no MoO2 counterpart, or
  only a related one, and take DESBOX.C's `replacement_box_` prefix on their ReMoM word: `_x2`, `_y2`,
  `_highlight_item`, `_first_item`, `_items`, `_list_count`, `_list`, `_title`, `_multi`.
- `UU_selectbox` becomes `replacement_box_item_chosen`, a guessed job: no SimTex release uses it (only the 1.60
  community patch stores a box width there). It is a real global, not padding, and sits in the list group beside the
  highlight item, as MoO2 DESBOX.C keeps `field_item_chosen` beside `field_item_scanned`; MoM returns the pick from a
  local instead.
- **Local initializers, to delete (50)**: Borland keeps the starting values of an initialised local array (or a 2-4
  byte one) in the data segment and copies them into the local when the function starts (`SCOPY@` or word moves).
  ReMoM declares those stored values as globals as well as the locals. 50 of them, almost all MAGIC's new-game
  screens (`MGC dseg:2E14`-`2FE4`, `TBL_Arcanian_Races`, the `COL_NEWG_..` colour sets, `m_niu_array`, `string_colors1`/`2`,
  `realm_name_character_array`) and two in ITEMMAKE.C, are read by nothing in ReMoM: their rows say "delete, not
  rename". 12 more are read by ReMoM in place of the local (`settings_tops`, `g_realm_order`,
  `reduced_map_mark_cycle`, `movement_modes_array`, `load_screen_normal_colors` ...); they stay globals for now (the 6 with rows carry a note), and making them locals again is the ReMoM sessions' call.
- Named from their screen: `UU_ProdScr_flag` `production_screen_flag`, `G_CTY_SomeVar_0` `outpost_screen_flag` (only
  cleared), `IDK_ProdScr_w42A94` `product_buffer` (only allocated).
- PATHCOST.C's file-scope `itr`, `wx`, `move_cost` ... stand in for the asm's code-segment variables and registers; they
  already have the form and are not in the list.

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

1. **The per-item names, by SimTex_Styles**, one row per data item, family by family: hotkeys, LBX file names and
   pieces, messages, name-table entries (no formats exist) and the other globals in `MOX_Data.h` / `MOM_Data.h`
   are done, and the globals in no header. Left: the game-data group, if
   Jim ever lets it go. Each family's list is handed to the ReMoM sessions as it is finished.
2. **ReMoM's AGENTS.md string rule is rewritten to this rule**, and the arrays are renamed, by the ReMoM sessions.
