"""Transfer the existing continuation into its original case and append outputs."""
from datetime import datetime, timezone
import ast
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / 'runs/20261127_184014_MMS_SGS_129/20261127_184015_081919_MMS_SGS_Re10.0_N129x129_k0.1_Cx0.01_Cy0.01'
BATCH = ROOT / 'runs/20261130_194236_MMS_SGS_N129_continue_30000_to_50000'

def now():
    return datetime.now(timezone.utc).isoformat()

def supervise(target=50000):
    path = CASE / 'manifest.json'
    manifest = json.loads(path.read_text())
    manifest.update(status='running', started_utc=now(), convergence='unknown')
    for key in ('ended_utc', 'exit_code', 'plot_exit_code'):
        manifest.pop(key, None)
    path.write_text(json.dumps(manifest, indent=2) + '\n')
    outcome = 'unknown'
    with (CASE / 'console.log').open('a', encoding='utf-8') as log:
        log.write(f'\n=== In-place continuation to iteration {target} ===\n')
        log.flush()
        with subprocess.Popen([sys.executable, '-u', f'solver.continue-to-{target}.py'], cwd=CASE,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, encoding='utf-8', errors='replace') as process:
            manifest['solver_pid'] = process.pid
            path.write_text(json.dumps(manifest, indent=2) + '\n')
            for line in process.stdout:
                log.write(line)
                log.flush()
                if 'Solution converged in' in line:
                    outcome = 'converged'
                elif 'Solution failed to converge' in line:
                    outcome = 'iteration_limit'
            code = process.wait()
    manifest.update(status='finished' if code == 0 else 'failed', ended_utc=now(),
                    exit_code=code, convergence=outcome)
    with (CASE / 'plot.log').open('a') as log:
        plotted = subprocess.run([sys.executable, str(CASE / 'plot_histories.py'),
                                  str(CASE / 'history.dat')], stdout=log, stderr=subprocess.STDOUT)
    manifest['plot_exit_code'] = plotted.returncode
    path.write_text(json.dumps(manifest, indent=2) + '\n')

def prepare():
    previous = next(BATCH.glob('*/manifest.json')).parent
    # Stop the specifically recorded launcher and its solver before transferring files.
    request = json.loads((BATCH / 'request.json').read_text())
    assert request['launcher_pid'] == 50924
    subprocess.run(['taskkill', '/PID', str(request['launcher_pid']), '/T', '/F'], check=True)
    checkpoint = (previous / 'restart.out').read_bytes()
    rows = re.sub(r'[\[\]()]', '', checkpoint.decode()).splitlines()
    iteration = int(rows[0].split()[0])
    values = [[float(x) for x in line.split()] for line in rows]
    assert 30000 <= iteration < 50000
    assert len(values) == 129 * 129 + 2
    assert all(len(row) == 5 for row in values[2:])
    assert all(math.isfinite(x) for row in values for x in row)
    # Retain the original completed state and all files from the temporary continuation.
    for name in ('manifest.json', 'restart.out', 'history.dat'):
        backup = CASE / (name + '.through30000.bak')
        assert not backup.exists()
        shutil.copy2(CASE / name, backup)
    for file in previous.iterdir():
        if file.is_file():
            shutil.copy2(file, CASE / ('transferred.' + file.name))
    for name in ('request.json', 'launcher.log'):
        shutil.copy2(BATCH / name, CASE / ('transferred.' + name))
    original_history = (CASE / 'history.dat').read_text()
    last = max(int(line.split()[0]) for line in original_history.splitlines()
               if line.split() and line.split()[0].isdigit())
    assert last == 30000
    # Console output is flushed every record, unlike the buffered history stream.
    records = {}
    for line in (previous / 'console.log').read_text().splitlines():
        fields = line.replace('[', '').replace(']', '').split()
        if len(fields) == 6 and fields[0].isdigit():
            n = int(fields[0])
            if 30000 < n <= iteration:
                assert all(math.isfinite(float(x)) for x in fields)
                records[n] = ' '.join(fields[:2] + fields[3:]) + '\n'
    if iteration > 30000:
        assert iteration in records
    with (CASE / 'history.dat').open('a', encoding='utf-8') as stream:
        for n in sorted(records):
            stream.write(records[n])
    with (CASE / 'console.log').open('a', encoding='utf-8') as stream:
        stream.write('\n=== Transferred continuation log ===\n')
        stream.write((previous / 'console.log').read_text())
    (CASE / 'restart.out').write_bytes(checkpoint)
    source = (previous / 'cavity.template-to-students.py').read_text(encoding='utf-8-sig')
    # Reuse the original header writer, but append with no repeated Tecplot headers.
    source = source.replace('fp1 = open("history.dat", "w")', 'fp1 = open("history.dat", "a")')
    source = source.replace('fp2 = open("cavity.dat", "w")', 'fp2 = open("cavity.dat", "a")')
    start = source.index('    fp1.write(', source.index('def output_file_headers():'))
    end = source.index('    fp2 = open', start)
    block = source[start:end]
    source = source[:start] + '    if fp1.tell() == 0:\n' + ''.join('    ' + line if line.strip() else line for line in block.splitlines(keepends=True)) + source[end:]
    start = source.index('    fp2.write(', source.index('def output_file_headers():'))
    end = source.index('    # Header for Screen Output', start)
    block = source[start:end]
    source = source[:start] + '    if fp2.tell() == 0:\n' + ''.join('    ' + line if line.strip() else line for line in block.splitlines(keepends=True)) + source[end:]
    # Flush each residual record so the combined history stays current.
    source = source.replace('        print(str(n)+', '        fp1.flush()\n        print(str(n)+')
    ast.parse(source)
    solver = CASE / 'solver.continue-to-50000.py'
    solver.write_bytes(source.encode('utf-8'))
    manifest = json.loads((CASE / 'manifest.json').read_text())
    manifest['source_settings'].update(irstr=1, nmax=50001)
    manifest.update(status='prepared', source_path=str(solver),
                    source_sha256=hashlib.sha256(solver.read_bytes()).hexdigest(),
                    restart={'iteration': iteration, 'sha256': hashlib.sha256(checkpoint).hexdigest()},
                    input_overrides={'irstr': 1, 'nmax': 50001},
                    output_mode='Append original history.dat and cavity.dat in place',
                    command=[sys.executable, '-u', solver.name])
    (CASE / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    with (CASE / 'continuation-launcher.log').open('w') as log:
        process = subprocess.Popen([sys.executable, '-u', str(Path(__file__).resolve()), '--run'],
                                   cwd=CASE, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                   creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
    (CASE / 'continuation-process.json').write_text(json.dumps({'launcher_pid': process.pid, 'started_utc': now()}, indent=2) + '\n')
    print('Case:', CASE)
    print('Restart checkpoint:', iteration, 'Launcher PID:', process.pid)

if __name__ == '__main__':
    if '--run' in sys.argv:
        supervise()
    else:
        prepare()
