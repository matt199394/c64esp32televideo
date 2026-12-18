; ---------------------------------------------------------------------------
; RAI Televideo - C64 PETSCII preview
;
; Shows a few Televideo pages in standard C64 text mode using only PETSCII
; character graphics (no bitmap, no custom charset).
;
; Build:  acme -f cbm -o build/televideo_petscii.prg televideo_petscii.asm
; Run:    x64sc -autostart build/televideo_petscii.prg
;
; Keys:
;   SPACE / N / CRSR RIGHT / CRSR DOWN / F7 : next page
;   P / CRSR LEFT / CRSR UP / F1           : previous page
;   1..6                                    : direct page (100,101,102,103,200,401)
;   Q                                       : quit (C64 reset to BASIC)
; ---------------------------------------------------------------------------

!cpu 6502

* = $0801
        !byte $0b,$08,$0a,$00,$9e      ; 10 SYS 2061
        !pet "2061"
        !byte 0,0,0

start
        ; Lowercase/uppercase charset at $1800, screen at $0400.
        lda #$17
        sta $d018
        lda #0
        sta $d020
        sta $d021
        sta $cc                 ; disable blinking cursor
        sta page_idx

        jsr show_page

main_loop
        jsr $ffe4               ; GETIN
        beq main_loop

        ; Next page
        cmp #32                 ; SPACE
        beq next_page
        cmp #29                 ; CRSR RIGHT
        beq next_page
        cmp #17                 ; CRSR DOWN
        beq next_page
        cmp #'n'
        beq next_page
        cmp #$88                ; F7
        beq next_page

        ; Previous page
        cmp #'p'
        beq prev_page
        cmp #157                ; SHIFT+CRSR LEFT
        beq prev_page
        cmp #145                ; SHIFT+CRSR UP
        beq prev_page
        cmp #$85                ; F1
        beq prev_page

        ; Quit
        cmp #'q'
        beq quit
        cmp #'Q'
        beq quit

        ; Direct page 1..NUM_PAGES
        cmp #'1'
        bcc main_loop
        cmp #('0' + NUM_PAGES + 1)
        bcs main_loop
        sec
        sbc #'1'
        sta page_idx
        jsr show_page
        jmp main_loop

next_page
        inc page_idx
        lda page_idx
        cmp #NUM_PAGES
        bcc .ok
        lda #0
        sta page_idx
.ok
        jsr show_page
        jmp main_loop

prev_page
        lda page_idx
        beq .wrap
        dec page_idx
        jmp .show
.wrap
        lda #NUM_PAGES - 1
        sta page_idx
.show
        jsr show_page
        jmp main_loop

quit
        lda #0
        sta $cc
        lda #$15                ; restore default uppercase/graphics charset
        sta $d018
        lda #0
        sta $d020
        lda #$0e               ; default light blue background
        sta $d021
        jmp $fce2               ; C64 reset (back to BASIC)

; ---------------------------------------------------------------------------
; show_page: copy page_idx's screen codes -> $0400 and colours -> $D800
; ---------------------------------------------------------------------------
show_page
        ldy page_idx
        lda page_bg,y
        sta $d021

        ; source = page screen data
        ldy page_idx
        lda page_screen_lo,y
        sta $fb
        lda page_screen_hi,y
        sta $fc
        lda #$00
        sta $fd
        lda #$04                ; destination $0400
        sta $fe
        jsr copy_1000

        ; source = page colour data
        ldy page_idx
        lda page_color_lo,y
        sta $fb
        lda page_color_hi,y
        sta $fc
        lda #$00
        sta $fd
        lda #$d8                ; destination $D800 (colour RAM)
        sta $fe
        jsr copy_1000
        rts

; ---------------------------------------------------------------------------
; copy_1000: copy 1000 bytes from ($fb) to ($fd)
; ---------------------------------------------------------------------------
copy_1000
        ldy #0
        ldx #3                  ; 3 * 256 = 768 bytes
.block
        lda ($fb),y
        sta ($fd),y
        iny
        bne .block
        inc $fc
        inc $fe
        dex
        bne .block

        ; remaining 232 bytes
        ldy #0
.tail
        lda ($fb),y
        sta ($fd),y
        iny
        cpy #232
        bne .tail
        rts

page_idx
        !byte 0

        !src "pages_data.inc"
