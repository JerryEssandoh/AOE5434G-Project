"""Capture portable checkpoint copies without changing or stopping local runs."""
import ast
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from run_case import read_settings

def stable_read(path):
    for _ in range(10):
        before = path.stat()
        data = path.read_bytes()
        after = path.stat()
        if ((before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns)
                and path.read_bytes() == data):
            return data
    raise RuntimeError(f'Skipped file changing during snapshot: {path}')

def main():
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    bundle = ROOT / 'arc/transfers' / ('aoe5434_arc_' + stamp)
    sources = []
    for path in (ROOT / 'runs').rglob('manifest.json'):
        manifest = json.loads(stable_read(path))
        if manifest.get('status') != 'running': continue
        settings = manifest['source_settings']
        if settings['imax'] not in (129,257): continue
        sources.append((path.parent,manifest))
    assert len(sources) == 6, f'Expected the six current cases; found {len(sources)}'
    (bundle / 'cases').mkdir(parents=True)
    entries = []
    for parent, manifest in sources:
        settings = manifest['source_settings']
        label = (f"{'MMS' if settings['imms'] else 'Cavity'}_"
                 f"{'SGS' if settings['isgs'] else 'PJ'}_Re{settings['Re']:g}_N{settings['imax']}")
        folder = bundle / 'cases' / label
        folder.mkdir()
        source = stable_read(parent / manifest['command'][-1])
        assert hashlib.sha256(source).hexdigest() == manifest['source_sha256']
        original = source.decode('utf-8-sig').replace('\r\n','\n')
        source, count = re.subn(r'(?m)^irstr[ \t]*=[ \t]*[^#\r\n]+','irstr = 1 ', original)
        assert count == 1
        ast.parse(source)
        functions=lambda text:[ast.dump(n) for n in ast.parse(text).body if isinstance(n,ast.FunctionDef)]
        assert functions(original)==functions(source)
        checkpoint = stable_read(parent / 'restart.out')
        rows = [[float(x) for x in line.split()] for line in re.sub(r'[\[\]()]','',checkpoint.decode()).splitlines() if line.strip()]
        assert len(rows[0])==2 and rows[0][0].is_integer() and len(rows[1])==3
        assert len(rows)==settings['imax']*settings['jmax']+2 and all(len(r)==5 for r in rows[2:])
        assert all(math.isfinite(x) for r in rows for x in r)
        iteration=int(rows[0][0])
        assert iteration < settings['nmax']-1
        history = (parent / 'history.dat').read_text()
        kept=[]
        for line in history.splitlines(keepends=True):
            fields=line.split()
            if (not fields or not fields[0].isdigit() or
                    (int(fields[0]) <= iteration and float(fields[1]) <= rows[0][1])):
                kept.append(line)
        numeric=[line.split() for line in kept if line.split() and line.split()[0].isdigit()]
        if rows[0][1] == 0:
            # The initial checkpoint precedes the first normalization measurement.
            # Start fresh so the normalizer is computed correctly on ARC.
            source, count = re.subn(r'(?m)^irstr[ \t]*=[ \t]*[^#\r\n]+','irstr = 0 ',source)
            assert count == 1 and not numeric and iteration in (0,1)
        else:
            assert numeric and int(numeric[-1][0])==iteration and float(numeric[-1][1])==rows[0][1], label
        (folder/'solver.py').write_bytes(source.encode('utf-8'))
        (folder/'restart.out').write_bytes(checkpoint)
        (folder/'restart.origin.out').write_bytes(checkpoint)
        (folder/'history.dat').write_text(''.join(kept),encoding='utf-8',newline='\n')
        (folder/'origin.local-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
        remote=dict(status='prepared',label=label,source_settings=read_settings(source),
            source_sha256=hashlib.sha256(source.encode('utf-8')).hexdigest(),
            origin_local_case=str(parent),captured_iteration=iteration,
            captured_utc=datetime.now(timezone.utc).isoformat(),
            checkpoint_sha256=hashlib.sha256(checkpoint).hexdigest(),
            note='Portable copy; local runs left active. History copied only through captured checkpoint. '
                 'Earlier full field history remains on laptop/GitHub; ARC writes continuation field zones.')
        (folder/'manifest.json').write_text(json.dumps(remote,indent=2)+'\n')
        entries.append(dict(folder='cases/'+label,label=label,checkpoint_iteration=iteration,
                            target_iteration=settings['nmax']-1))
        print(label,iteration,'->',settings['nmax']-1,flush=True)
    (bundle/'cases.json').write_text(json.dumps(entries,indent=2)+'\n')
    (bundle/'cases.count').write_text(str(len(entries))+'\n')
    for name in ('arc_runner.py','submit.sbatch','setup_environment.sbatch','submit_all.sh'):
        (bundle/name).write_bytes((ROOT/'arc'/name).read_bytes().replace(b'\r\n',b'\n'))
    shutil.copy2(ROOT/'plot_histories.py',bundle/'plot_histories.py')
    (bundle/'requirements.txt').write_text('numpy\nmatplotlib\n')
    (bundle/'README.txt').write_text(
        'Virginia Tech ARC transfer bundle. No jobs have been submitted.\n'
        'Use a compute-node Python environment with numpy and matplotlib.\n'
        'Account mftl_bubblevision was confirmed active on TinkerCliffs.\n'
        'From this extracted directory: bash submit_all.sh\n'
        'This queues a compute-node environment setup job, then six dependent simulation jobs.\n'
        'Optional exported setting: ARC_PYTHON_MODULE (defaults to Python).\n'
        'Six independent serial jobs; one CPU each, no GPU.\n'
        'Do not run arc_runner.py on a login node.\n'
        'Do not resubmit an interrupted case without first reconciling history with its checkpoint.\n'
        'Local simulations are still running. Stop them only after remote jobs are verified.\n'
        'The copied histories stop at their captured checkpoint to avoid duplicate iterations.\n')
    archive = bundle.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as output:
        for path in bundle.rglob('*'):
            if path.is_file(): output.write(path,path.relative_to(bundle.parent))
    print('Bundle:',archive)

if __name__=='__main__': main()
