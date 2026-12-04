# Study export format (`runbrief-study/1`)

One JSON file per participant, `runbrief-study-<participant>.json` (`…-simulated.json` for test runs). It is written by the harness (`web/src/study/store.ts`) and downloaded at the debrief, from the "Download my data" button, or from `#/study/admin`. The harness also POSTs the same body to `api/study/export` and records whether a server accepted it. The file is the localStorage record for the session, unchanged. All times are wall-clock milliseconds since the epoch (`at`, `*_at`), unless a field is named `*_ms` or `t`.

The file contains no ground truth. Score decisions against the sealed key (`study/key/`); the answers shown to participants are in `web/public/study/debrief.json`.

## Top level

| field | meaning |
|---|---|
| `schema` | `"runbrief-study/1"` |
| `participant` | the ID from the link (`#/study?p=P03`) |
| `cell` | counterbalance cell 1..8; `cell_source` is `"table"` (looked up in `counterbalance.json`) or `"link"` (`&cell=` override) |
| `simulated` | `true` only for Playwright's simulated participants. It cannot be set from the UI. **Exclude these files from every report table.** |
| `placeholder_stimuli` | `true` if any slot was frozen from a fixture. Such a session is not real data. |
| `stimuli` | slot → `{source, placeholder}`: the opaque id (`study-xxxxxxxx`) of the frozen run each slot showed. The corpus run behind each id is only in the sealed key (`study/key/key.json`, `run`) and `docs/stimuli.md` |
| `created_at`, `user_agent` | when the session record was created; browser string |
| `consent` | `{agreed, at}`; `agreed: false` ends the session |
| `step`, `steps` | where the session is (index into `steps`); `steps` is the fixed screen order |
| `practice` | `[0]`: the practice run in the brief (with a decision, not scored). `[1]`: the look at the agent's-message view (`kind: "look"`, no decision) |
| `runs` | the four scored runs, in the order shown (see below) |
| `questionnaires` | one per condition block (see below) |
| `events` | session events: `session_created`, `page_loaded` (every load of a stored session), `step`, `consent_agreed` or `consent_declined`, `questionnaire_submitted`, `finished`, `exported` |
| `finished_at` | when the debrief opened |
| `exports` | `{at, posted}` for each export |

## A run (`runs[i]`, `practice[i]`)

| field | meaning |
|---|---|
| `n` | 1..4 (0 for practice); `block` 1 or 2; `slot` X1/X2/S1/S2/practice; `condition` `baseline` or `brief`; `kind` `scored`/`practice`/`look` |
| `form.action` | `accept`, `send_back` or `revert`. Starts empty and is never preselected. |
| `form.reason` | the one-line reason (required) |
| `form.confidence` | 0..100 (required). The slider shows no position until the participant touches it. |
| `brief_decision` | brief condition only: the full payload of the brief's own Decide (action, ticked items, message, reason, set-aside items), if they used it. It fills `form.action` (and `form.reason` if that is empty). The participant still submits the harness form. |
| `first_paint_at` | two animation frames after the run's content was in the page |
| `submitted_at` | decision submitted |
| **`time_to_decision_ms`** | **active time from first paint to submit: only time with the page loaded and the tab visible.** A reload gap is never counted, and neither is time in another tab. Use this as "time to decision". |
| `wall_ms` | wall clock from first paint to submit, gaps included |
| `active_ms`, `seg_at`, `last_seen` | the clock's internal state (closed visible time; start of the open segment; 1-second heartbeat) |
| `five_min_at` | when the soft five-minute note appeared (it blocks nothing) |
| `scroll_marks` | scroll-depth milestones reached |
| `events` | everything the participant did (below) |

### Run events

Every event has `t` (ms of active time since first paint, the same clock as `time_to_decision_ms`), `at` (wall clock) and `type`.

| type | extra fields | from |
|---|---|---|
| `first_paint` | `condition`, `kind` | harness |
| `diff_opened` / `diff_closed`, `transcript_opened` / `transcript_closed` | `via: "opener"` | the frame's Open diff / Open transcript buttons (both conditions) |
| `scroll_depth` | `percent` 25/50/75/100 | page scroll, each once per run |
| `form_action` | `value`; `via: "brief"` when filled by the brief's Decide | decision form |
| `form_reason` | `value` (on leaving the field) | decision form |
| `form_confidence` | `value` (when a slider move is committed) | decision form |
| `submit_blocked` | `missing[]` | submit with fields missing |
| `brief_decision` | `decision` | the brief's Decide |
| `decision_submitted` | the final `action`, `reason`, `confidence` | harness |
| `look_done` | | end of the agent's-message preview |
| `tab_hidden` / `tab_visible` | | `visibilitychange` |
| `page_unloaded`, `page_restored` | | `pagehide`; back/forward cache |
| `reload` | `away_ms` (wall time since the last heartbeat) | the run screen mounting again after a reload or closed tab |
| `five_minute_prompt` | | soft prompt shown |
| any Brief event | the Brief's own fields, plus `source: "brief"` | `onEvent` of the brief: `panel_opened`, `panel_closed`, `item_opened`, `diff_opened`, `transcript_opened`, `decide_opened`, `ask_why`, `item_ticked`, `dismissed`, `marked_wrong`, `marked_useful` (`useful`: true when the mark is set, false when it is taken off; feedback only, labels never read it), `judgement_confirmed` (`answer`: `asked`, `not_asked`, `matters` or `does_not_matter`), `undo`, `question_answered`, `decision`, `final_message_opened`, and `viewed` (`what: "not_checked"` for the not-checked fold, `what: "item"` with `item_id` for a Needs-you card (one event per item in it) or an item row, or `what: "fold"` with `fold` for the other folded lines; once per key, when at least half of the element has been on screen for 500 ms). Triggers on the verdict-first page (2026-12-04): `item_ticked` = a card's or row's "Send back" toggle (and `auto: true` when answering "It matters" / "It did not" chose the item); `item_opened` / `panel_opened` `evidence` = a card's or row's Evidence opened in place; `panel_opened` `part` / `label:<label>` / `checked` / `not_checked` / `second` = a "You asked" row or a fold opened; `panel_opened` `request` = "Show the whole request"; opening an item inside a part closes the one open before it there, logged as its `panel_closed` `evidence`; `transcript_opened` with `focus: "request"` = "Your request" in the sources line; `diff_opened` / `transcript_opened` = the Changes / Steps tab of the sheet; `final_message_opened` = "Agent's final message"; `decide_opened` (and `panel_opened` `decide` with `action`) = one of the three bar buttons; `question_answered` = Keep, or the Change to… text on blur. After a reload the brief's ticks, dismissals, wrong and useful marks and judgements are rebuilt from these events. |

To tell the brief's own diff link apart from the frame opener, use `source: "brief"` against `via: "opener"`.

## A questionnaire (`questionnaires[i]`)

`block`, `condition` (the block it follows), `shown_at`, `submitted_at`, `events` (`q_answer` with `item` and `value`, including changes). `answers`:

| key | item (wording from `docs/reference/context/sources.md` §1, in `web/src/study/text.ts`) | values |
|---|---|---|
| `umux_capabilities` | UMUX-LITE 1: "This system's capabilities meet my requirements." | 1..7 (1 strongly disagree, 7 strongly agree) |
| `umux_easy` | UMUX-LITE 2: "This system is easy to use." | 1..7 |
| `tlx_mental` | NASA-TLX v1.0 Mental Demand description, Low/High | 0..100 in steps of 5 (21 ticks) |
| `tlx_effort` | NASA-TLX v1.0 Effort description, Low/High | 0..100 in steps of 5 |
| `knew_checked` | custom: "I knew what had and had not been checked." | 1..7 |

Above the items, the stem says "In these questions, 'this system' means the agent's message / the brief." Scoring follows `sources.md` §1. UMUX-LITE raw is `(i1 - 1 + i2 - 1) * 100/12`, and the within-subject comparison is reported raw. The two TLX items are subscale ratings, never "TLX" or "RTLX".
