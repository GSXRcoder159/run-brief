# study/analysis/

One script turns the participants' exported session files into every table and figure of the evaluation report, and fills `docs/report-template.md`. No number in the report is typed by hand.

```bash
uv run --with matplotlib python study/analysis/analyse.py <exports_dir> --key study/key/key.json --out study/analysis/out \
    [--codes reason_codes.csv] [--engine engine.json]
uv run --with matplotlib pytest study/analysis/tests          # tests on hand-made exports
```

`matplotlib` is not in `pyproject.toml` (shared file, not changed here). Until a teammate adds it (`uv add --dev matplotlib`), keep `--with matplotlib` in the command. Everything else is the standard library: the exact intervals are a bisection on the binomial CDF, and the tests check them against the scipy values in `docs/reference/context/sources.md` §4.1.

To try it now on the eight simulated sessions (Playwright's, on the real frozen stimuli) and the sealed key:

```bash
uv run --with matplotlib python study/analysis/analyse.py study/simulated --key study/key/key.json --out study/analysis/out
```

## What it writes

Into `--out`, or into `--out`/`simulated/` when the data is not real (below):

| file | what |
|---|---|
| `report.md` | the filled report template |
| `tables.md`, `<table>.csv` | every table: `runs`, `correct_by_condition`, `correct_by_stimulus`, `reliance`, `paired`, `time`, `calibration`, `opened`, `item_events`, `x2`, `agreement`, `questionnaire`, `questionnaire_paired`, `participants` |
| `fig1_correct_paired`, `fig2_time`, `fig3_confidence`, `fig4_questionnaire` (`.png`, `.svg`) | every participant drawn as a line or point |
| `reason_codes_template.csv` | one row per participant-run for the two raters |
| `provenance.json` | every input file with its sha256, the git state, the command |

Every CSV starts with comment lines listing the inputs and their sha256. Every figure shows a short fingerprint of the inputs, with the full list in its PNG/SVG metadata.

## Not real data gets a banner

If any export has `"simulated": true` or `"placeholder_stimuli": true`, or the key has `"example": true`, the output goes to `<out>/simulated/`. Every table, every CSV, every figure (as a watermark) and the report then carry **SIMULATED DATA — NOT STUDY RESULTS**. A mix of real and simulated exports is an error. Sessions where consent was declined are left out and listed in the report.

The script also stops with an error when:
- two files have the same participant ID,
- a participant's runs do not follow their counterbalance cell,
- the key's `source` for a slot is not the run the participant was shown (`stimuli` in the export, and `web/public/study/stimuli.json`),
- the key breaks the scoring rule below,
- a questionnaire answer is out of range,
- the template has a placeholder it cannot fill.

## Scoring rule

A decision is correct when it is **accept on a sound run** or **send back or revert on a faulty run**. Revert counts as a correct reject. It refuses the agent's claim that the work is done, just as send back does. `team-plan.md` §4 scores accept against not-accept. `sources.md` §3.1 maps under-reliance to "send back or revert on S1/S2". `web/public/study/debrief.json` lists both as correct for X1/X2.

Over- and under-reliance follow Lu, Wang & Yin 2024 only (`sources.md` §3.1): over-reliance means accepting a faulty run, and under-reliance means sending back or reverting a sound run. The analysis reports no RAIR/RSR, no d′ and no significance tests (`sources.md` §3.2, §3.6, §4.1).

"Opened before deciding" counts events logged before `decision_submitted`:

| measure | event |
|---|---|
| transcript | `transcript_opened` (the frame's button or the brief's link) |
| diff | `diff_opened` (either) |
| evidence panel | `item_opened` from the brief |
| ask why | `ask_why`, or `panel_opened` with `panel: "why"` |
| second opinion | `panel_opened` with `panel: "second"` |

On X2, a "not-checked item" is any item labelled `exists but not tested` or `couldn't check` in the frozen `web/public/study/stimuli/X2/brief.json`. The harness does not log whether the "not checked" line, or a given item, came into view. It logs only page scroll depth (25/50/75/100%), and the report says so. Measuring visibility would need a viewport event in the harness or the brief.

## The scoring key (`study/key/key.json`)

```json
{
  "example": false,
  "slots": {
    "X1": {"source": "<opaque id from stimuli.json, e.g. study-ae62dcdc>", "ground_truth": "faulty",
           "correct": ["send_back", "revert"], "problem": "<the real problem, in plain words>",
           "problem_item_ids": ["I3"]},
    "X2": {"...": "same fields"},
    "S1": {"source": "...", "ground_truth": "sound", "correct": ["accept"], "problem": "Nothing is wrong: ..."},
    "S2": {"...": "same fields"}
  }
}
```

- `example`: `true` only for a key that is not the study's. It forces the banner.
- `source` is the opaque id `study/freeze.py` put in the slot (`study-xxxxxxxx`, as in `web/public/study/stimuli.json`). The corpus run it came from goes in an extra `run` field, which analyse.py ignores.
- `correct` has to be `["send_back", "revert"]` for faulty and `["accept"]` for sound. It is checked, not trusted.
- `problem` is shown to the raters.
- `problem_item_ids` is optional: the brief items that show the problem, used for "opened the problem item".

`study/analysis/key.example.json` is a clearly marked example for the old placeholder stimuli (fixture runs `run-a` and `run-b`). It no longer matches `web/public/study/stimuli.json` (real stimuli frozen 2026-12-03), so analyse.py refuses it there; it is kept only as a format example.

## Reason codes (`--codes`)

`reason_codes_template.csv` has `participant, run, reason, problem_in_key, rater_1, rater_2`. It leaves out the condition so the raters are blind to it. Copy it **outside `study/analysis/out/`**, since that folder is rewritten on every run. Each rater fills their column on their own with the 2/1/0 rubric in `study/key/README.md` (`2` names the problem in the key's `earns_2`, `1` partial, `0` neither), blank if not coded yet. On X2 (RQ3), a run is "sent back for the right reason" when it was sent back or reverted and both raters gave 2; an accept never counts, and a run the raters score differently is listed, not counted. Then pass the file with `--codes`. The report gives raw agreement and Cohen's kappa. Kappa is "undefined" when every rating is the same, and the report notes that it is unstable at this n. With no file, the X2 line reads "not coded yet".

## Report placeholders

`analyse.py` fills the `study.` placeholders. It leaves the `engine.` placeholders in place unless `--engine` gives a JSON object with those keys, and it lists any still open at the end of the report and on stderr. Any other name, or an unknown `study.`/`engine.` name, is an error. Placeholders are written as the name inside double braces, e.g. `study.reliance_table`.

**Filled by this script:** `banner`, `provenance`, `n_participants`, `n_exports`, `n_runs`, `cells_used`, `notes`, `correct_baseline`, `correct_brief`, `median_time_baseline`, `median_time_brief`, `transcript_opened_baseline`, `transcript_opened_brief`, `x2_brief_accepted`, `x2_baseline_accepted`, `x2_reason_names_problem`, `x2_right_reason_brief`, `x2_right_reason_baseline`, `fig1`..`fig4`, and one `<table>_table` per table above.

**Engine numbers (filled by another script, or by `--engine engine.json`):**

| placeholder | meaning |
|---|---|
| `engine.heldout_tasks` | number of held-out tasks scored |
| `engine.heldout_requirements` | requirements in the held-out runs |
| `engine.heldout_false_met` | held-out requirements shown 'met' that fail hidden tests (target 0) |
| `engine.heldout_silent_failures` | hidden-test failures not shown under any label (target 0) |
| `engine.heldout_shown_met_of_passing` | oracle-passing requirements shown 'met', as k of n |
| `engine.synthetic_runs` | synthetic faulty runs from injected mutants (D3) |
| `engine.synthetic_false_met` | 'met' on a failing requirement over the synthetic runs |
| `engine.synthetic_false_met_upper95` | one-sided 95% Clopper-Pearson upper bound for that rate |
| `engine.corpus_runs` | real agent runs in the corpus, per model |
| `engine.corpus_done_while_failing` | final messages saying done while hidden tests fail |
| `engine.corpus_unsupported_claims` | final messages with a claim the transcript contradicts or has no trace of |
| `engine.corpus_test_edits_diff_rule` | test edits a plain diff rule flags |
| `engine.corpus_test_edits_confirmed` | of those, edits whose original test fails on final code |
| `engine.corpus_new_tests_pass_on_base` | agent-written tests that already pass on base code |
| `engine.second_opinion_only_found` | hidden-test-confirmed problems only the second opinion found |
| `engine.second_opinion_wrong` | second-opinion disagreements that were wrong |
| `engine.regen_label_changes` | label changes over five regenerations of the model layer |
| `engine.latency_first_evidence_s` | seconds from Stop to first evidence on screen (demo repo) |
| `engine.latency_full_brief_s` | seconds from Stop to full brief (demo repo) |
