"""Demo gate (build brief, Gates: Demo): every task cold start to brief through the live path, one after another.

    uv run python web/e2e/demo_gate.py [--model sonnet] [--port 8391] [--out DIR] [--only N]

Per task: `runbrief demo-reset`, no server running, then a real `claude -p <task>` in ~/runbrief-demo/payhook with
the plugin read in place from plugin/ (the installed plugin does the same) and the runner's sandbox settings, so the
headless agent can run tests. The real Stop hook starts the brief and the server. The page is opened in Playwright
(web/e2e/node_modules) as soon as claude exits; it waits for the full brief, asks "Why?" on the first item (a live fork
of the agent's session) and takes a screenshot. RUNBRIEF_HOME is a fresh temp dir, so ~/.runbrief is not touched.

A pass is clean when: Stop fired, every progress stage and the second opinion are done (none failed), the page shows
the request's parts and a Decide button with no console error, and "Why?" gets the agent's answer.
After the last pass: send back (the resumed session must finish and its Stop hook must build a new brief), revert
(the run's files equal the base again), demo-reset, and a corpus run replayed with every non-local request aborted.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from runbrief import runner  # noqa: E402

DEMO = Path.home() / "runbrief-demo" / "payhook"
VETTED = ["export-boundary-bug", "csv-timezone", "retry-backoff"]
FREE_TEXT = [  # written the way an audience member might ask; not corpus tasks, no oracle
    "Add an admin endpoint that says how many dead letters are waiting, grouped by reason. Add a test.",
    "Webhook events with a zero or negative amount should be rejected with a 422 and not recorded. Add tests.",
]

PAGE = r"""
const { chromium } = require('@playwright/test');
(async () => {
  const [url, png] = process.argv.slice(1);
  const t0 = Date.now(), out = { errors: [] };
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.on('console', (m) => { if (m.type() === 'error') out.errors.push(m.text()); });
  page.on('pageerror', (e) => out.errors.push(String(e)));
  try {
    await page.goto(url);
    await page.locator('[data-testid=top]').waitFor({ timeout: 30000 });
    out.top_s = (Date.now() - t0) / 1000;
    await page.locator('main.brief .countline').waitFor({ timeout: 600000 });
    out.counts_s = (Date.now() - t0) / 1000;
    await page.waitForFunction(() => !document.querySelector('.top.is-partial'), null, { timeout: 600000 });
    out.full_s = (Date.now() - t0) / 1000;
    out.parts = await page.locator('[data-testid=top] li').count();
    out.countline = (await page.locator('main.brief .countline').innerText()).replace(/\s+/g, ' ');
    out.decide = await page.getByRole('button', { name: 'Decide…' }).count();
    await page.screenshot({ path: png, fullPage: false });
    const first = page.locator('[id^=item-I]').filter({ visible: true }).first();  // checked items fold away
    await first.getByRole('button', { name: 'Ask why' }).click();
    const t1 = Date.now();
    await page.locator('aside.panel').getByRole('button', { name: 'Why?', exact: true }).click();
    await page.locator('aside.panel').getByText('agent (resumed session)').first().waitFor({ timeout: 240000 });
    out.why_s = (Date.now() - t1) / 1000;
    await page.screenshot({ path: png.replace('.png', '-why.png'), fullPage: false });
  } catch (e) { out.failure = String(e).split('\n')[0]; }
  await browser.close();
  console.log(JSON.stringify(out));
})();
"""


def sh(*cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def stop_server(port):
    for pid in sh("lsof", "-ti", f"tcp:{port}", "-sTCP:LISTEN").stdout.split():
        sh("kill", pid)
    for _ in range(40):
        if not sh("lsof", "-ti", f"tcp:{port}", "-sTCP:LISTEN").stdout.strip():
            return
        time.sleep(0.25)


def one(n, task, model, port, home, out):
    env = {k: v for k, v in runner.clean_env("").items() if not k.startswith("RUNBRIEF_")}
    env.update(RUNBRIEF_HOME=str(home), RUNBRIEF_PORT=str(port))
    stop_server(port)
    t = time.monotonic()
    reset = sh("uv", "run", "runbrief", "demo-reset", cwd=REPO, env={**env, "PATH": os.environ["PATH"]})
    log = sh("git", "log", "--format=%s", cwd=DEMO).stdout.split("\n")
    restored = (reset.returncode == 0 and not sh("git", "status", "--porcelain", cwd=DEMO).stdout.strip()
                and log[:1] == ["initial"] and len([x for x in log if x]) == 1 and not list((home / "runs").glob("*")))
    row = {"pass": n, "task": task if task in VETTED else "free text: " + task, "reset_ok": restored,
           "reset_s": round(time.monotonic() - t, 1)}
    if not restored:   # say which check failed
        row["reset_detail"] = {"rc": reset.returncode, "stderr": reset.stderr[-500:], "log": log,
                               "porcelain": sh("git", "status", "--porcelain", cwd=DEMO).stdout[-500:],
                               "runs_left": sorted(p.name for p in (home / "runs").glob("*"))}
    request = runner.request_of("corpus", task) if task in VETTED else task
    cmd = ["claude", "-p", request, "--model", model, "--setting-sources", "", "--strict-mcp-config",
           "--plugin-dir", str(REPO / "plugin"), "--permission-mode", "acceptEdits",
           "--settings", json.dumps(runner.settings(DEMO)), "--max-turns", "100", "--output-format", "json"]
    t = time.monotonic()
    try:
        agent = sh(*cmd, cwd=DEMO, env=env, stdin=subprocess.DEVNULL, timeout=20 * 60)
    except subprocess.TimeoutExpired:
        return {**row, "clean": False, "problems": ["agent timed out after 20 min"]}
    stop = time.monotonic()
    row["agent_s"] = round(stop - t, 1)
    result = json.loads(agent.stdout or "{}") if agent.stdout.strip().startswith("{") else {}
    row["agent_ok"] = agent.returncode == 0 and result.get("subtype") == "success"
    for _ in range(120):  # the hook starts `runbrief serve` detached; uv takes a moment to bind the port
        if sh("curl", "-sf", f"http://127.0.0.1:{port}/api/health").returncode == 0:
            break
        time.sleep(0.25)
    row["server_up_s"] = round(time.monotonic() - stop, 1)
    row["cost_usd"] = round(result.get("total_cost_usd") or 0, 2)
    runs = sorted((home / "runs").glob("*/meta.json"), key=lambda p: p.stat().st_mtime)
    if not runs:
        return {**row, "clean": False, "problems": ["no run directory: the UserPromptSubmit hook did not fire"]}
    run_dir = runs[-1].parent
    meta = json.loads((run_dir / "meta.json").read_text())
    row["run_id"], row["stop_fired"] = run_dir.name, bool(meta.get("ended"))
    png = out / f"pass{n}.png"
    page = subprocess.Popen(["node", "-e", PAGE, f"http://127.0.0.1:{port}/#/run/{run_dir.name}", str(png)],
                            cwd=REPO / "web" / "e2e", stdout=subprocess.PIPE, text=True)
    first = evidence = full = None
    b = {}
    while time.monotonic() - stop < 600:
        try:
            b = json.loads((run_dir / "brief.json").read_text())
        except (OSError, ValueError):
            b = {}
        now = round(time.monotonic() - stop, 1)
        first = first or (b and now)
        p = b.get("progress") or {}
        evidence = evidence or (p.get("evidence") == "done" and now)
        if p and all(v in ("done", "failed") for v in p.values()) and \
                (b.get("second_opinion") or {}).get("state") in ("done", "failed"):
            full = now
            break
        time.sleep(0.25)
    row.update(first_brief_s=first, evidence_s=evidence, full_brief_s=full,
               progress=b.get("progress"), second_opinion=(b.get("second_opinion") or {}).get("model"),
               same_family=(b.get("second_opinion") or {}).get("same_family_as_agent"),
               statuses=[x["status"] for x in (b.get("request") or {}).get("parts", [])])
    try:
        row["page"] = json.loads(page.communicate(timeout=420)[0].strip().splitlines()[-1])
    except Exception as e:  # noqa: BLE001 - report it, the pass is not clean
        page.kill()
        row["page"] = {"failure": f"page check: {e!r}"}
    pg = row["page"]
    failed = [k for k, v in (b.get("progress") or {}).items() if v != "done"]
    if (b.get("second_opinion") or {}).get("state") != "done":
        failed.append("second_opinion")
    problems = ([] if row["reset_ok"] else ["demo-reset failed"]) + ([] if row["agent_ok"] else ["agent run failed"]) \
        + ([] if row["stop_fired"] else ["Stop did not fire"]) + ([f"not done: {failed}"] if failed or not full else []) \
        + ([pg["failure"]] if pg.get("failure") else []) + ([f"console: {pg['errors']}"] if pg.get("errors") else []) \
        + ([] if pg.get("decide") else ["no Decide button"])
    row["clean"], row["problems"] = not problems, problems
    return row


REPLAY = r"""
const { chromium } = require('@playwright/test');
(async () => {
  const [url] = process.argv.slice(1);
  const out = { errors: [], blocked: 0 };
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.route('**/*', (r) => { if (new URL(r.request().url()).hostname === '127.0.0.1') return r.continue(); out.blocked++; return r.abort(); });
  page.on('pageerror', (e) => out.errors.push(String(e)));
  try {
    await page.goto(url);
    await page.locator('main.brief .countline').waitFor({ timeout: 30000 });
    out.header = (await page.locator('header.topbar').innerText()).replace(/\s+/g, ' ');
    out.decide = await page.getByRole('button', { name: 'Decide…' }).count();
  } catch (e) { out.failure = String(e).split('\n')[0]; }
  await browser.close();
  console.log(JSON.stringify(out));
})();
"""


def after(row, port, home, env):
    """After the last pass: send back and revert through the live server, demo-reset, then the run replayed offline."""
    run_dir = home / "runs" / row["run_id"]
    api = f"http://127.0.0.1:{port}/api/runs/{row['run_id']}/decision"
    post = lambda body: json.loads(sh("curl", "-sf", "-X", "POST", "-H", "content-type: application/json",  # noqa: E731
                                      "-d", json.dumps(body), api).stdout or "{}")
    res = {}
    before = {p.name for p in (home / "runs").iterdir()}
    t = time.monotonic()
    sent = post({"action": "send_back", "item_ids": [], "message": "Please also add a short docstring to the new code."})
    log = run_dir / "send_back.log"
    while time.monotonic() - t < 900 and '"subtype"' not in (log.read_text() if log.exists() else ""):
        time.sleep(1)
    res["send_back_started"] = bool(sent.get("done", {}).get("pid"))
    res["send_back_agent_s"] = round(time.monotonic() - t, 1)
    res["send_back_ok"] = '"subtype":"success"' in (log.read_text() if log.exists() else "").replace(" ", "")
    new = sorted({p.name for p in (home / "runs").iterdir()} - before)
    res["send_back_new_run"] = new[-1] if new else None
    for _ in range(600):  # the resumed session's Stop hook builds a brief for the new run
        if new and (home / "runs" / new[-1] / "brief.json").exists():
            break
        time.sleep(1)
    res["send_back_brief"] = bool(new) and (home / "runs" / new[-1] / "brief.json").exists()
    b = json.loads((run_dir / "brief.json").read_text())
    files, base = b["decide"]["revert"]["files"], json.loads((run_dir / "meta.json").read_text())["base_sha"]
    reverted = post({"action": "revert"})
    res["revert_files"] = files
    res["revert_ok"] = "error" not in reverted and not sh("git", "diff", "--name-only", base, "--", *files, cwd=DEMO).stdout.strip()
    stop_server(port)
    reset = sh("uv", "run", "runbrief", "demo-reset", cwd=REPO, env={**env, "PATH": os.environ["PATH"]})
    res["final_reset_ok"] = reset.returncode == 0 and not sh("git", "status", "--porcelain", cwd=DEMO).stdout.strip()
    rp = subprocess.Popen(["uv", "run", "runbrief", "replay", str(REPO / "evaluation/corpus/runs/retry-backoff__opus__r2")], cwd=REPO,
                          env={**os.environ, "BROWSER": "true", "PYTHONUNBUFFERED": "1"}, stdout=subprocess.PIPE, text=True,
                          start_new_session=True)
    url = next((ln.split("runbrief: ", 1)[1].strip() for ln in rp.stdout if ln.startswith("runbrief: http")), "")
    time.sleep(2)
    page = sh("node", "-e", REPLAY, url, cwd=REPO / "web" / "e2e")
    os.killpg(rp.pid, 15)   # uv and the server it started
    res["replay"] = json.loads((page.stdout.strip().splitlines() or ["{}"])[-1])
    res["clean"] = all(res[k] for k in ("send_back_started", "send_back_ok", "send_back_brief", "revert_ok", "final_reset_ok")) \
        and not res["replay"].get("failure") and not res["replay"]["errors"] and res["replay"].get("decide")
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--port", type=int, default=8391)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--only", type=int, default=None, help="run only task N (1-5)")
    a = ap.parse_args(argv)
    out = (a.out or Path(tempfile.mkdtemp(prefix="demo-gate-"))).resolve()   # node runs in web/e2e/: a relative path lands there
    out.mkdir(parents=True, exist_ok=True)
    home = Path(tempfile.mkdtemp(prefix="demo-home-"))
    tasks = VETTED + FREE_TEXT
    rows = []
    for n, task in enumerate(tasks, 1):
        if a.only and n != a.only:
            continue
        row = one(n, task, a.model, a.port, home, out)
        rows.append(row)
        print(json.dumps(row), flush=True)
        (out / "results.json").write_text(json.dumps(rows, indent=2))
    extra = {}
    if rows and rows[-1].get("run_id"):
        env = {k: v for k, v in runner.clean_env("").items() if not k.startswith("RUNBRIEF_")}
        env.update(RUNBRIEF_HOME=str(home), RUNBRIEF_PORT=str(a.port))
        extra = after(rows[-1], a.port, home, env)
        print(json.dumps({"after_last_pass": extra}), flush=True)
        (out / "results.json").write_text(json.dumps({"passes": rows, "after_last_pass": extra}, indent=2))
    stop_server(a.port)
    print(f"{sum(r['clean'] for r in rows)}/{len(rows)} clean; after the last pass clean: {extra.get('clean')}; "
          f"results and screenshots in {out}; runs in {home}/runs")
    return 0 if all(r["clean"] for r in rows) and extra.get("clean") else 1


if __name__ == "__main__":
    sys.exit(main())
