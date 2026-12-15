"""Audit the library and optionally move entries without rewriting ROMs."""
import argparse
from collections import Counter
import csv
import hashlib
import os
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'launcher'))
from identify import KINDS, scan


def plan(root, games):
    """Reject collisions across long names, firmware prefixes and sidecars."""
    if len(games) + len({p for g in games for p in g.destination.parents}) > 1984:
        raise ValueError('Organised library would exceed the launcher capacity')
    moves, copies = [], []
    targets = set()
    saves = {f.name.casefold(): f for d in ['SAVE', 'STATES']
             for f in (root/'EDFC'/d).glob('*') if f.is_file()}

    def reserve(src, dest, operations):
        if src == dest:
            return
        if dest.exists() or dest.is_symlink() or dest in targets:
            raise FileExistsError(f'Refusing to replace {dest}')
        for parent in dest.relative_to(root).parents:
            parent = root/parent
            if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
                raise ValueError(f'Unsafe destination {parent}')
        targets.add(dest)
        operations.append((src, dest))

    # Check aliases too on a case-sensitive host before copying to a FAT volume.
    occupied = {str(p.relative_to(root)).casefold(): p for p in root.rglob('*')}
    prefixes = set()
    for game in games:
        src, dest = game.path, root/game.destination
        prefix = (dest.parent, dest.name.upper()[:64])
        if prefix in prefixes or not dest.name.isascii() or len(str(game.destination)) > 318:
            raise ValueError(f'Ambiguous or long N8 path: {dest}')
        prefixes.add(prefix)
        reserve(src, dest, moves)
        for ext in ('.png', '.n8c', '.sav', '.srm', '.sst'):
            sibling = occupied.get(str(src.relative_to(root).with_suffix(ext)).casefold())
            if sibling:
                reserve(sibling, dest.with_suffix(sibling.suffix), moves)
        if src.stem.casefold() != dest.stem.casefold():
            for ext in ('.srm', '.sav', '.sst'):
                save = saves.get(src.with_suffix(ext).name.casefold())
                if save:
                    reserve(save, save.with_name(dest.stem+save.suffix), copies)
    seen = set()
    for src, dst in moves + copies:
        key = str(dst.relative_to(root)).casefold()
        if key in seen or key in occupied:
            raise FileExistsError(f'FAT name collision at {dst}')
        seen.add(key)
    return moves, copies


def apply(root, games, moves, copies):
    completed, created = [], []
    try:
        for src, dst in copies:
            with src.open('rb') as source, dst.open('xb') as target:
                created.append(dst)
                shutil.copyfileobj(source, target)
            if src.read_bytes() != dst.read_bytes():
                raise OSError(f'Save verification failed for {dst}')
        for src, dst in moves:
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists() or dst.is_symlink():
                raise FileExistsError(dst)
            if src.is_symlink() and not Path(os.readlink(src)).is_absolute():
                # A relative link must still resolve to the same backup.
                old_target = os.readlink(src)
                dst.symlink_to(os.path.relpath(src.resolve(strict=True), dst.parent))
                src.unlink()
            else:
                old_target = None
                src.rename(dst)
            completed.append((src, dst, old_target))
        for game in games:
            path = root/game.destination
            if hashlib.sha256(path.read_bytes()).hexdigest() != game.digest:
                raise OSError(f'Content changed for {path}')
    except BaseException:
        for src, dst, old_target in reversed(completed):
            if old_target is None:
                dst.rename(src)
            else:
                src.symlink_to(old_target)
                dst.unlink()
        for dst in created:
            dst.unlink()
        raise
    for directory in {p.parent for p, _ in moves} - {root}:
        if directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['identify', 'organise', 'apply'])
    p.add_argument('games', type=Path)
    args = p.parse_args()
    root = args.games.resolve(strict=True)
    games = scan(root)
    report_name = {'identify': 'identification', 'organise': 'organisation', 'apply': 'moves'}
    report = ROOT/'build'/(report_name[args.action]+'.csv')
    report.parent.mkdir(exist_ok=True)
    if args.action == 'apply' and all(g.path == root/g.destination for g in games):
        print('Already organised. No changes required.')
        return
    with report.open('w', newline='') as f:
        out = csv.writer(f)
        out.writerow(['current', 'proposed', 'category', 'source', 'database name', 'sha256', 'review hint'])
        for g in games:
            hint = re.search(r'(?i)hack|\[T[+-]\w+|\[En by|\(Unl\)|\(PD\)', g.path.name)
            out.writerow([g.path.relative_to(root), g.destination, g.kind, g.source, g.release,
                          g.digest, hint[0] if hint and g.kind == 'Unrecognised' else ''])
    counts = Counter(g.kind for g in games)
    print(', '.join(f'{counts[k]} {k}' for k in KINDS))
    print(sum(bool(g.release) for g in games), 'No-Intro matches.', report)
    if args.action != 'identify':
        moves, copies = plan(root, games)
        print(f'{len(moves)} files to move including sidecars, {len(copies)} save copies')
        if args.action == 'apply':
            apply(root, games, moves, copies)
            print('Verified all', len(games), 'ROM checksums after organisation.')


if __name__ == '__main__':
    main()
