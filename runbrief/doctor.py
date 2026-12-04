"""`runbrief doctor`: one line per thing the plugin needs, `ok`, `FAIL` (with the fix) or `note`. Exit 1 on any FAIL."""
import json
import os
import shutil
import socket
import subprocess
import sys
import urllib.request
from pathlib import Path

from runbrief import capture

REPO = Path(__file__).resolve().parents[1]   # the clone (also for `uv tool install --editable`)


def main(argv=None):
    def run(*cmd):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return r.stdout.strip() if r.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            return None

    rows = []   # (status, what, fix)
    for tool, fix in (("claude", "install Claude Code 2.1.292 or newer: https://code.claude.com/docs"),
                      ("uv", "install uv: curl -LsSf https://astral.sh/uv/install.sh | sh"),
                      ("node", "install Node 20 or newer (it brings npm)"),
                      ("git", "install git"),
                      ("python3", "install Python 3.9 or newer as python3 (the hook runs `python3`)")):
        v = shutil.which(tool) and run(tool, "--version")
        rows.append(("ok", f"{tool}: {v.splitlines()[0]}", "") if v else ("FAIL", f"{tool}: not found", fix))

    if shutil.which("claude"):
        auth = run("claude", "auth", "status") or ""
        rows.append(("ok", "claude: logged in", "") if '"loggedIn": true' in auth
                    else ("FAIL", "claude: not logged in", "claude auth login"))

    dist = REPO / "web" / "dist" / "index.html"
    rows.append(("ok", f"page built: {dist.parent}", "") if dist.is_file()
                else ("FAIL", f"page not built: no {dist}", f"cd {REPO / 'web'} && npm ci && npm run build"))

    listed = shutil.which("claude") and run("claude", "plugin", "list", "--json")
    mine = [p for p in json.loads(listed or "[]") if p.get("id", "").startswith("run-brief@")]
    copied = any(not p.get("readFromFolder") for p in mine)   # a GitHub/git install: copied away from the clone
    if not mine:
        rows.append(("note", "plugin: not installed (fine with `claude --plugin-dir`)",
                     f"cd {REPO} && claude plugin install run-brief --marketplace ./"))
    for p in mine:
        where = p.get("readFromFolder") or p.get("installPath")
        rows.append(("ok" if p.get("enabled") else "FAIL", f"plugin: {p['id']} ({p.get('scope')}), loads from {where}",
                     "" if p.get("enabled") else f"claude plugin enable {p['id']}"))

    exe = shutil.which("runbrief")
    if exe and Path(exe).parent == Path(sys.executable).parent:   # `uv run`'s own .venv, not one the hook can see
        exe = None
    if exe:
        rows.append(("ok", f"runbrief on PATH: {exe}", ""))
    else:
        rows.append(("FAIL" if copied else "note", "runbrief: not on PATH" + ("" if copied else " (only a GitHub install needs it)"),
                     f"uv tool install --editable {REPO}, then restart Claude Code"))

    port = int(os.environ.get("RUNBRIEF_PORT") or 8377)
    try:
        socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1) as r:
                h = json.load(r)
        except (OSError, ValueError):
            h = {}
        ours = h.get("app") == "runbrief" and h.get("live_store") == str(capture.store())   # as runbrief/hook.py
        rows.append(("ok", f"port {port}: runbrief serve is running for {capture.store()}", "") if ours else
                    ("FAIL", f"port {port}: used by another program or a run-brief server for another store",
                     f"stop it (lsof -i :{port}), or start Claude Code with RUNBRIEF_PORT=<another port>"))
    except OSError:
        rows.append(("ok", f"port {port}: free (the Stop hook starts the server)", ""))

    rows.append(("ok", "codex: found (second opinion from another model family)", "") if shutil.which("codex") else
                ("note", "codex: not found, the second opinion falls back to Claude and the page says so",
                 "optional: npm install -g @openai/codex, then codex login"))

    for status, what, fix in rows:
        print(f"{status:<4}  {what}" + (f"  fix: {fix}" if fix and status != "ok" else ""))
    return 1 if any(s == "FAIL" for s, _, _ in rows) else 0
