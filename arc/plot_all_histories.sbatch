#!/bin/bash
#SBATCH --job-name=aoe5434-plots
#SBATCH --account=mftl_bubblevision
#SBATCH --partition=normal_q
#SBATCH --qos=tc_normal_base
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --time=00:30:00
#SBATCH --output=plots-%j.out
#SBATCH --error=plots-%j.err

set -euo pipefail
run_root="${1:-/projects/mftl_bubblevision/tanishaj25/aoe5434}"
tools_dir="${SLURM_SUBMIT_DIR}"
[[ -d "${run_root}" ]] || { printf 'Run directory not found: %s\n' "${run_root}" >&2; exit 1; }
[[ -f "${tools_dir}/plot_histories.py" ]] || {
    printf 'Submit from the extracted arc_plot_tools directory containing plot_histories.py.\n' >&2
    exit 1
}
module load "${ARC_PYTHON_MODULE:-Python}"
if [[ -n "${ARC_VENV:-}" ]]; then
    [[ -f "${ARC_VENV}/bin/activate" ]] || { printf 'Invalid ARC_VENV\n' >&2; exit 1; }
    source "${ARC_VENV}/bin/activate"
else
    # Reuse an environment made by the simulation setup job, if present.
    environment=$(find "${run_root}" -type d -name .venv -prune -print -quit)
    if [[ -n "${environment}" && -f "${environment}/bin/activate" ]]; then
        source "${environment}/bin/activate"
    fi
fi
export MPLBACKEND=Agg
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
python -c 'import matplotlib; print("Matplotlib:", matplotlib.__version__)'
printf 'Recursively plotting histories under: %s\n' "${run_root}"
printf 'Output: history.dat_residuals.png beside each history.dat; existing plots are refreshed.\n'
# The plotter reads histories and writes PNGs only. It never loads solver.py,
# changes checkpoints, starts simulations, or changes a history file.
srun --ntasks=1 python -u "${tools_dir}/plot_histories.py" "${run_root}" --tol 1e-8
