"""Run the requested project case matrix sequentially using run_case.py archives."""
import argparse
import ast
import ctypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from run_case import DEFAULT_SOLVER, ROOT, read_settings

# ID, MMS flag, SGS flag, Reynolds number, nodes per direction, kappa, Cx=Cy.
CASES = [
    (1, 1, 1, 10, 33, .1, .01),
    (2, 1, 1, 10, 65, .1, .01),
    (3, 1, 1, 10, 129, .1, .01),
    (4, 1, 1, 10, 65, .1, 1/128),
    (5, 1, 1, 10, 65, .1, 1/32),
    (6, 0, 1, 100, 33, .1, .01),
    (7, 0, 1, 100, 65, .1, .01),
    (8, 0, 1, 100, 129, .1, .01),
    (9, 0, 0, 100, 65, .1, .01),
    (10, 0, 1, 100, 65, .01, .01),
    (11, 0, 1, 100, 65, .5, .01),
    (12, 0, 1, 500, 129, .1, .01),
    (13, 0, 1, 1000, 129, .1, .01),
    (15, 0, 0, 100, 129, .1, .01),
]


def now():
    return datetime.now(timezone.utc).isoformat()


def save(batch, state):
    state['updated_utc'] = now()
    temporary = batch / 'queue.json.tmp'
    temporary.write_text(json.dumps(state, indent=2) + '\n', encoding='utf-8')
    temporary.replace(batch / 'queue.json')


def load_manifest(path):
    # Existing supervisors rewrite their manifest directly; retry a partial read.
    for _ in range(20):
        try:
            return json.loads(path.read_text(encoding='utf-8'))
        except json.JSONDecodeError:
            time.sleep(.1)
    raise RuntimeError(f'Cannot read manifest: {path}')


def settings_for(row):
    case_id, mms, sgs, reynolds, nodes, kappa, damping = row
    return dict(imms=mms, isgs=sgs, Re=float(reynolds), imax=nodes, jmax=nodes,
                rkappa=kappa, Cx=damping, Cy=damping)


def configured_source(base, settings, cap):
    source = base
    for key, value in {**settings, 'irstr': 0, 'nmax': cap + 1}.items():
        source, count = re.subn(rf'(?m)^{key}[ \t]*=[ \t]*[^#\r\n]+',
                                f'{key} = {value!r} ', source)
        if count != 1:
            raise ValueError(f'Expected exactly one assignment for {key}')
    # Preserve numerical operations; make residual history visible during the run.
    if '        fp1.flush()' not in source:
        source = source.replace('        print(str(n)+', '        fp1.flush()\n        print(str(n)+')
    ast.parse(source)
    actual = read_settings(source)
    if any(actual[key] != value for key, value in settings.items()):
        raise ValueError('Configured settings do not match the requested case')
    return source


def prepare(cap):
    existing = []
    for manifest in (ROOT / 'runs').rglob('manifest.json'):
        data = load_manifest(manifest)
        existing.append((manifest.parent, data))
    base_bytes = DEFAULT_SOLVER.read_bytes()
    base = base_bytes.decode('utf-8-sig').replace('\r\n', '\n')
    batch = ROOT / 'runs' / (datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '_case_matrix')
    (batch / 'inputs').mkdir(parents=True)
    (batch / 'solver.base.py').write_bytes(base_bytes)
    state = dict(status='prepared', created_utc=now(), new_case_iteration_cap=cap,
                 convergence_tolerance=read_settings(base)['toler'],
                 base_solver_sha256=hashlib.sha256(base_bytes).hexdigest(), cases=[])
    for row in CASES:
        case_id = row[0]
        settings = settings_for(row)
        label = (f"case{case_id:02d}_{'MMS' if settings['imms'] else 'Cavity'}_"
                 f"{'SGS' if settings['isgs'] else 'PJ'}_Re{settings['Re']:g}_"
                 f"N{settings['imax']}x{settings['jmax']}_k{settings['rkappa']}_CxCy{settings['Cx']}")
        entry = dict(id=case_id, label=label, settings=settings, status='queued')
        if case_id <= 3:
            matches = [(folder, data) for folder, data in existing
                       if all(data.get('source_settings', {}).get(k) == v for k, v in settings.items())]
            if len(matches) != 1:
                raise RuntimeError(f'Case {case_id}: expected one saved case, found {len(matches)}')
            entry.update(case_folder=str(matches[0][0]), reuse_existing=True)
        else:
            solver = batch / 'inputs' / f'case{case_id:02d}.py'
            solver.write_bytes(configured_source(base, settings, cap).encode('utf-8'))
            entry.update(input_solver=str(solver), reuse_existing=False)
        state['cases'].append(entry)
    state['cases'].append(dict(id=14, status='partner_owned',
                               description='Cavity Re=100, Fluent or equivalent, uniform 64x64 cells',
                               note='User confirmed the project partner is running this case.'))
    state['cases'].sort(key=lambda item: item['id'])
    save(batch, state)
    return batch


def process_alive(pid):
    if os.name != 'nt':
        return None
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return False if ctypes.get_last_error() == 87 else None
    try:
        code = ctypes.c_ulong()
        return code.value == 259 if kernel.GetExitCodeProcess(handle, ctypes.byref(code)) else None
    finally:
        kernel.CloseHandle(handle)


def run(batch):
    import msvcrt
    # Only one worker may run this batch at a time.
    with (batch / 'queue.lock').open('a+b') as lock:
        lock.write(b'0')
        lock.flush()
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        state = json.loads((batch / 'queue.json').read_text())
        state.update(status='running', worker_pid=os.getpid())
        save(batch, state)
        try:
            for entry in state['cases']:
                if entry['status'] in ('finished', 'finished_existing', 'failed', 'partner_owned'):
                    continue
                state['current_case_id'] = entry['id']
                if entry['reuse_existing']:
                    manifest_path = Path(entry['case_folder']) / 'manifest.json'
                    entry['status'] = 'waiting_existing'
                    save(batch, state)
                    stopped_since = None
                    while True:
                        manifest = load_manifest(manifest_path)
                        if manifest['status'] == 'finished':
                            target = entry.get('continue_until')
                            saved = checkpoint_iteration(manifest_path.parent)
                            if target and saved < target and manifest.get('convergence') != 'converged':
                                if manifest.get('exit_code') != 0:
                                    raise RuntimeError('Cannot extend an unsuccessful segment')
                                command = [sys.executable, str(ROOT / 'tmp/continue_case_in_place.py'),
                                           str(manifest_path.parent), '--expect-iteration', str(saved),
                                           '--until', str(target), '--atomic-checkpoints']
                                with (batch / f"launcher_extend_case{entry['id']:02d}.log").open('a') as log:
                                    subprocess.run(command, cwd=ROOT, stdout=log,
                                                   stderr=subprocess.STDOUT, check=True)
                                stopped_since = None
                                continue
                            break
                        if manifest['status'] in ('failed', 'interrupted'):
                            raise RuntimeError(f"Existing case {entry['id']} stopped unsuccessfully")
                        pid = manifest.get('solver_pid')
                        if pid and process_alive(pid) is False:
                            if stopped_since is None:
                                stopped_since = time.monotonic()
                            elif time.monotonic() - stopped_since > 60:
                                raise RuntimeError(f"Existing case {entry['id']} process stopped; checkpoint retained")
                        else:
                            stopped_since = None
                        time.sleep(10)
                    entry.update(status='finished_existing', convergence=manifest.get('convergence'),
                                 final_iteration=checkpoint_iteration(Path(entry['case_folder'])))
                    save(batch, state)
                    continue
                if list(batch.glob('*_' + entry['label'])):
                    raise RuntimeError(f"Case {entry['id']} already has outputs; refusing a duplicate launch")
                entry.update(status='running', started_utc=now())
                save(batch, state)
                command = [sys.executable, '-u', str(ROOT / 'run_case.py'),
                           '--solver', entry['input_solver'], '--until', str(state['new_case_iteration_cap']),
                           '--output-root', str(batch), '--name', entry['label']]
                with (batch / f"launcher_case{entry['id']:02d}.log").open('a', encoding='utf-8') as log:
                    with subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                                          stdout=log, stderr=subprocess.STDOUT) as process:
                        entry['launcher_pid'] = process.pid
                        save(batch, state)
                        code = process.wait()
                folders = list(batch.glob('*_' + entry['label']))
                if len(folders) != 1:
                    entry.update(status='failed', error='Expected exactly one output folder', exit_code=code)
                else:
                    folder = folders[0]
                    manifest = load_manifest(folder / 'manifest.json')
                    entry.update(case_folder=str(folder), exit_code=code,
                                 status='finished' if code == 0 and manifest['status'] == 'finished' else 'failed',
                                 convergence=manifest.get('convergence'),
                                 final_iteration=checkpoint_iteration(folder))
                entry['ended_utc'] = now()
                save(batch, state)
            state.update(status='finished_with_failures' if any(e['status'] == 'failed' for e in state['cases'])
                         else 'finished', current_case_id=None, ended_utc=now())
            save(batch, state)
        except BaseException as error:
            state.update(status='stopped', error=str(error))
            save(batch, state)
            raise


def checkpoint_iteration(folder):
    checkpoint = folder / 'restart.out'
    if not checkpoint.exists():
        return None
    with checkpoint.open() as stream:
        return int(stream.readline().split()[0])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cap', type=int, default=30000)
    parser.add_argument('--launch', action='store_true')
    parser.add_argument('--run', type=Path, help='Internal worker: existing batch directory')
    args = parser.parse_args()
    if args.run:
        run(args.run.resolve())
    else:
        if args.cap < 1:
            parser.error('--cap must be positive')
        batch = prepare(args.cap)
        print('Matrix folder:', batch)
        if args.launch:
            with (batch / 'queue.log').open('w', encoding='utf-8') as log:
                process = subprocess.Popen([sys.executable, '-u', str(Path(__file__).resolve()),
                                            '--run', str(batch)], cwd=ROOT, stdin=subprocess.DEVNULL,
                                           stdout=log, stderr=subprocess.STDOUT,
                                           creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
            print('Queue worker PID:', process.pid)
