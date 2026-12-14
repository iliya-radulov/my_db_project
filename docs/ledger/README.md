# Ledger

Append-only record of predictions and outcomes. The working file develops; each dated snapshot here is a copy of it at that date and is not edited afterwards.

| Snapshot | Entries | State | sha256 |
|---|---|---|---|
| `WP6_ledger_20261127.csv` | L001 to L015 | 27 Nov 2026 | `4aa55dfd60848208e2f34449d4616044114aaa78942311deb64b0bd4298bf382` |
| `WP6_ledger_20261214.csv` | L001 to L016 | 14 Dec 2026 | `ab51f71c5c0cbecb4fccffbdcad6ef6286e12c187448ab33cf774e89c6519e54` |
| `WP6_ledger_20261214b.csv` | L001 to L017 | 14 Dec 2026, later the same day | `2937829d43e3ece4d79ea90fa3453aa67bdf5003384c6929f66d82bfc4e3c21e` |

- All are copies of the working file `WP6_ledger_v0_merged_working_DRAFT_20261127.csv` (the working file keeps its original name); the content of each snapshot is unchanged since it was copied.
- L016 is a registered prediction (decision layer v0.1, unblock track): freeze text in `docs/decision_layer/`, frozen at commit 9ccba60. Its outcome is L017 (AFLOW re-check: 1 candidate correct, 2 wrong, 1 inconclusive), data in `stage_five/contract_v2/decision_layer/runs_aflow_20261214/`, merged at commit 8675ee3. L017 was added after the first 14 Dec snapshot, so it has its own file.
- Empty fields are by design: gate and baseline rows have no prediction, and a frozen prediction has no measured value until its outcome is added as a later row.
- New results are appended as new rows. Existing rows are not edited; a correction is a new row.
