"""Launch one fresh 257x257 SGS MMS Re10 run with the existing fine-grid cap."""
import ast
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from run_case import read_settings

for path in (ROOT / 'runs').rglob('manifest.json'):
    manifest = json.loads(path.read_text())
    settings = manifest.get('source_settings', {})
    if (manifest.get('status') in ('running', 'prepared') and
        all(settings.get(k) == v for k,v in dict(imax=257,jmax=257,imms=1,isgs=1,Re=10).items())):
        raise RuntimeError(f'A matching run already exists: {path.parent}')
parent = ROOT / 'runs/20261127_184014_MMS_SGS_129/20261127_184015_081919_MMS_SGS_Re10.0_N129x129_k0.1_Cx0.01_Cy0.01'
manifest = json.loads((parent / 'manifest.json').read_text())
assert manifest['status'] == 'finished'
original = (parent / manifest['command'][-1]).read_bytes()
assert hashlib.sha256(original).hexdigest() == manifest['source_sha256']
source = original.decode('utf-8-sig').replace('\r\n', '\n')
assert 'def _commit_checkpoint_with_retry(' in source
before = read_settings(source)
assert before['imms']==before['isgs']==1 and before['Re']==10
for key,value in dict(imax=257,jmax=257,irstr=0,nmax=300001).items():
    source,count = re.subn(rf'(?m)^{key}[ \t]*=[ \t]*[^#\r\n]+',f'{key} = {value} ',source)
    assert count == 1
after = read_settings(source)
assert all(after[k]==v for k,v in before.items() if k not in ('imax','jmax','irstr','nmax'))
functions = lambda text: [ast.dump(n) for n in ast.parse(text).body if isinstance(n,ast.FunctionDef)]
assert functions(source)==functions(original.decode('utf-8-sig'))
batch = ROOT / 'runs' / (datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'_MMS_SGS_Re10_N257')
batch.mkdir(exist_ok=False)
solver = batch / 'mms_Re10_N257.input.py'
solver.write_bytes(source.encode('utf-8'))
command = [sys.executable,'-u',str(ROOT/'run_case.py'),'--solver',str(solver),
           '--output-root',str(batch),'--until','300000','--name','MMS_SGS_Re10_N257x257_k0.1_CxCy0.01']
with (batch/'launcher.log').open('w',encoding='utf-8') as log:
    process = subprocess.Popen(command,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
                               creationflags=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP)
(batch/'request.json').write_text(json.dumps(dict(created_utc=datetime.now(timezone.utc).isoformat(),
    launcher_pid=process.pid,command=command,parent_case=str(parent),parent_source_sha256=manifest['source_sha256'],
    source_settings=after,note='Fresh MMS initialization; original numerical functions and safer checkpoint I/O retained.'),indent=2)+'\n')
print('MMS fine-grid batch:',batch)
print('Launcher PID:',process.pid)
