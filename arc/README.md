# Virginia Tech ARC handoff

The user has supplied ARC plotting output showing progress in the six-case
transfer bundle. Live ARC job IDs and the queue have not been inspected from
this workspace. See `reported_plot_progress_20261208.csv` for the reported
iterations; the corresponding remote histories and PNGs have not been downloaded
into this repository. Local and ARC runs are independent copies.

The separate 512-cell bundle is prepared, but its submission remains unconfirmed.

The current checkpoint bundle is
`transfers/aoe5434_arc_20261207_214520.zip`. It contains six independent cases:
three 129x129 cavity cases continuing toward 200000, and three 257x257 cases
targeting 300000. Only code, matching checkpoints, and histories through those
checkpoints are copied. Earlier full field histories stay in their local archives.
All new outputs are written into the extracted ARC case folders.

The refreshed bundle captures iteration 2000 for all three 257x257 cases,
83000 for the Re500/Re1000 129x129 SGS cases, and 125500 for 129x129 Point
Jacobi. All six resume with their original saved first-step normalization.
The active allocation `mftl_bubblevision` was confirmed by the user's quota output.

1. Log in at https://ood.arc.vt.edu using VT credentials and Duo, on the VT
   network or VPN as required. Username: `tanishaj25`.
2. Open a TinkerCliffs shell and run `quota` to find the valid Slurm allocation.
   Also inspect `sinfo -s` and `module spider Python` to confirm the queue and
   available Python environment. Do not run a solver on the login node.
3. Upload and extract the ZIP into suitable ARC project/scratch storage.
4. From the extracted bundle directory, submit:

```bash
bash submit_all.sh
```

The wrapper submits a 20-minute compute-node environment setup job using the
default Python module, then the six simulation tasks with an `afterok` dependency.
If setup fails, simulations cannot start; inspect `setup-JOBID.err` and
`setup-JOBID.out`. Set `ARC_PYTHON_MODULE` before submission if the site module
listing requires a specific version. Job IDs are saved in `ARC_JOB_IDS.txt`.

Each array task requests one CPU and 2 GB RAM, without a GPU. The current solver
is serial. TinkerCliffs `normal_q`/`tc_normal_base` has a documented seven-day
maximum; the template requests 6 days 23 hours. Confirm the current policy and
your allocation before submitting. The runtime may still be substantial; the
job is independent of your laptop once accepted by Slurm.

Do not stop the laptop runs until submitted ARC job IDs and output have been
verified. Keep the original checkpoints and histories. If an ARC job hits its
walltime, reconcile its history with its saved checkpoint before resubmitting;
the runner deliberately refuses a mismatched history/checkpoint restart.

Official references:

- https://docs.arc.vt.edu/resources/compute/00tinkercliffs.html
- https://docs.arc.vt.edu/software/python.html
- https://docs.arc.vt.edu/usage/00faq.html
- https://www.docs.arc.vt.edu/resources/ood.html
