# N8 visual launcher

This experimental 6502 front end shares the upstream boot, storage, save and
game-loading routines. It builds a separate 56 KiB `launcher/build/OS.BIN`.
Use `just stock-menu` to compare the upstream menu.

## Local development

Run commands from the [repository root](../README.md). Set `PYTHON` to
override `/usr/bin/python3`. The emulator builds a private FAT32 image
and starts the CPU at the BIOS handoff. It uses dummy FPGA files and
simulates a reset when the game takes over. The package and install
commands always use the pinned release mappers. The original launcher
ran on an N8 clone. The updated search screens, classification and cover set have only
been tested in the emulator.

```sh
just menu
just screenshot right right a start down
just test
```

| Control | Action |
| --- | --- |
| Left / Right | Switch between Play, Favs, Find and Files |
| Up / Down | Browse covers or files, wrapping at either end |
| A | Open a directory or preview, then play the selected game |
| B | Go back |
| Select (Space) | Toggle a favourite on a game card or search result, or page through Files |
| Start (Enter) | Replay the last game from Play, Favs or Files |
| Find keyboard | Arrows choose a key, A types, B erases or exits, Start opens results, Select goes to Files |
| Find results | Up / Down move one row, Left / Right page, A opens the cover, B or Start edits the query |
| Find cover | A plays, B returns to the list, Start edits the query |
| F12 / Esc | Save `launcher/build/menu.png` or quit the window |

Find shows four matches while typing. Press Start to browse eight at a
time, or press it with a blank query to browse the entire library. Titles
beginning with the query come first. Within each group, official matches come first, then the remaining games. Each section is alphabetical.
The counter shows the highlighted game's position and the total number
of matches. The list remembers your place until the query changes or you
leave Find. The emulator test saves `launcher/build/search.png` and `launcher/build/results.png`.

The first launch shows Play. After a successful handoff the last game
appears first with Replay. Battery-backed RAM holds the favourites bitset,
last game and a catalogue fingerprint. The window stores only this 256-byte
profile in `launcher/build/profile.bin` on exit. Tests and screenshots start fresh.
N8L2 assigns slots in full-file SHA-256 order, starting at one. The
fingerprint covers the sorted checksums, including duplicate copies.
Moving or renaming games and replacing artwork preserve the profile.
Identical copies have separate slots ordered by filename and then path.
Reordering those copies can swap which copy has a favourite or replay.
Changing the ROM set or upgrading directly from N8L1 starts a new profile.

N8L2 stores 2,048 little-endian slot entries after the 512-byte header.
During browsing this table lives at $7000 in bank 8. It stays available
until an overlay takes over at launch. The key table starts at byte
4,608. Record byte 504 holds the badge number, as defined by
`identify.KINDS` and `video.s`. A filename can never award the check.
Always update the launcher and catalogue together.

## Artwork and indexing

The build uses a matching PNG next to the ROM, a converted cover from
`artwork/`, or a deterministic pixel label. The builder uses the same
category and release path as `just organise` for covers and both JSON
profiles, even before moving the ROM. Unknown releases use the current
filename. A unique basename can also match a bundled cover.
Reviewed label directions and explicit replacements for incorrect scans
take precedence over bundled files.
Keep ROMs and full-size scans in the ignored `games/` directory.

For a custom scan, put `Example.png` next to `Example.nes`. Check the
corresponding entry under `artwork/profiles/` for overrides. A true
`label` flag forces a replacement. The converter rotates counterclockwise,
crops using fractional bounds, then fits and sharpens at 80×112. Landscape
boxes can use `fit` set to `contain` with an optional `caption`. Use `edition` for a short variant badge.
`labels.json` selects an original illustration, palette and short text
for each generated label. A vertical bar separates lines.

Use `just gallery` to inspect the packed artwork. Run `just artwork`
to export the current library's covers into `artwork/` and `just check-art`
to compare them with the catalogue. Export updates matching files and
leaves unrelated covers in place. The card needs only the packed catalogue.

To optionally match box art
from the [Libretro NES collection](https://github.com/libretro-thumbnails/Nintendo_-_Nintendo_Entertainment_System),
download its public file index, preview the match count, then explicitly
request missing artwork. The importer never replaces a local PNG.

```sh
mkdir -p build
curl -fsSL 'https://api.github.com/repos/libretro-thumbnails/Nintendo_-_Nintendo_Entertainment_System/git/trees/master?recursive=1' -o build/index.json
python3 -I launcher/art.py games build/index.json
python3 -I launcher/art.py games build/index.json --download
```

Matching uses normalised titles and region hints. Check variants and hacks
by eye. Replace the corresponding PNG to correct a match. Keep the original PNGs local.

The converter scales covers to 80×112. Each 16×16 block selects one of four
NES background palettes, one shared with the UI. The 140 two-plane tiles
leave 116 tiles for text and controls. Each generated `.n8c` sits beside a
ROM symlink in `launcher/build/games/` and contains 16 palette bytes, 64 attribute
bytes and 2,240 tile bytes. Keep this generated directory separate from
the source collection. The firmware reads packed copies from a contiguous
`EDFC/LIBRARY.BIN` for predictable access.

Files is an indexed view of folders containing NES games. Rebuild after
changing the library. Each entry has a 32-byte key and six sectors of
metadata and graphics. Search matches the first 31 alphanumeric characters
of a title, with up to 12 input characters. A digit can skip intervening
letters, so `MARIO3` matches `MARIOBROS3`. Launch resolves the original path
against the FAT directory. The builder accepts ASCII paths up to 318
characters and rejects collisions in the first 64 characters of a name.
The current limit is 1,984 entries including up to 255 folders and the root.
Only NES games are indexed. The original settings, cheat selection,
disk and music screens remain in the upstream menu.
