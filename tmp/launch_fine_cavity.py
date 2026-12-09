"""Launch the authorized fresh 257x257 Re500/Re1000 SGS cavity runs."""
import ast
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from run_case import read_settings

matrix = ROOT / 'runs/20261203_200511_141085_case_matrix'
queue = json.loads((matrix / 'queue.json').read_text())
batch = ROOT / 'runs' / (datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '_Cavity_SGS_N257_Re500_Re1000')
assert shutil.disk_usage(ROOT).free > 15*1024**3, 'Insufficient free disk for the full saved field histories'
prepared = []
for case_id, reynolds in ((12, 500), (13, 1000)):
    entry = next(e for e in queue['cases'] if e['id'] == case_id)
    parent = Path(entry['case_folder'])
    manifest = json.loads((parent / 'manifest.json').read_text())
    source_path = parent / manifest['command'][-1]
    original = source_path.read_bytes()
    assert hashlib.sha256(original).hexdigest() == manifest['source_sha256']
    source = original.decode('utf-8-sig').replace('\r\n', '\n')
    assert 'def _commit_checkpoint_with_retry(' in source
    baseline_settings = read_settings(source)
    assert baseline_settings['Re'] == reynolds and baseline_settings['isgs'] == 1 and baseline_settings['imms'] == 0
    for key, value in dict(imax=257, jmax=257, nmax=300001, irstr=0).items():
        source, count = re.subn(rf'(?m)^{key}[ \t]*=[ \t]*[^#\r\n]+', f'{key} = {value} ', source)
        assert count == 1
    settings = read_settings(source)
    for key, value in baseline_settings.items():
        if key not in ('imax', 'jmax', 'nmax', 'irstr'):
            assert settings[key] == value
    # All numerical functions and checkpoint handling remain unchanged.
    original_functions = [ast.dump(n) for n in ast.parse(original.decode('utf-8-sig')).body if isinstance(n, ast.FunctionDef)]
    new_functions = [ast.dump(n) for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)]
    assert original_functions == new_functions
    prepared.append((reynolds, source, source_path, hashlib.sha256(original).hexdigest(), settings))
(batch / 'inputs').mkdir(parents=True, exist_ok=False)
request = dict(created_utc=datetime.now(timezone.utc).isoformat(), grid=[257, 257],
               iteration_cap=300000, initialization='Fresh, irstr=0; no interpolated restart',
               parallel=True, cases=[])
for reynolds, source, parent_source, parent_hash, settings in prepared:
    solver = batch / 'inputs' / f'cavity_Re{reynolds}_N257.py'
    solver.write_bytes(source.encode('utf-8'))
    label = f'Cavity_SGS_Re{reynolds}_N257x257_k0.1_CxCy0.01'
    command = [sys.executable, '-u', str(ROOT / 'run_case.py'), '--solver', str(solver),
               '--output-root', str(batch), '--until', '300000', '--name', label]
    with (batch / f'launcher_Re{reynolds}.log').open('w', encoding='utf-8') as log:
        process = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                                   stdout=log, stderr=subprocess.STDOUT,
                                   creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
    request['cases'].append(dict(Re=reynolds, label=label, launcher_pid=process.pid,
        command=command, parent_source=str(parent_source), parent_source_sha256=parent_hash,
        source_settings=settings))
(batch / 'request.json').write_text(json.dumps(request, indent=2) + '\n')
print('Fine-grid batch:', batch)
for entry in request['cases']:
    print('Re:', entry['Re'], 'Launcher PID:', entry['launcher_pid'])
