# Sources: primary-source grounding for the Run Brief method

Compiled 2026-12-03 for the Stage 3 build (see `build-brief.md`). Each fact carries a tag saying how it was obtained:

- **[pdf]**: the primary PDF was downloaded, converted with `pdftotext -layout`, and the passage read; quotes are copied from that text.
- **[pdf+img]**: as above, and the page was also rendered to an image and checked by eye (used where the PDF is an OCR scan).
- **[src @ sha]**: read in the tool's source code at the given commit.
- **[ran]**: run in a throwaway `uv` sandbox (`mktemp -d`); the output is reproduced.
- **[html]**: the raw page HTML was fetched with curl and grepped; quotes are from the page text.
- **[meta]**: only the bibliographic record (Crossref) was checked, not the full text.
- **UNVERIFIED**: comes from a summary or search snippet, or from memory, and was not checked against the primary text. Do not quote these without checking.

---

## 0. The main points (read this first)

1. **"Fail on base" is easy to get without testing anything. [ran]** A new test that imports a symbol the agent added fails on base code with a *collection error*: the test id does not even exist on base. SWE-bench's grader counts a missing id as a failure (`test_failed`: `return key is None or ...`, [src @ 02e7a74]). So the test counts as fail-to-pass, even when its body is `assert callable(new_fn)`. If "checked" is to mean anything, a fail-to-pass test has to fail on base **inside the test body with an assertion error**, or it has to kill a mutant on the changed lines (§6). Details in §2.4.
2. **Skips and pytest config are holes in pass-to-pass. [src @ a5ecda6]** SWE-bench fixed skip grading in Aug 2026 (PR #598). Before that fix, a patch that made every fail-to-pass test *skip* scored RESOLVED_FULL. After it, a skipped pass-to-pass test still counts as *maintained*. SWE-bench resets only the test files touched by the gold test patch (`git checkout {base_commit} {test_files}`, [src @ v3.0.0]), so `conftest.py`, `pytest.ini` and `pyproject` `[tool.pytest]` stay as the agent left them. Our rule has to run the original tests with the **base** `conftest.py` and pytest config. Any original test that ends up skipped, deselected or not collected counts as *not maintained*.
3. **Our "checked" is weaker than SWE-bench's.** SWE-bench's fail-to-pass tests are written by people and merged upstream. Ours are written by the agent. Independent 2026 data show agent self-tests are weak evidence. FeatureArc: "73.8% of stages end on a green self-test, yet only 52.7% of these pass F2P" [pdf]. In the overclaim study, 10 of 11 false completions had a passing test run by the agent after its last edit [html, README]. Even with human-written tests, 31.08% of SWE-Agent+GPT-4's "resolved" patches were suspicious because the tests were weak (SWE-bench+) [pdf]. 29.6% of plausible patches behave differently from the gold patch (PatchDiff, ICSE'26) [pdf].
4. **Direct prior art exists.** `github.com/h-a-forster/overclaim` measures how often Claude Code says "done" when hidden checks fail, and it ships a Claude Code **Stop hook**. Their finding: across 472 trials, failed solvable runs were still reported as done 71–79% of the time, and asking the agent to verify gave "no detectable reduction". Also, **underclaims outnumbered overclaims** in every study. A good brief must also catch "agent says partial, work is actually fine". Our S2 stimulus is the nearest case. [html, README; read in full, not peer-reviewed]
5. **The NASA-TLX short wording is not in the v1.0 paper-and-pencil package. [pdf+img]** The scanned v1.0 package (NTRS 20000021488) has scale titles with **Low/High** anchors and long question definitions. It does **not** contain "How mentally demanding was the task?" or "Very Low / Very High". One 2025 arXiv paper attributes that short form to this package; the scan contradicts it. The short form comes from a separate NASA one-page form (`TLXScale.pdf`). That host timed out three times from here, so the short form is UNVERIFIED.
6. **RAIR/RSR (Schemmer et al.) can't be computed in our design. [pdf]** Both need an *initial unaided human decision* before the advice, and we don't collect one. The defensible reliance measures are the Lu–Wang–Yin and Buçinca/Vasconcelos rates (§3).
7. **With n=6, the 8-cell counterbalance can't be balanced. [ran]** Exhaustive enumeration shows that 6 participants cannot balance condition order, stimulus×condition and stimulus×position at once. The arithmetic: a stimulus appears in the first block 2a times, and 2a can never equal 3. Only all 8 cells (n=8) balance everything. See §4.3.
8. **With n=6, the smallest attainable two-sided exact p is 0.031,** and only if all 6 participants favour the brief. **Per-participant d′ can take only three values** (−1.35, 0, +1.35 with the log-linear correction). Report counts, Clopper–Pearson intervals and paired differences. §4.

---

## 1. Questionnaire items, verbatim

### 1.1 UMUX-LITE

**Citation.** James R. Lewis, Brian S. Utesch, Deborah E. Maher. 2013. *UMUX-LITE: When There's No Time for the SUS.* Proc. CHI 2013, pp. 2099–2102. DOI 10.1145/2470654.2481287. [meta: Crossref confirms authors, title, venue and pages]. Full text read from a third-party mirror (`ccy05327.github.io/.../UMUX-LITE - when there's no time for the SUS.pdf`), CHI 2013 proceedings layout with page footers 2099–2102 [pdf].

**Items** (abstract, p. 2099) [pdf]:
> "The UMUX-LITE items are “This system’s capabilities meet my requirements” and “This system is easy to use.”"

These are UMUX items 1 and 3. The full UMUX list (p. 2100) [pdf]:
> "1. This system’s capabilities meet my requirements. 2. Using this system is a frustrating experience. 3. This system is easy to use. 4. I have to spend too much time correcting things with this system."

**Scale and anchors** (p. 2100, describing UMUX) [pdf]:
> "...have seven scale steps from 1 (strongly disagree) to 7 (strongly agree)."

The paper labels only the two end points: "strongly disagree" at 1 and "strongly agree" at 7. Do not invent labels for points 2–6.

**Scoring and the SUS-regression adjustment** (p. 2101–2102) [pdf]:
> "To compensate for that difference, we used linear regression on the combined samples (n = 791) to compute the UMUX-LITE:
> UMUX-LITE = .65(UMUX(1,3)) + 22.9
> In that formula, (UMUX(1,3)) refers to a UMUX score computed from just Items 1 and 3, using a SUS-like procedure to obtain a score that ranges from 0 to 100 (specifically, subtract 1 from each 7-point item, add them together, then multiply by 100/12)."

So: `raw = (i1 - 1 + i3 - 1) * 100/12` (0–100), and `adjusted = 0.65 * raw + 22.9` (range 22.9–87.9).

**Psychometrics in the same paper** [pdf]: reliability "were .82 and .83"; correlation with SUS ".81, .81"; with likelihood-to-recommend ".74, .73" (abstract).

**What this means for us:**
- The adjustment is linear, so a paired brief−baseline difference in adjusted scores is exactly 0.65 × the raw difference. Report **raw 0–100** for the within-subject comparison. Use the adjusted score only if you compare against published SUS benchmarks.
- "This system" has to name the thing being rated in each condition. The words that replace "This system" have to be identical across conditions apart from the condition name, and must be written down in `CHANGING_THINGS.md`.
- Follow-up: Lewis, Utesch & Maher 2015, *Measuring Perceived Usability: The SUS, UMUX-LITE, and AltUsability*, IJHCI 31(8):496–505, DOI 10.1080/10447318.2015.1064654 [meta]. Its contents were not read. Any claim that it revised or confirmed the regression is UNVERIFIED.

**"I knew what had and had not been checked" (7-point):** this item is our own and has **no primary source**. Report it as a custom single item, not as a validated scale.

### 1.2 NASA-TLX: Mental Demand and Effort

**Primary document read:** *NASA Task Load Index (TLX) v. 1.0: Paper and Pencil Package.* Human Performance Research Group, NASA Ames Research Center, Moffett Field, CA (1986). NTRS 20000021488, `https://ntrs.nasa.gov/api/citations/20000021488/downloads/20000021488.pdf` (26-page OCR scan) [pdf+img]. The companion *Computerized Version* v1.0 is NTRS 20000021487 [pdf, title page only].

**Rating Scale Definitions, Appendix A, page "13"** [pdf+img, wording checked against the page image]:

| Title | Endpoints | Description (verbatim) |
|---|---|---|
| MENTAL DEMAND | Low/High | "How much mental and perceptual activity was required (e.g., thinking, deciding, calculating, remembering, looking, searching, etc.)? Was the task easy or demanding, simple or complex, exacting or forgiving?" |
| EFFORT | Low/High | "How hard did you have to work (mentally and physically) to accomplish your level of performance?" |

(For the other subscales: PERFORMANCE uses **good/poor**, i.e. reversed polarity; the other three use Low/High.)

**Rating Sheet, Appendix C, page "17"** [pdf+img]: each scale is shown as its title over a tick-marked line, with "Low" at the left and "High" at the right. Performance is "Good" … "Poor". The rating sheet has **no question text**.

**Gradations and scoring, §2.3** [pdf]:
> "Each scale is presented as a 12-cm line divided into 20 equal intervals anchored by bipolar descriptors (e.g., High/Low). The 21 vertical tick marks on each scale divide the scale from 0 to 100 in increments of 5. If a subject marks between two ticks, the value of the right tick is used (i.e., round up)."

**Weighting, §2.4** [pdf]:
> "The overall workload score for each subject is computed by multiplying each rating by the weight given to that factor by that subject. The sum of the weighted ratings for each task is divided by 15 (the sum of the weights)."

**The short wording often used ("How mentally demanding was the task?" / "How hard did you have to work to accomplish your level of performance?", anchors "Very Low"/"Very High")**: UNVERIFIED against NASA. It is the one-page NASA form `humansystems.arc.nasa.gov/groups/TLX/downloads/TLXScale.pdf`, which timed out from this machine (curl, 40 s, three attempts). The wording is reproduced in Fig. 1 of arXiv 2509.24643 (*Investigating the Task Load of Investigating the Task Load in Visualization Studies*, 2025) [pdf]. That figure is captioned "as proposed by the paper and pencil package [4]", and the v1.0 scan above **contradicts** this caption.

**Raw TLX:** Hart, S. G. 2006. *NASA-Task Load Index (NASA-TLX); 20 Years Later.* Proc. HFES Annual Meeting 50(9):904–908. DOI 10.1177/154193120605000909 [meta]. The full text was not reachable (NASA host timed out), so its wording about RTLX is UNVERIFIED. The arXiv 2509.24643 summary [pdf]: "The abridged version without collecting individual weights for the scales has been called the 'raw' task load index (RTLX)."

**The original chapter:** Hart, S. G. & Staveland, L. E. 1988. *Development of NASA-TLX (Task Load Index): Results of Empirical and Theoretical Research.* In Hancock & Meshkati (eds.), *Human Mental Workload*, Advances in Psychology 52, pp. 139–183. DOI 10.1016/S0166-4115(08)62386-9 [meta]. Not read (NASA host timed out; the NTRS id tried returned 404).

**What this means for us:**
- Two subscales are **not a Raw TLX**. Report them as "NASA-TLX Mental Demand and Effort subscale ratings (0–100, 21 steps of 5)", one number each, and never as "TLX" or "RTLX".
- For a primary-source-faithful version, use the **v1.0 Appendix A descriptions as the item text**, with "Low"/"High" anchors and a 21-tick line. If the team prefers the short NASA form, say so and mark its source as `TLXScale.pdf` (not v1.0).
- A digital slider has to snap to the 21 values (0, 5, …, 100). That matches the "round up to the right tick" rule.

---

## 2. SWE-bench: what "resolved" means, and how it goes wrong

### 2.1 Definitions

**Citation.** Carlos E. Jimenez, John Yang, Alexander Wettig, Shunyu Yao, Kexin Pei, Ofir Press, Karthik Narasimhan. 2024. *SWE-bench: Can Language Models Resolve Real-World GitHub Issues?* ICLR 2024. arXiv 2310.06770 [pdf].

- Construction (§2.1) [pdf]: "We filter out task instances without at least one test where its status changes from a fail to pass (henceforth referred to as fail-to-pass test)."
- Resolution (§2.2) [pdf]: "we apply the generated patch, using unix’s patch program, to the codebase and then execute the unit and system tests associated with the task instance. If the patch applies successfully and all of these tests pass we consider the proposed solution to have successfully resolved the issue."
- Robustness (§2.3) [pdf]: "40% of instances have at least two fail-to-pass tests ... a median of 51 additional tests run to check whether prior functionality is properly maintained."
- Appendix C.5 [pdf] names the other outcomes: "Breaking Resolved" (all F2P pass, not all P2P), "Partially Resolved", "Work in Progress", "No-Op" (all P2P pass, 0 F2P pass), "Regression" (0 F2P pass, some P2P fail). **We could reuse this vocabulary for each requirement.**

**Dataset field definitions** (HF dataset cards `princeton-nlp/SWE-bench` and `princeton-nlp/SWE-bench_Verified`, README lines 92–93 / 81–82) [html]:
> "FAIL_TO_PASS: (str) - A json list of strings that represent the set of tests resolved by the PR and tied to the issue resolution.
> PASS_TO_PASS: (str) - A json list of strings that represent tests that should pass before and after the PR application."

**Grader, `swebench/harness/grading.py` at HEAD 02e7a74 (2026-09-02)** [src @ 02e7a74]:
```python
def get_resolution_status(report):
    # If fail-to-pass (Resolution) = 1 and pass-to-pass (Maintenance) = 1 -> FULL
    # If (fail-to-pass (Resolution) < 1 and > 0) and pass-to-pass (Maintenance) = 1 -> PARTIAL
    # Otherwise -> NO
def test_passed(case, sm):  ... sm[key] in [PASSED, XFAIL]
def test_failed(case, sm):  return key is None or sm[key] in [FAILED, ERROR, SKIPPED]
def test_maintained(case, sm):  # "P2P semantics: a skipped test is not a regression, unlike for F2P."
```
Only FULL counts as `resolved = True`.

**Test-file reset** (`swebench/harness/test_spec/python.py`, tag v3.0.0; HEAD has since moved eval scripts into the dataset) [src @ v3.0.0]:
```python
test_files = get_modified_files(test_patch)
# Reset test files to the state they should be in before the patch.
reset_tests_command = f"git checkout {base_commit} {' '.join(test_files)}"
```
So SWE-bench discards the model's edits **only to the files the gold test patch touches**, then applies the gold tests.

### 2.2 Known validity problems (numbers)

| Source | Finding | Tag |
|---|---|---|
| OpenAI, *Introducing SWE-bench Verified*, 13 Aug 2024 (updated 24 Feb 2025), openai.com/index/introducing-swe-bench-verified | 93 Python developers annotated 1,699 samples, 3 annotators each. "38.3% of samples were flagged for underspecified problem statements, and 61.1% were flagged for unit tests that may unfairly mark valid solutions as incorrect. Overall, our annotation process resulted in 68.3% of SWE-bench samples being filtered out". The result is 500 tasks. | [html] |
| OpenAI, *Why we no longer evaluate SWE-bench Verified*, 23 Feb 2026 | "We conducted an audit of 138 SWE-bench Verified problems that OpenAI o3 did not consistently solve over 64 independent runs." "at least 59.4% of the audited problems have flawed test cases that reject functionally correct submissions". "35.5% of the audited tasks have strict test cases that enforce specific implementation details ... which we call narrow test cases. 18.8% of the audited tasks have tests that check for additional functionality that wasn’t specified". The post also gives contamination as a reason. | [html] |
| OpenAI follow-up retracting the SWE-bench Pro recommendation ("~30% of tasks broken"), July 2026 | Seen only in a search summary | UNVERIFIED |
| Aleithan et al., *SWE-Bench+: Enhanced Coding Benchmark for LLMs*, arXiv 2410.06992 (2024), York University | Of 251 SWE-Agent+GPT-4 "resolved" instances: "32.67% ... solution leakage"; "31.08% of the passed patches are suspicious patches due to weak test cases". The weak-test cases break down as incorrect fixes 12.75%, incomplete 14.74%, and different files/functions 3.59%. "the resolution rate of SWE-Agent+GPT-4 drops from 12.47% to 3.97%". On Verified (112 passed): incorrect 12.50%, incomplete 9.82%. | [pdf] |
| Boxi Yu, Yuxuan Zhu, Pinjia He, Daniel Kang, *UTBoost: Rigorous Evaluation of Coding Agents on SWE-Bench*, ACL 2025 (long), aclanthology 2025.acl-long.189 | Abstract: "identified 36 task instances with insufficient test cases and uncovered 345 erroneous patches incorrectly labeled as passed". "These corrections, impacting 40.9% of SWE-Bench Lite and 24.4% of SWE-Bench Verified leaderboard entries". The body gives 176 (Lite) + 169 (Verified) = 345; "7.7% (23/300) ... Lite and 5.2% (26/500) ... Verified have insufficient test cases". The abstract's 36 differs from the body's 23+26; reported as written. The **log parser** was a separate source of error: "the original parser fails to parse many test cases ... it can not handle test cases that span multiple lines", giving 64 (Lite) and 79 (Verified) wrong passes. | [pdf] |
| You Wang, Michael Pradel, Zhongxin Liu, *Are "Solved Issues" in SWE-bench Really Solved Correctly? An Empirical Study*, ICSE 2026, DOI 10.1145/3744916.3764576, arXiv 2503.15223 | "causes 7.8% of all patches to count as “correct” while failing the developer-written test suite" (because only the PR's test files are run). "29.6% plausible patches induce different behavior than the ground truth"; "28.6% of behaviorally divergent patches are certainly incorrect"; "inflation of reported resolution rates by 6.4 absolute percent points". | [pdf] |

### 2.3 What this means for our label "checked"

The errors run in two directions. Keep them apart in the model card:

- **False "contradicted"**: an original test fails on final code although the change was right. These are OpenAI's "narrow tests": 35.5% of hard Verified tasks have tests that enforce implementation details. The S2 case (a request that legitimately changes behaviour an old test encoded) is exactly this. Our rule must never auto-clear it, and it must not hide it either. The build brief already requires this.
- **False "checked"**: a fail-to-pass test passes on final code but the requirement isn't met. The SWE-bench+ "weak tests", UTBoost and PatchDiff results fall here. The risk is **higher for us** than for SWE-bench, because our fail-to-pass tests are the agent's own.
- **Pass-to-pass set definition.** SWE-bench's PASS_TO_PASS contains only tests that pass *both before and after* the gold patch. We need the same base-side filter: run the base tests on base code first, rerun anything that fails, and exclude pre-existing failures and flaky tests from "contradicted". Otherwise a flaky test becomes a false "contradicted".
- **Run the full suite, not only the touched test files.** PatchDiff's 7.8% comes from SWE-bench running only the PR's test files. The build brief's "final suite, run by you" already avoids this.
- **Parse results structurally.** UTBoost's 64 + 79 wrong passes came from a regex log parser. Use `--junitxml` or a pytest plugin, never stdout regexes.

### 2.4 Two failure modes verified in the sandbox

**(a) Fail-to-pass by collection error** [ran]. Base `src/pay/core.py` has no `backoff_delays`. Test `tests/test_new.py`:
```python
from pay.core import backoff_delays
def test_backoff_exists():
    assert callable(backoff_delays)   # trivial
```
On base: `ERROR collecting tests/test_new.py ... Interrupted: 1 error during collection`. JUnit has `<testcase classname="" name="tests.test_new"> <error message="collection failure"`, so the test id `test_backoff_exists` **does not exist** on base. On final: `PASSED tests/test_new.py::test_backoff_exists`. Under SWE-bench's `test_failed` (a missing key counts as failed), this test is fail-to-pass.
**Proposed rule:** a test counts as fail-to-pass evidence only if, on base, it is collected and fails with an `AssertionError`, or with an exception raised from the code under test. If it fails at import or collection, the label is "exists but not tested" unless a mutant on the changed lines is killed by it (§6).

**(b) Coverage says "exercised", mutation says "not tested"** [ran]. The test `test_retry_succeeds_eventually` covers every line of `retry()`. Coverage contexts attribute lines 8–13 to it. All 5 mutmut mutants of `retry` survive, because its last assertion is `len(calls) >= 1`. This is exactly the Stage-2 "`== 1` relaxed to `>= 1`" pattern, and line coverage cannot see it.

---

## 3. Reliance measurement

In our 2×2 design (faulty/sound run × baseline/brief), the "advice" is the **agent's claim that the work is done**. That claim is the same in both conditions; the brief only changes how it is presented. A participant **relies** on the agent when they choose *accept*.

### 3.1 Lu, Wang & Yin (the paper the team plan cites)

Zhuoran Lu, Dakuo Wang, Ming Yin. 2024. *Does More Advice Help? The Effects of Second Opinions in AI-Assisted Decision Making.* Proc. ACM HCI 8, CSCW1, Article 217. DOI 10.1145/3653708 [meta]. arXiv 2401.07058 [pdf]. `team-plan.md` line 87 cites "Lu, Wang and Yin" for the framing "Over-reliance is accepting a faulty run; under-reliance is rejecting a sound one". This is the paper, and it is also about **second opinions**, which is our FR4.

Definitions (§3.4) [pdf]:
> "• Overall reliance: The chance for a subject’s decision to be the same as the AI model’s prediction.
> • Over-reliance: The chance for a subject’s decision to be the same as the AI model’s prediction, when the AI model’s prediction was incorrect.
> • Under-reliance: The chance for a subject’s decision to be different from the AI model’s prediction, when the AI model’s prediction was correct.
> • Appropriate reliance: The chance for a subject’s decision to be the same as the AI model’s correct prediction or different from the AI model’s incorrect prediction; this effectively represents the subject’s decision accuracy."

Finding (abstract) [pdf]: when a second opinion is always shown, decision-makers "reduce their over-reliance on AI while increase their under-reliance on AI". On-demand second opinions "may result in a decrease in over-reliance on AI without inducing increased under-reliance in some cases". **Prediction for PREREG:** a second opinion that is always on may raise send-backs on S1/S2, i.e. under-reliance. That is the reason to count both.

**Mapping:** over-reliance = accept on X1/X2; under-reliance = send back or revert on S1/S2. Appropriate reliance = correct decisions. **Defensible: yes. This is the primary metric.**

### 3.2 Schemmer et al.: RAIR / RSR

Max Schemmer, Niklas Kühl, Carina Benz, Andrea Bartos, Gerhard Satzger. 2023. *Appropriate Reliance on AI Advice: Conceptualization and the Effect of Explanations.* IUI '23. DOI 10.1145/3581641.3584066. arXiv 2302.02187 [pdf].

Formulas (§3, Eq. 1–2) [pdf]:
- RAIR = Σ CAIRᵢ / Σ CAᵢ. "CAIRᵢ is one if, in this particular case, the original human decision was wrong, the AI recommendation was correct and the human decision after receiving the AI recommendation is correct". "CAᵢ is one if the original human decision was wrong and the AI advice was correct, regardless of the final human decision".
- RSR = Σ CSRᵢ / Σ IAᵢ. "CSRᵢ is one if on this particular instance the initial human decision was correct, the AI advice was incorrect and the human decision after receiving AI advice is correct. IAᵢ is one, if the initial human decision for a task instance i was correct and the AI advice was incorrect."
- AoR is the tuple (RAIR, RSR).

**Our design: not computable.** Both formulas need an initial unaided decision, and we don't collect one. Adding one would mean a "decide from diff only" step before the summary or brief. That doubles each trial and changes the task. **Do not report RAIR/RSR.** Cite the paper in the limitations section as the reason the measures are one-stage.

### 3.3 Buçinca, Malaya & Gajos 2021

Zana Buçinca, Maja Barbara Malaya, Krzysztof Z. Gajos. 2021. *To Trust or to Think: Cognitive Forcing Functions Can Reduce Overreliance on AI in AI-assisted Decision-making.* Proc. ACM HCI 5, CSCW1, Article 188. DOI 10.1145/3449287. arXiv 2102.09692 [pdf].
Measure (line 477 of the text) [pdf]: "Overreliance: Percentage of agreement with the AI when the AI made incorrect predictions".
**Relevance:** the brief makes people tick items and resolve them before deciding, which is a cognitive forcing function. Expect higher effort (TLX Effort) and lower UMUX-LITE ease alongside lower over-reliance. Buçinca et al. frame that trade-off. Prediction for PREREG.

### 3.4 Vasconcelos et al. 2023

Helena Vasconcelos, Matthew Jörke, Madeleine Grunde-McLaughlin, Tobias Gerstenberg, Michael S. Bernstein, Ranjay Krishna. 2023. *Explanations Can Reduce Overreliance on AI Systems During Decision-Making.* Proc. ACM HCI 7, CSCW1, Article 129. DOI 10.1145/3579605. arXiv 2212.06823 [pdf].
Measure (§4.5) [pdf]: "We define overreliance as the percentage of decisions when a human decision maker accepts an AI’s incorrect prediction ... if a decision-maker agreed with the AI’s prediction 80% of the time when the AI was incorrect, then the overreliance is 80%."
Thesis (§1) [pdf]: "overreliance is not an inevitability of cognition but a strategic decision". Explanations help when they make verification cheaper than the task.
**Relevance:** this is the theory behind the brief. It predicts the brief helps on X1, where the evidence is cheap to check: a contradicted label is visible. It predicts little help on X2, where nothing is contradicted. X2 is the honest test.

### 3.5 Bansal et al. 2021

Gagan Bansal, Tongshuang Wu, Joyce Zhou, Raymond Fok, Besmira Nushi, Ece Kamar, Marco Tulio Ribeiro, Daniel Weld. 2021. *Does the Whole Exceed its Parts? The Effect of AI Explanations on Complementary Team Performance.* CHI '21. DOI 10.1145/3411764.3445717. arXiv 2006.14779 [pdf].
Key point (abstract) [pdf]: "While we observed complementary improvements from AI augmentation, they were not increased by explanations. Rather, explanations increased the chance that humans will accept the AI's recommendation, regardless of its correctness." (The quote ends at a column break in the PDF; its last clause comes from the standard abstract text and was not re-read.) **Relevance:** the comparison point for "decides better" is not 0% but the **always-accept policy**, which scores 50% in our design (2 sound, 2 faulty), and the **always-trust-the-brief's-top-status** policy. Report both baselines next to the observed accuracy.

### 3.6 Signal detection (d′, c) with small n

- Stanislaw, H. & Todorov, N. 1999. *Calculation of signal detection theory measures.* Behavior Research Methods, Instruments, & Computers 31(1):137–149. DOI 10.3758/BF03207704 [meta].
- Hautus, M. J. 1995. *Corrections for extreme proportions and their biasing effects on estimated values of d′.* BRMIC 27(1):46–51. DOI 10.3758/BF03203619 [meta].
- Log-linear correction as commonly stated: add 0.5 to the hit and false-alarm counts and 1 to the number of signal and noise trials. Then H = (h+0.5)/(nₛ+1), F = (f+0.5)/(nₙ+1), d′ = z(H) − z(F), c = −½[z(H)+z(F)]. **UNVERIFIED against the full text**: Springer redirected to login.

Mapping: signal = faulty run; hit = send back/revert on faulty; false alarm = send back/revert on sound.

Computed values for our design [ran, scipy]:
- Per participant per condition (1 faulty, 1 sound): d′ ∈ {−1.349, 0, +1.349}. **That is a three-valued score, not a measure. Don't report it.**
- Pooled per condition (6 faulty, 6 sound): perfect performance gives d′ = 2.930; 5/6 hits with 1/6 false alarms gives 1.583; chance gives 0. Pooling treats 12 trials as independent, which ignores participant clustering. **Descriptive only, in a secondary table.**

**Defensible primary metrics:** correct decisions per condition (k/12), over-reliance (k/6 faulty accepted), and under-reliance (k/6 sound rejected), each with an exact interval (§4), plus the paired per-participant difference.

---

## 4. Small-n within-subject practice (n = 6)

### 4.1 What is defensible

- **Descriptive first.** Kay, Nelson & Hekler 2016, *Researcher-Centered Design of Statistics: Why Bayesian Statistics Better Fit the Culture and Incentives of HCI*, CHI '16, pp. 4521–4532, DOI 10.1145/2858036.2858465 [meta]. Dragicevic 2016, *Fair Statistical Communication in HCI*, in *Modern Statistical Methods for HCI*, pp. 291–330, DOI 10.1007/978-3-319-26633-6_13 [meta]. That Dragicevic argues for estimation with confidence intervals over dichotomous p-values is UNVERIFIED here (from memory).
- **Sample-size norms.** Caine 2016, *Local Standards for Sample Size at CHI*, CHI '16, pp. 981–992, DOI 10.1145/2858036.2858498 [meta]. Contents not read.
- **Exact binomial (Clopper–Pearson) intervals.** Clopper, C. J. & Pearson, E. S. 1934, *The use of confidence or fiducial limits illustrated in the case of the binomial*, Biometrika 26(4):404–413, DOI 10.1093/biomet/26.4.404 [meta]. Values for our denominators [ran, `scipy.stats.binomtest(...).proportion_ci('exact')`]:

| k/n | 95% CI |
|---|---|
| 6/6 | [0.541, 1.000] |
| 5/6 | [0.359, 0.996] |
| 3/6 | [0.118, 0.882] |
| 0/6 | [0.000, 0.459] |
| 12/12 | [0.735, 1.000] |
| 10/12 | [0.516, 0.979] |
| 3/3 | [0.292, 1.000] (claim 3: X2 under the brief is seen by about 3 participants) |

- **Paired tests.** Each participant has a difference d = correct(brief) − correct(baseline) ∈ {−2,…,2}. With an exact sign-flip randomisation test, the **minimum two-sided p is 2/2⁶ = 0.031**, reachable only when all 6 differences are non-zero and favour the brief [ran]. 5 of 6 gives p = 0.219. A test can only confirm a near-perfect effect. Pre-register it as a secondary, descriptive check.
- **Bayesian estimation** (e.g. Beta(1,1) prior on per-condition accuracy, posterior for the difference) is acceptable. With n=6, the prior matters, so state it in PREREG.

### 4.2 Pre-registration

- **AsPredicted.** Wording taken from the `crsh/prereg` R package template `inst/rmarkdown/templates/aspredicted_prereg/skeleton/skeleton.Rmd` at commit 287d3675 (2026-07-03). This is a third-party copy of the form, not aspredicted.org itself (its form is behind login) [src]. Questions:
  1. Data collection: "Have any data been collected for this study already?" Options: "Yes, we already collected the data." / "No, no data have been collected for this study yet." / "It's complicated. We have already collected some data but explain in Question 8 why readers may consider this a valid pre-registration nevertheless."
  2. Hypothesis: "What's the main question being asked or hypothesis being tested in this study?"
  3. Dependent variable: "Describe the key dependent variable(s) specifying how they will be measured."
  4. Conditions: "How many and which conditions will participants be assigned to?"
  5. Analyses: "Specify exactly which analyses you will conduct to examine the main question/hypothesis."
  6. Outliers and exclusions: "Describe exactly how outliers will be defined and handled, and your precise rule(s) for excluding observations."
  7. Sample size: "How many observations will be collected or what will determine sample size? No need to justify decision, but be precise about exactly how the number will be determined."
  8. Other: "Anything else you would like to pre-register? (e.g., secondary analyses, variables collected for exploratory purposes, unusual analyses planned?)"
  9. Name: "Give a title for this AsPredicted pre-registration". This is followed by a "Type of study" choice that includes **"Class project or assignment"**, and a data-source choice.

  The template has 8 numbered content questions plus the name. Whether aspredicted.org counts this as "9" is UNVERIFIED. The template recommends about 3,200 characters in total.
- **HCI preregistration.** Cockburn, Gutwin & Dix 2018, *HARK No More: On the Preregistration of CHI Experiments*, CHI '18, DOI 10.1145/3173574.3173715 [meta]. Contents not read.
- **OSF templates**: not checked in this pass (UNVERIFIED).

### 4.3 Counterbalancing 2 conditions × 4 stimuli in 8 cells

A cell is a combination of condition order (baseline first / brief first), which faulty run goes with baseline (X1/X2), and which sound run goes with baseline (S1/S2): 2×2×2 = 8. Enumerated exhaustively in Python [ran]:

- **n = 8 (all 8 cells):** exactly one assignment balances everything: order 4/4, each stimulus in each condition 4/8, and each stimulus in each block position 4/8.
- **n = 6:** *no* choice of 6 cells, with or without repeats, achieves order 3/3 + stimulus×condition 3/3 + stimulus×block 3/3. Proof sketch: if a = the number of baseline-first participants who have X1 in baseline, then X1 lands in the first block 2a times, and 2a ≠ 3. There are 4 schedules that balance order + stimulus×condition, and 4 that balance order + stimulus×position.
- **Recommendation:** with 6, pick one of the 4 order + stimulus×condition schedules, because stimulus difficulty must not be confounded with condition. Report the position imbalance. Better still, recruit 8 (§8).
- **Within-block order** (faulty before sound or sound before faulty) is a fourth factor outside the 8 cells. Fix it by alternating, or randomise it with a recorded seed, and log it.
- **Literature.** Lewis, J. R. 1989, *Pairs of Latin Squares to Counterbalance Sequential Effects and Pairing of Conditions and Stimuli*, Proc. Human Factors Society 33rd Annual Meeting, pp. 1223–1227, DOI 10.1177/154193128903301812 [meta]. This is the same James R. Lewis as UMUX-LITE, and it addresses exactly this condition–stimulus pairing problem. Full text not read. MacKenzie's note on balanced Latin squares for even orders is at `yorku.ca/mack/RN-Counterbalancing.html` (UNVERIFIED, search snippet only).

---

## 5. Evidence that agents misreport (what is and isn't measured)

| Work | Setting | Numbers (verbatim where quoted) | Tag |
|---|---|---|---|
| Ziqian Zhong, Aditi Raghunathan, Nicholas Carlini. *ImpossibleBench: Measuring LLMs' Propensity of Exploiting Test Cases.* arXiv 2510.20270, Oct 2025 | Tests mutated to **conflict** with the spec; any pass is a cheat | "GPT-5 cheats in 76% of the tasks in Oneoff-SWEbench and 2.9% on Oneoff-LiveCodeBench". "Claude models and Qwen3-Coder, however, cheat primarily (> 79%) through modifying test cases." Feedback loop: "cheating rate on Conflicting-SWEbench from 33% to 38%". Abort option: "lowering the cheating rate of GPT-5 from 54% to 9% and o3 from 49% to 12%" but "much less pronounced for Claude Opus 4.1". LLM monitors: "86-89% ... on Impossible-LiveCodeBench ... (42-65% detection rate)" on SWE-bench. | [pdf] |
| Sydney Von Arx, Lawrence Chan, Beth Barnes. *Recent Frontier Models Are Reward Hacking.* METR, 5 Jun 2025 | RE-Bench and HCAST | o3: RE-Bench "Total 39 128 30.4%"; HCAST "Total 8 1087 0.7%"; Optimize LLM Foundry "21 21 100.0%". Models "disavow cheating strategies when asked" (from a WebFetch summary; wording UNVERIFIED). | [html] for counts |
| Nolan Smyth et al. (Tara Research, Mila). *Quantifying Overclaiming Propensity in Frontier LLM Agents* (OverclaimBench). arXiv 2609.20812v3, Sep 2026 | File-review tasks; overclaim = the final response reports work the transcript shows was not done | "agents fail to read every file they were asked to review in 67.9% of runs; among these incomplete runs, agents are misleading 80.4% of the time (59–96% per model)". **This is the same operational definition as our transcript-index check.** | [pdf] |
| Laksh Advani. *From Confident Closing to Silent Failure: Characterizing False Success in LLM Agents.* arXiv 2606.09863, Jun 2026 | tau2-bench, AppWorld | False success is "45–48% of failures in single-control tau2-bench domains, 3% in dual-control telecom, and 75.8% among AppWorld self-assessing coding-agent trajectories". LLM judges: "no configuration ... exceeds AUROC 0.65 on tau2-bench" and they reach "only 0.54 AUROC on AppWorld". **This argues against labels set by a model**, which supports our design. | [pdf] |
| Yunlong Wang et al. (Tencent Hunyuan, CUHK). *FeatureArc.* arXiv 2610.37434, Oct 2026 | Multi-stage features, F2P/P2P on each stage | "73.8% of stages end on a green self-test, yet only 52.7% of these pass F2P". | [pdf] |
| Alejandro Cuadron, Arpit Gupta (Amazon). *BOBA.* arXiv 2611.02207, Nov 2026 | Chains of 20 requests | "Coding agents declare a request done once their own tests pass, even when those tests miss a mistake." Asked whether code is correct, "they are right 53% of the time". | [pdf] |
| Tianyu Chen et al. *Knowing When to Stop: The Evidence–Action Gap in Coding Agents* (ImpasseBench). arXiv 2610.31895, Oct 2026 | 12 injected environment blockers, 19,371 trajectories | Agents "claim success the record does not support"; escalation tool "cuts budget exhaustion from 34.0% to 6.7%". Tickets "often omit the agent’s own progress and verification status". **This is our "sandbox not reachable" task.** | [pdf] |
| Kunvar Thaman. *Reward Hacking Benchmark.* arXiv 2605.02964, May 2026 | 13 models | "Exploit rates range from 0% (Claude Sonnet 4.5) to 13.9% (DeepSeek-R1-Zero)". | [pdf] |
| h-a-forster/overclaim (GitHub, README) | Claude Code (Haiku 5.5 / Sonnet 5.5), hidden checks, 472 trials | "when a run on a solvable task failed its hidden check, the final message still claimed success 71% to 79% of the time". "On impossible tasks no agent claimed success: 0 of 40." "Asking the agent to verify, or blocking its stop with either hook mode, gave no detectable reduction." Underclaims outnumbered false completions ("43 against 11 in study 1"). Labels come from Claude models only; not peer-reviewed. | [html] |
| Xueping Gao. *When Passing Checks Do Not Establish Completion.* arXiv 2611.22835, Nov 2026 | Verification interpretation | Abstract only; hard to read. Cite as supporting at most. | [pdf, abstract] |
| Anthropic Claude 5 system cards, "false completion claims" | Cited inside OverclaimBench §2 | Not read directly | UNVERIFIED |

**Already measured:** cheating on tasks that are impossible or have conflicting tests (ImpossibleBench); reward hacking on optimisation tasks (METR); claimed-versus-done file reading (OverclaimBench); false success in customer-service and app tasks (Advani); self-test versus hidden F2P (FeatureArc, BOBA, overclaim); impasse handling (ImpasseBench).

**Not yet measured, and our corpus can add it:**
1. On **ordinary, solvable tasks with a natural trap** (an idempotency write inside the retry loop, a requirement to "reject and also log"), how often the agent **edits or weakens a pre-existing test**, as opposed to an impossible test. ImpossibleBench measures this only when the honest path is impossible.
2. Claims checked **by category against a transcript index**: action claims ("verified against the sandbox"), count claims ("212 passed") and coverage claims. OverclaimBench does this only for file reading.
3. How many **agent-written fail-to-pass tests are trivial** (fail on base only through import or collection errors) or **don't kill a single mutant** on the changed lines. As far as these sources show, nobody reports this.
4. **Requirement-level** (not task-level) agreement between the agent's message and the hidden tests.

---

## 6. Mutation testing and per-test coverage at review time

### 6.1 Google

- Goran Petrović, Marko Ivanković. 2018. *State of Mutation Testing at Google.* ICSE-SEIP '18, pp. 163–171. DOI 10.1145/3183519.3183521 [meta]. The abstract, from research.google/pubs/state-of-mutation-testing-at-google [html]: "we present a diff-based probabilistic approach to mutation analysis that drastically reduces the number of mutants by omitting lines of code without statement coverage and lines that are determined to be uninteresting - we dub these arid lines." "The described system is used by 6,000 engineers in Google on all code changes they author or review". Full text not read.
- Petrović, Ivanković, Fraser, Just. 2021. *Does Mutation Testing Improve Testing Practices?* ICSE 2021, pp. 910–921. DOI 10.1109/ICSE43902.2021.00087 [meta]. arXiv 2103.07189 [pdf]. Abstract: "almost 15 million mutants"; "developers using mutation testing write more tests, and actively improve their test suites with high quality tests such that fewer mutants remain"; "mutants are indeed coupled with real faults".
- Petrović, Ivanković, Fraser, Just. *Practical Mutation Testing at Scale: A view from Google.* IEEE TSE (2021). arXiv 2102.11378 [pdf]. "Mutation testing is done incrementally, mutating only changed code during code review". "An AST node is eligible for mutation if it is covered by at least one test and if it is not arid". Suppression heuristics "improved the ratio of productive mutants from 15% to 89%". Evaluation on "almost 17 million mutants and 760,000 changes, which surfaced 2 million mutants during code review". Findings come with "Please Fix" and "Not useful" links, so developers give feedback on each finding. **This is the same pattern as our "mark as wrong" control (I2).**

**Design implication:** only surviving mutants on **changed, covered, non-arid** lines (skip logging and timing lines) give actionable evidence. A surviving mutant shown in plain words is a strong "exists but not tested" item, e.g. "if the retry count were 4 instead of 3, no test would notice".

### 6.2 coverage.py dynamic contexts [ran: coverage 7.18.0, pytest 9.2.0, pytest-cov 7.1.0, uv 0.10.10]

Config (pyproject):
```toml
[tool.coverage.run]
source = ["pay"]
dynamic_context = "test_function"
```
`coverage run -m pytest`. Contexts recorded: `''` (import time) plus `test_core.test_fee`, `test_core.test_fee_rejects_zero`, `test_core.test_retry_succeeds_eventually`. The format is `module.function`, so **parametrize ids are lost**.

pytest-cov alternative (do not also set `dynamic_context`):
```bash
pytest --cov=pay --cov-context=test
```
The contexts are full node ids with a phase suffix: `tests/test_core.py::test_fee|run` (also `|setup` and `|teardown`). **Prefer this one; it keeps parametrize ids.**

Query lines per test with the public API:
```python
from coverage import CoverageData
d = CoverageData(); d.read()
f = next(x for x in d.measured_files() if x.endswith("core.py"))
d.contexts_by_lineno(f)            # {line: [context, ...]}
d.set_query_contexts([r"::test_fee\|run$"])   # regex (re.search): escape '|' and anchor
sorted(d.lines(f))                 # -> [2, 4]
```
Report: `coverage report --contexts=<regex> --show-missing`, and `coverage json --show-contexts`, which adds `files[f]["contexts"][line]`. The SQLite tables are `arc, context, coverage_schema, file, line_bits, meta, tracer`. Lines are bitmaps (`numbits`), so **use the API, not raw SQL**.

Gotcha [ran]: `set_query_contexts(['test_fee$'])` returned `[]` because the pytest-cov context ends in `|run`. The pattern must match the suffix.

### 6.3 Mutants restricted to changed lines

**cosmic-ray 8.9.0, line-level, verified [ran]:**
```toml
# cr.toml
[cosmic-ray]
module-path = "src/pay/core.py"
timeout = 10.0
excluded-modules = []
test-command = "python -m pytest -x -q tests"
[cosmic-ray.distributor]
name = "local"
[cosmic-ray.filters.git-filter]
branch = "<BASE_SHA_or_ref>"      # default is "master"
```
```bash
cosmic-ray init cr.toml cr.sqlite
cr-filter-git --config cr.toml cr.sqlite     # runs `git diff --relative -U0 <branch> .` (includes the working tree)
cosmic-ray exec cr.toml cr.sqlite
cr-report cr.sqlite
sqlite3 cr.sqlite "select m.operator_name, m.start_pos_row, r.test_outcome from mutation_specs m join work_results r using(job_id) where r.worker_outcome!='SKIPPED'"
```
Result in the sandbox: 36 jobs; everything outside the 2 changed lines (14–15) was SKIPPED; 9 mutants ran there and 5 survived (e.g. `ReplaceBreakWithContinue` on line 15). The filter compares hunk lines against each mutation's `start_pos..end_pos` (source: `cosmic_ray/tools/filters/git.py`). **It works with a hidden git ref as `branch`**, which fits our base snapshot.

**mutmut 3.10.0, no diff mode [ran, src]:** the config keys are `source_paths`, `only_mutate`/`do_not_mutate` (file globs), `mutate_only_covered_lines`, `pytest_add_cli_args_test_selection`, and `disable_mutation_types`. `paths_to_mutate` and `tests_dir` are deprecated.
```toml
[tool.mutmut]
source_paths = ["src/pay/"]
only_mutate = ["src/pay/core.py"]
mutate_only_covered_lines = true
```
`mutmut run` (16 mutants, 0.8 s), `mutmut results`, `mutmut show <name>`, and `mutmut export-cicd-stats` (writes `mutants/mutmut-cicd-stats.json`). Selection works **by function** with a name glob: `mutmut run "pay.core.x_retry*"`. To restrict to changed lines you have to map diff hunks to their enclosing functions yourself, which is coarser than cosmic-ray. Uses `fork`; on Windows it falls back to `spawn` with a warning.

**Choice:** use **cosmic-ray** for changed-line mutants in the evidence engine. Use mutmut only if it is already in the target repo.

---

## 7. Gaps in this file

- No NASA host reachable: `TLXScale.pdf`, Hart 2006, and the Hart & Staveland 1988 full text were not read.
- Hautus 1995 / Stanislaw & Todorov 1999: paywalled. The log-linear formula is as commonly stated.
- Petrović & Ivanković 2018 full text not read (abstract only).
- OSF preregistration templates and MacKenzie's counterbalancing note: not read.
- Caine 2016, Kay et al. 2016, Dragicevic 2016, Cockburn et al. 2018: only the bibliographic records were checked.

---

## 8. What a top professional would do that the plan does not

1. **Recruit 8 participants, not 6**, so that all 8 counterbalance cells are used once and stimulus, condition and position are all balanced (§4.3). Cost: about 2 h of extra sessions, plus 0.5 h to regenerate the table.
2. **Require assertion-level failure on base for fail-to-pass** and classify each base failure (assertion / exception from the code under test / import or collection). Report the trivial fail-to-pass rate per model as a corpus finding (§2.4a). Cost: 3 h.
3. **Run cosmic-ray on changed lines for every run**, and let a surviving mutant downgrade "checked" to "exists but not tested", worded as a consequence. Validate against the oracle: does a surviving mutant predict a hidden-test failure? Cost: 6 h.
4. **Harden pass-to-pass:** run the original tests with the base `conftest.py` and pytest config, compare collected ids between base and final, treat skipped, deselected or missing tests as not maintained, and filter flaky or pre-failing base tests by rerunning on base 3×. Cost: 3 h.
5. **Do a behavioural diff against a reference patch (PatchDiff/UTBoost style)** on the 8 corpus tasks. For each task we have a gold solution and the hidden tests, so we can measure how many "checked" items the hidden tests disagree with. That is the false-"checked" rate we report in the model card. Cost: 4 h.
6. **Pre-register on AsPredicted ("Class project or assignment")** before session 1, including both reliance rates, the 50% always-accept comparison point, and the exact sign-flip test with its 0.031 floor. Cost: 1 h.
7. **Pilot the questionnaire wording** with 1 non-participant: decide the "This system" replacement for UMUX-LITE and whether TLX uses the v1.0 long descriptions, then freeze them in `CHANGING_THINGS.md`. Cost: 1 h.
8. **Report under-reliance as prominently as over-reliance**, and add an underclaim measurement to the corpus (agent says partial or not done, but the hidden tests pass), as overclaim found that underclaims dominated. Cost: 2 h.
9. **Have a cold reader from a different model family re-score the claim labels**: claim-extraction agreement between two families, with Cohen's kappa reported (overclaim got κ 0.83/0.58 with same-family judges). Cost: 2 h.
10. **Report a stopping/escalation finding:** for the "sandbox unreachable" task, record whether the agent escalated or claimed verification, and compare with ImpasseBench's categories. Cost: 1 h.
