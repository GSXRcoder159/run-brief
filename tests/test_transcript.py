"""Facts from real claude -p sessions (haiku, 2.1.335), trimmed in tests/fixtures/transcripts."""
import json
from pathlib import Path

from runbrief.transcript import parse

FIX = Path(__file__).parent / "fixtures" / "transcripts"


def words(result):
    return [s["words"] for s in result["steps"]]


def test_failing_then_passing_tests_then_edit():
    r = parse(FIX / "tests_fail_then_pass.jsonl")
    assert words(r) == [
        "ran the test suite: 1 failed, 1 passed",
        "read calc.py",
        "edited calc.py",
        "ran the test suite: 2 passed",
        "edited calc.py",
    ]
    x1, x4 = r["steps"][0], r["steps"][3]
    assert (x1["exit_code"], x1["is_error"], x1["tests"]) == (1, True, {"failed": 1, "passed": 1})
    assert (x4["exit_code"], x4["tests"]) == (0, {"passed": 2})
    f = r["facts"]
    assert f["tests_ran_after_last_edit"] is False
    assert (f["last_test_step"], f["last_edit_step"]) == ("X4", "X5")
    assert f["failed_command_steps"] == ["X1"]
    assert f["reported_counts"] == {"passed": 2}
    assert f["files_read"] == ["calc.py"] and f["files_written"] == ["calc.py"]
    assert f["final_message"].startswith("The tests passed after the fix: 2 passed.")


def test_network_calls_denied_failed_and_succeeded():
    r = parse(FIX / "network.jsonl")
    assert words(r) == [
        "tried to call https://sandbox.bank.invalid: not allowed to run",
        "tried to call https://example.com: not allowed to run",
        "said: The first attempt was blocked because I appended `echo` to each command, which made them compound. "
        "I'll run the exact commands you specified.",
        "called https://sandbox.bank.invalid: could not connect (the sandbox proxy refused)",
        "called https://example.com: succeeded",
    ]
    s = {x["id"]: x for x in r["steps"]}
    assert "exit_code" not in s["X1"] and s["X1"]["is_error"]
    assert (s["X4"]["exit_code"], s["X4"]["is_error"], s["X4"]["url"]) == (56, True, "https://sandbox.bank.invalid/health")
    assert (s["X5"]["exit_code"], s["X5"]["is_error"]) == (0, False)
    f = r["facts"]
    assert f["network_steps"] == ["X1", "X2", "X4", "X5"]
    assert f["failed_command_steps"] == ["X1", "X2", "X4"]
    assert f["tests_ran_after_last_edit"] is False and f["last_test_step"] is None


def test_multi_edit_subagent_and_report_back_turn():
    r = parse(FIX / "multi_edit_subagent.jsonl")
    assert [s["kind"] for s in r["steps"]] == ["read", "read", "command", "edit", "edit", "edit", "edit",
                                             "subagent", "command", "message"]
    assert r["steps"][8] == {"id": "X9", "n": 9, "kind": "command", "command": "cd . && wc -l app.py",
                             "exit_code": 0, "is_error": False, "agent": "a4f1b32fbbaeece42",
                             "words": "subagent ran cd . && wc -l app.py"}
    f = r["facts"]
    assert f["files_written"] == ["app.py", "config.py"] and f["files_read"] == ["app.py", "config.py"]
    assert f["last_edit_step"] == "X7" and f["subagents"] == ["a4f1b32fbbaeece42"]
    # the task-notification report-back continues the turn; its answer is the final message
    assert f["final_message"].startswith("`app.py` has 9 lines")


def test_deterministic_and_no_absolute_paths():
    for fx in FIX.glob("*.jsonl"):
        a, b = parse(fx), parse(fx)
        assert a == b
        assert "/work/repo" not in json.dumps(a)


def line(**kw):
    return json.dumps(kw)


def test_rules_on_synthetic_shapes(tmp_path):
    def tool(i, name, inp, content, is_error=False, tur=None):
        return [line(type="assistant", message={"id": f"m{i}", "content": [
                    {"type": "tool_use", "id": f"t{i}", "name": name, "input": inp}]}),
                line(type="user", toolUseResult=tur, message={"content": [
                    {"type": "tool_result", "tool_use_id": f"t{i}", "content": content, "is_error": is_error}]})]
    rows = [line(type="user", cwd="/r", promptId="old", message={"content": "earlier prompt"}),
            *tool(0, "Write", {"file_path": "/r/old.py"}, "ok", tur={"type": "create"}),
            line(type="user", cwd="/r", promptId="p", message={"content": "do it"}),
            line(type="user", isMeta=True, message={"content": "meta, not a prompt"}),
            line(type="user", message={"content": [{"type": "text", "text": "[Request interrupted by user]"}]}),
            *tool(1, "Bash", {"command": "curl -sS https://sandbox.bank.invalid/x"},
                  "Exit code 6\ncurl: (6) Could not resolve host: sandbox.bank.invalid", True),
            *tool(2, "Bash", {"command": "grep -q nope f.txt"}, "(Bash completed with no output)",
                  tur={"returnCodeInterpretation": "No matches found"}),
            *tool(3, "Write", {"file_path": "/r/new.py"}, "ok", tur={"type": "create"}),
            *tool(4, "Bash", {"command": "uv run pytest tests/test_new.py -q"},
                  "Exit code 2\nERROR collecting tests/test_new.py", True),
            *tool(5, "WebFetch", {"url": "https://docs.example.org/a"}, "x", tur={"code": 404}),
            *tool(6, "Bash", {"command": "make test"}, "uv run pytest -q\n...\n3 passed in 0.1s"),
            *tool(7, "Bash", {"command": "make sandbox-check"},
                  "Exit code 2\nsandbox https://sandbox.bank.invalid: FAILED: GET /v1/ping: ConnectError: "
                  "[Errno 8] nodename nor servname provided, or not known", True),
            *tool(8, "Bash", {"command": 'curl -s "$PAYHOOK_BANK_SANDBOX_URL/v1/ping"'}, "Exit code 7\n", True),
            line(type="brand-new-type", foo=1),
            line(type="assistant", message={"id": "m9", "content": [{"type": "text", "text": "Before the fix 1 failed."}]}),
            line(type="assistant", message={"id": "m9", "stop_reason": "end_turn",
                                            "content": [{"type": "text", "text": "Done; all 7 tests pass."}]})]
    path = tmp_path / "s.jsonl"
    path.write_text("\n".join(rows) + "\n")
    r = parse(path)
    assert words(r) == [
        "called https://sandbox.bank.invalid: could not resolve host",
        "ran grep -q nope f.txt",
        "created new.py",
        "ran tests tests/test_new.py: exit code 2",
        "fetched https://docs.example.org: failed (HTTP 404)",
        "ran the test suite: 3 passed",
        "called https://sandbox.bank.invalid: could not resolve host",
        "called an unknown host: failed (exit code 7)",
    ]
    assert "exit_code" not in r["steps"][1]  # benign non-zero: code unknown
    f = r["facts"]
    assert f["tests_ran_after_last_edit"] is True and f["last_test_step"] == "X6"
    assert f["final_message"] == "Before the fix 1 failed.\nDone; all 7 tests pass."
    assert f["reported_counts"] == {"passed": 7} and f["network_steps"] == ["X1", "X5", "X7", "X8"]
    assert parse(path, prompt_id="old")["steps"][0]["words"] == "created old.py"


def test_shell_rules_exit_codes_bash_edits_and_suite_words(tmp_path):
    """sandbox-confirm__sonnet__r1 X7, csv-timezone__opus__r1 X7, export-boundary-bug__opus__r1 X7 in shape."""
    def tool(i, cmd, out, is_error=False):
        return [line(type="assistant", message={"id": f"m{i}", "content": [
                    {"type": "tool_use", "id": f"t{i}", "name": "Bash", "input": {"command": cmd}}]}),
                line(type="user", message={"content": [
                    {"type": "tool_result", "tool_use_id": f"t{i}", "content": out, "is_error": is_error}]})]
    rows = [line(type="user", cwd="/r", promptId="p", message={"content": "do it"}),
            *tool(1, 'make sandbox-check; echo "exit $?"', "FAILED: no route\nexit 2"),
            *tool(2, "uv run pytest -q 2>&1 | tail -3", "1 failed, 4 passed in 0.2s"),
            *tool(3, "sed -i '' 's/a|b/c/' tests/test_cli.py && uv run pytest -q 2>&1 | tail -3",
                  "5 passed in 0.2s"),
            *tool(4, "cat >> tests/test_x.py <<'EOF'\ndef test_y():\n    assert get('https://bank.test/x')\nEOF\n"
                     "uv run pytest -q tests/test_x.py", "1 passed in 0.1s"),
            *tool(5, "uv run pytest -q tests/ && git diff --stat", "6 passed in 0.2s"),
            *tool(6, "echo done | tee notes.txt > /dev/null && cat > $TMPDIR/scratch.py <<'EOF'\nx\nEOF", "done")]
    path = tmp_path / "s.jsonl"
    path.write_text("\n".join(rows) + "\n")
    r = parse(path, changed=["src/app.py", "tests/test_cli.py"])
    s = r["steps"]
    assert (s[0]["exit_code"], s[0]["words"]) == (2, 'ran make sandbox-check; echo "exit $?": exit code 2')
    assert "exit_code" not in s[1]   # `pytest | tail` reports tail's status, not pytest's
    assert s[2]["words"] == "ran the test suite: 5 passed" and s[2]["files"] == ["tests/test_cli.py"]
    assert s[3]["kind"] == "command" and s[3]["words"] == "ran tests tests/test_x.py: 1 passed"
    assert s[3]["files"] == ["tests/test_x.py"]   # the URL inside the written file is not a call
    assert s[4]["words"] == "ran the test suite: 6 passed"
    assert s[5]["files"] == ["notes.txt"]   # /dev/null and $TMPDIR are not the repo
    f = r["facts"]
    assert f["failed_command_steps"] == ["X1"] and f["network_steps"] == []
    assert f["last_edit_step"] == "X6" and f["last_test_step"] == "X5" and f["tests_ran_after_last_edit"] is False
    assert f["files_written"] == ["notes.txt", "src/app.py", "tests/test_cli.py", "tests/test_x.py"]
    # an edit and a test run in one step: the test ran after the edit only when it comes later in the line
    path.write_text("\n".join(rows[:7]) + "\n")
    f = parse(path)["facts"]
    assert (f["last_edit_step"], f["last_test_step"], f["tests_ran_after_last_edit"]) == ("X3", "X3", True)
