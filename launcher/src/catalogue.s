; LIBRARY.BIN: one header sector, eight profile map sectors, packed 32-byte keys, six sectors per entry.
; Only the index occupies the game's PRG RAM, after pending saves are flushed.
.segment "RODATA"
filename: .byte "LIBRARY BIN"
magic: .byte "N8L3"
numeral: .byte "  IIIVVVVI"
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
    copy official_end,sector+28
    lda official_end+1
    bne @valid_end
    lda official_end
    cmp folders
    jcc @bad
@valid_end:
    cmp16 official_end,total
    bcc :+
    jne @bad
:   jsr banco_marca
    ; The FDS working area is idle throughout NES menu browsing.
    ldx #0
:   lda sector+64,x
    sta MENU_DATA,x
    lda sector+256,x
    sta MENU_DATA+192,x
    inx
    cpx #192
    bne :-
    ldx #53
:   lda sector+448,x
    sta LETTER_COUNTS,x
    dex
    bpl :-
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
    ; The header carries the eight suggested record IDs. Never accept a
    ; previous history extension unless it agrees with the replay slot.
    ldx #15
:   lda sector+12,x
    sta picks,x
    lda HISTORY,x
    sta recent_slots,x
    lda #0
    sta recent_ids,x
    dex
    bpl :-
    cmp16 recent_slots,LAST_SLOT
    bne @fresh
    ora LAST_SLOT+1
    bne @ready
@fresh:
    copy recent_slots,LAST_SLOT
    lda #0
    ldx #13
:   sta recent_slots+2,x
    dex
    bpl :-
@ready:
    zero16 index
    lda folders
    sta index
@restore:
    jsr profile_slot
    jcs @bad
    ldx #14
@resolve:
    lda slot
    cmp recent_slots,x
    bne @next
    lda slot+1
    cmp recent_slots+1,x
    bne @next
    lda index
    sta recent_ids,x
    lda index+1
    sta recent_ids+1,x
    jmp :+
@next:
    dex
    dex
    bpl @resolve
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
    and #7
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
    lda tab
    jeq play_list
    setptr exact_end, matches
    setptr personal_end, matches
    setptr picks_end, matches
    setptr result, matches
    setptr tail, matches_end
    lda #0
    sta index+1
    lda folders
    ldx tab
    sta index
    cpx #BROWSE
    bne @scan
    lda mode
    cmp #FILES
    bne :+
    lda #1
    sta index
:   jsr menu_active
    beq @scan
    rts
@scan:
    lda tab
    cmp #FAVS
    bne @other
    jsr star_bit
    and favs,y
    jne @keep
    jmp @skip
@other:
    lda tab
    cmp #BROWSE
    bne @find
    jsr browse_match
    jcs @keep
    jmp @skip
@find:
    jsr lookup
    lda qlen
    jeq @keep
    cmp #2
    bcc @literal
    ; Match complete initials or the same initials followed by sequel digits.
    ldx #0
    ldy #1
@initial:
    lda (entry),y
    beq @end_alias
    bpl @advance
    and #$7f
    cmp #10
    bcs :+
    ora #'0'
:   cpx qlen
    bcc @compare
    ; TMNT also finds TMNT2 and TMNT3, after exact title and alias hits.
    cmp #'9'+1
    bcs @literal
    lda #1
    sta i
    jmp @word
@compare:
    cmp query,x
    bne @literal
    inx
@advance:
    iny
    cpy #32
    bcc @initial
@end_alias:
    cpx qlen
    jeq @exact
@literal:
    ldy #1
@try:
    sty i
    ldx #0
@next:
    lda (entry),y
    jeq @skip
    and #$7f
    cmp #10
    bcs :+
    ; Accept both ZELDA2 and ZELDAII for a marked sequel number.
    ora #'0'
    cmp query,x
    beq @equal
    and #$0f
    stx j
    tax
    lda numeral,x
    ldx j
:   cmp query,x
    bne @different
@equal:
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
    jmp @skip
@matched:
    lda i
    cmp #1
    bne @word
    iny
    cpy #32
    beq @exact
    lda (entry),y
    beq @exact
@word:
    ldy i
    lda (entry),y
    sta row
    jsr star_bit
    and favs,y
    bne @promote
    ldx #14
@recent:
    lda recent_ids,x
    cmp index
    bne :+
    lda recent_ids+1,x
    cmp index+1
    beq @promote
:   dex
    dex
    bpl @recent
    cmp16 index,official_end
    jcs @other_hits
    lda row
    bmi @word_match
    jmp @other_hits
@word_match:
    lda qlen
    cmp #3
    jcc @keep
    ldx #14
@featured:
    lda picks,x
    cmp index
    bne :+
    lda picks+1,x
    cmp index+1
    beq @pick
:   dex
    dex
    bpl @featured
    jmp @keep

    ; Stable insertion for the three short priority groups. Each pair
    ; of pointers bounds the next group in the same match buffer.
@exact:
    copy ptr,exact_end
    inc16 exact_end
    inc16 exact_end
    jmp @grow_personal
@promote:
    copy ptr,personal_end
@grow_personal:
    inc16 personal_end
    inc16 personal_end
    jmp @grow_picks
@pick:
    copy ptr,picks_end
@grow_picks:
    inc16 picks_end
    inc16 picks_end
    copy value,index
@insert:
    cmp16 ptr,result
    beq @last
    ldy #1
:   lda (ptr),y
    tax
    lda value,y
    sta (ptr),y
    txa
    sta value,y
    dey
    bpl :-
    inc16 ptr
    inc16 ptr
    jmp @insert
@last:
    ldy #0
    lda value
    sta (result),y
    iny
    lda value+1
    jmp @stored
@other_hits:
    ; Other hits grow backwards and are appended in catalogue order.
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
@stored:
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

; Play puts recent games first and fills unused rows with distinct picks.
play_list:
    ldx #0
    ldy #0
@loop:
    cpx #16
    bne @id
    lda count
    sta recent_count
@id:
    ; recent_ids and picks are two consecutive arrays of eight IDs.
    lda recent_ids,x
    sta index
    lda recent_ids+1,x
    sta index+1
    bne @check
    lda index
    cmp folders
    bcc @skip
@check:
    cmp16 index,total
    bcs @skip
    ldy #0
@seen:
    cpy count
    beq @add
    tya
    asl
    tay
    lda matches,y
    cmp index
    bne @miss
    lda matches+1,y
    cmp index+1
    beq @skip
@miss:
    tya
    lsr
    tay
    iny
    bne @seen
@add:
    tya
    asl
    tay
    lda index
    sta matches,y
    lda index+1
    sta matches+1,y
    inc count
    lda count
    cmp #8
    bne @skip
    cpx #16
    bcs @done
    sta recent_count
    rts
@skip:
    inx
    inx
    cpx #32
    bcc @loop
@done:
    lda count
    jeq library_error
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
    setptr sd_ptr,record
read_sectors:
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
    ; Move this slot to the front. Keep the old order for launch failure.
    ldx #0
@find:
    lda recent_slots,x
    cmp slot
    bne @advance
    lda recent_slots+1,x
    cmp slot+1
    beq @shift
@advance:
    inx
    inx
    cpx #14
    bcc @find
@shift:
    txa
    beq @save
    lda recent_slots-1,x
    sta HISTORY+1,x
    lda recent_slots-2,x
    sta HISTORY,x
    dex
    dex
    jmp @shift
@save:
    copy HISTORY,slot
    copy LAST_SLOT,slot
    jsr lanzar
    jsr banco_marca
    ldx #15
:   lda recent_slots,x
    sta HISTORY,x
    dex
    bpl :-
    copy LAST_SLOT,recent_slots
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
