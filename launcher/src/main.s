; N8 launcher. The stock reset vector enters principal with RAM cleared.
.setcpu "6502"
.include "os.inc"
.macro jeq target
    bne *+5
    jmp target
.endmacro
.macro jne target
    beq *+5
    jmp target
.endmacro
.macro jcs target
    bcc *+5
    jmp target
.endmacro
.macro jcc target
    bcs *+5
    jmp target
.endmacro
.macro copia4 dst, src
    .repeat 4, n
    lda src+n
    sta dst+n
    .endrepeat
.endmacro
.import sd_iniciar, sd_leer_sector, fat_montar, ovl_localizar, ovl_ok
.import abrir_edfc, dir_abrir_raiz, dir_abrir, dir_siguiente, dir_buscar
.import arch_abrir, arch_contiguo, arch_lba, arch_tam, arch_leer, sector, lfn_val, lfn_buf
.import partida_pendiente, partida_hay_marca, banco_marca, fds_pend, lanzar, l_error
.importzp sd_lba, sd_ptr, nombre, dir_ent, l_vista
.export principal, nmi, opc_rst, vol_reg, opc_bits, idioma_cargado
.exportzp ptr, botones, nmis, antes, nuevos, fila_sub, filas_pend, sel_ant
.export ppu_dir, espacio, sin_scroll, cadena, txt_ptr
.export repetir, subir_filas, reencender, pintar_fijos, compon_ayuda, fila_roja, fila_info
.exportzp ready, tab, keyboard, preview, position, count, current, folder, qlen, key, error_code
.export query, matches, record

PLAY=0
FAVS=1
FIND=2
BROWSE=3
; Browse submenu IDs correspond to the rows in browse.py.
HUB=0
SHUFFLE=1
ALL_GAMES=2
OFFICIAL=3
LETTERS=4
GENRES=5
MULTI=6
MODS=7
FILES=8
INITIAL=9
GENRE=10
MENU_DATA=$6500
LETTER_COUNTS=MENU_DATA+384
.exportzp mode, hub_row, genre_row, letter
; NES only. After pending saves/disks have been processed the FDS patch list
; is idle. Battery bank 8, separate from save markers, cheats and overlays.
PROFILE=$6300
LAST_SLOT=PROFILE+6
SLOTS=$7000
STARS=PROFILE+8
HISTORY=PROFILE+256

.segment "ZEROPAGE"
ptr: .res 2
outptr: .res 2
entry: .res 2
botones: .res 1
antes: .res 1
nuevos: .res 1
nmis: .res 1
fila_sub: .res 1
filas_pend: .res 1
sel_ant: .res 1
ready: .res 1
tab: .res 1
keyboard: .res 1
preview: .res 1
position: .res 2
count: .res 2
current: .res 2
folder: .res 1
qlen: .res 1
key: .res 1
error_code: .res 1
total: .res 2
folders: .res 1
base: .res 4
needed: .res 1
index: .res 2
result: .res 2
tail: .res 2
i: .res 1
j: .res 1
row: .res 1
column: .res 1
value: .res 2
oldlast: .res 2

slot: .res 2
slot_ptr: .res 2
repeat: .res 1
held_rows: .res 1
official_end: .res 2
exact_end: .res 2
personal_end: .res 2
picks_end: .res 2
mode: .res 1
hub_row: .res 1
genre_row: .res 1
letter: .res 1
menu_row: .res 1
shuffle_log: .res 8
recall: .res 1
was_folder: .res 1
seed: .res 2
tick: .res 1
recent_count: .res 1
positions: .res 8
.segment "GRANDE"
screen: .res 1024
record: .res 3072
query: .res 12
favs: .res 248
recent_slots: .res 16
LAST:
recent_ids: .res 16
picks: .res 16
searches: .res 26
.segment "TRABAJO"
matches: .res 3968
matches_end:
.segment "RODATA"
vol_reg: .byte 4,4,4,4,4,4
opc_rst:
opc_bits:
idioma_cargado: .byte 0
.segment "IDIOMA"
.segment "OPCOVL"
.segment "CODE"
.macro setptr dst, addr
    lda #<(addr)
    sta dst
    lda #>(addr)
    sta dst+1
.endmacro
.macro copy dst, src
    lda src
    sta dst
    lda src+1
    sta dst+1
.endmacro
.macro zero16 dst
    lda #0
    sta dst
    sta dst+1
.endmacro
.macro inc16 dst
    inc dst
    bne :+
    inc dst+1
:
.endmacro
.macro cmp16 lhs, rhs
    lda lhs+1
    cmp rhs+1
    bne :+
    lda lhs
    cmp rhs
:
.endmacro

principal:
    ldx #$ff
    txs
    lda #0
    sta PPUCTRL
    sta PPUMASK
    sta ready
    sta tab
    sta keyboard
    sta preview
    sta folder
    sta mode
    sta hub_row
    sta genre_row
    sta letter
    sta key
    sta qlen
    sta recall
    sta searches
    sta searches+13
    sta error_code
    ldx #7
:   sta positions,x
    lda #$ff
    sta shuffle_log,x
    lda #0
    dex
    bpl :-
    lda #$ff
    sta antes
    sta seed+1
    jsr init_video
    jsr sd_iniciar
    jcs card_error
    jsr fat_montar
    jcs card_error
    jsr ovl_localizar
    lda ovl_ok
    jeq card_error
    jsr partida_pendiente
    jsr partida_hay_marca
    jcs save_error
    jsr fds_pend
    jcs save_error
    jsr load_library
    jcs library_error
    jsr rebuild
draw:
    jsr compose
    jsr present
    lda #1
    sta ready
wait:
    lda nmis
:   cmp nmis
    beq :-
    inc tick
    lda #1
    sta MANDO1
    lda #0
    sta MANDO1
    ldx #8
:   lda MANDO1
    and #3
    cmp #1
    rol botones
    dex
    bne :-
    lda antes
    eor #$ff
    and botones
    sta nuevos
    lda botones
    cmp antes
    beq @held
    sta antes
    lda #0
    sta held_rows
    lda #18
    sta repeat
    bne @act
@held:
    ; A tap deletes one character. Holding B clears the field and stays here.
    cmp #$40
    bne @repeat
    lda keyboard
    beq wait
    lda qlen
    beq wait
    dec repeat
    bne wait
    lda #0
    sta qlen
    sta key
    sta recall
    sta ready
    jsr rebuild
    jmp draw
@repeat:
    and #15
    beq wait
    dec repeat
    bne wait
    lda #5
    ldx held_rows
    cpx #5
    bcc @slow
    lda #2
    bne @rate
@slow:
    inc held_rows
@rate:
    sta repeat
    lda botones
    and #15
    sta nuevos
@act:
    lda nuevos
    beq wait
    lda #0
    sta ready
    lda error_code
    beq @normal
    jmp principal
@normal:
    lda keyboard
    jne type_key
    lda preview
    bne @tabs
    lda tab
    cmp #FIND
    beq @pages
    cmp #BROWSE
    bne @tabs
    lda mode
    beq @hub
    cmp #GENRES
    jeq menu_input
    cmp #LETTERS
    jeq letter_input
    cmp #SHUFFLE
    bne @pages
    lda nuevos
    and #12
    jne shuffle_again
    jmp @tabs
@hub:
    lda nuevos
    and #3
    jeq menu_input
    jmp @tabs
@pages:
    ; On the results list the horizontal arrows page in both directions.
    lda count+1
    bne @page
    lda count
    cmp #9
    bcc @same
@page:
    lda nuevos
    and #1
    jne next_page
    lda nuevos
    and #2
    jne prev_page
@tabs:
    lda nuevos
    and #3
    beq @same
    and #1
    beq :+
    lda tab
    clc
    adc #1
    jmp switch_tab
:   lda tab
    sec
    sbc #1
    jmp switch_tab
@same:
    lda nuevos
    and #$40
    jne back
    lda count
    ora count+1
    jeq draw
    lda botones
    cmp #$10
    bne @browse
    ; Start always refers to the focused row, even after a highlight-only move.
    lda current+1
    bne @launch
    lda current
    cmp folders
    jcc draw
@launch:
    jsr fetch_label
    jmp launch
@browse:
    copy oldlast, position
    lda nuevos
    and #8
    beq @down
    lda position
    ora position+1
    bne :+
    copy position, count
:   lda position
    bne :+
    dec position+1
:   dec position
    jmp moved
@down:
    lda nuevos
    and #4
    beq @choose
    inc16 position
    cmp16 position, count
    jcc moved
    zero16 position
    jmp moved
@choose:
    lda tab
    cmp #BROWSE
    bne @game
    lda current+1
    bne @game
    lda current
    cmp folders
    bcs @game
    lda botones
    cmp #$80
    jne draw
    lda current
    sta folder
    jsr rebuild
    jmp draw
@game:
    jsr card_view
    bne @card
    lda nuevos
    and #$20
    bne @card
    lda botones
    cmp #$80
    jne draw
    inc preview
    jmp draw
@card:
    lda nuevos
    and #$20
    beq :+
    jsr toggle
    lda tab
    cmp #FAVS
    jne draw
    lda #FAVS
    jmp switch_tab
:   lda botones
    cmp #$80
    jeq launch
    jmp draw

next_page:
    lda position
    and #$f8
    clc
    adc #8
    sta position
    bcc :+
    inc position+1
:   cmp16 position, count
    jcc draw
    zero16 position
    jmp draw

prev_page:
    lda position
    and #$f8
    sta position
    ora position+1
    bne :+
    copy position, count
:   lda position
    bne :+
    dec position+1
:   dec position
    lda position
    and #$f8
    sta position
    jmp draw

moved:
    jsr card_view
    jne draw
    ; Mixed file lists must update the button legend at folder boundaries.
    jsr is_folder
    lda #0
    rol
    sta was_folder
    jsr pick
    jsr is_folder
    lda #0
    rol
    cmp was_folder
    jne draw
    lda position+1
    cmp oldlast+1
    jne draw
    lda position
    eor oldlast
    and #$f8
    jne draw
    jmp move_highlight

edit_query:
    lda #0
    sta preview
    inc keyboard
    jmp draw

back:
    lda preview
    beq :+
    dec preview
    jmp draw
:   lda keyboard
    bne back_home
    lda tab
    cmp #FIND
    beq edit_query
    cmp #BROWSE
    bne back_home
    lda mode
    cmp #FILES
    jne browse_back
    lda folder
    jeq browse_back
    pha
    sta index
    lda #0
    sta index+1
    jsr lookup
    ldy #0
    lda (entry),y
    sta folder
    jsr rebuild
    pla
    sta current
    lda #0
    sta current+1
    jsr locate
    jmp draw
back_home:
    lda #0
    sta positions
    sta positions+1
    cmp tab
    bne switch_tab
    zero16 position
    jmp draw

; Save each tab's row before the shared match buffer is overwritten.
switch_tab:
    and #3
    pha
    lda tab
    asl
    tax
    lda position
    sta positions,x
    lda position+1
    sta positions+1,x
    pla
    sta tab
    lda #0
    sta preview
    sta keyboard
    jsr rebuild
    lda tab
    cmp #FIND
    bne :+
    inc keyboard
:   asl
    tax
    lda positions,x
    sta position
    lda positions+1,x
    sta position+1
    cmp16 position,count
    jcc draw
    copy position,count
    lda count
    ora count+1
    jeq draw
    lda position
    bne :+
    dec position+1
:   dec position
    jmp draw

; Nonzero for Play, a single favourite, or an explicit preview.
card_view:
    lda tab
    beq @yes
    cmp #BROWSE
    bne :+
    lda mode
    cmp #SHUFFLE
    beq @yes
    bne @preview
:   cmp #FAVS
    bne @preview
    lda count+1
    bne @preview
    lda count
    cmp #1
    beq @yes
@preview:
    lda preview
    rts
@yes:
    lda #1
    rts

; 9 x 4 keyboard. A adds a character, B erases, Start goes to hits.
type_key:
    lda nuevos
    and #$20
    beq @erase
    lda searches
    jeq draw
    ldx recall
    lda searches,x
    bne @recall
    ldx #0
@recall:
    lda searches,x
    sta qlen
    txa
    eor #13
    sta recall
    ldy #0
:   lda searches+1,x
    sta query,y
    inx
    iny
    cpy qlen
    bne :-
    jmp @results
@erase:   lda nuevos
    and #$40
    beq @start
    lda qlen
    jeq back
    dec qlen
    lda #0
    sta recall
    jmp @results
@start:
    lda nuevos
    and #$10
    beq @add
    lda count
    ora count+1
    jeq draw
    dec keyboard
    lda qlen
    jeq draw
    cmp searches
    bne @remember
    tax
:   dex
    lda query,x
    cmp searches+1,x
    bne @remember
    txa
    bne :-
    jmp draw
@remember:
    ldx #12
:   lda searches,x
    sta searches+13,x
    dex
    bpl :-
    lda qlen
    sta searches
    tax
:   dex
    lda query,x
    sta searches+1,x
    txa
    bne :-
    lda #13
    sta recall
    jmp draw
@add:
    lda nuevos
    and #$80
    beq @move
    ldy qlen
    cpy #12
    jcs draw
    ldx key
    lda keys,x
    sta query,y
    inc qlen
    lda #0
    sta recall
@results:
    jsr rebuild
    jmp draw
@move:
    lda key
    sta i
    ldx #3
:   lda nuevos
    and masks,x
    bne @step
    dex
    bpl :-
    jmp draw
@step:
    lda key
    clc
    adc deltas,x
    cmp #36
    bcc :+
    sbc #36
:   sta key
    ; Moving the keyboard cursor only changes two tiles, within one VBlank.
    lda nmis
:   cmp nmis
    beq :-
    ldx i
    jsr key_address
    jsr espacio
    ldx key
    jsr key_address
    lda #104
    sta PPUDATA
    jsr sin_scroll
    lda #1
    sta ready
    jmp wait

.segment "RODATA"
keys: .byte "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
deltas: .byte 1,35,9,27
masks: .byte 1,2,4,8,16,32,64,128
.segment "CODE"
.include "catalogue.s"
.include "video.s"
.include "browse.s"
