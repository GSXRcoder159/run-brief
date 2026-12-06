# Run Brief

After a Claude Code run, Run Brief shows one page with four things: what you asked for, what the agent says it did, what a checker could and could not confirm, and what you can do next (accept, send back or revert). Labels come from running tests, not from a model's opinion. A Claude Code plugin captures each run when Claude stops. A local server then builds the brief and serves the page.

![A brief: the verdict, the parts of the request, and what needs you](docs/img/brief-faulty.png)

## Quick start

Prerequisites: `git`, [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 for you), Node 20+ with `npm`, and `make`.

```sh
git clone <repo-url> run-brief && cd run-brief
make setup        # Python env, page build, Playwright browser (once, a few minutes)
make run          # open http://127.0.0.1:8377/ and click a run
```

`make dev` reloads the page on every save while you edit it. `make test` runs the fast checks. `make help` lists all the commands.

## Use it on your own Claude Code runs

This needs Claude Code 2.1.292 or newer, logged in. From the clone, after `make setup`:

```sh
claude plugin install run-brief --marketplace ./
```

Start a new `claude` session in any git repository. When Claude stops, it prints a link to the run's brief. To try the plugin for one session without installing it, run `claude --plugin-dir <path-to>/run-brief/plugin`. Checking the install, uninstalling and troubleshooting are in [docs/INSTALL.md](docs/INSTALL.md). What each button does is in [docs/USING.md](docs/USING.md).

## For the team

- [CONTRIBUTING.md](CONTRIBUTING.md): the files you will most likely change, and the two rules the tests enforce.
- [docs/STUDY.md](docs/STUDY.md): how to run the 15-minute self-serve study.
- [docs/HOSTING.md](docs/HOSTING.md): the public page and study on Fly.io (deploy, download the data, take it down).
- [docs/DEMO.md](docs/DEMO.md): the 5-minute talk and the live demo.
- [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md): what the course asks for, and "Only the team can do", the team's to-do list.
- [docs/report-template.md](docs/report-template.md): the report, filled in by `study/analysis/analyse.py`.

You can skip `evaluation/`. It holds the measurement of the checker: the recorded agent runs, hidden tests, held-out set and falsification, with the results in `evaluation/docs/`. See [evaluation/README.md](evaluation/README.md).
