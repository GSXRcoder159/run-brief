// The two screens of one run. Before: the participant's request and the agent's own final message, as the end of a
// Claude Code session looks, then one question. After: the real brief, decided with the brief's own bar.
import { useCallback, useEffect, useRef, useState } from 'react';
import { Brief } from '../Brief';
import type { Judged, Saved } from '../model';
import type { Brief as BriefT, BriefEvent, Decision, Ev, WhyFile } from '../types';
import { StepsView } from '../viewers';
import { fmt } from '../words';
import { getSession, mutate, timedLog, type Answer, type Choice, type LogEvent, type Session, type Timed } from './store';
import { T } from './text';

export interface Stim { brief: BriefT; why: WhyFile; diff: Record<string, Ev>; transcript: Record<string, Ev> }
type At = (s: Session) => Timed & Answer;

/** The brief's state (ticks, dismissals, wrong and useful marks, judgements) rebuilt from the screen's own event log, for a reload. */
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

/** The screen's clock. First paint = two animation frames after mount. A mount with a first paint already recorded
 *  is a reload: close the segment left open at the last heartbeat and log the gap once. */
function useClock<R extends Timed & Answer>(at: (s: Session) => R) {
  const atRef = useRef(at);
  atRef.current = at;
  const edit = useCallback((f: (r: R) => void) => mutate((s) => f(atRef.current(s))), []);
  useEffect(() => {
    let id = requestAnimationFrame(() => { id = requestAnimationFrame(() => {
      const now = Date.now();
      edit((r) => {
        if (r.submitted_at) return;
        if (r.first_paint_at == null) {
          r.first_paint_at = now;
          r.last_seen = now;
          r.seg_at = document.hidden ? null : now;
          timedLog(r, 'first_paint');
          return;
        }
        if (r.seg_at != null) r.active_ms += Math.max(0, (r.last_seen ?? r.seg_at) - r.seg_at);
        r.seg_at = null;
        timedLog(r, 'reload', { away_ms: now - (r.last_seen ?? now) });
        r.seg_at = document.hidden ? null : now;
        r.last_seen = now;
      });
    }); });
    const close = (r: Timed, now: number) => { if (r.seg_at != null) { r.active_ms += now - r.seg_at; r.seg_at = null; } r.last_seen = now; };
    const live = (r: Timed) => r.first_paint_at != null && !r.submitted_at;
    const tick = window.setInterval(() => edit((r) => { if (live(r)) r.last_seen = Date.now(); }), 1000);
    const vis = () => edit((r) => {
      if (!live(r)) return;
      const now = Date.now();
      if (document.hidden) { close(r, now); timedLog(r, 'tab_hidden'); }
      else if (r.seg_at == null) { r.seg_at = now; r.last_seen = now; timedLog(r, 'tab_visible'); }
    });
    const hide = () => edit((r) => { if (live(r)) { close(r, Date.now()); timedLog(r, 'page_unloaded'); } });
    const show = (e: PageTransitionEvent) => e.persisted && edit((r) => { if (live(r) && !document.hidden) { r.seg_at = Date.now(); timedLog(r, 'page_restored'); } });
    document.addEventListener('visibilitychange', vis);
    addEventListener('pagehide', hide);
    addEventListener('pageshow', show);
    return () => {
      cancelAnimationFrame(id);
      clearInterval(tick);
      document.removeEventListener('visibilitychange', vis);
      removeEventListener('pagehide', hide);
      removeEventListener('pageshow', show);
    };
  }, [edit]);
  const log = useCallback((type: string, extra: Record<string, unknown> = {}) => edit((r) => timedLog(r, type, extra)), [edit]);
  const finish = useCallback((done: () => void) => {
    edit((r) => {
      const now = Date.now();
      if (r.seg_at != null) { r.active_ms += now - r.seg_at; r.seg_at = null; }
      r.submitted_at = now;
      r.last_seen = now;
      r.time_ms = r.active_ms;
      r.wall_ms = now - (r.first_paint_at ?? now);
      timedLog(r, 'submitted', { action: r.action, confidence: r.confidence, reason: r.reason });
    });
    done();
  }, [edit]);
  return { edit, log, finish };
}

/** Five labelled choices as radio buttons that look like buttons; arrow keys move between them. */
export function Sure({ name, value, onChange }: { name: string; value: number | null; onChange(v: number): void }) {
  return (
    <fieldset className="s-field">
      <legend className="s-q">{T.sure}</legend>
      <div className="s-seg s-seg-5">
        {T.sure_scale.map((label, i) => (
          <label key={label} className="s-opt">
            <input type="radio" name={name} value={i + 1} checked={value === i + 1} onChange={() => onChange(i + 1)} />
            <span>{label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

export function BeforeScreen({ at, stim, n, onDone }: { at: At; stim: Stim; n: number; onDone: () => void }) {
  const { edit, log, finish } = useClock(at);
  const r = at(getSession()!);
  const [tried, setTried] = useState(false);
  const missing = !r.action || r.confidence == null;
  const set = (patch: Partial<Answer>) => { edit((x) => Object.assign(x, patch)); log('answer', patch); };
  return (
    <main className="s-main">
      <h1 className="s-h" data-screen-head tabIndex={-1}>{fmt(T.before_heading, { n })}</h1>
      <p className="s-lead">{T.before_lead}</p>
      <div className="s-session" aria-label={T.session_label} role="region">
        <StepsView evidence={{}} request={stim.brief.request.text} final={stim.brief.agent.final_message} />
      </div>
      <form className="s-card" onSubmit={(e) => { e.preventDefault(); setTried(true); if (missing) { log('submit_blocked'); return; } finish(onDone); }} noValidate>
        <fieldset className="s-field">
          <legend className="s-q">{T.what_do}</legend>
          <div className="s-seg">
            {(['accept', 'send_back'] as Choice[]).map((a) => (
              <label key={a} className="s-opt s-opt-big">
                <input type="radio" name={`before-${n}`} value={a} checked={r.action === a} onChange={() => set({ action: a })} />
                <span><b>{T.choices[a]}</b><span className="s-sub">{T.choices_what[a]}</span></span>
              </label>
            ))}
          </div>
        </fieldset>
        <Sure name={`before-sure-${n}`} value={r.confidence} onChange={(v) => set({ confidence: v })} />
        {tried && missing && <p className="s-missing" role="alert">{T.before_missing}</p>}
        <div className="s-actions"><button type="submit" className="btn primary s-go">{T.next}</button></div>
      </form>
    </main>
  );
}

export function AfterScreen({ at, stim, n, coach, onCoachDone, onDone }: {
  at: (s: Session) => Timed & Answer & { brief_decision: Decision | null }; stim: Stim; n: number; coach: boolean; onCoachDone: () => void; onDone: () => void;
}) {
  const { edit, log, finish } = useClock(at);
  const r = at(getSession()!);
  const onEvent = useCallback((e: BriefEvent) => { const { t: _t, type, ...rest } = e; log(type, { ...rest, source: 'brief' }); }, [log]);
  const fields = (
    <>
      <div className="field">
        <label htmlFor={`why-${n}`} className="s-q">{T.why}</label>
        <input id={`why-${n}`} type="text" value={r.reason} autoComplete="off" onChange={(e) => { const v = e.target.value; edit((x) => { x.reason = v; }); }}
          onBlur={() => log('reason', { value: r.reason })} />
      </div>
      <Sure name={`after-sure-${n}`} value={r.confidence} onChange={(v) => { edit((x) => { x.confidence = v; }); log('answer', { confidence: v }); }} />
    </>
  );
  const study = {
    fields, submit: T.submit, ready: !!r.reason.trim() && r.confidence != null, missing: T.after_missing,
    onSubmit: (d: Decision) => {
      edit((x) => { x.brief_decision = d; x.action = d.action as Choice; });
      finish(onDone);
    },
  };
  return (
    <div className={coach ? 's-coach' : undefined}>
      <div className="s-main s-main-top">
        <h1 className="s-h" data-screen-head tabIndex={-1}>{fmt(T.after_heading, { n })}</h1>
        <p className="s-lead">{T.after_lead}</p>
        {coach && (
          <p className="s-hint" role="note">
            <span>{T.coach.map((x, i) => <span key={i} className="s-hint-i"><span className="s-mark" aria-hidden="true">{i + 1}</span>{x}</span>)}</span>
            <button type="button" className="lnk" onClick={onCoachDone}>{T.coach_done}</button>
          </p>
        )}
      </div>
      <Brief brief={stim.brief} why={stim.why} mode="study" onEvent={onEvent} restore={briefState(r.events)} study={study} />
    </div>
  );
}
