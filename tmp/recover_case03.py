"""Recover the stopped case from its complete final field and restore the queue."""
import ast
from datetime import datetime, timezone
import hashlib
import json
import math
import operator
from pathlib import Path
import re
import shutil
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from run_matrix import process_alive, save

batch = ROOT / 'runs/20261203_200511_141085_case_matrix'
state = json.loads((batch / 'queue.json').read_text())
assert state['status'] == 'stopped' and process_alive(state['worker_pid']) is False
entry = next(e for e in state['cases'] if e['id'] == 3)
case = Path(entry['case_folder'])
manifest = json.loads((case / 'manifest.json').read_text())
assert manifest['status'] == 'failed' and process_alive(manifest['solver_pid']) is False
source = (case / manifest['command'][-1]).read_bytes()
assert hashlib.sha256(source).hexdigest() == manifest['source_sha256']

def literal(node):
    if isinstance(node, ast.Constant): return node.value
    if isinstance(node, (ast.List, ast.Tuple)): return [literal(x) for x in node.elts]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub): return -literal(node.operand)
    if isinstance(node, ast.BinOp):
        return {ast.Add:operator.add, ast.Sub:operator.sub, ast.Mult:operator.mul,
                ast.Div:operator.truediv, ast.Pow:operator.pow}[type(node.op)](literal(node.left),literal(node.right))
    raise ValueError('Unsupported numeric expression')

c = {}
for node in ast.parse(source.decode('utf-8-sig')).body:
    if isinstance(node, ast.FunctionDef): break
    if isinstance(node, ast.Assign):
        for target in node.targets:
            if isinstance(target, ast.Name): c[target.id] = literal(node.value)
assert all(c[k] == v for k,v in manifest['source_settings'].items())
nx, ny = c['imax'], c['jmax']
history = []
for line in (case / 'history.dat').read_text().splitlines():
    fields = line.replace('[','').replace(']','').split()
    if fields and fields[0].isdigit(): history.append([float(x) for x in fields])
assert all(b[0] > a[0] for a,b in zip(history,history[1:]))
last = history[-1]
iteration = int(last[0])
assert iteration == 141000
checkpoint_bytes = (case / 'restart.out').read_bytes()
checkpoint_lines = re.sub(r'[\[\]()]','',checkpoint_bytes.decode()).splitlines()
assert int(checkpoint_lines[0].split()[0]) == 140500
assert len(checkpoint_lines) == nx*ny+2
refs = [float(x) for x in checkpoint_lines[1].split()]
assert len(refs) == 3 and all(x > 0 and math.isfinite(x) for x in refs)
rows = []; zone = None
with (case / 'cavity.dat').open() as stream:
    for line in stream:
        if line.startswith('zone '):
            zone = int(line.split('n=')[1].split()[0])
            if zone == iteration: rows = []
        elif zone == iteration and line and (line[0].isdigit() or line[0]=='-'):
            row = [float(x) for x in line.split()]
            assert len(row) == 11 and all(math.isfinite(x) for x in row)
            rows.append(row)
assert zone == iteration and len(rows) == nx*ny
field = np.array(rows).reshape(nx,ny,11)
length = c['xmax']-c['xmin']; dx=length/(nx-1); dy=(c['ymax']-c['ymin'])/(ny-1)
assert np.allclose(field[:,:,0],np.arange(nx)[:,None]*dx,rtol=0,atol=1e-16)
assert np.allclose(field[:,:,1],np.arange(ny)[None,:]*dy,rtol=0,atol=1e-16)
p, ux, vy = field[:,:,2], field[:,:,3], field[:,:,4]
damping=np.zeros((nx,ny)); source_mass=np.zeros((nx,ny)); pi=math.acos(-1)
for i in range(1,nx-1):
    ic=min(max(i,2),nx-3); x=length*i/(nx-1)
    for j in range(1,ny-1):
        jc=min(max(j,2),ny-3); y=(c['ymax']-c['ymin'])*j/(ny-1)
        beta=max(ux[i,j]**2+vy[i,j]**2,c['rkappa']*c['uinf']**2)
        lx=.5*(abs(ux[i,j])+math.sqrt(ux[i,j]**2+4*beta))
        ly=.5*(abs(vy[i,j])+math.sqrt(vy[i,j]**2+4*beta))
        d4x=(p[ic-2,j]-4*p[ic-1,j]+6*p[ic,j]-4*p[ic+1,j]+p[ic+2,j])/dx**4
        d4y=(p[i,jc-2]-4*p[i,jc-1]+6*p[i,jc]-4*p[i,jc+1]+p[i,jc+2])/dy**4
        damping[i,j]=-(lx*c['Cx']*dx**3/beta)*d4x-(ly*c['Cy']*dy**3/beta)*d4y
        dudx=c['phix'][1]*c['apx'][1]*pi/length*math.cos(c['apx'][1]*pi*x/length)+c['phixy'][1]*c['apxy'][1]*pi*y/length/length*math.cos(c['apxy'][1]*pi*x*y/length/length)
        dvdy=-c['phiy'][2]*c['apy'][2]*pi/length*math.sin(c['apy'][2]*pi*y/length)-c['phixy'][2]*c['apxy'][2]*pi*x/length/length*math.sin(c['apxy'][2]*pi*x*y/length/length)
        source_mass[i,j]=c['rho']*dudx+c['rho']*dvdy
r=c['rho']*((ux[2:,1:-1]-ux[:-2,1:-1])/(2*dx)+(vy[1:-1,2:]-vy[1:-1,:-2])/(2*dy))-damping[1:-1,1:-1]-source_mass[1:-1,1:-1]
raw=float(np.sqrt(np.mean(r*r))); implied=last[2]*refs[0]
relative=abs(raw-implied)/implied
assert relative < 1e-5, f'Field/history mismatch: {relative}'
print('Complete saved field validated at', iteration, 'relative RMS difference:', relative, flush=True)
tag=datetime.now().strftime('%Y%m%d_%H%M%S')
for name in ('manifest.json','restart.out','history.dat','continuation-launcher.log','continuation-process.json'):
    if (case/name).exists(): shutil.copy2(case/name,case/(name+f'.before-recovery-{tag}.bak'))
shutil.copy2(batch/'queue.json',batch/f'queue.before-recovery-{tag}.json')
lines=[f'{iteration} {last[1]}', ' '.join(repr(x) for x in refs)]
for j in range(ny):
    for i in range(nx): lines.append(' '.join(repr(float(x)) for x in field[i,j,:5]))
pending=case/'restart.recovered.pending.out'
pending.write_text('\n'.join(lines)+'\n',encoding='utf-8')
pending.replace(case/'restart.out')
recovery=dict(created_utc=datetime.now(timezone.utc).isoformat(), recovered_iteration=iteration,
              old_checkpoint_iteration=140500, history_preserved=True, reconstructed_raw_RMS=raw,
              history_implied_raw_RMS=implied, relative_RMS_difference=relative,
              field_zone=iteration, normalization_reference=refs,
              note='Checkpoint recovered from complete i-major field zone, written in j-major checkpoint order.')
(case/f'recovery-{tag}.json').write_text(json.dumps(recovery,indent=2)+'\n')
command=[sys.executable,str(ROOT/'tmp/continue_case_in_place.py'),str(case),
         '--until','175000','--expect-iteration',str(iteration),'--recover-failed','--atomic-checkpoints']
subprocess.run(command,cwd=ROOT,check=True)
# The helper has launched the solver; restore the waiting queue without launching another solver.
state.pop('error',None)
state['status']='prepared'
entry.update(status='waiting_existing',continue_until=175000)
save(batch,state)
with (batch/'queue.log').open('a',encoding='utf-8') as log:
    worker=subprocess.Popen([sys.executable,'-u',str(ROOT/'run_matrix.py'),'--run',str(batch)],cwd=ROOT,
                            stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
                            creationflags=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP)
print('Queue restored; worker PID:',worker.pid)
