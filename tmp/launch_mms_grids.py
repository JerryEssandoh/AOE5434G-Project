"""Launch isolated MMS SGS runs, retaining all outputs locally."""
import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--grids', nargs='+', type=int, default=[33, 65])
parser.add_argument('--source', type=Path, default=root / 'Solution Files' / 'cavity.template-to-students.py')
args = parser.parse_args()
if any(grid < 5 or grid % 2 == 0 for grid in args.grids):
    parser.error('Grids must be odd integers of at least 5')
source_path = args.source.resolve()
original = source_path.read_bytes()
batch = root / 'runs' / (datetime.now().strftime('%Y%m%d_%H%M%S') + '_MMS_SGS_' + '_'.join(map(str, args.grids)))
batch.mkdir(parents=True, exist_ok=False)
request = {
    'created_utc': datetime.now(timezone.utc).isoformat(),
    'original_source': str(source_path),
    'original_sha256': hashlib.sha256(original).hexdigest(),
    'iteration_cap': 30000,
    'note': 'Fresh MMS/SGS runs; existing parameters and convergence stopping rule retained.',
    'cases': [],
}
for grid in args.grids:
    inputs = batch / 'inputs' / str(grid)
    inputs.mkdir(parents=True)
    source = original.decode('utf-8-sig').replace('\r\n', '\n')
    for key, value in {'imax': grid, 'jmax': grid, 'imms': 1, 'isgs': 1, 'irstr': 0}.items():
        source, count = re.subn(rf'(?m)^{key}\s*=\s*[^#\r\n]+', f'{key} = {value} ', source)
        assert count == 1, key
    ast.parse(source)
    solver = inputs / source_path.name
    solver.write_text(source, encoding='utf-8')
    log_path = batch / f'launcher_N{grid}.log'
    command = [sys.executable, '-u', str(root / 'run_case.py'), '--solver', str(solver),
               '--output-root', str(batch), '--until', '30000']
    with log_path.open('w', encoding='utf-8') as log:
        process = subprocess.Popen(command, cwd=root, stdin=subprocess.DEVNULL,
                                   stdout=log, stderr=subprocess.STDOUT,
                                   creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
    request['cases'].append({'grid': [grid, grid], 'launcher_pid': process.pid,
                             'launcher_log': str(log_path), 'command': command})
(batch / 'request.json').write_text(json.dumps(request, indent=2) + '\n', encoding='utf-8')
print(batch)
print(json.dumps(request['cases'], indent=2))
