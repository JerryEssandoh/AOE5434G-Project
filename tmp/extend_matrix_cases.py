"""Validate finished cases and continue the remaining matrix cases to 60000."""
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
from run_case import read_settings
from run_matrix import process_alive, save

batch = ROOT / 'runs/20261203_200511_141085_case_matrix'
state = json.loads((batch / 'queue.json').read_text())
assert state['status'] == 'finished'
assert process_alive(state['worker_pid']) is False
selected = []
for entry in state['cases']:
    if entry['id'] in (3, 14):
        continue
    case = Path(entry['case_folder'])
    manifest = json.loads((case / 'manifest.json').read_text())
    assert manifest['status'] == 'finished' and manifest['exit_code'] == 0
    if manifest['convergence'] == 'converged':
        continue
    solver = case / manifest['command'][-1]
    payload = solver.read_bytes()
    assert hashlib.sha256(payload).hexdigest() == manifest['source_sha256']
    settings = read_settings(payload.decode('utf-8-sig'))
    assert all(settings[k] == value for k, value in entry['settings'].items())
    rows = [[float(x) for x in line.split()] for line in re.sub(
        r'[\[\]()]', '', (case / 'restart.out').read_text()).splitlines() if line.strip()]
    assert len(rows[0]) == 2 and rows[0][0].is_integer()
    iteration = int(rows[0][0])
    if iteration >= 60000:
        continue
    assert len(rows[1]) == 3 and all(x > 0 for x in rows[1])
    assert len(rows) == settings['imax'] * settings['jmax'] + 2
    assert all(len(row) == 5 for row in rows[2:])
    assert all(math.isfinite(x) for row in rows for x in row)
    history = []
    for line in (case / 'history.dat').read_text().splitlines():
        fields = line.replace('[', '').replace(']', '').split()
        if fields and fields[0].isdigit():
            assert len(fields) == 5 and all(math.isfinite(float(x)) for x in fields)
            history.append([float(x) for x in fields])
    assert history[-1][0] == iteration and history[-1][1] == rows[0][1]
    assert all(b[0] > a[0] for a, b in zip(history, history[1:]))
    for name in ('manifest.json', 'history.dat', 'restart.out'):
        assert not (case / (name + f'.through{iteration}.bak')).exists()
    assert not (case / 'solver.continue-to-60000.py').exists()
    selected.append((entry, manifest, iteration))
    print(f"Case {entry['id']:02d}: valid checkpoint {iteration}; final residuals {history[-1][2:]}", flush=True)
assert len(selected) == 14
tag = datetime.now().strftime('%Y%m%d_%H%M%S')
shutil.copy2(batch / 'queue.json', batch / f'queue.before-extensions-60000-{tag}.json')
for entry, manifest, iteration in selected:
    entry.setdefault('previous_segments', []).append(dict(
        final_iteration=iteration, convergence=manifest['convergence'], exit_code=manifest['exit_code']))
    entry.update(status='queued_continuation', reuse_existing=True, continue_until=60000)
    for key in ('convergence', 'final_iteration', 'exit_code', 'ended_utc', 'launcher_pid'):
        entry.pop(key, None)
state.update(status='prepared', current_case_id=None, continuation_iteration_cap=60000)
for key in ('ended_utc', 'error'):
    state.pop(key, None)
save(batch, state)
with (batch / 'queue.log').open('a', encoding='utf-8') as log:
    worker = subprocess.Popen([sys.executable, '-u', str(ROOT / 'run_matrix.py'), '--run', str(batch)],
                              cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                              creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
print('Sequential continuation worker:', worker.pid)
print('All 14 other unconverged matrix cases queued to 60000 total; case03 and partner case14 excluded.')
