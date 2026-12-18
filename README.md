# EverDrive N8C Fancy

A graphical NES launcher for the EverDrive N8 China Version. Press **Start** to play the highlighted game, or **Down, Start** to return to the previous game.

<img src="docs/play.png" alt="Play with Super Mario Bros. 3 ready for replay and Zelda up next" width="47%"> <img src="docs/find.png" alt="Mario search results with Super Mario Bros. 3 highlighted" width="47%">

From Play, press **Right** for favourites, **Right twice** for search or **Left** to browse. Try initials like `SMB3` in Find. Browse includes Surprise Me, genres, multiplayer, a letter grid and the file browser. See the [controller guide](launcher/DEVELOPMENT.md).

## Try it on Linux

Install Git, just, GNU Make, a C99 compiler, cc65, Python 3.10+, Pillow 9.1+ and mtools. The interactive window also needs GTK 3 and PyGObject.

```sh
git clone --recurse-submodules https://github.com/acheronfail/everdrive-n8c-fancy.git
cd everdrive-n8c-fancy
just setup
just demo
```

The demo builds a calibration ROM from [OpenFirmware](openfirmware) and captures the launcher in `launcher/build/menu.png`. For your own library put `.nes` files or symlinks in `games/`, or set `GAMES` to a directory. Run `just menu` to browse or `just test` to check navigation and game loading. The emulator returns to the menu at game handoff.

## Identify and organise games

The launcher shows a teal check for an exact match to an official release in
the bundled [No-Intro data](catalogue/README.md). The check covers game
data. It cannot authenticate the physical cartridge. Look for H on hacks, a
house on homebrew, T on translations, U on unlicensed games, P on
prototypes and ? on unresolved games.

```sh
just identify         # Write build/identification.csv
just organise         # Preview moves in build/organisation.csv
just organise-apply   # Move files, then verify checksums
```

The default target is `games/`. The organiser groups official games by
initial under `Official/` and gives each other category its own folder.
Only unambiguous database matches receive new filenames. Matching PNGs
and save sidecars follow their ROMs. Check `build/moves.csv` for the
original and new paths. Bundled covers and artwork profiles use the same
paths as the organised games. Identification works before moving files.

To organise a **mounted card**, first reset the console into the old menu
to flush pending saves and back up the card. Use the same mount point for
each command. Install immediately after the moves so the catalogue points
to the new paths.

```sh
card="/run/media/$USER/N8"
GAMES="$card" just organise
# Review build/organisation.csv before moving anything.
GAMES="$card" just organise-apply
just install "$card"
```

## Install on a card

Use a mounted FAT32 card with your NES games already on it. Back up the card first. The installer indexes the card's folders, downloads the [matching mapper release](https://github.com/LuiskAycardi/OpenFirmware-EverDrive-N8-ChinaVersion/releases/tag/v1.3.0-beta) with curl on first use and checks its SHA-256 digest.

```sh
just install "/run/media/$USER/N8"
```

The installer verifies a new `EDFC` directory, carries over saves and states, and keeps the previous directory as `N8B0001` or the next free number. Safely unmount before removing the card. To roll back, rename the current `EDFC` and restore the backup to `EDFC`. Keep any newer saves.

Install `OS.BIN` and `LIBRARY.BIN` together. This version requires the N8L3 catalogue. Reinstall after changing the game tree. After upgrading to checksum-based profiles, moving or renaming the same ROMs preserves favourites and replay. Adding, removing or modifying ROMs can reset the profile. An older catalogue needs its original game paths if you roll back.

## Build and inspect

| Command | Result |
| --- | --- |
| `just openfirmware` | Original OS, language pack and NSF player |
| `just launcher` | Graphical `launcher/build/OS.BIN` without a library |
| `just build` | Graphical OS and `launcher/build/LIBRARY.BIN` from your games |
| `just package` | Card files in `build/EDFC/` for a matching game tree |
| `just gallery` | Converted covers at 2× in `build/gallery/` |
| `just fpga` | Optional mapper synthesis with Quartus II 13.0sp1 |

Run `just` for all commands. See [controls, artwork and development](launcher/DEVELOPMENT.md) for details.

Built on [OpenFirmware N8](https://github.com/LuiskAycardi/OpenFirmware-EverDrive-N8-ChinaVersion) and its [GPL licence](openfirmware/LICENSE). Converted box scans come from [Libretro thumbnails](https://github.com/libretro-thumbnails/Nintendo_-_Nintendo_Entertainment_System). Original game art belongs to its respective owners.
