"""UI tiles followed by an inverse font that shares CHR space with the cover."""
from pathlib import Path

font = Path('../openfirmware/os/build/fuente.glf').read_bytes()
tiles = bytearray(116 * 16)


def put(i, lo, hi=bytes(8)):
    tiles[i*16:i*16+16] = bytes(lo)+bytes(hi)


for c in range(32, 96):
    glyph = font[(c-32)*8:(c-31)*8]
    put(c, glyph)
    if 65 <= c <= 90:
        put(c-65, bytes(8), bytes(b ^ 255 for b in glyph))


def icon(n, rows, color=2):
    bits = bytes.fromhex(rows)
    put(n, bits if color & 1 else bytes(8), bits if color & 2 else bytes(8))


icon(26, 'ffffffffffffffff')  # fill, round ends and play
icon(27, '0f3f7f7f7f7f3f0f')
icon(28, 'f0fcfefefefefcf0')
icon(29, 'ffbfc7c3c3c7bfff')
icon(30, '003c66060c180018', 1)  # unknown
icon(31, '000003066c783000', 2)  # official
icon(96, '00000000ff000000')
icon(97, '0066667e66666600', 3)  # hack
icon(98, '00183c7eff181800', 1)
icon(99, '001818ff7e3c1800', 1)
icon(100, '0000607e7e7e7e00', 3)
icon(101, '003c4242423c0603')
icon(102, '00667e7e3c180000', 3)
icon(103, '00183c7eff666600', 3)  # homebrew
icon(104, '0040607070604000', 3)
icon(105, '0000060e1e0e0600')
icon(106, '0000607078706000')
icon(107, '007e7e1818181800', 3)  # translation
icon(108, '00c6e6f6decec600', 3)
icon(109, '003c66663c663c00', 3)
icon(110, '0066666666663c00', 3)  # unlicensed
icon(111, '007c66667c606000', 3)  # prototype
icon(112, '000000183c180000')
icon(113, '00007e425a427e00', 1)
icon(114, '0066ff8142241800', 1)
icon(115, '00183c7e3c180000', 3)
for c in range(32, 96):
    glyph = tiles[c*16:c*16+8]
    tiles.extend(bytes(8) + bytes(b ^ 255 for b in glyph))
Path('build/ui.chr').write_bytes(tiles)
