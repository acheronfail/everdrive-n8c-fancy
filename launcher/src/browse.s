; Browse shares the list, cover and match buffer with Find. Menu labels,
; counts and filters are compiled on the host, independent of FAT layout.
.segment "RODATA"
letters: .byte "#ABCDEFGHIJKLMNOPQRSTUVWXYZ"
steps: .byte 1,26,9,18
.segment "CODE"

menu_active:
    lda mode
    beq @yes
    cmp #GENRES
    beq @yes
    cmp #LETTERS
    beq @yes
    lda #0
    rts
@yes:
    lda #1
    rts

menu_input:
    lda nuevos
    and #$40
    beq @choose
    lda mode
    jne browse_back
    jmp back_home
@choose:
    ldx mode
    lda nuevos
    and #$90
    beq @move
    cpx #GENRES
    beq @genre
    lda hub_row
    clc
    adc #1
    jmp enter_mode
@genre:
    lda #GENRE
    jmp enter_mode
@move:
    lda nuevos
    and #12
    jeq draw
    ldy #0
    cpx #GENRES
    bne :+
    iny
:   lda nuevos
    and #8
    beq :+
    lda #$fe
:   sec
    adc hub_row,y
    and #7
    sta hub_row,y
    jmp draw

letter_input:
    lda nuevos
    and #$40
    jne browse_back
    lda nuevos
    and #$90
    beq @move
    lda #INITIAL
    jmp enter_mode
@move:
    ldx #3
:   lda nuevos
    and masks,x
    bne @step
    dex
    bpl :-
    jmp draw
@step:
    lda letter
    clc
    adc steps,x
    cmp #27
    bcc :+
    sbc #27
:   sta letter
    jmp draw

browse_back:
    lda mode
    cmp #GENRE
    bne :+
    lda #GENRES
    bne enter_mode
:   cmp #INITIAL
    bne :+
    lda #LETTERS
    bne enter_mode
:   lda #HUB
enter_mode:
    sta mode
    lda #0
    sta preview
    jsr rebuild
    lda mode
    cmp #SHUFFLE
    jne draw
    lda tick
    eor seed
    sta seed
    lda #$ad
    sta seed+1
shuffle_again:
    lda count
    ora count+1
    jeq draw
    ; A 16-bit Galois LFSR, reduced to the size of the official pool.
    ldx #11
@step:
    lsr seed+1
    ror seed
    bcc :+
    lda seed+1
    eor #$b4
    sta seed+1
:   dex
    bne @step
    lda seed+1
    and #7
    sta position+1
    lda seed
    sta position
@reduce:
    cmp16 position,count
    bcc @valid
    sec
    lda position
    sbc count
    sta position
    lda position+1
    sbc count+1
    sta position+1
    jmp @reduce
@valid:
    ; Avoid the previous four suggestions, or count-1 for small libraries.
    ldx #8
    lda count+1
    bne @check
    lda count
    cmp #5
    bcs @check
    sec
    sbc #1
    asl
    tax
    beq @save
@check:
    lda shuffle_log-2,x
    cmp position
    bne @next
    lda shuffle_log-1,x
    cmp position+1
    bne @next
    inc16 position
    jmp @reduce
@next:
    dex
    dex
    bne @check
@save:
    ldx #5
:   lda shuffle_log,x
    sta shuffle_log+2,x
    dex
    bpl :-
    copy shuffle_log,position
    jmp draw

; Carry set for matches only.
browse_match:
    lda mode
    cmp #ALL_GAMES
    beq @yes
    cmp #SHUFFLE
    bne :+
    lda official_end+1
    bne @official
    lda official_end
    cmp folders
    beq @yes
    bne @official
:   cmp #OFFICIAL
    bne @other
@official:
    cmp16 index,official_end
    bcc @yes
@no:
    clc
    rts
@yes:
    sec
    rts
@other:
    cmp #FILES
    bne @letter
    jsr lookup
    ldy #0
    lda (entry),y
    cmp folder
    beq @yes
    bne @no
@letter:
    cmp #INITIAL
    bne @tag
    jsr lookup
    ldy #1
    lda (entry),y
    and #$7f
    ldx letter
    bne :+
    cmp #'A'
    bcc @yes
    bcs @no
:   cmp letters,x
    beq @yes
    bne @no
@tag:
    jsr banco_marca
    jsr profile_slot
    ldy #1
    lda (slot_ptr),y
    ldx mode
    cpx #MULTI
    bne :+
    asl
    rts
:   and #$78
    lsr
    lsr
    lsr
    cpx #MODS
    bne :+
    cmp #9
    beq @yes
    bne @no
:   sec
    sbc #1
    cmp genre_row
    beq @yes
    bne @no

; The mode menu and the genre menu each have eight fixed-size rows.
draw_menu:
    put 2,27,"A OPEN  B BACK"
    jsr banco_marca
    lda mode
    cmp #LETTERS
    jeq draw_letters
    cmp #GENRES
    beq menu_genres
    put 2,6,"BROWSE"
    setptr ptr,MENU_DATA
    ldx hub_row
    jmp menu_rows
menu_genres:
    put 2,6,"BY GENRE"
    setptr ptr,MENU_DATA+192
    ldx genre_row
menu_rows:
    stx menu_row
    setptr outptr,screen+9*32+2
    lda #8
    sta row
@each:
    lda #100
    ldy #0
    sta (outptr),y
    inc outptr
    inc outptr
    ldy #23
:   lda (ptr),y
    sta (outptr),y
    dey
    bpl :-
    dec outptr
    dec outptr
    clc
    lda ptr
    adc #24
    sta ptr
    bcc :+
    inc ptr+1
:   jsr next_row
    jsr next_row
    dec row
    bne @each
    lda menu_row
    jsr result_address
    jmp highlight

draw_letters:
    put 2,6,"JUMP TO LETTER"
    setptr outptr,screen+10*32+2
    ldx #0
@line:
    ldy #1
@char:
    lda letters,x
    sta (outptr),y
    cpx letter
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
    .repeat 3
    jsr next_row
    .endrepeat
    cpx #27
    bne @line
    put 13,21,"GAMES"
    lda letter
    asl
    tax
    lda LETTER_COUNTS,x
    sta value
    lda LETTER_COUNTS+1,x
    sta value+1
    setptr outptr,screen+21*32+8
    jmp number

browse_header:
    lda mode
    cmp #FILES
    jeq draw_dirs
    lda mode
    cmp #MODS
    bne browse_title
    put 2,6,"HACKS + BREWS"
    jmp results_header
browse_title:
    cmp #INITIAL
    bne @name
    ldx letter
    lda letters,x
    sta screen+6*32+2
    jmp results_header
@name:
    jsr banco_marca
    ldx hub_row
    lda mode
    cmp #GENRE
    bne :+
    lda genre_row
    clc
    adc #8
    tax
:   setptr ptr,MENU_DATA
@offset:
    clc
    lda ptr
    adc #24
    sta ptr
    bcc :+
    inc ptr+1
:   dex
    bne @offset
    ldy #13
:   lda (ptr),y
    sta screen+6*32+2,y
    dey
    bpl :-
    jmp results_header
