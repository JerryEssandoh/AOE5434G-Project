"""Update continuation targets without disturbing the active matrix solver."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from run_matrix import load_manifest, process_alive, save

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--cases', nargs='+', type=int, required=True)
parser.add_argument('--until', type=int, required=True)
args = parser.parse_args()
batch = ROOT / 'runs/20261203_200511_141085_case_matrix'
state = json.loads((batch / 'queue.json').read_text())
assert state['status'] == 'running' and process_alive(state['worker_pid']) is True
current = next(e for e in state['cases'] if e['id'] == state['current_case_id'])
assert current['status'] == 'waiting_existing'
current_manifest = load_manifest(Path(current['case_folder']) / 'manifest.json')
assert current_manifest['status'] == 'running' and process_alive(current_manifest['solver_pid']) is True
for case_id in args.cases:
    entry = next(e for e in state['cases'] if e['id'] == case_id)
    assert entry['status'] in ('queued_continuation', 'waiting_existing') and entry['reuse_existing']
    case = Path(entry['case_folder'])
    m = load_manifest(case / 'manifest.json')
    assert m['status'] in ('finished', 'running')
    assert args.until > m['source_settings']['nmax'] - 1
    assert hashlib.sha256((case / m['command'][-1]).read_bytes()).hexdigest() == m['source_sha256']
    if m['status'] == 'finished':
        rows = [[float(x) for x in line.split()] for line in re.sub(
            r'[\[\]()]', '', (case / 'restart.out').read_text()).splitlines() if line.strip()]
        assert len(rows) == m['source_settings']['imax'] * m['source_settings']['jmax'] + 2
        assert len(rows[0]) == 2 and len(rows[1]) == 3 and all(len(row) == 5 for row in rows[2:])
        assert all(math.isfinite(x) for row in rows for x in row)
        with (case / 'history.dat').open() as stream:
            history = [line.split() for line in stream if line.split() and line.split()[0].isdigit()]
        assert int(history[-1][0]) == int(rows[0][0]) and float(history[-1][1]) == rows[0][1]
    print(f'Case {case_id:02d} validated; target {args.until}', flush=True)
# Only the waiting worker is replaced. Numerical solver processes stay alive.
subprocess.run(['taskkill', '/PID', str(state['worker_pid']), '/F'], check=True)
state = json.loads((batch / 'queue.json').read_text())
tag = datetime.now().strftime('%Y%m%d_%H%M%S')
shutil.copy2(batch / 'queue.json', batch / f'queue.before-bulk-target{args.until}-{tag}.json')
for case_id in args.cases:
    entry = next(e for e in state['cases'] if e['id'] == case_id)
    assert entry['status'] in ('queued_continuation', 'waiting_existing')
    entry.setdefault('target_changes', []).append(dict(previous_target=entry.get('continue_until'),
        new_target=args.until, requested_utc=datetime.now(timezone.utc).isoformat()))
    entry['continue_until'] = args.until
state['status'] = 'prepared'
save(batch, state)
with (batch / 'queue.log').open('a', encoding='utf-8') as log:
    worker = subprocess.Popen([sys.executable, '-u', str(ROOT / 'run_matrix.py'), '--run', str(batch)],
                              cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                              creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
print('Queue worker:', worker.pid)
