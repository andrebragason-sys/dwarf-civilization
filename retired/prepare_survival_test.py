"""Prepare a new, verified test save without overwriting any existing save."""
import hashlib
import json
import os
from pathlib import Path
import shutil
from fortress_ai import ROOT


def manifest(folder):
    records = {}
    for path in sorted(folder.rglob('*')):
        if path.is_symlink():
            raise RuntimeError('Unexpected link in save folder')
        if path.is_file():
            records[str(path.relative_to(folder))] = hashlib.sha256(path.read_bytes()).hexdigest()
    if not records:
        raise RuntimeError('Empty save folder')
    return records


def verified_copy(source, target):
    expected = manifest(source)
    if not target.exists():
        shutil.copytree(source, target)
    actual = manifest(target)
    if actual != expected:
        raise RuntimeError('Existing destination differs; refusing overwrite: ' + str(target))
    return expected


def main():
    saves = Path(os.environ['APPDATA']) / 'Bay 12 Games' / 'Dwarf Fortress' / 'save'
    source = ROOT / 'TestFortress' / 'earlier-autosave'
    target = saves / 'DC-survival-test-2026-12-05'
    backup = ROOT / 'TestFortress' / 'preserved-autosave-3-before-survival'
    original = verified_copy(saves / 'autosave 3', backup)
    copied = verified_copy(source, target)
    report = {'approval': 'User explicitly approved loading a separate earlier-save copy and running survival tests.',
              'source': str(source), 'test_save': str(target), 'original_backup': str(backup),
              'original_manifest': original, 'test_manifest': copied, 'loaded': False,
              'boundary': 'Copying saves does not certify the test fortress has viable starting supplies.'}
    (ROOT / 'TestFortress' / 'survival-test-setup.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({'test_save': str(target), 'test_files': len(copied), 'original_backup_files': len(original), 'verified': True}))


if __name__ == '__main__':
    main()
