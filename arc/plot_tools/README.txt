Submit from this directory:
sbatch plot_all_histories.sbatch /projects/mftl_bubblevision/tanishaj25/aoe5434

Recursively finds existing history .dat files and refreshes residual PNGs alongside them.
Histories, restart files and solver source are not modified. No simulations are started or stopped.
Runs still in progress are plotted through the latest readable history. If a file is empty or has a partial record, it is logged as skipped; other files are still plotted. Submit again later for updated plots.

Uses the existing Python module and automatically finds the first .venv below the run root.
If needed, export ARC_VENV=/absolute/path/to/your/bundle/.venv and ARC_PYTHON_MODULE=your-module before sbatch.
Logs: plots-JOBID.out and plots-JOBID.err in the submission directory.
