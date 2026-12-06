# How to run the study

About 15 minutes per person, on their own, in a browser. Nobody from the team needs to be there. Why it is built this way, and the sources: `docs/report-template.md` §2 and `docs/reference/study-sources.md`. The old 45-minute protocol is in `docs/reference/old-protocol/`.

## Before the first participant

1. Fill the three placeholders in `web/public/study/consent.md`: `[DELETION DATE]`, `[TEAM CONTACT NAME]`, `[TEAM EMAIL]`. The page shows them as typed, so check it.
2. Everyone who recruits: PEERRS done. Ask the course staff whether anything more is needed.
3. Fill the team's predictions in `docs/PREREG.md`, check the key hash line, and commit. Do not change the file after the first participant.
4. Try it yourself first: `make study` opens `http://127.0.0.1:8377/#/study?p=PILOT1` in the same hosted mode participants get. At the end the page should say "Your answers were saved", and the file lands in `study/data/PILOT1-<UTC time>-<random>.json` (git-ignored). Then deploy (`docs/HOSTING.md`) and do one pilot there with `https://<app>.fly.dev/#/study?p=PILOT2`, checking the file is on the server (below). Pilots are never analysed: move the PILOT files out of `study/data/` before running the analysis.

## Who to ask

People who use a coding agent (Claude Code, Cursor, Copilot, Codex…) at least once a week and have checked its work in the last month. Not teammates, and not anyone who has seen these runs. Aim for 8; at least 5 must finish.

Screening line: "Do you use a coding agent at least weekly, and have you reviewed what it produced in the last month?"

Message to send (edit freely):

> Hi! For our HCI class we built a tool that helps you check a coding agent's work before you keep it. Would you try it? It takes about 15 minutes in your browser, on your own, whenever suits you. No setup, and no name is recorded. Your link: https://<app>.fly.dev/#/study?p=P07

Give each person their own code, in order: P01, P02, P03… Odd and even codes see the two runs in a different order, so do not skip numbers. Keep a private list of who got which code; never put it in the repo.

## While it runs

The page saves each step in the browser, so a reload or a closed tab resumes where they were (same link, same browser). At the end it posts the answers to the server. If that fails, the participant sees a "Download my answers" button and is asked to email the file.

Check what has arrived (`RUNBRIEF_ADMIN_TOKEN` from `docs/HOSTING.md`):

```
curl -fsS -H "Authorization: Bearer $TOKEN" https://<app>.fly.dev/api/study/exports
curl -fsS -H "Authorization: Bearer $TOKEN" -o exports.zip https://<app>.fly.dev/api/study/exports.zip
```

## If something breaks

If they see "Start" instead of the study, the code in the link is wrong. It must be `P` plus 2-3 digits, or `PILOT` plus a number.

If their answers did not reach us, ask them to open the same link in the same browser; the end page shows the Download button again. Emailed files go into `study/data/` like the others.

If someone did it twice, keep the first finished file and note it under "Left out".

Looking at the page source or editing the URL to see the answers is out of scope. If someone says they did, leave them out.

## After

1. Put the latest file per code into `study/data/` (one file per code; the analysis refuses duplicates).
2. `uv run --with matplotlib python study/analysis/analyse.py study/data --out study/analysis/out`
3. Read `study/analysis/out/report.md`, write the `TODO(team)` parts, and take the app down (`docs/HOSTING.md`).
4. Delete the data on the date the consent page promised.
