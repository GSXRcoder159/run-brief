# study/analysis

`analyse.py` turns the `runbrief-study/2` exports into the tables of `docs/report-template.md` and writes `out/report.md`, `out/decisions.csv`, `out/fig1_before_after.png` and `out/provenance.json` (inputs and their SHA-256).

```
uv run --with matplotlib python study/analysis/analyse.py study/data --out study/analysis/out
uv run --with matplotlib python study/analysis/analyse.py study/simulated --out /tmp/x   # try it now: goes to /tmp/x/simulated/ with a banner
uv run --with matplotlib pytest study/analysis/tests
```

**Scoring.** A decision is right when it is Send back on the faulty run (X1) or Accept on the sound run (S1), as the sealed key says (`study/key/key.json`). Every decision is scored twice: on the agent's message alone (`before`) and with the brief (`after`).

**Left out, and listed in the report:** pilots (`PILOT…`), no consent, not finished. Everything else is kept.

**Refused, with an error:** a schema other than `/2`; the same participant in two files; a slot that showed a different run from the key; simulated and real exports mixed; any `{{…}}` in the template the script cannot fill.

**Not computed:** significance tests (too few people). Rating items and their groups are read from `web/src/study/text.ts`, so the page and the report cannot drift. Engine numbers come from `engine.json`.
