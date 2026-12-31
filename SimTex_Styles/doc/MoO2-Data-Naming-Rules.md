# MoO2 data naming rules

This note reads the naming rules of SimTex's global and module data out of MoO2's debug symbols. It looks at each dimension separately: scope, who wrote the module, save-game data, rule tables, and the job a variable does. MoO2's debug symbols are the only data names SimTex gave us, so this is what "SimTex-like" means for a variable. The last section lists what this changes for ReMoM's data names.

## Sources

- **Debug symbols:** [ORION2.debug-names.tsv](../../Piethawn/Piethawn/in/moo2/ORION2.debug-names.tsv), the rows of kind `data`. There are 2,959 of them.
  - Column 4 is the scope: `0` is global (2,024 rows) and `1` is static, that is, module scope (935 rows).
  - Column 5 is the source module.
  - Column 6 is the linker symbol.
- **Save-game layout:** [SAVE_FORMAT.txt](../../../moo2_131/moo2-source/analysis/SAVE_FORMAT.txt), the items `Save_Game` writes (49 globals).
- **Module authors:** the `FINAL` column of [SimTex-Authorship-MoO2-Modules.csv](SimTex-Authorship-MoO2-Modules.csv).
- **Origin:**
  - *crt* is the Watcom runtime, which has no path. It is left out of the counts below.
  - *wlibs* is `F:\WLIBS`, SimTex's engine.
  - *mox* is `L:\MOX` and `D:\MOX`.
  - *game* is `D:\MOX\OTHERS`.

## 1. The leading underscore is the compiler's

Every one of the 2,959 linker symbols is the C name with a `_` put in front: `planet` becomes `_planet`, and `NUM_STARS` becomes `_NUM_STARS`. Watcom adds it to every data symbol. It is not part of the name SimTex wrote.

Only 19 C names outside the runtime begin with `_`:
- Most are in bought-in library code: the modem library (`_hm_abort_key`, `_DefaultRXBufferSize`), the keyboard and IRQ code (`_kbd_i23_count`, `_IrqDataPD32`).
- Two are in BILL.C: `_pp_max_height` and `_pp_max_width`.

**Rule:** a SimTex C name does not begin with `_`. The underscore marks no scope, group or kind.

## 2. Scope is not in the name

- **Globals are unique.** The 1,935 distinct global names never repeat.
- **Statics reuse names freely.** 42 static names appear in more than one module, for example:
  - `anims` ×8, `fields` ×7, `locked` ×6, `game_lbx_file` ×5;
  - `saved_autofunction` ×4, `red_colors` ×3, `g_msg` ×3.
- **No prefix marks scope.** There is no `m_` and no `s_`. `g_` is not a global marker either (§3): 74 of its 110 uses are statics.
- **Where globals live.** MOX.C defines 734 of the globals; it is the shared data module. The rest are defined in the module that owns them, for example DIP-SCRN.C (84), COLONY.C (80) and fields.c (80).

**Rule:** a global and a static are named the same way. A static may reuse a name that another module also uses as a static. A global name is unique in the program.

## 3. Author habits

These are counted from the module author (`FINAL`) and the data names in that author's modules.

| author | data | static | `g_` | ALLCAPS | camelCase |
|---|---:|---:|---:|---:|---:|
| MOX.C (shared) | 766 | 8 | 3 | 9 | 4 |
| WLIBS | 449 | 24 | 0 | 0 | 91 |
| Eric | 412 | 234 | 57 | 30 | 0 |
| Harold | 392 | 258 | 2 | 10 | 2 |
| Russ | 260 | 210 | 2 | 0 | 0 |
| Bill | 220 | 72 | 42 | 2 | 0 |
| Jim | 153 | 0 | 0 | 1 | 0 |
| Ken | 57 | 6 | 4 | 0 | 0 |
| Evan | 30 | 30 | 0 | 0 | 0 |

- **`g_` is Eric's and Bill's habit:** 99 of its 110 uses. It goes on working variables that several routines in a module share, such as `g_star_n`, `g_msg_ptr` and `g_sfx_n`, and most of them are static. It is a personal habit, not a house rule.
- **camelCase belongs to the bought-in and network code:** 91 of the 99 camelCase names. Examples are sound.c (`soundOn`, `globalMusicVolume`), transprt.c (`tpSendBuffer`) and netcode.c. SimTex's own engine and game code is lower case.
- **Personal prefixes:** `jim_` (`jim_fade_music_flag`, `jim_hot_key`), `harold_`, `eric_`, `evan_` and `hacky_` name a variable after its owner or a stopgap. They are not a pattern to copy.

**Rule:** the house form is lower_snake_case. `g_` is allowed, but only as Eric's and Bill's habit for a module's shared working variables. It is never a scope mark.

## 4. World data: the save game

`Save_Game` writes 49 globals. 40 are lower case and 9 are all caps.

**The world record arrays are singular and lower case.** They are allocated pointers to arrays of records:
- `colony` (361 B × 250), `planet` (17 × 360), `star` (113 × 72), `player` (3753 × 8), `ship` (129 × 500) and `nebula`.
- The one exception is `leaders` (59 × 67).

**The counts and keys of the world are all caps.** These are the 9 all-caps globals in the save game:
- `NUM_COLONIES`, `NUM_STARS`, `NUM_PLAYERS`, `NUM_SHIPS` and `NUM_NEBULAS`: how many records each array holds.
- `PLAYER_NUM`: the human player's index.
- `MAP_MAX_X` and `MAP_MAX_Y`: the map's size.
- `COUNCIL_FLAG`.
- The one exception is `planet_count`, which is lower case.

**The rest of the saved state is lower case.** Examples:
- `stardate`, `game_type` and `settings`;
- `cur_map_x`, `cur_map_y` and `cur_map_scale`;
- `max_map_scale` and `max_zoom_count`;
- `event_data`, `last_event_year` and `event_delay_count`;
- `msgs` with `n_msgs`, `first_msg` and `max_msgs`; `reports` with `n_reports`;
- `antarans`, `antaran_resource_level` and `next_council_meeting_turn`.

**Rule:**
- A world record array is the singular noun in lower case.
- The count of its records is `NUM_<PLURAL>`, in all caps.
- The human player's index is `PLAYER_NUM`, and the map limits are `MAP_MAX_X` and `MAP_MAX_Y`.
- Other counts, saved or not, are lower case: `n_<plural>` (41 names) or `<thing>_count` (53 names).

## 5. Rule tables: compiled-in game data

- **Game-rule records are plural.** TECHDATA.C holds them: `units`, `buildings`, `specials`, `weapons`.
- **Lookup tables are `<thing>_table`.** There are 11, all in MOX.C: `planet_size_table`, `gravity_table`, `star_class_table`, `food_per_farmer_table`, `climate_roll_table`, and others.
- **Name lists are `<thing>_names`:** `race_names`, `ship_type_names`, `monster_names`, `special_ability_names`.

**Rule:**
- A fixed table of game-rule records is the plural noun.
- A lookup table is `<thing>_table`.
- A list of name strings is `<thing>_names`.

## 6. Other all-caps names

Apart from the save-game counts (§4), all caps marks a value that acts like a compile-time switch or a fixed name. These come mostly from Eric and Harold:
- **LBX file names, `<FILE>_LBX`:** 27 of them, all in COLONY.C (`COLONY_LBX`, `PLANETS_LBX`). Everywhere else the form is lower case: `game_lbx_file` ×5, `design_lbx_name`, `fleet_lbx_name`.
- **Cheat switches, `<WHAT>_CHEAT`:** 8 in MAINSCR.C, such as `ALL_TECH_CHEAT` and `SCORE_CHEAT`.
- **Debug switches:** `DEBUG` and `MAPGEN_TRACE`.
- **Fixed sizes:** `N_DEF_UNIT_ROWS`, `N_ATK_UNIT_ROWS` and `HOME_WORLD_GEN_MAX_CTR`.
- **Others:** `TREATIES_FMT`, `PERSONALITY_FMT` and `FULL_DRAW_SCREEN_FLAG`.

**Rule:** use all caps only for the world counts and keys of §4 and for switch-like or fixed values. Never use it for a record array or for ordinary state.

## 7. Families by job (suffix)

| suffix | count | what it holds | examples |
|---|---:|---|---|
| `_seg` | 268 | a loaded picture (segment) | `ship_pict_seg`, `sun_seg`, `d_scroll_dn_button_seg` |
| `_colors` / `_color` | 99 | a font colour set / one colour | `council_normal_colors`, `main_palette_outline_color` |
| `_field` / `_fields` | 96 | input field handle(s) | `design_name_field`, `queue_fields` |
| `_fmt` | 84 | a printf format | `msg_spy_assassinated_fmt`, `ordinal_fmt` |
| `_button` | 83 | a button field | `design_build_button`, `center_button` |
| `_flag` | 79 | an on/off state | `draw_fields_flag`, `explode_flag` |
| `_msg` | 79 | a message string | `taxes_collected_msg`, `fill_msg` |
| `_help_list` | 73 | a screen's help list | `colony_screen_help_list`, `main_screen_help_list` |
| `_count` | 53 | a count | `fade_in_count`, `help_list_count` |
| `_anim` / `_anims` | 31 | animation(s) | `explosion_anim`, `planet_anims` |
| `_string` / `_str` | 31 | a string buffer or piece | `temp_string`, `plural_s_str` |
| `_names` / `_name` | 27 | name list / one file or entity name | `race_names`, `default_music_file_name` |
| `_ptr` | 24 | a pointer into a record or list | `cur_plyr_ptr`, `g_ship_list_ptr` |
| `_id` | 15 | an entity id | `eta_star_id`, `first_antaran_ship_id` |
| `_handle` | 13 | an sfx, music or file handle | `global_music_handle`, `g_shield_sfx_handle` |
| `_n` | 13 | an entity index (Eric, Bill) | `g_star_n`, `refitting_ship_n` |
| `_ctr` | 13 | a loop or animation counter | `twinkle_star_ctr`, `wait_ctr` |
| `_table` | 11 | a lookup table | §5 |
| `_x` / `_y` | 81 | screen or map position | `cur_combat_x`, `popup_base_y` |

## 8. Prefixes by role

| prefix | count | what it marks | examples |
|---|---:|---|---|
| `cur_` / `current_` | 11 / 20 | the one in use now | `cur_ship`, `cur_map_x`, `current_screen`, `current_palette` |
| `old_` | 36 | the value saved to restore | `old_mouse_x`, `old_fields_count` |
| `saved_` | 14 | a value put aside | `saved_palette`, `saved_autofunction` |
| `temp_` | 29 | a scratch value (MOX.C's pool) | `temp_string`, `temp_sint_1` |
| `first_` / `last_` | 19 / 18 | the ends of a run | `first_msg`, `last_key_pressed` |
| `max_` | 11 | a limit | `max_marines`, `max_msgs` |
| `n_` / `num_` | 41 / 4 | a count | `n_stars`, `n_reports`, `num_players_anims` |
| `global_` | 13 | engine-wide resources in MOX.C | `global_screen_seg`, `global_music_handle` |
| `msg_` | 63 | a game message, mostly `msg_…_fmt` | `msg_colony_boom_fmt` |
| screen or subsystem | — | the module's screen | `fltscrn_`, `diplomacy_`, `council_`, `combat_`, `design_` |

## 9. What this changes for ReMoM's data names

These follow from §1–§8. They are **proposed**, for Jim and ReMoM-Bugs to settle before any list is redone.

**Decided by Jim (2026-12-31):** the game-data group (`_CITIES`, `_UNITS`, `_players` and the others, their counts, `_unit`, `_unit_stack`, `_unit_stack_count`, `_turn`, `_ITEM_POWERS`) keeps its names for now. Items 2 and 3 wait on that. Everything else goes ahead in the SimTex form: the linker's `_` and ReMoM's `m_` are dropped. Items 1, 5 and 6 still stand as notes.

1. **A leading `_` is not SimTex's, for any group.** The `_CITIES` / `_units` forms come from the linker-symbol column, not the C names. If ReMoM wants a scope mark (`_` or `g_` for global, `m_` for module), that is ReMoM's own convention. Settle it as ReMoM's, not as SimTex's, and apply it the same way everywhere.
2. **World arrays.** MoO2's form is the singular lower-case noun, which would give `city`, `unit`, `hero`, `item` and `node`. This is the form that clashes with ReMoM's common local names. The debug symbols hold no local names, so they cannot show how SimTex avoided the clash.
   - Option (a): keep the MoO2 form and rename the clashing locals.
   - Option (b): keep a marked form for this group.
   - This is the decision that blocks the globals list.
3. **World counts.** The MoO2 form is `NUM_UNITS`, `NUM_CITIES` and `NUM_PLAYERS`, and the human player's index is `PLAYER_NUM`. My globals list gave `n_units`, `n_cities` and `n_players`. That is the MoO2 form for an ordinary count, not for a world-record count, so those rows should change.
4. **Rule tables.** These are plural or `_table`, as §5. The ReMoM `TBL_` → `_table` and `_names` rule agrees.
5. **Scope.** Statics may share names across files, and globals must be unique. The cross-module `__ovrNNN` suffixes in the data-name lists exist only because ReMoM links everything as one program. They are ReMoM's need, not a SimTex form.
6. **`g_`.** In MoO2 it is a personal habit, not a scope mark. The data-name lists use `g_` only to avoid a clash with an existing identifier. That use is not MoO2's either, and it could be replaced by a real word once item 1 is settled.

## Reproducing the counts

The script that produced these counts is at `C:\Users\jbalcomb\AppData\Local\Temp\claude\s\929104959783\scratchpad\m2\cls.py`. It reads the three sources above and writes `cls.json` beside itself.
