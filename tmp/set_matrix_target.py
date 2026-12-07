"""Extend the case currently awaited by the sequential matrix worker."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from run_matrix import load_manifest, process_alive, save

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--until', required=True, type=int)
args = parser.parse_args()
batch = ROOT / 'runs/20261203_200511_141085_case_matrix'
state = json.loads((batch / 'queue.json').read_text())
entry = next(e for e in state['cases'] if e['id'] == state['current_case_id'])
assert state['status'] == 'running' and entry['id'] == 3
assert entry['status'] == 'waiting_existing'
manifest = load_manifest(Path(entry['case_folder']) / 'manifest.json')
assert manifest['status'] == 'running' and process_alive(manifest['solver_pid']) is True
assert args.until > manifest['source_settings']['nmax'] - 1
assert process_alive(state['worker_pid']) is True
# This worker only waits; stopping it does not stop the independently running solver.
subprocess.run(['taskkill', '/PID', str(state['worker_pid']), '/F'], check=True)
assert process_alive(manifest['solver_pid']) is True
(batch / f'queue.before-target-{args.until}.json').write_text(json.dumps(state, indent=2) + '\n')
entry['continue_until'] = args.until
state['status'] = 'prepared'
save(batch, state)
with (batch / 'queue.log').open('a', encoding='utf-8') as log:
    worker = subprocess.Popen([sys.executable, '-u', str(ROOT / 'run_matrix.py'), '--run', str(batch)],
                              cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                              creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
print('Queue worker:', worker.pid)
print('Case 03 will continue in place to:', args.until)
print('Current solver preserved:', manifest['solver_pid'])
