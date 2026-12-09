#!/bin/bash
#SBATCH --job-name=aoe5434-env
#SBATCH --account=mftl_bubblevision
#SBATCH --partition=normal_q
#SBATCH --qos=tc_normal_base
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --time=00:20:00
#SBATCH --output=setup-%j.out
#SBATCH --error=setup-%j.err

set -euo pipefail
cd "${SLURM_SUBMIT_DIR}"
module load "${ARC_PYTHON_MODULE:-Python}"
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
python -m venv --system-site-packages .venv
source .venv/bin/activate
if ! python -c 'import numpy, matplotlib'; then
    python -m pip install --disable-pip-version-check numpy matplotlib
fi
python -c 'import sys,numpy,matplotlib; print(sys.version); print(numpy.__version__,matplotlib.__version__)'
