"""The plugin's hooks: UserPromptSubmit -> base snapshot; Stop -> final snapshot, then the brief in the background.

Started by plugin/hooks/hook.py, in-process from a clone or as `runbrief hook <event>` from an installed tool.
`rb` is how to start the `runbrief` command from here (`uv run --project <clone> runbrief`, or this interpreter).
Never blocks and never fails the session: every error goes to ~/.runbrief/hook.log. On UserPromptSubmit stdout
goes into Claude's context, so nothing is printed there.
"""
import json
import os
import shlex
import socket
import subprocess
import sys
import time
import traceback
import urllib.request
from pathlib import Path

from runbrief import capture

ROOT = Path(__file__).resolve().parents[1]   # the clone, or site-packages: holds the runbrief package
PORT = int(os.environ.get("RUNBRIEF_PORT") or 8377)   # tests set their own, so they never meet a real server
URL = f"http://127.0.0.1:{PORT}/#/run/{{}}"


def main(event, rb):
    if os.environ.get("RUNBRIEF_NESTED"):
        return
    t0 = time.monotonic()
    try:
        payload = json.load(sys.stdin)
        if event == "UserPromptSubmit":
            capture.snapshot(payload["cwd"], payload["session_id"], payload.get("prompt_id"), payload.get("prompt", ""))
        elif event == "Stop":
            if payload.get("stop_hook_active") or payload.get("background_tasks") or payload.get("session_crons"):
                capture.log(f"Stop: paused or continuing, nothing to do ({payload.get('session_id')})")
                return
            run_dir = capture.finish(payload["cwd"], payload["session_id"], payload.get("last_assistant_message"),
                                     payload.get("transcript_path"), payload.get("prompt_id"))
            if run_dir and not os.environ.get("RUNBRIEF_NO_BRIEF"):
                start_brief(run_dir, capture.home() / "hook.log", rb)
                taken = ensure_server(capture.home() / "server.log", rb) == "taken"
                print(json.dumps({"systemMessage": stop_line(run_dir, payload["session_id"], taken)}))
    except Exception as e:
        capture.log(f"{event} failed:\n{traceback.format_exc()}")
        if event == "Stop":   # say so once per run instead of failing silently
            print(json.dumps({"systemMessage": f"Run brief failed ({type(e).__name__}: {e}). Details in "
                              f"{capture.home() / 'hook.log'}."}))
    finally:
        capture.log(f"{event} hook took {(time.monotonic() - t0) * 1000:.0f} ms")


W = json.loads(Path(__file__).with_name("words.json").read_text())
LABEL_ORDER = ("contradicted", "couldn't check", "exists but not tested", "checked")   # the page's count order
STATUS_ORDER = ("not met", "not shown", "met")


def counts(brief):
    """The page's two count lines for a brief nobody has acted on: part statuses, then item labels; opinions
    nothing could check are not counted (web/src/Brief.tsx statusLine/itemLine)."""
    st = [p["status"] for p in brief["request"]["parts"]]
    lb = [it["label"] for it in brief["items"] if it.get("label_rule") != "opinion_only"]
    j, c = W["counts"]["joiner"], W["counts"]
    return {"parts": j.join(c["requirements"].format(n=st.count(s), status=W["statuses"][s]) for s in STATUS_ORDER if s in st),
            "items": j.join(c["items"].format(n=lb.count(l), label=W["labels"][l]) for l in LABEL_ORDER if l in lb)}


def stop_line(run_dir, session_id, port_taken=False):
    """One line: this run's early facts (files changed, the link) while its brief builds, plus the counts of
    the session's previous run if its brief has finished (the user's next prompt; a send back resumes the
    session headless, so its follow-up's line goes to the server log, not a terminal)."""
    S = W["stop_line"]
    url = URL.format(run_dir.name)
    try:
        n = len(json.loads((run_dir / "brief.json").read_text())["decide"]["revert"]["files"])
        files = S["files_one"] if n == 1 else S["files"].format(n=n)
    except (OSError, ValueError, KeyError, TypeError):
        files = S["files"].format(n="?")
    line = (S["port_taken"].format(files=files, port=PORT, url=url, run_dir=run_dir) if port_taken
            else S["building"].format(files=files, url=url))
    try:
        before = [d for d, _ in capture.runs_for(session_id) if d.name != run_dir.name]
        prev = json.loads((before[-1] / "brief.json").read_text()) if before else None
        if prev and prev["items"] and all(v in ("done", "failed") for v in prev["progress"].values()):
            line = S["previous"].format(line=line, run_id=before[-1].name, **counts(prev))
    except (OSError, ValueError, KeyError, TypeError) as e:
        capture.log(f"Stop: no counts for the run before: {type(e).__name__}: {e}")
    return line


def start_brief(run_dir, log_path, rb):
    """Detached child: wait for the transcript to settle, then `runbrief brief`. Survives the -p parent.
    Its process group id is kept in <run>/brief.pid while it runs, so `runbrief demo-reset` can stop it."""
    script = (f'{shlex.quote(sys.executable)} -m runbrief.capture settle "$0" && {shlex.join(rb)} brief "$0" '
              '|| echo "runbrief brief for $0 exited $?"; rm -f "$0/brief.pid"')
    with open(log_path, "a") as out:
        p = subprocess.Popen(["sh", "-c", script, str(run_dir)], cwd=str(ROOT),
                             stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True,
                             env={**os.environ, "PYTHONPATH": str(ROOT), "RUNBRIEF_NESTED": "1"})
    (Path(run_dir) / "brief.pid").write_text(str(p.pid))


def ensure_server(log_path, rb):
    """'ours' if `runbrief serve` already answers on PORT, 'taken' if something else does, else start it
    detached (it serves the same store, RUNBRIEF_HOME included) and return 'started'."""
    try:
        socket.create_connection(("127.0.0.1", PORT), timeout=0.2).close()
    except OSError:
        try:
            with open(log_path, "a") as out:
                subprocess.Popen([*rb, "serve", "--port", str(PORT)], cwd=str(ROOT), stdin=subprocess.DEVNULL,
                                 stdout=out, stderr=out, start_new_session=True,
                                 env={k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"})
            return "started"
        except OSError as e:
            capture.log(f"Stop: could not start `runbrief serve`: {e}")
            return "failed"
    try:  # ours only if it is a runbrief server for this same store
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/health", timeout=1) as r:
            h = json.load(r)
        return "ours" if h.get("app") == "runbrief" and h.get("live_store") == str(capture.store()) else "taken"
    except (OSError, ValueError):
        return "taken"
