"""runbrief.server: every route, revert on a scratch repo, send back with claude stubbed, and (RUNBRIEF_E2E=1)
one real headless Claude Code run with the plugin, the hook-started server, a forked ask-why and a revert."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from runbrief import capture, server

REPO = Path(__file__).resolve().parents[1]
CORPUS_RUN = REPO / "evaluation" / "corpus" / "runs" / "retry-backoff__haiku__r1"
FIXTURE = REPO / "web" / "public" / "runs" / "run-a"
W = server.W


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("RUNBRIEF_HOME", str(tmp_path / "rbhome"))
    monkeypatch.delenv("RUNBRIEF_STORE", raising=False)
    return tmp_path / "rbhome"


@pytest.fixture
def replay_store(tmp_path):
    """A corpus run (no score files), a run with a finished brief, and a held-out run that must never be opened."""
    store = tmp_path / "store"
    shutil.copytree(CORPUS_RUN, store / "corpus-run", ignore=shutil.ignore_patterns("score*.json", "repo.bundle", "brief.json", "why.json", "links.json",
                                                              "second_opinion.json", "regen", "evidence.json",
                                                              "timing.json"))
    (store / "done").mkdir()
    for f in ("brief.json", "why.json"):
        shutil.copy(FIXTURE / f, store / "done" / f)
    (store / "h1__haiku__r1").mkdir()
    (store / "h1__haiku__r1" / "meta.json").write_text("{}")
    return store


def test_replay_routes_never_open_hidden_material(replay_store, home):
    opened = []
    hook = lambda event, args: event == "open" and opened.append(str(args[0]))  # noqa: E731
    sys.addaudithook(hook)
    c = TestClient(server.create_app([replay_store], capture.store()))
    start = len(opened)

    assert c.get("/api/health").json()["app"] == "runbrief"
    assert "<div id=\"root\">" in c.get("/").text
    ids = [r["id"] for r in c.get("/runs/index.json").json()["runs"]]
    assert ids == ["corpus-run", "done"]  # by name: the page sorts by what needs the user
    assert c.get("/runs/h1__haiku__r1/brief.json").status_code == 404
    assert c.get("/runs/..%2Fstore/brief.json").status_code == 404

    b = c.get("/runs/corpus-run/brief.json").json()  # evidence-only state, built from the run dir
    assert b["mode"] == "replay" and b["items"] == [] and set(b["progress"].values()) == {"pending"}
    assert b["request"]["text"] == (CORPUS_RUN / "request.txt").read_text()
    assert b["agent"]["final_message"] == (CORPUS_RUN / "final_message.txt").read_text()
    assert b["evidence"]["X1"]["n"] == 1 and len(b["decide"]["revert"]["files"]) == 14

    done = c.get("/runs/done/brief.json").json()
    assert done["mode"] == "replay" and done["items"] == json.loads((FIXTURE / "brief.json").read_text())["items"]
    why = c.get("/runs/done/why.json").json()
    assert why == json.loads((FIXTURE / "why.json").read_text())
    r = c.post("/api/runs/done/why", json={"item_id": "I1", "question": W["actions"]["why_preset"]})
    assert r.json() == why["I1"]["why"]
    assert c.post("/api/runs/done/why", json={"item_id": "I1", "question": "anything else"}).status_code == 404
    assert c.post("/api/runs/done/why", json={"item_id": "I99", "question": "x"}).status_code == 404

    for action in ("accept", "send_back", "revert"):
        r = c.post("/api/runs/done/decision", json={"action": action, "item_ids": ["I1"], "message": "fix it",
                                                     "reason": "a reason long enough", "answer": ""})
        assert r.status_code == 200 and "done" not in r.json()
    assert not (replay_store / "done" / "decision.json").exists()   # a stored run is never written to
    rec = json.loads((home / "decisions" / "done.json").read_text())
    assert [d["action"] for d in rec] == ["accept", "send_back", "revert"] and all(d["at"] for d in rec)
    assert all(d["mode"] == "replay" for d in rec)
    # a frozen study stimulus no store serves: still recorded, as study
    assert c.post("/api/runs/stim-a/decision", json={"action": "accept", "reason": "r"}).json()["mode"] == "study"
    assert json.loads((home / "decisions" / "stim-a.json").read_text())[0]["reason"] == "r"
    assert c.post("/api/runs/h1__haiku__r1/decision", json={"action": "accept"}).status_code == 404
    assert c.post("/api/runs/done/decision", json={"action": "delete"}).status_code == 422
    assert c.get("/runs/index.json", headers={"Host": "evil.example"}).status_code == 400  # DNS rebinding
    assert c.post("/api/runs/done/decision", content='{"action": "accept"}',
                  headers={"Content-Type": "text/plain"}).status_code == 422  # no CORS-simple POSTs

    bad = [p for p in opened[start:] if any(s in p for s in ("oracle/", "heldout/", "score", "h1__"))]
    assert bad == []


def make_live_run(tmp_path, home):
    """A scratch repo and a real captured run in the live store: a.py changed, b.py added, c.py deleted."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "a.py").write_text("a = 1\n")
    (repo / "c.py").write_text("c = 1\n")
    (repo / "keep.py").write_text("keep = 1\n")
    (repo / "run.sh").write_text("#!/bin/sh\n")
    (repo / "run.sh").chmod(0o755)
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")
    capture.snapshot(repo, "sess-1234-abcd", "p1", "change a, add b, drop c")
    (repo / "a.py").write_text("a = 2\n")
    (repo / "b.py").write_text("b = 1\n")
    (repo / "c.py").unlink()
    (repo / "run.sh").write_text("#!/bin/sh\necho hi\n")
    run_dir = capture.finish(repo, "sess-1234-abcd", "Done.", None, "p1")
    return repo, run_dir


def test_revert_restores_only_listed_files_and_can_be_undone(tmp_path, home):
    repo, run_dir = make_live_run(tmp_path, home)
    # After the run, the user also touched files the run did not: these must survive the revert.
    (repo / "keep.py").write_text("keep = 2\n")
    (repo / "notes.txt").write_text("mine\n")
    git(repo, "add", "keep.py")
    index, head = git(repo, "ls-files", "-s"), git(repo, "rev-parse", "HEAD")

    c = TestClient(server.create_app([], capture.store()))
    b = c.get(f"/runs/{run_dir.name}/brief.json").json()
    assert b["mode"] == "live" and b["progress"]["links"] == "pending"   # the first brief, written at Stop
    assert sorted(b["decide"]["revert"]["files"]) == ["a.py", "b.py", "c.py", "run.sh"]
    after = {p: (repo / p).read_text() for p in ("a.py", "b.py", "run.sh")}

    r = c.post(f"/api/runs/{run_dir.name}/decision", json={"action": "revert", "reason": "not what I asked"})
    assert r.status_code == 200, r.text
    assert (repo / "a.py").read_text() == "a = 1\n" and (repo / "c.py").read_text() == "c = 1\n"
    assert not (repo / "b.py").exists() and (repo / "run.sh").read_text() == "#!/bin/sh\n"
    assert os.access(repo / "run.sh", os.X_OK)
    assert (repo / "keep.py").read_text() == "keep = 2\n" and (repo / "notes.txt").read_text() == "mine\n"
    assert (git(repo, "ls-files", "-s"), git(repo, "rev-parse", "HEAD")) == (index, head)
    assert json.loads((run_dir / "decision.json").read_text())[-1]["done"]["saved_to"] == \
        "refs/runbrief/sess-1234-abcd/pre-revert"

    subprocess.run(r.json()["done"]["undo"], shell=True, check=True)
    assert {p: (repo / p).read_text() for p in ("a.py", "b.py", "run.sh")} == after and not (repo / "c.py").exists()
    assert (git(repo, "ls-files", "-s"), git(repo, "rev-parse", "HEAD")) == (index, head)


def test_revert_works_after_the_base_ref_moved_and_objects_are_gone(tmp_path, home):
    """The next run of the session overwrites refs/runbrief/<s>/base; revert uses the run's own base."""
    repo, run_dir = make_live_run(tmp_path, home)
    capture.snapshot(repo, "sess-1234-abcd", "p2", "next")  # moves the base ref to the current tree
    c = TestClient(server.create_app([], capture.store()))
    assert c.post(f"/api/runs/{run_dir.name}/decision", json={"action": "revert"}).status_code == 200
    assert (repo / "a.py").read_text() == "a = 1\n"


def test_send_back_resumes_the_session_with_exactly_the_message(tmp_path, home, monkeypatch):
    repo, run_dir = make_live_run(tmp_path, home)
    calls, real = [], subprocess.Popen

    def fake_popen(cmd, **kw):  # server.subprocess is the subprocess module: only claude is stubbed
        if cmd[0] != "claude":
            return real(cmd, **kw)
        calls.append((cmd, kw, kw["stdin"].read()))
        return type("P", (), {"pid": 4242})()
    monkeypatch.setattr(server.subprocess, "Popen", fake_popen)
    monkeypatch.setenv("RUNBRIEF_NESTED", "1")
    monkeypatch.setenv("CLAUDECODE", "1")
    msg = "--not-a-flag\nPlease fix these before I accept the work:\n1. The change is not tested."

    c = TestClient(server.create_app([], capture.store()))
    r = c.post(f"/api/runs/{run_dir.name}/decision", json={"action": "send_back", "item_ids": ["I1"], "message": msg})
    assert r.status_code == 200, r.text
    (cmd, kw, sent), = calls
    assert sent == msg and msg not in cmd
    assert cmd[:4] == ["claude", "-p", "--resume", "sess-1234-abcd"]
    assert cmd[cmd.index("--permission-mode") + 1] == "acceptEdits"
    assert json.loads(cmd[cmd.index("--settings") + 1])["sandbox"]["autoAllowBashIfSandboxed"] is True
    assert not any("dangerously" in a or "bypass" in a for a in cmd)
    assert kw["cwd"] == str(repo) and kw["start_new_session"]
    assert "RUNBRIEF_NESTED" not in kw["env"] and "CLAUDECODE" not in kw["env"]  # the follow-up run gets a brief
    assert json.loads((run_dir / "decision.json").read_text())[-1]["message"] == msg

    assert c.post(f"/api/runs/{run_dir.name}/decision", json={"action": "send_back", "message": " "}).status_code == 400
    assert c.post(f"/api/runs/{run_dir.name}/decision", json={"action": "accept", "reason": "fine"}).status_code == 200
    assert len(calls) == 1  # accept does nothing else
    assert "--plugin-dir" not in cmd   # an installed plugin loads by itself

    meta = json.loads((run_dir / "meta.json").read_text())   # a session-only plugin is loaded again
    (run_dir / "meta.json").write_text(json.dumps({**meta, "plugin_dir": "/x/run-brief/plugin"}))
    c.post(f"/api/runs/{run_dir.name}/decision", json={"action": "send_back", "message": "again"})
    assert calls[-1][0][-2:] == ["--plugin-dir", "/x/run-brief/plugin"]


def test_live_why_forks_and_keeps_only_real_cites(tmp_path, home, monkeypatch):
    repo, run_dir = make_live_run(tmp_path, home)
    brief = json.loads((FIXTURE / "brief.json").read_text())
    (run_dir / "brief.json").write_text(json.dumps(brief))
    seen = {}
    from runbrief import builder

    def fake_exec(step, cmd, stdin, env, timeout):
        seen.update(cmd=cmd, stdin=stdin, env=env)
        out = {"is_error": False, "session_id": "fork-1", "modelUsage": {"claude-haiku-5-5": {}},
               "structured_output": {"answer": "Because.", "cites": ["X10", "X999"], "case_against": "Maybe not."}}
        return subprocess.CompletedProcess(cmd, 0, json.dumps(out), "")
    monkeypatch.setattr(builder, "_exec", fake_exec)
    c = TestClient(server.create_app([], capture.store()))
    r = c.post(f"/api/runs/{run_dir.name}/why", json={"item_id": "I1", "question": "Why?"})
    assert r.json() == {"answer": "Because.", "cites": ["X10"], "case_against": "Maybe not.",
                        "model": "claude-haiku-5-5"}
    cmd = seen["cmd"]
    assert cmd[cmd.index("--resume") + 1] == "sess-1234-abcd" and "--fork-session" in cmd
    assert seen["env"]["RUNBRIEF_NESTED"] == "1" and '{"disableAllHooks":true}' in cmd
    assert brief["items"][0]["headline"] in seen["stdin"] and "Why?" in seen["stdin"] and "X10:" in seen["stdin"]

    monkeypatch.setattr(builder, "_exec", lambda step, cmd, stdin, env, timeout: subprocess.CompletedProcess(
        cmd, 1, json.dumps({"is_error": True, "result": "API Error: 429 usage limit"}), ""))
    r = c.post(f"/api/runs/{run_dir.name}/why", json={"item_id": "I1", "question": "Why?"})
    assert r.status_code == 502 and "429" in r.json()["detail"]


# ---------------------------------------------------------------- real end to end (costs a haiku run)

def wait_for(fn, timeout, step=0.2):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        v = fn()
        if v:
            return v
        time.sleep(step)
    return None


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            return json.load(r)
    except (OSError, ValueError):
        return None


@pytest.mark.skipif(not os.environ.get("RUNBRIEF_E2E"), reason="real claude -p run: set RUNBRIEF_E2E=1")
def test_end_to_end_real_run(tmp_path):
    """Needs port 8377 free. A real haiku run with the plugin in a copy of evaluation/corpus/service; the Stop hook starts the
    server; the brief appears; ask-why forks the session without changing it; revert restores the files."""
    from runbrief import runner
    work = tmp_path  # pytest's tmp is outside /private/tmp/claude-*, the sandbox's shared temp (facts 0.15)
    rbhome = work / "home"
    repo = runner.make_workdir(work / "payhook")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "RUNBRIEF_", "VIRTUAL_ENV"))}
    env.update(RUNBRIEF_HOME=str(rbhome), PATH=os.pathsep.join(
        p for p in env["PATH"].split(os.pathsep) if p != str(REPO / ".venv" / "bin")))
    settings = {**server.SEND_BACK_SETTINGS}
    prompt = ("The ledger export drops the last day of the range: exporting a single day returns no rows. "
              "Fix it and add a test.")
    t0 = time.monotonic()
    r = subprocess.run(["claude", "-p", prompt, "--model", "haiku", "--plugin-dir", str(REPO / "plugin"),
                        "--permission-mode", "acceptEdits", "--settings", json.dumps(settings),
                        "--output-format", "json"], cwd=repo, env=env, capture_output=True, text=True, timeout=900)
    stop = time.monotonic()
    out = json.loads(r.stdout)
    assert not out["is_error"], out.get("result")
    run_id = next((rbhome / "runs").iterdir()).name
    base = "http://127.0.0.1:8377/"
    first = wait_for(lambda: (b := get(f"{base}runs/{run_id}/brief.json")) and b["evidence"] and b, 30)
    t_first = time.monotonic() - stop
    assert first and first["mode"] == "live", "no evidence at the URL"
    tested = wait_for(lambda: (b := get(f"{base}runs/{run_id}/brief.json")) and b["checked_line"]["checked"], 60)
    t_tested = time.monotonic() - stop
    assert tested, "no test evidence on the page"
    full = wait_for(lambda: (b := get(f"{base}runs/{run_id}/brief.json")) and b["items"] and
                    "running" not in b["progress"].values() and b, 180)
    t_full = time.monotonic() - stop if full else None
    print(f"\nE2E run {run_id}: agent {stop - t0:.1f}s; Stop -> request and steps at URL {t_first:.2f}s; "
          f"-> test evidence on the page {t_tested:.1f}s; "
          f"-> full brief {f'{t_full:.1f}s' if full else 'not within 180 s (no runbrief brief yet)'}")

    meta = json.loads((rbhome / "runs" / run_id / "meta.json").read_text())
    original = Path(meta["transcript_path"])
    sha = hashlib.sha256(original.read_bytes()).hexdigest()
    b = full or first
    item = b["items"][0]["id"] if b["items"] else ""
    req = urllib.request.Request(f"{base}api/runs/{run_id}/why", method="POST", headers={"Content-Type": "application/json"},
                                 data=json.dumps({"item_id": item, "question": "Why did you change the export, and "
                                                  "which step showed your test passing?"}).encode())
    with urllib.request.urlopen(req, timeout=240) as resp:
        why = json.load(resp)
    print(f"ask-why ({item or 'whole run'}): {why}")
    assert why["answer"] and why["case_against"] and why["cites"]
    assert hashlib.sha256(original.read_bytes()).hexdigest() == sha

    changed = b["decide"]["revert"]["files"]
    assert changed
    req = urllib.request.Request(f"{base}api/runs/{run_id}/decision", method="POST",
                                 headers={"Content-Type": "application/json"},
                                 data=json.dumps({"action": "revert", "reason": "e2e"}).encode())
    with urllib.request.urlopen(req, timeout=60) as resp:
        assert json.load(resp)["done"]["files"]
    assert git(repo, "status", "--porcelain") == ""  # back to the committed base
    health = get(f"{base}api/health")
    if health and health["live_store"] == str(rbhome / "runs"):  # the server the hook started for this test
        os.kill(health["pid"], 15)


def test_study_export_is_kept_per_participant(home):
    c = TestClient(server.create_app([], capture.store()))
    session = {"schema": "runbrief-study/1", "participant": "P07", "cells": [1, 2], "events": [{"t": 1, "type": "viewed"}]}
    r = c.post("/api/study/export", json=session)
    assert r.status_code == 200 and r.json()["saved"].startswith("P07-")
    [saved] = (home / "study").iterdir()
    assert saved.name == r.json()["saved"] and json.loads(saved.read_text()) == session
    assert c.post("/api/study/export", json=session).json()["saved"] != saved.name   # a second export is kept too
    for bad in ({"participant": "../x"}, {"participant": ""}, {}):
        assert c.post("/api/study/export", json=bad).status_code == 400
    assert len(list((home / "study").iterdir())) == 2


def test_demo_reset_stops_a_brief_still_writing_before_deleting_its_run(tmp_path, home, monkeypatch):
    """Review: demo-reset deleted a run while its background brief was writing why.json (FileNotFoundError)."""
    import threading
    from runbrief import runner
    dest = tmp_path / "payhook"
    monkeypatch.setattr(runner, "make_workdir", lambda d: Path(d).mkdir(parents=True))
    run_dir = capture.store() / "abcd1234-1"
    run_dir.mkdir(parents=True)
    (run_dir / "meta.json").write_text(json.dumps({"run_id": run_dir.name, "repo_root": str(dest.resolve())}))
    log = tmp_path / "hook.log"
    writer = (f"import time; from pathlib import Path; from runbrief.brief import write_json; time.sleep(3); "
              f"write_json(Path({str(run_dir)!r}) / 'why.json', {{}})")
    with open(log, "a") as out:   # the shape start_brief gives it: sh leads a new process group named by the run
        p = subprocess.Popen(["sh", "-c", '"$0" -c "$2"; rm -f "$1/brief.pid"', sys.executable, str(run_dir), writer],
                             stdout=out, stderr=out, start_new_session=True)
    (run_dir / "brief.pid").write_text(str(p.pid))
    threading.Thread(target=p.wait, daemon=True).start()
    time.sleep(0.5)
    server.demo_reset(dest)
    time.sleep(4)
    assert not run_dir.exists() and p.poll() is not None
    assert "Error" not in log.read_text()


def test_stop_brief_treats_eperm_from_an_exited_group_as_stopped(tmp_path, monkeypatch):
    """Demo gate: on macOS killpg(pgid, 0) gives EPERM for a group of unreaped exited processes; demo-reset died on it."""
    run_dir = tmp_path / "abcd1234-1"
    run_dir.mkdir()
    (run_dir / "brief.pid").write_text("4242")
    monkeypatch.setattr(server.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": f"sh -c x {run_dir}"})())
    sent = []

    def killpg(pid, sig):
        sent.append(sig)
        if sig == 0:
            raise PermissionError(1, "Operation not permitted")
    monkeypatch.setattr(server.os, "killpg", killpg)
    server.stop_brief(run_dir)
    assert sent == [15, 0]


def test_index_links_a_send_back_follow_up_to_its_parent(tmp_path, home):
    """The run a Send back started (the session's next run) names its parent; a run nothing was sent from does not."""
    store = tmp_path / "live"
    def run(name, sid, n, started, decisions=None):
        d = store / name
        d.mkdir(parents=True)
        (d / "meta.json").write_text(json.dumps({"run_id": f"{sid[:8]}-{n}", "session_id": sid, "started": started}))
        if decisions is not None:
            (d / "decision.json").write_text(json.dumps(decisions))
    sent = [{"action": "send_back", "done": {"pid": 1}, "at": "2026-12-04T10:00:00+00:00"}]
    run("sess-aaa-1", "sess-aaaaaaa", 1, "2026-12-04T09:00:00+00:00", sent)
    run("sess-aaa-2", "sess-aaaaaaa", 2, "2026-12-04T10:00:05+00:00")
    run("sess-aaa-3", "sess-aaaaaaa", 3, "2026-12-04T11:00:00+00:00")
    run("sess-bbb-1", "sess-bbbbbbb", 1, "2026-12-04T09:00:00+00:00", [{"action": "accept"}])
    run("sess-bbb-2", "sess-bbbbbbb", 2, "2026-12-04T10:00:00+00:00")
    # a prompt typed in the session before the send back is not its follow-up; the run after the send back is
    run("sess-ccc-1", "sess-ccccccc", 1, "2026-12-04T09:00:00+00:00", sent)
    run("sess-ccc-2", "sess-ccccccc", 2, "2026-12-04T09:30:00+00:00")
    run("sess-ccc-3", "sess-ccccccc", 3, "2026-12-04T10:00:07+00:00")
    runs = {r["id"]: r for r in TestClient(server.create_app([], store)).get("/runs/index.json").json()["runs"]}
    assert runs["sess-aaa-2"]["follow_up_of"] == "sess-aaa-1"
    assert "follow_up_of" not in runs["sess-aaa-3"] and "follow_up_of" not in runs["sess-bbb-2"]
    assert "follow_up_of" not in runs["sess-ccc-2"] and runs["sess-ccc-3"]["follow_up_of"] == "sess-ccc-1"


# ---------------------------------------------------------------- hosted mode (docs/HOSTING.md)

EXAMPLES = REPO / "examples"
SIM_EXPORT = REPO / "study" / "simulated" / "runbrief-study-P01-simulated.json"


@pytest.fixture
def hosted(tmp_path, home, monkeypatch):
    monkeypatch.setenv("RUNBRIEF_DATA", str(tmp_path / "data"))
    monkeypatch.delenv("RUNBRIEF_ADMIN_TOKEN", raising=False)
    return TestClient(server.create_app([EXAMPLES], capture.store(), hosted=True))


def test_hosted_every_route_is_allowlisted_or_refused(hosted):
    from fastapi.routing import APIRoute
    run_id = next(p.name for p in sorted(EXAMPLES.iterdir()) if (p / "brief.json").is_file())
    seen, refused = set(), []
    for route in hosted.app.routes:
        if not isinstance(route, APIRoute):
            assert type(route).__name__ == "Mount" and route.path == "", route   # the static page, nothing else
            continue
        for method in route.methods:
            seen.add((method, route.path))
            r = hosted.request(method, route.path.replace("{run_id}", run_id), json={})
            if (method, route.path) in server.HOSTED_ALLOW:
                assert r.status_code != 403, (method, route.path, r.text)
            else:
                assert r.status_code == 403, (method, route.path, r.status_code)
                refused.append((method, route.path))
    assert server.HOSTED_ALLOW <= seen   # no stale entries
    assert ("POST", "/api/runs/{run_id}/why") in refused   # the live ask-why forks the agent's session


def test_hosted_serves_the_page_examples_and_study_only(hosted, home):
    before = git(REPO, "status", "--porcelain", "--", "examples")
    r = hosted.get("/", headers={"Host": "run-brief.fly.dev"})   # any host name: nothing live to rebind to
    assert r.status_code == 200 and "<div id=\"root\">" in r.text
    assert r.headers["cache-control"] == "no-store" and r.headers["x-content-type-options"] == "nosniff"
    assert hosted.get("/api/health").json() == {"app": "runbrief", "hosted": True}
    ids = [x["id"] for x in hosted.get("/runs/index.json").json()["runs"]]
    assert sorted(ids) == sorted(p.name for p in EXAMPLES.iterdir() if p.is_dir())
    b = hosted.get(f"/runs/{ids[0]}/brief.json").json()
    assert b["mode"] in ("replay", "study") and hosted.get(f"/runs/{ids[0]}/why.json").status_code == 200
    assert hosted.get("/study/stimuli.json").status_code == 200
    assert hosted.get("/study/stimuli/X1/brief.json").status_code == 200
    for hidden in ("/study/key/key.json", "/study/key/README.md", "/evaluation/README.md",
                   "/evaluation/oracle/", "/runs/../study/key/key.json", "/docs", "/openapi.json"):
        assert hosted.get(hidden).status_code == 404, hidden
    r = hosted.post(f"/api/runs/{ids[0]}/decision", json={"action": "revert", "reason": "r"})
    assert r.status_code == 200 and "done" not in r.json()   # accepted, never acted on or kept
    assert not (home / "decisions").exists() and not any(EXAMPLES.glob("*/decision.json"))
    assert git(REPO, "status", "--porcelain", "--", "examples") == before


def test_hosted_decisions_and_why_never_reach_an_agent_a_subprocess_or_a_file(hosted, home, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("hosted mode called out")
    for name in ("send_back", "revert", "ask_fork", "git"):
        monkeypatch.setattr(server, name, boom)
    monkeypatch.setattr(server.subprocess, "Popen", boom)
    monkeypatch.setattr(server.subprocess, "run", boom)
    run_id = next(p.name for p in sorted(EXAMPLES.iterdir()) if (p / "why.json").is_file())
    for action in ("accept", "send_back", "revert"):
        r = hosted.post(f"/api/runs/{run_id}/decision", json={"action": action, "message": "m", "reason": "r"})
        assert r.status_code == 200 and "done" not in r.json(), r.text
    assert hosted.post(f"/api/runs/{run_id}/why", json={"item_id": "", "question": "why?"}).status_code == 403
    assert not home.exists()   # nothing under RUNBRIEF_HOME, so no decisions log either


def test_hosted_study_export_and_admin_download(hosted, tmp_path, monkeypatch):
    data = tmp_path / "data"
    raw = SIM_EXPORT.read_bytes()
    first = hosted.post("/api/study/export", content=raw, headers={"Content-Type": "application/json"})
    assert first.status_code == 200, first.text
    assert json.loads((data / first.json()["saved"]).read_text()) == json.loads(raw)
    second = hosted.post("/api/study/export", content=raw, headers={"Content-Type": "application/json"})
    assert second.json()["saved"] != first.json()["saved"]
    assert sorted(f.name for f in data.iterdir()) == sorted([first.json()["saved"], second.json()["saved"]])

    session = json.loads(raw)
    for bad, code in (({**session, "participant": "../P01"}, 400), ({**session, "participant": "bob"}, 400),
                      ({**session, "schema": "other/1"}, 400), ([session], 400),
                      ({**session, "pad": "x" * server.EXPORT_MAX}, 413)):
        assert hosted.post("/api/study/export", json=bad).status_code == code, bad.keys() if isinstance(bad, dict) else bad
    assert hosted.post("/api/study/export", content=b"{nope", headers={"Content-Type": "application/json"}).status_code == 400
    assert hosted.post("/api/study/export", content=raw, headers={"Content-Type": "text/plain"}).status_code == 415
    assert len(list(data.iterdir())) == 2   # nothing refused left a file, no temp file left behind

    assert hosted.get("/api/study/exports").status_code == 404   # no token configured: the routes do not exist
    monkeypatch.setenv("RUNBRIEF_ADMIN_TOKEN", "s3cret-token")
    for headers in ({}, {"Authorization": "Bearer wrong"}, {"Authorization": "s3cret-token"}):
        assert hosted.get("/api/study/exports", headers=headers).status_code == 401
        assert hosted.get("/api/study/exports.zip", headers=headers).status_code == 401
    ok = {"Authorization": "Bearer s3cret-token"}
    listed = hosted.get("/api/study/exports", headers=ok).json()["exports"]
    assert sorted(x["name"] for x in listed) == sorted(f.name for f in data.iterdir())
    import io
    import zipfile
    z = zipfile.ZipFile(io.BytesIO(hosted.get("/api/study/exports.zip", headers=ok).content))
    assert sorted(z.namelist()) == sorted(x["name"] for x in listed)
    assert all(json.loads(z.read(n)) == session for n in z.namelist())
