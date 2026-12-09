"""Validate staged run snapshots and write an index without changing live outputs."""
import ast
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parent

def staged(path):
    return subprocess.check_output(['git','show',':'+path])

def main():
    paths=subprocess.check_output(['git','ls-files','-z']).decode().split('\0')
    queue=json.loads(staged('runs/20261203_200511_141085_case_matrix/queue.json'))
    ids={Path(e['case_folder']).resolve():e['id'] for e in queue['cases'] if e.get('case_folder')}
    records=[];table=[]
    for path in paths:
        if not (path.startswith('runs/') and path.endswith('/manifest.json')):continue
        folder=Path(path).parent
        manifest=json.loads(staged(path));s=manifest['source_settings']
        source=staged((folder/manifest['command'][-1]).as_posix())
        assert hashlib.sha256(source).hexdigest()==manifest['source_sha256'],path
        ast.parse(source.decode('utf-8-sig'))
        history=[]
        for line in staged((folder/'history.dat').as_posix()).decode().splitlines():
            fields=line.replace('[','').replace(']','').split()
            if fields and fields[0].isdigit():
                assert len(fields)==5 and all(math.isfinite(float(x)) for x in fields),path
                history.append([float(x) for x in fields])
        assert history and all(b[0]>a[0] for a,b in zip(history,history[1:])),path
        checkpoint=staged((folder/'restart.out').as_posix()).decode().replace('[','').replace(']','').splitlines()
        assert len(checkpoint)==s['imax']*s['jmax']+2,path
        assert all(len(row.split())==5 for row in checkpoint[2:]),path
        assert all(math.isfinite(float(x)) for line in checkpoint for x in line.split()),path
        iteration=int(checkpoint[0].split()[0]);assert iteration<=history[-1][0],path
        mode='MMS' if s['imms'] else 'Cavity';method='SGS' if s['isgs'] else 'PJ'
        case_id=ids.get((ROOT/folder).resolve(),'CFL025' if s['cfl']==.25 else 'Fine')
        outcome=manifest.get('convergence') if manifest['status']!='running' else 'running'
        relative=folder.relative_to('runs').as_posix()
        records.append(dict(case_id=case_id,mode=mode,method=method,Re=s['Re'],
            grid=[s['imax'],s['jmax']],cfl=s['cfl'],status=manifest['status'],outcome=outcome,
            last_history_iteration=int(history[-1][0]),checkpoint_iteration=iteration,
            target_iteration=s['nmax']-1,normalized_residuals=history[-1][2:],folder=folder.as_posix()))
        table.append(f"| {case_id} | {mode} {method}, Re={s['Re']:g} | {s['imax']}x{s['jmax']} | {outcome} | {int(history[-1][0])} | {iteration} | [Case]({relative}/) |")
        print('Verified',case_id,mode,s['Re'],s['imax'],int(history[-1][0]),'checkpoint',iteration)
    archives=[]
    for path in paths:
        if path.startswith('runs/') and path.endswith('/cavity.dat.archive.json'):
            data=json.loads(staged(path));archives.append(dict(folder=str(Path(path).parent),**data))
    timestamp=datetime.now(timezone.utc).isoformat()
    (ROOT/'runs/share_snapshot.json').write_text(json.dumps(dict(prepared_utc=timestamp,
        cases=records,lossless_field_archives=archives,
        scope='Local progress snapshot. ARC-only outputs are not downloaded; user-reported ARC plot progress is recorded separately.'),indent=2)+'\n')
    (ROOT/'runs/README.md').write_text('# Shared simulation results\n\nLocal snapshot prepared '+timestamp+' (UTC).\n\n'
        '| ID | Case | Grid nodes | Outcome | History iteration | Checkpoint | Files |\n'
        '|---|---|---|---|---:|---:|---|\n'+'\n'.join(table)+'\n\n'
        'Case 14 belongs to the project partner. Case 16 is the additional 33x33 MMS Point Jacobi case. '
        'Fine identifies the three new 257x257 local runs; CFL025 is the lower-CFL diagnostic. '
        '`iteration_limit` means the cap was reached without satisfying the 1e-8 tolerance. '
        'Cases 08 and 12 were stopped locally by user request.\n\n'
        'ARC runs are independent copies: see [reported ARC plot progress](../arc/REPORTED_RESULTS.md). '
        'The remote ARC histories and PNGs have NOT been downloaded into this snapshot. '
        'ARC submission bundles, 512-cell inputs and plotting tools are under [arc](../arc/).\n\n'
        'Large field histories are shared through Git LFS. Many use lossless 50 MiB gzip chunks; '
        'their metadata records the last complete field zone. After cloning, run `git lfs pull` '
        'and `python restore_field_archives.py` to join, verify and restore fields. Existing local '
        'field files are never overwritten. Incomplete trailing zones are excluded from new archives.\n\n'
        'Active histories/checkpoints were captured at slightly different times without stopping simulations. '
        'Their plots may lag the latest history. A later push is needed to share additional progress. '
        'Archived sources preserve exact bytes for their saved hashes.\n\n'
        'See the [continuity diagnosis](../diagnostics/continuity_33_20261204_213237/report.md), '
        '[matrix instructions](../MATRIX.md), and [run instructions](../RUNS.md).\n',encoding='utf-8')
    for path in paths:
        if path.endswith('.py'):ast.parse(staged(path).decode('utf-8-sig'),filename=path)
    print('Validated all staged Python syntax and',len(records),'history/checkpoint/source pairs')

if __name__=='__main__':main()
