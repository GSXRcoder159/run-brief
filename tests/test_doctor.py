import os
import subprocess
import sys
from pathlib import Path


def test_doctor_prints_one_line_per_check_and_a_fix_for_each_failure(tmp_path):
    """With almost nothing on PATH: claude/uv/node are missing, so it exits 1 and every FAIL line names its fix."""
    r = subprocess.run([sys.executable, "-m", "runbrief.cli", "doctor"], capture_output=True, text=True, timeout=60,
                       cwd=Path(__file__).parents[1], env={**os.environ, "PATH": "/usr/bin:/bin", "RUNBRIEF_PORT": "9"})
    lines = r.stdout.splitlines()
    assert r.returncode == 1
    assert all(l.split()[0] in ("ok", "FAIL", "note") for l in lines)
    assert all("fix: " in l for l in lines if l.startswith("FAIL"))
    for what in ("claude: not found", "uv: not found", "node: not found", "port 9", "codex"):
        assert any(what in l for l in lines), what
