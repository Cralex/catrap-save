# Catrap (USA) Battery Save

A patch that adds battery-backed saving to *Catrap* (Game Boy, Asmik, 1990),
which originally saves only with passwords.

- Cleared rounds, the current round (PLAY *n* on the main menu) and all five
  EDIT-mode levels are saved automatically and loaded when you switch on.
- Passwords still work as before, both for progress and for edited levels.
- Works on its own or together with the **SGB Enhanced 1.1** patch.

## Patches

| File | Apply to |
| --- | --- |
| `patches/Catrap (USA) (Battery Save).bps` | the original ROM |
| `patches/Catrap (USA) (SGB Enhanced 1.1) (Battery Save).bps` | the ROM *after* applying the SGB Enhanced 1.1 patch |

BPS patches only apply to the exact file they were made for, so there is one
for each base. Both contain the same save code.

### Base ROMs

| ROM | CRC32 | SHA-1 |
| --- | --- | --- |
| Catrap (USA).gb | `ADB96150` | `171e4d54f22f8dc137d12828fcc2da9874c56970` |
| Catrap (USA) (SGB Enhanced 1.1).gb | `FE464E0D` | `96d86bfeae8701de38c99e7aaf4da14a91ae84b4` |

### Results

| ROM | CRC32 | SHA-1 |
| --- | --- | --- |
| Catrap (USA) (Battery Save).gb | `E483131C` | `5e7c9f82e12c514e122591beffaa285dd340396e` |
| Catrap (USA) (SGB Enhanced 1.1) (Battery Save).gb | `3AE73D38` | `99f5e86a5de547e1e45201d90da73fc5f31c73b9` |

## Usage

1. Apply the patch with any BPS patcher, such as
   [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/), Flips or beat.
   You can also use the included script:
   `python3 tools/bps.py "Catrap (USA).gb" "patches/Catrap (USA) (Battery Save).bps" out.gb`
2. Play. There is nothing to select: the game saves when you clear a round,
   enter a password, pick a round in ROUND SELECT, or return to the EDIT menu
   after editing or copying a level.

Notes:

- The game saves on the next visit to the main menu or EDIT menu. Switching
  off during a round keeps everything up to the last menu visit.
- Entering an older password replaces the saved progress with it, just as it
  replaces the progress in the game.
- The save file is 8 KiB (MBC1 + RAM + battery). Flash carts and emulators
  that support MBC1 saves will handle it.
- To start over, delete the save file (or, on a flash cart, its `.sav`).

## Building

Needs Python 3. Put `Catrap (USA).gb` and, optionally,
`Catrap (USA) (SGB Enhanced 1.1).bps` in `roms/` (git ignores that folder),
then:

```sh
python3 build.py
```

This assembles `src/battery.asm`, checks every byte it replaces, writes the
patches to `patches/` and the patched ROMs to `build/`.

## Testing

```sh
pip install pyboy
python3 tests/test_save.py
```

The tests run both ROMs in the [PyBoy](https://github.com/Baekalfen/PyBoy)
emulator. They clear round 1 for real, edit a level, switch off and on, and
damage the save to check the recovery. Further testing by hand was done in
another emulator. It has **not** been tested on real hardware or on a Super
Game Boy.

## Documentation

- [docs/RESEARCH.md](docs/RESEARCH.md): what the original game does. Whether
  a save feature existed in development (it didn't), where the game keeps its
  progress, and free space.
- [docs/TECHNICAL.md](docs/TECHNICAL.md): how the patch works. Hooks, bank
  switching, the save format and its safety.

## Repository layout

```
src/battery.asm      the patch, in SM83 assembly
build.py             builds the patches
tools/gbasm.py       small SM83 assembler used by build.py
tools/smdis.py       small SM83 disassembler, used for research
tools/bps.py         BPS patch reader and writer
tests/test_save.py   emulator tests
patches/             the released patches
docs/                research and technical notes
```

## Credits

- *Catrap* by Asmik (original: Y. Isokawa). This project contains no game
  code or data; the patches only hold the new code.
- The SGB Enhanced 1.1 patch is a separate work by another author and is not
  included here.
- Project by Cralex.
- Built with **Claude** (Anthropic's AI model, Claude Opus 5.5) in Claude
  Code. Cralex set the goals and the requirements (automatic saving, keeping
  passwords, saving edited levels, compatibility with the SGB patch) and tested
  the result in an emulator. Claude analysed the ROM, worked out the design,
  wrote the patch code, the build tools (assembler, disassembler and BPS
  writer), the tests and this documentation.

## License

The patch code, tools, patches and documentation in this repository are
released under the [MIT License](LICENSE). This does not cover *Catrap*
itself or the SGB Enhanced 1.1 patch, which belong to their respective
owners and are not included.
