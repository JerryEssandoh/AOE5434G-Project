# Offline continuity plateau diagnosis

Only the completed 33x33 MMS/SGS, Re=10, CFL=0.5 archive was used. Its files were
checked for stable size and modification time, copied into `snapshot/`, and
hashed. The copied solver hash matches the run manifest. No simulation was
launched or stopped, no existing run was written, and the solver module was
never imported or executed. `analyze.py` implements only static field evaluation.

The primary field is the last complete Tecplot zone at iteration 30000,
pseudo-time 1.8310546875. All saved pressure and velocity values match the
iteration-30000 checkpoint exactly after accounting for the different order:
MMS field output is i-major/j-inner, while the checkpoint is j-major/i-inner.

## Reconstruction and validation

At all 31x31 interior nodes, the signed residual is

`R = rho * ((u[i+1,j]-u[i-1,j])/(2*dx) + (v[i,j+1]-v[i,j-1])/(2*dy)) - AVx - AVy - s_mass`.

This is the expression in the saved `check_iterative_convergence()`.
`srcmms_mass()` was transcribed with its scalar arithmetic, MMS amplitudes,
frequencies and evaluation coordinates. The MMS source is analytic, not a
numerical derivative of the saved exact field. `dx=dy=0.0015625 m`.

Artificial viscosity was independently reconstructed exactly as in the saved
`Compute_Artificial_Viscosity()`: beta2=max(u²+v², kappa*Uref²), the same local
lambda_x/y, and the five-point pressure fourth differences. The x-stencil center
is clamped to `ic=min(max(i,2),30)` and the y-stencil center similarly. Thus the
first interior ring uses the shifted/clamped fourth-difference stencil in the
actual code. AVx/y include their existing negative signs; R subtracts their sum.

Saved wall values were used directly, without imposing new boundaries. The wall
velocities match the saved MMS velocities exactly. Saved wall pressure satisfies
the two-neighbor linear extrapolation to within 4.44e-16. Top/bottom extrapolation
includes corners, as in the saved boundary routine. No cell-centered transpose,
ghost-cell convention or alternative derivative stencil was substituted.

| Measurement | Value |
|---|---:|
| Final normalized continuity | 7.31111655e-6 |
| Stored first-step raw normalization | 73.25808307 |
| Raw RMS implied by history x normalization | 5.355983835543518e-4 |
| Raw RMS reconstructed from saved field | 5.355983836064860e-4 |
| Relative RMS disagreement | 9.7338e-11 |
| Signed mean residual | +5.344502532652067e-4 |
| Maximum absolute residual | 6.518831237407596e-4 |
| First-ring node fraction | 120/961 = 12.48699% |
| First-ring squared-residual fraction | 13.27847% |

The agreement validates the field/normalization pairing and indexing. The tiny
remaining difference is consistent with the finite printed precision of the
history and normalization. Full values are in `metrics.json`; the per-node
signed residual, coordinates, beta2, frozen pressure rate, divergence, artificial
viscosity, and source are in `interior_residuals.csv`.

## Spatial pattern

![Signed residual, symmetric scale centered on zero](signed_continuity_heatmap.png)

Every interior residual is positive, from 4.73963e-4 to 6.51883e-4. Its maximum
is at zero-based `(i,j)=(1,31)`, physical `(x,y)=(0.0015625,0.0484375) m`
(one-based array indices would be `(2,32)`). The first ring is the union of
`i=1`, `i=31`, `j=1`, `j=31`; its corner nodes are counted once.

The ring contributes only slightly more energy than its node share. Its RMS is
5.52312e-4 versus 5.33171e-4 off the ring. This is a distributed, same-sign
imbalance, not a residual dominated by wall-adjacent nodes. This does not exclude
a boundary condition affecting the solution globally.

## Pressure update and projection

In `SGS_update_node()` the saved code uses

`step = 0.5*dt[i,j]`

`dp_dtau = beta2*(s_mass + AVx + AVy - rho*(dudx+dvdy)) = -beta2*R`

`p[i,j] += step*dp_dtau`.

Each sweep sees in-place neighboring updates. AV is recomputed before the forward
and backward sweeps and during the convergence check; the boundary conditions are
applied after each sweep. After both sweeps `pressure_rescaling()` subtracts a
single scalar pressure offset from **every** grid node. The continuity check then
evaluates R on that final, rescaled field.

The frozen-field pressure rate `-beta2*R` has mean -4.43346175736e-4 and spatial
standard deviation 1.32809637e-8. Its coefficient of variation is just
0.00299562%. A constant accounts for 99.9999999103% of its squared magnitude.
The unweighted residual has a mild smooth variation because beta2 ranges from
0.68017 to 0.93537: it is beta2*R, rather than R alone, that matters for pressure.

All local steps are 6.103515625e-5. Thus the *frozen* half-sweep pressure increment
is approximately -1.35298516e-8 everywhere; twice that would be -2.70597031e-8.
These are algebraic estimates, not measured full-iteration increments. The two
in-place sweeps and intermediate boundary/AV refreshes mean the actual total
cannot be identified exactly from the final saved field alone.

For illustration, subtracting the reference-node value from the frozen pressure
rate reduces its RMS to 1.47807e-8, only 0.00333389% of its original RMS. A uniform
pressure increment is precisely the component removed by the code's rescaling.
The complete saved fields at 25000, 29000, 29500, and 30000 are bitwise identical.
At 20000 they already differ from the final fields by at most 3.49e-14 in pressure
and 6.22e-15 in either velocity. These sampled states strongly support a fixed
point of the *pressure-rescaled iteration*, even though the continuity equation
itself retains a nonzero residual. The saved spacing cannot exclude a short
cycle that happens to repeat at the sampled iterations.

![Frozen pressure rate and its deviation from a constant](pressure_rate_pattern.png)

The evidence supports pressure corrections dominated by a constant pressure
shift that rescaling removes, allowing the reported mass residual to persist.
This explains a mechanism for the plateau; it does not yet prove which discrete
source/boundary compatibility condition or sweep effect selects its nonzero
amplitude. In particular, low wall-ring energy does not establish that the
pressure boundary treatment is harmless.

## Separate pressure-reference observation

The saved code uses zero-based pressure index `(17,17)` but computes its target
MMS pressure at coordinates associated with `(16,16)`. The actual sampled point
is `(0.0265625,0.0265625) m`, while the target corresponds to `(0.025,0.025) m`.
Their exact MMS pressures differ by approximately 9.60564e-4.

That is a pressure-gauge/reference error, not demonstrated here as the source of
the continuity plateau. Centered pressure gradients and fourth differences
annihilate a constant shift algebraically, and the extrapolation preserves it.
On a copied, frozen array, adding 0.125 to every pressure changes the reconstructed
continuity residual by at most 3.46e-14 (RMS change 7.10e-15). Therefore merely
changing the constant pressure target cannot remove a 5.36e-4 raw residual in
this saved field. Moving the reference node changes the iteration's projection
location as well; its dynamical effect was not tested.

## Smallest useful follow-up, requiring approval

An isolated restart from a **copy** of the completed 33x33 checkpoint for 1–3
iterations, with logging only and no numerical-parameter changes, could record:
the pressure increment after each sweep; the full pressure-increment mean and
spatial standard deviation just before rescaling; the scalar removed by
rescaling; and raw continuity RMS before/after it. Comparing that scalar with
the nearly uniform pressure increment would directly test the proposed
projection mechanism. This test has not been created or run. No new CFL sweep
is needed for the present diagnosis.
