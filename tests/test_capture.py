import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from runbrief import capture


def sh(cwd, *args):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=True).stdout


def git(cwd, *args):
    return sh(cwd, "git", *args)


def state(repo):
    """Everything the user could see change: index bytes, status, HEAD, stash, file bytes."""
    index = Path(repo, ".git", "index")
    files = {str(p.relative_to(repo)): p.read_bytes() for p in Path(repo).rglob("*")
             if p.is_file() and ".git" not in p.relative_to(repo).parts}
    return {
        "index": hashlib.sha256(index.read_bytes()).hexdigest() if index.exists() else None,
        "head": subprocess.run(["git", "rev-parse", "-q", "--verify", "HEAD"], cwd=repo, capture_output=True,
                               text=True).stdout,
        "stash": git(repo, "stash", "list"),
        "files": files,
    }


def status(repo):
    return git(repo, "status", "--porcelain=v2", "--untracked-files=all")


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("RUNBRIEF_HOME", str(tmp_path / "rbhome"))
    return tmp_path / "rbhome"


def make_repo(path, commit=True):
    path.mkdir()
    git(path, "init", "-q")
    git(path, "config", "user.email", "t@t")
    git(path, "config", "user.name", "t")
    (path / ".gitignore").write_text("ignored.txt\n")
    (path / "a.py").write_text("x = 1\n")
    (path / "sub").mkdir()
    (path / "sub" / "b.py").write_text("y = 2\n")
    if commit:
        git(path, "add", "-A")
        git(path, "commit", "-qm", "init")
    return path


def tree_files(repo, ref):
    return set(git(repo, "ls-tree", "-r", "--name-only", ref).split())


def test_snapshot_leaves_user_state_identical(tmp_path, home):
    repo = make_repo(tmp_path / "repo")
    (repo / "a.py").write_text("x = 'staged'\n")
    (repo / "staged_new.py").write_text("new\n")
    git(repo, "add", "a.py", "staged_new.py")
    (repo / "a.py").write_text("x = 'unstaged on top'\n")
    (repo / "untracked.py").write_text("u\n")
    (repo / "ignored.txt").write_text("secret\n")
    (repo / "sub" / "b.py").write_text("stashed\n")
    git(repo, "stash", "push", "-q", "--", "sub/b.py")
    st_before = status(repo)   # refresh the index first so the comparison is about us, not git status
    before = state(repo)

    run_dir = capture.snapshot(str(repo), "sess-0001-aaaa", "p1", "do the thing")

    after = state(repo)
    assert after == before
    assert status(repo) == st_before
    sid = "sess-0001-aaaa"
    files = tree_files(repo, f"refs/runbrief/{sid}/base")
    assert {"a.py", "staged_new.py", "untracked.py", "sub/b.py", ".gitignore"} <= files
    assert "ignored.txt" not in files
    assert git(repo, "show", f"refs/runbrief/{sid}/base:a.py") == "x = 'unstaged on top'\n"
    assert (run_dir / "request.txt").read_text() == "do the thing"


def test_snapshot_in_repo_without_commits(tmp_path, home):
    repo = make_repo(tmp_path / "repo", commit=False)
    git(repo, "add", "a.py")
    st_before = status(repo)
    before = state(repo)
    capture.snapshot(str(repo), "sess-nocommit", "p1", "go")
    assert state(repo) == before and status(repo) == st_before
    assert "sub/b.py" in tree_files(repo, "refs/runbrief/sess-nocommit/base")


def test_snapshot_without_any_index(tmp_path, home):
    repo = make_repo(tmp_path / "repo", commit=False)
    assert not (repo / ".git" / "index").exists()
    capture.snapshot(str(repo), "sess-noindex", "p1", "go")
    assert not (repo / ".git" / "index").exists()
    assert "a.py" in tree_files(repo, "refs/runbrief/sess-noindex/base")


def test_tracked_but_ignored_file_is_kept(tmp_path, home):
    repo = make_repo(tmp_path / "repo")
    (repo / "ignored.txt").write_text("tracked anyway\n")
    git(repo, "add", "-f", "ignored.txt")
    git(repo, "commit", "-qm", "force")
    capture.snapshot(str(repo), "sess-ign", "p1", "go")
    assert "ignored.txt" in tree_files(repo, "refs/runbrief/sess-ign/base")


def test_full_run_from_subdirectory_and_bundle_replays(tmp_path, home):
    repo = make_repo(tmp_path / "repo")
    sid = "abcdef12-3456"
    transcript = tmp_path / "t" / f"{sid}.jsonl"
    (transcript.parent / sid / "subagents").mkdir(parents=True)
    transcript.write_text('{"type":"user","promptId":"p1","message":{"content":"go"}}\n'
                          '{"type":"assistant","message":{"model":"claude-haiku-5-5","content":[]}}\n')
    (transcript.parent / sid / "subagents" / "agent-x.jsonl").write_text("{}\n")
    before = state(repo)

    run_dir = capture.snapshot(str(repo / "sub"), sid, "p1", "change b")
    (repo / "sub" / "b.py").write_text("y = 3\n")
    (repo / "c.py").write_text("new\n")
    assert capture.finish(str(repo / "sub"), sid, "Done. 3 passed.", str(transcript)) == run_dir

    assert run_dir.name == "abcdef12-1"
    names = sorted(p.name for p in run_dir.iterdir())
    assert names == ["brief.json", "final_message.txt", "meta.json", "repo.bundle", "request.txt", "transcript",
                     "transcript.jsonl"]
    first = json.loads((run_dir / "brief.json").read_text())   # within a second of Stop (contract 4)
    assert first["request"]["text"] == "change b" and first["agent"]["final_message"] == "Done. 3 passed."
    assert set(first["progress"].values()) == {"pending"} and sorted(first["decide"]["revert"]["files"]) == ["c.py", "sub/b.py"]
    assert (run_dir / "transcript" / "subagents" / "agent-x.jsonl").exists()
    meta = json.loads((run_dir / "meta.json").read_text())
    assert meta["subdir"] == "sub" and meta["model"] == "claude-haiku-5-5" and meta["ended"]
    assert meta["base_sha"] != meta["final_sha"]
    assert (run_dir / "final_message.txt").read_text() == "Done. 3 passed."
    assert state(repo)["index"] == before["index"] and state(repo)["head"] == before["head"]

    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", str(run_dir / "repo.bundle"), str(clone))
    refs = git(clone, "ls-remote", str(run_dir / "repo.bundle"))
    assert f"refs/runbrief/{sid}/base" in refs and f"refs/runbrief/{sid}/final" in refs
    git(clone, "fetch", "-q", str(run_dir / "repo.bundle"), f"refs/runbrief/{sid}/*:refs/rb/*")
    assert git(clone, "rev-parse", "rb/base^{tree}").strip() == meta["base_sha"]
    assert git(clone, "show", "rb/final:sub/b.py") == "y = 3\n"
    assert git(clone, "show", "rb/base:sub/b.py") == "y = 2\n"


def test_runs_per_session_and_report_backs_join(tmp_path, home):
    repo = make_repo(tmp_path / "repo")
    sid = "11112222-x"
    first = capture.snapshot(str(repo), sid, "p1", "one")
    (repo / "a.py").write_text("x = 9\n")
    # a report-back / queued prompt while the run is open must not move the base
    assert capture.snapshot(str(repo), sid, "p2", "<task-notification>") is None
    assert git(repo, "show", f"refs/runbrief/{sid}/base:a.py") == "x = 1\n"
    capture.finish(str(repo), sid, "ok", None)
    second = capture.snapshot(str(repo), sid, "p3", "two")
    assert (first.name, second.name) == ("11112222-1", "11112222-2")
    capture.finish(str(repo), sid, "ok", None)
    (first / "meta.json").unlink()  # a deleted run must not make the next number collide
    assert capture.snapshot(str(repo), sid, "p4", "three").name == "11112222-3"
    assert git(repo, "show", f"refs/runbrief/{sid}/base:a.py") == "x = 9\n"


def test_not_a_git_repo_does_nothing(tmp_path, home):
    (tmp_path / "plain").mkdir()
    assert capture.snapshot(str(tmp_path / "plain"), "s", "p", "x") is None
    assert capture.finish(str(tmp_path / "plain"), "s", "x", None) is None
    assert not (home / "runs").exists()
    assert "not a git repository" in (home / "hook.log").read_text()


def test_main_cli(tmp_path, home):
    repo = make_repo(tmp_path / "repo")
    assert capture.main(["snapshot", str(repo), "cli-sess", "p1", "hi"]) == 0
    assert capture.main(["bogus"]) == 2


def test_settle_waits_for_the_stop_marker_of_the_stop_that_finished():
    fx = Path(__file__).parent / "fixtures" / "transcripts" / "multi_edit_subagent.jsonl"
    assert capture.stop_marker_after(fx, "641b7e19-6ba7-433e-8e42-e4331c1385e8")  # paused Stop
    assert capture.stop_marker_after(fx, "8aa38c2c-8df5-444e-8850-8b738c638bf1")  # report-back turn
    assert not capture.stop_marker_after(fx, "no-such-prompt")


def test_hook_script_never_fails_and_never_loops(tmp_path, home):
    import os
    import sys
    hook = Path(__file__).parents[1] / "plugin" / "hooks" / "hook.py"
    repo = make_repo(tmp_path / "repo")

    import socket
    taken = socket.socket()   # a port held by something that is not a runbrief server, for as long as the test runs
    taken.bind(("127.0.0.1", 0))
    taken.listen()
    port = taken.getsockname()[1]

    def run(event, payload, **env):   # never the real 8377: what answers there depends on the machine
        return subprocess.run([sys.executable, str(hook), event], input=payload, capture_output=True, text=True,
                              env={**os.environ, "PATH": "/usr/bin:/bin", "RUNBRIEF_PORT": str(port), **env},
                              timeout=10)

    ups = json.dumps({"session_id": "hooktest-1", "prompt_id": "p1", "cwd": str(repo), "prompt": "go"})
    r = run("UserPromptSubmit", ups)
    assert (r.returncode, r.stdout) == (0, "")  # UPS stdout would reach Claude's context
    stop = {"session_id": "hooktest-1", "prompt_id": "p1", "cwd": str(repo), "last_assistant_message": "ok",
            "transcript_path": None, "stop_hook_active": False, "background_tasks": [], "session_crons": []}
    for paused in ({"stop_hook_active": True}, {"background_tasks": [{"id": "t"}]}):
        assert run("Stop", json.dumps({**stop, **paused})).stdout == ""
    assert run("Stop", json.dumps(stop), RUNBRIEF_NESTED="1").stdout == ""
    assert run("Stop", "not json").returncode == 0
    r = run("Stop", json.dumps(stop))
    assert r.returncode == 0
    msg = json.loads(r.stdout)["systemMessage"]
    assert msg.startswith(f"Run brief is building (0 files changed), but port {port} is used by another program")
    assert f"http://127.0.0.1:{port}/#/run/hooktest-1" in msg
    taken.close()
    assert (home / "runs" / "hooktest-1" / "repo.bundle").exists()
    assert "Stop failed" in (home / "hook.log").read_text()


def test_stop_line_has_early_facts_and_the_previous_runs_counts(tmp_path, home):
    """The Stop line: files changed and the link while this run's brief builds; once the session's run before
    has a finished brief, its counts in the page's words (X2: the count line
    quoted in evaluation/docs/run-log.md, "1 contradicted · 17 couldn't check · 3 checked"). Opinions are not counted."""
    from runbrief import hook
    repo = make_repo(tmp_path / "repo")
    sid = "stopline-x"
    first = capture.snapshot(str(repo), sid, "p1", "one")
    (repo / "a.py").write_text("x = 5\n")
    capture.finish(str(repo), sid, "ok", None)
    line = hook.stop_line(first, sid)
    assert line == f"Run brief is building (1 file changed, nothing checked yet): {hook.URL.format(first.name)}"
    second = capture.snapshot(str(repo), sid, "p2", "two")
    (repo / "a.py").write_text("x = 6\n")
    (repo / "b.py").write_text("y = 1\n")
    capture.finish(str(repo), sid, "ok", None)
    assert hook.stop_line(second, sid).startswith("Run brief is building (2 files changed")   # run 1 still building
    x2 = json.loads((Path(__file__).parents[1] / "evaluation/corpus/runs/retry-backoff__opus__r2/brief.json").read_text())
    x2["items"].append({**x2["items"][0], "id": "I99", "label": "couldn't check", "label_rule": "opinion_only"})
    (first / "brief.json").write_text(json.dumps(x2))
    line = hook.stop_line(second, sid)
    assert line.endswith(f"; the run before, {first.name}: parts 2 not shown · 1 met; "
                         "items 1 contradicted · 17 couldn't check · 3 checked") and "\n" not in line


def test_a_plugin_copied_away_from_the_clone_uses_the_installed_runbrief_or_says_how(tmp_path, home):
    """A1: a marketplace install copies plugin/ to Claude Code's plugin cache, with no clone next to it. The hook
    then runs the `runbrief` on PATH (README: `uv tool install --editable <clone>`); with none, Stop prints one line."""
    import os
    import shutil
    import sys
    uv = shutil.which("uv")
    if not uv:
        pytest.skip("needs uv")
    root = Path(__file__).parents[1]
    cache = tmp_path / "claude" / "plugins" / "cache" / "run-brief" / "run-brief" / "0.1.0"
    shutil.copytree(root / "plugin", cache)
    tools = {"UV_TOOL_DIR": str(tmp_path / "uv-tools"), "UV_TOOL_BIN_DIR": str(tmp_path / "uv-bin")}
    subprocess.run([uv, "tool", "install", "--quiet", "--editable", str(root)], env={**os.environ, **tools},
                   check=True, capture_output=True, timeout=300)
    repo = make_repo(tmp_path / "repo")
    payload = {"session_id": "cachetst-1", "transcript_path": None, "cwd": str(repo), "prompt_id": "p1",
               "permission_mode": "acceptEdits"}   # the fields of a recorded payload (claude-code-facts.md section 2)
    stop = {**payload, "effort": {"level": "medium"}, "hook_event_name": "Stop", "stop_hook_active": False,
            "last_assistant_message": "Done: hello.py prints hi.", "background_tasks": [], "session_crons": []}

    def run(event, body, path):   # RUNBRIEF_NO_BRIEF: no model call and no server
        return subprocess.run([sys.executable, str(cache / "hooks" / "hook.py"), event], input=json.dumps(body),
                              capture_output=True, text=True, timeout=60, cwd=tmp_path,
                              env={**os.environ, "PATH": path, "RUNBRIEF_NO_BRIEF": "1", "RUNBRIEF_PORT": "9"})

    ups = {**payload, "hook_event_name": "UserPromptSubmit", "prompt": "create hello.py"}
    for event, body in (("UserPromptSubmit", ups), ("Stop", stop)):
        r = run(event, body, "/usr/bin:/bin")
        assert r.returncode == 0
        if event == "Stop":
            msg = json.loads(r.stdout)["systemMessage"]
            assert "uv tool install --editable" in msg and "\n" not in msg
        else:
            assert r.stdout == ""   # UserPromptSubmit stdout would reach Claude's context
    assert not (home / "runs").exists()

    with_tool = f"{tools['UV_TOOL_BIN_DIR']}:/usr/bin:/bin"
    assert (run("UserPromptSubmit", ups, with_tool).stdout, run("Stop", stop, with_tool).stdout) == ("", "")
    run_dir = home / "runs" / "cachetst-1"
    assert (run_dir / "repo.bundle").exists() and (run_dir / "final_message.txt").read_text() == stop["last_assistant_message"]
    assert json.loads((run_dir / "meta.json").read_text())["ended"]
