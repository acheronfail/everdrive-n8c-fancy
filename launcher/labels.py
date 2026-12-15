"""Original 80 × 112 cartridge labels drawn on the NES pixel grid."""
import hashlib
import json
import math
from pathlib import Path
import random
import textwrap

from PIL import Image, ImageDraw

from hacer_rom import PALETA_NES as NES

# Five bits per scanline. Leave a clear column between glyphs on the CRT.
_FONT = {
    'A': '0e11111f111111', 'B': '1e11111e11111e', 'C': '0f10101010100f',
    'D': '1e11111111111e', 'E': '1f10101e10101f', 'F': '1f10101e101010',
    'G': '0f10101711110f', 'H': '1111111f111111', 'I': '0e04040404040e',
    'J': '0702020202120c', 'K': '11121418141211', 'L': '1010101010101f',
    'M': '111b1515111111', 'N': '11191513111111', 'O': '0e11111111110e',
    'P': '1e11111e101010', 'Q': '0e11111115120d', 'R': '1e11111e141211',
    'S': '0f10100e01011e', 'T': '1f040404040404', 'U': '1111111111110e',
    'V': '11111111110a04', 'W': '1111111515150a', 'X': '11110a040a1111',
    'Y': '11110a04040404', 'Z': '1f01020408101f', '0': '0e11131519110e',
    '1': '040c040404040e', '2': '0e11010204081f', '3': '1e01010e01011e',
    '4': '02060a121f0202', '5': '1f101e0101011e', '6': '0e10101e11110e',
    '7': '1f010204080808', '8': '0e11110e11110e', '9': '0e11110f01010e',
    '-': '0000000e000000', '.': '00000000000c0c', "'": '04040800000000',
    '!': '04040404040004', '?': '0e110102040004', '+': '0004041f040400',
    ':': '00040400040400', '&': '0c12140c15120d', '/': '01010204081010',
    '(': '02040808080402', ')': '08040202020408', ',': '00000000000c08',
    ' ': '00000000000000', '%': '18190104081303', '_': '0000000000001f',
}
GLYPHS = {c: bytes.fromhex(rows) for c, rows in _FONT.items()}


def caption(image, title, box, fill=NES[48]):
    """Centre a wrapped pixel caption in a PIL-style bounding box."""
    left, top, right, bottom = box
    cols, rows = (right-left+1)//6, (bottom-top+2)//9
    if not cols or not rows:
        return
    lines = textwrap.wrap(title.upper(), cols)[:rows]
    y = top + (bottom-top+2-9*len(lines))//2
    for line in lines:
        x = left + (right-left+1-6*len(line))//2
        for c in line:
            for dy, bits in enumerate(GLYPHS.get(c, GLYPHS['?'])):
                for dx in range(5):
                    if bits & (16 >> dx):
                        image.putpixel((x+dx, y+dy), fill)
            x += 6
        y += 9


# Keep directions for individual ROM variants alongside the optional local art.
_MAP = Path(__file__).resolve().parents[1] / 'artwork/profiles/labels.json'
DIRECTIONS = json.loads(_MAP.read_text()) if _MAP.is_file() else {}
CACHE_KEY = hashlib.sha256(Path(__file__).read_bytes() + json.dumps(DIRECTIONS).encode()).digest()

# A dark ground, two sky tones, a light source and a foreground highlight.
THEMES = {
    'ice': (1, 17, 33, 48, 60),
    'blue': (2, 18, 33, 56, 48),
    'sea': (1, 28, 44, 48, 55),
    'mint': (12, 27, 43, 58, 48),
    'jade': (10, 26, 41, 56, 48),
    'gold': (7, 39, 56, 48, 55),
    'rose': (5, 21, 37, 55, 48),
    'fire': (6, 22, 38, 56, 48),
    'sunset': (4, 21, 38, 56, 55),
    'violet': (3, 19, 35, 53, 48),
    'steel': (45, 0, 16, 48, 44),
    'dusk': (1, 19, 37, 48, 55),
}


def landscape(p, rng, motif):
    """Night sky with a layered skyline, water or a vanishing-point road."""
    p.rectangle((0, 0, 79, 79), 1)
    for _ in range(64):
        p.point((rng.randrange(80), rng.randrange(40)), rng.choice([2, 3]))
    x = rng.choice((19, 57)) if motif in ('castle', 'isle', 'forest', 'temple') else rng.randrange(29, 51)
    radius = rng.randrange(13, 21)
    p.ellipse((x-radius, 22-radius, x+radius, 22+radius), 3)
    if motif in ('city', 'road', 'surf', 'isle', 'sky'):
        for y in range(22, 42, 4):
            p.line((0, y, 79, y), 1, width=1+(y-22)//8)
    for i in range(0, 110, 14):
        y = rng.randint(28, 44)
        p.polygon([(i-25, 53), (i-10, y), (i+9, 53)], 2)
        p.polygon([(i-25, 53), (i-10, y), (i-16, 47)], 1)
    p.rectangle((0, 51, 79, 79), 0)
    if motif in ('city', 'road', 'sky'):
        for i in range(0, 80, 6):
            y = rng.randint(21, 45) if motif == 'city' else rng.randint(37, 49)
            p.rectangle((i, y, i+5, 52), 0)
            p.line((i, y, i+4, y), 3)
            p.line((i+2, y-4, i+2, y), 0)
            for j in range(y+3, 51, 3):
                p.point((i+rng.choice((1, 3)), j), 2)
    if motif in ('castle', 'temple'):
        mid = 80-x
        for i in [mid-14, mid+14, mid]:
            y = rng.randrange(28, 35) if i != mid else 18
            w = 5 if i == mid else 4
            p.rectangle((i-w, y, i+w, 52), 0)
            p.line((i-w, y, i-w, 48), 1)
            if motif == 'castle':
                p.polygon([(i-w-2, y), (i, y-14), (i+w+2, y)], 0)
                p.line((i-w-2, y, i, y-14), 3)
                p.rectangle((i-1, y+4, i, y+8), 3)
                p.rectangle((mid-14, 40, mid+14, 53), 0)
                for j in range(mid-14, mid+15, 4):
                    p.rectangle((j, 38, j+1, 40), 0)
            else:
                for j in range(y, 46, 8):
                    p.polygon([(i-11, j-2), (i-7, j), (i, j-6),
                               (i+7, j), (i+11, j-2), (i+9, j+2), (i-9, j+2)], 0)
                    p.line((i-6, j+3, i+6, j+3), 3)
    if motif in ('isle', 'surf', 'sky'):
        p.rectangle((0, 53, 79, 79), 1)
        for y in range(53, 80, 2):
            for _ in range(5):
                i = rng.randrange(80)
                p.line((i, y, i+rng.randint(1, 15), y), 3 if abs(x-i) < 10 else 2)
        if motif == 'isle':
            i = 80-x
            p.ellipse((i-23, 53, i+22, 63), 0)
            p.line([(i-7, 56), (i-5, 40), (i, 23)], 0, 4)
            for dx, dy in [(-16, 3), (14, 7), (12, -5), (-8, -9), (-12, 12)]:
                p.polygon([(i, 24), (i+dx//2, 18+dy//2), (i+dx, 24+dy), (i+dx//2, 23+dy//2)], 0)
        elif motif == 'surf':
            p.polygon([(0, 48), (10, 37), (22, 31), (36, 29), (51, 32),
                       (58, 39), (46, 36), (35, 39), (30, 46), (31, 56),
                       (42, 65), (60, 70), (80, 74), (80, 80), (0, 80)], 1)
            for i in range(4):
                p.arc((13-9*i, 31+5*i, 81-9*i, 74+7*i), 125, 261, 2, 2)
            p.line([(0, 48), (10, 37), (22, 31), (36, 29), (51, 32),
                    (58, 39), (46, 36), (35, 39), (30, 46), (31, 56),
                    (42, 65), (60, 70), (80, 74)], 3, 3)
            for _ in range(36):
                p.point((rng.randint(37, 62), rng.randint(27, 44)), 3)
        return
    if motif == 'road':
        center = rng.randint(24, 56)
        for i in range(0, 32, 3):
            p.line((0, 51+i, 79, 51+i), 1)
        for w, ink in [(56, 3), (50, 2), (44, 1), (40, 0)]:
            p.polygon([(center-3, 51), (center+3, 51), (40+w, 79), (40-w, 79)], ink)
        for y in [51, 55, 63, 76]:
            i = center + (40-center)*(y-51)//28
            p.line((i, y, i, y+(y-51)//4), 3, 1+(y-51)//12)
        return
    if motif == 'city':
        for i in range(0, 80, 10):
            y = rng.randrange(43, 65)
            p.rectangle((i, y, i+7, 79), 1)
            for j in range(y+3, 80, 5):
                p.line((i+2, j, i+5, j), rng.choice([0, 2, 3]))
        return
    for i in range(0, 80, 5):
        y = rng.randint(18, 40) if motif == 'forest' else rng.randint(39, 51)
        if motif in ('castle', 'temple') and abs(i-(80-x)) < 18:
            continue
        for k in range(3):
            p.polygon([(i, y+k*4), (i+k+3, y+10+k*5), (i-k-3, y+10+k*5)], 0)
        p.line((i, y, i, 56), 0, 2)
    for i in range(9):
        p.line((40-i*i, 52+i*3, 41+i*i, 52+i*3), 1, 2)
    p.polygon([(40, 51), (42, 60), (28, 68), (52, 79), (31, 79), (23, 68), (40, 60)], 2)


def space(p, rng, motif):
    for _ in range(123):
        p.point((rng.randrange(80), rng.randrange(80)), rng.choice([1, 2, 3]))
    for x, y in [(11, 22), (63, 12), (58, 55)]:
        p.line((x, y-2, x, y+2), 2)
        p.line((x-2, y, x+2, y), 3)
    if motif == 'rocket':
        p.polygon([(16, 56), (9, 71), (30, 59)], 2)
        p.polygon([(25, 46), (19, 28), (25, 21), (36, 35),
                   (71, 8), (67, 23), (47, 45), (59, 57), (52, 62),
                   (32, 55), (23, 63), (16, 58), (21, 51), (8, 48), (15, 41)], 3)
        p.polygon([(19, 55), (64, 20), (38, 46), (51, 54), (31, 51), (23, 60)], 1)
        p.ellipse((41, 24, 54, 35), 0)
        p.line((45, 32, 50, 27), 2, 3)
        return
    r = rng.randint(16, 22)
    p.ellipse((40-r, 33-r, 40+r, 33+r), 2)
    for y in range(-r, r+1):
        w = round(math.sqrt(r*r-y*y))
        if y % 9 in (3, 4, 5):
            p.line((40-w, 33+y, 40+w, 33+y), 1)
        p.line((40-w, 33+y, 40-w//2, 33+y), 1)
    p.arc((40-r, 33-r, 40+r, 33+r), 224, 370, 3, 2)
    p.polygon([(58, 23), (75, 18), (69, 26), (31, 44), (6, 49),
               (9, 43), (21, 38), (14, 45), (31, 41), (67, 24), (69, 21)], 3)
    for x in range(0, 91, 9):
        p.polygon([(x-16, 80), (x, rng.randint(56, 76)), (x+14, 80)], 1)


def fallback(title):
    """Produce a label with an exact, lossless palette for each 16px row."""
    rng = random.Random(title)
    scene = rng.choice(('castle', 'city', 'road', 'sky', 'isle', 'temple', 'planet'))
    theme = rng.choice(tuple(THEMES))
    lines = textwrap.wrap(title.replace('_', ' '), 13)[:3]
    if title in DIRECTIONS:
        scene, theme, label = DIRECTIONS[title]
        lines = label.split('|')
    art = Image.new('L', (80, 112))
    p = ImageDraw.Draw(art)
    if scene in ('planet', 'rocket'):
        space(p, rng, scene)
    elif scene in ('city', 'road', 'sky', 'surf', 'castle', 'temple', 'forest', 'isle', 'peak'):
        landscape(p, rng, scene)
    else:
        emblem(p, rng, scene)
    if scene != 'pad' and rng.randrange(2):
        art = art.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    p = ImageDraw.Draw(art)
    p.rectangle((0, 79, 79, 111), 0)
    p.line((0, 80, 79, 80), 2)
    large = len(lines) <= 2
    y = 97-(len(lines)*9+7*large)//2
    for i, line in enumerate(lines):
        if large and i == 0:
            width = 40 if len(line) <= 6 else 80
            word = Image.new('L', (width, 7))
            caption(word, line, (0, 0, width, 7), 1)
            art.paste(word.resize((80, 14), Image.Resampling.NEAREST), (0, y))
            y += 17
        else:
            caption(art, line, (0, y, 80, y+7), 1 if i == 0 else 3)
            y += 9
    dark, mid, bright, light, accent = THEMES[theme]
    palettes = [[15, 48, 44, 55], [15, dark, mid, light], [15, dark, bright, light],
                [15, dark, mid, accent]]
    pic = Image.new('RGB', art.size)
    for top, bottom, n in [(0, 32, 1), (32, 64, 2), (64, 80, 3), (80, 112, 0)]:
        layer = art.crop((0, top, 80, bottom))
        layer.putpalette(bytes(c for index in palettes[n] for c in NES[index]))
        pic.paste(layer.convert('RGB'), (0, top))
    pic.info['nes_palettes'] = palettes
    return pic


def emblem(p, rng, scene):
    """A sports or arcade emblem over a speed-line burst."""
    for i in range(0, 360, 12):
        def pt(a, r):
            return round(40+r*math.cos(math.radians(a))), round(40+r*math.sin(math.radians(a)))
        p.polygon([pt(i, 18), pt(i-3, 60), pt(i+3, 60)], 1)
    p.ellipse((11, 11, 69, 69), 0, outline=2, width=2)
    p.arc((7, 7, 73, 73), 185, 260, 3, width=2)
    p.arc((7, 7, 73, 73), 5, 80, 3, width=2)

    if scene == 'ball':
        p.ellipse((17, 17, 63, 63), 3)
        for x in [-24, 23]:
            p.arc((x+23, 14, x+57, 66), 0, 360, 1, 2)
            for y in range(-15, 16, 5):
                i = 40 + (6+y*y//80)*(1 if x > 0 else -1)
                p.line((i-3, 40+y, i+3, 40+y), 1, 2)
    elif scene == 'football':
        for i in range(-31, 32):
            width = round(16*(1-(i/31)**2))
            y = 40-i*0.48
            color = 3 if 17 < abs(i) < 22 else 2
            p.line((40+i, round(y-width), 40+i, round(y+width)), color)
            for dy in [-width, width]:
                p.point((40+i, round(y+dy)), 3)
        p.line((27, 40, 50, 30), 0, 2)
        for i in range(5):
            p.line((28+i*4, 35-i*2, 31+i*4, 43-i*2), 3, 2)
    elif scene == 'crown':
        p.polygon([(15, 29), (31, 37), (40, 19), (49, 37), (65, 29),
                   (57, 53), (23, 53)], 2)
        for i, y in [(15, 29), (40, 19), (65, 29)]:
            p.ellipse((i-3, y-3, i+3, y+3), 3)
        p.polygon([(35, 43), (40, 36), (45, 43), (40, 50)], 0)
        p.line((23, 56, 57, 56), 3, 3)
    elif scene == 'note':
        p.polygon([(29, 52), (29, 25), (58, 18), (58, 46), (54, 46),
                   (54, 29), (33, 34), (33, 52)], 3)
        for x, y in [(25, 53), (50, 47)]:
            p.ellipse((x-8, y-6, x+8, y+6), 2, outline=3, width=2)
    elif scene == 'pad':
        p.rounded_rectangle((10, 24, 70, 56), 5, 1, 3, 3)
        p.rectangle((22, 31, 27, 48), 3)
        p.rectangle((16, 37, 33, 42), 3)
        for x in [49, 60]:
            p.ellipse((x-4, 41, x+4, 49), 2, 3)
        for y in range(28, 47, 6):
            p.line((36, y, 42, y), 0, 3)
    elif scene == 'dice':
        p.polygon([(19, 27), (38, 17), (61, 24), (42, 36)], 3)
        p.polygon([(19, 30), (41, 39), (41, 63), (19, 54)], 2)
        p.polygon([(44, 39), (61, 27), (61, 51), (44, 63)], 1)
        p.ellipse((35, 23, 43, 27), 0)
        for i in range(3):
            p.ellipse((22+i*6, 35+i*8, 26+i*6, 39+i*8), 0)
        for i in range(2):
            for j in range(2):
                x, y = 47+i*8, 40+j*11-i*5
                p.ellipse((x, y, x+3, y+3), 3)
    elif scene == 'paw':
        for x, y in [(21, 35), (33, 25), (47, 25), (59, 35)]:
            p.ellipse((x-5, y-7, x+5, y+7), 2, 3, 2)
        p.ellipse((23, 44, 44, 60), 3)
        p.ellipse((36, 44, 57, 60), 3)
        p.ellipse((29, 35, 51, 56), 3)
    elif scene == 'fist':
        p.polygon([(20, 39), (25, 25), (53, 24), (61, 31), (61, 48),
                   (53, 57), (53, 64), (30, 64), (30, 57), (20, 46)], 2)
        for i, y in enumerate([26, 20, 23, 28]):
            x = 23+i*10
            p.rounded_rectangle((x, y, x+9, 41), 3, 3, 0)
        p.polygon([(22, 32), (42, 33), (41, 42), (31, 41), (38, 50),
                   (29, 56), (19, 46)], 3, 0)
        p.line((31, 59, 52, 59), 0, 2)
    elif scene == 'gem':
        p.polygon([(15, 32), (27, 21), (53, 21), (65, 32), (40, 62)], 2)
        p.polygon([(29, 32), (40, 21), (51, 32), (40, 62)], 3)
        p.line((15, 32, 65, 32), 1, 2)
        p.polygon([(15, 32), (29, 32), (40, 62)], 1)
    elif scene == 'medal':
        p.polygon([(18, 15), (32, 15), (40, 30), (48, 15), (62, 15),
                   (43, 49), (37, 49)], 2)
        p.ellipse((22, 30, 58, 66), 2, 3, 3)
        p.polygon([(40, 35), (44, 44), (54, 44), (46, 50), (49, 60),
                   (40, 54), (31, 60), (34, 50), (26, 44), (36, 44)], 0)
    elif scene == 'cross':
        p.rectangle((33, 19, 47, 61), 3)
        p.rectangle((19, 33, 61, 47), 3)
    else:
        p.polygon([(40, 14), (57, 14), (42, 34), (60, 34), (24, 70),
                   (34, 44), (21, 44)], 2)
        p.polygon([(40, 14), (50, 14), (35, 37), (54, 37), (24, 70),
                   (34, 44), (21, 44)], 3)
