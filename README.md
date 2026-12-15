# EverDrive N8C Fancy

A graphical NES launcher for the EverDrive N8 China Version. Browse games by cover, save favourites, search the library or press Start to replay your last game.

<img src="docs/play.png" alt="Play screen with an original pixel label for a multicart" width="47%"> <img src="docs/find.png" alt="Eight Mario results with Mario Bros. selected" width="47%">

## Try it on Linux

Install Git, just, GNU Make, a C99 compiler, cc65, Python 3.10+, Pillow 9.1+ and mtools. The interactive window also needs GTK 3 and PyGObject.

```sh
git clone --recurse-submodules https://github.com/acheronfail/everdrive-n8c-fancy.git
cd everdrive-n8c-fancy
just setup
just demo
```

The demo builds a calibration ROM from [OpenFirmware](openfirmware) and captures the launcher in `launcher/build/menu.png`. For your own library put `.nes` files or symlinks in `games/`, or set `GAMES` to a directory. Run `just menu` to browse or `just test` to check navigation and game loading. The emulator returns to the menu at game handoff.

## Install on a card

Use a mounted FAT32 card with your NES games already on it. Back up the card first. The installer indexes the card's folders, downloads the [matching mapper release](https://github.com/LuiskAycardi/OpenFirmware-EverDrive-N8-ChinaVersion/releases/tag/v1.3.0-beta) with curl on first use and checks its SHA-256 digest.

```sh
just install "/run/media/$USER/N8"
```

The installer verifies a new `EDFC` directory, carries over saves and states, and keeps the previous directory as `N8B0001` or the next free number. Safely unmount before removing the card. To roll back, rename the current `EDFC` and restore the backup to `EDFC`. Keep any newer saves.

Reinstall after adding, moving or removing games. Changing game paths resets the favourites and replay profile. Artwork-only changes preserve it.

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
