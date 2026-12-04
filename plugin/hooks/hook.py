#!/usr/bin/env python3
"""run-brief hook launcher (stdlib only). The work is in runbrief/hook.py; this finds runbrief, in order:
1. the clone this plugin sits in: `claude --plugin-dir <clone>/plugin`, or a marketplace added from the clone's
   path (`claude plugin install run-brief --marketplace <clone>`), which Claude Code loads in place;
2. a `runbrief` command on PATH (`uv tool install --editable <clone>`): needed only when the marketplace was added
   from GitHub or a git URL, because Claude Code then copies plugin/ to its plugin cache, away from any clone.
Neither: on Stop, one line says how to fix it. Never fails the session: the exit code is always 0.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def main(event):
    if os.environ.get("RUNBRIEF_NESTED"):
        return
    if (REPO / "runbrief" / "__init__.py").is_file():
        sys.path.insert(0, str(REPO))
        from runbrief import hook
        return hook.main(event, ["uv", "run", "--project", str(REPO), "--quiet", "runbrief"])
    exe = shutil.which("runbrief")
    if not exe:
        raise RuntimeError("this copy of the plugin has no clone next to it and no `runbrief` on PATH. Fix: run "
                           "`uv tool install --editable <your run-brief clone>` and restart Claude Code")
    code = subprocess.run([exe, "hook", event]).returncode   # stdin and stdout pass straight through
    if code:
        raise RuntimeError(f"`{exe} hook {event}` exited {code}. Reinstall it with `uv tool install --editable "
                           "--reinstall <run-brief clone>`")


if __name__ == "__main__":
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        main(event)
    except Exception as e:
        if event == "Stop":   # UserPromptSubmit stdout would go into Claude's context
            print(json.dumps({"systemMessage": f"Run brief did not run: {e}."}))
    sys.exit(0)
