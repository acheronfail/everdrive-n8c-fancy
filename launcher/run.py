"""Run the 6502 launcher with the repo cartridge model and a private virtual card."""
import argparse
from pathlib import Path
import sys
import tempfile
import struct

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / 'build'
sys.path.insert(0, str(ROOT.parent / 'tools'))
import menu


def card():
    # The model consumes configuration bytes but does not execute RTL. These
    # two fixtures are private to the simulation and never go in a release.
    with tempfile.TemporaryDirectory() as temp:
        route, config = Path(temp)/'map.bin', Path(temp)/'model.rbf'
        route.write_bytes(bytes([100])*1024)
        config.write_bytes(bytes(512))
        return menu.tarjeta(BUILD/'games', {'OS.BIN': BUILD/'OS.BIN',
                                           'LIBRARY.BIN': BUILD/'LIBRARY.BIN',
                                           'MAPROUT.BIN': route, 'MAPS/100.RBF': config})


def frame(m, buttons):
    m.pad = buttons
    state = m.correr(9000, parar=lambda machine: machine.mapper != 255, nmi_cada=9000)
    if state == 'ilegal':
        raise RuntimeError(f'Illegal opcode at {m.cpu.ilegal}')
    if state == 'parada':
        print(f'Game handoff, mapper {m.mapper}. Returning to launcher.', flush=True)
        if m.expected:
            rom = m.expected
            start = 16 + (512 if rom[6] & 4 else 0)
            prg, chr_size = rom[4] * 16384, rom[5] * 8192
            assert m.mapper == (rom[6] >> 4 | rom[7] & 240)
            assert m.prgrom[:prg] == rom[start:start+prg]
            assert m.chr[:chr_size] == rom[start+prg:start+prg+chr_size]
        m.launches.append(m.mapper)
        m.reset_consola()
        m.ram[m.labels['ready']] = 0


def read(m, name, size=1):
    addr = m.labels[name]
    return int.from_bytes(m.ram[addr:addr+size], 'little')


def press(m, button=None):
    if button:
        for _ in range(2):
            frame(m, menu.BOTONES[button])
    quiet = 0
    for _ in range(4000):
        frame(m, 0)
        if read(m, 'ready') and not read(m, 'antes'):
            quiet += 1
            if quiet == 2:
                if read(m, 'error_code'):
                    raise RuntimeError(m.pantalla())
                return
        else:
            quiet = 0
    raise RuntimeError(f'Launcher timeout, PC={m.cpu.pc:04x}\n{m.pantalla()}')


def capture(m, name):
    menu.pantalla(m).save(BUILD / (name+'.png'))


def boot():
    m = menu.arrancar(card(), BUILD)
    m.labels = {name.lstrip('.'): int(addr, 16)
                for kind, addr, name in map(str.split, (BUILD/'os.lbl').read_text().splitlines())
                if kind == 'al'}
    m.launches = []
    m.expected = None
    return m


def type_query(m, text):
    for char in text:
        target = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'.index(char)
        for _ in range(9):
            diff = (target - read(m, 'key')) % 36
            if not diff:
                break
            if diff >= 32:
                direction = 'left'
            elif diff >= 18:
                direction = 'up'
            elif diff >= 5:
                direction = 'down'
            else:
                direction = 'right'
            press(m, direction)
        assert read(m, 'key') == target
        press(m, 'a')


def key_parts(row):
    raw = row[1:].rstrip(b'\0')
    title = bytes(b & 127 if b & 127 >= 10 else b'  IIIVVVVI'[b & 127] for b in raw)
    alias = bytes((b & 127) if b >= 138 else (b & 127)+48 for b in raw if b >= 128)
    return title, alias


def test_results(m, data, ids, keys, start, query):
    """Check the unpersonalised hit order and rendered rows on a fresh profile."""
    type_query(m, query)
    term = query.encode()
    official_end = int.from_bytes(data[28:30], 'little')
    picks = struct.unpack_from('<8H', data, 12)
    groups = [[], [], [], []]
    for i in ids:
        row = keys[i*32:(i+1)*32]
        title, alias = key_parts(row)
        if not term:
            groups[3].append(i)
        elif term == title or term == alias:
            groups[0].append(i)
        elif term in title:
            initial = row[1+title.index(term)] & 128
            if initial and i < official_end:
                groups[1 if i in picks and len(term) >= 3 else 2].append(i)
            else:
                groups[3].append(i)
    hits = sum(groups, [])
    assert read(m, 'count', 2) == len(hits)
    addr = m.labels['matches']
    assert hits == [m.rd(a) + 256*m.rd(a+1) for a in range(addr, addr+2*len(hits), 2)]

    def check_rows(pos, live=False):
        assert read(m, 'position', 2) == pos and read(m, 'current', 2) == hits[pos]
        assert bool(read(m, 'keyboard')) == live and not read(m, 'preview')
        size, top = (4, 17) if live else (8, 9)
        for row in range(size):
            idx = pos - pos % size + row
            offset = (top+2*row)*32+2
            tiles = m.nt[offset:offset+27]
            if idx >= len(hits):
                assert tiles == b' '*27
                continue
            rec = start + hits[idx]*3072
            label = data[rec+480:rec+504]
            badge = (30, 31, 97, 103, 107, 110, 111)[data[rec+504]]
            if idx == pos and not live:
                assert tiles == bytes([badge, 27, *(v+84 for v in label), 28])
            else:
                assert tiles == bytes([badge, 32]) + label + b' '
        if not live:
            assert m.nt[6*32+19:6*32+30] == f'{pos+1:4} / {len(hits):4}'.encode()

    if query:
        check_rows(0, live=True)
    capture(m, 'search')
    press(m, 'start')
    check_rows(0)
    press(m, 'up')
    check_rows(len(hits)-1)
    press(m, 'down')
    check_rows(0)
    if len(hits) > 8:
        press(m, 'left')
        check_rows((len(hits)-1)//8*8)
        press(m, 'right')
        press(m, 'right')
        check_rows(8)
        press(m, 'up')
        check_rows(7)
        press(m, 'down')
        check_rows(8)
        press(m, 'left')
        check_rows(0)
    press(m, 'down')
    pos = 1 % len(hits)
    check_rows(pos)
    press(m, 'select')
    assert m.nt[(9+2*pos)*32+29] == 102
    capture(m, 'results')
    page = bytes(m.nt)
    press(m, 'a')
    assert read(m, 'preview') and read(m, 'current', 2) == hits[pos]
    press(m, 'b')
    assert bytes(m.nt) == page
    press(m, 'select')
    assert m.nt[(9+2*pos)*32+29] == 32
    press(m, 'b')
    if query:
        check_rows(pos, live=True)
    press(m, 'start')
    check_rows(pos)
    press(m, 'b')
    assert read(m, 'keyboard')


def hold(m, button, frames):
    for _ in range(frames):
        frame(m, menu.BOTONES[button])
    press(m)


def test(m):
    """Drive only the controller. Check the selected catalogue ID, CHR and mapper."""
    data = (BUILD/'LIBRARY.BIN').read_bytes()
    start = 4608 + 512*data[7]
    games = int.from_bytes(data[4:6], 'little') - data[6]
    picks = list(struct.unpack_from('<8H', data, 12))[:min(games, 8)]
    assert read(m, 'count', 2) == len(picks)
    assert read(m, 'current', 2) == picks[0]
    capture(m, 'home')
    press(m, 'up')
    assert read(m, 'position', 2) == len(picks)-1
    press(m, 'down')
    press(m, 'select')
    press(m, 'right')
    assert read(m, 'count', 2) == 1
    press(m, 'select')
    assert read(m, 'count', 2) == 0
    press(m, 'right')
    assert read(m, 'keyboard')
    keys = data[4608:start]
    ids = range(data[6], games+data[6])
    titles = {i: key_parts(keys[i*32:(i+1)*32]) for i in ids}
    if all(b'ZZZ' not in title and alias != b'ZZZ' for title, alias in titles.values()):
        type_query(m, 'ZZZ')
        press(m, 'start')
        assert read(m, 'keyboard') and not read(m, 'count', 2) and b'NO MATCHES' in m.nt
        hold(m, 'b', 100)
    assert not read(m, 'qlen') and read(m, 'count', 2) == games
    for query, aliases in [('ZELDA2', (b'Z2',)), ('ZELDAII', (b'Z2',)),
                           ('TMNT', (b'TMNT', b'TMNT2', b'TMNT3')), ('TMNT2', (b'TMNT2',))]:
        expected = {i for i in ids if titles[i][1] in aliases and
                    (not query.startswith('ZELDA') or titles[i][0].startswith(b'ZELDAII'))}
        if expected:
            type_query(m, query)
            count = read(m, 'count', 2)
            addr = m.labels['matches']
            hits = [m.rd(a) + 256*m.rd(a+1) for a in range(addr, addr+2*count, 2)]
            assert expected.issubset(hits)
            if query == 'TMNT2':
                assert hits[0] in expected
            hold(m, 'b', 180)
    mario = next((i for i in ids if titles[i] == (b'SUPERMARIOBROS3', b'SMB3')), None)
    target = mario or data[6]
    test_results(m, data, ids, keys, start, 'MARIO' if mario else '')
    if mario:
        type_query(m, '3')
        assert read(m, 'current', 2) == target
        hold(m, 'b', 180)
        assert not read(m, 'qlen') and read(m, 'keyboard')
        press(m, 'select')
        assert read(m, 'qlen') == 5
        hold(m, 'b', 180)
        type_query(m, 'SMB3')
        assert read(m, 'current', 2) == target
        capture(m, 'aliases')
    press(m, 'start')
    assert not read(m, 'keyboard')
    for _ in range(read(m, 'count', 2)):
        if read(m, 'current', 2) == target:
            break
        press(m, 'down')
    assert read(m, 'current', 2) == target
    press(m, 'a')
    assert read(m, 'preview')
    pos = start + target*3072
    # For the original game in the local collection, also prove that both
    # launches actually loaded the PRG and CHR from the corresponding backup.
    games_root = BUILD/'games'
    for original in games_root.rglob('*.nes'):
        path = b'\0'.join(p.upper().encode()[:64] for p in original.relative_to(games_root).parts)
        if data[pos+160:pos+480].rstrip(b'\0') == path:
            m.expected = original.read_bytes()
            break
    assert m.expected
    slot = struct.unpack_from('<H', data, 512+target*2)[0] & 2047
    assert 0 < slot < 1984
    assert m.nt[14*32+14] == (30,31,97,103,107,110,111)[data[pos+504]]
    assert m.chr[0x7f740:0x80000] == data[pos+512:pos+512+2240]
    assert m.nt[960:1024] == data[pos+96:pos+160]
    press(m, 'select')
    press(m, 'left')
    assert read(m, 'count', 2) == 1 and read(m, 'current', 2) == target
    capture(m, 'favourites')
    press(m, 'a')
    assert len(m.launches) == 1 and read(m, 'current', 2) == target
    assert int.from_bytes(m.prgram[0x10306:0x10308], 'little') == slot
    assert m.prgram[0x10308+slot//8] & (1 << (slot%8))
    assert bytes([17, 4, 15, 11, 0, 24]) in m.nt
    capture(m, 'replay')
    press(m, 'start')
    assert len(m.launches) == 2 and m.launches[0] == m.launches[1]
    assert read(m, 'current', 2) == target
    print('Verified mapper, PRG and CHR against the original ROM twice')
    m.expected = None
    if games >= 3:
        # Favourites return to their row, including after a deletion.
        for _ in range(2):
            press(m, 'down')
            press(m, 'select')
        press(m, 'right')
        assert read(m, 'count', 2) == 3
        press(m, 'down')
        capture(m, 'favourites')
        press(m, 'select')
        assert read(m, 'position', 2) == 1 and read(m, 'count', 2) == 2
        press(m, 'left')
        assert read(m, 'position', 2) == 2
        press(m, 'right')
        assert read(m, 'position', 2) == 1
        if read(m, 'current', 2) == target:
            press(m, 'up')
        selected = read(m, 'current', 2)
        assert selected != target
        press(m, 'start')
        assert len(m.launches) == 3 and read(m, 'current', 2) == selected
        capture(m, 'recent')
        press(m, 'down')
        assert read(m, 'current', 2) == target
        press(m, 'start')
        assert read(m, 'current', 2) == target and len(m.launches) == 4
        press(m, 'down')
        assert read(m, 'current', 2) == selected
        press(m, 'b')
    test_browse(m, data, ids, keys)
    assert not any(ev[0] == 'ESCRITURA_EN_FLASH' for ev in m.log)
    print(f'Passed: {games} games, navigation, live search, result pages, favourites, cover, launch, replay, folders')


def test_browse(m, data, ids, keys):
    def taps(*buttons):
        for button in buttons:
            press(m, button)

    def check(expected):
        addr = m.labels['matches']
        assert read(m, 'count', 2) == len(expected)
        assert expected == [m.rd(a) + 256*m.rd(a+1) for a in range(addr, addr+2*len(expected), 2)]

    tags = {i: struct.unpack_from('<H', data, 512+i*2)[0] >> 11 for i in ids}
    official = [i for i in ids if i < struct.unpack_from('<H', data, 28)[0]]
    taps('left')
    capture(m, 'browse')
    taps('a')
    pool = official or list(ids)
    seen = []
    for _ in range(6):
        game = read(m, 'current', 2)
        assert game in pool and game not in seen[:min(4, len(pool)-1)]
        seen.insert(0, game)
        taps('down')
    capture(m, 'surprise')
    taps('b', 'down', 'a')
    check(list(ids))
    taps('b', 'down', 'a')
    check(official)
    taps('b', 'down', 'a', 'up', 'right')
    capture(m, 'letters')
    taps('a')
    check([i for i in ids if keys[i*32+1] & 127 == ord('S')])
    taps('b', 'b', 'down', 'a')
    capture(m, 'genres')
    for group in range(1, 9):
        taps('a')
        check([i for i in ids if tags[i] & 15 == group])
        taps('b', 'down')
    taps('b', 'down', 'a')
    check([i for i in ids if tags[i] & 16])
    capture(m, 'multiplayer')
    taps('b', 'down', 'a')
    check([i for i in ids if tags[i] & 15 == 9])
    taps('b', 'down', 'a')
    check([i for i in range(1, ids.stop) if not keys[i*32]])
    capture(m, 'folders')
    if data[6] > 1:
        taps('a')
        assert read(m, 'folder') == 1
        capture(m, 'files')
        taps('b')
        assert read(m, 'folder') == 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['menu', 'screenshot', 'test'])
    p.add_argument('buttons', nargs='*')
    args = p.parse_args()
    m = boot()
    profile = BUILD / 'profile.bin'
    if args.action == 'menu' and profile.exists() and profile.stat().st_size in (256, 272):
        saved = profile.read_bytes()
        m.prgram[0x10300:0x10300+len(saved)] = saved
    press(m)
    for b in args.buttons:
        press(m, b)
    if args.action == 'menu':
        menu.ventana(m, frame, BUILD, 'N8   ·   A / B    Space (Favourite)    Enter (Start)    F12 (Capture)')
        profile.write_bytes(m.prgram[0x10300:0x10410])
    elif args.action == 'test':
        test(m)
    else:
        print('Selection', read(m,'current',2), 'of', read(m,'count',2))
        capture(m, 'menu')


if __name__ == '__main__':
    main()
