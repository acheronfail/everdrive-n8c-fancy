"""Run the 6502 launcher with the repo cartridge model and a private virtual card."""
import argparse
from pathlib import Path
import sys
import tempfile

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


def test_results(m, data, ids, keys, start, query):
    """Compare the ranked index and rendered tiles with the original catalogue."""
    terms = {i: keys[i*32+1:i*32+32].rstrip(b'\0') for i in ids}
    type_query(m, query)
    term = query.encode()
    hits = sorted((i for i in ids if term in terms[i]), key=lambda i: not terms[i].startswith(term))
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
            label = b' '.join(data[rec+n:rec+n+16].strip() for n in range(0, 64, 16)).strip()
            if len(label) > 24:
                label = label[:21] + b'...'
            label = label.ljust(24)
            badge = (30, 31, 97, 103, 107, 110, 111)[data[rec+504]]
            if idx == pos and not live:
                assert tiles == bytes([badge, 27, *(v+84 for v in label), 28])
            else:
                assert tiles == bytes([badge, 32]) + label + b' '
        if not live:
            assert m.nt[6*32+19:6*32+30] == f'{pos+1:4} / {len(hits):4}'.encode()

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
    check_rows(pos, live=True)
    press(m, 'start')
    check_rows(pos)
    press(m, 'start')
    assert read(m, 'keyboard')


def test(m):
    """Drive only the controller. Check the selected catalogue ID, CHR and mapper."""
    data = (BUILD/'LIBRARY.BIN').read_bytes()
    start = 4608 + 512*data[7]
    games = int.from_bytes(data[4:6], 'little') - data[6]
    assert read(m, 'count', 2) == games
    assert read(m, 'current', 2) == data[6]
    capture(m, 'home')
    press(m, 'up')
    assert read(m, 'position', 2) == games-1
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
    if all(b'ZZZ' not in keys[i*32+1:i*32+32] for i in ids):
        type_query(m, 'ZZZ')
        press(m, 'start')
        assert read(m, 'keyboard') and not read(m, 'count', 2) and b'NO MATCHES' in m.nt
        for _ in range(3):
            press(m, 'b')
    assert not read(m, 'qlen') and read(m, 'count', 2) == games
    target = next((i for i in ids if keys[i*32+1:i*32+32].rstrip(b'\0') == b'SUPERMARIOBROS3'), data[6])
    test_results(m, data, ids, keys, start, 'MARIO' if target != data[6] else '')
    if target != data[6]:
        type_query(m, '3')
    else:
        type_query(m, keys[target*32+1:target*32+4].rstrip(b'\0').decode())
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
    slot = int.from_bytes(data[512+target*2:514+target*2], 'little')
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
    press(m, 'down')
    press(m, 'start')
    assert len(m.launches) == 2 and m.launches[0] == m.launches[1]
    if m.expected:
        print('Verified mapper, PRG and CHR against the original ROM twice')
    assert read(m, 'current', 2) == target
    press(m, 'right')
    assert read(m, 'count', 2) == 1 and read(m, 'current', 2) == target
    press(m, 'b')
    press(m, 'left')
    assert read(m, 'tab') == 3
    capture(m, 'folders')
    if data[6] > 1:
        press(m, 'a')
        assert read(m, 'folder') == 1
        capture(m, 'files')
        press(m, 'b')
        assert read(m, 'folder') == 0
    assert not any(ev[0] == 'ESCRITURA_EN_FLASH' for ev in m.log)
    print(f'Passed: {games} games, navigation, live search, result pages, favourites, cover, launch, replay, folders')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['menu', 'screenshot', 'test'])
    p.add_argument('buttons', nargs='*')
    args = p.parse_args()
    m = boot()
    profile = BUILD / 'profile.bin'
    if args.action == 'menu' and profile.exists() and profile.stat().st_size == 256:
        m.prgram[0x10300:0x10400] = profile.read_bytes()
    press(m)
    for b in args.buttons:
        press(m, b)
    if args.action == 'menu':
        menu.ventana(m, frame, BUILD, 'N8   ·   A / B    Space (Favourite)    Enter (Start)    F12 (Capture)')
        profile.write_bytes(m.prgram[0x10300:0x10400])
    elif args.action == 'test':
        test(m)
    else:
        print('Selection', read(m,'current',2), 'of', read(m,'count',2))
        capture(m, 'menu')


if __name__ == '__main__':
    main()
