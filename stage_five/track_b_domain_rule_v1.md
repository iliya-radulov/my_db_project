Track B domain rule v1 (30 Nov 2026; distance and scale settled 30 Nov 18:40). Engineering defaults, not findings. Written before any distance was computed.
1 Distance: half-L1, d = 0.5 * sum_k |a_k - b_k|, on true atomic fractions summing to 1 (0 = identical, 1 = disjoint; the distance of the Stage 1 lookup). NIMS training rows (metals in at.% summing to 100, interstitials H, C, N, B in at.% per 100 metal) are normalised by the total number of atoms, x_k = v_k / sum_all(v), before any distance is computed. The models themselves receive the build_table convention (metals sum to 100, interstitials per 100 metal), converted separately.
2 Training rows: collapsed by composition_key (0.1 at.% rule of stage_four/mce_nims/composition_key.py); the representative of a key is the mean true-fraction vector of its rows (order-independent sum). The training set is the NIMS table of Snapshot v2 without the two held-out papers.
3 Nearest-neighbour distance of each unique composition: to the other unique compositions only.
4 Cutoffs: P95 and P99 of those distances, numpy linear percentile.
5 Status: in_family d <= P95; borderline_domain P95 < d <= P99 (prediction shown, labelled extrapolation risk, paper-holdout error only, kept out of in-family success counts); out_of_domain d > P99 (no number); not_run if the check cannot be made.
6 The held-out 12 never tune a cutoff; their distances are reported afterwards, as description only.
7 Limit: composition only; annealing time, annealing temperature and field are not part of the distance.
