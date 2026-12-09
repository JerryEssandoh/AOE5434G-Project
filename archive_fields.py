"""Share complete field zones as verified small gzip chunks; never edit raw fields."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parent

def complete_prefix(path, nodes):
    size = path.stat().st_size
    length = min(size, 64*1024*1024)
    while True:
        start = size-length
        with path.open('rb') as stream:
            stream.seek(start)
            data = stream.read(length)
        offset, zone, count, cutoff, final_iteration = start, None, 0, None, None
        for line in data.splitlines(keepends=True):
            offset += len(line)
            if not line.endswith(b'\n'):
                break
            if line.startswith(b'zone '):
                zone = int(line.split(b'n=')[1].split()[0]); count = 0
            elif zone is not None and line[:1] in b'0123456789-':
                count += 1
                if count == nodes:
                    cutoff, final_iteration = offset, zone
        if cutoff is not None:
            return cutoff, final_iteration, size
        if length == size:
            raise ValueError(f'No complete field zone: {path}')
        length = min(size, length*2)

def archive(path):
    path = path.resolve()
    assert path.is_relative_to(ROOT / 'runs') and path.name == 'cavity.dat'
    manifest = json.loads((path.parent / 'manifest.json').read_text())
    s = manifest['source_settings']
    cutoff, iteration, observed_size = complete_prefix(path, s['imax']*s['jmax'])
    metadata_path = path.with_name('cavity.dat.archive.json')
    old = json.loads(metadata_path.read_text()) if metadata_path.exists() else {}
    if old.get('uncompressed_size_bytes') == cutoff:
        print('Archive already current:', path.parent.name, flush=True)
        return path
    compressed_path = path.with_suffix('.dat.gz')
    temporary = compressed_path.with_name(compressed_path.name+'.writing')
    digest = hashlib.sha256()
    with path.open('rb') as source, temporary.open('wb') as destination:
        with gzip.GzipFile(filename='', mode='wb', compresslevel=3, fileobj=destination, mtime=0) as output:
            remaining = cutoff
            while remaining:
                data = source.read(min(1024*1024, remaining))
                if not data: raise ValueError('Raw field was truncated during capture')
                remaining -= len(data); digest.update(data); output.write(data)
    with gzip.open(temporary,'rb') as stream:
        assert hashlib.file_digest(stream,'sha256').hexdigest() == digest.hexdigest()
    temporary.replace(compressed_path)
    parts = []; compressed_digest=hashlib.sha256()
    with compressed_path.open('rb') as stream:
        index=1
        while True:
            data=stream.read(50*1024*1024)
            if not data: break
            part=path.with_name(f'cavity.dat.gz.part{index:03d}')
            staging=part.with_name(part.name+'.writing');staging.write_bytes(data);staging.replace(part)
            parts.append(dict(file=part.name,sha256=hashlib.sha256(data).hexdigest(),size_bytes=len(data)))
            compressed_digest.update(data);index+=1
    names={p['file'] for p in parts}
    for previous in old.get('parts',[]):
        name=previous['file']
        assert re.fullmatch(r'cavity\.dat\.gz\.part\d+',name)
        if name not in names: path.with_name(name).unlink()
    metadata=dict(uncompressed_file='cavity.dat',uncompressed_sha256=digest.hexdigest(),
        uncompressed_size_bytes=cutoff,compressed_size_bytes=compressed_path.stat().st_size,
        compressed_sha256=compressed_digest.hexdigest(),parts=parts,
        last_complete_zone_iteration=iteration,observed_raw_size_bytes=observed_size,
        captured_utc=datetime.now(timezone.utc).isoformat(),
        source='Read-only prefix ending after the last complete saved field zone',
        restore_command='python restore_field_archives.py')
    metadata_path.write_text(json.dumps(metadata,indent=2)+'\n')
    ignore=ROOT/'.gitignore';content=ignore.read_text()
    for item in (path,compressed_path):
        pattern='/'+item.relative_to(ROOT).as_posix()
        if pattern not in content.splitlines():content+=pattern+'\n'
    ignore.write_text(content)
    print(f'Archived {path.parent.name}: zone {iteration}, {cutoff/1024**2:.1f} MiB -> '
          f'{compressed_path.stat().st_size/1024**2:.1f} MiB in {len(parts)} parts',flush=True)
    return path

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paths',nargs='+',type=Path)
    args=parser.parse_args()
    for path in args.paths:archive(path)
