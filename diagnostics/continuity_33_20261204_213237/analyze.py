"""Offline diagnosis; reads only this directory's completed-run snapshot.

The solver is parsed as text for scalar/list constants. It is never imported,
compiled, or executed. No simulation update or boundary reset is performed.
"""
import ast
import csv
import hashlib
import json
import math
import operator
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm

HERE = Path(__file__).resolve().parent
SNAPSHOT = HERE / 'snapshot'
text = (SNAPSHOT / 'cavity.template-to-students.py').read_text(encoding='utf-8-sig')


def literal(node):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, (ast.List, ast.Tuple)):
        return [literal(x) for x in node.elts]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -literal(node.operand)
    if isinstance(node, ast.BinOp):
        functions = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
                     ast.Div: operator.truediv, ast.Pow: operator.pow}
        return functions[type(node.op)](literal(node.left), literal(node.right))
    raise ValueError('Only numeric literal expressions are permitted')


constants = {}
for node in ast.parse(text).body:
    if isinstance(node, ast.FunctionDef):
        break
    if isinstance(node, ast.Assign):
        for target in node.targets:
            if isinstance(target, ast.Name):
                constants[target.id] = literal(node.value)
c = constants
manifest = json.loads((SNAPSHOT / 'manifest.json').read_text())
assert hashlib.sha256((SNAPSHOT / 'cavity.template-to-students.py').read_bytes()).hexdigest() == manifest['source_sha256']
assert all(c[k] == v for k, v in manifest['source_settings'].items())
nx, ny = c['imax'], c['jmax']
dx = (c['xmax'] - c['xmin']) / (nx - 1)
dy = (c['ymax'] - c['ymin']) / (ny - 1)
length = c['xmax'] - c['xmin']
rho = c['rho']
mu = rho * c['uinf'] * length / c['Re']
nu = mu / rho
pi = math.acos(-1.)

# MMS field output is i-major (j is the inner loop); checkpoint is j-major.
zones = {}
zone = None
rows = []
selected = {1, 500, 1000, 5000, 10000, 20000, 25000, 29000, 29500, 30000}
for line in (SNAPSHOT / 'cavity.dat').read_text().splitlines():
    if line.startswith('zone '):
        zone = int(line.split('n=')[1].split()[0])
        rows = []
    elif zone in selected and line.strip() and (line[0].isdigit() or line[0] == '-'):
        row = [float(x) for x in line.split()]
        assert len(row) == 11
        rows.append(row)
        if len(rows) == nx * ny:
            zones[zone] = np.array(rows).reshape(nx, ny, 11)
            zone = None
checkpoint_lines = (SNAPSHOT / 'restart.out').read_text().replace('[', '').replace(']', '').splitlines()
checkpoint_iteration, checkpoint_time = [float(x) for x in checkpoint_lines[0].split()]
refs = np.array([float(x) for x in checkpoint_lines[1].split()])
checkpoint_rows = np.array([[float(x) for x in line.split()] for line in checkpoint_lines[2:]])
checkpoint = checkpoint_rows.reshape(ny, nx, 5).transpose(1, 0, 2)
assert int(checkpoint_iteration) == 30000
saved = zones[30000]
assert np.array_equal(saved[:, :, :5], checkpoint)
assert np.allclose(saved[:, :, 0], np.arange(nx)[:, None] * dx, rtol=0, atol=1e-16)
assert np.allclose(saved[:, :, 1], np.arange(ny)[None, :] * dy, rtol=0, atol=1e-16)
field = saved[:, :, 2:5]


def mms(x, y, k):
    argx = c['apx'][k]*pi*x/length
    argy = c['apy'][k]*pi*y/length
    argxy = c['apxy'][k]*pi*x*y/length/length
    return (c['phi0'][k]
            + c['phix'][k]*(c['fsinx'][k]*math.sin(argx)+(1-c['fsinx'][k])*math.cos(argx))
            + c['phiy'][k]*(c['fsiny'][k]*math.sin(argy)+(1-c['fsiny'][k])*math.cos(argy))
            + c['phixy'][k]*(c['fsinxy'][k]*math.sin(argxy)+(1-c['fsinxy'][k])*math.cos(argxy)))


def mass_source(x, y):
    # Same scalar arithmetic and evaluation coordinates as srcmms_mass().
    dudx = (c['phix'][1]*c['apx'][1]*pi/length*math.cos(c['apx'][1]*pi*x/length)
            + c['phixy'][1]*c['apxy'][1]*pi*y/length/length
            * math.cos(c['apxy'][1]*pi*x*y/length/length))
    dvdy = (-c['phiy'][2]*c['apy'][2]*pi/length*math.sin(c['apy'][2]*pi*y/length)
            - c['phixy'][2]*c['apxy'][2]*pi*x/length/length
            * math.sin(c['apxy'][2]*pi*x*y/length/length))
    return rho*dudx + rho*dvdy


source = np.zeros((nx, ny))
for j in range(1, ny):
    for i in range(1, nx):
        source[i, j] = c['imms'] * mass_source(length*i/(nx-1), (c['ymax']-c['ymin'])*j/(ny-1))


def residual(array):
    p, ux, vy = (array[:, :, k] for k in range(3))
    artificial_x, artificial_y = np.zeros((nx, ny)), np.zeros((nx, ny))
    beta = np.zeros((nx, ny))
    dt = np.zeros((nx, ny))
    dtvisc = 1 / (2*nu*(1/dx**2 + 1/dy**2))
    for i in range(1, nx-1):
        ic = min(max(i, 2), nx-3)
        for j in range(1, ny-1):
            jc = min(max(j, 2), ny-3)
            beta2 = max(ux[i, j]**2 + vy[i, j]**2, c['rkappa']*c['uinf']**2)
            lx = .5*(abs(ux[i, j])+math.sqrt(ux[i, j]**2+4.*beta2))
            ly = .5*(abs(vy[i, j])+math.sqrt(vy[i, j]**2+4.*beta2))
            d4x = (p[ic-2, j]-4.*p[ic-1, j]+6.*p[ic, j]-4.*p[ic+1, j]+p[ic+2, j])/dx**4
            d4y = (p[i, jc-2]-4.*p[i, jc-1]+6.*p[i, jc]-4.*p[i, jc+1]+p[i, jc+2])/dy**4
            artificial_x[i, j] = -(lx*c['Cx']*dx**3/beta2)*d4x
            artificial_y[i, j] = -(ly*c['Cy']*dy**3/beta2)*d4y
            beta[i, j] = beta2
            dt[i, j] = c['cfl']*min(dx/max(lx, ly), dtvisc)
    divergence = rho*((ux[2:, 1:-1]-ux[:-2, 1:-1])/(2*dx)
                      +(vy[1:-1, 2:]-vy[1:-1, :-2])/(2*dy))
    damping = artificial_x[1:-1, 1:-1]+artificial_y[1:-1, 1:-1]
    r = divergence-damping-source[1:-1, 1:-1]
    return r, beta[1:-1, 1:-1], dt[1:-1, 1:-1], divergence, damping


r, beta, dt, divergence, damping = residual(field)
history = []
for line in (SNAPSHOT / 'history.dat').read_text().splitlines():
    fields = line.replace('[', '').replace(']', '').split()
    if fields and fields[0].isdigit():
        history.append([float(x) for x in fields])
history = np.array(history)
assert history[-1, 0] == checkpoint_iteration and history[-1, 1] == checkpoint_time
rms = lambda a: float(np.sqrt(np.mean(np.asarray(a)**2)))
implied = float(history[-1, 2]*refs[0])
relative_difference = abs(rms(r)-implied)/implied
assert relative_difference < 1e-5, 'Reconstruction failed; do not interpret the spatial pattern'

ring = np.zeros(r.shape, dtype=bool)
ring[[0, -1], :] = True
ring[:, [0, -1]] = True
maximum = np.unravel_index(np.argmax(abs(r)), r.shape)
i, j = int(maximum[0]+1), int(maximum[1]+1)
rate = -beta*r
increment = -.5*dt*beta*r
stats = dict(
    iteration=int(checkpoint_iteration), pseudo_time=checkpoint_time,
    normalized_continuity=float(history[-1, 2]), first_step_normalization=float(refs[0]),
    history_implied_raw_RMS=implied, reconstructed_raw_RMS=rms(r),
    RMS_relative_difference=relative_difference, signed_mean=float(r.mean()),
    spatial_standard_deviation=float(r.std()), residual_min=float(r.min()), residual_max=float(r.max()),
    maximum_absolute_residual=float(abs(r[maximum])), maximum_signed_residual=float(r[maximum]),
    maximum_index_zero_based=[i, j], maximum_xy_m=[float(saved[i, j, 0]), float(saved[i, j, 1])],
    interior_nodes=r.size, ring_nodes=int(ring.sum()), ring_node_fraction=float(ring.mean()),
    ring_squared_residual_fraction=float(np.sum(r[ring]**2)/np.sum(r**2)),
    ring_RMS=rms(r[ring]), nonring_RMS=rms(r[~ring]),
    constant_component_energy_fraction=float(r.mean()**2/np.mean(r**2)),
    beta2_min=float(beta.min()), beta2_max=float(beta.max()),
    pressure_rate_mean=float(rate.mean()), pressure_rate_std=float(rate.std()),
    pressure_rate_CV=float(rate.std()/abs(rate.mean())),
    pressure_rate_min=float(rate.min()), pressure_rate_max=float(rate.max()),
    pressure_rate_constant_energy_fraction=float(rate.mean()**2/np.mean(rate**2)),
    frozen_half_sweep_increment_mean=float(increment.mean()),
    frozen_half_sweep_increment_CV=float(increment.std()/abs(increment.mean())),
    dt_min=float(dt.min()), dt_max=float(dt.max()),
    field_checkpoint_max_abs_difference=float(np.max(abs(saved[:, :, :5]-checkpoint))),
)

# Verify the actual saved walls, without replacing any pressure/velocity values.
exact = saved[:, :, 5:8]
walls = np.zeros((nx, ny), bool)
walls[[0, -1], :] = True
walls[:, [0, -1]] = True
stats['saved_wall_velocity_max_error'] = float(np.max(abs(field[:, :, 1:3][walls]-exact[:, :, 1:3][walls])))
p = field[:, :, 0]
stats['pressure_boundary_extrapolation_max_error'] = float(max(
    np.max(abs(p[0, 1:-1]-(2*p[1, 1:-1]-p[2, 1:-1]))),
    np.max(abs(p[-1, 1:-1]-(2*p[-2, 1:-1]-p[-3, 1:-1]))),
    np.max(abs(p[:, 0]-(2*p[:, 1]-p[:, 2]))),
    np.max(abs(p[:, -1]-(2*p[:, -2]-p[:, -3])))))
iref, jref = int((nx-1)/2+1), int((ny-1)/2+1)
stats['pressure_reference'] = dict(array_index_zero_based=[iref, jref],
    actual_xy_m=[float(saved[iref, jref, 0]), float(saved[iref, jref, 1])],
    target_xy_m=[length*(iref-1)/(nx-1), (c['ymax']-c['ymin'])*(jref-1)/(ny-1)],
    pressure_value=float(p[iref, jref]), target_pressure=mms(length*(iref-1)/(nx-1), length*(jref-1)/(ny-1), 0))
stats['pressure_reference']['MMS_pressure_at_actual_array_location'] = mms(saved[iref, jref, 0], saved[iref, jref, 1], 0)
stats['pressure_reference']['target_minus_MMS_at_actual_location'] = (
    stats['pressure_reference']['target_pressure']
    - stats['pressure_reference']['MMS_pressure_at_actual_array_location'])
# Algebraic, frozen-field gauge checks only. No sweeps or time updates are run.
projected_rate = rate-rate[iref-1, jref-1]
stats['frozen_rate_after_reference_projection_RMS'] = rms(projected_rate)
stats['frozen_rate_after_reference_projection_RMS_fraction'] = rms(projected_rate)/rms(rate)
stats['frozen_double_half_sweep_dp_estimate'] = float(2*increment.mean())
shifted = field.copy()
shifted[:, :, 0] += .125
shifted_residual = residual(shifted)[0]
stats['constant_pressure_shift_test'] = dict(shift=.125,
    max_abs_mass_residual_change=float(abs(shifted_residual-r).max()),
    RMS_mass_residual_change=rms(shifted_residual-r),
    note='Static copied arrays only; same velocity and MMS source; no time update or boundary reset.')
stats['term_means'] = dict(rho_divergence=float(divergence.mean()),
    artificial_viscosity_x_plus_y=float(damping.mean()), MMS_mass_source=float(source[1:-1,1:-1].mean()))
stats['late_field_changes'] = {}
for n in [20000, 25000, 29000, 29500]:
    change = field-zones[n][:, :, 2:5]
    stats['late_field_changes'][str(n)] = dict(max_abs_p=float(abs(change[:, :, 0]).max()),
        max_abs_u=float(abs(change[:, :, 1]).max()), max_abs_v=float(abs(change[:, :, 2]).max()))

with (HERE / 'interior_residuals.csv').open('w', newline='') as stream:
    writer = csv.writer(stream)
    writer.writerow(['i_zero_based', 'j_zero_based', 'x_m', 'y_m', 'signed_mass_residual',
                     'beta2', 'pressure_rate_frozen', 'half_sweep_dp_frozen', 'first_interior_ring',
                     'rho_divergence', 'artificial_viscosity_x_plus_y', 'MMS_mass_source'])
    for ii in range(nx-2):
        for jj in range(ny-2):
            writer.writerow([ii+1, jj+1, saved[ii+1, jj+1, 0], saved[ii+1, jj+1, 1],
                r[ii, jj], beta[ii, jj], rate[ii, jj], increment[ii, jj], int(ring[ii, jj]),
                divergence[ii, jj], damping[ii, jj], source[ii+1, jj+1]])

bound = float(abs(r).max())
fig, ax = plt.subplots(figsize=(7.5, 6), constrained_layout=True)
mesh = ax.pcolormesh(np.arange(.5, nx-1)*dx, np.arange(.5, ny-1)*dy, r.T,
                     cmap='RdBu_r', norm=TwoSlopeNorm(vmin=-bound, vcenter=0, vmax=bound), shading='flat')
ax.plot(saved[i, j, 0], saved[i, j, 1], 'kx', markersize=9)
ax.set(xlabel='x (m)', ylabel='y (m)', title='Signed continuity residual: 33×33 SGS–MMS, Re=10\nCFL=0.5, iteration 30,000')
ax.set_aspect('equal')
fig.colorbar(mesh, ax=ax, label='ρ(δx u + δy v) − (AVx + AVy) − MMS mass source')
fig.savefig(HERE / 'signed_continuity_heatmap.png', dpi=200)
plt.close(fig)

fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), constrained_layout=True)
for ax, values, title in [(axes[0], rate, 'Frozen pressure rate: −β² Rmass'),
                           (axes[1], rate-rate.mean(), 'Departure from its spatial mean')]:
    b = float(abs(values).max())
    image = ax.imshow(values.T, origin='lower', extent=[.5*dx,(nx-1.5)*dx,.5*dy,(ny-1.5)*dy],
                      cmap='RdBu_r', vmin=-b, vmax=b)
    ax.set(xlabel='x (m)', ylabel='y (m)', title=title)
    fig.colorbar(image, ax=ax)
fig.savefig(HERE / 'pressure_rate_pattern.png', dpi=180)
plt.close(fig)
(HERE / 'metrics.json').write_text(json.dumps(stats, indent=2)+'\n')
print(json.dumps(stats, indent=2))
