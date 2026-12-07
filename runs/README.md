# Shared simulation results

Snapshot prepared 2026-12-07T22:17:59.053970+00:00 (UTC).

| ID | Case | Parameters | Outcome at snapshot | History iteration | Checkpoint | Files |
|---|---|---|---|---:|---:|---|
| 01 | MMS SGS | Re=10, 33x33 | iteration_limit | 60000 | 60000 | [Case](20261127_183652_MMS_SGS_33_65/20261127_183652_434926_MMS_SGS_Re10.0_N33x33_k0.1_Cx0.01_Cy0.01/) |
| 02 | MMS SGS | Re=10, 65x65 | iteration_limit | 60000 | 60000 | [Case](20261127_183652_MMS_SGS_33_65/20261127_183652_448506_MMS_SGS_Re10.0_N65x65_k0.1_Cx0.01_Cy0.01/) |
| 03 | MMS SGS | Re=10, 129x129 | iteration_limit | 200000 | 200000 | [Case](20261127_184014_MMS_SGS_129/20261127_184015_081919_MMS_SGS_Re10.0_N129x129_k0.1_Cx0.01_Cy0.01/) |
| 04 | MMS SGS | Re=10, 65x65 | iteration_limit | 60000 | 60000 | [Case](20261203_200511_141085_case_matrix/20261205_064501_206541_case04_MMS_SGS_Re10_N65x65_k0.1_CxCy0.0078125/) |
| 05 | MMS SGS | Re=10, 65x65 | iteration_limit | 60000 | 60000 | [Case](20261203_200511_141085_case_matrix/20261205_071818_483405_case05_MMS_SGS_Re10_N65x65_k0.1_CxCy0.03125/) |
| 06 | Cavity SGS | Re=100, 33x33 | iteration_limit | 60000 | 60000 | [Case](20261203_200511_141085_case_matrix/20261205_075158_118434_case06_Cavity_SGS_Re100_N33x33_k0.1_CxCy0.01/) |
| 07 | Cavity SGS | Re=100, 65x65 | iteration_limit | 60000 | 60000 | [Case](20261203_200511_141085_case_matrix/20261205_080014_746158_case07_Cavity_SGS_Re100_N65x65_k0.1_CxCy0.01/) |
| 08 | Cavity SGS | Re=100, 129x129 | Running | 87720 | 87500 | [Case](20261203_200511_141085_case_matrix/20261205_083326_607545_case08_Cavity_SGS_Re100_N129x129_k0.1_CxCy0.01/) |
| 09 | Cavity PJ | Re=100, 65x65 | iteration_limit | 60000 | 60000 | [Case](20261203_200511_141085_case_matrix/20261205_104856_288924_case09_Cavity_PJ_Re100_N65x65_k0.1_CxCy0.01/) |
| 10 | Cavity SGS | Re=100, 65x65 | iteration_limit | 60000 | 60000 | [Case](20261203_200511_141085_case_matrix/20261205_110743_572070_case10_Cavity_SGS_Re100_N65x65_k0.01_CxCy0.01/) |
| 11 | Cavity SGS | Re=100, 65x65 | iteration_limit | 60000 | 60000 | [Case](20261203_200511_141085_case_matrix/20261205_114116_083668_case11_Cavity_SGS_Re100_N65x65_k0.5_CxCy0.01/) |
| 12 | Cavity SGS | Re=500, 129x129 | Running | 33010 | 33000 | [Case](20261203_200511_141085_case_matrix/20261205_121441_166624_case12_Cavity_SGS_Re500_N129x129_k0.1_CxCy0.01/) |
| 13 | Cavity SGS | Re=1000, 129x129 | Running | 33000 | 33000 | [Case](20261203_200511_141085_case_matrix/20261205_143044_664615_case13_Cavity_SGS_Re1000_N129x129_k0.1_CxCy0.01/) |
| 14 | Independent solver | Re=100, 64x64 cells | Partner owned | - | - | - |
| 15 | Cavity PJ | Re=100, 129x129 | Running | 35550 | 35500 | [Case](20261203_200511_141085_case_matrix/20261205_164501_908320_case15_Cavity_PJ_Re100_N129x129_k0.1_CxCy0.01/) |
| 16 | MMS PJ | Re=10, 33x33 | iteration_limit | 60000 | 60000 | [Case](20261203_200511_141085_case_matrix/20261205_064025_061628_case16_MMS_PJ_Re10_N33x33_k0.1_CxCy0.01/) |

Case 16 is the additional 33x33 MMS Point Jacobi run. Cases 08, 12, 13 and 15 are continuing locally toward 200000 total iterations in parallel. Case 14 belongs to the project partner. `iteration_limit` means the run reached its cap without satisfying the 1e-8 tolerance.

The separate [CFL=0.25 diagnostic](20261204_211609_993814_CFL025_MMS_SGS_N33_diagnostic/) completed 60000 iterations and includes its raw-RMS comparison. See the [offline continuity diagnosis](../diagnostics/continuity_33_20261204_213237/report.md), [matrix instructions](../MATRIX.md), and [run instructions](../RUNS.md).

Active files were captured at slightly different times while the solvers continued. Their field files can include an incomplete last zone; use complete zones only. Checkpoints may lag the histories, and plots may reflect an earlier completed segment. A later push is needed to share further progress.

Large field histories use Git LFS. After cloning, run `git lfs install` and `git lfs pull`. Archived files preserve exact bytes to retain saved source hashes. Machine-specific paths and process IDs in manifests are provenance, not activity on another machine. Files under diagnostics include immutable copies of the original 30000-iteration baseline.

The full 200000-iteration 129x129 MMS field history is shared as lossless `cavity.dat.gz.partNNN` chunks because large single-file uploads repeatedly failed. It is a lossless, checksum-verified archive. After `git lfs pull`, run `python restore_field_archives.py` from the project root to join, verify, and restore it. Existing local field files are never overwritten. Its checksum and size are recorded in `cavity.dat.archive.json` beside the archive.
