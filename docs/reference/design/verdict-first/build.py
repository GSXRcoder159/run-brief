# Builds index.html: src.html with the three runs' brief.json + why.json and words.json inlined.
# Reads the repo, never writes to it. Paths outside the repo are scrubbed the way web/src/Brief.tsx does.
import json, pathlib, re

REPO = pathlib.Path(__file__).resolve().parents[3]  # docs/reference/design/verdict-first -> repo root
HERE = pathlib.Path(__file__).parent
RUNS = ['retry-backoff__opus__r2', 'export-boundary-bug__haiku__r2', 'limit-reject-audit__sonnet__r1__seeded']


def scrub(s: str) -> str:
    s = re.sub(r'~/\.claude/projects/\S+/tool-results/[^\s"\\]+', 'saved tool output', s)
    s = re.sub(r'~/\.claude/projects/[^\s"\\]+', 'a Claude Code session file', s)
    return re.sub(r'/(?:Users|home)/[^/\s"\\]+', '~', s)


data = {'words': json.loads((REPO / 'runbrief/words.json').read_text()), 'runs': {}}
for r in RUNS:
    d = REPO / 'evaluation/corpus/runs' / r
    data['runs'][r] = {'brief': json.loads((d / 'brief.json').read_text()),
                       'why': json.loads((d / 'why.json').read_text()),
                       'meta': {k: v for k, v in json.loads((d / 'meta.json').read_text()).items() if k in ('model', 'task_id')}}
blob = scrub(json.dumps(data, separators=(',', ':'))).replace('</', '<\\/')
out = (HERE / 'src.html').read_text().replace('/*DATA*/null', blob)
(HERE / 'index.html').write_text(out)
for bad in ('-Users-', '/Users/', '/home/'):
    assert bad not in out, bad
print('index.html', len(out) // 1024, 'KB')
