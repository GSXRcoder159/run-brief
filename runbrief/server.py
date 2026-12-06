"""Local server: the page (web/dist), the run stores, ask-why and the decision actions (ARCHITECTURE section 1).

    runbrief serve [--store DIR ...] [--port 8377]     live runs from capture.store(), plus any stored runs
    runbrief replay <run_dir or store>                  one store, nothing live, opens the browser
    runbrief serve --hosted [--port 8080]               public: examples/ and the study, nothing live (docs/HOSTING.md)

A run in the live store is served in live mode: ask-why forks the agent's own session, send back resumes it,
revert restores files. Everything else is replay (or study, if its brief says so) and decisions are only recorded.
Never opens evaluation/oracle/, evaluation/heldout/, score.json or a held-out run (section 7).
"""
from __future__ import annotations

import hmac
import io
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import time
import webbrowser
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel

from runbrief import capture

REPO = Path(__file__).resolve().parents[1]
DIST = REPO / "web" / "dist"
W = json.loads((Path(__file__).with_name("words.json")).read_text())
RUN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
HELDOUT = re.compile(r"h\d+__")  # held-out runs sit in evaluation/corpus/runs (evaluation/docs/CORPUS.md); never opened here
STALE_S = 600  # a live run with no brief.json this long after Stop: the builder failed, stop polling
WHY_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["answer", "cites", "case_against"],
              "properties": {"answer": {"type": "string"}, "case_against": {"type": "string"},
                             "cites": {"type": "array", "minItems": 1, "items": {"type": "string"}}}}
# Unattended edits without a permission-skipping flag: claude-code-facts.md section 5. Bash runs only inside the
# sandbox (writes confined to the working directory), edits are accepted, anything else is denied, not asked.
SEND_BACK_SETTINGS = {"sandbox": {"enabled": True, "autoAllowBashIfSandboxed": True, "failIfUnavailable": True,
                                  "allowUnsandboxedCommands": False, "network": {"allowedDomains": ["*"]},
                                  "filesystem": {"allowWrite": [os.environ.get("UV_CACHE_DIR")
                                                                or str(Path.home() / ".cache" / "uv")]}}}
# Hosted mode (docs/HOSTING.md): only these routes answer; every other route (live ask-why, and any route added
# later) is refused with 403 by hosted_guard. The static page is a mount, not a route, and serves only web/dist.
HOSTED_ALLOW = {("GET", "/api/health"), ("GET", "/runs/index.json"), ("GET", "/runs/{run_id}/brief.json"),
                ("GET", "/runs/{run_id}/why.json"), ("POST", "/api/runs/{run_id}/decision"),  # accepted, discarded
                ("POST", "/api/study/export"), ("GET", "/api/study/exports"), ("GET", "/api/study/exports.zip")}
PARTICIPANT = re.compile(r"P\d{2,3}|PILOT\d{1,3}")  # docs/STUDY.md: P01, P02, ... and PILOT1
STUDY_SCHEMAS = {"runbrief-study/1", "runbrief-study/2"}  # /1 the 45-minute design, /2 the short self-serve one
EXPORT_MAX = 2 * 1024 * 1024
DISK_MIN_FREE = 50 * 1024 * 1024


class WhyBody(BaseModel):
    item_id: str = ""
    question: str


class DecisionBody(BaseModel):
    action: Literal["accept", "send_back", "revert"]
    item_ids: list[str] = []
    message: str = ""
    reason: str = ""
    answer: str = ""
    set_aside: dict[str, str] = {}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text())
    except FileNotFoundError:
        return default


def git(root, *args, check=True):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=check)


# ---------------------------------------------------------------- runs and briefs

def find_runs(stores):
    """run id -> run dir across the stores, first store wins. Held-out runs are skipped by name, unopened."""
    out = {}
    for store in stores:
        for d in sorted(Path(store).iterdir()) if Path(store).is_dir() else []:
            if (d.is_dir() and RUN_ID.fullmatch(d.name) and not HELDOUT.match(d.name) and d.name not in out
                    and ((d / "brief.json").is_file() or (d / "meta.json").is_file())):
                out[d.name] = d
    return out


def follow_ups(runs):
    """follow-up run id -> the run whose Send back started it. A Send back resumes the same session, so its
    follow-up is that session's next captured run after the send-back record in decision.json."""
    def num(m):
        try:
            return int(str(m.get("run_id", "")).rsplit("-", 1)[1])
        except (IndexError, ValueError):
            return None
    metas = {rid: read_json(d / "meta.json", {}) or {} for rid, d in runs.items()}
    out = {}
    for rid, d in runs.items():
        sent = [r for r in read_json(d / "decision.json", []) or [] if r.get("action") == "send_back" and r.get("done")]
        sid, n = metas[rid].get("session_id"), num(metas[rid])
        if not sent or not sid or n is None:
            continue
        at = min(r.get("at") or "" for r in sent)
        # started after the first send back (same ISO format as capture.now()): a prompt typed earlier is not it
        later = sorted((num(m), k) for k, m in metas.items() if m.get("session_id") == sid and (num(m) or 0) > n
                       and (m.get("started") or m.get("ended") or "") >= at)
        if later:
            out[later[0][1]] = rid
    return out


def mode_of(run_dir, live_store, brief=None):
    if live_store and run_dir.parent.resolve() == Path(live_store).resolve():
        return "live"
    return "study" if (brief or {}).get("mode") == "study" else "replay"


def placeholder(run_dir):
    """What the page shows when brief.json is missing (capture.finish normally writes a first one at Stop):
    brief.early plus evidence.json when there. Never written to disk."""
    from runbrief import brief as BR

    b = BR.early(run_dir)
    evidence = read_json(run_dir / "evidence.json")
    if evidence:
        b["evidence"] = flatten(evidence)
        b["progress"]["evidence"] = "done"
    return b


def stop_waiting(b, run_dir):
    """A live run whose builder has not finished STALE_S after Stop has failed: stop the page polling."""
    ended = read_json(run_dir / "meta.json", {}).get("ended")
    if ended and time.time() - datetime.fromisoformat(ended).timestamp() > STALE_S:
        b["progress"] = {k: "failed" if v in ("pending", "running") else v for k, v in b["progress"].items()}
    return b


def flatten(evidence):
    """evidence.json -> {id: record} for everything that has an id (section 3)."""
    out = {}

    def walk(x):
        if isinstance(x, dict):
            if isinstance(x.get("id"), str):
                out.setdefault(x["id"], x)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk({k: v for k, v in evidence.items() if k != "index"})
    return out


# ---------------------------------------------------------------- live actions

def agent_env():
    """The caller's env minus anything from an enclosing Claude Code session or run-brief's own nesting guard,
    so the resumed agent's plugin hooks fire and its follow-up run gets its own brief."""
    keep = {"CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CONFIG_DIR"}
    env = {k: v for k, v in os.environ.items()
           if k in keep or not k.startswith(("CLAUDE", "RUNBRIEF_NESTED", "VIRTUAL_ENV"))}
    venv_bin = str(REPO / ".venv" / "bin")
    env["PATH"] = os.pathsep.join(p for p in env.get("PATH", "").split(os.pathsep) if p != venv_bin)
    return env


def ask_fork(meta, brief, item, question, timeout=180):
    """Ask the agent itself a free question, in a fork of its session: it answers from its own context and the
    original transcript is not changed (claude-code-facts.md section 4). builder.why only pre-records the two
    fixed questions, so this is the live one; the call goes through builder.claude_json (guard flags, no
    session file for the fork). Instructions go in the prompt: a fork keeps the recorded system prompt.
    Cites must be step ids of this run; others are dropped."""
    steps = {k: v for k, v in brief["evidence"].items() if re.fullmatch(r"X\d+", k)}
    lines = [f"{k}: {(v.get('words') or v.get('command') or '')[:160]}" for k, v in steps.items()]
    scope = (f"The reviewer is looking at this item of the brief.\nItem: {item['headline']}\n"
             f"What was looked for: {item.get('looked_for', '')}\nWhat was found: {item.get('found', '')}\n") if item else ""
    prompt = (f"A reviewer is checking the run you just finished. {scope}\nQuestion: {question}\n\n"
              "Answer only from what you did and saw in this session. Do not run any tools. Answer in the first "
              "person, in 2 or 3 plain sentences, with no file paths, names from the code or code.\n"
              'In "cites" list the ids of the steps below that show what you say (at least one).\n'
              'In "case_against" give, in 2 or 3 plain sentences in the third person, the strongest reason your '
              "answer, or the change itself, could be wrong.\n\n"
              "Steps of your run:\n" + "\n".join(lines))
    from runbrief import builder
    try:
        ans, call = builder.claude_json("ask-why", "", prompt, WHY_SCHEMA, model=meta.get("model") or builder.MODEL,
                                        extra=["--resume", meta["session_id"], "--fork-session"], timeout=timeout)
    except builder.ModelError as e:  # a 429 or usage limit lands here too; reported, never retried
        raise HTTPException(502, f"the agent's session did not answer: {e}")
    return {"answer": ans["answer"], "cites": [c for c in ans["cites"] if c in steps],
            "case_against": ans["case_against"], "model": call["model"]}


def send_back(run_dir, meta, message):
    """Resume the agent's own session in its working directory with exactly this message, detached.
    The message goes in on stdin so it is never read as a flag; it is also kept in send_back.txt."""
    (run_dir / "send_back.txt").write_text(message)
    cmd = ["claude", "-p", "--resume", meta["session_id"], "--permission-mode", "acceptEdits",
           "--settings", json.dumps(SEND_BACK_SETTINGS), "--output-format", "json"]
    if meta.get("plugin_dir"):   # loaded for that session only: load it again, so the follow-up gets a brief
        cmd += ["--plugin-dir", meta["plugin_dir"]]
    with open(run_dir / "send_back.txt") as stdin, open(run_dir / "send_back.log", "ab") as out:
        p = subprocess.Popen(cmd, cwd=meta["cwd"], env=agent_env(), stdin=stdin, stdout=out, stderr=out,
                             start_new_session=True)
    return {"pid": p.pid, "cwd": meta["cwd"], "log": str(run_dir / "send_back.log")}


def revert(run_dir, meta, files):
    """Restore exactly these repo paths to the run's base snapshot. First the current tree goes to
    refs/runbrief/<session>/pre-revert. Index, HEAD and every other file are left alone."""
    root, base = Path(meta["repo_root"]).resolve(), meta["base_sha"]
    if git(root, "cat-file", "-e", f"{base}^{{tree}}", check=False).returncode:  # gc'd or another clone
        git(root, "bundle", "unbundle", str((run_dir / "repo.bundle").resolve()))
    ref = f"refs/runbrief/{meta['session_id']}/pre-revert"
    capture.snapshot_tree(root, ref)
    done = []
    for f in files:
        target = (root / f).resolve()
        if not target.is_relative_to(root) or target == root:
            raise HTTPException(400, f"not a path inside the repository: {f}")
        entry = git(root, "ls-tree", base, "--", f).stdout.decode().split()
        if entry:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.unlink(missing_ok=True)
            target.write_bytes(git(root, "cat-file", "blob", entry[2]).stdout)
            target.chmod(0o755 if entry[0] == "100755" else 0o644)
            done.append({"path": f, "restored": True})
        else:
            target.unlink(missing_ok=True)
            done.append({"path": f, "restored": False, "removed": True})
    undo = f"git -C '{root}' restore --source={ref} --worktree -- " + " ".join(f"'{f}'" for f in files)
    return {"files": done, "saved_to": ref, "undo": undo}


# ---------------------------------------------------------------- app

def data_dir():
    """Where study exports go: RUNBRIEF_DATA (the volume when hosted), else <home>/study."""
    return Path(os.environ.get("RUNBRIEF_DATA") or capture.home() / "study")


def admin(request: Request):
    """Bearer RUNBRIEF_ADMIN_TOKEN; the admin routes do not exist (404) while it is unset."""
    token = os.environ.get("RUNBRIEF_ADMIN_TOKEN", "")
    if not token:
        raise HTTPException(404, "Not Found")
    scheme, _, given = request.headers.get("authorization", "").partition(" ")
    if scheme != "Bearer" or not hmac.compare_digest(given.encode(), token.encode()):
        raise HTTPException(401, "a valid admin token is needed", headers={"WWW-Authenticate": "Bearer"})


def create_app(stores, live_store=None, dist=DIST, hosted=False):
    def hosted_guard(request: Request):
        route = request.scope.get("route")
        if hosted and (request.method, getattr(route, "path", "")) not in HOSTED_ALLOW:
            raise HTTPException(403, "not available on the hosted page")

    off = {"docs_url": None, "redoc_url": None, "openapi_url": None} if hosted else {}
    app = FastAPI(title="runbrief", dependencies=[Depends(hosted_guard)], **off)
    if hosted:
        live_store = None   # nothing live: no agent, no subprocess, no file outside the data dir is written
    else:
        # Live actions start an agent and rewrite files: answer only to this machine's names (no DNS rebinding).
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.middleware("http")
    async def headers(request, call_next):
        r = await call_next(request)
        r.headers["X-Content-Type-Options"] = "nosniff"
        if request.url.path in ("/", "/index.html"):
            r.headers["Cache-Control"] = "no-store"   # a redeploy is seen at once; the hashed assets may cache
        return r

    stores = list(dict.fromkeys(Path(s).resolve() for s in ([live_store] if live_store else []) + list(stores)))

    def run(run_id):
        d = find_runs(stores).get(run_id) if RUN_ID.fullmatch(run_id) else None
        if d is None:
            raise HTTPException(404, f"no run {run_id}")
        return d

    def brief_of(d):
        try:
            b = read_json(d / "brief.json")
        except ValueError:  # caught mid-write; the page polls again
            raise HTTPException(503, "the brief is being written")
        b = b or placeholder(d)
        b["mode"] = mode_of(d, live_store, b)
        return stop_waiting(b, d) if b["mode"] == "live" else b

    @app.get("/api/health")
    def health():
        if hosted:
            return {"app": "runbrief", "hosted": True}
        return {"app": "runbrief", "stores": [str(s) for s in stores], "live_store": str(live_store or ""),
                "pid": os.getpid()}

    @app.get("/runs/index.json")
    def index():
        # the page sorts by what needs the user; the finish time tells runs with the same request apart
        runs = find_runs(stores)
        parents = follow_ups(runs)
        return {"runs": [{"id": rid, "ended": (read_json(d / "meta.json", {}) or {}).get("ended") or "",
                          **({"follow_up_of": parents[rid]} if rid in parents else {})}
                         for rid, d in runs.items()]}

    @app.get("/runs/{run_id}/brief.json")
    def brief(run_id: str):
        return brief_of(run(run_id))

    @app.get("/runs/{run_id}/why.json")
    def why_file(run_id: str):
        return read_json(run(run_id) / "why.json", {})

    @app.post("/api/runs/{run_id}/why")
    def why(run_id: str, body: WhyBody):
        d = run(run_id)
        b = brief_of(d)
        item = next((it for it in b["items"] if it["id"] == body.item_id), None)
        if body.item_id and item is None:
            raise HTTPException(404, f"no item {body.item_id} in this brief")
        if b["mode"] != "live":
            key = {W["actions"]["why_preset"]: "why", W["actions"]["how_preset"]: "how"}.get(body.question)
            recorded = (read_json(d / "why.json", {}).get(body.item_id) or {}).get(key)
            if not recorded:
                raise HTTPException(404, "no recorded answer to this question in this run")
            return recorded
        return ask_fork(read_json(d / "meta.json", {}), b, item, body.question)

    @app.post("/api/runs/{run_id}/decision")
    def decision(run_id: str, body: DecisionBody):
        """Live: acted on and kept in the run dir. Replay and study: only recorded, under <home>/decisions, so
        a stored run (the corpus, a frozen stimulus that no store serves) is never written to."""
        if not RUN_ID.fullmatch(run_id) or HELDOUT.match(run_id):
            raise HTTPException(404, f"no run {run_id}")
        d = find_runs(stores).get(run_id)
        b = brief_of(d) if d else {"mode": "study"}   # only a study page posts for a run no store has
        record = {**body.model_dump(), "at": now(), "mode": b["mode"]}
        if hosted:
            return record   # a public page: one visitor's decision must not change what the next one sees
        if b["mode"] != "live":
            log = capture.home() / "decisions" / f"{run_id}.json"
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text(json.dumps([*read_json(log, []), record], indent=2) + "\n")
            return record
        meta = read_json(d / "meta.json", {})
        try:
            if body.action == "send_back":
                if not body.message.strip():
                    raise HTTPException(400, "send back needs a message")
                record["done"] = send_back(d, meta, body.message)
            elif body.action == "revert":
                record["done"] = revert(d, meta, b["decide"]["revert"]["files"])
        except Exception as e:
            record["error"] = getattr(e, "detail", None) or f"{type(e).__name__}: {e}"
            raise
        finally:
            history = read_json(d / "decision.json", [])
            (d / "decision.json").write_text(json.dumps([*history, record], indent=2) + "\n")
        return record

    @app.post("/api/study/export")
    async def study_export(request: Request):
        """A participant's session export (docs/STUDY_DATA.md), kept as <data dir>/<participant>-<UTC time>-<rand>.json.
        Every export is a new file; none is ever overwritten."""
        if request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
            raise HTTPException(415, "the export must be sent as application/json")
        if int(request.headers.get("content-length") or 0) > EXPORT_MAX:
            raise HTTPException(413, "the export is too large")
        raw = b""
        async for chunk in request.stream():
            raw += chunk
            if len(raw) > EXPORT_MAX:
                raise HTTPException(413, "the export is too large")
        try:
            body = json.loads(raw)
        except ValueError:
            raise HTTPException(400, "the export is not JSON")
        who = str(body.get("participant") or "") if isinstance(body, dict) else ""
        if not PARTICIPANT.fullmatch(who):
            raise HTTPException(400, "the export needs a participant id like P01 or PILOT1")
        if body.get("schema") not in STUDY_SCHEMAS:
            raise HTTPException(400, f"the export needs schema {' or '.join(sorted(STUDY_SCHEMAS))}")
        d = data_dir()
        d.mkdir(parents=True, exist_ok=True)
        # ponytail: a free-space floor, not a rate limit; add per-IP limits if the volume is ever filled on purpose
        if shutil.disk_usage(d).free < DISK_MIN_FREE:
            raise HTTPException(507, "the study server is out of space")
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        out = d / f"{who}-{stamp}-{secrets.token_hex(3)}.json"
        tmp = d / f".{out.name}.tmp"
        tmp.write_text(json.dumps(body, indent=1, ensure_ascii=False) + "\n")
        try:
            os.link(tmp, out)   # atomic, and fails rather than replace a file of that name
        finally:
            tmp.unlink()
        return {"saved": out.name}

    def exports():
        d = data_dir()
        return sorted(d.glob("*.json")) if d.is_dir() else []

    @app.get("/api/study/exports", dependencies=[Depends(admin)])
    def study_exports():
        return {"exports": [{"name": f.name, "bytes": f.stat().st_size} for f in exports()]}

    @app.get("/api/study/exports.zip", dependencies=[Depends(admin)])
    def study_exports_zip():
        buf = io.BytesIO()   # ponytail: built in memory; fine for a study's worth of exports (a few MB)
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for f in exports():
                z.write(f, f.name)
        return Response(buf.getvalue(), media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="runbrief-study-{now()[:10]}.zip"'})

    if (dist / "index.html").exists():
        app.mount("/", StaticFiles(directory=dist, html=True), name="page")
    return app


def serve(stores, live_store, port, open_path=None, hosted=False):
    import uvicorn
    if not (DIST / "index.html").exists():
        print(f"runbrief: {DIST} is missing. Build the page first: cd web && npm ci && npm run build")
        return 1
    if not port:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}/{open_path or ''}"
    print(f"runbrief: serving {', '.join(str(s) for s in ([live_store] if live_store else []) + list(stores))}")
    print(f"runbrief: {url}")
    if open_path is not None:
        webbrowser.open(url)
    uvicorn.run(create_app(stores, live_store, hosted=hosted), host="0.0.0.0" if hosted else "127.0.0.1", port=port,
                log_level="warning")
    return 0


DEMO = Path.home() / "runbrief-demo" / "payhook"


def demo_reset(dest=DEMO):
    """A fresh demo working copy of evaluation/corpus/service (git repo, uv sync) and no live runs for it. Idempotent."""
    import shutil
    from runbrief import runner
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
        print(f"removed the old demo copy at {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    runner.make_workdir(dest)
    print(f"created {dest}: evaluation/corpus/service, one commit 'initial', uv sync done")
    gone = []
    for d in find_runs([capture.store()]).values():
        if (read_json(d / "meta.json", {}).get("repo_root") or "") == str(dest.resolve()):
            stop_brief(d)
            shutil.rmtree(d)
            gone.append(d.name)
    print(f"cleared {len(gone)} live runs of the demo from {capture.store()}" + (f": {', '.join(gone)}" if gone else ""))
    return 0


def stop_brief(run_dir, wait=5.0):
    """Stop a run's background brief (the hook's process group, in <run>/brief.pid) and its model calls before the
    run is deleted, so it never writes into a deleted directory. Only a group whose leader still names this run."""
    import signal
    try:
        pid = int((Path(run_dir) / "brief.pid").read_text())
        ps = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True).stdout
    except (OSError, ValueError):
        return
    if str(run_dir) not in ps and str(Path(run_dir).resolve()) not in ps:
        return   # finished, or the pid now belongs to something else
    for sig, until in ((signal.SIGTERM, time.monotonic() + wait), (signal.SIGKILL, time.monotonic() + wait)):
        # macOS can answer EPERM, not ESRCH, for a group whose members have exited but are not reaped (demo gate,
        # 2026-12-04: demo-reset died on it twice). Nothing in it can write any more, so that counts as stopped.
        try:
            os.killpg(pid, sig)
        except (ProcessLookupError, PermissionError):
            return
        while time.monotonic() < until:
            try:
                os.killpg(pid, 0)
            except (ProcessLookupError, PermissionError):
                return
            time.sleep(0.05)


def replay(path, port=0):
    """Open a stored run (a run dir) or a store, nothing live, no model calls."""
    path = Path(path).resolve()
    is_run = (path / "brief.json").is_file() or (path / "meta.json").is_file()
    store = path.parent if is_run else path
    return serve([store], None, port, f"#/run/{path.name}" if is_run else "#/")
