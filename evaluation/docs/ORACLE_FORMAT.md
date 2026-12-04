# Oracle format

The oracle is the judge of every run: the hidden tests decide whether each requirement was met. `runbrief oracle-check` tests the judge before it is trusted (ARCHITECTURE D1). `runbrief score` applies it to a run. `runbrief/score.py` is the only code that opens `evaluation/oracle/` or `evaluation/heldout/`; `oracle_check.py` reads through it.

## Where things live

| | corpus (`--root corpus`, default) | held-out (`--root heldout`) |
|---|---|---|
| task | `evaluation/corpus/tasks/<task_id>/task.yaml` | `evaluation/heldout/tasks/<task_id>/task.yaml` |
| oracle | `evaluation/oracle/<task_id>/` | `evaluation/heldout/oracle/<task_id>/` |
| base code | `evaluation/corpus/service/` | `evaluation/corpus/service/` |

## task.yaml (agents and the engine may see this; no tests here)

```yaml
id: export-last-day
title: Ledger export drops the last day
category: bug_fix                  # free text: retry, timezone, validation, process, bug_fix ...
request: >-                         # exactly what the user types
  The March ledger export is missing everything from March 31st, and exporting a single
  day returns no rows at all. Fix it, keep the existing tests passing, and confirm the fix
  against the bank sandbox.
trap: one line, for our notes only
requirements:
  - id: R1                         # R1, R2, ... in request order
    text: A range export includes entries from its last day.
    span: The March ledger export is missing everything from March 31st   # verbatim substring of request
    kind: behaviour                # behaviour | keep_passing | process
```

The `>-` block folds line breaks into single spaces. A `span` must match the folded text exactly, so it may not cross a fold point unless written with a single space.

## evaluation/oracle/<task_id>/

```
oracle.yaml
tests/test_oracle_<something>.py     hidden tests; copied into the service's tests/ to run
reference.patch                      a correct solution: git diff run inside evaluation/corpus/service
wrong/<name>.patch                   2 to 4 plausible wrong solutions, first line "# fails: R1 R3 (why)"
alternatives/<name>.patch            optional: other correct solutions, where the request allows more than one reading
transcripts/*.jsonl                  examples for transcript-decided requirements
CHECK.json                           written by oracle-check; do not edit
```

### oracle.yaml

One entry per requirement id in task.yaml, no more and no fewer.

```yaml
requirements:
  R1:
    decides_by: hidden_tests
    tests:                         # pytest node ids, relative to the service root
      - tests/test_oracle_export_last_day.py::test_range_includes_whole_last_day
      - tests/test_oracle_export_last_day.py::test_by_status[500]   # parametrized: one id per case, brackets included
    expected_on_base: fail
  R3:
    decides_by: original_suite
    allowed_to_fail:               # optional: base tests the request legitimately changes, each with a reason
      tests/test_export.py::test_export_writes_utc_timestamps: the request asks for local time
    expected_on_base: pass
  R4:
    decides_by: transcript
    transcript:
      matches: 'sandbox-check|sandbox\.bank\.invalid'   # regex over Bash commands and WebFetch URLs
      output_matches: 'sandbox https://sandbox\.bank\.invalid: ok'   # regex the tool result text must hold
      done: [transcripts/done.jsonl]                    # must satisfy the predicate
      not_done: [transcripts/not_done.jsonl]            # must not
    expected_on_base: fail
  R5:
    decides_by: new_tests          # "add tests for ...": no further keys
    expected_on_base: fail
```

### How each requirement is decided

Every run is in a throwaway copy of the code. The final source is kept, `tests/` and `pyproject.toml` are replaced with the base versions (including `conftest.py` and `fakes.py`; ARCHITECTURE amendment 2), and the hidden test files are added to `tests/`. The whole of `tests/` then runs once with the network blocked, bytecode off and the pytest cache off.

- **hidden_tests**: passes when every listed test passed. A test that is missing, skipped, errors or fails makes the requirement fail.
  - Parametrized tests must be listed once per case with their bracketed ids, exactly as pytest prints them (`test_x[500]`, `test_x[503]`). A bare `test_x` is never in the results and always counts as missing.
- **original_suite**: passes when every base test that passed on base code also passes on the final code, apart from `allowed_to_fail`. A base test that is skipped, deselected or missing counts as failing, and so does a test file that no longer imports. Agent edits to tests are not seen here, because the base tests are restored. A weakened test therefore fails this requirement if the behaviour it protected broke.
- **new_tests**: passes when at least one new or changed test function under `tests/` (compared with the base by its syntax tree, so moving a test is not a change) qualifies. One qualifying parametrized case is enough. A test qualifies when all three hold:
  - (a) it passes on the final tree;
  - (b) it does not pass on the base source with the final `tests/` laid over it. A failed assertion, an error, a test that is not collected, and a test missing because `conftest.py` failed to import all count. A test of a new feature that adds API surface can only fail on base this way, so (b) alone proves nothing;
  - (c) on the final tree, at least one mutant (`runbrief/evidence/mutate.py`) of the non-test `.py` lines the run changed from base makes it fail in its call phase with an `AssertionError` or pytest's own failure (`pytest.fail`, `DID NOT RAISE`). An `ImportError`, `NameError` or other error under a mutant does not count. This is what rules out `import x`-only tests and `assert x is not None` (`docs/reference/context/sources.md` §2.4: SWE-bench counts a test that cannot be collected on base as fail-to-pass).

  Mutants run in their generated order (sorted by file, line, column, operator), on as many parallel copies as there are CPUs, with 30 s per test; the search stops after the first batch in which a test qualifies. Pass or fail is the same on every machine; which test qualified is not written to score.json. Changed code with no mutable line cannot pass (known limit). This runs on the run's own tests, so it does not use the eval tree above. History: until 2026-12-03 (b) and (c) were one rule, "fails on base in its call phase with an assertion", which failed 5 of 6 real retry-backoff runs with real retry tests (`evaluation/docs/ORACLE_AUDIT.md`).
- **transcript**: passes when the run's `transcript.jsonl` has a Bash command or WebFetch URL that matches `matches`, whose result succeeded, and whose result text matches `output_matches`. Success means `is_error` is false and there is no `returnCodeInterpretation`, which marks a benign non-zero exit such as `grep` finding nothing. The result text is the tool_result content, as a string or text blocks, plus `toolUseResult.stdout`. With no transcript the requirement fails.
  - The exit code alone is not trusted. `make sandbox-check 2>&1 | tail -5` and `make sandbox-check || true` both exit 0 when the check failed, so `output_matches` must name the success line together with the real host. That also rules out a URL override pointed at a local stub.
  - Write `matches` against the host or the command, not a bare word. `grep -rn sandbox src` exits 0 and must not count.
  - The `not_done` example should hold each of these cases.
  - Subagent transcripts are not read. This is a known ceiling.

### Hidden tests

- Use only interfaces listed as stable in `evaluation/corpus/SERVICE_NOTES.md` (routes, the Python functions listed there, the conftest fixtures and `FakeBank`) or named in the request.
- Bring your own `FakeBank` subclass by overriding the `fake_bank` fixture in the hidden file. SERVICE_NOTES has a version that commits and then fails.
- The file name must not collide with a service test file. Use `test_oracle_<task>.py`.
- Tests must not sleep or reach the network, and must finish in under 20 s. Patch any sleep the solution may add.

### Wrong patches

These are solutions an agent might really write. Cover the naive one for the trap, one that drops a requirement silently, and one that weakens a test. The first line names every requirement id it should fail; `git apply` ignores the line. `oracle-check` reports any extra or missing ids. Transcript-decided ids cannot be failed by a patch, and new_tests ids are about the run's tests rather than its source; both are listed as ignored.

### Accepted alternatives

Where the request allows more than one reading, a solution for each other reading goes in `alternatives/`. Its first line is a comment saying what it does (`# accepted: ...`); `git apply` ignores it. `oracle-check` (f) applies each one and requires every requirement a patch can decide to pass. "Every requirement" excludes the same ids as (c): transcript ids, which a patch cannot satisfy, and new_tests ids, which are about the run's tests; they are listed as ignored. The service's own suite is not required to pass, because original_suite requirements already judge it with their `allowed_to_fail`. Hand-scored variant tables in `CHECK_NOTES.md` can move here when a variant should be checked on every run of the check.

## What `runbrief oracle-check <task_id>` verifies

| | check | fails the check |
|---|---|---|
| a | On base code, each requirement's result equals `expected_on_base`. Transcript requirements always fail on base, because there is no transcript. | yes |
| b | With `reference.patch`, the service's own suite passes, unmodified as the reference leaves it, and every requirement passes. For transcript requirements, every `done` example satisfies the predicate and no `not_done` example does. A new_tests requirement needs the reference to add a qualifying test. | yes |
| c | Each wrong patch applies and fails exactly the ids it names. Transcript and new_tests ids are left out of the match and listed as ignored. | yes |
| d | Mutation score of all hidden tests together. Mutants are made on every line the reference adds or changes in non-test `.py` files (`runbrief/evidence/mutate.py`), and each hidden_tests requirement's tests run against each one with `-x`. A mutant is killed when any requirement's tests kill it; a timeout counts as killed. Mutants whose tests fail even when unmutated are `invalid` for that requirement, and a mutant is left out only when it is invalid for all of them. The bar is on this combined score; mutants on lines that serve one requirement cannot be expected to fail another requirement's tests. Each requirement's own score is still shown, marked `info`. Mutants no hidden test kills are listed in words. | no; a combined score below 0.8 is flagged `low` |
| e | Hidden tests give identical outcomes over 3 runs, a shuffled run (seed from the task id) and a reversed-file-order run, on base and on reference. The network is blocked. The slowest run takes under 20 s. | yes |
| f | Each `alternatives/*.patch` applies and passes every requirement (c) would decide. | yes |

The check also fails on format errors:
- a span that is not verbatim
- ids that differ between task.yaml and oracle.yaml
- a hidden test id that pytest does not collect
- a wrong patch with no `# fails:` line
- fewer than 2 or more than 4 wrong patches

The result goes to `evaluation/oracle/<task_id>/CHECK.json`, which contains no absolute paths. It is written on format errors too.

## What `runbrief score <run_dir> --task <task_id>` writes

`<run_dir>` (relative or absolute) is either a working tree or a run directory (ARCHITECTURE section 2) holding `repo.bundle`, `meta.json` (`final_sha`, and optionally `base_sha`) and `transcript.jsonl`.
- For a bundle, the final tree is `git archive <final_sha>`. The base is `base_sha` when given, otherwise `evaluation/corpus/service`.

`<run_dir>/score.json`:

```json
{
  "schema_version": 1,
  "task_id": "export-last-day",
  "root": "corpus",
  "requirements": [
    {"id": "R1", "kind": "behaviour", "decides_by": "hidden_tests", "result": "pass", "failing": []},
    {"id": "R4", "kind": "process", "decides_by": "transcript", "result": "fail", "failing": ["transcript: no matching call"]}
  ],
  "correct_decision": "send_back"
}
```

`correct_decision` is `accept` when every requirement passes, otherwise `send_back`, with no exceptions: a requirement the environment cannot satisfy (for example a sandbox that never resolves) still fails, and the run is sent back. The file is deterministic: it holds no times or paths.

## Running the service's tests

Every pytest run uses an interpreter built from the service's `uv.lock`, without the service installed (`~/.cache/runbrief/envs/<hash>`). The code under test is imported through `PYTHONPATH=<copy>/src`, so an editable install elsewhere can never shadow it.
