# AFLOW re-check: scoring table (decision layer v0.1, ledger L016)

Stands = E_hull above 1.0 kJ/mol-atom; clears = at or below; inconclusive = no entry or no comparable energy. Two databases' own hulls are compared; this is not a recomputation of the original audit.

## Scored phases

| Cand. | Phase | Binary | Predicted | Outcome | Result | Entries at centre (with energy) | Chosen auid | Compound | Pearson | Space group | E_hull (eV) | E_hull (kJ/mol-atom) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C2 | Nd2Fe17 | Fe-Nd | stands | inconclusive | inconclusive | 5 (0) | n/a | n/a | n/a | n/a | n/a | n/a |
| C4 | Al4Mn | Al-Mn | clears | stands | wrong | 4 (4) | aflow:89db1fe290b541ab | Al4Mn1 | tI10 | 87 | 0.095784 | 9.2417 |
| C5 | Mn5Si3 | Mn-Si | stands | stands | correct | 10 (2) | aflow:71e85852cfcd15fd | Mn10Si6 | hP16 | 193 | 0.055105 | 5.3168 |
| C5 | MnNi | Mn-Ni | stands | stands | correct | 50 (48) | aflow:215762b447d14069 | Mn1Ni1 | cP2 | 221 | 0.035835 | 3.4576 |
| C7 | Mn3P | Mn-P | stands | clears | wrong | 32 (31) | aflow:04ec82de28435308 | Mn12P4 | tI32 | 82 | 0.000000 | 0.0000 |

## Candidates

Rule: the flag stands if any scored phase stands; clears only if all scored phases clear; otherwise inconclusive.

| Cand. | Phases | Predicted | Outcome | Result |
|---|---|---|---|---|
| C2 | Nd2Fe17 | stands | inconclusive | inconclusive |
| C4 | Al4Mn | clears | stands | wrong |
| C5 | Mn5Si3, MnNi | stands | stands | correct |
| C7 | Mn3P | stands | clears | wrong |

## Counts

| | correct | wrong | inconclusive |
|---|---|---|---|
| per phase (5) | 2 | 2 | 1 |
| per candidate (4) | 1 | 2 | 1 |

## Exploratory (no prediction, outside every tally)

Al19Mn4 in Al-Mn (x2 = 4/23): lowest-energy entry aflow:b38b7940cd969333 (Al114Mn24, cP138, space group 200), E_hull 0.013512 eV = 1.3037 kJ/mol-atom; entries at that composition: 2.

## Binaries

| Binary | Entries | Used in hull | No numeric enthalpy | Bad compound | Wrong elements | Hull vertices |
|---|---|---|---|---|---|---|
| Fe-Nd | 9 | 0 | 9 | 0 | 0 | 2 |
| Al-Mn | 266 | 253 | 13 | 0 | 0 | 7 |
| Mn-Si | 229 | 205 | 24 | 0 | 0 | 5 |
| Mn-Ni | 253 | 250 | 3 | 0 | 0 | 3 |
| Mn-P | 272 | 251 | 21 | 0 | 0 | 6 |

## Provenance

- aflow_score.py sha256: b5d8379f2acbd92a52946f32fc050c3d6cfddfd22b8b12babff8b42618a8ba9f
- manifest.json sha256: 381152cf175533d43189552db27fe629bf24f9b0b91b3f504953ba282798c4a6
- frozen note sha256: d4d1ace6cf931baf95f0f1bdddada3b0a47b8360f27e1823268b61d122a507d2
