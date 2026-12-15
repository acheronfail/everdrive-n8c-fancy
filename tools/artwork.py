"""Export portable .n8c covers, or verify them against the packed catalogue."""
import argparse
from pathlib import Path
from PIL import Image
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'launcher'))
import library
import identify


def decode(cover):
    """Render the actual PPU tile bitplanes and attribute offsets."""
    image = Image.new('P', (80, 112))
    image.putpalette(bytes(v for c in cover[:16] for v in library.NES[c]))
    pixels = bytearray()
    for y in range(112):
        for x in range(80):
            row, col = y//16+3, x//16+1
            attr = cover[16 + row//2*8 + col//2]
            palette = attr >> (row%2*4 + col%2*2) & 3
            offset = 80 + (y//8*10 + x//8)*16 + y%8
            bit = 7-x%8
            pixels.append(4*palette + (cover[offset] >> bit & 1)
                          + 2*(cover[offset+8] >> bit & 1))
    image.frombytes(bytes(pixels))
    return image.convert('RGB')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('check', 'export', 'gallery'))
    action = parser.parse_args().action
    gallery = ROOT/'build/gallery'
    build = ROOT/'launcher/build'
    data = (build/'LIBRARY.BIN').read_bytes()
    start = (9 + data[7])*512
    count = int.from_bytes(data[4:6], 'little')
    files = {library.fat_path(g.path.relative_to(build/'games')).rstrip(b'\0'): g
             for g in identify.scan(build/'games')}
    for i in range(data[6], count):
        record = data[start+3072*i:start+3072*(i+1)]
        name = record[160:480].rstrip(b'\0')
        game = files[name]
        src = game.path.with_suffix('.n8c')
        cover = src.read_bytes()
        library.validate(cover, src)
        dest = library.ART/game.destination.with_suffix('.n8c')
        if cover != record[80:160]+record[512:2752]:
            sys.exit(f'Catalogue mismatch for {src}')
        if action == 'gallery':
            gallery.mkdir(parents=True, exist_ok=True)
            tile = (i-data[6]) % 48
            if tile == 0:
                sheet = Image.new('RGB', (8*84, 6*116), '#14171d')
            sheet.paste(decode(cover), (tile%8*84+2, tile//8*116+2))
            if tile == 47 or i == count-1:
                number = (i-data[6])//48+1
                sheet.resize((1344, 1392), Image.Resampling.NEAREST).save(gallery/f'{number:03}.png')
            continue
        if action == 'export':
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(cover)
        if dest.read_bytes() != cover:
            sys.exit(f'Artwork differs from build for {src}')
    if action == 'gallery':
        print('Rendered', count-data[6], 'covers to', gallery)
    else:
        print(f'Verified {count-data[6]} packed covers against artwork/.')


if __name__ == '__main__':
    main()
