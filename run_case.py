"""Run a solver copy in its own directory, or preserve existing root outputs."""
import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
DEFAULT_SOLVER = ROOT / "Solution Files" / "cavity.template-to-students.py"
OUTPUTS = ("history.dat", "cavity.dat", "restart.out", "history.dat_residuals.png")
SETTINGS = (
    "imax", "jmax", "nmax", "iterout", "imms", "isgs", "irstr", "cfl",
    "Cx", "Cy", "toler", "rkappa", "Re", "pinf", "uinf", "rho",
    "xmin", "xmax", "ymin", "ymax", "Cx2", "Cy2",
)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def read_settings(source):
    """Read literal inputs without importing (and inadvertently running) the solver."""
    values = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.FunctionDef):
            break
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in SETTINGS:
                    values[target.id] = ast.literal_eval(node.value)
    return values


def git_output(*args):
    try:
        result = subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True,
            encoding="utf-8", errors="replace", check=False,
        )
        return result.stdout if result.returncode == 0 else None
    except OSError:
        return None


def write_manifest(folder, manifest):
    (folder / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", help="Optional case label")
    parser.add_argument("--save-existing", action="store_true",
                        help="Copy current project-root outputs; do not run the solver")
    parser.add_argument("--solver", type=Path, default=DEFAULT_SOLVER)
    parser.add_argument("--output-root", type=Path, default=ROOT / "runs")
    parser.add_argument("--restart", type=Path, help="Checkpoint to copy into a new continuation folder")
    parser.add_argument("--until", type=int, help="Last iteration to execute (inclusive)")
    parser.add_argument("--expect-iteration", type=int, help="Reject a checkpoint at any other iteration")
    args = parser.parse_args()
    solver = args.solver.resolve()
    source_bytes = solver.read_bytes()
    settings = read_settings(source_bytes.decode("utf-8-sig"))
    original_hash = hashlib.sha256(source_bytes).hexdigest()
    restart_bytes = None
    restart_info = None
    if args.save_existing and (args.restart or args.until is not None or args.expect_iteration is not None):
        parser.error("--save-existing cannot be combined with continuation options")
    if args.expect_iteration is not None and not args.restart:
        parser.error("--expect-iteration requires --restart")
    if args.until is not None and args.until < 1:
        parser.error("--until must be positive")
    overrides = {}
    if args.restart:
        checkpoint = args.restart.resolve()
        restart_bytes = checkpoint.read_bytes()
        try:
            lines = re.sub(r"[\[\]()]", "", restart_bytes.decode()).splitlines()
            header = [float(v) for v in lines[0].split()]
            refs = [float(v) for v in lines[1].split()]
            rows = [[float(v) for v in line.split()] for line in lines[2:] if line.strip()]
            if len(header) != 2 or not header[0].is_integer() or header[0] < 0:
                raise ValueError("invalid iteration/time header")
            iteration = int(header[0])
            if len(refs) != 3 or any(v < 0 for v in refs):
                raise ValueError("invalid normalization references")
            if len(rows) != settings['imax'] * settings['jmax'] or any(len(row) != 5 for row in rows):
                raise ValueError("checkpoint row count does not match configured mesh")
            if not all(math.isfinite(v) for row in [header, refs, *rows] for v in row):
                raise ValueError("non-finite checkpoint values")
        except (ValueError, IndexError) as error:
            parser.error(f"Invalid checkpoint: {error}")
        if args.expect_iteration is not None and iteration != args.expect_iteration:
            parser.error(f"Expected checkpoint {args.expect_iteration}, found {iteration}; nothing started")
        if args.until is None or args.until <= iteration:
            parser.error("--restart requires --until greater than the saved iteration")
        overrides['irstr'] = 1
        restart_info = {
            "path": str(checkpoint), "iteration": iteration,
            "sha256": hashlib.sha256(restart_bytes).hexdigest(),
            "normalization_references": refs,
            "note": "Mesh row count checked; checkpoint does not encode Reynolds number or method. Use matching source settings.",
        }
    if args.until is not None:
        overrides['nmax'] = args.until + 1
    if overrides:
        source = source_bytes.decode('utf-8-sig')
        for key, value in overrides.items():
            source, count = re.subn(rf'(?m)^{key}\s*=\s*[^#\r\n]+', f'{key} = {value} ', source)
            if count != 1:
                parser.error(f"Expected one input assignment for {key}")
        source_bytes = source.encode('utf-8')
        settings = read_settings(source)
    if not args.save_existing and settings.get("irstr") != 0 and not args.restart:
        parser.error("Use --restart CHECKPOINT --until LAST_ITERATION for continuation")
    mode = "MMS" if settings.get("imms") == 1 else "CAV"
    method = "SGS" if settings.get("isgs") == 1 else "PJ"
    label = args.name or (
        f"{mode}_{method}_Re{settings.get('Re')}_"
        f"N{settings.get('imax')}x{settings.get('jmax')}_"
        f"k{settings.get('rkappa')}_Cx{settings.get('Cx')}_Cy{settings.get('Cy')}"
    )
    if not label or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-" for c in label):
        parser.error("Case names may contain only letters, numbers, dots, underscores and hyphens.")
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    folder = args.output_root.resolve() / f"{stamp}_{label}"
    folder.mkdir(parents=True, exist_ok=False)
    copied_solver = folder / solver.name
    copied_solver.write_bytes(source_bytes)
    plotter = ROOT / "plot_histories.py"
    if plotter.is_file():
        shutil.copy2(plotter, folder / plotter.name)
    diff = git_output("diff", "--no-ext-diff", "HEAD", "--", str(solver))
    if diff is not None:
        (folder / "solver.diff").write_text(diff, encoding="utf-8")
    manifest = {
        "created_utc": utc_now(), "label": label,
        "status": "snapshot" if args.save_existing else "prepared",
        "source_path": str(solver),
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "original_source_sha256": original_hash, "input_overrides": overrides,
        "restart": restart_info,
        "source_settings": settings,
        "git_commit": (git_output("rev-parse", "HEAD") or "").strip() or None,
        "python_executable": sys.executable, "python_version": sys.version,
    }
    write_manifest(folder, manifest)
    print(f"Case folder: {folder}", flush=True)
    if restart_bytes is not None:
        (folder / "restart.input.out").write_bytes(restart_bytes)
        (folder / "restart.out").write_bytes(restart_bytes)
    if args.save_existing:
        manifest["provenance_note"] = (
            "Existing files may be from different runs. Copied source settings do not "
            "establish their configuration or method. Active files are copied sequentially "
            "and may be incomplete or represent different iterations."
        )
        manifest["files"] = {}
        for name in OUTPUTS:
            origin = ROOT / name
            if origin.is_file():
                before = origin.stat()
                shutil.copy2(origin, folder / name)
                after = origin.stat()
                manifest["files"][name] = {
                    "original_size": before.st_size,
                    "original_mtime_ns": before.st_mtime_ns,
                    "changed_during_copy": (before.st_size, before.st_mtime_ns)
                    != (after.st_size, after.st_mtime_ns),
                }
        write_manifest(folder, manifest)
        print("Saved existing outputs as an unverified snapshot; no solver started.")
        return 0

    command = [sys.executable, "-u", copied_solver.name]
    manifest.update(status="running", started_utc=utc_now(), command=command)
    write_manifest(folder, manifest)
    returncode = 1
    outcome = "unknown"
    try:
        with (folder / "console.log").open("w", encoding="utf-8") as log:
            with subprocess.Popen(
                command, cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            ) as process:
                try:
                    for line in process.stdout:
                        log.write(line)
                        log.flush()
                        print(line, end="", flush=True)
                        if "Solution failed to converge" in line:
                            outcome = "iteration_limit"
                        elif "Solution converged in" in line:
                            outcome = "converged"
                    returncode = process.wait()
                except BaseException:
                    process.terminate()
                    process.wait()
                    raise
        manifest["status"] = "finished" if returncode == 0 else "failed"
    except KeyboardInterrupt:
        manifest["status"] = "interrupted"
        returncode = 130
    except Exception as error:
        manifest.update(status="failed", error=str(error))
        print(f"Run failed: {error}", file=sys.stderr)
    finally:
        manifest.update(ended_utc=utc_now(), exit_code=returncode, convergence=outcome)
        write_manifest(folder, manifest)

    saved_plotter = folder / "plot_histories.py"
    if (folder / "history.dat").is_file() and saved_plotter.is_file():
        with (folder / "plot.log").open("w", encoding="utf-8") as log:
            plotted = subprocess.run(
                [sys.executable, str(saved_plotter), str(folder / "history.dat"),
                 "--tol", str(settings["toler"])], stdout=log, stderr=subprocess.STDOUT,
            )
        manifest["plot_exit_code"] = plotted.returncode
        write_manifest(folder, manifest)
    print(f"Saved case: {folder}\nStatus: {manifest['status']}; convergence: {outcome}")
    return returncode


if __name__ == "__main__":
    raise SystemExit(main())
