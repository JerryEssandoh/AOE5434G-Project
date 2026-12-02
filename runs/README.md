# Shared MMS/SGS results

Snapshot prepared 2026-12-02T01:29:12.557778+00:00 (UTC).

| Grid | Last recorded iteration | Status at snapshot | Checkpoint iteration | Files |
|---|---:|---|---:|---|
| 33?33 | 30000 | finished | 30000 | [History](20261127_183652_MMS_SGS_33_65/20261127_183652_434926_MMS_SGS_Re10.0_N33x33_k0.1_Cx0.01_Cy0.01/history.dat) ? [Case](20261127_183652_MMS_SGS_33_65/20261127_183652_434926_MMS_SGS_Re10.0_N33x33_k0.1_Cx0.01_Cy0.01/) |
| 65?65 | 50000 | finished | 50000 | [History](20261127_183652_MMS_SGS_33_65/20261127_183652_448506_MMS_SGS_Re10.0_N65x65_k0.1_Cx0.01_Cy0.01/history.dat) ? [Case](20261127_183652_MMS_SGS_33_65/20261127_183652_448506_MMS_SGS_Re10.0_N65x65_k0.1_Cx0.01_Cy0.01/) |
| 129?129 | 68960 | running | 68500 | [History](20261127_184014_MMS_SGS_129/20261127_184015_081919_MMS_SGS_Re10.0_N129x129_k0.1_Cx0.01_Cy0.01/history.dat) ? [Case](20261127_184014_MMS_SGS_129/20261127_184015_081919_MMS_SGS_Re10.0_N129x129_k0.1_Cx0.01_Cy0.01/) |

All cases use Re=10, CFL=0.5, ?=0.1, Cx=Cy=0.01 and normalized residual tolerance 1e-8. The 129?129 case is continuing locally toward 100000 iterations. This GitHub snapshot will remain at the recorded progress until another push. None of these snapshots meets the tolerance.

Histories include previous continuation segments. Checkpoints can lag live history by up to 500 iterations. Plots are refreshed when a segment finishes and may lag the included history; regenerate with `python plot_histories.py runs`.

Large field histories use Git LFS; run `git lfs install` and `git lfs pull` after cloning. See [run instructions](../RUNS.md).
