"""Check that Core and exported Project Pack ZIPs can share an install root."""
import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Source/AuthorTools/Studio'))
from build_tools import tool
from modular_exports import archive_paths


def main():
    if len(sys.argv) < 4:
        raise SystemExit('Usage: test_modular_exports.py CORE.zip PACK1.zip PACK2.zip [...]')
    seen, container_ids, tag_files = set(), set(), set()
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for index, path in enumerate(sys.argv[1:]):
            with zipfile.ZipFile(path) as archive:
                files = set(archive.namelist())
                assert len(files) == len(archive.namelist())
                assert not seen.intersection(files), seen.intersection(files)
                seen.update(files)
                mapping = archive_paths(archive)
                manifest, = (name for name in mapping if name.endswith('-manifest.json'))
                rows = json.loads(archive.read(mapping[manifest]))['files']
                assert set(mapping) - {manifest} == {row['path'] for row in rows}
                for row in rows:
                    assert hashlib.sha256(archive.read(mapping[row['path']])).hexdigest() == row['sha256']
                assert any('/Scripts/' in name for name in files) == (index == 0)
                assert any('/CurrencyPacks/' in name for name in files) == (index != 0)
                archive.extractall(work / 'Game')
            for name in files:
                path = work / 'Game' / name
                if path.suffix == '.utoc':
                    retoc = tool('retoc.exe')
                    subprocess.run([retoc, 'verify', path], check=True, capture_output=True)
                    raw = work / path.stem
                    subprocess.run([retoc, 'unpack-raw', path, raw], check=True, capture_output=True)
                    chunk, = (raw / 'chunks').glob('*00000006')
                    assert chunk.name not in container_ids and chunk.read_bytes()[8:16].hex() == chunk.name[:16]
                    container_ids.add(chunk.name)
                if name.endswith('_999_P.pak'):
                    virtual = subprocess.check_output([tool('repak.exe'), 'list', path], text=True).strip()
                    assert '/Config/Tags/' in virtual and virtual not in tag_files
                    tag_files.add(virtual)
    print(f'Co-extraction passed: {len(seen)} files, {len(container_ids)} distinct IoStore containers, '
          f'{len(tag_files)} distinct tag files.')


if __name__ == '__main__':
    main()
