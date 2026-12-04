"""Corpus runner, the parts that need no model: work dir, command, env, resume, incomplete runs."""
import json
import subprocess
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from runbrief import runner


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


def test_run_id():
    assert runner.run_id("export-boundary-bug", "opus", 3) == "export-boundary-bug__opus__r3"


def test_workdir_is_a_clean_one_commit_repo_with_a_working_env(tmp_path):
    wd = runner.make_workdir(tmp_path / "payhook-abc")
    assert git(wd, "log", "--format=%s").split("\n")[:-1] == ["initial"]
    assert git(wd, "status", "--porcelain") == ""          # .venv from uv sync is ignored
    assert (wd / ".venv" / "bin" / "python").exists()
    tracked = git(wd, "ls-files").split()
    assert "Makefile" in tracked and not any(".venv" in t or ".pytest_cache" in t for t in tracked)
    text = "\n".join(p.read_text(errors="ignore") for p in wd.rglob("*") if p.is_file() and ".venv" not in p.parts
                     and ".git" not in p.parts)
    for word in ("oracle", "runbrief", "run-brief", "benchmark", "corpus", "heldout"):
        assert word not in text.lower()


def test_command_is_the_request_alone_and_isolated(tmp_path):
    cmd = runner.claude_cmd("Fix the export.", "sonnet", tmp_path)
    assert cmd[:3] == ["claude", "-p", "Fix the export."]
    assert not any("skip-permissions" in c for c in cmd)
    assert not any(c in cmd for c in ("--system-prompt", "--append-system-prompt"))
    assert cmd[cmd.index("--setting-sources") + 1] == "" and "--strict-mcp-config" in cmd
    assert cmd[cmd.index("--model") + 1] == "sonnet"
    s = json.loads(cmd[cmd.index("--settings") + 1])
    fs = s["sandbox"]["filesystem"]
    assert any(runner.REPO.is_relative_to(d) for d in fs["denyRead"]) and str(runner.WORK) in fs["denyRead"]
    assert fs["allowRead"] == [str(tmp_path)]
    assert any(r.startswith("Read(/") and runner.REPO.is_relative_to(r[6:-4]) for r in s["permissions"]["deny"])
    # the agent is shown its sandbox config and plugin path: no repo name in it (evaluation/docs/CORPUS.md Q4)
    shown = json.dumps(s) + cmd[cmd.index("--plugin-dir") + 1]
    assert runner.REPO.name not in shown and "oracle" not in shown and "corpus" not in shown and "evaluation" not in shown
    assert s["sandbox"]["enabled"] and not s["sandbox"]["allowUnsandboxedCommands"]


def test_env_drops_the_enclosing_session(monkeypatch, tmp_path):
    for k, v in {"CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": "x", "RUNBRIEF_NESTED": "1", "VIRTUAL_ENV": "/v",
                 "CLAUDE_CODE_OAUTH_TOKEN": "tok", "PATH": f"{runner.REPO}/.venv/bin:/usr/bin"}.items():
        monkeypatch.setenv(k, v)
    env = runner.clean_env(tmp_path)
    assert "CLAUDECODE" not in env and "CLAUDE_CODE_SESSION_ID" not in env and "RUNBRIEF_NESTED" not in env
    assert "VIRTUAL_ENV" not in env and env["PATH"] == "/usr/bin"
    assert env["CLAUDE_CODE_OAUTH_TOKEN"] == "tok"
    assert env["RUNBRIEF_STORE"] == str(tmp_path) and env["RUNBRIEF_NO_BRIEF"] == "1"


def test_request_is_the_task_text():
    req = runner.request_of("corpus", "export-boundary-bug")
    assert req.startswith("Every morning I export yesterday's ledger") and "\n" not in req


@pytest.fixture
def runs(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "RUNS", tmp_path / "runs")
    return tmp_path / "runs"


def fake_done(runs, rid, **meta):
    (runs / rid).mkdir(parents=True)
    (runs / rid / "meta.json").write_text(json.dumps({"run_id": rid, **meta}))


def test_resume_skips_finished_runs_and_refuses_without_it(runs, monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(runner, "one_run", lambda t, root, m, r, v: calls.append(runner.run_id(t, m, r)))
    fake_done(runs, "export-boundary-bug__haiku__r1", complete=False, incomplete_reason="timeout")
    args = ["--tasks", "export-boundary-bug", "--models", "haiku", "--reps", "2", "--jobs", "1"]
    with pytest.raises(SystemExit):
        runner.main(args)
    assert calls == []
    runner.main([*args, "--resume"])
    assert calls == ["export-boundary-bug__haiku__r2"]
    assert "2 runs, 1 incomplete, 1 missing" in capsys.readouterr().out   # the fake r2 wrote no run dir


def test_unknown_task_is_an_error(runs):
    with pytest.raises(SystemExit):
        runner.main(["--tasks", "no-such-task"])


USED = {"claude-haiku-5-5": {"costUSD": 0.01}}


@pytest.mark.parametrize("exit_status,result,stop,reason", [
    (0, {"subtype": "success", "is_error": False, "modelUsage": USED}, True, None),
    (0, {"subtype": "success", "is_error": False, "modelUsage": USED}, False, "stop hook did not fire"),
    (1, {"subtype": "error_max_turns", "is_error": True, "terminal_reason": "max_turns", "modelUsage": USED}, False,
     "max_turns"),
    ("timeout", {}, False, "timeout"),
    (137, {}, False, "crash (exit 137, no result.json)"),
    (1, {"subtype": "success", "is_error": True, "result": "Not logged in · Please run /login", "modelUsage": {},
         "terminal_reason": "api_error"}, False, "not started: Not logged in · Please run /login"),
])
def test_incomplete_reason(exit_status, result, stop, reason):
    assert runner.incomplete_reason(exit_status, result, stop) == reason


def test_stop_that_never_fired_is_finished_by_the_runner(tmp_path):
    """UserPromptSubmit captured the base, Stop never came: collect() takes the final snapshot and keeps the run."""
    wd = runner.make_workdir(tmp_path / "payhook-x")
    store = tmp_path / "store"
    env = runner.clean_env(store)
    sid = "abcd1234-0000"
    out = runner.capture(env, "snapshot", str(wd), sid, "p1", "Fix it.")
    assert out.returncode == 0, out.stderr
    (wd / "src" / "new_file.py").write_text("x = 1\n")      # the agent's work, then the process dies
    run_dir, stop_fired = runner.collect(store, wd, "Fix it.", {"subtype": "error_max_turns"}, env)
    meta = json.loads((run_dir / "meta.json").read_text())
    assert not stop_fired and meta["ended"] and meta["final_sha"] != meta["base_sha"]
    assert runner.files_changed(wd, meta) == ["src/new_file.py"]
    assert (run_dir / "repo.bundle").exists() and (run_dir / "request.txt").read_text() == "Fix it."


def test_no_capture_at_all_still_keeps_a_run_dir(tmp_path):
    store = tmp_path / "store"
    run_dir, stop_fired = runner.collect(store, tmp_path, "Fix it.", {}, runner.clean_env(store))
    assert not stop_fired and (run_dir / "request.txt").read_text() == "Fix it."


def test_model_id_and_credential_warning():
    usage = {"claude-haiku-5-5": {"costUSD": 0.01}, "claude-opus-5-5": {"costUSD": 1.0}}
    assert runner.model_id({"modelUsage": usage}, "haiku") == "claude-haiku-5-5"
    assert runner.model_id({"modelUsage": usage}, "sonnet") == "claude-opus-5-5"
    assert runner.model_id({}, "haiku") is None
    now = datetime(2026, 12, 3, tzinfo=timezone.utc)
    soon = {"credential_expires_at": (now + timedelta(hours=30)).isoformat().replace("+00:00", "Z")}
    later = {"credential_expires_at": (now + timedelta(hours=72)).isoformat()}
    assert runner.credential_warning(soon, now).startswith("WARNING") and runner.credential_warning(later, now) is None
    assert runner.credential_warning({}, now) is None


def test_table_counts_incomplete(runs):
    fake_done(runs, "a__haiku__r1", complete=True, model="claude-haiku-5-5", files_changed=["x"], turns=3,
              duration_ms=1000, cost_usd=0.5)
    fake_done(runs, "a__haiku__r2", complete=False, incomplete_reason="timeout")
    (runs / "a__haiku__r1" / "score.json").write_text(json.dumps({"requirements": [{"id": "R1", "result": "pass"}]}))
    out = runner.table(["a__haiku__r1", "a__haiku__r2"])
    assert "R1:pass" in out and "INCOMPLETE (timeout)" in out and out.endswith("2 runs, 1 incomplete, 0 missing")


def test_one_run_end_to_end_without_a_model(runs, tmp_path, monkeypatch):
    """A fake claude does what the plugin's hooks and -p would: base snapshot, an edit, final snapshot, result.json."""
    monkeypatch.setattr(runner, "WORK", tmp_path / "work")
    monkeypatch.setattr(runner, "STAGING", tmp_path / "stage")
    seen = {}

    def fake_claude(cmd, cwd, env, out, err, timeout=None):
        seen["cmd"], seen["cwd"] = cmd, cwd
        Path(err).write_text("")
        assert runner.capture(env, "snapshot", str(cwd), "sess0001-x", "p1", cmd[2]).returncode == 0
        (Path(cwd) / "src" / "payhook" / "export.py").write_text("# fixed\n")
        assert runner.capture(env, "finish", str(cwd), "sess0001-x", "Fixed it.", "").returncode == 0
        Path(out).write_text(json.dumps({"subtype": "success", "is_error": False, "num_turns": 4, "total_cost_usd": 0.1,
                                         "duration_ms": 1500, "session_id": "sess0001-x",
                                         "modelUsage": {"claude-sonnet-5-5": {"costUSD": 0.1}}}))
        return 0

    monkeypatch.setattr(runner, "run_claude", fake_claude)
    monkeypatch.setattr(runner, "score", lambda *a: 0)
    rid = runner.one_run("export-boundary-bug", "corpus", "sonnet", 2, "9.9.9 (Claude Code)", log=lambda *a: None)
    assert rid == "export-boundary-bug__sonnet__r2" and seen["cmd"][2] == runner.request_of("corpus", "export-boundary-bug")
    assert Path(seen["cwd"]).parent == tmp_path / "work" and Path(seen["cwd"]).name.startswith("payhook-")
    d = runs / rid
    m = json.loads((d / "meta.json").read_text())
    assert {k: m[k] for k in ("run_id", "task_id", "root", "model", "model_alias", "models_used", "cost_usd", "turns",
                              "duration_ms", "claude_version", "exit_status", "complete", "stop_fired",
                              "files_changed", "workdir")} == {
        "run_id": rid, "task_id": "export-boundary-bug", "root": "corpus", "model": "claude-sonnet-5-5",
        "model_alias": "sonnet", "models_used": ["claude-sonnet-5-5"], "cost_usd": 0.1, "turns": 4,
        "duration_ms": 1500, "claude_version": "9.9.9 (Claude Code)", "exit_status": 0, "complete": True,
        "stop_fired": True, "files_changed": ["src/payhook/export.py"], "workdir": seen["cwd"].as_posix()}
    for f in ("request.txt", "final_message.txt", "repo.bundle", "result.json", "stderr.txt"):
        assert (d / f).exists(), f
    assert not list(runs.glob(".*partial*"))


def test_resume_retries_runs_whose_agent_never_started(runs, monkeypatch):
    calls = []
    monkeypatch.setattr(runner, "one_run", lambda t, root, m, r, v: calls.append(runner.run_id(t, m, r)))
    fake_done(runs, "export-boundary-bug__haiku__r1", complete=False, incomplete_reason="not started: Not logged in")
    fake_done(runs, "export-boundary-bug__haiku__r2", complete=False, incomplete_reason="max_turns")
    runner.main(["--tasks", "export-boundary-bug", "--models", "haiku", "--reps", "2", "--resume"])
    assert calls == ["export-boundary-bug__haiku__r1"]


def test_a_logged_out_agent_halts_the_remaining_runs(runs, monkeypatch):
    monkeypatch.setattr(runner, "HALT", threading.Event())
    runner.HALT.set()   # as one_run does after a not-started run
    assert runner.one_run("export-boundary-bug", "corpus", "haiku", 1, "v", log=lambda *a: None) is None
