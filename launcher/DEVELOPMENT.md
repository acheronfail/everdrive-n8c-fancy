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

## Controller guide

| Control | Action |
| --- | --- |
| Left / Right | Change tabs. Page through long lists in Find and Browse. |
| Up / Down | Move the selection. Hold to scroll faster. |
| Start (Enter) | Play the highlighted game immediately. On the keyboard, open the results. |
| A | Open a menu, folder or cover. On a cover, launch the game. |
| B | Go back. From Play, return to the first card. |
| Select (Space) | Toggle a favourite on a game. On the keyboard, recall searches. |
| F12 / Esc | Save `launcher/build/menu.png` or quit the emulator window. |

**Play** shows the last eight distinct launches, newest first. Suggested games fill
unused places. Down moves to the game named below the current cover. From
Play, Right opens Favs, Right twice opens Find, and Left opens Browse.

**Favs** shows a single favourite as a cover and multiple favourites as a list.
Select removes the current game and keeps the nearest remaining row selected.

**Find** uses A to type, B to erase and a held B to clear. Press B on an
empty field to go home. Select recalls the last two nonempty searches in
the current session. Start opens eight results per page, or all games for
an empty query. B returns from a cover to the list, then to the keyboard.
Try `SMB3`, `MM2`, `DD2` or `LOZ`. A Roman numeral at the end of a main title
can also match a digit, so both `ZELDA2` and `ZELDAII` find Zelda II.
Type `TMNT` to include numbered sequels, or `TMNT2` to find just the second game.
Exact titles and initials come first,
followed by favourites and recent games. For official word matches of at
least three characters, Play picks come before the other word matches.
Remaining hits follow in catalogue order.

**Browse** offers Surprise Me, All Games, Official, By Letter, By Genre,
Multiplayer, Hacks & Homebrew and File Browser. The letter grid uses #
for numbers. Surprise Me draws from official games, falling back to the
whole library if there are none. Up or Down shuffles and avoids up to
four previous suggestions. Multiplayer includes alternating play where
the source reports multiple players. See [metadata coverage](../catalogue/README.md).

## Storage and compatibility

Install OS.BIN and LIBRARY.BIN together. N8L3 keeps the N8L2 fingerprint
and slot numbering. Full-file SHA-256 order assigns slots from one.
Moving games and replacing artwork preserve the profile. Identical copies
use filename then path to break ties. Reordering them can swap their slots.
Changing the ROM set resets the profile.

Bank 8 holds the 256-byte replay and favourites profile at $6300 and eight
16-bit history slots at $6400. The emulator window saves these 272 bytes in
`launcher/build/profile.bin` and accepts earlier 256-byte profiles. Tests and
screenshots start fresh. The NES-only menu uses idle FDS work space at
$6500 for the Browse menu after pending saves have been flushed.

The 512-byte header stores eight suggested game IDs at byte 12, the first
non-official ID at 28, sixteen 24-byte menu labels at 64 and 27 letter
counts at 448. The next 4 KiB hold 2,048 little-endian slot words, mapped
to $7000 during browsing. Bits 0–10 hold the battery slot, bits 11–14 the
genre or mod group, and bit 15 indicates multiplayer. Keys start at byte
4,608. An initial is marked with bit 7. Codes 2–9 mark Roman sequels for
numeric aliases. Record bytes 480–503 hold the list title and byte 504
holds the badge. The original FAT path is independent of the display label.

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

File Browser is an indexed view of folders containing NES games. Rebuild after
changing the library. Each entry has a 32-byte key and six sectors of
metadata and graphics. Search matches the first 31 alphanumeric characters
of a title, with up to 12 input characters. A digit can skip intervening
letters, so `MARIO3` matches `MARIOBROS3`. Launch resolves the original path
against the FAT directory. The builder accepts ASCII paths up to 318
characters and rejects collisions in the first 64 characters of a name.
The current limit is 1,984 entries including up to 255 folders and the root.
Only NES games are indexed. The original settings, cheat selection,
disk and music screens remain in the upstream menu.
