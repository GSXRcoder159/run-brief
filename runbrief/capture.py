"""Snapshot a working tree into hidden git refs and write the run directory.

The user's index, HEAD, stash and files are never touched: every snapshot goes
through a temporary GIT_INDEX_FILE seeded from a copy of the real index.

    python -m runbrief.capture snapshot <cwd> <session_id> <prompt_id> <prompt>
    python -m runbrief.capture finish <cwd> <session_id> <last_message> <transcript_path> [prompt_id]
    python -m runbrief.capture settle <run_dir>
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

# Fixed identity and date: snapshots work without user.name and the same tree gives the same commit.
GIT_ENV = {
    "GIT_AUTHOR_NAME": "runbrief", "GIT_AUTHOR_EMAIL": "runbrief@localhost",
    "GIT_COMMITTER_NAME": "runbrief", "GIT_COMMITTER_EMAIL": "runbrief@localhost",
    "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z",
}


def home():
    return Path(os.environ.get("RUNBRIEF_HOME") or Path.home() / ".runbrief")


def store():
    """Where run directories go: RUNBRIEF_STORE, else <home>/runs."""
    return Path(os.environ.get("RUNBRIEF_STORE") or home() / "runs")


def log(msg):
    try:
        home().mkdir(parents=True, exist_ok=True)
        with open(home() / "hook.log", "a") as f:
            f.write(f"{datetime.now().isoformat(timespec='seconds')} {msg}\n")
    except OSError:
        pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def git(root, *args, env=None):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True,
                          env={**os.environ, **GIT_ENV, **(env or {})}).stdout.strip()


def repo_root(cwd):
    """Top of the work tree containing cwd, or None if cwd is not in a git work tree."""
    try:
        return Path(git(cwd, "rev-parse", "--show-toplevel"))
    except (subprocess.CalledProcessError, FileNotFoundError, NotADirectoryError):
        return None


def snapshot_tree(root, ref):
    """Commit the working tree (tracked + untracked, .gitignore respected) to ref. Returns the tree sha."""
    real_index = Path(root, git(root, "rev-parse", "--git-path", "index"))
    with tempfile.TemporaryDirectory(prefix="runbrief-idx-") as tmp:
        env = {"GIT_INDEX_FILE": str(Path(tmp, "index"))}
        if real_index.exists():  # seeding keeps tracked-but-ignored files and git's stat cache
            # copy2 keeps the index's own mtime: git trusts a cached stat only for files older than the index
            # ("racy git"); a fresh mtime would make a same-size edit within that second look unchanged
            shutil.copy2(real_index, env["GIT_INDEX_FILE"])
        git(root, "add", "-A", env=env)
        tree = git(root, "write-tree", env=env)
    commit = git(root, "commit-tree", "--no-gpg-sign", "-m", ref, tree)  # parentless: bundle stays self-contained
    git(root, "update-ref", ref, commit)
    return tree


def runs_for(session_id):
    """Run dirs of this session, oldest first."""
    runs = store()
    found = []
    for meta in runs.glob(f"{session_id[:8]}-*/meta.json"):
        m = json.loads(meta.read_text())
        if m.get("session_id") == session_id:
            found.append((int(m["run_id"].rsplit("-", 1)[1]), meta.parent, m))
    return [(d, m) for _, d, m in sorted(found)]


def open_run(session_id):
    runs = runs_for(session_id)
    if runs and not runs[-1][1].get("ended"):
        return runs[-1]
    return None


def snapshot(cwd, session_id, prompt_id, prompt):
    """Take the base snapshot for a new run. Returns the run dir, or None if nothing was done."""
    root = repo_root(cwd)
    if root is None:
        log(f"snapshot: {cwd} is not a git repository, nothing captured")
        return None
    # ponytail: a turn ends only on a Stop with no background work. A user interrupt fires no Stop,
    # so the next prompt joins the interrupted run. Upgrade: read turnOrigin from the transcript.
    current = open_run(session_id)
    if current:
        log(f"snapshot: run {current[1]['run_id']} still open, prompt {prompt_id} joins it")
        return None
    n = max((int(m["run_id"].rsplit("-", 1)[1]) for _, m in runs_for(session_id)), default=0) + 1
    run_id = f"{session_id[:8]}-{n}"
    run_dir = store() / run_id
    run_dir.mkdir(parents=True)
    base = snapshot_tree(root, f"refs/runbrief/{session_id}/base")
    (run_dir / "request.txt").write_text(prompt)
    meta = {"run_id": run_id, "task_id": None, "model": None, "session_id": session_id, "prompt_id": prompt_id,
            "cwd": str(cwd), "repo_root": str(root), "subdir": os.path.relpath(Path(cwd).resolve(), root.resolve()),
            "started": now(), "ended": None, "base_sha": base, "final_sha": None}
    # A plugin loaded for one session (`--plugin-dir`; Claude Code gives it an "-inline" data dir) is not loaded
    # again by `claude --resume`, so send back passes it on, or the follow-up run would get no brief.
    if os.environ.get("CLAUDE_PLUGIN_DATA", "").endswith("-inline") and os.environ.get("CLAUDE_PLUGIN_ROOT"):
        meta["plugin_dir"] = os.environ["CLAUDE_PLUGIN_ROOT"]
    write_meta(run_dir, meta)
    log(f"snapshot: run {run_id} base {base[:10]} in {root}")
    return run_dir


def write_meta(run_dir, meta):
    (run_dir / "meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")


def finish(cwd, session_id, last_assistant_message, transcript_path, prompt_id=None):
    """Take the final snapshot, bundle both refs, write the run dir. Returns the run dir or None.

    prompt_id is the Stop payload's: after a report-back it is the notification's, not the run's.
    """
    current = open_run(session_id)
    if current is None:
        log(f"finish: no open run for session {session_id}")
        return None
    run_dir, meta = current
    root = Path(meta["repo_root"])
    ref = f"refs/runbrief/{session_id}"
    meta["final_sha"] = snapshot_tree(root, f"{ref}/final")
    git(root, "bundle", "create", str(run_dir / "repo.bundle"), f"{ref}/base", f"{ref}/final")
    (run_dir / "final_message.txt").write_text(last_assistant_message or "")
    meta["transcript_path"] = str(transcript_path) if transcript_path else None
    meta["stop_prompt_id"] = prompt_id or meta["prompt_id"]
    copy_transcript(run_dir, transcript_path)
    meta["model"] = model_of(run_dir / "transcript.jsonl")
    meta["ended"] = now()
    write_meta(run_dir, meta)
    try:   # the page has something to show within a second of Stop (ARCHITECTURE section 5, progress)
        from runbrief import brief
        brief.write_early(run_dir)
    except Exception as e:   # never fail the session over the first brief; `runbrief brief` writes it again
        log(f"finish: first brief.json not written: {type(e).__name__}: {e}")
    log(f"finish: run {meta['run_id']} final {meta['final_sha'][:10]}")
    return run_dir


def copy_transcript(run_dir, transcript_path):
    """Copy the session file and its subagent files (transcript.jsonl, transcript/subagents/*)."""
    if not transcript_path or not Path(transcript_path).exists():
        return
    src = Path(transcript_path)
    shutil.copyfile(src, run_dir / "transcript.jsonl")
    subagents = src.parent / src.stem / "subagents"
    if subagents.is_dir():
        shutil.copytree(subagents, run_dir / "transcript" / "subagents", dirs_exist_ok=True)


def model_of(transcript):
    model = None
    if transcript.exists():
        for line in transcript.read_text().splitlines():
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if obj.get("type") == "assistant" and not obj.get("isSidechain"):
                model = (obj.get("message") or {}).get("model") or model
    return model


def settle(run_dir, timeout=30.0):
    """Background step after Stop: wait until the session file holds this turn's stop marker, recopy it.

    In interactive mode the final assistant text and stop_hook_summary are written only after
    the Stop hook returns (claude-code-facts.md 0.4), so the copy taken in finish() can be short.
    """
    run_dir = Path(run_dir)
    meta = json.loads((run_dir / "meta.json").read_text())
    src = meta.get("transcript_path")
    if not src:
        return run_dir
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if Path(src).exists() and stop_marker_after(Path(src), meta["stop_prompt_id"]):
            break
        time.sleep(0.25)
    else:
        log(f"settle: no stop marker in {src} after {timeout}s, copying what is there")
    copy_transcript(run_dir, src)
    meta["model"] = model_of(run_dir / "transcript.jsonl") or meta.get("model")
    write_meta(run_dir, meta)
    return run_dir


def stop_marker_after(path, prompt_id):
    seen_prompt = False
    for line in path.read_text().splitlines():
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if seen_prompt and obj.get("type") == "system" and obj.get("subtype") == "stop_hook_summary":
            return True
        seen_prompt = seen_prompt or obj.get("promptId") == prompt_id
    return False


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    cmds = {"snapshot": (snapshot, 4, 4), "finish": (finish, 4, 5), "settle": (settle, 1, 1)}
    if not argv or argv[0] not in cmds or not cmds[argv[0]][1] <= len(argv) - 1 <= cmds[argv[0]][2]:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    out = cmds[argv[0]][0](*argv[1:])
    if out:
        print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
