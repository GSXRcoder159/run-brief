# Hosting the page and the study (Fly.io)

**What is hosted.** `runbrief serve --hosted`: the built page, the 8 recorded runs in `examples/` and the study harness (`#/study`). Nothing live: no agent, no Claude or codex CLI, no credentials, no run from `~/.runbrief`. "Ask why" shows the recorded answers. Decisions on the example runs are accepted and thrown away, so each visitor sees the same page. The live ask-why route answers 403, and so does any route not on the allowlist (`HOSTED_ALLOW` in `runbrief/server.py`, checked by `tests/test_server.py`). Study exports (`POST api/study/export`, at most 2 MB, IDs like `P01` or `PILOT1`) are saved as a new file each on the volume at `/data`. The sealed key, `study/` and `evaluation/` are not in the image (`.dockerignore`). One `shared-cpu-1x` machine with 512 MB, always on, in `ord` (Chicago), and one 1 GB volume.

Try it locally first: `make hosted` (http://127.0.0.1:8377/, exports in `.hosted-data/`).

## Deploy (once)

```sh
fly auth login
fly apps create run-brief-<yours>          # then put the same name in fly.toml, line `app = ...`
fly volumes create runbrief_data --region ord --size 1 -a run-brief-<yours>
openssl rand -hex 32                       # the admin token: keep it in the team's password manager
fly secrets set RUNBRIEF_ADMIN_TOKEN=<that token> -a run-brief-<yours>
make deploy                                # = fly deploy --ha=false; again after every change
```

Check: `fly machines list -a run-brief-<yours>` shows exactly one machine (if two: `fly scale count 1 -a run-brief-<yours>`), and `https://run-brief-<yours>.fly.dev/api/health` answers `{"app":"runbrief","hosted":true}`. Participant link: `https://run-brief-<yours>.fly.dev/#/study?p=P01`.

## Download the study data

```sh
TOKEN=<the admin token>
curl -fsS -H "Authorization: Bearer $TOKEN" https://run-brief-<yours>.fly.dev/api/study/exports       # list
curl -fsS -H "Authorization: Bearer $TOKEN" -o exports.zip https://run-brief-<yours>.fly.dev/api/study/exports.zip
```

Each export is `<ID>-<UTC time>-<random>.json`, never overwritten, so a participant who exported twice has two files. Put only the latest file per ID into `study/data/` ([STUDY.md](STUDY.md) §11): `analyse.py` refuses an ID that appears twice. Without `RUNBRIEF_ADMIN_TOKEN` set, both routes answer 404.

## Take it down

Download the data first. Then `fly apps destroy run-brief-<yours>` deletes the app, the machine and the volume with the exports on it. To pause without deleting anything: `fly scale count 0 -a run-brief-<yours>` (the volume stays and is still billed).

## Cost

See Fly's pricing page: https://fly.io/docs/about/pricing/ (one always-on shared-cpu-1x 512 MB machine and one 1 GB volume).

## Privacy

- **Anyone with the link sees everything that is served**: the example runs, the study stimuli and `study/debrief.json` (the answers shown at the debrief). Share the link only with participants, when the session starts.
- **The data is participant codes only**: no names or emails (the export format is in [STUDY_DATA.md](STUDY_DATA.md)), plus the browser's user-agent string. The server writes no access log; Fly's proxy does see visitors' IP addresses.
- **US region**: the machine and the volume are in Chicago (`ord`).
- No rate limit: the server refuses an export when the volume has under 50 MB free. Take the app down when the study ends.
