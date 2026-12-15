; LIBRARY.BIN: one header sector, eight profile map sectors, packed 32-byte keys, six sectors per entry.
; Only the index occupies the game's PRG RAM, after pending saves are flushed.
.segment "RODATA"
filename: .byte "LIBRARY BIN"
magic: .byte "N8L2"
.segment "CODE"
next_sector:
    inc sd_lba
    bne @end
    inc sd_lba+1
    bne @end
    inc sd_lba+2
    bne @end
    inc sd_lba+3
@end:
    rts

load_library:
    jsr abrir_edfc
    jcs @bad
    setptr nombre, filename
    jsr dir_buscar
    jcs @bad
    jsr arch_abrir
    jsr arch_contiguo
    jcs @bad
    jsr arch_leer
    jcs @bad
    ldx #3
:   lda sector,x
    cmp magic,x
    jne @bad
    dex
    bpl :-
    copy total, sector+4
    lda total+1
    cmp #8
    jcs @bad
    cmp #7
    bne :+
    lda total
    cmp #$c1
    jcs @bad
:   lda sector+6
    jeq @bad
    sta folders
    lda total+1
    bne :+
    lda folders
    cmp total
    jcs @bad
:   lda sector+7
    jeq @bad
    cmp #125
    jcs @bad
    sta needed
    ; Require ceil(total/16) key sectors and exactly six sectors per record.
    copy value, total
    clc
    lda value
    adc #15
    sta value
    bcc :+
    inc value+1
:   .repeat 4
    lsr value+1
    ror value
    .endrepeat
    lda value
    cmp needed
    jne @bad
    copy current, total
    jsr record_offset
    clc
    lda needed
    adc #9
    adc value
    sta value
    bcc :+
    inc value+1
:   asl value
    rol value+1
    lda arch_tam
    ora arch_tam+3
    jne @bad
    cmp16 arch_tam+1, value
    jne @bad
    jsr banco_marca
    ldx #3
:   lda sector+8,x
    cmp PROFILE,x
    bne @reset
    dex
    bpl :-
    lda PROFILE+4
    cmp #'N'
    bne @reset
    lda PROFILE+5
    cmp #'8'
    beq @existing
@reset:
    lda #0
    tax
:   sta PROFILE,x
    inx
    bne :-
    ldx #3
:   lda sector+8,x
    sta PROFILE,x
    dex
    bpl :-
    lda #'N'
    sta PROFILE+4
    lda #'8'
    sta PROFILE+5
@existing:
    ldx #247
@copy:
    lda STARS,x
    sta favs,x
    dex
    cpx #$ff
    bne @copy
    copia4 sd_lba, arch_lba
    ; Bank 8's overlay window is idle during browsing. Game overlays
    ; replace this lookup table only after the last selection is recorded.
    setptr sd_ptr, SLOTS
@map:
    jsr next_sector
    jsr sd_leer_sector
    jcs @bad
    inc sd_ptr+1
    inc sd_ptr+1
    lda sd_ptr+1
    cmp #$80
    bne @map
    zero16 LAST
    zero16 index
    lda folders
    sta index
@restore:
    jsr profile_slot
    bcs @bad
    cmp16 slot, LAST_SLOT
    bne :+
    copy LAST, index
:   inc16 index
    cmp16 index, total
    bcc @restore
    setptr sd_ptr, $6000
    lda #0
    sta i
@read:
    jsr next_sector
    lda #129
    sta REG_SEL
    lda i
    sta REG_DAT
    jsr sd_leer_sector
    bcs @bad
    inc sd_ptr+1
    inc sd_ptr+1
    lda sd_ptr+1
    cmp #$80
    bne :+
    inc i
    lda #$60
    sta sd_ptr+1
:   dec needed
    bne @read
    jsr next_sector
    copia4 base, sd_lba
    clc
    rts
@bad:
    sec
    rts

; index -> bank and pointer. 256 entries per 8 KiB bank.
lookup:
    lda #129
    sta REG_SEL
    lda index+1
    sta REG_DAT
    lda index
    lsr
    lsr
    lsr
    ora #$60
    sta entry+1
    lda index
    asl
    asl
    asl
    asl
    asl
    sta entry
    rts

; index -> slot, with bank 8 selected. Only game IDs have a valid slot.
profile_slot:
    lda index
    asl
    sta slot_ptr
    lda index+1
    rol
    ora #>SLOTS
    sta slot_ptr+1
    ldy #0
    lda (slot_ptr),y
    sta slot
    iny
    lda (slot_ptr),y
    sta slot+1
    ora slot
    beq @bad
    lda slot+1
    cmp #7
    bcc @done
    bne @bad
    lda slot
    cmp #$c0
@done:
    rts
@bad:
    sec
    rts

star_bit:
    jsr banco_marca
    jsr profile_slot
    lda slot+1
    sta j
    lda slot
    lsr j
    ror
    lsr j
    ror
    lsr j
    ror
    tay
    lda slot
    and #7
    tax
    lda masks,x
    rts

toggle:
    jsr banco_marca
    copy index, current
    jsr star_bit
    eor favs,y
    sta favs,y
    sta STARS,y
    rts

rebuild:
    zero16 position
    zero16 count
    setptr result, matches
    setptr tail, matches_end
    lda #0
    sta index+1
    lda folders
    ldx tab
    cpx #FILES
    bne :+
    lda #1
:   sta index
@scan:
    lda tab
    jeq @keep
    cmp #FAVS
    bne @other
    jsr star_bit
    and favs,y
    bne @keep
    jmp @skip
@other:
    jsr lookup
    lda tab
    cmp #FILES
    bne @find
    ldy #0
    lda (entry),y
    cmp folder
    beq @keep
    bne @skip
@find:
    lda qlen
    beq @keep
    ; Match a contiguous substring of the condensed title, ignoring punctuation.
    ldy #1
@try:
    sty i
    ldx #0
@next:
    lda (entry),y
    beq @skip
    cmp query,x
    bne @different
    inx
    cpx qlen
    beq @matched
    iny
    cpy #32
    bcc @next
    bcs @miss
@different:
    ; A numeric suffix may skip letters, e.g. MARIO3 -> MARIOBROS3.
    cpx #0
    beq @miss
    cmp #'A'
    bcc @miss
    lda query,x
    cmp #'A'
    bcs @miss
    iny
    cpy #32
    bcc @next
@miss:
    ldy i
    iny
    cpy #32
    bcc @try
    bcs @skip
@matched:
    ; Titles starting with the query go first. Grow other hits backwards
    ; from the end of the same buffer, then append them in catalogue order.
    lda i
    cmp #1
    beq @keep
    sec
    lda tail
    sbc #2
    sta tail
    bcs :+
    dec tail+1
:   ldy #0
    lda index
    sta (tail),y
    iny
    lda index+1
    sta (tail),y
    jmp @count
@keep:
    ldy #0
    lda index
    sta (result),y
    iny
    lda index+1
    sta (result),y
    inc16 result
    inc16 result
@count:
    inc16 count
@skip:
    inc16 index
    cmp16 index, total
    jcc @scan
    ; Swap from the ends inward. In a nearly full catalogue the output
    ; overlaps the reversed hits, so simply copying would lose entries.
    setptr entry, matches_end
@append:
    cmp16 entry, tail
    beq @done
    cmp16 result, entry
    bcs @done
    sec
    lda entry
    sbc #2
    sta entry
    bcs :+
    dec entry+1
:   ldy #1
:   lda (result),y
    tax
    lda (entry),y
    sta (result),y
    txa
    sta (entry),y
    dey
    bpl :-
    inc16 result
    inc16 result
    jmp @append
@done:
    rts

; position -> current
pick:
    lda position
    asl
    sta result
    lda position+1
    rol
    tax
    clc
    lda result
    adc #<matches
    sta result
    txa
    adc #>matches
    sta result+1
    ldy #0
    lda (result),y
    sta current
    iny
    lda (result),y
    sta current+1
    rts

select_last:
    jsr banco_marca
    copy current, LAST
    lda current
    ora current+1
    beq @none
    jmp locate
@none:
    rts
locate:
    copy index, current
    zero16 position
@loop:
    jsr pick
    cmp16 current, index
    beq @found
    inc16 position
    cmp16 position, count
    bcc @loop
    zero16 position
@found:
    rts

; Direct access only after checking that the catalogue is contiguous.
fetch:
    lda #6
    bne read_record
fetch_label:
    lda #1
read_record:
    sta needed
    jsr record_offset
    clc
    lda base
    adc value
    sta sd_lba
    lda base+1
    adc value+1
    sta sd_lba+1
    lda base+2
    adc #0
    sta sd_lba+2
    lda base+3
    adc #0
    sta sd_lba+3
    setptr sd_ptr, record
:   jsr sd_leer_sector
    jcs card_error
    jsr next_sector
    inc sd_ptr+1
    inc sd_ptr+1
    dec needed
    bne :-
    rts

; Resolve each original component against live FAT entries. Never use display
; names for launching or saving. dir_ent and the LFN are consumed by lanzar.
launch:
    lda #0
    sta PPUCTRL
    sta PPUMASK
    sta l_vista
    setptr ptr, record+160
    jsr dir_abrir_raiz
@component:
    ldy #0
@length:
    lda (ptr),y
    beq @end
    iny
    cpy #65
    bcc @length
    jmp missing
@end:
    sty i
    iny
    lda (ptr),y
    sta j
@scan:
    jsr dir_siguiente
    jcs missing
    ldy #11
    lda (dir_ent),y
    and #$10
    beq @file
    lda j
    beq @scan
    bne @name
@file:
    lda j
    bne @scan
    ldy #8
    lda (dir_ent),y
    cmp #'N'
    bne @scan
    iny
    lda (dir_ent),y
    cmp #'E'
    bne @scan
    iny
    lda (dir_ent),y
    cmp #'S'
    bne @scan
@name:
    ldy #0
    lda lfn_val
    beq @short
@long:
    lda lfn_buf,y
    cmp #'a'
    bcc :+
    cmp #'z'+1
    bcs :+
    and #$df
:   cmp (ptr),y
    bne @scan
    iny
    cpy i
    bcc @long
    cpy #64
    beq @match
    lda lfn_buf,y
    bne @scan
    beq @match
@short:
    ; FAT short name, padded to eight bytes plus extension.
    lda (ptr),y
    beq @padding
    cmp #'.'
    beq @padding
    cpy #8
    bcs @scan
    cmp (dir_ent),y
    bne @scan
    iny
    bne @short
@padding:
    cpy #8
    beq @match
    lda (dir_ent),y
    cmp #' '
    jne @scan
    iny
    bne @padding
@match:
    lda j
    beq @go
    jsr dir_abrir
    sec
    lda ptr
    adc i
    sta ptr
    bcc :+
    inc ptr+1
:   jmp @component
@go:
    jsr banco_marca
    copy index, current
    jsr profile_slot
    copy oldlast, LAST_SLOT
    copy LAST_SLOT, slot
    jsr lanzar
    jsr banco_marca
    copy LAST_SLOT, oldlast
    lda l_error
    jmp failed
missing:
    lda #18
    jmp failed

record_offset:
    copy value, current
    asl value
    rol value+1
    clc
    lda value
    adc current
    sta value
    lda value+1
    adc current+1
    sta value+1
    asl value
    rol value+1
    rts
