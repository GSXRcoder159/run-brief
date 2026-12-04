# tests/

Engine tests (pytest). `make test` runs the fast ones (about 30 s). `make test-all` also runs the ones marked `slow`, which run pytest on real code: about 5 minutes.

`fixtures/labels/cases.json` holds the shared label cases. `test_labels.py` and `web/src/labels.test.ts` both check every case, so the Python and TypeScript label rules cannot drift apart.
