# How the patch works

See [RESEARCH.md](RESEARCH.md) for the game's own memory map and routines.
The source is [src/battery.asm](../src/battery.asm).

## Cartridge

The header becomes MBC1 + RAM + battery (`$147 = $03`), 64 KiB ROM
(`$148 = $01`) and 8 KiB RAM (`$149 = $02`), with both checksums recomputed.
For the plain ROM, banks 2 and 3 are added; bank 2 stays empty (`$FF`). With
the SGB patch, bank 2 holds the SGB code, as before. In both, the save code is
in **bank 3**, at file offset `$C000`.

MBC1 starts with bank 1 mapped at `$4000`, so the original code runs
unchanged. The game never writes to ROM addresses itself; the SGB patch
already relies on that.

## Changes to banks 0 and 1

Nothing here overlaps the SGB patch (`$00E0-$00EF`, `$0102-$0103`, header).

| Address | Bytes | Was | Now |
| --- | --- | --- | --- |
| `$0049` | 7 | free | `stub_boot`: `push hl / ld hl,boot_fn / jp far` |
| `$0051` | 7 | free | `stub_menu`, same form |
| `$0059` | 7 | free | `stub_edit`, same form |
| `$00F0` | 15 | free | `far` and `far_ret` (below) |
| `$0173` | 3 | `call $026D` | `call stub_boot` |
| `$053A` | 4 | `ld a,$00 / ldh ($FFFB),a` | `call stub_menu / xor a` |
| `$1D72` | 4 | `ld a,$01 / ldh ($FF9E),a` | `call stub_edit / nop` |

### Calling into bank 3

```
far:      push af               ; stack: ret, hl, af
          ld a,3
          ld ($2000),a          ; map bank 3
          jp hl                 ; hl = function, set by the stub
far_ret:  ld a,1
          ld ($2000),a          ; map bank 1 again
          pop af
          pop hl
          ret
```

A bank 3 function ends with `jp far_ret`. The hook site gets back its own
`af` and `hl`. A function that has to return other values swaps the saved ones
on the stack: `boot_fn` returns `a = 0`, `bc = 0` and `hl = 0`, which is what
`call $026D` would have left.

Bank 3 code calls only home-bank routines (`$026D`), never bank 1.

### Interrupts

Interrupts stay enabled while bank 3 is mapped. The VBlank handler (`$01A5`)
uses only home-bank code, HRAM and WRAM. The STAT, timer, serial and joypad
handlers are a single `reti`. At power-on the hook runs before interrupts are
enabled.

## The three hooks

**Power-on (`$0173`).** Clears HRAM as before, then loads the save: the first
valid copy goes to `$D4F7-$D55B`, `$FFA3` and `$C6A3-$C747`, and the round
table also goes to its mirror at `$D976`, so the game's own check at `$06C8`
accepts it. A round number of 100 or more is read as 0. If neither copy is
valid, RAM stays zeroed, as in the original.

**Main menu (`$053A`)** and **EDIT menu (`$1D72`).** Compare the game state
with copy 1. If copy 1 is invalid or different, write copy 1 and then copy 2.
Then run the instruction the hook replaced. Every path that changes the saved
state comes back through one of these two:

- clearing a round: `$0684` → `jp $0510` → `$053A`
- INPUT PASSWORD, ROUND SELECT, leaving the EDIT menu: back to `$053A`
- editing, COPY, edit-level passwords, playing an edited level: back to `$1D72`

Cartridge RAM is enabled only during a load or a sync, and only written when
something changed.

## Save format

Two copies, at `$A000` and `$A200` in cartridge RAM. The rest of the 8 KiB is
unused.

| Offset | Size | Contents |
| --- | --- | --- |
| `+$000` | 4 | `"CTRP"` |
| `+$004` | 1 | format version, `$01` |
| `+$005` | 101 | `$D4F7-$D55B`: round table and cleared count |
| `+$06A` | 1 | `$FFA3`: current round |
| `+$06B` | 165 | `$C6A3-$C747`: EDIT slots 1-5 |
| `+$110` | 2 | 16-bit sum of bytes `+$000-$10F`, little endian |

A copy is valid when the header matches and the sum is right. The sum is
written last, so a copy that was being written when the power went off is
invalid. Since copy 1 is always finished before copy 2 is started, at least
one valid copy survives a power cut at any point. A blank save (all `$FF` or `$00`)
fails the header check.

Loading tries copy 1, then copy 2. If copy 1 was bad, the next menu visit
rewrites both.

## Bank 3 layout

| Address | Contents |
| --- | --- |
| `$4000` | `"Catrap battery save 1.0"`, 0 |
| `$4018` | `boot_fn` |
| `$4033` | `menu_fn` |
| `$4040` | `edit_fn` |
| `$404E-$4137` | `load`, `sync`, `write_copy`, `verify`, `checksum`, copy and compare loops, RAM on/off |
| `$4138` | magic, `"CTRP"`, 1 |

317 bytes in all; the rest of the bank is free.

## Tools

No Game Boy assembler was installed when this was written, so the repository
has its own small tools in Python:

- `tools/gbasm.py`: a two-pass assembler. Its opcode table is generated from
  the disassembler, so whatever it assembles disassembles back to the same
  text. Supports labels, local `.labels`, `equ`, `db`, `dw` and `org`.
- `tools/smdis.py`: a linear SM83 disassembler.
- `tools/bps.py`: applies and creates BPS patches, with full CRC checks.

`build.py` refuses to patch if any hook site holds unexpected bytes, if a
"free" area isn't free, or if the base ROM or SGB result has the wrong CRC32.
It then checks that the patch it wrote rebuilds the same ROM.
