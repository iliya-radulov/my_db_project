# Attribution and licence of the La–Fe–Si reconstruction TDBs

The five TDB files listed below are **reconstructions** of the La–Fe–Si database of Feng et al. (2023), built by the author of this repository on binary datasets of the open-access SGTE collection of binary datasets, with ternary parameters typed from the paper. They are **not** Feng's database: no database file from the authors was available when this was written (they were contacted on 23 November 2026 and replied only with an automatic acknowledgement). Where the repository does not document a statement, this file says "per the author, not documented in this checkout" and does not guess.

## Covered files
All paths are under `stage_four/calphad_lafesi/refit_tau12/`. The SHA-256 values were computed from the files in the repository and each equals the value recorded in `stage_four/HASHES.txt` (the line number is given) and in the frozen-file guard records `stage_five/contract_v2/runs/PRE_4c7ef77_frozen_files.sha256` (lines 291–293, 306 and 318; later `PRE_*` records repeat them).

| file | SHA-256 | `stage_four/HASHES.txt` line |
|---|---|---|
| `results_addD/paperbuild_FeLa-23Su_LaSi-10Zho_FeSi-12Ohn.tdb` | `f5ba75a5d1aea2314e830144212e529048e1e132d0d9973149958457331a0f8b` | 68 |
| `results_addD/M0_feng_baseline_eq.tdb` | `1e2ec8c99756395b2b8105a755e58cc29a34824d1d340522939647669c0522a9` | 63 |
| `results_addB/M1_prior_baseline.tdb` | `3cb54e58fcba13c2721701fd59c6c4645fb2d33d76bfac3671040f21e23d9f04` | 45 |
| `results_addB/M2_control_optimized.tdb` | `a164b2f03130e92bd15177ef7318ba38aaaf1def7d81eb0e268183e976899ea7` | 46 |
| `results_addB/M3_full_optimized.tdb` | `fa5052a567a713264fd80b3697d071fbc1046406a1522b1703b7c95ac103ac20` | 47 |

The paper-build hash is also written in the model card and report of `demo/calphad-3d-explorer/examples/validation/LaFeSi_paperbuild/`.

## Source and licence of the inputs
- **Collection:** B. Hallstedt, *SGTE collection of binary datasets*, Calphad 89 (2025) 102833, [doi:10.1016/j.calphad.2025.102833](https://doi.org/10.1016/j.calphad.2025.102833). According to the collection paper the collection is open access under the **Creative Commons Attribution 4.0 International licence (CC BY 4.0)**, <https://creativecommons.org/licenses/by/4.0/>. The local copy of the collection carries no licence file. (The licence is author-supplied; it was not re-checked against the publisher's page for this file.)
- The binary files were read from a local copy of the collection that is not part of this repository (`SGTE_BINARY_DIR`, see `stage_four/calphad_lafesi/README.md`). The author confirmed on 4 Dec 2026 that the four file names below exist in that copy.

## Input files from the collection
| file | system | original reference (copied from the file header) | SHA-256 of the file used |
|---|---|---|---|
| `FeLa-23Su.tdb` | Fe–La | D. Su, K.C. Yang, M.H. Rong, P.P. Liu, Q.R. Yao, J. Wang, Q. Chen, G.H. Rao, H.Y. Zhou, Calphad, 80, 102506 (2023). Dataset created 2023.05.28 by Bengt Hallstedt. | `825f2df5101d7cd0ffc67189cdf39deafb558ee98683104161a1685df56125e3` |
| `LaSi-10Zho.tdb` | La–Si | S. Zhou, L. Liu, X. Yuan, F. Zheng, Z. Jin, J. Alloys Compd., 490, 253-59 (2010). Dataset created 2018.11.02 by Bengt Hallstedt; 2019.10.28: modified for use with GES6. | `40aef7ee33d576b98abd9f21db5f7c63c3b992b1f0e9048e96fab072d8c769df` |
| `FeSi-12Ohn.tdb` | Fe–Si | I. Ohnuma, S. Abe, S. Shimenouchi, T. Omori, R. Kainuma, K. Ishida, ISIJ Int., 52, 540-48 (2012). Dataset created 2017.02.11 by Bengt Hallstedt; 2021.01.02: modified for use with GES6. Includes 2SL and 4SL bcc. | `e67d734746ab4b1cf86877a37e46153c8bfb38f8d3b7e0e08dd59538463fead3` |
| `FeSi-17Cui.tdb` | Fe–Si | S. Cui, I.-H. Jung, Calphad, 56, 108-25(2017). Dataset created 2017.02.12 by Bengt Hallstedt; 2021.01.02: modified for use with GES6. | `93d3ce80d5ece2c2aaba3e0410cf53d17fb26458c97d884abc9a681326a5eb78` |

The first three rows are copied from `demo/calphad-3d-explorer/demo_data/ATTRIBUTION.md`. The `FeSi-17Cui` row (reference as the file header prints it, dates, hash) is **author-supplied** (taken from the file header and the author's machine); the file is not in this repository and its header and hash are not checked here.

## Which input belongs to which file
- **`paperbuild_FeLa-23Su_LaSi-10Zho_FeSi-12Ohn.tdb`** uses `FeLa-23Su`, `LaSi-10Zho` and `FeSi-12Ohn` (the file name says so). `refit_tau12/RESULTS.md`, Addendum D.1: "**This build ("paper build") is the reproducible equivalent of the paper's descriptor**".
- **`M0_feng_baseline_eq.tdb` to `M3_full_optimized.tdb`** use `FeLa-23Su`, `LaSi-10Zho` and `FeSi-17Cui` plus the τ1/τ2 parameters. `refit_tau12/FROZEN_SPEC.md:9`: "Baseline = merged TDB (FeLa-23Su + LaSi-10Zho + FeSi-17Cui + Feng 2023 τ1/τ2)," and `RESULTS.md` (Addendum D.1): "the Cui-based merged build (FeLa-23Su + LaSi-10Zho + FeSi-17Cui, "M0")".
- **Ordered bcc phases of `FeSi-17Cui`.** `build_merged_tdb_fixed.py:32`: `SKIP_PHASES = {'A2_BCC', 'B2_BCC', 'BCC_4SL'}      # Cui ordering: added separately, as Feng did`; the docstring (lines 12–15): "Fe-Si is merged DISORDERED (BCC_A2 + line compounds): Feng themselves treated Fe-Si as A2 for the ternary and added B2/D03 separately (paper p.9), so Cui's 4SL ordering phases are left out of the ternary merge." The phase set quoted from the checkout is the one the builder skips; this file does not restate it.
- **Which script merged the binaries.** The checkout names `stage_four/calphad_lafesi/build_merged_tdb_fixed.py` (function `merge_binaries`, "Object-level merge: union elements/symbols/phases/parameters."). A build that stopped at an earlier stage is superseded (`README.md`, "Superseded results and missing files"). That the tracked `.tdb` files were written by this builder, and by which command, is: per the author, not documented in this checkout.

## Ternary part (not from the collection)
The τ1 and τ2 parameters of the La–Fe–Si ternary were typed by the author from Table 5 of Feng et al., Calphad 83 (2023) 102643 (sign errors corrected; τ3 to τ6 not reconstructed). No database file from the authors was available when this was written (they were contacted on 23 November 2026 and replied only with an automatic acknowledgement). Wording of the checkout:
- `tdb_build/build_tdb.py:4–8`: "Reconstruction (no author TDB). Unaries: SGTE / Dinsdale 1991, extracted verbatim from pycalphad-bundled databases and numerically verified to agree across sources (see FROZEN_SPEC.md §1). Ternary + binary-excess + compound parameters: typed from Feng Table 5 (data_feng2023/table5_parameters.md), each block carrying a provenance comment."
- `tdb_build/build_tdb.py` HEADER: "La-Fe-Si -- reconstruction of Feng et al., Calphad 83 (2023) 102643 / Ternary + binary-excess parameters typed from the paper's Table 5." and "Deferred: tau3-tau6, Fe-Si B2/D03 ordering."
- `data_feng2023/table5_parameters.md:5`: "Transcribed from Feng et al., Calphad 83 (2023) 102643, Table 5 (© Elsevier)."
- `refit_tau12/RESULTS.md:157` ("τ1/τ2 and ternary parameters as transcribed from Table 5 (sign-corrected)") and `RESULTS.md:161` ("τ3–τ6 not reconstructable").
- `README.md` ("Superseded results and missing files"): `tdb_build/build_tdb.py` itself needs a file that no longer exists, so the self-contained Table-5 database is not in the repository.

## What was changed (CC BY 4.0 requires that changes are indicated)
1. **Merged binaries.** The three binary datasets of each build were merged into one database (object-level merge, above). Merging with the repository's `tdb_merge.py` is not what the checkout shows for this folder: per the author, not documented in this checkout.
2. **M0 to M3 only:** the ordered bcc phases of `FeSi-17Cui` are not carried into the merge (`SKIP_PHASES`, above).
3. **Ternary τ1/τ2 parameters** added from Feng et al. Table 5 (above); no ternary parameter comes from the collection.
4. **Model steps**, quoted verbatim:
   - `refit_tau12/FROZEN_SPEC.md:115`: "**Model:** M0 = the Feng-reconstructed baseline that the WP4b descriptor uses (`results_addD/M0_feng_baseline_eq.tdb`), nothing fitted."
   - `refit_tau12/PreReg_Refit_FROZEN_20261119.md:23`: "**M1 prior:** M0 + three stoichiometric compounds at the frozen −30 kJ/mol-atom prior, all parameters frozen (lr 1e-9)."
   - `refit_tau12/PreReg_Refit_FROZEN_20261119.md:24`: "**M2 control:** M1 with the 6 new-phase parameters (w, v per phase) fitted, τ1/τ2 frozen. Regulariser 100, lr 0.1, 1000 epochs, seed 42, latent_mu_lr 100."
   - `refit_tau12/PreReg_Refit_FROZEN_20261119.md:25`: "**M3 full:** M2 plus the 6 τ1/τ2 constants free (12 parameters), same settings."
5. **Tool that wrote the M1, M2 and M3 `.tdb` files:** per the author, not documented in this checkout.
6. **Paper-build file:** Whether the ordered bcc phases of `FeSi-12Ohn` are carried into the paper-build file, and whether its vacancy site ratio was changed: per the author, not documented in this checkout.

The `WP4b_PreRegistration_FROZEN_20261116.md` note exists only in `release_lafesi_v1_1/`; its line 23 says "Not used: τ3–τ6 (not reconstructable), B2/D03 (intentionally dropped; …".

## Licence statement (author-supplied; not legal advice)
The database portions derived from the collection stay under CC BY 4.0 with the attribution above. The repository's MIT licence (root `LICENSE`) covers the author's own code and text. No licence file exists in this folder.

## How to cite
Cite the collection (Hallstedt 2025, above), the original assessments in the table of input files that were used for the file you use, and Feng et al., Calphad 83 (2023) 102643 for the τ1/τ2 parameters.
