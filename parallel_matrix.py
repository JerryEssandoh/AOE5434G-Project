"""Run the remaining authorized 200000-iteration continuations concurrently."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

from run_matrix import ROOT, checkpoint_iteration, load_manifest, process_alive, save

BATCH = ROOT / 'runs/20261203_200511_141085_case_matrix'
IDS = (8, 12, 13, 15)


def switch():
    state = json.loads((BATCH / 'queue.json').read_text())
    assert state['status'] == 'running' and process_alive(state['worker_pid']) is True
    current = next(e for e in state['cases'] if e['id'] == state['current_case_id'])
    assert current['status'] == 'waiting_existing'
    for entry in state['cases']:
        if entry['id'] not in IDS:
            continue
        case = Path(entry['case_folder'])
        manifest = load_manifest(case / 'manifest.json')
        assert entry['continue_until'] == 200000
        assert manifest['status'] in ('finished', 'running')
        assert hashlib.sha256((case / manifest['command'][-1]).read_bytes()).hexdigest() == manifest['source_sha256']
        if manifest['status'] == 'running':
            assert process_alive(manifest['solver_pid']) is True
    # Terminate only the waiting queue controller; its independently launched solver stays alive.
    subprocess.run(['taskkill', '/PID', str(state['worker_pid']), '/F'], check=True)
    state = json.loads((BATCH / 'queue.json').read_text())
    shutil.copy2(BATCH / 'queue.json', BATCH / ('queue.before-parallel-' + datetime.now().strftime('%Y%m%d_%H%M%S') + '.json'))
    active = []
    for entry in state['cases']:
        if entry['id'] not in IDS:
            continue
        manifest = load_manifest(Path(entry['case_folder']) / 'manifest.json')
        if manifest['status'] == 'running':
            assert process_alive(manifest['solver_pid']) is True
            entry['status'] = 'running_parallel'
            active.append(entry['id'])
        elif checkpoint_iteration(Path(entry['case_folder'])) >= entry['continue_until']:
            entry['status'] = 'finished_existing'
        else:
            entry['status'] = 'queued_parallel'
    state.update(status='prepared', mode='parallel', parallel_case_ids=list(IDS),
                 current_case_id=None, active_case_ids=active)
    save(BATCH, state)
    with (BATCH / 'parallel-controller.log').open('a', encoding='utf-8') as log:
        worker = subprocess.Popen([sys.executable, '-u', str(Path(__file__).resolve()), '--run'],
                                  cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                  creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
    print('Parallel controller PID:', worker.pid)


def run():
    import msvcrt
    import os
    with (BATCH / 'queue.lock').open('a+b') as lock:
        lock.write(b'0'); lock.flush(); lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        state = json.loads((BATCH / 'queue.json').read_text())
        state.update(status='running', worker_pid=os.getpid())
        save(BATCH, state)
        try:
            for entry in state['cases']:
                if entry['status'] != 'queued_parallel':
                    continue
                case = Path(entry['case_folder'])
                saved = checkpoint_iteration(case)
                entry['status'] = 'starting_parallel'
                save(BATCH, state)
                command = [sys.executable, str(ROOT / 'tmp/continue_case_in_place.py'), str(case),
                           '--expect-iteration', str(saved), '--until', str(entry['continue_until']),
                           '--atomic-checkpoints']
                with (BATCH / f"launcher_extend_case{entry['id']:02d}.log").open('a') as log:
                    code = subprocess.run(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                                          stdout=log, stderr=subprocess.STDOUT).returncode
                entry['status'] = 'running_parallel' if code == 0 else 'failed'
                if code != 0:
                    entry.update(exit_code=code, error='Continuation launcher failed; see launcher log')
                save(BATCH, state)
            stopped_since = {}
            while True:
                active = []
                for entry in state['cases']:
                    if entry['status'] != 'running_parallel':
                        continue
                    case = Path(entry['case_folder'])
                    manifest = load_manifest(case / 'manifest.json')
                    if manifest['status'] in ('finished', 'failed', 'interrupted'):
                        outcome_status = ('stopped_by_user' if manifest.get('stopped_by_user') else
                                          'finished_existing' if manifest['status'] == 'finished' else 'failed')
                        entry.update(status=outcome_status,
                                     convergence=manifest.get('convergence'), exit_code=manifest.get('exit_code'),
                                     final_iteration=checkpoint_iteration(case), ended_utc=manifest.get('ended_utc'))
                        continue
                    pid = manifest.get('solver_pid')
                    if pid and process_alive(pid) is False:
                        previous = stopped_since.setdefault(entry['id'], time.monotonic())
                        if time.monotonic() - previous > 60:
                            entry.update(status='failed', error='Solver stopped without a final manifest update')
                            continue
                    else:
                        stopped_since.pop(entry['id'], None)
                    active.append(entry['id'])
                state['active_case_ids'] = active
                save(BATCH, state)
                if not active:
                    break
                time.sleep(10)
            state['status'] = 'finished_with_failures' if any(e['status'] == 'failed' for e in state['cases']) else 'finished'
            save(BATCH, state)
        except BaseException as error:
            state.update(status='stopped', error=str(error))
            save(BATCH, state)
            raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true')
    args = parser.parse_args()
    if args.run:
        run()
    else:
        switch()
