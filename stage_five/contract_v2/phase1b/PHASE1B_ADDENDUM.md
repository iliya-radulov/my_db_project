# Phase 1b addendum to contract v2.1 (not a new contract version)

Results of the Phase 1b replay are labelled: **contract v2.1 (Phase 1 frozen, hash manifest) + Phase 1b addendum**.
Contract v2.1 is a screening design, not a validated predictor (contract section 0). This addendum changes no rule, no parameter, no flag and no frozen file.

## What Phase 1b is, and is not
- **Is:** the Phase 1 C3 replay (`../replay/replay_c3.py`, frozen) repeated once, with the **assumed** liquid fractions of Phase 1 replaced by the **stored** ones of three hashed records produced in Steps C2 to C2c (`stage_five/records/`). Every other input is the Phase 1 input. The frozen reference module classifies; the script prints what the code returns.
- **Is not:** the campaign. No candidate list, no other route, no new candidate, no new threshold, no tuning. It is not a new contract version, and not a validation of the contract. A result that differs from an expectation is reported as a finding; nothing is adjusted.
- No Materials Project call, no SISSO or CALPHAD run, no database, no network. Files are new, all inside `stage_five/contract_v2/phase1b/`.

## Definition of the liquid fraction used
`liquid_frac_med` of a TempPoint is `summary[T]["median"]` of the matching record: the median, over the combinations that evaluated at temperature T, of the liquid fraction of the CALPHAD equilibrium of the competing phase set (contract section 6). The temperature grid is 800, 1000, 1100, 1200, 1300, 1375, 1450, 1600 K. The solid-state mask is the frozen one: a point is kept when `liquid_frac_med <= 0.50` (`MAX_SOLID_LIQUID_FRAC`). The report also prints, per temperature, the minimum, the maximum and the number of combinations at or below 0.50, so that the reader sees whether the mask depends on the choice of the median.

## Which record is used for which case
- **LaFe9Si4 (mp-662529):** the record **at the prototype composition** (`liquid_fraction_Fe-La-Si_LaFe9Si4_mp-662529_at_prototype.json`): `composition_mode` = `override`, `band_check_ok` = true, and `evaluation_composition` equal to the composition stored in the screen file (`threshold_composition.composition`) to 1e-6. The thresholds p05 / p50 / p95 of the stored comparison are at that same composition, so the fraction and the band belong together. The record at the **target** composition (La7.1Fe82.1Si10.8) is hash-checked and listed but **not used**.
- **Nd2Fe14B (mp-5182):** `ensemble_B-Fe-Nd_Nd2Fe14B.json` only (source B, 78 survivors), with the Nd-Fe-B record. The older 52-survivor `ndfeb_combined.json` is not used.

## The g axis
The raw `dGf_sisso_kJ` is the **primary** g, for continuity with v1.1 and Phase 1 (benchmark d_band = -2.62 at 800 K). The SER-corrected `dGf_sisso_ser_kJ` is reported next to it as a **labelled sensitivity**, never as the result; p05 / p50 / p95 are the same in both.

## Provenance of the fallback fractions
All 16 La-Fe-Si combinations were evaluated with `--allow-fallback`. For the combinations that contain `FeSi-12Ohn` or `FeSi-17Cui` (8 of 16) the direct pycalphad call fails, the engine's leave-one-phase-out fallback drops `BCC_4SL`, and the fraction (and the stored threshold of that combination) belongs to an equilibrium **without the ordered four-sublattice phase**, not to the full database. The exact counts are read from each record by the script (`combos_with_fallback`, `dropped_phases`, per-point `status`) and printed in section 4 of the report. These fractions are **accepted** for this replay with this note. **No new flag is created**; the frozen flag vocabulary is unchanged.

## Input manifest (checked by the script before anything is computed; a mismatch stops that part)
| file | SHA-256 |
|---|---|
| `stage_five/contract_v2/stage5_contract_v2_1_ref.py` (frozen module, imported by path) | `8c8dc9e028fab645f1d588e072e9ec08f6e8afd47e8de60aaa67f59b884c2bae` |
| `stage_five/results/screen_Fe-La-Si_La7.1Fe82.1Si10.8_sitegroup_FE-SI.json` | `96399c210b637749e6b272b550fa4fc6d91f02022e7ec4eab8f18ad9a4a227c8` |
| `stage_five/results/ensemble_B-Fe-Nd_Nd2Fe14B.json` | `b338d08881a9a829e4ae594a77f1f4ec4bc60ec8704b7bc92914cb3dded2dabf` |
| `stage_five/ndfeb_sisso.json` | `b063d6515f60b49225c14db3b7729449e99b3937a90f2c510fbb068259f2652b` |

| record (`stage_five/records/`) | `payload_sha256` | use |
|---|---|---|
| `liquid_fraction_B-Fe-Nd_Nd2Fe14B.json` | `6b7d036759fc7b9601617cf7b2a1b51c697599ca43ca5048f28272677f5239a7` | Nd2Fe14B |
| `liquid_fraction_Fe-La-Si_LaFe9Si4_mp-662529_at_prototype.json` | `07a6625f3b550ed2be576518089661a7df008004b56b6aea7cb820c19f5d7d76` | LaFe9Si4 |
| `liquid_fraction_Fe-La-Si_La7.1Fe82.1Si10.8.json` | `c59a74c88d568c18c2ab19151d34a3b073ea2cdde12cbb033650ed8f04661c40` | listed only |

Each record is checked twice: the file sha256 is printed, and the payload hash is recomputed with `liquid_fraction.verify_record` (imported, not copied). A record that is `partial`, or has a null median at any of the eight temperatures, is refused.

## Regression
The same code path is run with the Phase 1 **assumed** fractions first and must reproduce the Phase 1 numbers (LaFe9Si4 d_band -2.6240 at 800 K and slope +7.569 over eight points; Nd2Fe14B source B slopes +9.1900 over 800-1375 K and +14.5183 over all eight). If it does not, the script stops and writes nothing. Any difference in the Phase 1b numbers therefore comes from the fractions alone.
