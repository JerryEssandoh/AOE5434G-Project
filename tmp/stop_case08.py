"""Stop one requested matrix case, retaining the other parallel solvers."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from run_matrix import load_manifest, process_alive, save

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--case', type=int, choices=(8,12,13,15), default=8)
args = parser.parse_args()
selected_id = args.case

batch = ROOT / 'runs/20261203_200511_141085_case_matrix'
state = json.loads((batch / 'queue.json').read_text())
entry = next(e for e in state['cases'] if e['id'] == selected_id)
case = Path(entry['case_folder'])
manifest = load_manifest(case / 'manifest.json')
if manifest.get('stopped_by_user'):
    print(f'Case {selected_id:02d} is already stopped by user request.')
    raise SystemExit()
assert manifest['status'] == 'running' and process_alive(manifest['solver_pid']) is True
assert all(manifest['source_settings'][key] == value for key,value in entry['settings'].items())
assert manifest['source_settings']['imax'] == 129
others = []
for e in state['cases']:
    if e['id'] in state['parallel_case_ids'] and e['id'] != selected_id:
        m = load_manifest(Path(e['case_folder']) / 'manifest.json')
        if m['status'] == 'running':
            assert process_alive(m['solver_pid']) is True
            others.append((e['id'], m['solver_pid']))
assert process_alive(state['worker_pid']) is True
# Replace only the monitor so its in-memory state cannot overwrite the user-stop status.
subprocess.run(['taskkill', '/PID', str(state['worker_pid']), '/F'], check=True)
state = json.loads((batch / 'queue.json').read_text())
requested = datetime.now(timezone.utc).isoformat()
(case / 'user-stop.json').write_text(json.dumps({'requested_utc': requested,
    'case_id': selected_id, 'solver_pid': manifest['solver_pid'], 'reason': f'User requested stopping case {selected_id:02d}'}, indent=2)+'\n')
subprocess.run(['taskkill', '/PID', str(manifest['solver_pid']), '/F'], check=True)
print(f'Case {selected_id:02d} solver stopped; waiting for its supervisor to finish saving status/plot.', flush=True)
supervisor = json.loads((case / 'continuation-process.json').read_text())['launcher_pid']
deadline = time.monotonic() + 90
while process_alive(supervisor) is True:
    if time.monotonic() > deadline:
        raise RuntimeError('Supervisor still finalizing; do not overwrite its manifest yet')
    time.sleep(.5)
manifest = load_manifest(case / 'manifest.json')
manifest.update(status='interrupted', stopped_by_user=True, stop_requested_utc=requested,
                convergence='stopped_by_user')
with (case / 'restart.out').open() as stream:
    checkpoint = int(stream.readline().split()[0])
with (case / 'history.dat').open() as stream:
    records = [line.split() for line in stream if line.split() and line.split()[0].isdigit()]
last = int(records[-1][0])
manifest.update(last_recorded_iteration=last, saved_checkpoint_iteration=checkpoint)
(case / 'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
entry = next(e for e in state['cases'] if e['id'] == selected_id)
entry.update(status='stopped_by_user', convergence='stopped_by_user',
             final_iteration=checkpoint, last_recorded_iteration=last,
             ended_utc=manifest.get('ended_utc'))
state['active_case_ids'] = [i for i in state.get('active_case_ids', []) if i != selected_id]
state['status'] = 'prepared'
save(batch, state)
with (batch / 'parallel-controller.log').open('a', encoding='utf-8') as log:
    worker = subprocess.Popen([sys.executable, '-u', str(ROOT / 'parallel_matrix.py'), '--run'],
                              cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                              creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
assert process_alive(manifest['solver_pid']) is False
for case_id, pid in others:
    assert process_alive(pid) is True
    print('Other solver preserved:', case_id, pid)
print('Last history:', last, 'Saved checkpoint:', checkpoint, 'New monitor:', worker.pid)
