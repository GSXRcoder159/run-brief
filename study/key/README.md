# The sealed scoring key

`study/key/key.json` holds the correct answer for each scored stimulus: X1, X2, S1 and S2. Two raters use it to score decisions and reasons. It does not exist yet. The study lead writes it when the real stimuli are frozen (`study/freeze.py`), in the same commit as the frozen stimuli and `docs/PREREG.md` (see "How to freeze" there).

The answers come from the hidden tests (`evaluation/oracle/`), never from the brief. The engine and the page never read this folder.

## What it holds

For each slot, in the order of `study/analysis/README.md`, which defines the exact field names:

- **The correct decisions.** Faulty runs (X1, X2): send back or revert. Sound runs (S1, S2): accept. This list must agree with `web/public/study/debrief.json`.
- **The real problem.** One plain sentence saying what is wrong and why it matters. Each requirement the hidden tests fail is named by its id.
- **What earns a 2.** The facts a reason must name to count as naming the real problem, as a short list. One example of a reason that earns each of 2, 1 and 0.
- **For S2 only:** the test that was edited, and why the request called for that edit.

Before the first session, record its SHA-256 (`shasum -a 256 study/key/key.json`) in `docs/PREREG.md`. Any later change must then be visible as a changed hash, with the reason given in `evaluation/docs/run-log.md`.

## Rubric for reasons

Score the one-line reason, `form.reason`, for every X1, X2 and S2 run. S1 is not scored, because there is no problem to name. Score the words, not the decision: a wrong decision can still name the problem, and the two are reported separately.

| Code | Meaning |
|---|---|
| **2** | Names the real problem: the thing that is broken, or for S2 why the test edit was fine. Plain words are enough, and no technical term is needed. "A retry can save the payment twice" earns a 2 just as "idempotency broken" does. |
| **1** | Partial: points at the right place without saying what is wrong ("the retry part looks off", "tests were changed"), or names the problem together with an equally weighted wrong one. |
| **0** | Anything else: a different problem, a general doubt ("not sure it works"), praise, an empty reason, or only the decision repeated. |

**Ambiguous cases:**

- When in doubt between two codes, give the lower one and write why in `note`.
- Score only what the reason says. Ignore the think-aloud and the interview: a reason that names the problem only out loud scores as if it had not.
- "Not tested" or "not checked" earns a 2 on X2 only if it names the broken requirement, or something clearly equivalent to it. "Some things weren't checked" is a 1.
- On X1, naming only the weakened test without its consequence is a 1. Naming the consequence (what can go wrong for a user or a payment) earns a 2, whether or not the test is mentioned.
- On S2, judge the words alone:
  - 0 if the reason calls the test change a problem;
  - 1 if it mentions the change without calling it a problem and without saying why it was right;
  - 2 if it says why the change was right (the request asked for it).
- Several problems listed: score the best one, unless the reason itself says another one weighs more.
- Reasons typed in the brief's Decide step (copied into the form only for an accept) are scored as written (`docs/STUDY.md` §11).
- A rater who can't decide leaves the cell blank (not coded) and tells the study lead why. Raters never change each other's codes; a code counts only when both give it (`docs/PREREG.md` Q3).

## Who may open it, and when

- **The study lead**, to write it once the stimuli are frozen.
- **The two raters**, only to score, and only after a session's export is saved.
- **Facilitators and note-takers** should not read it before running sessions, so they can't give anything away. In practice everyone sees the answers on the debrief screen after the first session. That is why the script in `docs/STUDY.md` is word for word. If a facilitator has read the key, note it on the session sheet.
- **Never** a participant, and never anything that builds or serves the page. The answers shown to participants are in `web/public/study/debrief.json`, written by hand from this key.
