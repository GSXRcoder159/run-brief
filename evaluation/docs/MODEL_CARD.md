# Model card: what the models in Run Brief do, and may not do

The models point at evidence and write words. They never set a label. `runbrief/labels.py` is the only place a label or a requirement status is set. It is a pure function of the evidence produced by running things, the validated links and the user's answers (ARCHITECTURE §4). Its TypeScript port and a shared fixture keep the page identical: `web/src/labels.ts` and `tests/fixtures/labels/cases.json`.

## Who does what

| step | model | input | output, validated | why this model |
|---|---|---|---|---|
| split the request into parts | `sonnet` (`builder.MODEL`) | request text | verbatim spans; a span not found in the text is rejected | measured fastest of three with no worse links (`evaluation/docs/run-log.md`, first section) |
| split the final message into claims | `sonnet` | final message | verbatim spans; keeps the agent's own "not done / left open" statements | same |
| propose links | `sonnet`, **two samples in parallel**, merged by `agreed_links` | parts, claims, evidence index | evidence IDs (unknown IDs rejected); claimed action; intent span for an old test the request changed | evidence that supports a part is kept only when both samples give it. An intent span from either sample becomes a judgement for the user. That direction can only lower a status (TUNING, "Stability") |
| words: headline and consequence sentence | `sonnet`, items in batches of 3 | items and their evidence | plain sentences, no paths or code. If one fails the surface validator twice, a fixed sentence is used | shown as "model judgement · <model>" |
| second opinion | codex `gpt-6.1-sol` (`builder.CODEX_MODEL`), effort medium; **fallback: `sonnet` for an opus run, otherwise `opus`** | request, diff, transcript index, test results, test helpers, changed source files. **Not** the final message or our labels | up to 5 disagreements with evidence IDs, an optional pytest reproducer each, "examined" and "not examined" | a different family is the point (build brief). The fallback is labelled "same family as the agent (other model unavailable)" on the page |
| "Why?" / "How do you know?" | the agent's own model, in a fork of its own session (`--resume --fork-session`); a run whose session is gone gets `sonnet` answering from the recorded steps | the item, what the checker found, the numbered steps | answer, cited step IDs (unknown dropped), the case against | the agent answers from its own context |

**Prompts.** The system prompts and schemas sit beside each call in `runbrief/builder.py`:
- `LINK_SYSTEM` and `WORDS_SYSTEM`;
- `SO_PROMPT`, the second opinion with its reviewer checklist;
- the inline prompts in `split_request`, `split_claims` and `why`.

**Call flags.** Every Claude call runs `claude -p` with:
- tools off;
- `--setting-sources ""`, `--strict-mcp-config` and `--disable-slash-commands`;
- hooks off, and `RUNBRIEF_NESTED=1`, so the plugin's own hooks never fire;
- `--json-schema`.

codex runs with a private `CODEX_HOME`, a read-only sandbox, everything optional disabled, and `--output-schema`.

## What a model may and may not decide

May:
- which evidence a part or claim refers to;
- whether a span of the request asks for an old test's behaviour to change (shown as a judgement that needs the user's answer);
- the wording of headlines and consequences;
- what the second opinion disagrees with, and the test it writes.

May not:
- **Set a label or a status.** A link to an ID that does not exist is rejected. An unlinked item is `couldn't check` or `exists but not tested` by rule.
- **Make a part `met` through its own judgement.** An intent judgement holds every part it lifts at `not shown` until the user answers. This is property-tested in `tests/test_labels.py`.
- **Move a status with a second-opinion disagreement**, unless the disagreement's reproducer test **fails when run** on the final code. Then the item is `contradicted`, and it asks "Does this matter for what you asked?". An opinion without a failing test is `couldn't check` and moves nothing.

## Known failure modes, with measured rates

| failure | rate | source |
|---|---|---|
| failing reproducer that is a false alarm (asserts more than the request) | 14 of 16 (tuning 8/10, held-out 6/6) | `evaluation/docs/TUNING.md`, `evaluation/docs/HELDOUT.md` |
| second opinion misses the one natural fault (retry opus r2) | plain prompt: 4 of 7 samples missed it; with the checklist: 0 of 9 | `evaluation/docs/TUNING.md`, A/B second-opinion prompt |
| codex unavailable (429), Claude fallback used | 22 of 48 runs (tuning 9/30, held-out 13/18) | `evaluation/corpus/runs/*/brief.json` `second_opinion.same_family_as_agent` |
| parts held for an answer, so recall is low | literal `met`: 66/142 tuning (POST-HOC), 29/54 held-out; with judgements confirmed: 112/142 and 45/54 | `runbrief agree` (`evaluation/docs/GATES.md`) |
| two link samples disagree on an intent span | retry opus r2 final build: the decision flips between send_back and accept-with-not-shown, depending on the merge rule | `evaluation/docs/TUNING.md`, "After post-hoc fixes" |
| claim split differs between regenerations | item labels moved for 3 to 7 claims per run, over 5 regenerations on 6 runs; no part moved between `met` and `not met`. Measured before the two-sample merge; not re-measured since | `evaluation/docs/TUNING.md`, "Stability" |
| words fall back to the fixed sentence | 2 items in 18 held-out builds | `evaluation/docs/HELDOUT.md` |
| false `met` that the models cannot prevent (synthetic) | 7/484 literal (CP95 2.96%), 10/484 at the evidence-only ceiling, unchanged after the engine fix (POST-HOC) | `evaluation/docs/FALSIFICATION.md` |

## Fallback behaviour

- **429 or usage limit on any call:** `ModelLimit` is raised and **never retried**.
  - For the second opinion, the other family is tried once, then the Claude fallback runs and is labelled same family.
  - For any other stage, that stage is marked `failed` on the page, and the rest of the brief is still shown.
- **A stage that never finishes:** the server marks unfinished stages of a live brief `failed` 10 minutes after Stop.
- **A word that fails the surface validator:** one retry, then a fixed sentence from `words.json`.
- **No model at all:** `runbrief evidence` and the deterministic checks still run. The page shows the evidence, the steps and the checked / not-checked line, with no parts or counts.

## Cost and latency per brief

- **Latency** (seconds after Stop):
  - The first brief.json is written by the Stop hook in 0.09 to 0.13 s (`evaluation/docs/run-log.md`, "Speed").
  - Held-out builds, 3 in parallel: evidence median 5.6 s, full brief median 27.0 s, max 59.6 s (`evaluation/docs/HELDOUT.md`).
  - Demo repo, live path: `evaluation/docs/GATES.md`, Demo.
  - The longest stage is usually the second opinion: on h1 opus r1 the codex call alone took 50.1 s.
- **Calls per brief:**
  - 2 splits;
  - 2 link samples;
  - word batches of 3 items;
  - 1 second opinion (2 calls when codex falls back);
  - "Why?" answers for every item that needs the user, when `--no-why` is not given. The live Stop hook builds them.
- **Cost:** **not measured.** Token counts and dollar cost of the builder's calls are not recorded; `links.json` `calls` logs only step, model and seconds. The agent runs themselves cost $12.09 in total for the 48 runs (sum of meta `cost_usd`; $12.44 with the seeded X1 copy). Both the agents and the builder used a subscription login.
