; Catrap (USA) battery save patch
; ---------------------------------
; Saves cleared rounds, the current round and the five EDIT-mode levels to
; battery-backed cartridge RAM (MBC1, 8 KiB), and loads them at power-on.
; Passwords keep working; a level entered by password is saved like any other.
;
; Works on the plain ROM and on the SGB Enhanced 1.1 patch: the save code
; lives in ROM bank 3, which the SGB patch leaves empty, and the home-bank
; hooks avoid every byte the SGB patch changes ($00E0-$00EF, $0102-$0103,
; header).
;
; Game state that is saved (all in WRAM/HRAM):
;   $D4F7-$D55A  one byte per round 1-100, 1 = cleared
;   $D55B        number of cleared rounds (the game checks it against the table)
;   $FFA3        current round, shown as "PLAY n" on the main menu
;   $C6A3-$C747  EDIT mode slots 1-5, 33 bytes each
; The game also keeps a mirror of $D4F7-$D55B at $D976; loading fills both.

PROGRESS     equ $D4F7
PROGRESS_LEN equ 101
MIRROR       equ $D976
ROUND        equ $FFA3
EDIT         equ $C6A3
EDIT_LEN     equ 5*33

; Cartridge RAM layout: two identical copies, written one after the other, so
; switching off in the middle of a save always leaves one good copy.
;   +0  "CTRP", format version
;   +5  progress (101), round (1), edit slots (165)
;   +272 16-bit sum of bytes +0..+271, little endian
HDR_LEN      equ 5
DATA_LEN     equ PROGRESS_LEN+1+EDIT_LEN
SUM_LEN      equ HDR_LEN+DATA_LEN
COPY1        equ $A000
COPY2        equ $A200

SAVE_BANK    equ 3

; Game routines and hook targets (home bank, safe to call from bank 3)
FILL_ZERO    equ $026D          ; hl=dest, bc=count: zero memory

; ---------------------------------------------------------------- home bank
; Unused bytes after the one-instruction interrupt handlers at $48/$50/$58.
        org $0049
stub_boot:
        push hl
        ld hl,boot_fn
        jp far
        org $0051
stub_menu:
        push hl
        ld hl,menu_fn
        jp far
        org $0059
stub_edit:
        push hl
        ld hl,edit_fn
        jp far

; Free bytes after the SGB patch's boot routine ($00E0-$00EF).
; far: map bank 3, jump to hl. Bank 3 code returns with "jp far_ret", which
; maps bank 1 back and restores the af and hl the hook site had.
        org $00F0
far:
        push af
        ld a,SAVE_BANK
        ld ($2000),a
        jp hl
far_ret:
        ld a,1
        ld ($2000),a
        pop af
        pop hl
        ret

; Hook 1, power-on: the call that clears HRAM ($FF8B-$FFFF).
        org $0173
        call stub_boot

; Hook 2, main menu entry. Every round clear, password entry and return from
; EDIT mode comes through here. Replaces "ld a,$00 / ldh ($fffb),a".
        org $053A
        call stub_menu
        xor a

; Hook 3, EDIT menu entry. Every edit, copy and edit-password action comes
; back through here. Replaces "ld a,$01 / ldh ($ff9e),a".
        org $1D72
        call stub_edit
        nop

; ------------------------------------------------------------------ bank 3
; Mapped at $4000-$7FFF. Interrupts can stay on: the VBlank handler uses only
; home-bank code, and the other handlers are a bare reti.
        org $4000
        db "Catrap battery save 1.0", 0

; Power-on: do the HRAM clear we replaced, then load the save.
; The game continues with a=0 (Z set), bc=0, hl=0, as after FILL_ZERO.
boot_fn:
        push de
        ld hl,$FF8B
        ld bc,$0075
        call FILL_ZERO
        call load
        pop de
        pop af                  ; drop the hook's saved af and hl
        pop hl
        ld hl,0
        push hl
        xor a
        push af
        ld b,a
        ld c,a
        jp far_ret

; Main menu: save if anything changed, then do "xor a / ldh ($fffb),a".
menu_fn:
        push bc
        push de
        call sync
        pop de
        pop bc
        xor a
        ldh ($FFFB),a
        jp far_ret

; EDIT menu: save if anything changed, then do "ld a,1 / ldh ($ff9e),a".
edit_fn:
        push bc
        push de
        call sync
        pop de
        pop bc
        ld a,1
        ldh ($FF9E),a
        jp far_ret

; Load the first valid copy into WRAM. Leaves WRAM alone if neither is valid.
load:
        call sram_on
        ld hl,COPY1
        call verify
        jr z,.ok
        ld hl,COPY2
        call verify
        jr nz,.done
.ok:
        ld de,HDR_LEN
        add hl,de
        ld de,PROGRESS
        ld b,PROGRESS_LEN
        call copy_hl_de
        ld a,(hl+)
        cp 100
        jr c,.round_ok
        xor a
.round_ok:
        ldh ($FFA3),a
        ld de,EDIT
        ld b,EDIT_LEN
        call copy_hl_de
        ld hl,PROGRESS
        ld de,MIRROR
        ld b,PROGRESS_LEN
        call copy_hl_de
.done:
        jp sram_off

; Write both copies unless copy 1 is valid and already matches WRAM.
sync:
        call sram_on
        ld hl,COPY1
        call verify
        jr nz,.write
        ld hl,COPY1+HDR_LEN
        ld de,PROGRESS
        ld b,PROGRESS_LEN
        call compare
        jr nz,.write
        ldh a,($FFA3)
        cp (hl)
        jr nz,.write
        inc hl
        ld de,EDIT
        ld b,EDIT_LEN
        call compare
        jr z,.done
.write:
        ld hl,COPY1
        call write_copy
        ld hl,COPY2
        call write_copy
.done:
        jp sram_off

; hl = copy base. Writes header and data, then the sum last.
write_copy:
        push hl
        ld de,magic
        ld b,HDR_LEN
        call copy_de_hl
        ld de,PROGRESS
        ld b,PROGRESS_LEN
        call copy_de_hl
        ldh a,($FFA3)
        ld (hl+),a
        ld de,EDIT
        ld b,EDIT_LEN
        call copy_de_hl
        pop hl
        push hl
        call checksum
        ld a,e
        ld (hl+),a
        ld (hl),d
        pop hl
        ret

; hl = copy base. Returns Z if header and sum are good; hl is kept.
verify:
        push hl
        ld de,magic
        ld b,HDR_LEN
.hdr:
        ld a,(de)
        cp (hl)
        jr nz,.out
        inc de
        inc hl
        dec b
        jr nz,.hdr
        pop hl
        push hl
        call checksum
        ld a,(hl+)
        cp e
        jr nz,.out
        ld a,(hl)
        cp d
.out:
        pop hl
        ret

; de = 16-bit sum of SUM_LEN bytes from hl; hl ends just past them.
checksum:
        ld de,0
        ld bc,SUM_LEN
.loop:
        ld a,(hl+)
        add a,e
        ld e,a
        jr nc,.nc
        inc d
.nc:
        dec bc
        ld a,b
        or c
        jr nz,.loop
        ret

; Copy b bytes (hl) -> (de).
copy_hl_de:
        ld a,(hl+)
        ld (de),a
        inc de
        dec b
        jr nz,copy_hl_de
        ret

; Copy b bytes (de) -> (hl).
copy_de_hl:
        ld a,(de)
        inc de
        ld (hl+),a
        dec b
        jr nz,copy_de_hl
        ret

; Compare b bytes at (hl) and (de). Z if equal; hl and de end past them.
compare:
        ld a,(de)
        cp (hl)
        ret nz
        inc de
        inc hl
        dec b
        jr nz,compare
        ret

sram_on:
        ld a,$0A
        ld ($0000),a
        ret

sram_off:
        xor a
        ld ($0000),a
        ret

magic:
        db "CTRP", 1
