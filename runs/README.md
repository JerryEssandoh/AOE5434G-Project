# Shared simulation results

Local snapshot prepared 2026-12-09T01:48:13.048370+00:00 (UTC).

| ID | Case | Grid nodes | Outcome | History iteration | Checkpoint | Files |
|---|---|---|---|---:|---:|---|
| 1 | MMS SGS, Re=10 | 33x33 | iteration_limit | 60000 | 60000 | [Case](20261127_183652_MMS_SGS_33_65/20261127_183652_434926_MMS_SGS_Re10.0_N33x33_k0.1_Cx0.01_Cy0.01/) |
| 2 | MMS SGS, Re=10 | 65x65 | iteration_limit | 60000 | 60000 | [Case](20261127_183652_MMS_SGS_33_65/20261127_183652_448506_MMS_SGS_Re10.0_N65x65_k0.1_Cx0.01_Cy0.01/) |
| 3 | MMS SGS, Re=10 | 129x129 | iteration_limit | 200000 | 200000 | [Case](20261127_184014_MMS_SGS_129/20261127_184015_081919_MMS_SGS_Re10.0_N129x129_k0.1_Cx0.01_Cy0.01/) |
| 16 | MMS PJ, Re=10 | 33x33 | iteration_limit | 60000 | 60000 | [Case](20261203_200511_141085_case_matrix/20261205_064025_061628_case16_MMS_PJ_Re10_N33x33_k0.1_CxCy0.01/) |
| 4 | MMS SGS, Re=10 | 65x65 | iteration_limit | 60000 | 60000 | [Case](20261203_200511_141085_case_matrix/20261205_064501_206541_case04_MMS_SGS_Re10_N65x65_k0.1_CxCy0.0078125/) |
| 5 | MMS SGS, Re=10 | 65x65 | iteration_limit | 60000 | 60000 | [Case](20261203_200511_141085_case_matrix/20261205_071818_483405_case05_MMS_SGS_Re10_N65x65_k0.1_CxCy0.03125/) |
| 6 | Cavity SGS, Re=100 | 33x33 | iteration_limit | 60000 | 60000 | [Case](20261203_200511_141085_case_matrix/20261205_075158_118434_case06_Cavity_SGS_Re100_N33x33_k0.1_CxCy0.01/) |
| 7 | Cavity SGS, Re=100 | 65x65 | iteration_limit | 60000 | 60000 | [Case](20261203_200511_141085_case_matrix/20261205_080014_746158_case07_Cavity_SGS_Re100_N65x65_k0.1_CxCy0.01/) |
| 8 | Cavity SGS, Re=100 | 129x129 | stopped_by_user | 124850 | 124500 | [Case](20261203_200511_141085_case_matrix/20261205_083326_607545_case08_Cavity_SGS_Re100_N129x129_k0.1_CxCy0.01/) |
| 9 | Cavity PJ, Re=100 | 65x65 | iteration_limit | 60000 | 60000 | [Case](20261203_200511_141085_case_matrix/20261205_104856_288924_case09_Cavity_PJ_Re100_N65x65_k0.1_CxCy0.01/) |
| 10 | Cavity SGS, Re=100 | 65x65 | iteration_limit | 60000 | 60000 | [Case](20261203_200511_141085_case_matrix/20261205_110743_572070_case10_Cavity_SGS_Re100_N65x65_k0.01_CxCy0.01/) |
| 11 | Cavity SGS, Re=100 | 65x65 | iteration_limit | 60000 | 60000 | [Case](20261203_200511_141085_case_matrix/20261205_114116_083668_case11_Cavity_SGS_Re100_N65x65_k0.5_CxCy0.01/) |
| 12 | Cavity SGS, Re=500 | 129x129 | stopped_by_user | 133500 | 133500 | [Case](20261203_200511_141085_case_matrix/20261205_121441_166624_case12_Cavity_SGS_Re500_N129x129_k0.1_CxCy0.01/) |
| 13 | Cavity SGS, Re=1000 | 129x129 | iteration_limit | 200000 | 200000 | [Case](20261203_200511_141085_case_matrix/20261205_143044_664615_case13_Cavity_SGS_Re1000_N129x129_k0.1_CxCy0.01/) |
| 15 | Cavity PJ, Re=100 | 129x129 | iteration_limit | 200000 | 200000 | [Case](20261203_200511_141085_case_matrix/20261205_164501_908320_case15_Cavity_PJ_Re100_N129x129_k0.1_CxCy0.01/) |
| CFL025 | MMS SGS, Re=10 | 33x33 | iteration_limit | 60000 | 60000 | [Case](20261204_211609_993814_CFL025_MMS_SGS_N33_diagnostic/20261204_211610_173525_MMS_SGS_Re10_N33x33_CFL0.25_matched_pseudotime/) |
| Fine | Cavity SGS, Re=500 | 257x257 | running | 62420 | 62000 | [Case](20261207_204713_471683_Cavity_SGS_N257_Re500_Re1000/20261207_204713_631664_Cavity_SGS_Re500_N257x257_k0.1_CxCy0.01/) |
| Fine | Cavity SGS, Re=1000 | 257x257 | running | 62370 | 62000 | [Case](20261207_204713_471683_Cavity_SGS_N257_Re500_Re1000/20261207_204713_651182_Cavity_SGS_Re1000_N257x257_k0.1_CxCy0.01/) |
| Fine | MMS SGS, Re=10 | 257x257 | running | 62180 | 62000 | [Case](20261207_205246_419511_MMS_SGS_Re10_N257/20261207_205246_498229_MMS_SGS_Re10_N257x257_k0.1_CxCy0.01/) |

Case 14 belongs to the project partner. Case 16 is the additional 33x33 MMS Point Jacobi case. Fine identifies the three new 257x257 local runs; CFL025 is the lower-CFL diagnostic. `iteration_limit` means the cap was reached without satisfying the 1e-8 tolerance. Cases 08 and 12 were stopped locally by user request.

ARC runs are independent copies: see [reported ARC plot progress](../arc/REPORTED_RESULTS.md). The remote ARC histories and PNGs have NOT been downloaded into this snapshot. ARC submission bundles, 512-cell inputs and plotting tools are under [arc](../arc/).

Large field histories are shared through Git LFS. Many use lossless 50 MiB gzip chunks; their metadata records the last complete field zone. After cloning, run `git lfs pull` and `python restore_field_archives.py` to join, verify and restore fields. Existing local field files are never overwritten. Incomplete trailing zones are excluded from new archives.

Active histories/checkpoints were captured at slightly different times without stopping simulations. Their plots may lag the latest history. A later push is needed to share additional progress. Archived sources preserve exact bytes for their saved hashes.

See the [continuity diagnosis](../diagnostics/continuity_33_20261204_213237/report.md), [matrix instructions](../MATRIX.md), and [run instructions](../RUNS.md).

[Current local 257x257 progress plots](../diagnostics/local_fine_progress_20261208_204855/) were generated from these staged history snapshots.
