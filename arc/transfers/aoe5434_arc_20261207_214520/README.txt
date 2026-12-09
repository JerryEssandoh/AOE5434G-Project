Virginia Tech ARC transfer bundle. No jobs have been submitted.
Use a compute-node Python environment with numpy and matplotlib.
Account mftl_bubblevision was confirmed active on TinkerCliffs.
From this extracted directory: bash submit_all.sh
This queues a compute-node environment setup job, then six dependent simulation jobs.
Optional exported setting: ARC_PYTHON_MODULE (defaults to Python).
Six independent serial jobs; one CPU each, no GPU.
Do not run arc_runner.py on a login node.
Do not resubmit an interrupted case without first reconciling history with its checkpoint.
Local simulations are still running. Stop them only after remote jobs are verified.
The copied histories stop at their captured checkpoint to avoid duplicate iterations.
