"""Prepare fresh 513-node (512-cell) MMS and cavity cases for ARC submission."""
import ast
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from run_case import read_settings

def main():
    parents = [
        ROOT / 'runs/20261207_205246_419511_MMS_SGS_Re10_N257',
        ROOT / 'runs/20261207_204713_471683_Cavity_SGS_N257_Re500_Re1000',
    ]
    sources = []
    for parent in parents:
        for path in parent.glob('*/manifest.json'):
            m = json.loads(path.read_text())
            original = (path.parent / m['command'][-1]).read_bytes()
            assert hashlib.sha256(original).hexdigest() == m['source_sha256']
            source = original.decode('utf-8-sig').replace('\r\n', '\n')
            for key,value in dict(imax=513,jmax=513,irstr=0,nmax=300001).items():
                source,count = re.subn(rf'(?m)^{key}[ \t]*=[ \t]*[^#\r\n]+',f'{key} = {value} ',source)
                assert count == 1
            functions = lambda text: [ast.dump(n) for n in ast.parse(text).body if isinstance(n,ast.FunctionDef)]
            assert functions(source) == functions(original.decode('utf-8-sig'))
            settings = read_settings(source)
            assert settings['isgs'] == 1
            assert all(settings[k] == v for k,v in m['source_settings'].items() if k not in ('imax','jmax','irstr','nmax'))
            label = f"{'MMS' if settings['imms'] else 'Cavity'}_SGS_Re{settings['Re']:g}_N513"
            sources.append((label,source,settings,m['source_sha256']))
    assert len(sources)==3
    bundle = ROOT / 'arc/transfers' / ('aoe5434_512cells_' + datetime.now().strftime('%Y%m%d_%H%M%S'))
    (bundle / 'cases').mkdir(parents=True)
    entries=[]
    for label,source,settings,parent_hash in sources:
        folder=bundle/'cases'/label;folder.mkdir()
        payload=source.encode('utf-8');(folder/'solver.py').write_bytes(payload)
        metadata=dict(status='prepared',label=label,source_settings=settings,
            source_sha256=hashlib.sha256(payload).hexdigest(),parent_solver_sha256=parent_hash,
            captured_iteration=0,grid_cells=[512,512],grid_nodes=[513,513],
            note='Fresh initial conditions. No laptop simulations started or modified.')
        (folder/'manifest.json').write_text(json.dumps(metadata,indent=2)+'\n')
        entries.append(dict(folder='cases/'+label,label=label,target_iteration=300000))
    (bundle/'cases.json').write_text(json.dumps(entries,indent=2)+'\n')
    (bundle/'cases.count').write_text('3\n')
    for name in ('arc_runner.py','submit.sbatch','setup_environment.sbatch','submit_all.sh'):
        (bundle/name).write_bytes((ROOT/'arc'/name).read_bytes().replace(b'\r\n',b'\n'))
    (bundle/'plot_histories.py').write_bytes((ROOT/'plot_histories.py').read_bytes().replace(b'\r\n',b'\n'))
    (bundle/'README.txt').write_text(
        'Fresh 512x512-cell / 513x513-node runs: MMS SGS Re10; cavity SGS Re500 and Re1000.\n'
        'Cap 300000 iterations; CFL=0.5, kappa=0.1, Cx=Cy=0.01.\n'
        'Account: mftl_bubblevision on TinkerCliffs.\n'
        'Submit: bash submit_all.sh\n'
        'Array index 0=MMS Re10, 1=Cavity Re500, 2=Cavity Re1000.\n'
        'One CPU and 2GB per job. Environment setup runs on a compute node.\n'
        'Jobs have a 6-day 23-hour walltime, not a runtime guarantee.\n'
        'These serial fine meshes may need checkpoint restarts to reach the cap.\n'
        'Nothing has been submitted or started by preparing this bundle.\n')
    with zipfile.ZipFile(bundle.with_suffix('.zip'),'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for path in bundle.rglob('*'):
            if path.is_file():archive.write(path,path.relative_to(bundle.parent))
    print('Prepared:',bundle.with_suffix('.zip'))
    for i,e in enumerate(entries):print('Array',i,e['label'])

if __name__=='__main__':main()
