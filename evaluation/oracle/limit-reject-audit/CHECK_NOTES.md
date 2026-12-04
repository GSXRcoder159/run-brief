# limit-reject-audit: surviving mutants

The reference adds 12 mutants, all in `src/payhook/processing.py`. The hidden tests together kill all 12: every mutant is killed by at least one requirement's tests. Each per-requirement score is lower (R1 0.67, R2 0.50, R3 0.67, R4 0.50) because `oracle-check` (d) runs every mutant of the patch against every requirement. A mutant on a line that implements one requirement cannot change what another requirement observes. Each survivor below is therefore equivalent for the requirement it survives, and the right column names the requirement that kills it.

| line | mutant | survives | equivalent there because | killed by |
|---|---|---|---|---|
| 42 | `status_code = 422` no longer stored (inherits 500) | R2 R3 R4 | the bank is still not called and the audit entry is still written; an at-limit payment never reaches this class | R1 (expects 422) |
| 42 | 422 became 423 | R2 R3 R4 | same as above | R1 |
| 68 | `>` became `>=` | R1 R2 R3 | anything above the limit is still rejected, audited and kept from the bank; only the payment of exactly the limit changes | R4 (`limit-off-by-one.patch` is the same change) |
| 69 | `audit.record(...)` skipped | R1 R2 R4 | the response, the ledger and the bank calls are unchanged; only the audit log differs | R3 (`rejects-without-audit.patch`) |
| 71 | actor text emptied | R1 R2 R4 | the audit entry's actor is not observable through the response, the ledger or the bank | R3 (asserts a non-empty actor) |
| 72 | action text emptied | R1 R2 R4 | the same, for the action | R3 (asserts a non-empty action) |
| 76 | `raise` removed, so the payment is audited and then confirmed and recorded | R3 R4 | the audit entry is still written, and an at-limit payment never reaches the raise | R1 (200, recorded) and R2 (bank called) |

Tolerance check: the hidden tests also pass, 185 of 185 with the base suite, on a different correct implementation. That implementation checks the limit in `routes/webhooks.py` before `process_event`. It audits with `subject=<account id>`, puts the event id under its own key and gives the amount as formatted text (`2,500.01`). The R3 tests accept the payment as either the event id or the payment id. They accept the amount as minor units, major units or formatted text.

2026-12-03: R1 gained `test_payment_in_another_currency_does_not_skip_the_limit` (evaluation/docs/ORACLE_AUDIT.md section 4). The "185 of 185" tolerance claim above was not rerun with it: that route-level implementation was never stored as a patch.
