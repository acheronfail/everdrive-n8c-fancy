# Run just without arguments for a list of recipes.
set positional-arguments
export PATH := justfile_directory() / ".tools/bin" + ":" + env("PATH")
export PYTHON := env("PYTHON", "/usr/bin/python3")
export GAMES := absolute_path(env("GAMES", "games"))

default:
    @just --list

# Initialise the pinned upstream sources after a non-recursive clone.
setup:
    git submodule update --init --recursive
    @for tool in ca65 ld65 cc make; do command -v "$tool" || exit 1; done
    @"$PYTHON" -I -c "import PIL; print('Pillow', PIL.__version__)"

# Build the upstream OS, language pack and NSF player.
openfirmware:
    make -C openfirmware/os

# Optional FPGA synthesis (Quartus II 13.0sp1).
fpga:
    make -C openfirmware/hdl build

# Build the graphical OS including upstream modules. No games required.
launcher:
    make -C launcher firmware

# Convert covers and index games without relinking the OS.
library:
    make -C launcher library

# Build both OS.BIN and LIBRARY.BIN.
build: launcher library

# Save the generated .n8c covers to artwork/ for offline use.
artwork: library
    "$PYTHON" -I tools/artwork.py export

# Check packed graphics, palettes and the staged cover library.
check-art: library
    "$PYTHON" -I tools/artwork.py check

# Run the emulator with the local library.
menu: build
    "$PYTHON" -I launcher/run.py menu

# Run the original menu for comparison.
stock-menu: openfirmware library
    "$PYTHON" -I tools/menu.py --games launcher/build/games

# Capture a screen after a sequence of controller buttons.
screenshot *buttons: build
    "$PYTHON" -I launcher/run.py screenshot "$@"

# Check the launcher, game handoff and installer in temporary storage.
test: build
    "$PYTHON" -I launcher/run.py test
    "$PYTHON" -I tools/test_install.py
    "$PYTHON" -I tools/test_library.py

# Assemble build/EDFC using verified FPGA files. No card writes.
package: build
    "$PYTHON" -I tools/install.py package

# Compile and install using games already on a mounted FAT card.
install mount: launcher
    make -C launcher build/quantize
    "$PYTHON" -I tools/install.py install "$1"

# Inspect converted artwork in contact sheets, 48 covers per PNG.
gallery: library
    "$PYTHON" -I tools/artwork.py gallery

# Build and run a headless smoke test with an upstream calibration ROM.
demo: launcher
    mkdir -p build/demo
    "$PYTHON" -I -c 'import sys, pathlib; sys.path.insert(0, "openfirmware/tools/consola/rom"); import hacer_rom; pathlib.Path("build/demo/Calibration.nes").write_bytes(hacer_rom.rom())'
    make -C launcher library GAMES=../build/demo
    "$PYTHON" -I launcher/run.py screenshot

# Identify the library by checksum and write build/identification.csv.
identify:
    "$PYTHON" -I tools/organise.py identify "$GAMES"

# Preview database names and category directories in build/organisation.csv.
organise:
    "$PYTHON" -I tools/organise.py organise "$GAMES"

# Move games and sidecars after checking for collisions, then verify each ROM.
organise-apply:
    "$PYTHON" -I tools/organise.py apply "$GAMES"
