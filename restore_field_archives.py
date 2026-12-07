"""Restore shared gzip field archives without overwriting existing local results."""
import gzip
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent

def main():
    for metadata_path in (ROOT / 'runs').rglob('cavity.dat.archive.json'):
        archive = metadata_path.with_name('cavity.dat.gz')
        destination = archive.with_suffix('')
        if destination.exists():
            print(f'Skipped existing field: {destination.relative_to(ROOT)}')
            continue
        metadata = json.loads(metadata_path.read_text())
        if not archive.exists():
            joined = archive.with_name(archive.name + '.joining')
            with joined.open('xb') as output:
                for part in metadata['parts']:
                    name = part['file']
                    if Path(name).name != name:
                        raise ValueError('Invalid archive part name')
                    path = archive.with_name(name)
                    with path.open('rb') as source:
                        if hashlib.file_digest(source, 'sha256').hexdigest() != part['sha256']:
                            raise ValueError(f'Archive part checksum mismatch: {path}')
                    with path.open('rb') as source:
                        shutil.copyfileobj(source, output, length=1024*1024)
            with joined.open('rb') as source:
                if hashlib.file_digest(source, 'sha256').hexdigest() != metadata['compressed_sha256']:
                    raise ValueError('Joined archive checksum mismatch')
            joined.rename(archive)
        temporary = destination.with_name(destination.name + '.restoring')
        if temporary.exists():
            raise FileExistsError(temporary)
        with gzip.open(archive, 'rb') as source, temporary.open('xb') as output:
            shutil.copyfileobj(source, output, length=1024*1024)
        with temporary.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if digest != metadata['uncompressed_sha256']:
            raise ValueError(f'Archive checksum mismatch: {archive}')
        # Another process may have created an output while decompression ran.
        if destination.exists():
            raise FileExistsError(f'Field appeared during restoration: {destination}')
        temporary.rename(destination)
        print(f'Restored and verified: {destination.relative_to(ROOT)}')

if __name__ == '__main__':
    main()
