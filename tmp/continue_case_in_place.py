"""Continue a completed case in place, preserving and appending its history."""
import argparse
import ast
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys

import resume_129_in_place as runner

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('case', type=Path)
parser.add_argument('--run', action='store_true')
parser.add_argument('--until', type=int, default=50000)
parser.add_argument('--expect-iteration', type=int)
parser.add_argument('--recover-failed', action='store_true', help='Resume a validated, stopped failed case')
parser.add_argument('--atomic-checkpoints', action='store_true', help='Write checkpoint to a temporary file before replacing the previous one')
args = parser.parse_args()
case = args.case.resolve()
runner.CASE = case
if args.run:
    runner.supervise(args.until)
    raise SystemExit()

manifest_path = case / 'manifest.json'
manifest = json.loads(manifest_path.read_text())
if args.recover_failed:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from run_matrix import process_alive
    assert manifest['status'] == 'failed'
    assert manifest.get('solver_pid') and process_alive(manifest['solver_pid']) is False
else:
    assert manifest['status'] == 'finished', 'Case must be stopped before continuation'
source_path = case / manifest['command'][-1]
if not source_path.is_file():
    source_path = case / 'cavity.template-to-students.py'
assert hashlib.sha256(source_path.read_bytes()).hexdigest() == manifest['source_sha256']
checkpoint = (case / 'restart.out').read_bytes()
rows = [[float(x) for x in line.split()]
        for line in re.sub(r'[\[\]()]', '', checkpoint.decode()).splitlines() if line.strip()]
assert len(rows[0]) == 2 and rows[0][0].is_integer()
start_iteration = int(rows[0][0])
assert args.until > start_iteration
if args.expect_iteration is not None:
    assert start_iteration == args.expect_iteration
assert len(rows[1]) == 3 and all(x >= 0 for x in rows[1])
assert len(rows) == manifest['source_settings']['imax'] * manifest['source_settings']['jmax'] + 2
assert all(len(row) == 5 for row in rows[2:])
assert all(math.isfinite(x) for row in rows for x in row)
history = (case / 'history.dat').read_text()
iterations = [int(line.split()[0]) for line in history.splitlines()
              if line.split() and line.split()[0].isdigit()]
assert iterations[-1] == start_iteration and all(b > a for a, b in zip(iterations, iterations[1:]))
source = source_path.read_text(encoding='utf-8-sig')
for key, value in {'irstr': 1, 'nmax': args.until + 1}.items():
    source, count = re.subn(rf'(?m)^{key}[ \t]*=[ \t]*[^#\r\n]+', f'{key} = {value} ', source)
    assert count == 1
for stream, name in [('fp1', 'history.dat'), ('fp2', 'cavity.dat')]:
    old = f'{stream} = open("{name}", "w")'
    if old not in source:
        assert source.count(f'{stream} = open("{name}", "a")') == 1
        assert f'if {stream}.tell() == 0:' in source
        continue
    assert source.count(old) == 1
    source = source.replace(old, f'{stream} = open("{name}", "a")')
    start = source.index(f'    {stream}.write(', source.index('def output_file_headers():'))
    end = source.index('    fp2 = open' if stream == 'fp1' else '    # Header for Screen Output', start)
    block = source[start:end]
    source = source[:start] + f'    if {stream}.tell() == 0:\n' + ''.join(
        '    ' + line if line.strip() else line for line in block.splitlines(keepends=True)) + source[end:]
if '        fp1.flush()' not in source:
    source = source.replace('        print(str(n)+', '        fp1.flush()\n        print(str(n)+')
if args.atomic_checkpoints and 'def _commit_checkpoint_with_retry(' not in source:
    helper = '''def _commit_checkpoint_with_retry(temporary, destination):
    # Preserve the previous complete checkpoint if replacement is temporarily blocked.
    import os
    import time
    for attempt in range(31):
        try:
            os.replace(temporary, destination)
            return
        except OSError:
            if attempt == 30:
                raise
            time.sleep(1)


'''
    assert source.count('def write_output(') == 1
    assert source.count('fp3 = open("restart.out", \'w\')') == 1
    assert source.count('    fp3.close()') == 1
    source = source.replace('def write_output(', helper + 'def write_output(')
    source = source.replace('fp3 = open("restart.out", \'w\')', 'fp3 = open("restart.pending.out", \'w\')')
    source = source.replace('    fp3.close()', '    fp3.flush()\n    os.fsync(fp3.fileno())\n    fp3.close()\n    _commit_checkpoint_with_retry("restart.pending.out", "restart.out")')
ast.parse(source)
for name in ('manifest.json', 'history.dat', 'restart.out'):
    backup = case / (name + f'.through{start_iteration}.bak')
    assert not backup.exists(), f'Backup already exists: {backup}'
for name in ('manifest.json', 'history.dat', 'restart.out'):
    shutil.copy2(case / name, case / (name + f'.through{start_iteration}.bak'))
solver = case / f'solver.continue-to-{args.until}.py'
solver.write_bytes(source.encode('utf-8'))
manifest['source_settings'].update(irstr=1, nmax=args.until + 1)
manifest.update(status='prepared', source_path=str(solver),
                source_sha256=hashlib.sha256(solver.read_bytes()).hexdigest(),
                restart={'iteration': start_iteration, 'sha256': hashlib.sha256(checkpoint).hexdigest()},
                input_overrides={'irstr': 1, 'nmax': args.until + 1},
                output_mode='Append original history.dat and cavity.dat in place',
                command=[sys.executable, '-u', solver.name])
if args.atomic_checkpoints:
    manifest['checkpoint_write_mode'] = 'Write restart.pending.out, flush/fsync, then replace restart.out with retry'
manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
with (case / 'continuation-launcher.log').open('w') as log:
    process = subprocess.Popen([sys.executable, '-u', str(Path(__file__).resolve()), str(case), '--run', '--until', str(args.until)],
                               cwd=case, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                               creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
(case / 'continuation-process.json').write_text(json.dumps(
    {'launcher_pid': process.pid, 'started_utc': runner.now()}, indent=2) + '\n')
print('Case:', case)
print('Restart:', start_iteration, 'Target:', args.until, 'Launcher PID:', process.pid)
