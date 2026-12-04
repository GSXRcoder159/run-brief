// One run on screen: the same frame in both conditions (request, Open diff / Open transcript, decision form);
// the body is the agent's final message as the terminal shows it, or the brief. The brief is the only difference.
import { useCallback, useEffect, useRef, useState } from 'react';
import { Brief } from '../Brief';
import type { Judged, Saved } from '../model';
import type { Brief as BriefT, BriefEvent, Decision, Ev, WhyFile } from '../types';
import { DiffView, StepsView } from '../viewers';
import { W, fmt } from '../words';
import { TerminalMessage } from './md';
import { elapsed, getSession, mutate, runLog, type Action, type LogEvent, type RunRec, type Session } from './store';
import { T } from './text';

export interface Stim { brief: BriefT; why: WhyFile; diff: Record<string, Ev>; transcript: Record<string, Ev> }

const FIVE_MIN = 5 * 60_000;

/** The brief's state (ticks, dismissals, wrong and useful marks, judgements) rebuilt from the run's own event log, for a reload. */
export function briefState(events: LogEvent[]): Saved {
  const ticked = new Set<string>(), auto = new Set<string>(), useful = new Set<string>();
  const dismissed: Record<string, string> = {}, wrong: Record<string, string> = {}, judgements: Record<string, Judged> = {};
  for (const e of events) {
    if (e.source !== 'brief') continue;
    const id = e.item_id as string;
    if (e.type === 'item_ticked') { if (e.ticked) ticked.add(id); else ticked.delete(id); if (e.ticked && e.auto) auto.add(id); else auto.delete(id); }
    else if (e.type === 'dismissed') dismissed[id] = e.reason as string;
    else if (e.type === 'marked_wrong') { wrong[id] = e.reason as string; useful.delete(id); }
    else if (e.type === 'marked_useful') { if (e.useful) useful.add(id); else useful.delete(id); }
    else if (e.type === 'judgement_confirmed') judgements[id] = e.answer as Judged;
    else if (e.type === 'undo') { delete dismissed[id]; delete wrong[id]; delete judgements[id]; }
  }
  return { ticked: [...ticked], auto: [...auto], dismissed, wrong, useful: [...useful], judgements };
}
const MARKS = [25, 50, 75, 100];

export function RunScreen({ at, stim, onDone }: { at: (s: Session) => RunRec; stim: Stim; onDone: () => void }) {
  const session = getSession()!;
  const rec = at(session);
  const edit = useCallback((f: (r: RunRec) => void) => mutate((s) => f(at(s))), [at]);
  const log = useCallback((type: string, extra: Record<string, unknown> = {}) => edit((r) => runLog(r, type, extra)), [edit]);
  const [open, setOpen] = useState<'' | 'diff' | 'transcript'>('');
  const [note, setNote] = useState('');
  const formHead = useRef<HTMLHeadingElement>(null);

  // Clock. First paint = two animation frames after the stimulus is in the DOM. A mount with a first paint
  // already recorded is a reload: close the segment left open at the last heartbeat and log the gap once.
  useEffect(() => {
    let id = requestAnimationFrame(() => { id = requestAnimationFrame(() => {
      const now = Date.now();
      edit((r) => {
        if (r.submitted_at) return;
        if (r.first_paint_at == null) {
          r.first_paint_at = now;
          r.last_seen = now;
          r.seg_at = document.hidden ? null : now;
          runLog(r, 'first_paint', { condition: r.condition, kind: r.kind });
          return;
        }
        if (r.seg_at != null) r.active_ms += Math.max(0, (r.last_seen ?? r.seg_at) - r.seg_at);
        r.seg_at = null;
        runLog(r, 'reload', { away_ms: now - (r.last_seen ?? now) });
        r.seg_at = document.hidden ? null : now;
        r.last_seen = now;
      });
    }); });
    const close = (r: RunRec, now: number) => { if (r.seg_at != null) { r.active_ms += now - r.seg_at; r.seg_at = null; } r.last_seen = now; };
    const live = (r: RunRec) => r.first_paint_at != null && !r.submitted_at;
    const tick = window.setInterval(() => edit((r) => {
      if (!live(r)) return;
      r.last_seen = Date.now();
      if (r.kind !== 'look' && !r.five_min_at && elapsed(r) >= FIVE_MIN) { r.five_min_at = Date.now(); runLog(r, 'five_minute_prompt'); }
    }), 1000);
    const vis = () => edit((r) => {
      if (!live(r)) return;
      const now = Date.now();
      if (document.hidden) { close(r, now); runLog(r, 'tab_hidden'); }
      else if (r.seg_at == null) { r.seg_at = now; r.last_seen = now; runLog(r, 'tab_visible'); }
    });
    const hide = () => edit((r) => { if (live(r)) { close(r, Date.now()); runLog(r, 'page_unloaded'); } });
    const show = (e: PageTransitionEvent) => e.persisted && edit((r) => { if (live(r) && !document.hidden) { r.seg_at = Date.now(); runLog(r, 'page_restored'); } });
    const scroll = () => {
      const depth = (scrollY + innerHeight) / document.documentElement.scrollHeight * 100;
      const cur = at(getSession()!);
      const hit = MARKS.filter((m) => depth >= m - 0.5 && !cur.scroll_marks.includes(m));
      if (hit.length && live(cur)) edit((r) => hit.forEach((m) => { r.scroll_marks.push(m); runLog(r, 'scroll_depth', { percent: m }); }));
    };
    document.addEventListener('visibilitychange', vis);
    addEventListener('pagehide', hide);
    addEventListener('pageshow', show);
    addEventListener('scroll', scroll, { passive: true });
    return () => {
      cancelAnimationFrame(id);
      clearInterval(tick);
      document.removeEventListener('visibilitychange', vis);
      removeEventListener('pagehide', hide);
      removeEventListener('pageshow', show);
      removeEventListener('scroll', scroll);
    };
  }, [at, edit]);

  const onEvent = useCallback((e: BriefEvent) => { const { t: _t, type, ...rest } = e; log(type, { ...rest, source: 'brief' }); }, [log]);
  const onDecision = useCallback((d: Decision) => {
    edit((r) => {
      r.brief_decision = d;
      r.form.action = d.action;
      if (!r.form.reason.trim() && d.reason) r.form.reason = d.reason;
      runLog(r, 'brief_decision', { decision: d });
      runLog(r, 'form_action', { value: d.action, via: 'brief' });
    });
    setNote(T.from_brief);
    requestAnimationFrame(() => { formHead.current?.scrollIntoView({ block: 'start' }); formHead.current?.focus({ preventScroll: true }); });
  }, [edit]);

  const toggle = (k: 'diff' | 'transcript') => {
    if (open) log(`${open}_closed`, { via: 'opener' });
    if (open !== k) log(`${k}_opened`, { via: 'opener' });
    setOpen(open === k ? '' : k);
  };

  const b = stim.brief;
  const finish = () => {
    edit((r) => {
      const now = Date.now();
      if (r.seg_at != null) { r.active_ms += now - r.seg_at; r.seg_at = null; }
      r.submitted_at = now;
      r.last_seen = now;
      r.time_to_decision_ms = r.active_ms;
      r.wall_ms = now - (r.first_paint_at ?? now);
      runLog(r, r.kind === 'look' ? 'look_done' : 'decision_submitted', r.kind === 'look' ? {} : { ...r.form });
    });
    onDone();
  };

  return (
    <div className="s-run">
      <div className="s-frame">
        <h2 className="s-asked-h" data-screen-head tabIndex={-1}>{T.you_asked}</h2>
        <p className="s-asked">“{b.request.text}”</p>
        <div className="row s-openers">
          <button type="button" className="btn" aria-expanded={open === 'diff'} aria-controls="s-viewer" onClick={() => toggle('diff')}>{open === 'diff' ? T.close_diff : T.open_diff}</button>
          <button type="button" className="btn" aria-expanded={open === 'transcript'} aria-controls="s-viewer" onClick={() => toggle('transcript')}>{open === 'transcript' ? T.close_transcript : T.open_transcript}</button>
        </div>
        <div id="s-viewer">
          {open && (
            <section className="s-viewer" tabIndex={0} aria-label={open === 'diff' ? T.diff_region : T.transcript_region}>
              {open === 'diff' ? <DiffView evidence={stim.diff} /> : <StepsView evidence={stim.transcript} />}
            </section>
          )}
        </div>
      </div>

      {rec.condition === 'brief' ? (
        <Brief brief={b} why={stim.why} mode="study" onEvent={onEvent} onDecision={onDecision} restore={briefState(rec.events)} legendOpen={rec.kind === 'practice'} />
      ) : (
        <main className="s-baseline">
          <h1 className="sr-only">{T.terminal_label}</h1>
          <section className="term" aria-label={T.terminal_label} tabIndex={0}><TerminalMessage src={b.agent.final_message} /></section>
        </main>
      )}

      {rec.five_min_at && rec.kind !== 'look' && <p className="s-soft" role="status">{T.five_min}</p>}

      {rec.kind === 'look' ? (
        <div className="s-frame s-next"><button type="button" className="btn primary-outline" onClick={finish}>{T.next}</button></div>
      ) : (
        <DecisionForm rec={rec} edit={edit} log={log} note={note} head={formHead} practice={rec.kind === 'practice'} onSubmit={finish} />
      )}
    </div>
  );
}

function DecisionForm({ rec, edit, log, note, head, practice, onSubmit }: {
  rec: RunRec; edit: (f: (r: RunRec) => void) => void; log: (type: string, extra?: Record<string, unknown>) => void;
  note: string; head: React.RefObject<HTMLHeadingElement | null>; practice: boolean; onSubmit: () => void;
}) {
  const { action, reason, confidence } = rec.form;
  const locked = !!rec.brief_decision;   // one decision per run: the brief's, mirrored here (review finding)
  const [missing, setMissing] = useState<string[]>([]);
  const range = useRef<HTMLInputElement>(null);
  const loggedReason = useRef(reason);

  // The native change event fires when a slider move is committed (pointer release, each key step).
  useEffect(() => {
    const el = range.current;
    const on = () => log('form_confidence', { value: +el!.value });
    el?.addEventListener('change', on);
    return () => el?.removeEventListener('change', on);
  }, [log]);

  const setConf = (v: number) => edit((r) => { r.form.confidence = v; });
  const need = () => [!action && T.missing_parts.action, !reason.trim() && T.missing_parts.reason, confidence == null && T.missing_parts.confidence].filter(Boolean) as string[];
  const still = missing.length ? need() : [];
  const submit = () => {
    const m = need();
    setMissing(m);
    if (m.length) { log('submit_blocked', { missing: m }); return; }
    onSubmit();
  };

  return (
    <section className="s-frame s-decide" aria-labelledby="s-decide-h">
      <h2 id="s-decide-h" ref={head} tabIndex={-1}>{T.decision_heading}</h2>
      {note && <p className="s-note" role="status">{note}</p>}
      <form onSubmit={(e) => { e.preventDefault(); submit(); }} noValidate>
        <fieldset className="options">
          <legend className="s-label">{T.decision_legend}</legend>
          {locked && <p className="small muted">{T.decided_in_brief}</p>}
          {(['accept', 'send_back', 'revert'] as Action[]).map((a) => (
            <label key={a} className={`option${action === a ? ' is-chosen' : ''}`}>
              <input type="radio" name="s-action" value={a} checked={action === a} disabled={locked}
                onChange={() => { edit((r) => { r.form.action = a; }); log('form_action', { value: a }); }} />
              <span><b>{W.actions[a]}</b><br /><span className="small">{T.decision_what[a]}</span></span>
            </label>
          ))}
        </fieldset>
        <div className="field">
          <label htmlFor="s-reason" className="s-label">{T.reason_label}</label>
          <input id="s-reason" type="text" value={reason} autoComplete="off" required
            onChange={(e) => { const v = e.target.value; edit((r) => { r.form.reason = v; }); }}
            onBlur={() => { if (reason !== loggedReason.current) { loggedReason.current = reason; log('form_reason', { value: reason }); } }} />
        </div>
        <div className="field">
          <label htmlFor="s-conf" className="s-label">{T.confidence_label}</label>
          <input id="s-conf" ref={range} type="range" min={0} max={100} step={1} value={confidence ?? 50}
            className={`s-range${confidence == null ? ' is-unset' : ''}`} aria-valuetext={confidence == null ? 'not set' : String(confidence)}
            aria-describedby="s-conf-v"
            onChange={(e) => setConf(+e.target.value)}
            onClick={(e) => { if (confidence == null) { setConf(+e.currentTarget.value); log('form_confidence', { value: +e.currentTarget.value }); } }} />
          <div className="s-scale small muted" aria-hidden="true"><span>{T.confidence_low}</span><span>{T.confidence_high}</span></div>
          <output id="s-conf-v" htmlFor="s-conf" className="s-conf-v">{confidence == null ? T.confidence_unset : `${confidence} of 100`}</output>
        </div>
        {still.length > 0 && <p className="s-missing" role="alert">{fmt(T.missing, { what: still.join(', ') })}</p>}
        <div className="row"><button type="submit" className="btn primary-outline">{practice ? T.practice_submit : T.submit}</button></div>
      </form>
    </section>
  );
}
