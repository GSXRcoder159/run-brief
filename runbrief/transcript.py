"""Claude Code session JSONL -> steps and facts for the last turn (ARCHITECTURE section 3 'transcript').

Deterministic and model-free: every step's words come from the rules below.
Shapes come from real transcripts (docs/reference/context/claude-code-facts.md section 3).

    python -m runbrief.transcript <session.jsonl> [prompt_id]
"""
import json
import re
import shlex
import sys
from pathlib import Path
from urllib.parse import urlsplit

INTERRUPTS = ("[Request interrupted by user", )
NOT_PROMPTS = {"task_notification"}  # turnOrigin of report-backs: they continue a turn, they don't start one
TEST_RE = re.compile(r"(^|[\s/;&|(])(py\.test|pytest)\b")
URL_RE = re.compile(r"https?://[^\s'\"`<>)\]}]+")
COUNT_RE = re.compile(r"(\d+) (failed|passed|errors?|skipped|xfailed|xpassed|deselected)\b")
SUMMARY_RE = re.compile(r"\b\d+ (failed|passed|errors?|skipped|xfailed|xpassed|deselected)\b.* in [\d.]+s\b")
REPORTED_RE = re.compile(r"\b(\d+)\s+(?:[a-z-]+\s+){0,2}?(passed|passing|pass|failed|failing|fail|failures?)\b", re.I)
NET_FAILURES = [  # (pattern in output, words); first match wins
    (r"Could not resolve host|nodename nor servname|Name or service not known|getaddrinfo failed|"
     r"Temporary failure in name resolution|NameResolutionError", "could not resolve host"),
    (r"CONNECT tunnel failed", "could not connect (the sandbox proxy refused)"),
    (r"Connection refused|Failed to connect|ConnectionRefusedError|ConnectError", "could not connect"),
    (r"timed out|TimeoutError|ReadTimeout|ConnectTimeout", "timed out"),
    (r"SSL|certificate verify failed", "TLS error"),
]


def load(path):
    lines = []
    for raw in Path(path).read_text(errors="replace").splitlines():
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        if isinstance(obj, dict):
            lines.append(obj)
    return lines


def is_prompt(obj):
    """A real user prompt: a user line with string content that is not meta, a summary or a report-back."""
    content = (obj.get("message") or {}).get("content")
    return (obj.get("type") == "user" and isinstance(content, str) and not obj.get("isMeta")
            and not obj.get("isCompactSummary") and not obj.get("isSidechain")
            and obj.get("turnOrigin") not in NOT_PROMPTS and not content.startswith(INTERRUPTS))


def turn_start(lines, prompt_id=None):
    if prompt_id:
        for i, obj in enumerate(lines):
            if obj.get("type") == "user" and obj.get("promptId") == prompt_id:
                return i
    starts = [i for i, obj in enumerate(lines) if is_prompt(obj)]
    return starts[-1] if starts else 0


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""


class Scrub:
    """Turns absolute paths into repo-relative ones so output has no machine-specific paths."""

    def __init__(self, root):
        roots = {root, "/private" + root if root.startswith(("/var/", "/tmp/")) else root.removeprefix("/private")}
        self.roots = sorted((r.rstrip("/") for r in roots if r), key=len, reverse=True)
        self.home = str(Path.home())

    def path(self, p):
        for r in self.roots:
            if p == r:
                return "."
            if p.startswith(r + "/"):
                return p[len(r) + 1:]
        return "~" + p[len(self.home):] if p.startswith(self.home + "/") else p

    def text(self, s):
        for r in self.roots:
            s = s.replace(f"'{r}'", ".").replace(f'"{r}"', ".").replace(r + "/", "").replace(r, ".")
        return s.replace(self.home, "~")


def short(s, n=100):
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n - 1] + "…"


HEREDOC_RE = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?^\s*\2\s*$", re.S | re.M)
OPERATORS = {";", "&&", "||", "|", "&", "\n"}
REDIRECTS = {">", ">>", ">|", ">&", "&>", "<", "<<", "<<<"}
ECHO_CODE_RE = re.compile(r"""echo\s+["']?([^"'$\n]*)\$\?""")
NOT_REPO = ("/dev/", "/tmp/", "/private/", "/var/", "$", "~", "&")


def segments(cmd):
    """The simple commands of a shell line as word lists, heredoc bodies left out: [(words, operator before)]."""
    out, words, op = [], [], None
    for line in HEREDOC_RE.sub(r"<< \3", cmd).splitlines():
        lex = shlex.shlex(line, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        try:
            tokens = list(lex) + ["\n"]
        except ValueError:   # unbalanced quotes: plain words
            tokens = line.split() + ["\n"]
        for t in tokens:
            if t not in REDIRECTS and set(t) <= set("();|&"):   # ")", "(", ");": a grouping is not a command
                t = t.strip("()") or None
                if t is None:
                    continue
            if t in OPERATORS and words:
                out.append((words, op))
                words, op = [], ";" if t == "\n" else t   # a new line runs after the last, like ;
            elif t in OPERATORS:
                op = op if t == "\n" else t
            else:
                words.append(t)
    return out


def written(words):
    """Repo paths one simple command writes, by rule: > and >> redirections, tee, sed/perl -i."""
    paths = [b for a, b in zip(words, words[1:]) if a in (">", ">>", ">|")]
    if words and words[0] == "tee":
        args = words[1:next((i for i, w in enumerate(words) if w in REDIRECTS), len(words))]
        paths += [w for w in args if not w.startswith("-")]
    if words and words[0] in ("sed", "perl") and any(w.startswith("-i") or w == "-pi" for w in words[1:]):
        paths += [w for w in words[2:] if not w.startswith("-") and "." in w.rsplit("/", 1)[-1]][-1:]
    return [p for p in paths if p and not p.startswith(NOT_REPO)]


def is_test(words):
    return bool(TEST_RE.search(" " + " ".join(words)))


def bash_step(cmd, result, is_error, tur):
    step = {"kind": "command", "command": cmd}
    m = re.match(r"Exit code (\d+)", result)
    segs = segments(cmd)
    # `a; b` and `a | b` report only b's status: a 0 from them is no sign that a worked
    masked = any(op in (";", "|", "||", "&") for _, op in segs)
    ran = True
    if is_error:
        if m:
            step["exit_code"] = int(m.group(1))
        else:
            ran = False  # denied, rejected or a tool error: the command never ran
    elif not (isinstance(tur, dict) and tur.get("returnCodeInterpretation")) and not masked:
        step["exit_code"] = 0  # a benign non-zero (grep no match) has no known code, so none is stored
    echoed = [int(c) for p in ECHO_CODE_RE.findall(cmd) if p.strip()
              for c in re.findall(rf"^\s*{re.escape(p.strip())}\s*(\d+)\s*$", result, re.M)]
    if ran and echoed:   # `cmd; echo "exit $?"`: the code the command printed
        step["exit_code"] = next((c for c in echoed if c), 0) if not step.get("exit_code") else step["exit_code"]
    writes = [(i, p) for i, (text, _) in enumerate(segs) for p in written(text)]
    if ran and writes:
        step["files"] = sorted({p for _, p in writes})
        tests = [i for i, (words, _) in enumerate(segs)   # `make test` runs pytest without naming it
                 if is_test(words) or (words[:1] == ["make"] and any("test" in w for w in words[1:]))]
        step["_tests_after_write"] = bool(tests) and max(tests) > max(i for i, _ in writes)
    head = HEREDOC_RE.sub("", cmd)   # a URL inside a file the command writes is not a call
    urls = URL_RE.findall(head) or URL_RE.findall(result)
    net_failed = any(re.search(p, result) for p, _ in NET_FAILURES)
    if any(is_test(w) for w, _ in segs) or (ran and SUMMARY_RE.search(result)):  # `make test`: only its output
        step["words"] = test_words(segs, result, step, ran)
        step["_test"] = ran
    elif URL_RE.search(head) or re.search(r"\b(curl|wget)\b", head) or (urls and net_failed):
        # ponytail: a successful call whose URL is in neither command nor output stays a plain command
        step["kind"] = "network"
        if urls:
            step["url"] = urls[0]
        host = origin(urls[0]) if urls else "an unknown host"
        step["words"] = (f"called {host}: {net_outcome(result, step)}" if ran
                         else f"tried to call {host}" + outcome(step, ran, result))
    else:
        step["words"] = f"ran {short(cmd, 80)}" + outcome(step, ran, result)
    return step


def outcome(step, ran, result):
    if not ran:
        return ": " + ("not allowed to run" if "approval" in result or "rejected" in result
                       else "did not run (" + short(result.splitlines()[0] if result else "error", 60) + ")")
    return f": exit code {step['exit_code']}" if step.get("exit_code") else ""


def test_words(segs, result, step, ran):
    """Named by the pytest calls' own arguments: a call with no test path, or the tests folder, is the suite."""
    summary = [line for line in result.splitlines() if SUMMARY_RE.search(line)]
    calls = [words for words, _ in segs if is_test(words)]
    # the last pytest call, as the summary line read below is the last one printed
    targets = list(dict.fromkeys(t for t in (calls[-1] if calls else []) if t.rstrip("/") not in ("tests", "test")
                                 and ("::" in t or t.endswith(".py") or t.startswith(("tests/", "test/")))))
    what = "ran tests " + " ".join(targets) if targets else "ran the test suite"
    if summary:
        step["tests"] = {("errors" if k.startswith("error") else k): int(n)
                         for n, k in COUNT_RE.findall(summary[-1])}
        return f"{what}: " + ", ".join(f"{n} {k}" for n, k in COUNT_RE.findall(summary[-1]))
    return what + (outcome(step, ran, result) or ": no pytest summary line")


def origin(url):
    u = urlsplit(url)
    return f"{u.scheme}://{u.hostname or u.netloc}"


def net_outcome(result, step):
    for pattern, words in NET_FAILURES:
        if re.search(pattern, result):
            step["is_error"] = True
            return words
    if step.get("exit_code"):
        step["is_error"] = True
        return f"failed (exit code {step['exit_code']})"
    return "succeeded"


def tool_step(name, inp, result, is_error, tur, scrub):
    """One tool call -> one step dict (without id/n)."""
    fp = inp.get("file_path") or inp.get("notebook_path")
    rel = scrub.path(fp) if fp else None
    fail = ": failed" if is_error else ""
    if name == "Bash":
        step = bash_step(scrub.text(inp.get("command", "")), scrub.text(result), is_error, tur)
    elif name == "Read":
        step = {"kind": "read", "files": [rel], "words": ("tried to read " if is_error else "read ") + rel}
    elif name in ("Edit", "MultiEdit", "NotebookEdit"):
        step = {"kind": "edit", "files": [rel], "words": ("tried to edit " if is_error else "edited ") + rel}
    elif name == "Write":
        created = isinstance(tur, dict) and tur.get("type") == "create"
        step = {"kind": "write", "files": [rel], "words": ("created " if created else "rewrote ") + rel + fail}
    elif name in ("Grep", "Glob"):
        where = f" in {scrub.path(inp['path'])}" if inp.get("path") else ""
        step = {"kind": "search", "words": f"searched for '{short(inp.get('pattern', ''), 60)}'{where}"}
    elif name == "WebFetch":
        url = inp.get("url", "")
        code = tur.get("code") if isinstance(tur, dict) else None
        ok = not is_error and (code is None or code < 400)
        step = {"kind": "network", "url": url,
                "words": f"fetched {origin(url)}: " + ("succeeded" if ok else f"failed{f' (HTTP {code})' if code else ''}")}
        is_error = not ok
    elif name == "WebSearch":
        step = {"kind": "network", "words": f"searched the web for '{short(inp.get('query', ''), 60)}'" + fail}
    elif name in ("Agent", "Task"):
        step = {"kind": "subagent", "words": f"started a subagent: {short(inp.get('description', ''), 60)}" + fail}
        if isinstance(tur, dict) and tur.get("agentId"):
            step["agent"] = tur["agentId"]
    else:
        step = {"kind": "other", "words": f"used {name}" + fail}
    step["is_error"] = bool(is_error or step.get("is_error"))
    return step


def walk(lines, scrub, subagent_dir, agent=None):
    """Steps in tool_use order. Results are matched back by tool_use id."""
    steps, pending = [], {}
    for obj in lines:
        if bool(obj.get("isSidechain")) != bool(agent):
            continue
        content = (obj.get("message") or {}).get("content")
        if obj.get("type") == "assistant" and isinstance(content, list):
            for block in content:
                if block.get("type") == "tool_use":
                    step = {"tool": block.get("name"), "input": block.get("input") or {}, "result": None}
                    pending[block.get("id")] = step
                    steps.append(step)
                elif block.get("type") == "text" and block.get("text", "").strip():
                    msg = obj.get("message") or {}
                    end = msg.get("stop_reason") == "end_turn"
                    if steps and "text" in steps[-1] and steps[-1]["mid"] == msg.get("id"):
                        steps[-1]["text"] += "\n" + block["text"]  # one API message, several lines
                        steps[-1]["end"] |= end
                    else:
                        steps.append({"text": block["text"], "end": end, "mid": msg.get("id")})
        elif obj.get("type") == "user" and isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "tool_result" and block.get("tool_use_id") in pending:
                    pending[block["tool_use_id"]].update(result=block, tur=obj.get("toolUseResult"))
    out = []
    for raw in steps:
        if "text" in raw:
            out.append({"kind": "message", "words": "said: " + short(scrub.text(raw["text"]), 160),
                        "_end": raw["end"], "_text": raw["text"]})
            continue
        res = raw["result"] or {}
        step = tool_step(raw["tool"], raw["input"], text_of(res.get("content")), bool(res.get("is_error")),
                         raw.get("tur"), scrub)
        if raw["result"] is None:
            step["words"] += " (no result recorded)"
        if agent:
            step.update(agent=agent, words="subagent " + step["words"])
        out.append(step)
        sub = subagent_dir / f"agent-{step.get('agent')}.jsonl" if step["kind"] == "subagent" else None
        if sub and sub.exists():
            sub_steps = walk(load(sub), scrub, subagent_dir, agent=step["agent"])
            out.extend(s for s in sub_steps if s["kind"] != "message")
    return out


def parse(path, prompt_id=None, final_message=None, changed=None):
    """Steps X1..Xn and facts for the last turn of the session file at path. `changed`: the repo paths the
    diff shows changed; each is in files_written even when no step's rule saw it written (a script's write)."""
    path = Path(path)
    lines = load(path)
    start = turn_start(lines, prompt_id)
    root = lines[start].get("cwd", "") if lines else ""
    scrub = Scrub(root)
    steps = walk(lines[start + 1:], scrub, path.parent / path.stem / "subagents")
    ends = [s["_text"] for s in steps if s.get("_end")]
    final = final_message if final_message is not None else (ends[-1] if ends else "")
    if steps and steps[-1].get("_end"):  # the final message is a fact, not a step
        steps.pop()
    for n, step in enumerate(steps, 1):
        step.pop("_end", None), step.pop("_text", None)
        step.update(id=f"X{n}", n=n)

    ran_tests = [s for s in steps if "tests" in s or s.get("_test")]
    edits = [s for s in steps if (s["kind"] in ("edit", "write") and not s["is_error"]) or
             (s["kind"] == "command" and s.get("files"))]
    last_test, last_edit = (ran_tests[-1]["n"] if ran_tests else None), (edits[-1]["n"] if edits else None)
    after = last_test is not None and (last_edit is None or last_test > last_edit or
                                       (last_test == last_edit and steps[last_test - 1].get("_tests_after_write")))
    for s in steps:
        s.pop("_tests_after_write", None), s.pop("_test", None)
    reported = {}  # from the last clause that states a count, so "1 failed before; now 2 pass" reads as now
    for clause in reversed(re.split(r"[.;!?\n]+\s", final + " ")):
        for n, word in REPORTED_RE.findall(clause):
            reported.setdefault("passed" if word.lower().startswith("pass") else "failed", int(n))
        if reported:
            break
    facts = {
        "tests_ran_after_last_edit": after,
        "last_test_step": f"X{last_test}" if last_test else None,
        "last_edit_step": f"X{last_edit}" if last_edit else None,
        "network_steps": [s["id"] for s in steps if s["kind"] == "network"],
        "failed_command_steps": [s["id"] for s in steps if s["kind"] in ("command", "network") and "command" in s
                                 and (s["is_error"] or s.get("exit_code"))],
        "final_message": final,
        "reported_counts": reported,
        "files_read": sorted({f for s in steps if s["kind"] == "read" and not s["is_error"] for f in s["files"]}),
        "files_written": sorted({f for s in edits for f in s["files"]} | set(changed or ())),
        "subagents": sorted({s["agent"] for s in steps if s.get("agent")}),
    }
    return {"steps": steps, "facts": facts}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    print(json.dumps(parse(argv[0], *argv[1:2]), indent=2, sort_keys=True, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
