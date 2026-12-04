// What the brief page shares between its parts: the brief as it may arrive, item kinds, the user's saved
// actions, the verdict sentence, and the context every part of the page reads.
import { createContext, useContext } from 'react';
import { compute, type LabelResult, type UserActions } from './labels';
import type { Brief, BriefEvent, Decision, Ev, Item, Mode, WhyAnswer, WhyFile } from './types';
import { W, fmt } from './words';

/** Paths outside the repo in transcript steps (Claude Code's own saved tool output, the user's home): shown in
 * words, never with the user name or session ids. study/freeze.py does the same for frozen stimuli. */
const scrub = (s?: string) => s?.replace(/~\/\.claude\/projects\/\S+\/tool-results\/\S+/g, W.panel.saved_tool_output)
  .replace(/~\/\.claude\/projects\/\S+/g, W.panel.session_file).replace(/\/(?:Users|home)\/[^/\s"]+/g, '~');
const scrubSteps = (ev: Record<string, Ev>) => Object.fromEntries(Object.entries(ev).map(([k, e]) => [k, /^X\d+$/.test(k)
  ? { ...e, words: scrub(e.words), command: scrub(e.command), files: e.files?.map((f) => scrub(f) ?? f) } : e]));

/** A brief as it may arrive while it is still being built: only request, steps and progress are sure. */
export function fill(b: Brief): Brief {
  return {
    ...b,
    request: { text: b.request?.text ?? '', parts: b.request?.parts ?? [] },
    items: b.items ?? [],
    checked_line: b.checked_line ?? { checked: [], not_checked: [] },
    evidence: scrubSteps(b.evidence ?? {}),
    progress: b.progress ?? {},
    agent: b.agent ?? { model: '', final_message: '' },
  };
}

export const isOpinion = (it: Item) => it.label_rule === 'opinion_only';
export const isRepro = (it: Item) => it.label_rule === 'reproducer_fails';
/** An item that waits for the user's answer (intent, or a failing reproducer); opinions never do. */
export const needsAnswer = (it: Item) => !!it.judgement?.needs_confirmation && !isOpinion(it);
export const isIntent = (it: Item) => needsAnswer(it) && !isRepro(it);
/** The second opinion's own test for an item, if it wrote one. */
export const reproducerOf = (it: Item, ev: Record<string, Ev>) => it.evidence_ids.filter((id) => id.startsWith('Z') && ev[id]).map((id) => ev[id])[0];

export const briefLabels = (b: Brief, actions: UserActions = {}): LabelResult => compute(b.request.parts.map((p) => p.id), b.items, actions);
export const stillRunning = (b: Brief) => Object.values(b.progress ?? {}).some((v) => v === 'running' || v === 'pending');

/** Intent items: did the request ask for this? Reproducer items: does it matter for what you asked? */
export type Judged = 'asked' | 'not_asked' | 'matters' | 'does_not_matter';
export const STAND: Judged[] = ['not_asked', 'matters'];
export type Answer = { choice: '' | 'keep' | 'change'; text: string };

/** What the user did on a run, kept in this browser (not in study mode, where participants share one). */
export interface Saved {
  ticked?: string[];
  auto?: string[]; // ticked by answering "It did not" / "It matters", so Undo takes the tick away again
  dismissed?: Record<string, string>;
  wrong?: Record<string, string>;
  useful?: string[];
  judgements?: Record<string, Judged>;
  answer?: Answer;
  result?: DecideResult;
}
const storeKey = (runId: string) => `runbrief:${runId}`;
export function loadSaved(runId: string): Saved {
  try { return JSON.parse(localStorage.getItem(storeKey(runId)) ?? '{}') as Saved; } catch { return {}; }
}
export function save(runId: string, s: Saved) {
  try { localStorage.setItem(storeKey(runId), JSON.stringify(s)); } catch { /* storage full or blocked: the page still works */ }
}

export interface DecideResult { d: Decision; note: string; error?: boolean; undo?: string; files?: number }

/** Judgement items still waiting for an answer. */
export const openJudgements = (b: Brief, judgements: Record<string, Judged>) => b.items.filter((it) => needsAnswer(it) && !judgements[it.id]).length;

/** The verdict: built from the part statuses only, never from what the agent or a model says. */
export function verdict(b: Brief, r: LabelResult, questions: number, where: 'brief' | 'list'): { head: string; sub?: string } {
  const V = W.page.verdict;
  const parts = b.request.parts, n = parts.length, m = r.counts.statuses.met;
  if (!n) return { head: W.brief.parts_pending };
  if (m === n) return { head: n === 1 ? V.all_one : n === 2 ? V.all_two : fmt(V.all, { n }), sub: V.all_sub };
  const q = where === 'brief' ? (questions === 1 ? V.q_below_one : V.q_below) : questions === 1 ? V.q_list_one : V.q_list;
  const nm = parts.filter((p) => r.statuses[p.id] === 'not met').length;
  const wait = parts.filter((p) => r.statuses[p.id] === 'not shown' && r.status_rules[p.id] === 'unconfirmed_judgement').length;
  const ns = n - m - nm - wait;
  const kinds = ([[nm, 'not_met'], [wait, 'wait'], [ns, 'not_shown']] as const).filter(([k]) => k > 0);
  const lone = kinds.length === 1;
  const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
  if (n === 1) return { head: cap(`${fmt(V[kinds[0][1]], { who: V.request, be: V.is, q })}.`) };
  const who = (k: number) => (!lone ? String(k) : m === 0 ? fmt(V.all_k, { k }) : k === 1 ? V.others_one : fmt(V.others, { k }));
  const clauses = kinds.map(([k, key]) => fmt(V[key], { who: who(k), be: k === 1 ? V.is : V.are, q }));
  const joined = clauses.length === 1 ? clauses[0] : `${clauses.slice(0, -1).join(V.comma)}${V.and}${clauses[clauses.length - 1]}`;
  const lead = m === 0 ? fmt(V.none, { n }) : m === 1 ? fmt(V.some_one, { n }) : fmt(V.some, { m, n });
  return { head: `${lead} ${cap(joined)}.` };
}

/** Short run name and quiet meta from the run id ("retry-backoff__opus__r2" -> "retry-backoff", "opus · run 2"). */
export function runName(b: Brief): { name: string; meta: string } {
  const [task] = b.run_id.split('__');
  const n = /__r(\d+)/.exec(b.run_id)?.[1];
  const model = (b.agent?.model ?? '').replace(/^claude-/, '').replace(/-\d.*$/, '');
  return { name: task, meta: [model, n && fmt(W.run_list.run_n, { n }), b.run_id.endsWith('__seeded') && W.run_list.seeded].filter(Boolean).join(' · ') };
}

export interface WhyEntry { q: string; state: 'pending' | 'done' | 'none' | 'unavailable' | 'failed'; a?: WhyAnswer; error?: string }
export type SheetTab = 'changes' | 'steps';
export interface Acts {
  tick(ids: string[], on: boolean): void;
  dismiss(id: string, reason: string): void;
  wrong(id: string, reason: string): void;
  useful(id: string, on: boolean): void;
  judge(ids: string[], a: Judged): void;
  undo(ids: string[]): void;
}

/** Everything a part of the page reads. One provider, in Brief.tsx. */
export interface Ctx {
  brief: Brief;
  mode: Mode;
  why: WhyFile;
  r: LabelResult; // with the user's actions
  base: LabelResult; // as the brief arrived: placement never moves under the cursor
  byId: Record<string, Item>;
  partNo: Record<string, number>;
  ticked: string[];
  dismissed: Record<string, string>;
  wrong: Record<string, string>;
  useful: string[];
  judgements: Record<string, Judged>;
  act: Acts;
  isOpen(key: string): boolean;
  /** Opens or closes a fold, row or card in place; panel names what the study log calls it. */
  toggle(key: string, panel?: { panel: string; item_id?: string; [k: string]: unknown }): void;
  openSheet(tab: SheetTab, focus?: string, itemId?: string): void;
  whyLog: Record<string, WhyEntry[]>;
  ask(itemId: string, q: string, preset?: 'why' | 'how'): void;
  emit(e: BriefEvent): void;
}
export const BriefCtx = createContext<Ctx | null>(null);
export const useB = () => useContext(BriefCtx)!;

/** A run's one state for the run list and the top of its brief, from part statuses and open questions only.
 * not met: a part is not met (worst first); needs you: something the user can answer waits (a judgement or the
 * agent's own question); not shown: a part is not shown yet and nothing waits; all met: every part met.
 * waiting is the same number the decide bar calls "N questions for you", on any state; waits says what it is made of. */
export type RunState = 'checking' | 'not met' | 'needs you' | 'not shown' | 'all met';
export function runState(b: Brief, r: LabelResult, judgements: Record<string, Judged>, answer?: Answer): { state: RunState; waiting: number; waits: string } {
  if (stillRunning(b)) return { state: 'checking', waiting: 0, waits: '' };
  const L = W.page.run_list;
  const asked = b.agent?.question && !(answer?.choice === 'keep' || (answer?.choice === 'change' && answer.text.trim())) ? 1 : 0;
  const open = b.items.filter((it) => needsAnswer(it) && !judgements[it.id]);
  const intent = open.filter(isIntent).length, repro = open.length - intent;
  const waits = [intent && (intent === 1 ? L.waits_intent_one : fmt(L.waits_intent, { n: intent })),
    repro && (repro === 1 ? L.waits_repro_one : fmt(L.waits_repro, { n: repro })), asked && L.waits_agent].filter(Boolean).join(', ');
  const waiting = open.length + asked;
  const sts = b.request.parts.map((p) => r.statuses[p.id]);
  const state = sts.includes('not met') ? 'not met' : waiting > 0 ? 'needs you' : sts.includes('not shown') ? 'not shown' : 'all met';
  return { state, waiting, waits };
}
