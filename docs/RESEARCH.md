# Research notes

Findings from disassembling *Catrap (USA)* (CRC32 `ADB96150`) and the
*SGB Enhanced 1.1* patch. All addresses are CPU addresses. Code in
`$4000-$7FFF` is in ROM bank 1 unless noted.

## Was there ever a battery save?

No. Nothing suggests one was planned and then removed.

- **Header:** cartridge type `$00` (ROM only) and RAM size `$00`. The game
  has no mapper, so it cannot reach cartridge RAM at all.
- **Code:** a sweep over the whole ROM for instructions that could reach
  cartridge RAM. That means 16-bit operands in `$A000-$BFFF`, writes to
  `$0000-$7FFF` (the MBC RAM-enable and bank registers) and `ld a,$0A`, the
  RAM-enable value. Each hit was checked in context. All of them were data
  read as code, or ordinary values such as tile numbers and timers.
- **Text:** the ROM's text is plain ASCII, and nothing in it mentions saving,
  continuing, backup, erasing or memory.

The game's coroutine-style code (`rst` calls followed by inline strings, and
calls followed by inline arguments) misaligns a linear disassembly. So each
candidate was re-read from a known instruction boundary.

### The "IN" and "OUT" strings

The EDIT menu has two loose strings, `IN` and `OUT`, next to `PUT PASSWORD`.
They look like a cut feature but aren't. The menu prints `IN` or `OUT` and
then runs straight on into the code that prints `PUT PASSWORD`, giving
**INPUT PASSWORD** and **OUTPUT PASSWORD** (`$2398` and `$239E` fall through
to `$23A3`). Edited levels were always meant to be kept as passwords.

The Japanese original (*Pitman*) was not examined.

## Where the game keeps its progress

Everything lives in work RAM and high RAM. RAM is cleared at power-on and
never cleared again; a new game simply starts from zeros.

| Address | Size | Contents |
| --- | --- | --- |
| `$D4F7-$D55A` | 100 | one byte per round, `1` = cleared |
| `$D55B` | 1 | number of cleared rounds |
| `$D976-$D9DA` | 101 | mirror of `$D4F7-$D55B` (see below) |
| `$FFA3` | 1 | current round, 0-99; the main menu shows it as PLAY *n*+1 |
| `$FFA5` | 1 | EDIT slot cursor, 0-4 |
| `$C6A3-$C747` | 165 | EDIT levels, 5 slots of 33 bytes (`$C6A3` + 33 × slot) |
| `$C111-` | | the editor's working copy of the level being edited |

### Routines

| Address | What it does |
| --- | --- |
| `$0150` | power-on: clears WRAM `$C000-$DFFF` |
| `$0173` | `call $026D`: clears HRAM `$FF8B-$FFFF` |
| `$026D` | fill `bc` bytes at `hl` with zero |
| `$0275` | copy `bc` bytes from `hl` to `de` |
| `$01A5` | VBlank handler: OAM DMA (HRAM), VRAM update queue at `$D3F7`; home bank only |
| `$0507` | title screen, waits for a button |
| `$053A` | **main menu entry**. Every path returns here. |
| `$14F2` | main menu cursor; returns 0-4 (PLAY, ROUND SELECT, INPUT, OUTPUT, EDIT) |
| `$0684` | **round cleared**: marks `$D4F7+round`, increments `$FFA3`, updates `$D55B`, then `jp $0510`, which runs into `$053A` |
| `$06AD` | counts cleared rounds 1-99 |
| `$06C8` | mirror check: if the count matches `$D55B`, copy progress to the mirror; otherwise restore it from the mirror |
| `$0C5C` | INPUT PASSWORD |
| `$0F4C-$0FCF` | password decoder: fills `$D4F7`, `$D55B`, the mirror and `$FFA3` |
| `$1142` | OUTPUT PASSWORD (encoder) |
| `$124E` | ROUND SELECT; sets `$FFA3` |
| `$1D72` | **EDIT menu entry**. Every EDIT action returns here. |
| `$1E48` | EDIT → COPY: copies 33 bytes between slots |
| `$223C` | stores the editor's level into its slot |
| `$23C1` | `hl = $C6A3 + 33 × a` |

Round 100 is special: it only unlocks once rounds 1-99 are all cleared
(`$0689`, `$1324`).

### The password

The password encodes which rounds are cleared, as 5-bit values shown with the
32-character alphabet at `$122E`. As read from the encoder at `$1142`:

- The first four values pack the run of cleared rounds from round 1, the last
  cleared round and a check value.
- Each further value holds 5 rounds between those two.
- Every value is XORed with the one before it before display (`$11C7`).

The decoder (`$0FD2`, `$0F4C`) checks these and rebuilds `$FFA3` from the
cleared rounds. Only the overall structure was traced, not every detail.
Since the save stores the round table itself, the patch doesn't need any of
this. It does mean the patch keeps one thing a password can't hold: the round
you chose in ROUND SELECT.

## Free space in the original ROM

The ROM is 32 KiB and almost full. A scan finds about 1.1 KiB in runs of
`$00`/`$FF`, but almost all of it is inside tile graphics (`$6000-$7FFF`),
which are copied to VRAM as they are. What is actually unused:

| Range | Bytes | Note |
| --- | --- | --- |
| `$0049-$004F`, `$0051-$0057`, `$0059-$005F` | 3 × 7 | after the `reti` STAT, timer and serial handlers |
| `$00C1-$00DF` | 31 | zeros after a data table at `$0061`; not proven unused |
| `$00E0-$00FF` | 32 | the SGB patch uses `$00E0-$00EF` |
| `$3E90-$3E96` | 7 | |

The save code is 317 bytes, so it had to go in an added ROM bank. MBC1 works
with a 32 KiB ROM, so the mapper alone wouldn't have needed the expansion; the
space did.

## The SGB Enhanced 1.1 patch

- Expands the ROM to 64 KiB and sets the header to MBC1 (`$147 = $01`,
  `$148 = $01`), with the SGB flags (`$146 = $03`, `$14B = $33`).
- Changes the entry point at `$0102` to jump to `$00E0`. That routine maps
  bank 2, calls `$4000` (SGB packets and border) and maps bank 1 again before
  jumping to the game's own entry at `$0150`.
- Its code and data fill bank 2 (`$8000-$BC07` in the file). Bank 3 is empty.
- It changes nothing else in banks 0 and 1, and it runs only at power-on.
