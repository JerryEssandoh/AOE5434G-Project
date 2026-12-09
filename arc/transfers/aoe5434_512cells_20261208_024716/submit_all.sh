#!/bin/bash
# Submit only; all Python/environment work takes place inside compute jobs.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
export ARC_PYTHON_MODULE="${ARC_PYTHON_MODULE:-Python}"
export ARC_VENV="${PWD}/.venv"
case_count=$(cat cases.count)
[[ "${case_count}" =~ ^[1-9][0-9]*$ ]] || { printf 'Invalid cases.count\n' >&2; exit 1; }
last_index=$((case_count - 1))
setup_job=$(sbatch --parsable --export=ALL setup_environment.sbatch)
setup_id="${setup_job%%;*}"
array_job=$(sbatch --parsable --export=ALL --dependency="afterok:${setup_id}" --array="0-${last_index}" submit.sbatch)
array_id="${array_job%%;*}"
printf 'Setup job: %s\nSimulation array: %s\n' "${setup_id}" "${array_id}" | tee ARC_JOB_IDS.txt
printf 'Check status: squeue -u tanishaj25\n'
