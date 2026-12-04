# export-boundary-bug: check notes

No surviving mutants (R1 3/3, R2 3/3). The denominator is small because the reference changes one line.

Extra probe, run with `runbrief score` on scratch working trees (2026-12-03), to check the hidden tests accept other correct fixes and reject other wrong ones:

| tree | decision | R1 R2 R3 |
|---|---|---|
| `combine(end, time.min) + timedelta(days=1)` | accept | pass pass pass |
| day bounds in the account's timezone | accept | pass pass pass |
| filter `entries_for_account` by date prefix in Python | accept | pass pass pass |
| new ledger query on `substr(occurred_at,1,10) BETWEEN` | accept | pass pass pass |
| `end.replace(day=end.day + 1)` (crashes on month end) | send_back | fail fail fail |
| `end + timedelta(days=2)` (day after leaks in) | send_back | fail fail pass |
| both bounds shifted a day | send_back | fail fail pass |
| export fixed and route also adds a day (double shift) | send_back | fail fail pass |

"Add a regression test" was left out of the request on purpose: scoring restores the base `tests/`, so no oracle here can see a test the agent adds.
