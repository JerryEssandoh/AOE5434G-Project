# Saving CFD runs

Run these commands from the project folder in PowerShell.

## Preserve outputs already in the project root

```powershell
python .\run_case.py --save-existing --name existing_outputs
```

This copies the current files into a new timestamped directory under `runs/`.
It does not launch or stop a solver. Files copied during an active run may be
incomplete or from different iterations. Existing plots may be from older runs.
The manifest marks these archives as unverified snapshots; copied source settings
are not proof of the configuration that produced those outputs.

## Start each future run

1. Set the inputs in `Solution Files/cavity.template-to-students.py`.
2. Keep `irstr=0` for a fresh run.
3. Launch:

```powershell
python .\run_case.py
```

The folder name records MMS/cavity, SGS/PJ, Reynolds number, grid, kappa, and
artificial viscosity coefficients. Every invocation creates a new directory.
An optional label replaces the descriptive portion of the name:

```powershell
python .\run_case.py --name MMS_SGS_N33_diagnostic
```

The launcher copies the configured solver and plotting script before starting.
The solver runs with the new folder as its working directory, so `history.dat`,
`cavity.dat`, and `restart.out` are written there directly. The original solver
and root outputs are not changed. No solver settings or numerical methods are
modified by the launcher.

Each new run also saves:

- `console.log`: live solver output, including final MMS error norms.
- `manifest.json`: literal source inputs, source hash, Git commit, Python version,
  timestamps, process status, and convergence outcome.
- `solver.diff`: source differences from Git HEAD when Git is available.
- `history.dat_residuals.png`: generated after the solver exits, when history is readable.
- `plot.log`: plotting output or errors.

`finished` means the process exited successfully; inspect `convergence` to
distinguish `converged` from `iteration_limit`. An interrupted run retains the
files written so far. If the terminal is forcibly closed, the manifest may still
say `running`; output files remain in the case directory.

## Continue a saved run

Use source settings matching the checkpoint's original mesh, Reynolds number,
method, and parameters. The old checkpoint format does not record these inputs.
For a checkpoint saved at iteration 30000:

```powershell
python .\run_case.py --restart '.\runs\YOUR_CASE\restart.out' --expect-iteration 30000 --until 50000
```

The launcher validates the checkpoint before creating a case. It sets `irstr=1`
and `nmax=50001` only in the copied solver. The first update is iteration 30001;
the last is 50000 unless convergence occurs earlier. Original normalization
references and pseudo-time are loaded from the checkpoint.

The original checkpoint is left untouched. The continuation folder retains an
immutable copy as `restart.input.out`; its working `restart.out` is updated as
the calculation progresses. `history.dat` and `cavity.dat` contain the continuation
segment; keep the parent case for the earlier history and solution zones.

The root solver's restart reader now loads every grid row without rewriting the
input while reading it. Restart coordinates are written with the proper spacing;
old checkpoints are loaded by row order to accommodate their coordinate error.

To regenerate plots for saved cases:

```powershell
python .\plot_histories.py .\runs
```

These folders contain the full solution history and can grow large. They are
local archives, not a backup on another drive or service. This setup does not
change Git tracking or delete older cases.

## Sharing this repository

Large `cavity.dat` field-history files (including transferred copies) use Git LFS.
After cloning, install Git LFS and run `git lfs install` and `git lfs pull` to
download the field files. Residual histories, checkpoints, plots, source copies,
and manifests are stored with the cases under `runs/`.

The December 1 sharing snapshot was taken while the 129x129 case was running
toward 100000 iterations. Files in a live run are captured at slightly different
times; this is a progress snapshot, not a completed 100000-iteration result.
The plot may show an earlier completed segment until regenerated. Root-level
outputs are older unverified outputs; use the labeled cases under `runs/` for
comparisons. Files under `tmp/` include launcher/restart checks and helper scripts.

## Continue in the same folder

For a stopped, finished case, append to the existing history and field files:

```powershell
python .\tmp\continue_case_in_place.py '.\runs\BATCH\CASE' --expect-iteration 50000 --until 100000
```

Use the actual saved checkpoint iteration and a larger target iteration. This
validates the matching saved solver, checkpoint, and history before starting.
It backs up the manifest, history, and checkpoint with a `.throughITERATION.bak`
suffix in the same case directory. The original normalization is retained and
history records continue in increasing iteration order. Do not run two solvers
in the same case directory. The helper launches a background process; keep the
computer awake. Its manifest and console log report progress and completion.

GitHub does not update as a local solver runs. Commit and push again to share
later progress. Existing files under `runs/` include machine-specific paths and
process IDs as provenance; those IDs do not indicate activity on another machine.
