// One participant's session, kept in localStorage under runbrief:study:<participant>. Every change is
// written synchronously, so a reload or a closed tab loses at most the last second of a run's clock.
// The export format is documented in docs/STUDY_DATA.md; change both together.
import { useSyncExternalStore } from 'react';
import type { Decision } from '../types';

export type Cond = 'baseline' | 'brief';
export type Action = Decision['action'];
export interface LogEvent { t: number; at: number; type: string; [k: string]: unknown }

export interface RunRec {
  n: number; // 1..4 scored; 0 practice
  slot: string;
  condition: Cond;
  block: number; // 1 or 2; 0 practice
  kind: 'scored' | 'practice' | 'look';
  first_paint_at: number | null; // wall clock, ms since epoch
  active_ms: number; // closed segments of visible, loaded time
  seg_at: number | null; // start of the open segment (wall clock); null while hidden or unloaded
  last_seen: number | null; // heartbeat, every second while open
  form: { action: Action | ''; reason: string; confidence: number | null };
  brief_decision: Decision | null;
  five_min_at: number | null;
  scroll_marks: number[];
  submitted_at: number | null;
  time_to_decision_ms: number | null; // active time, first paint to submit (reload gaps and hidden time excluded)
  wall_ms: number | null; // wall clock, first paint to submit
  events: LogEvent[];
}

export interface Questionnaire { block: number; condition: Cond; answers: Record<string, number | null>; shown_at: number | null; submitted_at: number | null; events: LogEvent[] }

export interface Session {
  schema: 'runbrief-study/1';
  participant: string;
  cell: number;
  cell_source: 'table' | 'link';
  simulated: boolean;
  placeholder_stimuli: boolean;
  stimuli: Record<string, { source: string; placeholder: boolean }>;
  created_at: number;
  user_agent: string;
  consent: { agreed: boolean; at: number } | null;
  step: number;
  steps: string[];
  practice: RunRec[];
  runs: RunRec[];
  questionnaires: Questionnaire[];
  events: LogEvent[]; // session level: steps, reloads, exports
  finished_at: number | null;
  exports: { at: number; posted: boolean }[];
}

const PREFIX = 'runbrief:study:';
export const keyFor = (p: string) => PREFIX + p;

export function listSessions(): Session[] {
  const out: Session[] = [];
  for (let i = 0; i < localStorage.length; i++) {
    const k = localStorage.key(i)!;
    if (k.startsWith(PREFIX)) try { out.push(JSON.parse(localStorage.getItem(k)!) as Session); } catch { /* not ours */ }
  }
  return out.sort((a, b) => a.participant.localeCompare(b.participant));
}

export const loadSession = (p: string): Session | null => {
  try { return JSON.parse(localStorage.getItem(keyFor(p)) ?? 'null') as Session | null; } catch { return null; }
};

// The current session: a tiny external store, so event handlers (pagehide, visibilitychange) can write
// synchronously without waiting for React.
let current: Session | null = null;
const subs = new Set<() => void>();
export function setSession(s: Session | null) {
  current = s;
  if (s) localStorage.setItem(keyFor(s.participant), JSON.stringify(s));
  subs.forEach((f) => f());
}
export function mutate(f: (s: Session) => void) {
  if (!current) return;
  const next = structuredClone(current);
  f(next);
  setSession(next);
}
export const getSession = () => current;
export const useSession = () => useSyncExternalStore((f) => { subs.add(f); return () => subs.delete(f); }, () => current);

export const sessionLog = (s: Session, type: string, extra: Record<string, unknown> = {}) =>
  s.events.push({ t: Date.now() - s.created_at, at: Date.now(), type, ...extra });

export function newRun(n: number, slot: string, condition: Cond, block: number, kind: RunRec['kind']): RunRec {
  return {
    n, slot, condition, block, kind, first_paint_at: null, active_ms: 0, seg_at: null, last_seen: null,
    form: { action: '', reason: '', confidence: null }, brief_decision: null, five_min_at: null, scroll_marks: [],
    submitted_at: null, time_to_decision_ms: null, wall_ms: null, events: [],
  };
}

/** Milliseconds of visible, loaded time since the run's first paint. */
export const elapsed = (r: RunRec, now = Date.now()) => r.active_ms + (r.seg_at != null ? now - r.seg_at : 0);
export const runLog = (r: RunRec, type: string, extra: Record<string, unknown> = {}) =>
  r.events.push({ t: elapsed(r), at: Date.now(), type, ...extra });

export const fileName = (s: Session) => `runbrief-study-${s.participant}${s.simulated ? '-simulated' : ''}.json`;

/** Download one JSON file for the participant, and POST it to the study server if one answers. */
export async function exportSession(s: Session): Promise<{ file: string; posted: boolean; at: string }> {
  const body = JSON.stringify(s, null, 1);
  const file = fileName(s);
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([body], { type: 'application/json' }));
  a.download = file;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 10_000);
  let posted = false;
  try {
    const r = await fetch('api/study/export', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body });
    posted = r.ok;
  } catch { /* no server: the download is the record */ }
  if (getSession()?.participant === s.participant) mutate((x) => { x.exports.push({ at: Date.now(), posted }); sessionLog(x, 'exported', { posted }); });
  return { file, posted, at: new Date().toLocaleTimeString() };
}
