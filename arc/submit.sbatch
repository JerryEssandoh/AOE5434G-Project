#!/bin/bash
#SBATCH --job-name=aoe5434-cfd
#SBATCH --account=mftl_bubblevision
#SBATCH --partition=normal_q
#SBATCH --qos=tc_normal_base
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --time=6-23:00:00
#SBATCH --output=slurm-%A_%a.out
#SBATCH --error=slurm-%A_%a.err

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
if [[ -n "${ARC_PYTHON_MODULE:-}" ]]; then
    module load "${ARC_PYTHON_MODULE}"
fi
if [[ -n "${ARC_VENV:-}" ]]; then
    source "${ARC_VENV}/bin/activate"
fi
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export MPLBACKEND=Agg
python -c 'import numpy, matplotlib; print(numpy.__version__, matplotlib.__version__)'
srun --ntasks=1 python -u arc_runner.py "${SLURM_ARRAY_TASK_ID}"
