Virginia Tech ARC transfer bundle. No jobs have been submitted.
Use a compute-node Python environment with numpy and matplotlib.
From this extracted directory, after verifying your account/partition:
sbatch --account=YOUR_ALLOCATION --array=0-5 submit.sbatch
Optional exported settings: ARC_PYTHON_MODULE and ARC_VENV.
Six independent serial jobs; one CPU each, no GPU.
Do not run arc_runner.py on a login node.
Do not resubmit an interrupted case without first reconciling history with its checkpoint.
Local simulations are still running. Stop them only after remote jobs are verified.
The copied histories stop at their captured checkpoint to avoid duplicate iterations.
