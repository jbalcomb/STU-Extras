
FILE struc ; (sizeof=0x14, standard type)
level dw ?
flags dw ?
fd db ?
hold db ?
bsize dw ?
buffer dd ?
curp dd ?
istemp dw ?
token dw ?
FILE ends


_stub_descr struc ; (sizeof=0x20)
int_code db 2 dup(?)
memswap dw ?
fileoff dd ?
codesize dw ?
relsize dw ?
nentries dw ?
prevstub dw ?
workarea db 16 dup(?)
_stub_descr ends


struc_init_once struc ; (sizeof=0x6)
flag_is_far db ?
field_1 db ?
faddr dd ?
struc_init_once ends


struc_cursor_area struc ; (sizeof=0xC)
cursor_i dw ?
mouseoff dw ?
x0 dw ?
y0 dw ?
x1 dw ?
y1 dw ?
struc_cursor_area ends


struc_emm_file_table struc ; (sizeof=0xC)
name db 8 dup(?)
field_8 db ?
flag_hmm db ?
handle dw ?
struc_emm_file_table ends


s_Field struc ; (sizeof=0x26)
x1 dw ?
y1 dw ?
x2 dw ?
y2 dw ?
type dw ?
helpid dw ?
field_C dw ?
field_E dw ?
field_10__fill_type dw ?
Selectable dw ?
field_14 dw ?
Param0 dw ?
Param1 dw ?
Param2 dw ?
field_1C dw ?
field_1E dw ?
field_20 dw ?
Param6 dw ?
hotkey dw ?
s_Field ends


struc_orbit struc ; (sizeof=0x18)
visible dw 6 dup(?)
ships dw 6 dup(?)
struc_orbit ends


struc_enroute struc ; (sizeof=0x1C)
owner dw ?
x dw ?
y dw ?
dest dw ?
speed db ?
field_9 db ?
ships dw 6 dup(?)
visible db 6 dup(?)
struc_enroute ends


struc_empiretechorbit struc ; (sizeof=0xDD4)
race dw ?
banner dw ?
trait1 dw ?
trait2 dw ?
ai_p3_countdown dw ?
ai_p2_countdown dw ?
contact dw 6 dup(?)
relation1 dw 6 dup(?)
relation2 dw 6 dup(?)
diplo_type dw 6 dup(?)
diplo_val dw 6 dup(?)
diplo_p1 dw 6 dup(?)
diplo_p2 dw 6 dup(?)
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
trust dw 6 dup(?)
broken_treaty dw 6 dup(?)
blunder dw 6 dup(?)
tribute_field dw 6 dup(?)
tribute_tech dw 6 dup(?)
mood_treaty dw 6 dup(?)
mood_trade dw 6 dup(?)
mood_tech dw 6 dup(?)
mood_peace dw 6 dup(?)
treaty dw 6 dup(?)
trade_bc dw 6 dup(?)
trade_percent dw 6 dup(?)
spymode_next dw 6 dup(?)
field_108 dw 6 dup(?)
au_want_trade dw 6 dup(?)
au_want_field dw 6 dup(?)
au_want_tech dw 6 dup(?)
au_tech_trade_num dw 6 dup(?)
au_tech_trade_field dw 36 dup(?)
au_tech_trade_tech dw 36 dup(?)
offer_field dw 6 dup(?)
offer_techi dw 6 dup(?)
offer_bc dw 6 dup(?)
au_ally_attacker dw 6 dup(?)
au_ask_break_treaty dw 6 dup(?)
field_210 dw 6 dup(?)
attack_bounty dw 6 dup(?)
bounty_collect dw 6 dup(?)
attack_gift_field dw 6 dup(?)
attack_gift_tech dw 6 dup(?)
attack_gift_bc dw 6 dup(?)
field_258 dw 6 dup(?)
field_264 dw 6 dup(?)
hatred dw 6 dup(?)
have_met dw 6 dup(?)
trade_establised_bc dw 6 dup(?)
field_294 dw 6 dup(?)
have_planet_shield dw ?
planet_shield_cost dw ?
spying dw 6 dup(?)
spyfund dw 6 dup(?)
field_2BC dw 6 dup(?)
spymode dw 6 dup(?)
security dw ?
spies dw 6 dup(?)
total_trade_bc dw ?
ship_maint_bc dw ?
bases_maint_bc dw ?
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
spying_maint_bc dw ?
percent_prod_tot_to_act dw ?
total_maint_bc dd ?
total_research_bc dd ?
total_prod_bc dd ?
reserve_bc dd ?
tax dw ?
base_shield dw ?
base_comp dw ?
base_weapon dw ?
have_sub_space_int dw ?
antidote dw ?
have_colony_for dw ?
have_eco_restoration_n dw ?
have_terraform_n dw ?
terraform_cost_per_inc dw ?
have_adv_soil_enrich dw ?
have_atmos_terra dw ?
have_soil_enrich dw ?
inc_pop_cost dw ?
scanner_range dw ?
have_ia_scanner dw ?
have_adv_scanner dw ?
have_hyperspace_comm dw ?
have_stargates dw ?
colonist_oper_factories dw ?
factory_cost dw ?
factory_adj_cost dw ?
ind_waste_scale dw ?
fuel_range dw ?
have_combat_transporter dw ?
tech struc_tech ?
have_engine dw ?
shipdesigns_num dw ?
orbit struc_orbit 108 dup(?)
spyreportfield dw 6 dup(?)
spyreportyear dw ?
shipi_colony dw ?
shipi_bomber dw ?
struc_empiretechorbit ends


struc_planet struc ; (sizeof=0xB8)
name db 12 dup(?)
x dw ?
y dw ?
star_type dw ?
look dw ?
frame dw ?
field_16 dw ?
rocks dw ?
max_pop1 dw ?
max_pop2 dw ?
max_pop3 dw ?
type dw ?
battlebg dw ?
infogfx dw ?
growth dw ?
special dw ?
bc_to_ecoproj dw ?
bc_to_ship dw ?
bc_to_factory dw ?
reserve dd ?
waste dw ?
owner dw ?
prev_owner dw ?
pop dw ?
pop_prev dw ?
factories dw ?
prod_after_maint dw ?
total_prod dw ?
inbound dw 6 dup(?)
slider_ship dw ?
slider_def dw ?
slider_ind dw ?
slider_eco dw ?
slider_tech dw ?
buildship dw ?
reloc dw ?
bases dw ?
bc_to_base dw ?
bc_upgrade_base dw ?
have_stargate dw ?
field_66 dw ?
shield dw ?
bc_to_shield dw ?
trans_num dw ?
trans_dest dw ?
pop_tenths dw ?
slider_lock dw 5 dup(?)
explored dw 6 dup(?)
within_srange dw 6 dup(?)
within_frange dw 6 dup(?)
claim dw ?
total_inbound dw 6 dup(?)
pop_oper_fact dw ?
bc_to_refit dw ?
rebels dw ?
unrest dw ?
unrest_reported dw ?
struc_planet ends


struc_gameevents struc ; (sizeof=0x336)
year dw ?
field_2 dw ?
done dw 20 dup(?)
have_plague dw ?
plague_player dw ?
plague_planet_i dw ?
plague_val dw ?
have_quake dw ?
quake_player dw ?
quake_planet_i dw ?
have_nova dw ?
nova_player dw ?
nova_planet_i dw ?
nova_years dw ?
nova_val dw ?
have_accident dw ?
accident_player dw ?
accident_planet_i dw ?
have_assassin dw ?
assassin_player2 dw ?
assassin_player dw ?
have_virus dw ?
virus_player dw ?
virus_field dw ?
have_comet dw ?
comet_player dw ?
comet_planet_i dw ?
comet_years dw ?
comet_hp dw ?
comet_dmg dw ?
have_pirates dw ?
field_64 dw ?
pirates_planet_i dw ?
pirates_hp dw ?
have_derelict dw ?
derelict_player dw ?
crystal_exists dw ?
crystal_x dw ?
crystal_y dw ?
crystal_counter dw ?
crystal_killer dw ?
crystal_dest dw ?
crystal_nuked dw ?
amoeba_exists dw ?
amoeba_x dw ?
amoeba_y dw ?
amoeba_counter dw ?
amoeba_killer dw ?
amoeba_dest dw ?
amoeba_nuked dw ?
have_enviro dw ?
enviro_planet dw ?
have_rich dw ?
rich_planet dw ?
have_support dw ?
support_player dw ?
have_poor dw ?
poor_planet dw ?
have_orion_conquer dw ?
planet_orion_i dw ?
have_guardian dw ?
home dw 6 dup(?)
report_stars dw ?
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
coup dw ?
newtech_num dw ?
newtech_field dw 15 dup(?)
newtech_techi dw 15 dup(?)
newtech_source dw 15 dup(?)
newtech_v06 dw 15 dup(?)
newtech_stolen_from dw 15 dup(?)
newtech_frame dw 15 dup(?)
new_ships dw 6 dup(?)
planet_stargate_finished_num dw ?
planet_stargate_finished_pi dw 10 dup(?)
planet_eco_finished_num dw ?
planet_eco_finished_pi dw 10 dup(?)
planet_shield_finished_num dw ?
planet_shield_finished_pi dw 10 dup(?)
spies_caught_my dw 6 dup(?)
spies_caught_their dw 6 dup(?)
spied_num dw 6 dup(?)
spied_spy dw 6 dup(?)
sabotage_my_num dw 6 dup(?)
stolen_my_field dw 6 dup(?)
stolen_my_tech dw 6 dup(?)
stolen_my_spy dw 6 dup(?)
sabotage_me_is_bases dw 6 dup(?)
sabotage_me_planet dw 6 dup(?)
sabotage_me_num dw 6 dup(?)
sabotage_me_spy dw 6 dup(?)
sabotage_me_hmm1 dw 6 dup(?)
ceasefire dw 6 dup(?)
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
field_2BE dw 18 dup(?)
help_shown db 20 dup(?)
planet_build_finished_num dw ?
planet_build_finished_pi db 20 dup(?)
planet_build_finished_type db 20 dup(?)
voted dw 6 dup(?)
best_ecorestore dw ?
best_wastereduce dw ?
field_330 dw ?
best_roboctrl dw ?
best_terraform dw ?
struc_gameevents ends


struc_tech struc ; (sizeof=0x6C)
percent dw 6 dup(?)
slider dw 6 dup(?)
investment dd 6 dup(?)
project dw 6 dup(?)
cost dd 6 dup(?)
completed dw 6 dup(?)
slider_lock dw 6 dup(?)
struc_tech ends


struc_shipdesign struc ; (sizeof=0x44)
name db 12 dup(?)
field_C db 8 dup(?)
cost dw ?
space dw ?
hull dw ?
look dw ?
wpnt dw 4 dup(?)
wpnn dw 4 dup(?)
engine dw ?
engines dd ?
special dw 3 dup(?)
shield dw ?
jammer dw ?
comp dw ?
armor dw ?
man dw ?
hp dw ?
struc_shipdesign ends


struc_shipresearch struc ; (sizeof=0x468)
shipdesign struc_shipdesign 6 dup(?)
shipnames db 144 dup(?)
researchlist db 180 dup(?)
researchcompleted db 360 dup(?)
have_reserve_fuel dw 6 dup(?)
year dw 6 dup(?)
shipcount dw 6 dup(?)
struc_shipresearch ends


s_CONFIG_MOO1 struc ; (sizeof=0x9A)
music_card dw ?
music_port dw ?
music_irq_maybe dw ?
music_hmm2 dw ?
sfx_card dw ?
sfx_port dw ?
sfx_irq dw ?
sfx_dma dw ?
silent_fxonly_all dw ?
havemouse dw ?
gameopts dw ?
have_save dw 6 dup(?)
savename1 db 20 dup(?)
savename2 db 20 dup(?)
savename3 db 20 dup(?)
savename4 db 20 dup(?)
savename5 db 20 dup(?)
savename6 db 20 dup(?)
s_CONFIG_MOO1 ends


struc_shiptech_armor struc ; (sizeof=0x16)
name dw ?
cost dw 4 dup(?)
space dw 4 dup(?)
armor dw ?
tech_i dw ?
struc_shiptech_armor ends


struc_shiptech_weap struc ; (sizeof=0x30)
name dw ?
extratext dw ?
damagemin dw ?
damagemax dw ?
range dw ?
extraacc dw ?
halveshield dw ?
is_bomb dw ?
damagefade dw ?
misstype dw ?
is_bio dw ?
damagemul dw ?
numfire dw ?
numshots dw ?
cost dw ?
space dw ?
power dw ?
tech_i dw ?
field_24 db ?
dtbl db 7 dup(?)
sound dw ?
nummiss dw ?
struc_shiptech_weap ends


struc_shiptech_shield struc ; (sizeof=0x1E)
name dw ?
cost dw 4 dup(?)
space dw 4 dup(?)
power dw 4 dup(?)
absorb dw ?
tech_i dw ?
struc_shiptech_shield ends


struc_shiptech_comp struc ; (sizeof=0x1E)
name dw ?
power dw 4 dup(?)
space dw 4 dup(?)
cost dw 4 dup(?)
tech_i dw ?
level dw ?
struc_shiptech_comp ends


struc_shiptech_engine struc ; (sizeof=0xC)
name dw ?
power dw ?
space dw ?
cost dw ?
warp dw ?
tech_i dw ?
struc_shiptech_engine ends


struc_shiptech_special struc ; (sizeof=0x32)
name dw ?
extratext dw ?
cost dw 4 dup(?)
space dw 4 dup(?)
power dw 4 dup(?)
tech_i dw ?
field dw ?
repair db ?
extraman db ?
misshield db ?
stasis db ?
cloak db ?
subspace db ?
technull db ?
blackhole db ?
repulsor db ?
extraatt db ?
extrarange db ?
warpdis db ?
pulsar db ?
stream db ?
type db ?
oracle db ?
disp dw ?
struc_shiptech_special ends


struc_shiptech_hull struc ; (sizeof=0x12)
name dw ?
cost dw ?
space dw ?
hits dw ?
looknum dw ?
lookbase dw ?
power dw ?
defense dw ?
flag_disable dw ?
struc_shiptech_hull ends


struc_transport struc ; (sizeof=0x12)
owner dw ?
x dw ?
y dw ?
dest dw ?
pop dw ?
visible db 6 dup(?)
speed db ?
field_11 db ?
struc_transport ends


struc_shiptech_jammer struc ; (sizeof=0x1E)
name dw ?
power dw 4 dup(?)
space dw 4 dup(?)
cost dw 4 dup(?)
tech_i dw ?
level dw ?
struc_shiptech_jammer ends


struc_shipparsed struc ; (sizeof=0x66)
name db 12 dup(?)
field_C db 8 dup(?)
hull dw ?
comp dw ?
jammer dw ?
shield dw ?
armor dw ?
engine dw ?
special dw 3 dup(?)
wpnt dw 4 dup(?)
wpnn dw 4 dup(?)
hp dw ?
man dw ?
complevel dw ?
defense dw ?
misdefense dw ?
absorb dw ?
repair dw ?
misshield dw ?
stasis dw ?
have_cloak dw ?
have_subspace dw ?
have_technull dw ?
have_blackhole dw ?
pshield dw ?
have_repulsor dw ?
have_scanner dw ?
extrarange dw ?
have_warpdis dw ?
num dw ?
look dw ?
pulsar dw ?
have_stream dw ?
have_oracle dw ?
have_disp dw ?
struc_shipparsed ends


struc_battle_item struc ; (sizeof=0x86)
look dw ?
gfx dw ?
name db 12 dup(?)
field_10 dw ?
field_12 dw ?
field_14 dw ?
field_16 dw ?
shiptbli dw ?
repair dw ?
misshield dw ?
stasis dw ?
cloak dw ?
subspace dw ?
pulsar dw ?
stream dw ?
technull dw ?
blackhole dw ?
pshield dw ?
repulsor dw ?
have_scanner dw ?
extrarange dw ?
warpdis dw ?
retreat dw ?
have_oracle dw ?
have_disp dw ?
special dw 3 dup(?)
num dw ?
sx dw ?
sy dw ?
selected dw ?
stasisby dw ?
unman dw ?
can_retaliate dw ?
side dw ?
complevel dw ?
hp1 dw ?
hp2 dw ?
absorb dw ?
man dw ?
actman dw ?
hploss dw ?
maxrange dw ?
wpn struc_battle_item_wpn 4 dup(?)
defense dw ?
misdefense db ?
missile db ?
struc_battle_item ends


struc_battle_item_wpn struc ; (sizeof=0x8)
t dw ?
n dw ?
numfire dw ?
numshots dw ?
struc_battle_item_wpn ends


struc_rocks struc ; (sizeof=0x6)
sx dw ?
sy dw ?
gfx dw ?
struc_rocks ends


struc_missile struc ; (sizeof=0x12)
nummissiles dw ?
damagemul2 dw ?
source dw ?
target dw ?
x dw ?
y dw ?
fuel dw ?
wpnt dw ?
speed dw ?
struc_missile ends


struc_firing struc ; (sizeof=0x1C)
x0f dw ?
y0f dw ?
x1f dw ?
y1f dw ?
x2f dw ?
y2f dw ?
x0b dw ?
y0b dw ?
x1b dw ?
y1b dw ?
x2b dw ?
y2b dw ?
target_x dw ?
target_y dw ?
struc_firing ends


struc_gfx_aux struc ; (sizeof=0x10)
w dw ?
h dw ?
field_4 dw ?
frame dw ?
field_8 dw ?
field_A dw ?
field_C dw ?
field_E dw ?
struc_gfx_aux ends


struc_help struc ; (sizeof=0x5F8)
namefli db 16 dup(?)
field_10 dw ?
field_12 db 26 dup(?)
x0tbl dw 12 dup(?)
y0tbl dw 12 dup(?)
wtbl dw 12 dup(?)
lxtbl dw 12 dup(?)
lytbl dw 12 dup(?)
lttbl dw 12 dup(?)
str0 db 40 dup(?)
str1 db 314 dup(?)
str2 db 40 dup(?)
str3 db 314 dup(?)
strtbl db 70 dup(?)
field_3C6 db 70 dup(?)
field_40C db 70 dup(?)
field_452 db 70 dup(?)
field_498 db 70 dup(?)
field_4DE db 70 dup(?)
field_524 db 70 dup(?)
field_56A db 70 dup(?)
field_5B0 db 70 dup(?)
next_helpid dw ?
struc_help ends


; enum e_Field_Type
ft_Button  = 0
ft_RadioButton  = 1
ft_LockedButton  = 2
ft_MultiButton  = 3
ft_Input  = 4
e_Field_Type_5  = 5
ft_Scroll  = 6
e_Field_Type_7  = 7
ft_MultiHotKey  = 8
ft_ClickLink  = 9
ft_StringList  = 10
ft_ContinuousStringInput  = 11
e_Field_Type_C  = 12


; enum enum_ST_DEF
e_ST_FALSE  = 0
e_SCREEN_XMIN  = 0
e_SCREEN_YMIN  = 0
e_ST_TRUE  = 1
e_SCREEN_YMAX  = 0C7h
e_ST_UNDEFINED  = 0FFh
e_SCREEN_XMAX  = 13Fh

