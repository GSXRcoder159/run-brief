"""One full brief through the INSTALLED-tool path: scratch uv tool dir, plugin copied to a cache-style dir,
loaded with --plugin-dir from there (so its hook must use the `runbrief` on PATH), one real task, page checked.
usage: uv run python installed_path.py <scratch dir> <out dir>"""
import json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

REPO = Path("/Users/teammate/dev/UM-CSE/CSE-594/project/run-brief")
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(REPO / "web" / "e2e"))
from runbrief import runner  # noqa: E402
import demo_gate as G  # noqa: E402

D, out = Path(sys.argv[1]), Path(sys.argv[2]).resolve(); out.mkdir(parents=True, exist_ok=True)
tools, bin_, home = D / "tools", D / "bin", D / "home"
r = G.sh("uv", "tool", "install", "--editable", str(REPO), env={**os.environ, "UV_TOOL_DIR": str(tools), "UV_TOOL_BIN_DIR": str(bin_)})
print("install rc", r.returncode, r.stderr.strip().splitlines()[-1:])
cache = D / "plugins" / "cache" / "run-brief" / "run-brief" / "0.1.0"
shutil.copytree(REPO / "plugin", cache)
work = Path(tempfile.mkdtemp(prefix="rb-installed-", dir=Path.home() / "runbrief-demo"))
runner.make_workdir(work / "payhook"); work = work / "payhook"
port = 8421
env = {k: v for k, v in runner.clean_env("").items() if not k.startswith("RUNBRIEF_")}
env["PATH"] = os.pathsep.join([str(bin_), *[p for p in env["PATH"].split(os.pathsep) if "run-brief" not in p]])
env.update(RUNBRIEF_HOME=str(home), RUNBRIEF_PORT=str(port))
print("runbrief on PATH:", shutil.which("runbrief", path=env["PATH"]))
task = "csv-timezone"
cmd = ["claude", "-p", runner.request_of("corpus", task), "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config",
       "--plugin-dir", str(cache), "--permission-mode", "acceptEdits", "--settings", json.dumps(runner.settings(work)),
       "--max-turns", "100", "--output-format", "json"]
G.stop_server(port)
t = time.monotonic()
agent = G.sh(*cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, timeout=20 * 60)
stop = time.monotonic()
res = json.loads(agent.stdout) if agent.stdout.strip().startswith("{") else {}
row = {"task": task, "agent_s": round(stop - t, 1), "agent_ok": res.get("subtype") == "success", "cost_usd": res.get("total_cost_usd")}
runs = sorted((home / "runs").glob("*/meta.json"), key=lambda p: p.stat().st_mtime)
run_dir = runs[-1].parent
page = None
first = evidence = full = None
while time.monotonic() - stop < 600:
    try:
        b = json.loads((run_dir / "brief.json").read_text())
    except (OSError, ValueError):
        b = {}
    now = round(time.monotonic() - stop, 1)
    first = first or (b and now)
    if page is None and G.sh("curl", "-sf", f"http://127.0.0.1:{port}/api/health").returncode == 0:
        row["server_up_s"] = now
        page = subprocess.Popen(["node", "-e", G.PAGE, f"http://127.0.0.1:{port}/#/run/{run_dir.name}", str(out / "installed.png")],
                                cwd=REPO / "web" / "e2e", stdout=subprocess.PIPE, text=True)
    p = b.get("progress") or {}
    evidence = evidence or (p.get("evidence") == "done" and now)
    if p and all(v in ("done", "failed") for v in p.values()) and (b.get("second_opinion") or {}).get("state") in ("done", "failed"):
        full = now
        break
    time.sleep(0.25)
row.update(run_id=run_dir.name, first_brief_s=first, evidence_s=evidence, full_brief_s=full, progress=b.get("progress"),
           second_opinion=(b.get("second_opinion") or {}).get("model"),
           statuses=[x["status"] for x in b["request"]["parts"]])
row["page"] = json.loads(page.communicate(timeout=420)[0].strip().splitlines()[-1])
row["plugin_dir_in_meta"] = json.loads((run_dir / "meta.json").read_text()).get("plugin_dir")
log = (home / "hook.log").read_text() if (home / "hook.log").exists() else ""
row["runbrief_resolves_to_scratch_bin"] = shutil.which("runbrief", path=env["PATH"]) == str(bin_ / "runbrief")
row["plugin_dir_is_cache_copy"] = row["plugin_dir_in_meta"] == str(cache)
row["did_not_run_in_log"] = "did not run" in log
row["traceback_in_hook_log"] = "Traceback" in log
row["module_not_found"] = "ModuleNotFoundError" in log or "command not found" in log
shutil.copy(home / "hook.log", out / "hook.log") if (home / "hook.log").exists() else None
G.stop_server(port)
G.sh("uv", "tool", "uninstall", "runbrief", env={**os.environ, "UV_TOOL_DIR": str(tools), "UV_TOOL_BIN_DIR": str(bin_)})
print(json.dumps(row, indent=1))
(out / "result.json").write_text(json.dumps(row, indent=1))
