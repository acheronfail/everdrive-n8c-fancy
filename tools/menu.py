#!/usr/bin/python3
"""Menú del OS local en el modelo del N8, desde el salto de la BIOS a $8000."""
import argparse
from functools import lru_cache
import mmap
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image

TOOLS = Path(__file__).resolve().parents[1] / 'openfirmware/tools'
BUILD = TOOLS.parent / 'os/build'
sys.path[:0] = [str(TOOLS / 'bios'), str(TOOLS / 'consola/rom')]
from maquina import Maquina, SD
from hacer_rom import PALETA_NES

BOTONES = dict(a=128, b=64, select=32, start=16, up=8, down=4, left=2, right=1)


def tarjeta(juegos, sistema=None):
    """FAT32 sin MBR. Solo la imagen temporal recibe escrituras del emulador."""
    entradas = sorted(p for p in juegos.iterdir() if not p.name.startswith('.'))
    if not entradas or any(p.name.upper() == 'EDFC' for p in entradas):
        sys.exit('Expected games and folders without EDFC in ' + str(juegos))
    def tamano(p):
        if p.is_dir():
            return sum(tamano(hijo) for hijo in p.iterdir())
        return p.stat().st_size

    total = sum(tamano(p) for p in entradas)
    sectores = max(131072, (total * 5 // 4 + 511) // 512)
    with tempfile.TemporaryDirectory() as tmp:
        img = Path(tmp) / 'sd.img'

        def ejecutar(cmd, *args):
            subprocess.run([cmd, '-i', img, *args], check=True)

        ejecutar('mformat', '-C', '-F', '-T', str(sectores), '::')
        ejecutar('mmd', '::EDFC', '::EDFC/MAPS', '::EDFC/SAVE')
        if sistema is None:
            ejecutar('mcopy', BUILD / 'OS.BIN', BUILD / 'LANG.BIN', BUILD / 'NSFPLAY.BIN', '::EDFC/')
        else:
            for nombre, ruta in sistema.items():
                ejecutar('mcopy', ruta, '::EDFC/' + nombre)
        ejecutar('mcopy', '-s', *entradas, '::/')
        # SD normalmente hace una copia en memoria. Mapear la imagen evita duplicar la colección.
        sd = SD(b'')
        with img.open('rb') as f:
            sd.img = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_COPY)
        return sd


def arrancar(sd, build=BUILD):
    # Estado de entrada de docs/bios-n8-clon.md §1. Sin volcado de la BIOS ni RBF.
    m = Maquina(bytes(0x4000), sd)
    os_bin = (build / 'OS.BIN').read_bytes()
    m.prgram[-len(os_bin):] = os_bin
    m.cpld.update({2: 9, 6: 1, 9: 1, 10: 1})
    m.sel, m.m4402, m.fpga[129] = 9, 3, 15
    m.cpu.a, m.cpu.x, m.cpu.s = 1, 0xFF, 0xFB
    m.cpu.setp(0x35)
    m.cpu.pc = 0x8000
    m.ROJO = True
    return m


def fotograma(m, botones):
    m.pad = botones
    if m.correr(9000, nmi_cada=9000) != 'limite':
        raise RuntimeError(f'Illegal opcode: {m.cpu.ilegal}')


def esperar(m, etiquetas):
    # «antes» sigue pulsado mientras escanear ordena la carpeta. Luego hay que subir la
    # página y esperar los 12 fotogramas de info_tick y la lectura de la cabecera iNES.
    libres = 0
    for _ in range(3000):
        fotograma(m, 0)
        if m.ppu_mask & 8 and not m.ram[etiquetas['antes']] and not m.ram[etiquetas['filas_pend']]:
            libres += 1
            if libres == 24:
                return
        else:
            libres = 0
    sys.exit('Menu timed out\n' + m.pantalla())


@lru_cache(maxsize=1024)
def linea(a, b, offset=0):
    """Ocho píxeles de una tesela a partir de los dos planos de la CHR."""
    return bytes(offset + v if v else 0 for x in range(7, -1, -1)
                 for v in [(a >> x & 1) | ((b >> x & 1) << 1)])


def pantalla(m):
    """Fondo del menú sin scroll. Bancos CHR según hdl/rtl/n8_os_iface.v."""
    rojo = m.rojas()
    info = m.fpga[143]
    pixeles = bytearray()
    for fila in range(30):
        banco = m.fpga[130]
        if fila not in rojo:
            banco += 1 if (info & 0x9F) == fila else -1
        tiles = m.nt[fila * 32:(fila + 1) * 32]
        grupos = []
        for x in range(32):
            attr = m.nt[960 + fila//4*8 + x//4]
            shift = (fila & 2)*2 + (x & 2)
            grupos.append(((attr >> shift) & 3) * 4)
        for y in range(8):
            for tile, offset in zip(tiles, grupos):
                i = (banco & 127) * 4096 + tile * 16 + y
                pixeles.extend(linea(m.chr[i], m.chr[i + 8], offset))
    img = Image.frombytes('P', (256, 240), bytes(pixeles))
    img.putpalette(b''.join(bytes(PALETA_NES[c & 63]) for c in m.pal[:16]))
    return img.resize((768, 720), Image.NEAREST)


def ventana(m, step=fotograma, build=BUILD, title='N8  ·  A / B   Space + Enter (Options)   F12 (Screenshot)'):
    import gi
    gi.require_version('Gtk', '3.0')
    from gi.repository import Gtk, Gdk, GdkPixbuf, GLib

    teclas = {'a': 'a', 'b': 'b', 'Return': 'start', 'space': 'select',
              'Up': 'up', 'Down': 'down', 'Left': 'left', 'Right': 'right'}
    pulsados = set()
    win = Gtk.Window(title=title)
    win.set_default_size(768, 720)
    vista = Gtk.Image()
    win.add(vista)

    def tecla(_, evento):
        nombre = Gdk.keyval_name(Gdk.keyval_to_lower(evento.keyval))
        if nombre == 'Escape' and evento.type == Gdk.EventType.KEY_PRESS:
            win.destroy()
        elif nombre == 'F12' and evento.type == Gdk.EventType.KEY_PRESS and m.ppu_mask & 8:
            pantalla(m).save(build / 'menu.png')
        elif nombre in teclas:
            if evento.type == Gdk.EventType.KEY_PRESS:
                pulsados.add(teclas[nombre])
            else:
                pulsados.discard(teclas[nombre])

    def dibujar():
        if m.ppu_mask & 8:
            rgb = pantalla(m).convert('RGB')
            pix = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(rgb.tobytes()), GdkPixbuf.Colorspace.RGB,
                                                 False, 8, rgb.width, rgb.height, rgb.width * 3)
            vista.set_from_pixbuf(pix)
        else:
            vista.clear()

    def paso():
        step(m, sum(BOTONES[b] for b in pulsados))
        dibujar()
        return True

    win.connect('destroy', Gtk.main_quit)
    win.connect('key-press-event', tecla)
    win.connect('key-release-event', tecla)
    win.connect('focus-out-event', lambda *_: pulsados.clear())
    dibujar()
    win.show_all()
    GLib.timeout_add(16, paso)
    Gtk.main()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--games', type=Path, required=True)
    p.add_argument('--screenshot', type=Path)
    p.add_argument('buttons', nargs='*', help='e.g. right a down, or select+start')
    args = p.parse_args()
    if not args.games.is_dir():
        p.error(f'No game folder at {args.games}. Set GAMES to a directory containing your ROMs.')
    acciones = []
    for accion in args.buttons:
        botones = set(accion.lower().split('+'))
        if not botones <= BOTONES.keys():
            p.error(f'Unknown button in {accion}')
        acciones.append(sum(BOTONES[b] for b in botones))
    etiquetas = {nombre.lstrip('.'): int(dire, 16)
                 for tipo, dire, nombre in map(str.split, (BUILD / 'os.lbl').read_text().splitlines())
                 if tipo == 'al'}
    m = arrancar(tarjeta(args.games))
    esperar(m, etiquetas)
    if not m.ram[etiquetas['ovl_ok']] or not m.rojas():
        sys.exit('Could not load OS overlays or directory\n' + m.pantalla())
    for mascara in acciones:
        for _ in range(2):
            fotograma(m, mascara)
        esperar(m, etiquetas)
    if args.screenshot:
        print(m.pantalla())
        pantalla(m).save(args.screenshot)
    else:
        ventana(m)


if __name__ == '__main__':
    main()
