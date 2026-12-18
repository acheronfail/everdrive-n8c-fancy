# NES recognition data

The PC does identification during indexing. No file, filename or checksum
is sent to a service. Check `build/identification.csv` after `just identify`.

- `nes.tsv` contains SHA-1, byte length and release names for headerless
  entries from the [Libretro No-Intro NES DAT](https://github.com/libretro/libretro-database/blob/master/metadat/no-intro/Nintendo%20-%20Nintendo%20Entertainment%20System.dat),
  version 2026.11.14. Its first line records the source DAT digest. To
  refresh it from a local clrmamepro DAT, run
  `python3 -I tools/import_dat.py /path/to/nes.dat` and review the diff.
- `overrides.json` maps full-file SHA-256 to a local category and a
  review note. These judgements include explicit hack and translation
  tags from the collection and comparisons of shared data blocks with
  known games. They are local classifications, independent of No-Intro.
  An override cannot grant official status. Subsequent filename changes
  do not alter these judgements.

The scanner compares the size and SHA-1 of all bytes after the 16-byte
iNES header. It skips trainer-bearing files and rejects ambiguous matches.
It never trims, patches or writes ROM contents. An exact release match
uses the database name with a `.nes` extension. The menu separates
the region and title for readability.

| Folder | Badge | Interpretation |
| --- | --- | --- |
| Official | Check | Recognised region and release with no special exclusion flags |
| Hacks | H | Modified game |
| Homebrew | House | Independent or aftermarket game |
| Translations | T | Translation |
| Unlicensed | U | Unlicensed or pirate release |
| Prototypes | P | Prototype, beta, demo or sample |
| Unrecognised | ? | Insufficient evidence |

The check indicates a database match under these rules. It does not
certify header accuracy or the [dump verification status](https://wiki.no-intro.org/index.php?title=Database_Navigation_Guide).
A question mark can include legitimate variants.

The organiser refuses collisions, including filenames the hardware cannot
distinguish in their first 64 characters. It preserves the original saves
under `EDFC/SAVE` and `EDFC/STATES`, copying them to the new basename when
needed. The installer alone leaves game paths untouched.

## Browse metadata

`browse.json` contains genre and maximum player count for releases shared
with the [Libretro NES genres](https://github.com/libretro/libretro-database/blob/master/metadat/genre/Nintendo%20-%20Nintendo%20Entertainment%20System.dat)
and [player counts](https://github.com/libretro/libretro-database/blob/master/metadat/maxusers/Nintendo%20-%20Nintendo%20Entertainment%20System.dat).
Run `python3 -I tools/import_browse.py genre.dat maxusers.dat` with local
copies to regenerate it after updating `nes.tsv`.

Lookup uses the release name established by the checksum scan. The importer
accepts a missing final language tag for Japanese releases marked (En).
Missing or conflicting values remain unknown. No genre or player count can
grant the official badge. All Games includes entries without metadata.
Browse groups related genres into eight categories. Multiplayer means two
or more players and can include alternating turns or extra accessories.
The source does not identify cooperative or competitive modes.

`display.json` contains hand-checked genre and player corrections and
short labels for games that are hard to distinguish in a 24-character
row. Keys are exact No-Intro releases. The builder applies these after
loading `browse.json`, so refreshing the imported data preserves them.
Search, preview titles, file paths and badges keep their original values.
