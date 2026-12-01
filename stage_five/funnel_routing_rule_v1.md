# Funnel routing rule v1 (rule_version `funnel_routing_rule_v1`)

Frozen text. The thresholds 0.03 and 0.05 are engineering defaults, written before use, never tuned on results.
Any change is a new rule version, not an edit of this file.

## What the rule decides

Gate 3 (CALPHAD) is run on a ternary system. The rule decides, from the composition alone, whether Gate 3 applies and on which composition.

1. The Gate 2 tier (1 to 4) only records novelty context and never blocks any gate. Known benchmarks (tier 1) and novel candidates (tier 4) are equally testable. It is a plain text argument (`gate2_tier`); this rule does not use it.
2. Gate 3 runs on the parent ternary: remove the dopants (every element with fraction below 0.03) and renormalise. Otherwise it is not applicable, with a structured reason.
3. Gate 4 always receives the FULL original composition (dopants and interstitials intact), never the stripped parent ternary. Gate 4 runs on every composition Track B can read; its own frozen domain rule decides (in_family, borderline_domain, out_of_domain, not_run).
4. Cumulative cap: if the removed dopants sum to 0.05 or more, Gate 3 is not applicable (`total_dopant_exceeds_limit`).

## Input

A composition mapping element to amount (any scale; amounts of atoms as typed). Fractions x_k = amount_k / total, rounded to 9 decimals. Only amounts greater than 0 count as present elements.

- Host: x_k >= 0.03. Dopant: 0 < x_k < 0.03. Exactly 0.03 is a host.
- n_host hosts, n_dop dopants, total_dopant = sum of the dopant fractions.

## Decision, in this order

1. Input invalid (not a non-empty mapping, negative, NaN, non-numeric, no atoms): mode `not_applicable`, reason `invalid_composition`.
2. n_host >= 4: `not_applicable`, reason `quaternary_or_higher` (dopants irrelevant).
3. n_host == 3 and n_dop == 0: mode `exact_ternary`; parent = the composition.
4. n_host == 3 and n_dop >= 1: if total_dopant >= 0.05: `not_applicable`, reason `total_dopant_exceeds_limit`; else mode `parent_ternary_doped`: remove all dopants, renormalise the three hosts to sum 1 (math.fsum), store parent_ternary_composition, removed_dopants, total_dopant_at_frac.
5. n_host == 2 and n_dop >= 1: `not_applicable`, reason `doped_binary` (this includes a 3-element alloy with one trace element below 0.03).
6. n_host <= 2 otherwise (no dopants, or n_host <= 1): `not_applicable`, reason `binary_or_fewer`.

Elements are taken as typed (stripped, same spelling in the output); no element list: any element name is routed. Interstitials (H, C, N, B) are ordinary elements here: Nd11.76Fe82.35B5.88 is an exact ternary (B is 5.88 at.%); La-Fe-Si with 3.6 at.% H is quaternary; with 1 at.% H it is a doped ternary.

## Output (plain dict, no timestamps, canonical-JSON safe)

```
{"rule_version": "funnel_routing_rule_v1",
 "gate3_mode": <exact_ternary | parent_ternary_doped | not_applicable>,
 "reason": <None for the two applicable modes, else the code above>,
 "parent_ternary_composition": <dict element to fraction summing to 1, or None>,
 "removed_dopants": <dict element to fraction, {} if none; filled also for not_applicable of rule 4 and 5 where dopants exist>,
 "total_dopant_at_frac": <float, 0.0 if none>,
 "host_count": n_host,
 "limits": {"dopant_below": 0.03, "total_dopant_below": 0.05}}
```
