"""Portable Slurm runner: append to a copied case from its captured checkpoint."""
from datetime import datetime, timezone
import fcntl
import hashlib
import importlib.metadata
import json
from pathlib import Path
import signal
import subprocess
import sys

ROOT = Path(__file__).resolve().parent

def now():
    return datetime.now(timezone.utc).isoformat()

def main():
    entries = json.loads((ROOT / 'cases.json').read_text())
    entry = entries[int(sys.argv[1])]
    folder = ROOT / entry['folder']
    with (folder / 'arc.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        path = folder / 'manifest.json'
        manifest = json.loads(path.read_text())
        solver = folder / 'solver.py'
        assert hashlib.sha256(solver.read_bytes()).hexdigest() == manifest['source_sha256']
        checkpoint_path = folder / 'restart.out'
        if checkpoint_path.exists():
            with checkpoint_path.open() as checkpoint:
                iteration = int(checkpoint.readline().split()[0])
        else:
            assert manifest['source_settings']['irstr'] == 0, 'Missing restart checkpoint'
            iteration = 0
        target = manifest['source_settings']['nmax'] - 1
        if iteration >= target:
            print(f'Already at target: {iteration}')
            return
        # This bundle is a single captured segment; a later restart must first
        # reconcile any history beyond its last successful checkpoint.
        history_text = (folder / 'history.dat').read_text() if (folder / 'history.dat').exists() else ''
        rows = [line for line in history_text.splitlines()
                if line.split() and line.split()[0].isdigit()]
        if manifest['source_settings']['irstr'] == 0:
            assert iteration in (0,1) and not rows
        else:
            assert rows and int(rows[-1].split()[0]) == iteration, 'History/checkpoint must agree before starting'
        manifest.update(status='running', started_utc=now(), python_version=sys.version,
                        python_executable=sys.executable,
                        packages={name: importlib.metadata.version(name) for name in ('numpy', 'matplotlib')})
        path.write_text(json.dumps(manifest, indent=2) + '\n')
        outcome = 'unknown'
        code = 1
        interrupted = False
        with (folder / 'console.log').open('a', encoding='utf-8') as log:
            with subprocess.Popen([sys.executable, '-u', 'solver.py'], cwd=folder,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, encoding='utf-8', errors='replace') as process:
                def terminate(signum, frame):
                    nonlocal interrupted
                    interrupted = True
                    process.terminate()
                signal.signal(signal.SIGTERM, terminate)
                signal.signal(signal.SIGINT, terminate)
                manifest['solver_pid'] = process.pid
                path.write_text(json.dumps(manifest, indent=2) + '\n')
                for line in process.stdout:
                    log.write(line); log.flush()
                    print(line, end='', flush=True)
                    if 'Solution converged in' in line: outcome = 'converged'
                    if 'Solution failed to converge' in line: outcome = 'iteration_limit'
                code = process.wait()
        manifest.update(status='interrupted' if interrupted else 'finished' if code == 0 else 'failed',
                        convergence=outcome, exit_code=code, ended_utc=now())
        path.write_text(json.dumps(manifest, indent=2) + '\n')
        if code == 0:
            with (folder / 'plot.log').open('a') as log:
                plotted = subprocess.run([sys.executable, str(ROOT / 'plot_histories.py'),
                    str(folder / 'history.dat'), '--tol', str(manifest['source_settings']['toler'])],
                    stdout=log, stderr=subprocess.STDOUT)
            manifest['plot_exit_code'] = plotted.returncode
            path.write_text(json.dumps(manifest, indent=2) + '\n')
        raise SystemExit(code)

if __name__ == '__main__':
    main()
