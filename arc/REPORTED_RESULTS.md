# ARC results reported by the user

The user supplied successful `plot_histories.py` output from ARC. It reported
the following iteration limits in the plotted histories under
`/projects/mftl_bubblevision/tanishaj25/aoe5434/aoe5434_arc_20261207_214520/cases/`:

| ARC case | Grid nodes | Plot through iteration |
|---|---|---:|
| Cavity PJ Re100 | 129x129 | 200000 |
| Cavity SGS Re1000 | 129x129 | 156300 |
| Cavity SGS Re500 | 129x129 | 156390 |
| Cavity SGS Re1000 | 257x257 | 21060 |
| Cavity SGS Re500 | 257x257 | 21010 |
| MMS SGS Re10 | 257x257 | 20960 |

These are user-reported ARC observations, not a live scheduler query. The
underlying ARC histories, field files and PNGs have not been transferred back
to this local workspace. GitHub's run folders contain laptop results and the
portable checkpoint bundles, not a synchronized copy of ARC output.

In particular, stopping local case 12 (Re500, 129x129 SGS) does not stop its
independent ARC copy. Plot creation and a history reaching an iteration do not
alone establish convergence or a currently active job. The 512-cell submission
bundle is also present, but no job IDs or execution results for it were supplied.
