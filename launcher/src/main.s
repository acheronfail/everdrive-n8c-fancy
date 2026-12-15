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
FILES=3
; NES only. After pending saves/disks have been processed the FDS patch list
; is idle. Battery bank 8, separate from save markers, cheats and overlays.
PROFILE=$6300
LAST_SLOT=PROFILE+6
SLOTS=$7000
STARS=PROFILE+8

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
LAST: .res 2
slot: .res 2
slot_ptr: .res 2
repeat: .res 1
.segment "GRANDE"
screen: .res 1024
record: .res 3072
query: .res 12
favs: .res 248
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
    sta qlen
    sta error_code
    lda #$ff
    sta antes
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
    jsr select_last
draw:
    jsr compose
    jsr present
    lda #1
    sta ready
wait:
    lda nmis
:   cmp nmis
    beq :-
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
    lda #18
    sta repeat
    bne @act
@held:
    and #15
    beq wait
    dec repeat
    bne wait
    lda #5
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
    lda tab
    cmp #FIND
    bne @tabs
    lda preview
    bne @tabs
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
    inc tab
    jmp @tab
:   dec tab
@tab:
    lda tab
    and #3
    sta tab
    lda #0
    sta preview
    jsr rebuild
    lda tab
    cmp #FIND
    bne :+
    inc keyboard
:   lda tab
    jne draw
    jsr select_last
    jmp draw
@same:
    lda nuevos
    and #$40
    jne back
    lda botones
    cmp #$10
    bne @browse
    lda tab
    cmp #FIND
    bne :+
    jmp edit_query
:   jsr banco_marca
    copy current, LAST
    lda current+1
    bne @replay
    lda current
    cmp folders
    jcc draw
@replay:
    cmp16 current, total
    jcs draw
    jsr fetch
    jmp launch
@browse:
    lda count
    ora count+1
    jeq draw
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
    cmp #FILES
    bne @game
    lda nuevos
    and #$20
    beq @open
    lda preview
    bne @game
    ; Select advances to the next page in a folder.
    jmp next_page
@open:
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
    lda tab
    cmp #FILES
    beq @open_card
    cmp #FIND
    bne @card
@open_card:
    lda preview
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
    jsr rebuild
    jmp draw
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
    lda tab
    cmp #FIND
    jne draw
    lda preview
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
    bne @home
    lda tab
    cmp #FIND
    beq edit_query
    cmp #FILES
    bne @home
    lda folder
    beq @home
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
@home:
    lda #0
    sta tab
    sta keyboard
    jsr rebuild
    jsr select_last
    jmp draw

; 9 x 4 keyboard. A adds a character, B erases, Start goes to hits.
type_key:
    lda nuevos
    and #$20
    beq :+
    lda #FILES
    sta tab
    lda #0
    sta keyboard
    jsr rebuild
    jmp draw
:   lda nuevos
    and #$40
    beq @start
    lda qlen
    jeq back
    dec qlen
    jmp @results
@start:
    lda nuevos
    and #$10
    beq @add
    lda count
    ora count+1
    jeq draw
    dec keyboard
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
