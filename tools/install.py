"""Package the graphical launcher and install it on a mounted N8 card."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'launcher'))
import library

VERSION = 'v1.3.0-beta'
RELEASE = f'OpenFirmware-N8-{VERSION}'
URL = ('https://github.com/LuiskAycardi/OpenFirmware-EverDrive-N8-ChinaVersion'
       f'/releases/download/{VERSION}/{RELEASE}.zip')
SHA256 = 'c72f7e77bc32fd796b0b4418e22f47d710e2537c6d827ab2ce90a57b3a551ab1'
BUILD = ROOT/'build'
LAUNCHER = ROOT/'launcher/build'
MAPPERS = [f'MAPS/{n}.RBF' for n in (*range(100, 110), 254, 255)]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def firmware(catalogue):
    """Only the pinned mapper payloads come from the upstream binary release."""
    BUILD.mkdir(exist_ok=True)
    archive = BUILD/(RELEASE+'.zip')
    if not archive.exists():
        with TemporaryDirectory(dir=BUILD) as temp:
            download = Path(temp)/archive.name
            subprocess.run(['curl', '-fsSL', '--max-time', '90', '--retry', '2',
                            '-o', download, URL], check=True)
            if digest(download) != SHA256:
                raise ValueError('Unexpected mapper archive checksum')
            download.replace(archive)
    if digest(archive) != SHA256:
        raise ValueError(f'Corrupt cached release at {archive}')
    with ZipFile(archive) as z:
        files = {p: z.read(f'{RELEASE}/SD/EDFC/{p}') for p in ['MAPROUT.BIN', *MAPPERS]}
    for p in ('NSFPLAY.BIN', 'LANG.BIN'):
        files[p] = (ROOT/'openfirmware/os/build'/p).read_bytes()
    files['OS.BIN'] = (LAUNCHER/'OS.BIN').read_bytes()
    files['LIBRARY.BIN'] = catalogue.read_bytes()
    if len(files['OS.BIN']) != 57344 or not files['LIBRARY.BIN'].startswith(b'N8L3'):
        raise ValueError('Unexpected launcher or catalogue format')
    return files


def populate(dest, files):
    dest.mkdir(exist_ok=True)
    for folder in ('MAPS', 'SAVE', 'STATES'):
        (dest/folder).mkdir(exist_ok=True)
    for name, data in files.items():
        (dest/name).write_bytes(data)
    verify(dest, files)


def verify(dest, files):
    for name, data in files.items():
        if (dest/name).read_bytes() != data:
            raise OSError(f'Verification failed for {dest/name}')


def check_mount(card):
    if not card.is_mount() or card == Path('/'):
        raise ValueError('Pass the root of a mounted FAT card')
    fs = subprocess.check_output(['findmnt', '-nro', 'FSTYPE', '--mountpoint', card], text=True)
    if fs.strip() != 'vfat':
        raise ValueError('N8 install requires a FAT card')
    return card.stat().st_dev


def deploy(card, files, device):
    active, stage = card/'EDFC', card/'N8NEW'
    backup = next(card/f'N8B{i:04}' for i in range(1, 10000) if not (card/f'N8B{i:04}').exists())
    if card.stat().st_dev != device:
        raise ValueError('Card changed while building')
    stage.mkdir()  # Never reuse an incomplete installation.
    populate(stage, files)
    if active.exists():
        # Keep saves, states and any user files. Only replace firmware files.
        for src in active.rglob('*'):
            dest = stage/src.relative_to(active)
            if src.is_dir():
                dest.mkdir(exist_ok=True)
            elif not dest.exists():
                shutil.copyfile(src, dest)
                if digest(src) != digest(dest):
                    raise OSError(f'Failed to preserve {src}')
    subprocess.run(['sync', '-f', card], check=True)
    if active.exists():
        active.rename(backup)
    try:
        stage.rename(active)
        subprocess.run(['sync', '-f', card], check=True)
        verify(active, files)
    except BaseException:
        if active.exists() and not stage.exists():
            active.rename(stage)
        if backup.exists():
            backup.rename(active)
        raise
    if backup.exists():
        print('Previous installation saved in', backup)
    print('Verified', active, '— safely unmount the card before removing it.')


def main():
    args = argparse.ArgumentParser(description=__doc__)
    sub = args.add_subparsers(dest='command', required=True)
    sub.add_parser('package')
    sub.add_parser('install').add_argument('mount', type=Path)
    opts = args.parse_args()
    if opts.command == 'package':
        populate(BUILD/'EDFC', firmware(LAUNCHER/'LIBRARY.BIN'))
        print('Verified', BUILD/'EDFC')
        return
    card = opts.mount.resolve(strict=True)
    device = check_mount(card)
    # Index the actual paths on this card. Never copy, rename or replace a ROM.
    with TemporaryDirectory() as temp:
        library.build(card, Path(temp))
        files = firmware(Path(temp)/'LIBRARY.BIN')
    deploy(card, files, device)


if __name__ == '__main__':
    main()
