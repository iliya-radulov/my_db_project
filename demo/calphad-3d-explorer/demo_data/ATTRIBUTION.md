# Attribution and licence of the demo data

The files in this folder are **demonstration data** for the CALPHAD 3D explorer. They are built only from three binary datasets of the open-access SGTE collection of binary datasets. They are **not** the La–Fe–Si study databases of this repository: they contain **no ternary parameters** and none of the TAU1/TAU2 terms of the La–Fe–Si literature, so the La–Fe–Si ternary compounds (TAU1, TAU2) are absent from them.

## Source and licence
- **Collection:** B. Hallstedt, *SGTE collection of binary datasets*, Calphad 89 (2025) 102833, [doi:10.1016/j.calphad.2025.102833](https://doi.org/10.1016/j.calphad.2025.102833). The collection is open access under the **Creative Commons Attribution 4.0 International licence (CC BY 4.0)**, <https://creativecommons.org/licenses/by/4.0/>. (The licence is taken from the project's brief for this folder; it was not re-checked against the publisher's page when the files were made.)
- The three datasets were read from the owner's local copy of the collection (folder `AlloyDB/Data/tdb/sgte_binary/`, not part of this repository); their SHA-256 match the `digests.txt` of that folder.

## The three input files
| file | system | original reference (copied from the file header) | SHA-256 of the file used |
|---|---|---|---|
| `FeLa-23Su.tdb` | Fe–La | D. Su, K.C. Yang, M.H. Rong, P.P. Liu, Q.R. Yao, J. Wang, Q. Chen, G.H. Rao, H.Y. Zhou, Calphad, 80, 102506 (2023). Dataset created 2023.05.28 by Bengt Hallstedt. | `825f2df5101d7cd0ffc67189cdf39deafb558ee98683104161a1685df56125e3` |
| `LaSi-10Zho.tdb` | La–Si | S. Zhou, L. Liu, X. Yuan, F. Zheng, Z. Jin, J. Alloys Compd., 490, 253-59 (2010). Dataset created 2018.11.02 by Bengt Hallstedt; 2019.10.28: modified for use with GES6. | `40aef7ee33d576b98abd9f21db5f7c63c3b992b1f0e9048e96fab072d8c769df` |
| `FeSi-12Ohn.tdb` | Fe–Si | I. Ohnuma, S. Abe, S. Shimenouchi, T. Omori, R. Kainuma, K. Ishida, ISIJ Int., 52, 540-48 (2012). Dataset created 2017.02.11 by Bengt Hallstedt; 2021.01.02: modified for use with GES6. Includes 2SL and 4SL bcc. | `e67d734746ab4b1cf86877a37e46153c8bfb38f8d3b7e0e08dd59538463fead3` |

## What was changed (CC BY 4.0 requires that changes are indicated)
1. **Merged into one file**, `FeLaSi_binaries_merged.tdb`, with the repository's `tdb_merge.py` (Track A, unchanged, SHA-256 `1ef3f1eeaa320be7800eb541ff72bc469ca3906944ceaa7ffe404f1f003418cb`). Priority order: FeLa-23Su, LaSi-10Zho, FeSi-12Ohn. The original comment headers were replaced by one header that names the sources and the licence.
2. **One number of one input was changed**, because pycalphad 0.11.2 refuses to run the unmodified `FeSi-12Ohn.tdb` at all (`Order (BCC_4SL) and disordered (A2_BCC) model must have the same interstitial to sublattice ratios. 1.0 != 3.0`): in line 52, the vacancy site ratio of `PHASE BCC_4SL` was changed from `1` to `3` (`PHASE BCC_4SL %BZ 5 0.25 0.25 0.25 0.25 1 !` → `… 3 !`). The script checks that this is the only line that differs. SHA-256 of the changed text: `77b7926cc43f4926f6426d558765a52ad2026450f15675e0a5063b6e71192d68`.
3. **One phase definition of one input is not carried into the merge:** `DHCP` has the site ratios (1, 0.5) in `FeLa-23Su.tdb` and (1) in `LaSi-10Zho.tdb`; `tdb_merge.py` keeps the first definition and reports the conflict. The merged file reproduces all three binaries (edge check: 30 points per edge, no mismatch, largest |ΔG| 0.0 J/mol), so no binary result is lost by this.
Nothing else was changed: no parameter was added, removed or edited, and no ternary term was added.

## Files in this folder
| file | what | SHA-256 |
|---|---|---|
| `FeLaSi_binaries_merged.tdb` | the merge described above, with a comment header (sources, licence, changes) | `d28aedda5f0b1994966d157953f987517b3347017f0bc19a72c70c7da6073077` |
| `FeLaSi_binaries_dataset.json` | the dataset computed from it with `tools/export_ternary.py` (grid 24, 800–2600 K in 10 K steps; 2.4 MB; command in the README of the explorer) | `007eabac9687f010c6082be50ca168173ff89b7429781ceaeda41ddb9a0e7c54` |
| `make_demo_data.py` | builds both from the three input files; checks the SHA-256 of every input, applies and checks the one change, runs the edge check and a safety check (no equilibrium above the mixture of the pure elements in their reference states; G of the pure elements not zero) | (this repository) |
| `ATTRIBUTION.md` | this file | |

The merged file carries a `$ Date:` comment line written by pycalphad, and the dataset records its own creation time, so a rebuild gives files with other hashes; the hashes above belong to the committed files.

To rebuild: `SGTE_BINARY_DIR=<folder of the collection> python demo/calphad-3d-explorer/demo_data/make_demo_data.py` from the repository root.

## How to cite
If you use these files, cite the collection (Hallstedt 2025, above) and the three original assessments listed in the table. The merged file is a derivative of those datasets and carries the same CC BY 4.0 licence.
