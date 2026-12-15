export PATH := $(PATH):$(abspath ../.tools/bin)
PYTHON ?= /usr/bin/python3
GAMES ?= ../games
OS = ../openfirmware/os
MODULES = arranque sd fat lanzar partida nsf nsf_ovl fds fds_ovl eeprom overlay gg ss
OBJECTS = $(addprefix $(OS)/build/,$(addsuffix .o,$(MODULES)))

.PHONY: all firmware library menu screenshot test
all: firmware library

# Reuse the upstream build's objects, including its generated font and FDS patch.
firmware:
	$(MAKE) -C $(OS)
	mkdir -p build
	$(PYTHON) -I tiles.py
	ca65 -I $(OS)/src -I src --bin-include-dir build -o build/main.o src/main.s
	ld65 -C $(OS)/n8os.cfg -o build/OS.BIN -m build/os.map -Ln build/os.lbl build/main.o $(OBJECTS)
	$(PYTHON) -I $(OS)/herramientas/sellar_os.py build/OS.BIN build/os.lbl
	$(PYTHON) -I $(OS)/herramientas/comprobar_os.py build/OS.BIN build/os.map

build/quantize: quantize.c
	mkdir -p build
	$(CC) -O3 -Wall -Wextra -std=c99 -o $@ $<

library: build/quantize
	$(PYTHON) -I library.py "$(GAMES)" build

menu screenshot test: all
	$(PYTHON) -I run.py $@ $(BUTTONS)
