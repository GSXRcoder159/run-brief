// One participant's session, kept in localStorage under runbrief:study:<participant>. Every change is
// written synchronously, so a reload or a closed tab loses at most the last second of a step's clock.
// The export format is documented in docs/STUDY_DATA.md; change both together.
import { useSyncExternalStore } from 'react';
import type { Decision } from '../types';

export const SCHEMA = 'runbrief-study/2';
export type Choice = 'accept' | 'send_back';
export interface LogEvent { t: number; at: number; type: string; [k: string]: unknown }

/** A timed screen: the clock counts only time with the page loaded and the tab visible. */
export interface Timed {
  first_paint_at: number | null; // wall clock, ms since epoch
  active_ms: number; // closed segments of visible, loaded time
  seg_at: number | null; // start of the open segment (wall clock); null while hidden or unloaded
  last_seen: number | null; // heartbeat, every second while open
  submitted_at: number | null;
  time_ms: number | null; // active time, first paint to submit (reload gaps and hidden time excluded)
  wall_ms: number | null; // wall clock, first paint to submit
  events: LogEvent[];
}

export interface Answer { action: Choice | ''; confidence: number | null; reason: string }

export interface RunRec {
  n: number; // 1 or 2, the order shown
  slot: string; // X1 or S1; never shown on the page
  before: Timed & Answer; // the agent's own final message only
  after: Timed & Answer & { brief_decision: Decision | null }; // the brief
}

export interface Survey { answers: Record<string, number | null>; open: Record<string, string>; shown_at: number | null; submitted_at: number | null; events: LogEvent[] }

export interface Background { agents: string[]; agents_other: string; frequency: string; review: string; role: string }

export interface Session {
  schema: typeof SCHEMA;
  participant: string;
  order: string[]; // slots in the order shown: odd participant numbers see X1 first
  simulated: boolean;
  stimuli: Record<string, { source: string; placeholder: boolean }>;
  created_at: number;
  user_agent: string;
  consent: { agreed: boolean; at: number } | null;
  background: Background;
  step: number;
  steps: string[];
  runs: RunRec[];
  survey: Survey;
  events: LogEvent[]; // session level: steps, reloads, exports
  finished_at: number | null;
  exports: { at: number; posted: boolean; download: boolean }[];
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

/** A stored session of this schema; an older one (the 45-minute design) is ignored and a new one starts. */
export const loadSession = (p: string): Session | null => {
  try {
    const s = JSON.parse(localStorage.getItem(keyFor(p)) ?? 'null') as Session | null;
    return s?.schema === SCHEMA ? s : null;
  } catch { return null; }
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

const timed = (): Timed => ({ first_paint_at: null, active_ms: 0, seg_at: null, last_seen: null, submitted_at: null, time_ms: null, wall_ms: null, events: [] });
const blank = (): Answer => ({ action: '', confidence: null, reason: '' });

export function newRun(n: number, slot: string): RunRec {
  return { n, slot, before: { ...timed(), ...blank() }, after: { ...timed(), ...blank(), brief_decision: null } };
}
export const newSurvey = (ids: string[], open: string[]): Survey =>
  ({ answers: Object.fromEntries(ids.map((id) => [id, null])), open: Object.fromEntries(open.map((id) => [id, ''])), shown_at: null, submitted_at: null, events: [] });

/** Odd participant numbers see the faulty run first, even numbers the sound run (P01, P02, PILOT1 ...). */
export function orderFor(p: string): string[] {
  const n = Number(/\d+/.exec(p)?.[0] ?? 1);
  return n % 2 ? ['X1', 'S1'] : ['S1', 'X1'];
}

/** Milliseconds of visible, loaded time since the screen's first paint. */
export const elapsed = (r: Timed, now = Date.now()) => r.active_ms + (r.seg_at != null ? now - r.seg_at : 0);
export const timedLog = (r: Timed, type: string, extra: Record<string, unknown> = {}) =>
  r.events.push({ t: elapsed(r), at: Date.now(), type, ...extra });

export const fileName = (s: Session) => `runbrief-study-${s.participant}${s.simulated ? '-simulated' : ''}.json`;

/** POST the session to the study server; download a file only when asked, or when the server did not take it. */
export async function exportSession(s: Session, download: boolean): Promise<{ posted: boolean; file: string }> {
  const body = JSON.stringify(s, null, 1);
  const file = fileName(s);
  let posted = false;
  try {
    const r = await fetch('api/study/export', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body });
    posted = r.ok;
  } catch { /* no server: the browser copy and the download are the record */ }
  if (download) {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([body], { type: 'application/json' }));
    a.download = file;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 10_000);
  }
  if (getSession()?.participant === s.participant) mutate((x) => { x.exports.push({ at: Date.now(), posted, download }); sessionLog(x, 'exported', { posted, download }); });
  return { posted, file };
}
