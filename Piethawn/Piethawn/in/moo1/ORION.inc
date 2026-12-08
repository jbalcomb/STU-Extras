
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
field_2 dw ?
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


struc_uiobj struc ; (sizeof=0x26)
x0 dw ?
y0 dw ?
x1 dw ?
y1 dw ?
type dw ?
helpid dw ?
field_C dw ?
field_E dw ?
field_10 dw ?
field_12 dw ?
field_14 dw ?
field_16 dw ?
field_18 dw ?
vptr dw ?
field_1C dw ?
field_1E dw ?
field_20 dw ?
field_22 dw ?
key dw ?
struc_uiobj ends


struc_orbit struc ; (sizeof=0x18)
field_0 dw ?
field_2 dw ?
field_4 dw ?
field_6 dw ?
field_8 dw ?
field_A dw ?
ships dw 6 dup(?)
struc_orbit ends


struc_enroute struc ; (sizeof=0x1C)
owner dw ?
x dw ?
y dw ?
dest dw ?
field_8 dw ?
shipcount dw 6 dup(?)
field_16 dw ?
field_18 dw ?
field_1A dw ?
struc_enroute ends


struc_empiretechorbit struc ; (sizeof=0xDD4)
race dw ?
banner dw ?
trait1 dw ?
trait2 dw ?
ai_p3_countdown dw ?
ai_p2_countdown dw ?
within_frange dw 6 dup(?)
relation1 dw 6 dup(?)
relation2 dw 6 dup(?)
field_30 dw 6 dup(?)
field_3C dw 6 dup(?)
field_48 dw 6 dup(?)
field_54 dw 6 dup(?)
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
field_6C dw 6 dup(?)
field_78 dw 6 dup(?)
field_84 dw 6 dup(?)
field_90 dw 6 dup(?)
field_9C dw 6 dup(?)
field_A8 dw 6 dup(?)
field_B4 dw 6 dup(?)
field_C0 dw 6 dup(?)
field_CC dw 6 dup(?)
field_D8 dw 6 dup(?)
field_E4 dw 6 dup(?)
field_F0 dw 6 dup(?)
field_FC dw 6 dup(?)
field_108 dw 6 dup(?)
field_114 dw 6 dup(?)
field_120 dw 6 dup(?)
field_12C dw 6 dup(?)
field_138 dw 6 dup(?)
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
field_1D4 dw 6 dup(?)
field_1E0 dw 6 dup(?)
field_1EC dw 6 dup(?)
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
field_204 dw 6 dup(?)
field_210 dw 6 dup(?)
field_21C dw 6 dup(?)
field_228 dw 6 dup(?)
field_234 dw 6 dup(?)
field_240 dw 6 dup(?)
field_24C dw 6 dup(?)
field_258 dw 6 dup(?)
field_264 dw 6 dup(?)
field_270 dw 6 dup(?)
field_27C dw 6 dup(?)
field_288 dw 6 dup(?)
field_294 dw 6 dup(?)
field_2A0 dw ?
field_2A2 dw ?
field_2A4 dw 6 dup(?)
field_2B0 dw 6 dup(?)
field_2BC dw 6 dup(?)
field_2C8 dw 6 dup(?)
security_tenths dw ?
field_2D6 dw 6 dup(?)
trade_bc dw ?
ship_maint_bc dw ?
bases_maint_bc dw ?
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
spying_maint_bc dw ?
percent_prod_tot_to_act dw ?
total_maint_bc dd ?
field_2F4 dd ?
total_prod_bc dd ?
reserve_bc dd ?
field_300 dw ?
base_shield dw ?
base_comp dw ?
field_306 dw ?
field_308 dw ?
field_30A dw ?
field_30C dw ?
field_30E dw ?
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
have_adv_scanner dw ?
field_322 dw ?
field_324 dw ?
field_326 dw ?
field_328 dw ?
field_32A dw ?
field_32C dw ?
field_32E dw ?
db ? ; undefined
db ? ; undefined
tech struc_tech ?
field_392 dw 6 dup(?)
field_39E dw ?
field_3A0 dw ?
orbit struc_orbit 108 dup(?)
field_DC2 dw ?
field_DC4 dw ?
field_DC6 dw ?
field_DC8 dw ?
field_DCA dw ?
field_DCC dw ?
field_DCE dw ?
field_DD0 dw ?
field_DD2 dw ?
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
field_2A dw ?
bc_to_ship dw ?
factory_tenths dw ?
reserve dw ?
field_32 dw ?
waste dw ?
owner dw ?
field_38 dw ?
pop1 dw ?
pop2 dw ?
factories dw ?
prod_after_maint dw ?
total_prod dw ?
field_44 dw 6 dup(?)
slider_ship dw ?
slider_def dw ?
slider_ind dw ?
slider_eco dw ?
slider_tech dw ?
field_5A dw ?
index dw ?
bases dw ?
bc_to_base dw ?
field_62 dw ?
field_64 dw ?
field_66 dw ?
shield dw ?
field_6A dw ?
field_6C dw ?
field_6E dw ?
pop_tenths dw ?
field_72 dw 5 dup(?)
field_7C dw 6 dup(?)
field_88 dw 6 dup(?)
field_94 dw 6 dup(?)
field_A0 dw ?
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
field_AE dw ?
field_B0 dw ?
field_B2 dw ?
field_B4 dw ?
field_B6 dw ?
struc_planet ends


struc_gameevents struc ; (sizeof=0x336)
year dw ?
field_2 dw ?
done dw 20 dup(?)
field_2C dw ?
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
field_34 dw ?
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
field_3A dw ?
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
field_44 dw ?
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
field_4A dw ?
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
field_50 dw ?
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
field_56 dw ?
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
field_62 dw ?
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
db ? ; undefined
field_6A dw ?
db ? ; undefined
db ? ; undefined
field_6E dw ?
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
field_7C dw ?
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
field_8A dw ?
db ? ; undefined
db ? ; undefined
field_8E dw ?
db ? ; undefined
db ? ; undefined
field_92 dw ?
db ? ; undefined
db ? ; undefined
field_96 dw ?
db ? ; undefined
db ? ; undefined
field_9A dw ?
planet_orion_i dw ?
planet_orion_hmm1 dw ?
planet_home_i dw ?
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
field_AC dw ?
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
db ? ; undefined
db ? ; undefined
field_EE dw ?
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
db ? ; undefined
db ? ; undefined
field_2E2 db 20 dup(?)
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
field_320 dw ?
field_322 dw ?
field_324 dw ?
field_326 dw ?
field_328 dw ?
field_32A dw ?
field_32C dw ?
field_32E dw ?
field_330 dw ?
field_332 dw ?
field_334 dw ?
struc_gameevents ends


struc_tech struc ; (sizeof=0x60)
percent dw 6 dup(?)
slider dw 6 dup(?)
investment dd 6 dup(?)
level dw 6 dup(?)
cost dd 6 dup(?)
completed dw 6 dup(?)
struc_tech ends


struc_shipdesign struc ; (sizeof=0x44)
name db 12 dup(?)
field_C db 8 dup(?)
cost dw ?
field_16 dw ?
hull dw ?
look dw ?
wpnt dw 4 dup(?)
wpnn dw 4 dup(?)
field_2C dw ?
field_2E dd ?
special1 dw ?
special2 dw ?
special3 dw ?
field_38 dw ?
field_3A dw ?
field_3C dw ?
field_3E dw ?
field_40 dw ?
defhp dw ?
struc_shipdesign ends


struc_shipresearch struc ; (sizeof=0x468)
shipdesign struc_shipdesign 6 dup(?)
shipnames db 144 dup(?)
researchlist db 180 dup(?)
researchcompleted db 360 dup(?)
field_444 dw ?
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
field_450 dw 6 dup(?)
shipcount dw 6 dup(?)
struc_shipresearch ends


struc_configmoo struc ; (sizeof=0x9A)
music_card dw ?
music_port dw ?
music_irq dw ?
music_hmm2 dw ?
sfx_card dw ?
sfx_port dw ?
sfx_irq dw ?
sfx_dma dw ?
hmm1 dw ?
hmm2 dw ?
gameopts dw ?
have_save dw 6 dup(?)
save_name db 120 dup(?)
struc_configmoo ends


struc_fontdata struc ; (sizeof=0x16A)
fontcolors db 16 dup(?)
field_10 dw ?
field_12 db ?
curfontalt db ?
fontalt0 db 16 dup(?)
fontalt1 db 16 dup(?)
fontalt2 db 16 dup(?)
field_44 dw ?
field_46 dw ?
space_w dw ?
char_w db 96 dup(?)
char_offs dw 96 dup(?)
struc_fontdata ends


struc_lbxgfx struc ; (sizeof=0x12)
w dw ?
h dw ?
frame dw ?
frames dw ?
frames2 dw ?
ehandle db ?
epage db ?
field_C dw ?
paloffs dw ?
indep db ?
format db ?
struc_lbxgfx ends


struc_auxbuf struc ; (sizeof=0x10)
w dw ?
h dw ?
field_4 dw ?
frame dw ?
field_8 dw ?
field_A dw ?
field_C dw ?
field_E dw ?
struc_auxbuf ends


; enum e_MOX_DEF
e_ST_FALSE  = 0
e_ST_TRUE  = 1
e_ST_UNDEFINED  = 0FFFFh

