"""Wait for a case segment to finish, then continue in its existing directory."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('case', type=Path)
parser.add_argument('--after', type=int, required=True)
parser.add_argument('--until', type=int, required=True)
args = parser.parse_args()
case = args.case.resolve()
assert args.until > args.after
queue_path = case / f'continuation-queue-to-{args.until}.json'

def record(status, **extra):
    queue_path.write_text(json.dumps({
        'status': status, 'after_iteration': args.after, 'target_iteration': args.until,
        'updated_utc': datetime.now(timezone.utc).isoformat(), **extra,
    }, indent=2) + '\n', encoding='utf-8')

try:
    import os
    record('waiting', watcher_pid=os.getpid())
    while True:
        try:
            manifest = json.loads((case / 'manifest.json').read_text())
        except json.JSONDecodeError:
            time.sleep(1)
            continue
        if manifest['status'] == 'finished':
            with (case / 'restart.out').open() as checkpoint:
                saved = int(checkpoint.readline().split()[0])
            if saved != args.after:
                record('not_started', saved_iteration=saved,
                       reason='Completed segment did not reach the requested checkpoint')
                break
            command = [sys.executable, str(Path(__file__).with_name('continue_case_in_place.py')),
                       str(case), '--expect-iteration', str(args.after), '--until', str(args.until)]
            record('launching', command=command)
            subprocess.run(command, check=True)
            record('launched', command=command)
            break
        if manifest['status'] in ('failed', 'interrupted'):
            record('not_started', reason='Previous segment failed or was interrupted')
            break
        time.sleep(5)
except Exception as error:
    record('failed', error=str(error))
    raise
