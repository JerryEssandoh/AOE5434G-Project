"""Add the requested extra MMS/PJ case next, while the queue waits for case 03."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from run_matrix import configured_source, load_manifest, process_alive, save, settings_for

batch = ROOT / 'runs/20261203_200511_141085_case_matrix'
state = json.loads((batch / 'queue.json').read_text())
assert not any(e['id'] == 16 for e in state['cases']), 'Extra case is already queued'
assert state['status'] == 'running' and state['current_case_id'] == 3
current = next(e for e in state['cases'] if e['id'] == 3)
assert current['status'] == 'waiting_existing', 'Only stop a queue worker that is waiting'
manifest = load_manifest(Path(current['case_folder']) / 'manifest.json')
assert manifest['status'] == 'running' and process_alive(manifest['solver_pid']) is True
assert process_alive(state['worker_pid']) is True
settings = settings_for((16, 1, 0, 10, 33, .1, .01))
solver = batch / 'inputs/case16.py'
solver.write_bytes(configured_source((batch / 'solver.base.py').read_text(encoding='utf-8-sig'),
                                     settings, 30000).encode('utf-8'))
# Stop only the idle queue worker, never the independently running case-03 solver.
subprocess.run(['taskkill', '/PID', str(state['worker_pid']), '/F'], check=True)
assert process_alive(manifest['solver_pid']) is True
(batch / 'queue.before-case16.json').write_text(json.dumps(state, indent=2) + '\n')
entry = dict(id=16, label='case16_MMS_PJ_Re10_N33x33_k0.1_CxCy0.01',
             settings=settings, status='queued', input_solver=str(solver),
             reuse_existing=False, note='Additional user-requested MMS Point Jacobi case; run next after case 03.')
index = next(i for i, e in enumerate(state['cases']) if e['id'] == 3)
state['cases'].insert(index + 1, entry)
state['status'] = 'prepared'
save(batch, state)
with (batch / 'queue.log').open('a', encoding='utf-8') as log:
    process = subprocess.Popen([sys.executable, '-u', str(ROOT / 'run_matrix.py'), '--run', str(batch)],
                               cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                               creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
print('New queue worker:', process.pid)
print('Extra case queued next:', entry['label'])
print('Existing case-03 solver preserved:', manifest['solver_pid'])
