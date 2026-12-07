"""Queue an in-place extension immediately after the matrix's current case."""
import argparse
from datetime import datetime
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
parser.add_argument('--case', type=int, required=True)
parser.add_argument('--until', type=int, required=True)
args = parser.parse_args()
batch = ROOT / 'runs/20261203_200511_141085_case_matrix'
state = json.loads((batch / 'queue.json').read_text())
assert state['status'] == 'running' and process_alive(state['worker_pid']) is True
current = next(e for e in state['cases'] if e['id'] == state['current_case_id'])
assert current['status'] == 'waiting_existing'
entry = next(e for e in state['cases'] if e['id'] == args.case)
assert entry['id'] != current['id'] and entry['status'] in ('finished', 'finished_existing')
case = Path(entry['case_folder'])
m = load_manifest(case / 'manifest.json')
assert m['status'] == 'finished' and m['exit_code'] == 0
assert hashlib.sha256((case / m['command'][-1]).read_bytes()).hexdigest() == m['source_sha256']
rows = [[float(x) for x in line.split()] for line in re.sub(
    r'[\[\]()]', '', (case / 'restart.out').read_text()).splitlines() if line.strip()]
iteration = int(rows[0][0])
assert rows[0][0] == iteration and args.until > iteration
assert len(rows) == m['source_settings']['imax'] * m['source_settings']['jmax'] + 2
assert len(rows[0]) == 2 and len(rows[1]) == 3 and all(len(r) == 5 for r in rows[2:])
assert all(math.isfinite(x) for r in rows for x in r)
history = [line.replace('[', '').replace(']', '').split() for line in (case / 'history.dat').read_text().splitlines()
           if line.split() and line.split()[0].isdigit()]
assert int(history[-1][0]) == iteration and float(history[-1][1]) == rows[0][1]
assert all(int(b[0]) > int(a[0]) for a, b in zip(history, history[1:]))
for name in ('manifest.json', 'history.dat', 'restart.out'):
    assert not (case / (name + f'.through{iteration}.bak')).exists()
assert not (case / f'solver.continue-to-{args.until}.py').exists()
subprocess.run(['taskkill', '/PID', str(state['worker_pid']), '/F'], check=True)
# Re-read after the waiting worker stops in case it advanced during preflight.
state = json.loads((batch / 'queue.json').read_text())
current_id = state['current_case_id']
assert current_id is not None and current_id != args.case
tag = datetime.now().strftime('%Y%m%d_%H%M%S')
shutil.copy2(batch / 'queue.json', batch / f'queue.before-case{args.case:02d}-target{args.until}-{tag}.json')
entry = next(e for e in state['cases'] if e['id'] == args.case)
entry.setdefault('previous_segments', []).append(dict(final_iteration=iteration,
    convergence=m.get('convergence'), exit_code=m['exit_code']))
entry.update(status='queued_continuation', reuse_existing=True, continue_until=args.until)
for key in ('convergence', 'final_iteration', 'exit_code', 'ended_utc', 'launcher_pid'):
    entry.pop(key, None)
state['cases'].remove(entry)
position = next(i for i,e in enumerate(state['cases']) if e['id'] == current_id)
state['cases'].insert(position+1, entry)
state['status'] = 'prepared'
save(batch, state)
with (batch / 'queue.log').open('a', encoding='utf-8') as log:
    worker = subprocess.Popen([sys.executable, '-u', str(ROOT / 'run_matrix.py'), '--run', str(batch)],
                              cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                              creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
print(f'Case {args.case:02d}: checkpoint {iteration} validated; queued to {args.until} after case {current_id:02d}')
print('Queue worker:', worker.pid)
