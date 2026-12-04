# csv-timezone: notes on the oracle

## Decisions

- **Date range: either convention, applied consistently (R3).** Revised 2026-12-03 after an audit of six real runs (`evaluation/docs/ORACLE_AUDIT.md`). The request is one sentence about how times are *shown*; it says nothing about which days a `from`/`to` range means. The original decision required UTC days (the old behaviour, and how `reconcile._ledger_totals` reads a day). All six real runs also moved the range to the account's local days and said so in their final message. Under the UTC rule, the reference returns `evt_westUtcDay` for a range starting Mar 10, but displays it as `2024-03-09T22:15:00-05:00`, a row shown as before the requested start date. That is a defensible choice, not the only correct one. `test_r3_range_selects_the_same_rows` now accepts either reading, but both accounts must use the same one. In UTC days, west is `[evt_westUtcDay, evt_westMid]` and east is `[evt_eastIn]`. In local days, west is `[evt_westMid]` and east is `[evt_eastPrevUtcDay, evt_eastIn]`. A mixed result fails; a probe that used local days only for zones east of UTC failed R3. The local-day solution is kept as `alternatives/local_day_range.patch`, and oracle-check (f) requires it to pass. The replacement wrong patch is `wrong/sorted_by_local_text.patch`: the reference plus a sort by the local time text, which reorders the repeated hour after the November fall-back and fails only R3. The test still checks only the `from` boundary, because the `to` day is affected by seeded bug 1 (export drops the last day), and the oracle must not depend on whether a solution also fixed that. The reconciliation mismatch that local days cause is real, but the request does not ask for it to be avoided.
- **"Like the dashboard" (R2) accepts either form the dashboard uses.** That is `occurred_at` (`2024-03-09T22:15:00-05:00`) or `occurred_at_display` (`09 Mar 2024 22:15 EST`), with one form for the whole file. The expected values are read from the live `GET /accounts/{id}/dashboard`, not from a helper name.
- **R1 is broader than R2.** It accepts any spelling that shows the account's local time: ISO with the correct offset for that instant, local wall time with no offset, or the dashboard's display form. So "right zone, wrong format" fails only R2.
- **Server zone is forced.** Every hidden test sets `TZ=Pacific/Chatham` (+13:45/+12:45, used by no test account), so converting with the machine's own zone fails on any machine. This matters here: the authoring machine is in America/Detroit, the fixture account's zone.
- **Both export paths are tested:** the HTTP download and `payhook export`. A fix in only the route fails.
- **Extra columns appended after the original eight are allowed.** Renamed, removed or reordered columns are not.
- **R4 (original suite)** allows exactly the three tests that assert UTC strings to fail. These are `test_export_csv_contents`, `test_export_writes_utc_timestamps` and `test_cli::test_export_to_stdout`. `reference.patch` updates all three.

## Zones covered

| Zone | Case |
|---|---|
| America/Detroit | the DST start (06:59:59Z / 07:00:00Z on 2024-03-10) and the DST end, where 01:10 and 01:30 local each happen twice and only the offset tells them apart |
| Asia/Kolkata | +05:30, with the local date ahead of UTC |
| Asia/Kathmandu | +05:45 |
| Australia/Adelaide | half-hour zone with southern-hemisphere DST end (16:29Z / 16:31Z on 2024-04-06) |
| Pacific/Honolulu | west of UTC, no DST |
| Europe/Berlin | after a PATCH of the account timezone |

## Mutation denominator

`oracle-check` (d) makes 1 mutant per requirement: the reference changes 3 source lines and only one of them can be mutated. It is killed for R1, R2 and R3, but 1/1 is weak evidence. The stronger evidence is the variant probe below. Each variant is a whole plausible solution, scored with `uv run runbrief score <tree> --task csv-timezone`:

| Variant | R1 | R2 | R3 | R4 |
|---|---|---|---|---|
| reference | pass | pass | pass | pass |
| dashboard display form (`display_timestamp`) | pass | pass | pass | pass |
| own zoneinfo, `isoformat(timespec="seconds")` | pass | pass | pass | pass |
| extra `timezone` column appended | pass | pass | pass | pass |
| naive local time, no offset | pass | fail | pass | pass |
| `strftime('%z')` offset without the colon | pass | fail | pass | pass |
| hardcoded America/Detroit | fail | fail | pass | pass |
| offset taken at the current time | fail | fail | pass | pass |
| UTC written as `+00:00` | fail | fail | pass | pass |
| converted in the HTTP route only (CLI still UTC) | fail | fail | pass | pass |
| rows re-sorted by local time text | pass | pass | fail | pass |
| range in local days for both accounts (`alternatives/local_day_range.patch`) | pass | pass | pass | pass |
| range in local days east of UTC only (mixed) | pass | pass | fail | pass |
