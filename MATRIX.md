# Project case queue

The sequential queue is recorded in
[`queue.json`](runs/20261203_200511_141085_case_matrix/queue.json).
Its worker log is
[`queue.log`](runs/20261203_200511_141085_case_matrix/queue.log).

Cases 01 and 02 reuse the existing 33x33 and 65x65 MMS/SGS archives.
They reached their iteration caps without meeting the residual tolerance.
Case 03 reuses the active 129x129 MMS/SGS run and waits for its existing
150000-iteration segment to finish, then automatically continues it to the updated
175000-iteration target before moving to the next case. Its history continues in
the original folder. The existing convergence tolerance still permits an earlier stop.

An additional user-requested case 16 (MMS, Point Jacobi, Re=10, 33x33,
kappa=0.1, Cx=Cy=0.01) is queued immediately after case 03, with the same
30000-iteration cap and saved-output setup.

The worker then runs 04, 05, 06, 07, 08, 09, 10, 11, 12, 13, and 15
one at a time. Every new case starts from its initial conditions with a
30000-iteration cap, CFL=0.5, and the existing 1e-8 normalized residual
tolerance. Reaching the cap is recorded as `iteration_limit`, not convergence.
Case 14 is assigned to the project partner and is not launched locally.

| ID | Case | Method | Re | Grid points | kappa | Cx = Cy |
|---|---|---|---:|---|---:|---:|
| 01 | MMS | SGS | 10 | 33x33 | 0.1 | 0.01 |
| 02 | MMS | SGS | 10 | 65x65 | 0.1 | 0.01 |
| 03 | MMS | SGS | 10 | 129x129 | 0.1 | 0.01 |
| 04 | MMS | SGS | 10 | 65x65 | 0.1 | 1/128 = 0.0078125 |
| 05 | MMS | SGS | 10 | 65x65 | 0.1 | 1/32 = 0.03125 |
| 06 | Cavity | SGS | 100 | 33x33 | 0.1 | 0.01 |
| 07 | Cavity | SGS | 100 | 65x65 | 0.1 | 0.01 |
| 08 | Cavity | SGS | 100 | 129x129 | 0.1 | 0.01 |
| 09 | Cavity | PJ | 100 | 65x65 | 0.1 | 0.01 |
| 10 | Cavity | SGS | 100 | 65x65 | 0.01 | 0.01 |
| 11 | Cavity | SGS | 100 | 65x65 | 0.5 | 0.01 |
| 12 | Cavity | SGS | 500 | 129x129 | 0.1 | 0.01 |
| 13 | Cavity | SGS | 1000 | 129x129 | 0.1 | 0.01 |
| 14 | Cavity, partner's independent solver | Partner | 100 | 64x64 cells | — | — |
| 15 | Cavity | PJ | 100 | 129x129 | 0.1 | 0.01 |

The timestamped case folders for new runs are created under the matrix batch
directory when each case actually starts. They contain the saved solver inputs,
manifest, console log, history, field output, checkpoint, and residual plot,
using the existing `run_case.py` setup. Input copies are prepared under `inputs/`.

The queue records numerical failures separately and proceeds to the next case.
If the existing case 03 fails or stops unexpectedly, the queue stops for review
rather than starting another solver alongside it. `finished` in the queue means
the scheduled local cases have exited; inspect each convergence outcome.

Keep the laptop plugged in and awake for both the simulation and queue worker.
The worker runs locally in the background; GitHub does not run or update it.

## Follow-up continuations to 60000 iterations

After all initial segments finished, the user requested that the other
unconverged cases continue to 60000 total iterations initially. Cases 01, 02,
16, 04–13, and 15 now continue sequentially in that order, appending in their
existing case folders. Case 03 remains at 200000 iterations; case 14 remains
partner-owned. The separate CFL=0.25 diagnostic already reached 60000 and is
not repeated. All 14 selected checkpoints and matching histories were validated
before restarting the queue. Backups are made in each case before its
continuation starts, and new checkpoint files are flushed before replacing the
previous checkpoint, with retries for temporary replacement errors.

The authoritative live state remains `queue.json`; `previous_segments` records
the earlier iteration cap and convergence outcome for each continued case.

The Re=100, 129x129 SGS cavity case (08) has subsequently been extended to
200000 total iterations. It is scheduled immediately after the active case 11,
then cases 12, 13, and 15 also continue toward their updated 200000-iteration caps.
Case 08 appends to its original history and retains its prior 60000-iteration state.
Cases 12 and 13 are the 129x129 SGS cavity runs at Re=500 and Re=1000;
case 15 is the 129x129 Point Jacobi cavity run at Re=100. Their existing
checkpoints and saved settings were validated before the targets were changed.

## Parallel mode

The user subsequently requested that all remaining cases run together. Cases
08, 12, 13, and 15 now run concurrently toward 200000 total iterations in their
existing folders. Case 08 was left running while the other three resumed their
saved checkpoints. `parallel_matrix.py` monitors these independent solvers;
`queue.json` records `mode: parallel` and `active_case_ids`. Its controller log
is `parallel-controller.log`. The earlier sequential ordering is historical.

Case 08 was subsequently stopped at user request. Its history ends at 124850,
with a checkpoint at 124500; cases 12, 13 and 15 continue independently.

## New 257x257 runs

The user requested and confirmed two fresh 257x257 SGS cavity runs, at Re=500
and Re=1000, capped at 300000 total iterations each. These run alongside the
existing 129x129 cases. CFL=0.5, kappa=0.1, and Cx=Cy=0.01 are retained;
initialization is fresh (`irstr=0`) with the same boundary conditions and
pressure rescaling. They retain the safer temporary checkpoint replacement.

Their batch is `runs/20261207_204713_471683_Cavity_SGS_N257_Re500_Re1000`.
Each has its own timestamped case directory, history, fields, checkpoint,
manifest, logs and residual plot. `request.json` records the source provenance
and launcher PIDs. These two runs are independent of the matrix controller.
