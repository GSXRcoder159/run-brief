# Study export format (`runbrief-study/2`)

One JSON file per participant, posted to the server at the end (`POST api/study/export`) or downloaded by the participant if that fails. Times are epoch milliseconds from the participant's browser. `web/src/study/store.ts` defines it; `study/analysis/analyse.py` reads it. The 45-minute design used `runbrief-study/1` (`docs/reference/old-protocol/`); the server still accepts it, the analysis does not.

## Top level

| Field | Meaning |
|---|---|
| `schema` | `"runbrief-study/2"` |
| `participant` | `P01`…`P999`, or `PILOT1`… (pilots are never analysed) |
| `order` | `["X1","S1"]` for odd numbers, `["S1","X1"]` for even |
| `simulated` | `true` only for the Playwright sessions in `study/simulated/` |
| `stimuli` | per slot: the opaque `source` id the page loaded and `placeholder` |
| `created_at`, `finished_at` | session start; end page reached (null if not finished) |
| `user_agent` | the browser's string |
| `consent` | `{agreed, at}` |
| `background` | `agents` (list), `agents_other`, `frequency`, `review`, `role` (free text, optional) |
| `step`, `steps` | the current screen index and the screen list: `welcome, about, scenario, before:1, after:1, before:2, after:2, survey, end`. A reload resumes at `step`. |
| `runs` | two runs, below |
| `survey` | `answers` (item id → 1-5, or 1-7 for `umux_*`), `open` (`helped`, `confused`, `missing` → text), `shown_at`, `submitted_at`, `events` |
| `events` | session events: `session_created`, `consent_agreed`, `background`, `step` (with `step`), `survey_submitted`, `finished`, `exported` |
| `exports` | each post or download: `{at, posted, download}` |

## A run (`runs[i]`)

`n` (1 or 2) and `slot` (`X1` faulty, `S1` sound). Then `before` (the agent's message only) and `after` (the brief), each with:

| Field | Meaning |
|---|---|
| `action` | `accept` or `send_back` |
| `confidence` | 1-5: Not sure, A little, Fairly, Very, Certain |
| `reason` | after only: the one-line why |
| `brief_decision` | after only: the decision object the brief's own bar built (the items answering "It matters" put in the send-back list, the words) |
| `time_ms` | active time on the screen: visible and loaded, summed across reloads |
| `wall_ms` | first paint to submit, by the clock |
| `first_paint_at`, `submitted_at` | |
| `events` | below |

Events in a run have `t` (epoch ms). Timing: `first_paint`, `tab_hidden`, `tab_visible`, `page_unloaded`, `page_restored`, `reload` (with `away_ms`), `submitted`, `submit_blocked`. Answers: `answer`, `reason`, `coach_dismissed`. Events the brief itself emits carry `"source": "brief"`: `panel_opened`/`panel_closed` (`panel`), `item_opened`, `item_ticked` (only as a side effect of answering "It matters": the study shows no tick boxes), `judgement_confirmed`, `question_answered`, `diff_opened`, `transcript_opened`, `final_message_opened`, `ask_why`, `decide_opened`, `decision`, `undo`, `viewed`. The study hides the brief's per-item send-back toggles, Mark as useful, Dismiss and Mark wrong, so their events do not occur.

Nothing in an export names the participant. The run's real name is only in the sealed key.
