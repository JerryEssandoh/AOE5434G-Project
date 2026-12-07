"""Plot CFD residual histories. Pass files or directories (default: current directory)."""
import argparse
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot_history(path, tolerance):
    iterations = []
    series = [[], [], []]
    with path.open(encoding="utf-8-sig") as stream:
        for number, line in enumerate(stream, 1):
            fields = line.replace("[", " ").replace("]", " ").split()
            if not fields or not fields[0].isdigit():
                continue
            if len(fields) != 5:
                raise ValueError(f"line {number}: expected iteration, time and three residuals")
            values = [float(field) for field in fields[2:]]
            iterations.append(int(fields[0]))
            for column, value in zip(series, values):
                column.append(value if value > 0 and math.isfinite(value) else math.nan)
    if not iterations:
        raise ValueError("no residual rows found")

    fig, ax = plt.subplots(figsize=(9, 5), constrained_layout=True)
    try:
        for values, label in zip(series, ("Continuity", "x-momentum", "y-momentum")):
            ax.semilogy(iterations, values, label=label)
        ax.axhline(tolerance, color="black", linestyle="--", label=f"Target {tolerance:g}")
        ax.set(xlabel="Iteration", ylabel="Normalized residual",
               title=f"{path.parent.name} / {path.name}")
        ax.grid(True, which="major", alpha=0.3)
        ax.legend()
        output = path.with_name(path.name + "_residuals.png")
        fig.savefig(output, dpi=200)
        print(f"Saved {output} (through iteration {iterations[-1]})")
    finally:
        plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", type=Path, default=[Path.cwd()])
    parser.add_argument("--tol", type=float, default=1e-8)
    args = parser.parse_args()
    if not math.isfinite(args.tol) or args.tol <= 0:
        parser.error("--tol must be finite and positive")
    files = set()
    for item in args.paths:
        if item.is_dir():
            files.update(p.resolve() for p in item.rglob("*.dat") if "history" in p.name.lower())
        elif item.is_file():
            files.add(item.resolve())
        else:
            parser.error(f"path does not exist: {item}")
    if not files:
        parser.exit(1, "No history .dat files found. Pass a file path explicitly.\n")
    failed = False
    for path in sorted(files):
        try:
            plot_history(path, args.tol)
        except (OSError, ValueError) as error:
            print(f"Skipped {path}: {error}")
            failed = True
    raise SystemExit(int(failed))
