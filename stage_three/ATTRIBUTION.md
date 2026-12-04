# Attribution and licence of the Fe–Nd–B ensemble databases (stage_three)

The merged Fe–Nd–B databases listed below were built by the author of this repository from **14 binary datasets of the open-access SGTE collection of binary datasets**. They are merges of binary datasets (see "What was changed"). Where the repository does not document a statement, this file says "per the author, not documented in this checkout" and does not guess.

## What this file covers
The merged TDB files are **not on master**; they are held by tags and by history. Paths checked with `git ls-tree -r --name-only <tag>`:

| files | held by |
|---|---|
| `stage_three/stage4_step1/results_v2/merged_tdbs/FENDB_merged_v4__<FeNd>___<FeB>___<NdB>.tdb` (84 files, pattern `FENDB_merged_v4__*.tdb`) | tags `v4.0-stage4_trackA` and `v4.1-stage4_trackA` |
| `stage_three/stage4_step1/results_v2/merged_tdbs/FENDB_merged_v4.tdb` | tags `v4.0-stage4_trackA` and `v4.1-stage4_trackA` |
| `stage_three/FENDB_merged_v4.tdb` | tags `v3.0-stage3`, `v4.0-stage4_trackA` and `v4.1-stage4_trackA` |
| `stage_three/FENDB_merged.tdb` (deleted) | history only: added in commits `afb3135` and `f0bf6e9`, deleted in `b9dd18e` |

Tag `v5.0-stage5` and master hold none of these files. The code that built them (`stage_three/tdb_merge.py`, `stage_three/stage4_step1/run_batch_v2.py`) is on master.

## Source and licence
- **Collection:** B. Hallstedt, *SGTE collection of binary datasets*, Calphad 89 (2025) 102833, [doi:10.1016/j.calphad.2025.102833](https://doi.org/10.1016/j.calphad.2025.102833). According to the collection paper the collection is open access under the **Creative Commons Attribution 4.0 International licence (CC BY 4.0)**, <https://creativecommons.org/licenses/by/4.0/>. The local copy of the collection carries no licence file. (The licence is author-supplied; it was not re-checked against the publisher's page for this file.)
- The scripts read the binary files from a folder named `sgte_binary` (`TDB_DIR = STAGE3.parent / "data" / "tdb" / "sgte_binary"`, `stage_three/stage4_step1/run_batch_v2.py:66`), a local copy of the collection that is not part of this repository. The author confirmed on 4 Dec 2026 that all 14 names below exist in that copy.

## The 14 input files
| file | SHA-256 of the file used | reference as printed in the file header |
|---|---|---|
| `FeNd-16Che.tdb` | `e50d3fee1b48c398f2a24f8c5a181a40b45eb4a8acc42b184e1824fdda0fe6ff` | T.L. Chen, J. Wang, M.H. Rong, G.H. Rao, H.Y. Zhou, Calphad, 55, 270-80(2016). Dataset created 2019.04.28 by Bengt Hallstedt. |
| `FeNd-16Wan.tdb` | `fa02ac1db21fdc42395a2ebd7918221fea9bf7fd924ce6942972e977681649e4` | W. Wang, T. Liu, H. Song, S. Xue, W. Zhang, H. Zhang, L. Zhang, Y. Jia, N. Wang, X. Cheng, C. Zeng, Mater. Trans. (JIM), 57, 103-11(2016). |
| `FeNd-95Hal-LB.tdb` | `ab4a9e90b16a414a4eb6d9d39cae634150efd7762fdd236541a9e2b623a8f870` | B. Hallemans, P. Wollants, J.R. Roos, J. Phase Equilib., 16, 137-49(1995) (included in LB Vol. 3). Dataset created 2015.06.06 by Bengt Hallstedt. |
| `FeB-01Pal.tdb` | `d868b8575842d60b902a516560a74f20e76d051efc995445aa9be40f1d01aabf` | M. Palumbo, G. Cacciamani, E. Bosco, M. Baricco, Calphad, 25, 625-37(2001). Dataset created 2021.07.25 by Bengt Hallstedt. |
| `FeB-02Rom.tdb` | `76003da4f9d7a948978d07416cd8c6fc6849efd95bd33ef34a5216ede742c992` | T. Van Rompaey, K.C. Hari Kumar, P. Wollants, J. Alloys Compd., 334, 173-81(2002). |
| `FeB-08Yos.tdb` | `bca7bc67b25d3e8bfbee09d03e47ecdb901b39084cb66856cc2a725a070ee6f1` | K. Yoshitomi, Y. Nakama, H. Ohtani, M. Hasebe, ISIJ Int., 48, 835-44(2008). Dataset created 2021.08.21 by Bengt Hallstedt. |
| `FeB-19Wit.tdb` | `a20e39e4c8231b9ef69fed71aa7c23195d88d62d6db3aacc248fcd404445df70` | V.T. Witusiewicz, A.A. Bondar, U. Hecht, A. Theofilatos, N.I. Tsyganenko, S.V. Utkin, I.B. Tikhonova, J. Alloys Compd., 800, 419-49(2019). |
| `FeB-20Tak.tdb` | `17fba6129d08f63e0d3725813578443a16b5ed00be2a1edca5cad04e5fe9315c` | K. Takahashi, K. Ishikawa, M. Fujioka, M. Enoki, H. Ohtani, Tetsu-to-Hagane, 106, 310-20(2020). |
| `FeB-91Pan.tdb` | `9f52784aa22c8ff3f0897df2ad6878b58c903241f0983e5430d5ca3db77f2e44` | L.M. Pan, unpublished research, 1991. Dataset created 2010.12.05 by Bengt Hallstedt. |
| `FeB-94Hal-LB.tdb` | `724a628400ef810cb479abfadf4cb9931f7b146840942f0561e61a99cf63763b` | B. Hallemans, P. Wollants, J.R. Roos, Z. Metallkd., 85, 676-82(1994) (included in LB Vol. 2). Dataset created 2010.12.04 by Bengt Hallstedt. |
| `NdB-16Zho-corrected.tdb` | `cae81a496f38b11baf672c692c03e03d65f243a869a4f0715776789e813528e3` | G.J. Zhou, Y. Luo, Y. Zhou, J. Electron. Mater., 45, 418-25(2016). Dataset created 2016.06.11 by Bengt Hallstedt; 2021.02.02 modified for use with GES6. |
| `NdB-19Che.tdb` | `dff8ac7c4ad64e6cd77451678648ddc632f81955b472bdbe3a41284d537c98af` | T.L. Chen, J. Wang, C.P. Guo, C.R. Li, Z.M. Du, G.H. Rao, H.Y. Zhou, Calphad, 66, 101627(2019). |
| `NdB-95Hal-LB.tdb` | `a14f51e14303dba1076678e971c46f3a5a25cd24659c1aaedf8f6e472e183a1b` | B. Hallemans, P. Wollants, J.R. Roos, J. Phase Equilib., 16, 137-49(1995) (included in LB Vol. 2). Dataset created 2014.01.19 by Bengt Hallstedt. |
| `NdB-98Che.tdb` | `502e0edcb7d117b4a2497ba7d44c99b5143944f45175f4c54963b4d25486498a` | P.-Y. Chevalier, unpublished, 1998. Dataset created 2014.01.19 by Bengt Hallstedt. |

The sha256 values and the reference texts are **author-supplied** (read from the author's local copy on 4 Dec 2026); they are not checked here, because the files are not in this repository. Rows without a "Dataset created" text did not print one within the first three comment lines; no creation date is added.

## Which merges use which input
The design is 3 Fe–Nd files × 7 Fe–B files × 4 Nd–B files = 84 combinations (`stage_five/TECHNICAL_NOTE.md:27`: "One file per edge makes a combination (e.g. 3 × 7 × 4 = 84 for Nd–Fe–B)."). `stage_three/stage4_step1/run_batch_v2.py` lists the inputs and writes one merged file per combination:
- `run_batch_v2.py:78-83`: `EDGE_FILES = { "FeNd": ["FeNd-16Che.tdb", "FeNd-16Wan.tdb", "FeNd-95Hal-LB.tdb"], "FeB": ["FeB-01Pal.tdb", "FeB-02Rom.tdb", "FeB-08Yos.tdb", "FeB-19Wit.tdb", "FeB-20Tak.tdb", "FeB-91Pan.tdb", "FeB-94Hal-LB.tdb"], "NdB": ["NdB-16Zho-corrected.tdb", "NdB-19Che.tdb", "NdB-95Hal-LB.tdb", "NdB-98Che.tdb"] }`
- `run_batch_v2.py:344`: `combos = list(product(EDGE_FILES["FeNd"], EDGE_FILES["FeB"], EDGE_FILES["NdB"]))`.
- `run_batch_v2.py:87-89`: `combo_id` joins the three names with `___`; `run_batch_v2.py:233` passes it as `tag=cid` to `merged_tdb_path`, and `stage_three/tdb_merge.py:170-171` writes `FENDB_merged_v4__<tag>.tdb` (without a tag: `FENDB_merged_v4.tdb`).

So the file `FENDB_merged_v4__FeNd-16Che___FeB-20Tak___NdB-19Che.tdb`, for example, is the merge of `FeNd-16Che.tdb`, `FeB-20Tak.tdb` and `NdB-19Che.tdb`. `FENDB_merged_v4.tdb` is the untagged output of the same function; which three inputs it contains is: per the author, not documented in this checkout.

## What was changed (CC BY 4.0 requires that changes are indicated)
1. **Merged into one ternary database per combination** with `stage_three/tdb_merge.py` (`merge_databases`, then an edge check that the merged file reproduces each input binary). The merge order, quoted from `stage_five/TECHNICAL_NOTE.md:28`: "are merged in the order of the element list (edges 1–2, 1–3, 2–3); on conflicting parameters the first file wins, so the order is part of the specification." The element list of the run is `ELEMENTS = ["FE", "ND", "B"]` (`run_batch_v2.py:71`). `stage_five/METHODS_TEXT.md:19` repeats it: "The three edges are merged in the order of the element list and the first file wins on conflicting parameters".
2. **Nothing in the input datasets was edited:** per the author, not documented in this checkout. The scripts named above read the input files and merge them.
3. The headers of the merged files in the tags are pycalphad-written (Date, Components, Phases, "Generated by …") and name no source. This file is the attribution.

## Notes on three inputs
- **`FeB-91Pan.tdb`** is described in its own header as unpublished work: "L.M. Pan, unpublished research, 1991."
- **`NdB-98Che.tdb`** is described in its own header as unpublished work: "P.-Y. Chevalier, unpublished, 1998."
- **`NdB-16Zho-corrected.tdb`** is a dataset by Bengt Hallstedt (header: created 2016.06.11, modified 2021.02.02 for use with GES6). The header notes that the parameters of the 2016 paper do not reproduce its phase diagram and that all phases had to be reoptimized. It is the only Zhou-based Nd–B input in the collection folder. (Author-supplied; the header is not in this repository.)

## Licence statement (author-supplied; not legal advice)
The database portions derived from the collection stay under CC BY 4.0 with the attribution above. The repository's MIT licence (root `LICENSE`) covers the author's own code and text. The local collection folder carries no licence file; the CC BY 4.0 statement rests on the collection paper.

## How to cite
Cite the collection (Hallstedt 2025, above) and the original assessments in the table for the input files used.
