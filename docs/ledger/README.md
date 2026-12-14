# Ledger

Append-only record of predictions and outcomes. The working file develops; each dated snapshot here is a copy of it at that date and is not edited afterwards.

| Snapshot | Entries | State | sha256 |
|---|---|---|---|
| `WP6_ledger_20261127.csv` | L001 to L015 | 27 Nov 2026 | `4aa55dfd60848208e2f34449d4616044114aaa78942311deb64b0bd4298bf382` |
| `WP6_ledger_20261214.csv` | L001 to L016 | 14 Dec 2026 | `ab51f71c5c0cbecb4fccffbdcad6ef6286e12c187448ab33cf774e89c6519e54` |

- Both are copies of the working file `WP6_ledger_v0_merged_working_DRAFT_20261127.csv` (the working file keeps its original name); the content of each snapshot is unchanged since it was copied.
- L016 is a registered prediction (decision layer v0.1, unblock track): freeze text in `docs/decision_layer/`, frozen at commit 9ccba60. Its outcome will be added as a later row.
- Empty fields are by design: gate and baseline rows have no prediction, and a frozen prediction has no measured value until its outcome is added as a later row.
- New results are appended as new rows. Existing rows are not edited; a correction is a new row.
