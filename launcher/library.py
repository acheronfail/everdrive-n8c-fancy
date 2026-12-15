"""Build a sector-addressable NES catalogue and 2bpp cover sidecars."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
import hashlib
from pathlib import Path
import re
import struct
import sys
import textwrap
import unicodedata

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent/'openfirmware/tools/consola/rom')]
from hacer_rom import PALETA_NES as NES
import labels

UI = [15, 48, 44, 55]
SIZE = 80, 112
CACHE_VERSION = hashlib.sha256((HERE/'quantize.c').read_bytes() + Path(__file__).read_bytes()).digest()
ART = HERE.parent/'artwork'


def prepare_image(image, title, profile):
    """Apply non-destructive adjustments at the final pixel pitch."""
    image = image.convert('RGBA')
    pic = Image.new('RGB', image.size)
    pic.paste(image, mask=image.getchannel('A'))
    if angle := profile.get('rotation'):
        pic = pic.rotate(angle, expand=True)
    if crop := profile.get('crop'):
        pic = pic.crop(tuple(round(a*b) for a, b in zip(crop, pic.size*2)))
    contain = profile.get('fit', 'contain' if pic.width > pic.height else 'stretch') == 'contain'
    if contain:
        pic = ImageOps.contain(pic, SIZE, Image.Resampling.LANCZOS)
    else:
        pic = pic.resize(SIZE, Image.Resampling.LANCZOS)
    for adjust, key in ((ImageEnhance.Brightness, 'brightness'), (ImageEnhance.Contrast, 'contrast'),
                        (ImageEnhance.Color, 'saturation')):
        pic = adjust(pic).enhance(profile.get(key, 1))
    pic = ImageEnhance.Color(pic).enhance(1.06)
    strength = round(83 * profile.get('sharpness', 1))
    pic = pic.filter(ImageFilter.UnsharpMask(radius=0.85, percent=strength, threshold=4))
    edition = profile.get('edition')
    if not contain:
        if edition:
            # Reserve a complete attribute row for a crisp variant badge.
            pic = pic.resize((80, 96), Image.Resampling.LANCZOS)
            frame = Image.new('RGB', SIZE, NES[15])
            frame.paste(pic)
            labels.caption(frame, edition, (0, 96, 80, 112), NES[55])
            return frame
        return pic
    frame = Image.new('RGB', SIZE, NES[15])
    gap = 112 - pic.height
    if gap >= 32:
        # Keep the sharp native title out of the illustration's attribute cells.
        top = 16 if gap >= 48 else 0
        base = ((top + pic.height + 15)//16)*16
        if top:
            labels.caption(frame, edition or 'N 8', (0, 0, 80, top), NES[55])
            for x in range(3, 25):
                for y in (6, 9):
                    frame.putpixel((x, y), NES[44])
                    frame.putpixel((79-x, y), NES[44])
        short = re.split(r'\s*\[', title, maxsplit=1)[0]
        short = re.sub(r'\s*\((?:U|J|E|JU|USA|JAPAN|EUROPE|WORLD|UNL)\)$', '', short)
        labels.caption(frame, profile.get('caption', short), (0, base, 80, 112))
    else:
        top = gap//2
    frame.paste(pic, ((80-pic.width)//2, top))
    return frame


def exact(image):
    """Map native pixel labels losslessly, checking every attribute cell."""
    palettes = image.info['nes_palettes']
    assert len(palettes) == 4 and palettes[0] == UI
    lookup = [{NES[c]: i for i, c in enumerate(p)} for p in palettes]
    attr = bytearray()
    pixels = bytearray(80*112)
    for y in range(0, 112, 16):
        for x in range(0, 80, 16):
            block = [image.getpixel((x+i%16, y+i//16)) for i in range(256)]
            k = next(k for k, pal in enumerate(lookup) if set(block) <= pal.keys())
            attr.append(k)
            for j, color in enumerate(block):
                pixels[(y+j//16)*80+x+j%16] = lookup[k][color]
    return bytes(sum(palettes, [])), attr, pixels


def encode(image, dither=0.35):
    if 'nes_palettes' in image.info:
        palettes, choices, pixels = exact(image)
    else:
        raw = bytes(c for rgb in NES for c in rgb) + bytes(UI) + image.tobytes()
        data = subprocess.check_output([HERE/'build/quantize', str(dither**0.75)], input=raw)
        palettes, choices, pixels = data[:16], data[16:51], data[51:]
    assert len(pixels) == 80*112
    attr = bytearray(64)
    for block, choice in enumerate(choices):
        col, row = block%5+1, block//5+3
        attr[row//2*8 + col//2] |= choice << (2*(col%2)+4*(row%2))
    tiles = bytearray(140*16)
    for i, v in enumerate(pixels):
        x, y = i%80, i//80
        dest = (y//8*10 + x//8)*16 + y%8
        tiles[dest] |= (v & 1) << (7-x%8)
        tiles[dest+8] |= (v >> 1) << (7-x%8)
    return palettes + attr + tiles


def display(name):
    ascii_name = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode()
    return re.sub(r'[^ -_]', '?', ascii_name.upper())


def title_of(path):
    return re.sub(r'\s*\((?:U|J|E|JU|USA|JAPAN|EUROPE|WORLD)\)$', '', display(path.stem)).strip()


def validate(cover, path):
    """Only allow art that leaves all tiles outside the cover on the UI palette."""
    if (len(cover) != 2320 or cover[:4] != bytes(UI) or cover[:16:4] != bytes([15]*4)
            or any(v > 63 or v == 13 for v in cover[:16])):
        raise ValueError(f'Invalid N8 palette or length: {path}')
    for y in range(16):
        for x in range(16):
            if 1 <= x < 6 and 3 <= y < 10:
                continue
            if cover[16 + y//2*8 + x//2] >> (y%2*4 + x%2*2) & 3:
                raise ValueError(f'Attribute outside cover: {path}')


def prepare(args):
    game, sidecar, cache, profile, bundled = args
    art = game.with_suffix('.png')
    title = title_of(game)
    raw = art.read_bytes() if art.is_file() and not profile.get('label') else b''
    if not raw and bundled and not profile.get('label') and title not in labels.DIRECTIONS:
        cover = bundled.read_bytes()
        source = 'bundled'
    else:
        source = 'png' if raw else 'label'
        key = CACHE_VERSION + labels.CACHE_KEY + json.dumps([title, profile], sort_keys=True).encode()
        saved = cache / hashlib.sha256(key + raw).hexdigest()
        if saved.exists():
            cover = saved.read_bytes()
        else:
            if raw:
                with Image.open(art) as pic:
                    cover = encode(prepare_image(pic, title, profile), profile.get('dither', 0.35))
            else:
                cover = encode(labels.fallback(title))
            saved.write_bytes(cover)
    validate(cover, game)
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    link = sidecar.with_suffix('.nes')
    if link.is_symlink() and link.resolve() != game.resolve():
        link.unlink()
    if not link.is_symlink():
        link.symlink_to(game.resolve())
    if not sidecar.is_file() or sidecar.read_bytes() != cover:
        sidecar.write_bytes(cover)
    return source


def pad(text, width):
    return text[:width].encode('ascii').ljust(width, b' ')


def fat_path(relative):
    return b''.join(part.upper().encode()[:64] + b'\0' for part in relative.parts)


def build(root, out):
    if not root.is_dir():
        raise ValueError(f'No games directory at {root}. Set GAMES or put ROMs in games/.')
    games = sorted((p for p in root.rglob('*') if p.suffix.lower() == '.nes' and p.is_file()
                    and not any(part.startswith('.') for part in p.relative_to(root).parts)
                    and not re.fullmatch(r'EDFC|N8OLD|N8NEW|N8B[0-9]{4}',
                                         p.relative_to(root).parts[0], re.IGNORECASE)),
                   key=lambda p: (title_of(p), str(p)))
    folders = {root}
    for p in games:
        folders.update(q for q in p.parents if q.is_relative_to(root))
    dirs = [root] + sorted(folders - {root}, key=lambda p: str(p).upper())
    paths = dirs + games
    if not games or len(dirs) > 255 or len(paths) > 1984:
        raise ValueError('Need games, at most 255 directories and 1984 total entries')
    # The firmware resolves names via the FAT reader (64 visible characters).
    seen = set()
    for p in paths[1:]:
        ident = (p.parent, p.name.upper()[:64])
        if ident in seen or not p.name.isascii() or len(str(p.relative_to(root))) > 318:
            raise ValueError(f'Unsupported or ambiguous FAT name: {p}')
        seen.add(ident)
    cache = out / 'cache'
    cache.mkdir(parents=True, exist_ok=True)
    profiles = {}
    for path in sorted((ART/'profiles').glob('covers*.json')):
        profiles.update(json.loads(path.read_text()))
    # Most cards have different folders. Use a basename only when unambiguous.
    names = {}
    for path in ART.rglob('*.n8c'):
        name = path.name.casefold()
        names[name] = None if name in names else path

    def bundled(p):
        rel = p.relative_to(root).with_suffix('.n8c')
        return ART/rel if (ART/rel).is_file() else names.get(rel.name.casefold())

    jobs = [(p, out/'games'/p.relative_to(root).with_suffix('.n8c'), cache,
             profiles.get(p.relative_to(root).as_posix(), {}), bundled(p)) for p in games]
    # Remove only obsolete generated links and their compiled cover sidecars.
    wanted = {sidecar.with_suffix('.nes') for _, sidecar, _, _, _ in jobs}
    for link in (out/'games').rglob('*.nes'):
        if link.is_symlink() and link not in wanted:
            link.unlink()
            link.with_suffix('.n8c').unlink(missing_ok=True)
    with ThreadPoolExecutor(max_workers=8) as pool:
        sources = list(pool.map(prepare, jobs))
    # Root = 0. Each 32-byte index entry stores parent ID and a condensed search key.
    index = bytearray()
    records = bytearray()
    for i, p in enumerate(paths):
        folder = i < len(dirs)
        title = 'ROOT' if not i else display(p.name) if folder else title_of(p)
        parent = dirs.index(p.parent) if i else 0
        key = re.sub('[^A-Z0-9]', '', title) if not folder else title
        index += bytes([parent]) + key[:31].encode().ljust(31, b'\0')
        lines = textwrap.wrap(title, 16)[:4]
        text = b''.join(pad(line, 16) for line in lines).ljust(64, b' ')
        tag = re.search(r'\((U|J|E|JU|USA|JAPAN|EUROPE|WORLD)\)', display(p.name))
        region = {'U':'USA', 'J':'JAPAN', 'E':'EUROPE', 'JU':'JP + US'}.get(tag[1], tag[1]) if tag else ''
        cover = bytes(2320) if folder else (out/'games'/p.relative_to(root).with_suffix('.n8c')).read_bytes()
        components = fat_path(p.relative_to(root))
        meta = text + pad('NES' + (' / ' + region if region else ''), 16) + cover[:80] + components
        label = display(p.name) if i else "LIBRARY"
        if len(label) > 24:
            label = label[:21] + '...'
        records += meta.ljust(480, b'\0') + pad(label, 32) + cover[80:].ljust(2560, b'\0')
    identity = hashlib.sha256(b'\0'.join(str(p.relative_to(root)).encode() for p in paths)).digest()[:4]
    sectors = (len(index)+511)//512
    header = struct.pack('<4sHBB4s', b'N8L1', len(paths), len(dirs), sectors, identity)
    dest = out/'LIBRARY.BIN'
    dest.with_suffix('.tmp').write_bytes(header.ljust(512,b'\0') + index.ljust(sectors*512,b'\0') + records)
    dest.with_suffix('.tmp').replace(dest)
    print(f'{len(games)} games, {len(dirs)} folders. Covers by source',
          {k: sources.count(k) for k in ('png', 'bundled', 'label')})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('games', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    build(args.games.resolve(), args.output.resolve())
