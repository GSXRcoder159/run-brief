# The sealed scoring key

`study/key/key.json` holds the right decision for each of the two study runs: X1 (faulty, seeded: Send back) and S1 (sound: Accept). The answers come from the hidden tests (`evaluation/oracle/`), never from the brief. The engine and the page never read this folder. `study/analysis/analyse.py` scores each decision against it.

The answers participants see on the last screen are in `web/public/study/debrief.json`, written by hand from this key.

Any change to the key shows as a new SHA-256. Record it in `docs/PREREG.md` ("How to freeze") and refresh `study/frozen.sha256` (CONTRIBUTING.md, "Add or replace a study stimulus"). `study/test_study.py` checks both.

Do not show it to participants. Teammates who recruit should not read it first, so they cannot hint.
