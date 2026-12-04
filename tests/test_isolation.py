"""Oracle isolation (ARCHITECTURE section 7): the whole pipeline, evidence through brief and why, under an
audit hook. Any open of a path with /oracle/, /heldout/ or a score*.json, or a subprocess whose argv names
one, fails the test. Model calls are subprocesses: their prompts must name none of those either, and the
second opinion's input must not contain the agent's final message (amendment 10)."""

from __future__ import annotations

import os
import re
import shutil
import sys

from runbrief import brief as BR
from runbrief import builder as M
from test_brief import FIX, ROOT, RUN, recorded_exec

FORBIDDEN = re.compile(r"/oracle/|/heldout/|(^|/)score[^/]*\.json$|\boracle/|\bheldout/|score\.json")


def test_pipeline_never_touches_the_oracle(tmp_path, monkeypatch):
    run = tmp_path / RUN
    run.mkdir()
    src = ROOT / "evaluation" / "corpus" / "runs" / RUN
    for name in ("meta.json", "request.txt", "final_message.txt", "transcript.jsonl", "repo.bundle",
                 "score.json", "score.before-audit.json"):   # the score files are bait: never to be opened
        if (src / name).exists():
            shutil.copy(src / name, run / name)
    sent: list = []
    monkeypatch.setattr(M, "_exec", recorded_exec(FIX / f"{RUN}.calls.json", sent))
    monkeypatch.setattr(M, "session_exists", lambda sid: False)
    touched: list = []
    opened: list = []   # positive control: the hook must see the run's own files being opened
    armed = [True]

    def hook(event, args):
        if not armed[0]:
            return
        if event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
            path = os.fsdecode(args[0])
            opened.append(path)
            if FORBIDDEN.search(path):
                touched.append((event, path))
        elif event == "subprocess.Popen":
            argv = " ".join(map(str, args[1] or [])) if len(args) > 1 else ""
            if FORBIDDEN.search(argv):
                touched.append((event, argv))

    sys.addaudithook(hook)   # audit hooks cannot be removed; disarmed in finally
    try:
        brief = BR.build(run, log=lambda s: None)
    finally:
        armed[0] = False
    assert touched == []
    assert any(p.endswith(f"{RUN}/meta.json") for p in opened) and any(p.endswith("transcript.jsonl") for p in opened)
    assert (run / "evidence.json").is_file() and brief["progress"]["links"] == "done"

    assert sent, "no model calls were made"
    for call in sent:
        text = call["stdin"] + " ".join(call["cmd"])
        assert not FORBIDDEN.search(text), call["step"]
        assert call["env_nested"] == "1"
    final = (run / "final_message.txt").read_text()
    so = next(c["stdin"] for c in sent if c["step"] == "second_opinion")
    windows = {final[i:i + 40] for i in range(0, max(len(final) - 40, 0), 10)}
    assert not [w for w in windows if w.strip() and w in so]
