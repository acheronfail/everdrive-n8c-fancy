; Tiles 116..255 hold either a cover or the results highlight font.
.segment "RODATA"
graphics: .incbin "ui.chr"
tabs: .byte "PLAYFAVSFINDFILES"
tab_x: .byte 6,12,18,24
palette: .byte 15,48,44,55
; Mirrors identify.KINDS. Shapes distinguish categories even on a monochrome CRT.
badges: .byte 30,31,97,103,107,110,111
badge_names:
    .byte "UNRECOGNISED","OFFICIAL    ","HACK        ","HOMEBREW    "
    .byte "TRANSLATION ","UNLICENSED  ","PROTOTYPE   "
.segment "CODE"
.macro put x0, y0, text
.local str
.pushseg
.segment "RODATA"
str: .byte text,0
.popseg
    setptr ptr, str
    setptr outptr, screen+(32*y0)+x0
    jsr print
.endmacro
.macro stamp x0, y0, tile
    lda #tile
    sta screen+32*y0+x0
.endmacro
badge:
    ldx record+504
    cpx #7
    bcc :+
    ldx #0
:   lda badges,x
    rts

print:
    ldy #0
:   lda (ptr),y
    beq :+
    sta (outptr),y
    iny
    bne :-
:   rts

nmi:
    inc nmis
    rti
ppu_dir:
    bit PPUSTATUS
    sta PPUADDR
    stx PPUADDR
    rts
sin_scroll:
    bit PPUSTATUS
    lda #0
    sta PPUSCROLL
    sta PPUSCROLL
    rts
espacio:
    lda #' '
    sta PPUDATA
    rts
; EEPROM overlay uses one fixed warning. Game Genie compatibility patches
; run at launch, but the optional upstream cheat UI is never entered.
txt_ptr:
    setptr ptr, warning
    rts
warning: .byte "RESET TO SAVE EEPROM",0
cadena:
    ldy #0
:   lda (ptr),y
    beq :+
    sta PPUDATA
    iny
    bne :-
:
repetir:
subir_filas:
reencender:
pintar_fijos:
compon_ayuda:
fila_roja:
fila_info:
    rts

init_video:
    lda #REG_ROJA
    sta REG_SEL
    lda #$ff
    sta REG_DAT
    ldx #REG_INFO
    stx REG_SEL
    sta REG_DAT
    lda #REG_CHR
    sta REG_SEL
    lda #0
    sta REG_DAT
    tax
    jsr ppu_dir
    setptr ptr, graphics
    ldx #7
    jsr upload
    ldy #0
:   lda (ptr),y
    sta PPUDATA
    iny
    cpy #64
    bne :-
    rts
upload:
    ldy #0
:   lda (ptr),y
    sta PPUDATA
    iny
    bne :-
    inc ptr+1
    dex
    bne upload
    rts

present:
    ; Disable rendering during VBlank before replacing the tile set.
    bit PPUSTATUS
:   bit PPUSTATUS
    bpl :-
    lda #0
    sta PPUCTRL
    sta PPUMASK
    lda column
    beq @plain
    lda #7
    ldx #$40
    jsr ppu_dir
    setptr ptr, record+512
    ldx #8
    jsr upload
    ldy #0
:   lda (ptr),y
    sta PPUDATA
    iny
    cpy #192
    bne :-
    setptr ptr, record+80
    jmp @pal
@plain:
    lda tab
    cmp #FIND
    bne @ui
    lda keyboard
    bne @ui
    lda #7
    ldx #$40
    jsr ppu_dir
    setptr ptr, graphics+116*16
    ldx #4
    jsr upload
@ui:
    setptr ptr, palette
@pal:
    lda #$3f
    ldx #0
    jsr ppu_dir
    ldy #0
:   lda (ptr),y
    sta PPUDATA
    iny
    cpy #4
    bne :+
    lda column
    beq @nametable
:   cpy #16
    bne :--
@nametable:
    lda #$20
    ldx #0
    jsr ppu_dir
    setptr ptr, screen
    ldx #4
    jsr upload
    bit PPUSTATUS
:   bit PPUSTATUS
    bpl :-
    jsr sin_scroll
    lda #$80
    sta PPUCTRL
    lda #10
    sta PPUMASK
    rts

clear:
    lda #0
    sta column
    tax
:   lda #32
    sta screen,x
    sta screen+256,x
    sta screen+512,x
    sta screen+768,x
    inx
    bne :-
    lda #0
    ldx #63
:   sta screen+960,x
    dex
    bpl :-
    ; Header and footer rails.
    ldx #27
    lda #96
:   sta screen+4*32+2,x
    sta screen+25*32+2,x
    dex
    bpl :-
    stamp 2,2,108
    stamp 3,2,109
    rts

compose:
    jsr clear
    ldx #0
@tabs:
    stx i
    lda tab_x,x
    tay
    txa
    asl
    asl
    tax
@label:
    lda tabs,x
    sta screen+64,y
    inx
    iny
    txa
    and #3
    bne @label
    ldx i
    inx
    cpx #4
    bne @tabs
    stamp 28,2,'S'
    ldx tab
    lda tab_x,x
    tay
    lda #27
    sta screen+63,y
    cpx #3
    ldx #4
    bcc @active
    inx
@active:
    lda screen+64,y
    sec
    sbc #'A'
    sta screen+64,y
    iny
    dex
    bne @active
    lda #28
    sta screen+64,y
    lda keyboard
    jne draw_keys
    lda count
    ora count+1
    jeq empty
    jsr pick
    lda tab
    cmp #FIND
    bne @files
    lda preview
    jeq draw_results
    jmp @game
@files:
    cmp #FILES
    bne @game
    lda preview
    jeq draw_dirs
    lda current+1
    bne @game
    lda current
    cmp folders
    bcs @game
    dec preview
    jmp draw_dirs
@game:
    jsr fetch
    inc column
    ldx #63
:   lda record+96,x
    sta screen+960,x
    dex
    bpl :-
    setptr outptr, screen+6*32+2
    ldx #116
@strip:
    ldy #0
:   txa
    sta (outptr),y
    inx
    beq @title
    iny
    cpy #10
    bne :-
    jsr next_row
    jmp @strip
@title:
    ldx #15
:   .repeat 4, r
    lda record+r*16,x
    sta screen+(8+r)*32+14,x
    .endrepeat
    lda record+64,x
    sta screen+12*32+14,x
    dex
    bpl :-
    copy index, current
    jsr star_bit
    and favs,y
    beq game_unstarred
    stamp 14,6,102
    put 16,6,"FAVOURITE"
    put 14,19,"SELECT - FAV"
    jmp game_action
game_unstarred:
    stamp 14,6,114
    put 16,6,"LIBRARY"
    put 14,19,"SELECT + FAV"
game_action:
    jsr badge
    sta screen+14*32+14
    txa
    asl
    asl
    sta i
    asl
    clc
    adc i
    tax
    ldy #0
:   lda badge_names,x
    sta screen+14*32+16,y
    inx
    iny
    cpy #12
    bne :-
    jsr banco_marca
    stamp 14,16,27
    stamp 15,16,29
    stamp 16,16,26
    stamp 23,16,26
    stamp 24,16,28
    cmp16 current, LAST
    bne @play
    ldx #5
:   lda replay,x
    sta screen+16*32+17,x
    dex
    bpl :-
    jmp @foot
@play:
    ldx #5
:   lda play,x
    sta screen+16*32+17,x
    dex
    bpl :-
@foot:
    stamp 2,22,98
    stamp 3,22,99
    put 5,22,"BROWSE"
    jsr counter
    put 2,27,"A PLAY"
    lda tab
    cmp #FIND
    beq game_search
    put 10,27,"B BACK"
    lda LAST
    ora LAST+1
    beq no_replay
    put 18,27,"START REPLAY"
    rts
no_replay:
    stamp 20,27,105
    stamp 21,27,106
    put 23,27,"TABS"
    rts
game_search:
    put 10,27,"B LIST  START EDIT"
    rts
play: .byte 26,15,11,0,24,26
replay: .byte 17,4,15,11,0,24

next_row:
    clc
    lda outptr
    adc #32
    sta outptr
    bcc :+
    inc outptr+1
:   rts

counter:
    copy value, position
    inc16 value
    setptr outptr, screen+22*32+19
    jsr number
    stamp 24,22,'/'
    copy value, count
    setptr outptr, screen+22*32+26
; Four digit decimal, right aligned.
number:
    ldy #3
@digit:
    lda #0
    ldx #16
:   asl value
    rol value+1
    rol
    cmp #10
    bcc @small
    sbc #10
    inc value
@small:
    dex
    bne :-
    ora #'0'
    sta (outptr),y
    lda value
    ora value+1
    beq @end
    dey
    bpl @digit
@end:
    rts

draw_dirs:
    stamp 2,6,100
    stamp 4,6,'/'
    lda folder
    sta current
    lda #0
    sta current+1
    jsr fetch_label
    ldx #23
:   lda record+480,x
    sta screen+6*32+5,x
    dex
    bpl :-
    copy oldlast, position
    lda position
    and #$f8
    sta position
    setptr outptr, screen+8*32+2
    lda #0
    sta row
@dir:
    jsr pick
    jsr fetch_label
    ldy #0
    cmp16 position, oldlast
    bne :+
    lda #104
    sta (outptr),y
:   iny
    lda current+1
    bne @file
    lda current
    cmp folders
    bcs @file
    lda #100
    bne @icon
@file:
    jsr badge
@icon:
    sta (outptr),y
    ldy #3
:   lda record+480-3,y
    sta (outptr),y
    iny
    cpy #27
    bcc :-
    jsr next_row
    jsr next_row
    inc16 position
    inc row
    lda row
    cmp #8
    beq @end
    cmp16 position, count
    bcc @dir
@end:
    copy position, oldlast
    jsr pick
    put 2,27,"A OPEN  B BACK  SELECT PAGE"
    rts

.segment "RODATA"
key_lo:
    .repeat 36, n
    .byte <($2000+(8+2*(n/9))*32+2+3*(n .mod 9))
    .endrepeat
key_hi:
    .repeat 36, n
    .byte >($2000+(8+2*(n/9))*32+2+3*(n .mod 9))
    .endrepeat
.segment "CODE"
key_address:
    txa
    tay
    lda key_hi,y
    ldx key_lo,y
    jmp ppu_dir

draw_query:
    stamp 2,6,101
    ldx #0
:   cpx qlen
    beq :+
    lda query,x
    sta screen+6*32+4,x
    inx
    bne :-
:   rts

draw_keys:
    put 4,6,"____________"
    jsr draw_query
    setptr outptr, screen+8*32+2
    ldx #0
@line:
    ldy #1
@char:
    lda keys,x
    sta (outptr),y
    cpx key
    bne :+
    dey
    lda #104
    sta (outptr),y
    iny
:   inx
    iny
    iny
    iny
    cpy #28
    bne @char
    jsr next_row
    jsr next_row
    cpx #36
    bne @line
    copy value, count
    setptr outptr, screen+6*32+18
    jsr number
    put 23,6,"MATCH"
    lda count+1
    bne plural
    lda count
    cmp #1
    beq show_line
plural:
    put 28,6,"ES"
show_line:
    ldx #27
    lda #96
:   sta screen+16*32+2,x
    dex
    bpl :-
    lda count
    ora count+1
    bne live_results
    put 10,19,"NO MATCHES"
    put 5,21,"TRY A SHORTER SEARCH"
    put 2,27,"A TYPE  B ERASE SELECT FILES"
    rts
live_results:
    lda qlen
    bne typing
    put 2,27,"A TYPE START VIEW SEL FILES"
    jmp suggestions
typing:
    put 2,27,"A TYPE  B ERASE  START VIEW"
suggestions:
    setptr outptr, screen+17*32+2
    lda #4
    sta row
    lda #$fc
    jmp result_rows

draw_results:
    jsr draw_query
    lda qlen
    bne :+
    put 4,6,"ALL GAMES"
:   jsr result_number
    stamp 24,6,'/'
    copy value, count
    setptr outptr, screen+6*32+26
    jsr number
    put 2,27,"A OPEN B EDIT"
    lda count+1
    bne @pages
    lda count
    cmp #9
    bcc result_fav
@pages:
    stamp 16,27,105
    stamp 17,27,106
    put 18,27,"PAGE"
result_fav:
    put 24,27,"SEL"
    stamp 28,27,102
    setptr outptr, screen+9*32+2
    lda #8
    sta row
    lda #$f8
    jsr result_rows
    lda position
    jsr result_address
    jmp highlight

; Draw four live suggestions or eight results. Read just the metadata
; sector for each, then restore the selection for A and Select.
result_rows:
    and position
    tax
    copy oldlast, position
    stx position
@line:
    jsr pick
    jsr fetch_label
    jsr result_title
    copy index, current
    jsr star_bit
    and favs,y
    beq :+
    lda #102
    ldy #27
    sta (outptr),y
:   jsr next_row
    jsr next_row
    inc16 position
    dec row
    beq @done
    cmp16 position, count
    bcc @line
@done:
    copy position, oldlast
    jmp pick

; Join the card's four padded lines, leaving out file extensions and
; preserving word breaks even when the previous line filled all 16 tiles.
result_title:
    jsr badge
    ldy #0
    sta (outptr),y
    ldx #0
    stx i
    ldy #2
@char:
    lda record,x
    cmp #' '
    beq @space
    lda i
    beq @letter
    iny
    lda #0
    sta i
@letter:
    cpy #26
    bcs @truncate
    lda record,x
    sta (outptr),y
    iny
    txa
    and #15
    cmp #15
    bne @next
@space:
    ; The screen was cleared to spaces. Advance when another word appears.
    lda #1
    sta i
@next:
    inx
    cpx #64
    bne @char
    rts
@truncate:
    lda #'.'
    ldy #23
    sta (outptr),y
    iny
    sta (outptr),y
    iny
    sta (outptr),y
@done:
    rts

result_number:
    ldx #3
    lda #' '
:   sta screen+6*32+19,x
    dex
    bpl :-
    copy value, position
    inc16 value
    setptr outptr, screen+6*32+19
    jmp number

; The eight rows start at (2,9) and are 64 bytes apart.
result_address:
    and #7
    tax
    lda result_lo,x
    sta outptr
    lda result_hi,x
    sta outptr+1
    rts
.segment "RODATA"
result_lo:
    .repeat 8,n
    .byte <(screen+(9+2*n)*32+2)
    .endrepeat
result_hi:
    .repeat 8,n
    .byte >(screen+(9+2*n)*32+2)
    .endrepeat
.segment "CODE"

highlight:
    lda #27
    ldx #28
    ldy #116-32
    bne recolour
unhighlight:
    lda #' '
    ldx #' '
    ldy #256-(116-32)
recolour:
    sty i
    ldy #1
    sta (outptr),y
    ldy #26
    txa
    sta (outptr),y
:   dey
    cpy #1
    beq :+
    lda (outptr),y
    clc
    adc i
    sta (outptr),y
    jmp :-
:   rts

; No SD reads or rendering blackout while moving within a page. Prepare
; both rows in RAM, then copy 27 + 27 + 4 tiles during one VBlank.
move_highlight:
    jsr pick
    jsr result_number
    lda oldlast
    jsr result_address
    jsr unhighlight
    lda position
    jsr result_address
    jsr highlight
    lda nmis
:   cmp nmis
    beq :-
    jsr send_result
    lda oldlast
    jsr result_address
    jsr send_result
    lda #$20
    ldx #6*32+19
    jsr ppu_dir
    ldx #0
:   lda screen+6*32+19,x
    sta PPUDATA
    inx
    cpx #4
    bne :-
    jsr sin_scroll
    lda #1
    sta ready
    jmp wait

send_result:
    sec
    lda outptr
    sbc #<screen
    tax
    lda outptr+1
    sbc #>screen
    clc
    adc #$20
    jsr ppu_dir
    ldy #0
:   lda (outptr),y
    sta PPUDATA
    iny
    cpy #27
    bne :-
    rts

empty:
    stamp 15,10,114
    put 9,13,"NO FAVOURITES"
    put 3,16,"PRESS SELECT ON A GAME"
    put 3,18,"TO ADD IT HERE."
    put 2,27,"B HOME"
    rts

save_error:
    lda #14
    bne failed
card_error:
    lda #7
    bne failed
library_error:
    lda #30
failed:
    ldx #0
    stx PPUCTRL
    stx PPUMASK
    sta error_code
    jsr init_video
    jsr clear
    put 2,9,"CANNOT CONTINUE"
    put 2,12,"ERROR"
    lda error_code
    sta value
    lda #0
    sta value+1
    setptr outptr, screen+12*32+8
    jsr number
    lda error_code
    cmp #30
    bne :+
    put 2,15,"CHECK EDFC/LIBRARY.BIN"
:   put 2,27,"PRESS A TO RETRY"
    jsr present
    lda #1
    sta ready
    jmp wait
