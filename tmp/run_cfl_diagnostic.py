"""Run a simultaneous lower-CFL MMS diagnostic and compare at matching pseudo-time."""
import argparse
import ast
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / 'runs/20261127_183652_MMS_SGS_33_65/20261127_183652_434926_MMS_SGS_Re10.0_N33x33_k0.1_Cx0.01_Cy0.01'


def compare(baseline, diagnostic, output):
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    def read(case):
        rows = []
        for line in (case / 'history.dat').read_text().splitlines():
            fields = line.replace('[', '').replace(']', '').split()
            if fields and fields[0].isdigit():
                if len(fields) != 5:
                    raise ValueError('Incomplete history record')
                rows.append([float(x) for x in fields])
        array = np.array(rows)
        with (case / 'restart.out').open() as stream:
            stream.readline()
            refs = [float(x) for x in stream.readline().replace('[', '').replace(']', '').split()]
        if not np.all(np.isfinite(array)) or not np.all(np.diff(array[:, 1]) > 0):
            raise ValueError('History must contain finite, increasing pseudo-times')
        if len(refs) != 3 or refs[0] <= 0:
            raise ValueError('No valid first-step continuity normalization')
        return array, refs[0]

    first, ref1 = read(baseline)
    second, ref2 = read(diagnostic)
    common_end = min(first[-1, 1], second[-1, 1])
    common_start = max(first[0, 1], second[0, 1])
    times = second[(second[:, 1] >= common_start) & (second[:, 1] <= common_end), 1]
    if len(times) < 2:
        raise ValueError('Insufficient overlapping pseudo-time')
    times = np.unique(np.append(times, common_end))
    normalized1 = np.interp(times, first[:, 1], first[:, 2])
    normalized2 = np.interp(times, second[:, 1], second[:, 2])
    raw1, raw2 = normalized1 * ref1, normalized2 * ref2
    with (output / 'matched_pseudotime_continuity.csv').open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['pseudo_time', 'CFL0.5_normalized', 'CFL0.25_normalized',
                         'CFL0.5_raw_RMS', 'CFL0.25_raw_RMS'])
        writer.writerows(zip(times, normalized1, normalized2, raw1, raw2))
    summary = dict(baseline=str(baseline), diagnostic=str(diagnostic),
                   common_pseudo_time=float(common_end),
                   baseline_last_iteration=int(first[-1, 0]),
                   diagnostic_last_iteration=int(second[-1, 0]),
                   baseline_first_step_continuity_RMS=ref1,
                   diagnostic_first_step_continuity_RMS=ref2,
                   baseline_raw_RMS_at_common_end=float(raw1[-1]),
                   diagnostic_raw_RMS_at_common_end=float(raw2[-1]),
                   raw_RMS_ratio_lower_CFL_to_baseline=float(raw2[-1] / raw1[-1]),
                   baseline_normalized_at_common_end=float(normalized1[-1]),
                   diagnostic_normalized_at_common_end=float(normalized2[-1]),
                   note='Raw RMS reconstructed using each run\'s stored first-step reference. '
                        'CSV uses linear interpolation within the common pseudo-time range. '
                        'Assess the curves for a plateau before drawing a CFL conclusion.')
    (output / 'comparison.json').write_text(json.dumps(summary, indent=2) + '\n')
    fig, axes = plt.subplots(2, 1, figsize=(9, 8), sharex=True, constrained_layout=True)
    for data, reference, label in [(first, ref1, 'CFL=0.5'), (second, ref2, 'CFL=0.25')]:
        axes[0].semilogy(data[:, 1], data[:, 2], label=label)
        axes[1].semilogy(data[:, 1], data[:, 2] * reference, label=label)
    axes[0].set_ylabel('Normalized continuity residual')
    axes[1].set_ylabel('Raw continuity RMS')
    axes[1].set_xlabel('Pseudo-time')
    for axis in axes:
        axis.grid(True, alpha=.3)
        axis.legend()
    fig.suptitle('33×33 SGS–MMS: CFL comparison at matching pseudo-time')
    fig.savefig(output / 'CFL_continuity_comparison.png', dpi=180)
    plt.close(fig)
    return summary


def worker(batch):
    request_path = batch / 'request.json'
    request = json.loads(request_path.read_text())
    try:
        request['status'] = 'running'
        request_path.write_text(json.dumps(request, indent=2) + '\n')
        with (batch / 'launcher.log').open('w', encoding='utf-8') as log:
            code = subprocess.run(request['command'], cwd=ROOT, stdin=subprocess.DEVNULL,
                                  stdout=log, stderr=subprocess.STDOUT).returncode
        request['solver_launcher_exit_code'] = code
        if code != 0:
            raise RuntimeError(f'Diagnostic solver exited with code {code}')
        cases = list(batch.glob('*/manifest.json'))
        assert len(cases) == 1
        request['case_folder'] = str(cases[0].parent)
        compare(Path(request['baseline']), cases[0].parent, batch)
        request['status'] = 'finished'
    except Exception as error:
        request.update(status='failed', error=str(error))
        raise
    finally:
        request_path.write_text(json.dumps(request, indent=2) + '\n')


def launch():
    manifest = json.loads((BASELINE / 'manifest.json').read_text())
    original = (BASELINE / 'cavity.template-to-students.py').read_bytes()
    assert hashlib.sha256(original).hexdigest() == manifest['source_sha256']
    assert manifest['source_settings']['cfl'] == .5
    assert manifest['source_settings']['irstr'] == 0
    source = original.decode('utf-8-sig').replace('\r\n', '\n')
    edited, count = re.subn(r'(?m)^cfl[ \t]*=[ \t]*[^#\r\n]+', 'cfl = 0.25 ', source)
    assert count == 1
    restored = re.sub(r'(?m)^cfl[ \t]*=[ \t]*[^#\r\n]+', 'cfl = 0.5 ', edited)
    assert ast.dump(ast.parse(restored)) == ast.dump(ast.parse(source))
    batch = ROOT / 'runs' / (datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '_CFL025_MMS_SGS_N33_diagnostic')
    batch.mkdir()
    solver = batch / 'diagnostic.input.py'
    solver.write_bytes(edited.encode('utf-8'))
    command = [sys.executable, '-u', str(ROOT / 'run_case.py'), '--solver', str(solver),
               '--output-root', str(batch), '--until', '60000',
               '--name', 'MMS_SGS_Re10_N33x33_CFL0.25_matched_pseudotime']
    request = dict(status='prepared', created_utc=datetime.now(timezone.utc).isoformat(),
                   baseline=str(BASELINE), baseline_source_sha256=manifest['source_sha256'],
                   command=command, iteration_cap=60000,
                   note='Only CFL and iteration cap changed from baseline. Fresh initialization; '
                        'same pressure rescaling, boundary conditions and numerical method. '
                        'Authorized simultaneous diagnostic; the sequential matrix stays active.')
    (batch / 'request.json').write_text(json.dumps(request, indent=2) + '\n')
    with (batch / 'diagnostic-driver.log').open('w') as log:
        process = subprocess.Popen([sys.executable, '-u', str(Path(__file__).resolve()), '--run', str(batch)],
                                   cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                   creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
    (batch / 'process.json').write_text(json.dumps({'driver_pid': process.pid}) + '\n')
    print('Diagnostic folder:', batch)
    print('Driver PID:', process.pid)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path)
    args = parser.parse_args()
    if args.run:
        worker(args.run.resolve())
    else:
        launch()
