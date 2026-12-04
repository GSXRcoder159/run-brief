# runbrief/

The engine. **You rarely need to read this to change the page.**

- `hook.py`, `capture.py`: what the Claude Code plugin calls when you send a prompt and when Claude stops.
- `evidence/`: runs the tests on the code before and after the change. No model is involved, and the output is byte-identical every time.
- `labels.py`: the only place a label is set (mirrored by `web/src/labels.ts`).
- `builder.py`, `brief.py`: the model layer (links and words only) and the `brief.json` the page reads.
- `server.py`: serves the page, the runs and the actions (Ask why, Accept, Send back, Revert). `cli.py` is the `runbrief` command.
- `words.json`: every word on the page. You will edit this one.
- `score.py`, `oracle_check.py`, `agree.py`, `runner.py`: evaluation tools that use `../evaluation/`.
