"""uv run pytest study/test_study.py: freeze.py never opens score.json, evaluation/oracle/ or evaluation/heldout/."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import freeze  # noqa: E402


def test_freeze_reads_no_answers(tmp_path, monkeypatch):
    run = tmp_path / "corpus" / "runs" / "r1"
    run.mkdir(parents=True)
    brief = {"run_id": "r1", "mode": "replay", "evidence": {}, "agent": {"model": "claude-x", "final_message": "done"}}
    (run / "brief.json").write_text(json.dumps(brief))
    (run / "evidence.json").write_text(json.dumps({
        "diff": {"files": [{"id": "F1", "path": "a.py", "hunks": [{"id": "F1.H1", "text": "+x"}]}]},
        "transcript": {"steps": [{"id": "X1", "n": 1, "words": "ran tests"}]},
    }))
    (run / "score.json").write_text("{}")
    monkeypatch.setattr(freeze, "STUDY", tmp_path / "study")
    opened = []
    sys.addaudithook(lambda ev, args: opened.append(str(args[0])) if ev == "open" and args and isinstance(args[0], (str, Path)) else None)
    freeze.freeze(run, "X1")
    assert not [p for p in opened if "score.json" in p or "/oracle/" in p or "/heldout/" in p]
    out = tmp_path / "study" / "stimuli" / "X1"
    b = json.loads((out / "brief.json").read_text())
    assert b["mode"] == "study" and b["run_id"].startswith("study-") and "X1" not in b["run_id"]
    assert b["agent"] == {"final_message": "done"}  # the agent's model never reaches the page's files
    assert json.loads((out / "diff.json").read_text()) == {"F1": {"path": "a.py"}, "F1.H1": {"text": "+x"}}
    assert json.loads((out / "transcript.json").read_text()) == {"X1": {"n": 1, "words": "ran tests"}}
    assert json.loads((tmp_path / "study" / "stimuli.json").read_text())["slots"]["X1"] == {"source": b["run_id"], "placeholder": False}


def test_scrub_removes_home_paths():
    s = freeze.scrub({"w": "tried to read ~/.claude/projects/-Users-x-work-y/abc.jsonl and /Users/x/work/y/src/a.py"})
    assert s == {"w": "tried to read a Claude Code session file and ~/work/y/src/a.py"}


def test_frozen_stimuli_and_key_are_unchanged():
    """The frozen stimuli and the sealed key are never edited by hand (CONTRIBUTING.md). After a deliberate
    re-freeze (PREREG "How to freeze"), regenerate the manifest with the command in CONTRIBUTING.md."""
    import hashlib
    import re
    root = Path(__file__).resolve().parents[1]
    for line in (root / "study" / "frozen.sha256").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, f"{name} changed since it was frozen"
    prereg = re.search(r"shasum -a 256 study/key/key.json` → `([0-9a-f]{64})`", (root / "docs" / "PREREG.md").read_text())
    assert prereg and prereg.group(1) == hashlib.sha256((root / "study/key/key.json").read_bytes()).hexdigest()
