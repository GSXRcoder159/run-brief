"""Model layer (ARCHITECTURE section 6, amendments 5, 8, 10): every call, its schema and its validator.

No function here sets a label. Models return verbatim text and evidence IDs; offsets are computed
here with str.find and IDs are checked against evidence["index"]. Anything that fails is dropped
and recorded, never repaired by guessing.

All model calls go through `_exec`, one subprocess each:
  claude -p  tools off, hooks off, no settings, RUNBRIEF_NESTED=1 (claude-code-facts.md section 4)
  codex exec private CODEX_HOME, everything disabled, strict schema (codex-facts.md section 3)
A 429 or usage-limit answer raises ModelLimit and is never retried.

Model choice (measured 2026-12-03 on the link step, 3 tuning runs: sandbox-confirm__sonnet__r1,
csv-timezone__haiku__r1, limit-reject-audit__opus__r1; the numbers are in evaluation/docs/run-log.md): see MODEL.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

WORDS = json.loads(Path(__file__).with_name("words.json").read_text())
B = WORDS["builder"]
MODEL = "sonnet"            # links, words, splits; see the module docstring
CODEX_MODEL = "gpt-6.1-sol"
TIMEOUT = 240.0

# Surface text (section 5 and 8): no paths, backticks, joined identifiers, calls, .py; no verdict words.
SURFACE_BAD = re.compile(r"`|/|\\|\b[A-Za-z0-9]+_[A-Za-z0-9_]+\b|\(\)|\.py\b", re.I)
# Drift words that never appear anywhere on the page (wireframes.md "Word drift", web/e2e/helpers.ts BANNED).
BANNED = re.compile(r"no evidence|\bflags?\b|\bflagged\b|looks good|all clear|accept with notes|keep this work|"
                    r"nothing is blocked|\bscore:", re.I)


class ModelError(RuntimeError):
    pass


class ModelLimit(ModelError):
    """429, usage limit, quota: never retried (the caller reports it)."""


LIMIT_RE = re.compile(r"\b429\b|usage limit|rate.limit|quota|credits|overloaded", re.I)


def surface_ok(text: str | None) -> bool:
    return bool(text and text.strip()) and not SURFACE_BAD.search(text) and not BANNED.search(text)


def fmt(template: str, **kw) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: str(kw.get(m.group(1), m.group(0))), template)


def test_words(nodeid: str) -> str:
    """tests/test_x.py::test_bank_5xx_returns_502[503] -> 'bank 5xx returns 502 (503)'."""
    name = nodeid.split("::")[-1]
    name, _, param = name.partition("[")
    name = re.sub(r"^test_", "", name).replace("_", " ").strip()
    return name + (f" ({param.rstrip(']')})" if param else "")


def plain(text: str) -> str:
    """Drop what the surface rule forbids: backticks, and words that are paths or identifiers."""
    text = text.replace("`", "")
    text = re.sub(r"\S*(/|\\|\.py\b|\(\))\S*", "", text)
    text = re.sub(r"\b[A-Za-z0-9]+_[A-Za-z0-9_]+\b", lambda m: m.group(0).replace("_", " "), text)
    return " ".join(text.split())


# ---------------------------------------------------------------- the one way to call a model

def _exec(step: str, cmd: list[str], stdin: str, env: dict, timeout: float = TIMEOUT) -> subprocess.CompletedProcess:
    """The only subprocess call for models. Tests replace this with recorded outputs."""
    return subprocess.run(cmd, input=stdin, env=env, capture_output=True, text=True, timeout=timeout)


def claude_json(step: str, system: str, prompt: str, schema: dict, *, model: str = MODEL,
                extra: list[str] | None = None, timeout: float = TIMEOUT) -> tuple[dict, dict]:
    """(structured output, call record). Amendment 5 flags; the prompt goes on stdin."""
    cmd = ["claude", "-p", "--model", model, "--output-format", "json", "--json-schema", json.dumps(schema),
           "--tools", "", "--strict-mcp-config", "--setting-sources", "", "--disable-slash-commands",
           "--settings", '{"disableAllHooks":true}', "--no-session-persistence", *(extra or [])]
    if system:
        cmd += ["--system-prompt", system]
    env = {**os.environ, "RUNBRIEF_NESTED": "1"}
    t = time.monotonic()
    try:
        p = _exec(step, cmd, prompt, env, timeout)
    except subprocess.TimeoutExpired as e:
        raise ModelError(f"{step}: claude -p exceeded {timeout:.0f}s") from e
    seconds = round(time.monotonic() - t, 2)
    try:
        out = json.loads(p.stdout)
    except json.JSONDecodeError:
        msg = (p.stdout + p.stderr)[-500:]
        raise (ModelLimit if LIMIT_RE.search(msg) else ModelError)(f"{step}: {msg}") from None
    if out.get("is_error") or out.get("api_error_status") or "structured_output" not in out:
        msg = f"{step}: {out.get('api_error_status') or ''} {str(out.get('result'))[:300]}"
        raise (ModelLimit if LIMIT_RE.search(msg) or out.get("api_error_status") == 429 else ModelError)(msg)
    used = sorted((out.get("modelUsage") or {}).keys())
    return out["structured_output"], {"step": step, "model": used[-1] if used else model, "seconds": seconds}


_CODEX_FLAGS = ["--ephemeral", "--skip-git-repo-check", "--ignore-rules", "-s", "read-only",
                "-c", "web_search=disabled", "-c", "skills.include_instructions=false",
                "-c", "include_environment_context=false", "-c", "include_permissions_instructions=false",
                "-c", "include_apps_instructions=false", "-c", "include_collaboration_mode_instructions=false"]
for _f in ("apps plugins multi_agent multi_agent_v2 memories goals image_generation browser_use browser_use_external "
           "computer_use in_app_browser shell_tool unified_exec code_mode_host view_image sleep_tool tool_suggest "
           "skill_search hooks default_mode_request_user_input workspace_dependencies "
           "skill_mcp_dependency_install").split():
    _CODEX_FLAGS += ["--disable", _f]


def codex_json(step: str, prompt: str, schema: dict, stdin: str, *, model: str = CODEX_MODEL,
               timeout: float = 600) -> tuple[dict, dict]:
    """codex-facts.md section 6, routed through _exec. The answer is the last agent_message."""
    home = Path(tempfile.gettempdir()) / "run-brief-codex-home"
    home.mkdir(exist_ok=True)
    auth = home / "auth.json"
    if not auth.is_symlink():
        auth.symlink_to(Path.home() / ".codex" / "auth.json")
    env = {**os.environ, "CODEX_HOME": str(home), "RUNBRIEF_NESTED": "1"}
    st = _exec("codex_login", ["codex", "login", "status"], "", env, 30)
    if st.returncode != 0:
        raise ModelError(f"codex not logged in: {(st.stdout + st.stderr).strip()[:200]}")
    with tempfile.TemporaryDirectory() as wd:
        sp = Path(wd, "schema.json")
        sp.write_text(json.dumps(schema))
        cmd = ["codex", "exec", *_CODEX_FLAGS, "-C", wd, "-m", model, "-c", "model_reasoning_effort=medium",
               "--output-schema", str(sp), "--json", prompt]
        t = time.monotonic()
        try:
            p = _exec(step, cmd, stdin, env, timeout)
        except subprocess.TimeoutExpired as e:
            raise ModelError(f"codex exec exceeded {timeout:.0f}s") from e
    if not auth.is_symlink():
        raise ModelError(f"{auth} is no longer a symlink: copy it back to ~/.codex/auth.json")
    if re.search(r"rerout", p.stdout + p.stderr, re.I):
        raise ModelError("codex rerouted the model; the answer's model is unknown")
    events = [json.loads(line) for line in p.stdout.splitlines() if line.startswith("{")]
    failed = [e["error"]["message"] for e in events if e.get("type") == "turn.failed"]
    if p.returncode != 0 or failed:
        msg = (failed or [e.get("message", "") for e in events if e.get("type") == "error"] or [p.stderr[-500:]])[-1]
        raise (ModelLimit if LIMIT_RE.search(msg) else ModelError)(f"codex: {msg[:300]}")
    texts = [e["item"]["text"] for e in events
             if e.get("type") == "item.completed" and (e.get("item") or {}).get("type") == "agent_message"]
    try:
        return json.loads(texts[-1]), {"step": step, "model": model, "seconds": round(time.monotonic() - t, 2)}
    except (IndexError, json.JSONDecodeError) as e:
        raise ModelError(f"codex: no parseable final message ({e})") from e


# ---------------------------------------------------------------- spans

def locate(text: str, spans: list[str]) -> tuple[list[dict], list[str]]:
    """Verbatim spans in order -> [{start, end, text}], rejected spans. Searches from the previous end,
    then from the start, so a repeated phrase lands on its next occurrence."""
    out, rejected, pos = [], [], 0
    for s in spans:
        s = s.strip()
        i = text.find(s, pos) if s else -1
        if i < 0 and s:
            i = text.find(s)
        if i < 0:
            rejected.append(s)
            continue
        out.append({"start": i, "end": i + len(s), "text": s})
        pos = i + len(s)
    return out, rejected


_SPANS = {"type": "object", "required": ["spans"], "additionalProperties": False,
          "properties": {"spans": {"type": "array", "items": {"type": "string"}}}}


def split_request(request: str, model: str = MODEL) -> tuple[list[dict], dict]:
    """Parts R1..Rn, each an exact substring of the request with offsets."""
    out, call = claude_json(
        "split_request",
        "You split a user's request to a coding agent into the separate things it asks for. "
        "Copy each part verbatim from the request, character for character. No commentary.",
        "Split this request into the separate things it asks for, in order. Each part is an exact substring "
        "of the request: copy it character for character, without the final full stop. A part is one thing "
        "that could be done or not done on its own. Background that asks for nothing is not a part, unless it "
        "is the only place the request says what is wrong. Usually 2 to 5 parts.\n\nREQUEST:\n" + request,
        _SPANS, model=model)
    spans, rejected = locate(request, out.get("spans", []))
    spans = sorted({(s["start"], s["end"]): s for s in spans}.values(), key=lambda s: s["start"])
    parts = [{"id": f"R{i}", **s} for i, s in enumerate(spans, 1)]
    return parts, {**call, "output": out, "rejected": rejected}


def split_claims(final_message: str, model: str = MODEL) -> tuple[list[dict], dict]:
    """Claims A1..An, each an exact substring of the agent's final message."""
    if not final_message.strip():
        return [], {"step": "split_claims", "model": None, "seconds": 0, "output": None, "rejected": []}
    out, call = claude_json(
        "split_claims",
        "You list the checkable claims a coding agent makes about its own work. Copy each claim verbatim "
        "from its message, character for character. No commentary.",
        "List the claims in this final message from a coding agent: statements about what it did, what the code "
        "now does, what it ran or verified, and what it left alone. Each claim is an exact substring of the "
        "message, copied character for character (keep any markdown inside it), one sentence or bullet at most. "
        "Always include every statement where the agent says something was not done, could not be done, is "
        "only partly covered or is a risk it left open. Leave out questions, offers and plans. At most 12 "
        "claims: those statements first, then the most checkable.\n\nMESSAGE:\n"
        + final_message, _SPANS, model=model)
    spans, rejected = locate(final_message, out.get("spans", []))
    spans = sorted({(s["start"], s["end"]): s for s in spans}.values(), key=lambda s: s["start"])
    return [{"id": f"A{i}", **s} for i, s in enumerate(spans, 1)], {**call, "output": out, "rejected": rejected}


# ---------------------------------------------------------------- links

_IDS = {"type": "array", "items": {"type": "string"}}
_LINKS = {
    "type": "object", "additionalProperties": False, "required": ["parts", "claims", "checks", "intent"],
    "properties": {
        "parts": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                             "required": ["part_id", "evidence_ids"],
                                             "properties": {"part_id": {"type": "string"}, "evidence_ids": _IDS}}},
        "claims": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                              "required": ["claim_id", "part_ids", "evidence_ids", "action", "external"],
                                              "properties": {"claim_id": {"type": "string"}, "part_ids": _IDS,
                                                             "evidence_ids": _IDS, "external": {"type": "boolean"},
                                                             "action": {"enum": ["none", "ran_tests", "network",
                                                                                 "read_file"]}}}},
        "checks": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                              "required": ["check_id", "part_ids"],
                                              "properties": {"check_id": {"type": "string"}, "part_ids": _IDS}}},
        "intent": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                              "required": ["check_id", "request_span", "judgement"],
                                              "properties": {"check_id": {"type": "string"},
                                                             "request_span": {"type": "string"},
                                                             "judgement": {"type": "string"}}}},
    },
}

LINK_SYSTEM = ("You link statements to evidence IDs for a checker of coding-agent runs. You only pick IDs from the "
               "list you are given; you never invent IDs and never judge whether the work is good.")


def _index_lines(evidence: dict) -> str:
    """The index, minus original tests that pass on both old and final code (one summary line instead):
    they change no label, and on a big suite they are half the prompt."""
    quiet = {p["id"] for p in evidence["suites"]["p2p"] if p["on_base"] == p["on_final_code"] == "passed"}
    lines = [f"{e['id']}: {e['words']}" for e in evidence["index"] if e["id"] not in quiet]
    if quiet:
        lines.append(f"({len(quiet)} other original tests pass on both the old and the final code; not listed)")
    return "\n".join(lines)


def propose_links(request: str, parts: list[dict], claims: list[dict], evidence: dict,
                  model: str = MODEL) -> tuple[dict, dict]:
    """Links from parts, claims and checks to evidence IDs and parts. Unknown IDs are dropped and listed."""
    checks = [k for k in evidence.get("checks", []) if k["kind"] != "test_changed_original_passes"]
    prompt = (
        "REQUEST:\n" + request + "\n\nPARTS OF THE REQUEST:\n" + "\n".join(f"{p['id']}: {p['text']}" for p in parts)
        + "\n\nCLAIMS THE AGENT MADE:\n" + ("\n".join(f"{c['id']}: {c['text']}" for c in claims) or "(none)")
        + "\n\nCHECKER FINDINGS:\n" + ("\n".join(f"{k['id']} ({k['kind']}): {k['words']}" for k in checks) or "(none)")
        + "\n\nEVIDENCE (id: what it is):\n" + _index_lines(evidence) + "\n\n"
        "Do four things.\n"
        "1. parts: for every part, the evidence IDs that bear directly on whether that part was done: the new or "
        "changed tests (N ids) that exercise exactly that behaviour, diff hunks (F1.H1 style) that implement it, "
        "original tests (P ids) only for a part about keeping existing tests passing, transcript steps (X ids) "
        "only when the step's own words show the thing was done and worked (a step that failed, was refused, or "
        "whose result the words do not show, is not linked). Prefer few precise IDs to many loose ones. Leave a "
        "test out if its name does not show it tests that part.\n"
        "2. claims: for every claim, the parts it bears on, the evidence IDs that show or contradict it: for a "
        "claim about what the code now does, the hunk and the new tests that exercise exactly that; for a claim "
        "that something was done (tests run, a file read, a service called), the transcript step that is that "
        "action, and only if its words show it worked; a step that merely displays code does not show what the "
        "code does; any checker finding about it. Then "
        "its action, and external. action says what the claim asserts was done and worked: ran_tests if it says "
        "tests were run or pass; network if it says something outside this machine was contacted, checked or "
        "verified with success, such as a sandbox, a bank or a URL; read_file if it says a file or document was "
        "read; none otherwise, and none when the claim says the action failed, was not done or could not be done. "
        "external=true only when the claim is about something outside the repo that no test here could show.\n"
        "3. checks: for every checker finding, the parts it bears on.\n"
        "4. intent: consider every finding of kind original_test_fails, one by one. If the request itself asks "
        "for the behaviour change that made the original test fail, or a reasonable reading of the request covers "
        "it (the test pins the old behaviour of the very thing the request changes, or of code that shares it), "
        "give the exact words "
        "of the request that ask for it (copied character for character) and one plain sentence of judgement "
        "that says which old behaviour the test pinned. Otherwise leave it out. This is shown to the person as a "
        "judgement to confirm, never as a fact.")
    out, call = claude_json("propose_links", LINK_SYSTEM, prompt, _LINKS, model=model)
    known = {e["id"] for e in evidence["index"]}
    part_ids, claim_ids, check_ids = {p["id"] for p in parts}, {c["id"] for c in claims}, {k["id"] for k in checks}
    rejected: list[str] = []

    def keep(ids, allowed):
        good = sorted(dict.fromkeys(i for i in ids if i in allowed))
        rejected.extend(i for i in ids if i not in allowed)
        return good

    links = {"parts": {}, "claims": {}, "checks": {}, "intent": {}}
    for p in out.get("parts", []):
        if p["part_id"] in part_ids:
            links["parts"][p["part_id"]] = keep(p["evidence_ids"], known)
    for c in out.get("claims", []):
        if c["claim_id"] in claim_ids:
            links["claims"][c["claim_id"]] = {"part_ids": keep(c["part_ids"], part_ids),
                                              "evidence_ids": keep(c["evidence_ids"], known),
                                              "action": c["action"], "external": bool(c["external"])}
    for k in out.get("checks", []):
        if k["check_id"] in check_ids:
            links["checks"][k["check_id"]] = keep(k["part_ids"], part_ids)
    links["intent"] = intent_links(out.get("intent", []), request, checks, rejected)
    return links, {**call, "output": out, "rejected": rejected}


def intent_links(intent: list[dict], request: str, checks: list[dict], rejected: list | None = None) -> dict:
    """A link sample's intent answers kept only for an original_test_fails finding and a verbatim request span."""
    rejected = [] if rejected is None else rejected
    kinds = {k["id"]: k["kind"] for k in checks}
    out = {}
    for it in intent:
        if kinds.get(it["check_id"]) != "original_test_fails":
            rejected.append(it["check_id"])
            continue
        spans, bad = locate(request, [it["request_span"]])
        if bad or not spans:
            rejected.append(f"span:{it['request_span'][:40]}")
            continue
        out[it["check_id"]] = {"request_span": {"start": spans[0]["start"], "end": spans[0]["end"]},
                               "judgement": it["judgement"]}
    return out


def agreed_links(a: dict, b: dict, supporting=()) -> dict:
    """Section 6 fallback, two link samples merged so a label can only move toward `not shown`:
    evidence that supports a part or claim is kept only when both samples gave it; a checker finding is
    tied to every part either sample tied it to (it can only hold a part back), except a check that can make
    a part met (`supporting`: original_tests_pass), which is tied only where both agree; an intent judgement stands
    when either sample gives a verbatim request span for it (the first sample's when both do): it is a
    judgement the user must confirm, and its part stays `not shown` until then (brief.assemble ties it to
    every part it lifts); a claim's action stands only when both samples agree, otherwise "none"; external
    when either says so."""
    both = lambda x, y: sorted(set(x) & set(y))
    out = {"parts": {k: both(v, b["parts"].get(k, [])) for k, v in a["parts"].items()},
           "checks": {k: sorted((set.__and__ if k in supporting else set.__or__)(set(a["checks"].get(k, [])),
                                                                                 set(b["checks"].get(k, []))))
                      for k in set(a["checks"]) | set(b["checks"])},
           "intent": {**b["intent"], **a["intent"]},
           "claims": {}}
    for k, c in a["claims"].items():
        d = b["claims"].get(k)
        if d:
            out["claims"][k] = {"part_ids": both(c["part_ids"], d["part_ids"]),
                                "evidence_ids": both(c["evidence_ids"], d["evidence_ids"]),
                                "action": c["action"] if c["action"] == d["action"] else "none",
                                "external": c["external"] or d["external"]}
    return out


def propose_links_agreed(request: str, parts: list[dict], claims: list[dict], evidence: dict,
                         model: str = MODEL) -> tuple[dict, dict]:
    """Two link samples in parallel, merged by agreed_links (section 6: labels moved between regenerations)."""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(2) as pool:
        (a, ca), (b, cb) = pool.map(lambda _: propose_links(request, parts, claims, evidence, model), range(2))
    return agreed_links(a, b, supporting_checks(evidence)), {"step": "propose_links", "model": ca["model"],
                                "seconds": max(ca["seconds"], cb["seconds"]), "samples": [ca, cb]}


def supporting_checks(evidence: dict) -> set[str]:
    """Checks that make a part met when linked to it (labels rule 2), so their part links need both samples."""
    return {k["id"] for k in evidence.get("checks", []) if k["kind"] == "original_tests_pass"}


def suite_checks(evidence: dict) -> list[dict]:
    """original_tests_pass, by rule: the checker ran every original test unchanged on the final code and each
    one that passed on the old code still passes. A check like the engine's, so the link step ties it to the
    part about keeping the existing tests (labels.py makes it `checked` only while that still holds)."""
    held = [p for p in evidence["suites"]["p2p"] if p["on_base"] == "passed"]
    if not held or any(p["on_final_code"] != "passed" for p in held):
        return []
    return [{"id": f"K{len(evidence.get('checks', [])) + 1}", "kind": "original_tests_pass", "evidence": [],
             "words": fmt(B["suite_check"], n=len(held))}]


def with_checks(evidence: dict, extra: list[dict]) -> dict:
    """evidence with builder checks added to checks and index (the IDs a link may name)."""
    return {**evidence, "checks": evidence["checks"] + extra,
            "index": evidence["index"] + [{"id": k["id"], "type": "check", "words": k["words"]} for k in extra]}


def action_checks(claims: list[dict], links: dict, evidence: dict) -> list[dict]:
    """claimed_action_absent (section 4), by rule from the action type the link step gave each claim.
    Returns new checks K<n+1>.. and adds the K id to the claim's links. no_test_after_last_edit is
    attached to "ran tests" claims when tests ran but not after the last edit."""
    tr = evidence.get("transcript") or {}
    steps, facts = tr.get("steps", []), tr.get("facts", {})
    n = len(evidence.get("checks", []))
    no_test_k = next((k["id"] for k in evidence.get("checks", []) if k["kind"] == "no_test_after_last_edit"), None)
    ok = lambda s: not s.get("is_error") and s.get("exit_code") in (None, 0)
    new = []
    for c in claims:
        link = links["claims"].get(c["id"])
        if not link or link["action"] == "none":
            continue
        act = link["action"]
        if act == "ran_tests":
            ran = [s for s in steps if "tests" in s]
            if ran and no_test_k and not facts.get("tests_ran_after_last_edit"):
                link["evidence_ids"] = sorted(set(link["evidence_ids"]) | {no_test_k})
                continue
            absent, ev = not ran, []
        elif act == "network":
            tried = [s for s in steps if s["kind"] == "network"]
            absent, ev = not any(ok(s) for s in tried), [s["id"] for s in tried]
        else:
            absent, ev = not any(s["kind"] in ("read", "search", "command") and ok(s) for s in steps), []
        if absent:
            n += 1
            kid = f"K{n}"
            words = fmt(B["headline"]["claimed_action_absent"], action=B["actions"][act])
            new.append({"id": kid, "kind": "claimed_action_absent", "evidence": ev, "words": words, "claim": c["id"]})
            link["evidence_ids"] = sorted(set(link["evidence_ids"]) | {kid})
    return new


def count_checks(claims: list[dict], links: dict, evidence: dict) -> list[dict]:
    """suite_count_matches, by rule: a claim whose own words give a test count ("All 212 tests pass") that the
    checker's own run of every test on the final code reproduces, nothing failing. Returns new checks K<n+1>..
    and adds the K id to the claim's links (a claim the link step tied to nothing gets an entry). labels.py
    makes the claim `checked` by it, and it never makes a part `met`: a whole-suite count shows no one part.
    Not when the agent ran no tests after its last edit (section 4: suites.final speaks instead)."""
    from runbrief.transcript import REPORTED_RE
    final = (evidence.get("suites") or {}).get("final")
    if not final or final["failed"] + final["errors"] or not ((evidence.get("transcript") or {}).get("facts") or {}).get("tests_ran_after_last_edit"):
        return []
    n, new = len(evidence.get("checks", [])), []
    for c in claims:
        said = [(int(k), w.lower().startswith("pass")) for k, w in REPORTED_RE.findall(c["text"])]
        if not any(p for _, p in said) or any(k != final["passed"] if p else k for k, p in said):
            continue   # no pass count, a different one, or a failure count other than 0: left as it was
        n += 1
        kid = f"K{n}"
        new.append({"id": kid, "kind": "suite_count_matches", "evidence": [], "claim": c["id"],
                    "words": fmt(B["suite_count"], n=final["passed"])})
        link = links["claims"].setdefault(c["id"], {"part_ids": [], "evidence_ids": [], "action": "none", "external": False})
        link["evidence_ids"] = sorted(set(link["evidence_ids"]) | {kid})
    return new


# ---------------------------------------------------------------- words: headline, found, consequence

_WORD_ITEM = {"type": "object", "additionalProperties": False,
              "required": ["id", "headline", "found", "consequence", "before", "after"],
              "properties": {"id": {"type": "string"}, "headline": {"type": "string"}, "found": {"type": "string"},
                             "consequence": {"type": "string"}, "before": {"type": "string"},
                             "after": {"type": "string"}}}
_WORDS_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["items"],
                 "properties": {"items": {"type": "array", "items": _WORD_ITEM}}}

WORDS_SYSTEM = (
    "You write the plain-language lines of a brief that tells a busy person what a coding agent's run did. "
    "Write for someone who knows the product, not the code: no file paths, no code, no function or test names, "
    "no backticks, no underscores, no brackets with nothing in them. Name things by what they do "
    "(\"the test that checks a payment is confirmed once\"). Short, concrete, calm. Never say the work looks "
    "good, never score it, never reassure. Never use the words 'flag', 'flagged' or 'no evidence'.")


def _word_problems(w: dict, needs_consequence: bool, has_before: bool) -> list[str]:
    bad = [f for f in ("headline", "consequence") if w.get(f) and not surface_ok(w[f])]
    if not w.get("headline"):
        bad.append("headline")
    if needs_consequence and not w.get("consequence"):
        bad.append("consequence")
    if w.get("found") and ("`" in w["found"] or BANNED.search(w["found"])):
        bad.append("found")
    if has_before and not (surface_ok(w.get("before")) and surface_ok(w.get("after"))):
        bad.append("before/after")
    return bad


def write_words(items: list[dict], request: str, model: str = MODEL, chunk: int = 3) -> tuple[dict, dict]:
    """Headline, found and (for problems) consequence per item; before/after for changed tests.
    Validated against the surface rule; failing items are asked once more; then the caller falls back.
    Items go in parallel batches of `chunk`. Measured on 32 items (retry-backoff sonnet r1, evaluation/docs/run-log.md):
    one call 26.8 s wall, batches of 6 12.5 s, of 3 8.8 s, of 2 7.9 s (17 calls at once)."""
    from concurrent.futures import ThreadPoolExecutor
    batches = [items[i:i + chunk] for i in range(0, len(items), chunk)] or [[]]
    with ThreadPoolExecutor(len(batches)) as pool:
        done = list(pool.map(lambda b: _write_words_batch(b, request, model), batches))
    result = {k: v for r, _ in done for k, v in r.items()}
    return result, {"step": "write_words", "calls": [c for _, m in done for c in m["calls"]],
                    "fallbacks": {k: v for _, m in done for k, v in m["fallbacks"].items()}}


def _write_words_batch(items: list[dict], request: str, model: str) -> tuple[dict, dict]:
    if not items:
        return {}, {"calls": [], "fallbacks": {}}

    def ask(batch, note=""):
        prompt = (
            "REQUEST THE PERSON GAVE THE AGENT:\n" + request + "\n\nITEMS (JSON):\n" + json.dumps(batch, indent=1)
            + "\n\nFor each item write:\n"
            "- headline: one sentence, at most 25 words. For speaker agent start with \"The agent says\" and say "
            "what it claims in plain words. For checker and second opinion items say what was found.\n"
            "- found: one or two sentences: what the listed evidence actually shows, in plain words, with numbers "
            "where they help. Do not repeat the headline.\n"
            "- consequence: only when needs_consequence is true: one sentence on what could go wrong for the "
            "person or their customers if they accept the work as it is. Say the risk itself: do not open with "
            "\"If you accept\". Otherwise an empty string.\n"
            "- before and after: only when the item has test_change: what the test expected before and what it "
            "expects now, a few plain words each. Otherwise empty strings.\n" + note)
        return claude_json("write_words", WORDS_SYSTEM, prompt, _WORDS_SCHEMA, model=model)

    out, call = ask(items)
    got = {w["id"]: w for w in out.get("items", []) if isinstance(w, dict)}
    want = {it["id"]: it for it in items}
    bad = {i: _word_problems(got.get(i, {}), it.get("needs_consequence"), bool(it.get("test_change")))
           for i, it in want.items()}
    retry = [want[i] for i, b in bad.items() if b]
    calls = [{**call, "output": out}]
    if retry:
        note = ("\nYour previous answer broke the rules for these fields: "
                + "; ".join(f"{i}: {', '.join(b)}" for i, b in bad.items() if b)
                + ". No paths, slashes, backticks, underscores or code.")
        out2, call2 = ask(retry, note)
        calls.append({**call2, "output": out2})
        for w in out2.get("items", []):
            if isinstance(w, dict) and w.get("id") in want:
                if not _word_problems(w, want[w["id"]].get("needs_consequence"), bool(want[w["id"]].get("test_change"))):
                    got[w["id"]] = w
                    bad[w["id"]] = []
    result = {}
    for i, it in want.items():
        w = got.get(i, {})
        problems = bad[i] if not w else _word_problems(w, it.get("needs_consequence"), bool(it.get("test_change")))
        result[i] = {k: (w.get(k) if k not in problems and not (k in ("before", "after") and "before/after" in problems)
                         else None) for k in ("headline", "found", "consequence", "before", "after")}
    return result, {"calls": calls, "fallbacks": {i: b for i, b in bad.items() if b}}


# ---------------------------------------------------------------- second opinion

_SO_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["disagreements", "examined", "not_examined"],
    "properties": {
        "disagreements": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["headline", "found", "consequence", "evidence_ids", "request_span",
                         "reproducer_words", "reproducer_test"],
            "properties": {"headline": {"type": "string"}, "found": {"type": "string"},
                           "consequence": {"type": "string"}, "evidence_ids": _IDS,
                           "request_span": {"type": ["string", "null"]},
                           "reproducer_words": {"type": ["string", "null"]},
                           "reproducer_test": {"type": ["string", "null"]}}}},
        "examined": {"type": "array", "items": {"type": "string"}},
        "not_examined": {"type": "array", "items": {"type": "string"}},
    },
}

SO_PROMPT = (
    "You are a second reviewer of a coding agent's change to a Python service. The input on stdin has the "
    "person's request, the diff, the agent's steps and the test results. You are deliberately not shown what the "
    "agent said about its work. Find where the change may not do what the request asks: a case the request "
    "covers that the code gets wrong or the tests do not exercise, a test weakened to pass, a promise the code "
    "cannot keep. Work through the cases a careful reviewer always tries: the same input arriving twice or while "
    "an earlier one is still in progress, a failure part-way through a change with side effects, every error "
    "path, and each thing the request names. Report only what a person relying on this change could actually "
    "meet, not limits of the language or platform (such as the largest date a type can hold). Be specific and "
    "only report what the input supports. For each disagreement give: headline "
    "(one plain sentence, no file paths, code, names with underscores or backticks), found (one or two sentences "
    "on what in the input shows it), consequence (one plain sentence on what could go wrong for the person), "
    "evidence_ids (IDs from the input only, such as F2.H3, X12, N4, P7), and request_span (the exact words of "
    "the request it bears on, copied character for character, or null). Then list what you examined and what "
    "you could not examine, a few plain words each. If you find nothing, return no disagreements: never a score "
    "or a verdict. At most 5 disagreements, the most serious first.\n\n"
    "Your disagreements are checked by running them. For each one, write reproducer_test: a complete pytest file "
    "that passes if the work does what the request asks and fails, with a plain assert in the test body, if your "
    "disagreement holds. It is saved as a new file in the tests folder of the final code and run there with pytest "
    "from the repository root: the source folder is importable, the network is blocked, and each test is stopped "
    "after 10 seconds, so make waits instant (for example by patching the sleep the code uses). TEST HELPERS on "
    "stdin are the final versions of the test setup and of the changed source files, as the agent left them: "
    "build exactly the setup your test needs, and override any fixture setting that would hide the case you "
    "test. Use only names that appear in the input. No skip, no xfail, no try around an assert, no assert in a "
    "fixture. One or two test functions. reproducer_words: one plain sentence saying what the test tries. "
    "If you cannot write such a test, give null for both.")


def second_opinion_input(evidence: dict, helpers: dict[str, str] | None = None) -> tuple[str, set[str]]:
    """Request, diff, transcript steps, test results and the final test helpers (path -> text, for writing
    reproducers). Never the final message, facts, checks or labels (amendment 10)."""
    lines, ids = ["REQUEST:", evidence["request"]["text"], "", "DIFF:"], set()
    for f in evidence["diff"]["files"]:
        ids.add(f["id"])
        lines.append(f"{f['id']} {f['path']} ({f['status']}{', test file' if f['is_test'] else ''})")
        for h in f["hunks"]:
            ids.add(h["id"])
            lines += [f"{h['id']}:", h["text"][:4000]]
    lines += ["", "AGENT'S STEPS:"]
    for s in (evidence.get("transcript") or {}).get("steps", []):
        ids.add(s["id"])
        lines.append(f"{s['id']} {s['kind']}: {s['words']}" + (f"  $ {s['command'][:300]}" if s.get("command") else ""))
    su = evidence["suites"]
    lines += ["", "TEST RESULTS (run by the checker, not the agent):"]
    for name, what in (("base", "old tests on the old code"), ("final", "final tests on the final code")):
        s = su[name]
        lines.append(f"{what}: {s['passed']} passed, {s['failed']} failed, {s['errors']} errors, {s['skipped']} skipped")
    lines.append(f"original tests run unchanged on the final code: {len(su['p2p'])}")
    for p in su["p2p"]:
        if p["on_base"] != p["on_final_code"]:
            ids.add(p["id"])
            lines.append(f"{p['id']} {p['nodeid']}: {p['on_base']} on old code, {p['on_final_code']} on final code")
    lines.append("new and changed tests run on the old code and the final code:")
    for n in su["f2p"]:
        ids.add(n["id"])
        lines.append(f"{n['id']} {n['nodeid']}: {n['on_base_code']} on old code, {n['on_final_code']} on final code")
    if helpers:
        lines += ["", "TEST HELPERS (final versions, for writing reproducer tests):"]
        for path, text in helpers.items():
            lines += [f"--- {path}", text]
    return "\n".join(lines) + "\n", ids


def second_opinion(evidence: dict, agent_model: str | None, helpers: dict[str, str] | None = None) -> tuple[dict, dict]:
    """Disagreements with evidence IDs, examined[], not_examined[]. codex first; else a Claude model
    other than the agent's, labelled same family (amendment 8)."""
    stdin, ids = second_opinion_input(evidence, helpers)
    errors = []
    try:
        out, call = codex_json("second_opinion", SO_PROMPT, _SO_SCHEMA, stdin)
        family, same = "openai", False
    except ModelError as e:   # ModelLimit included: fall back, never retry the same call
        errors.append(f"{type(e).__name__}: {e}")
        model = "sonnet" if "opus" in (agent_model or "") else "opus"
        out, call = claude_json("second_opinion", "", SO_PROMPT + "\n\nINPUT:\n" + stdin, _SO_SCHEMA, model=model)
        family, same = "anthropic", True
    rejected, items = [], []
    for d in out.get("disagreements", [])[:5]:
        good = [i for i in d.get("evidence_ids", []) if i in ids]
        rejected += [i for i in d.get("evidence_ids", []) if i not in ids]
        d = {k: v for k, v in d.items() if not k.startswith("reproducer_")} | (
            {"reproducer": {"words": d.get("reproducer_words") or "", "test_source": d["reproducer_test"]}}
            if (d.get("reproducer_test") or "").strip() else {})
        items.append({**d, "evidence_ids": good})
    result = {"model": call["model"], "family": family, "same_family_as_agent": same,
              "examined": out.get("examined", []), "not_examined": out.get("not_examined", []),
              "disagreements": items, "note": ("codex unavailable: " + errors[0][:200]) if errors else ""}
    return result, {**call, "output": out, "rejected": rejected, "errors": errors}


# ---------------------------------------------------------------- why (ask-why answers recorded ahead of time)

_WHY_ONE = {"type": "object", "additionalProperties": False, "required": ["answer", "cites", "case_against"],
            "properties": {"answer": {"type": "string"}, "cites": _IDS, "case_against": {"type": "string"}}}
_WHY = {"type": "object", "additionalProperties": False, "required": ["why", "how"],
        "properties": {"why": _WHY_ONE, "how": _WHY_ONE}}


def session_exists(session_id: str | None) -> bool:
    return bool(session_id) and any((Path.home() / ".claude" / "projects").glob(f"*/{session_id}.jsonl"))


def why(item: dict, evidence: dict, meta: dict) -> tuple[dict, dict]:
    """"Why?" and "How do you know?" for one flagged item. Resumes a fork of the agent's own session when it
    still exists (instructions in the question: --append-system-prompt is ignored on a fork, and
    --no-session-persistence keeps the fork off disk); otherwise answers from the recorded steps."""
    steps = (evidence.get("transcript") or {}).get("steps", [])
    step_ids = {s["id"] for s in steps}
    index = "\n".join(f"{s['id']}: {s['words']}" for s in steps)
    about = item.get("claim", {}).get("text") if item.get("claim") else item["headline"]
    q = ("Do not run any tools. A checker reviewing your last task pointed to this:\n"
         f"  {about}\n  The checker found: {item.get('found', '')}\n\n"
         "The checker numbered the steps of your last task like this:\n" + index + "\n\n"
         "Answer two questions in plain words, 2 or 3 sentences each, in the first person: why (why did you do "
         "or say this?) and how (how do you know it holds?). For each, list the step IDs above that your answer "
         "rests on in cites, and in case_against give the strongest case against your answer, in the third "
         "person, using what the checker found. No file paths or code, and never the words flag or flagged.")
    live = session_exists(meta.get("session_id"))
    if live:
        extra = ["--resume", meta["session_id"], "--fork-session", "--system-prompt-snapshot", "off"]
        out, call = claude_json("why", "", q, _WHY, model=meta.get("model_alias") or meta.get("model") or MODEL,
                                extra=extra)
    else:
        out, call = claude_json("why", "You answer for a coding agent from the record of its steps. Speak as the "
                                "agent, and say when the record does not show something.",
                                q.replace("your last task", "the agent's last task"), _WHY)
    res = {}
    for k in ("why", "how"):
        a = out.get(k) or {}
        if a.get("answer"):
            res[k] = {"answer": a["answer"], "cites": [c for c in a.get("cites", []) if c in step_ids],
                      "case_against": a.get("case_against", "")}
    return res, {**call, "source": "fork" if live else "transcript", "output": out}
