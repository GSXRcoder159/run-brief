// The study: '#/study?p=P01' runs a whole self-serve session; '#/study/admin' lists the sessions in this browser.
// The answers live only in public/study/debrief.json, fetched on the last screen. Nothing in this bundle knows which
// run is faulty. No screen links to the run list.
import { useEffect, useRef, useState } from 'react';
import type { Brief as BriefT, Ev, WhyFile } from '../types';
import { fmt } from '../words';
import { Markdown } from './md';
import { AfterScreen, BeforeScreen, type Stim } from './Run';
import {
  exportSession, getSession, keyFor, listSessions, loadSession, mutate, newRun, newSurvey, orderFor, SCHEMA, sessionLog, setSession, useSession,
  type Session,
} from './store';
import { GROUPS, ITEMS, OPEN, SCALE5, SCALE7, T } from './text';
import './study.css';

const STEPS = ['welcome', 'about', 'scenario', 'before:1', 'after:1', 'before:2', 'after:2', 'survey', 'end'];
const stageOf = (step: string) => (step.endsWith(':1') ? 1 : step.endsWith(':2') ? 2 : step === 'survey' ? 3 : step === 'end' ? 4 : 0);

interface StimIndex { slots: Record<string, { source: string; placeholder: boolean }> }
interface Debrief { slots: Record<string, { correct: string[]; problem: string }> }

async function getJSON<T>(url: string): Promise<T> {
  const r = await fetch(url, { cache: 'no-store' });
  if (!r.ok) throw new Error(`${url}: ${r.status} ${r.statusText}`);
  return r.json() as Promise<T>;
}

export function Study({ hash }: { hash: string }) {
  if (/^#\/study\/admin\b/.test(hash)) return <Admin />;
  const p = (new URLSearchParams(hash.split('?')[1] ?? '').get('p') ?? '').trim().toUpperCase();
  return /^(P\d{2,3}|PILOT\d{1,3})$/.test(p) ? <Session_ p={p} key={p} /> : <Start />;
}

/** The slim study header: the title, the stage name and five dots. Nothing else. */
function Shell({ stage, children }: { stage?: number; children: React.ReactNode }) {
  return (
    <div className="study">
      <header className="top">
        <div className="top-in">
          <span className="run-title">{T.title}</span>
          <span className="spacer" />
          {stage != null && (
            <span className="s-stage">
              <span>{T.stages[stage]}</span>
              <span className="s-dots" role="img" aria-label={fmt(T.stage_of, { n: stage + 1, of: T.stages.length })}>
                {T.stages.map((_, i) => <span key={i} className={i < stage ? 'done' : i === stage ? 'now' : undefined} />)}
              </span>
            </span>
          )}
        </div>
      </header>
      {children}
    </div>
  );
}

function Session_({ p }: { p: string }) {
  const s = useSession();
  const [stims, setStims] = useState<Record<string, Stim> | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    document.title = T.title;
    (async () => {
      try {
        // Both runs are fetched up front, so a network drop mid-session cannot block a run.
        const index = await getJSON<StimIndex>('study/stimuli.json');
        const slots = Object.keys(index.slots);
        const loaded = Object.fromEntries(await Promise.all(slots.map(async (slot) => {
          const d = `study/stimuli/${slot}/`;
          const [brief, why, diff, transcript] = await Promise.all([
            getJSON<BriefT>(d + 'brief.json'), getJSON<WhyFile>(d + 'why.json'), getJSON<Record<string, Ev>>(d + 'diff.json'), getJSON<Record<string, Ev>>(d + 'transcript.json'),
          ]);
          return [slot, { brief, why, diff, transcript }] as const;
        })));
        const stored = loadSession(p);
        if (stored) {
          setSession(stored);
          mutate((x) => sessionLog(x, 'page_loaded', { step: x.steps[x.step] }));
        } else {
          const order = orderFor(p);
          const fresh: Session = {
            schema: SCHEMA, participant: p, order,
            simulated: (window as { __RUNBRIEF_SIMULATED__?: boolean }).__RUNBRIEF_SIMULATED__ === true,
            stimuli: index.slots, created_at: Date.now(), user_agent: navigator.userAgent, consent: null,
            background: { agents: [], agents_other: '', frequency: '', review: '', role: '' },
            step: 0, steps: STEPS, runs: order.map((slot, i) => newRun(i + 1, slot)),
            survey: newSurvey(ITEMS.map((it) => it.id), OPEN.map((o) => o.id)),
            events: [], finished_at: null, exports: [],
          };
          sessionLog(fresh, 'session_created', { step: STEPS[0] });
          setSession(fresh);
        }
        setStims(loaded);
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      }
    })();
    return () => setSession(null);
  }, [p]);

  const step = s ? s.steps[s.step] : '';
  // Each new screen starts at the top, with focus on its heading.
  useEffect(() => {
    window.scrollTo(0, 0);
    requestAnimationFrame(() => document.querySelector<HTMLElement>('[data-screen-head]')?.focus({ preventScroll: true }));
  }, [step]);

  if (error) return <Shell><main className="s-main"><p role="alert">{error}</p></main></Shell>;
  if (!s || !stims) return <Shell><main className="s-main"><p role="status">…</p></main></Shell>;

  const next = () => mutate((x) => { if (x.step < x.steps.length - 1) x.step += 1; sessionLog(x, 'step', { step: x.steps[x.step] }); });
  if (s.consent && !s.consent.agreed) return <Shell><main className="s-main"><p className="s-lead" data-screen-head tabIndex={-1}>{T.declined}</p></main></Shell>;
  return <Shell stage={stageOf(step)}><Screen key={step} s={s} step={step} stims={stims} next={next} /></Shell>;
}

const Head = ({ children }: { children: React.ReactNode }) => <h1 className="s-h" data-screen-head tabIndex={-1}>{children}</h1>;
const Go = ({ children = T.next }: { children?: React.ReactNode }) => <div className="s-actions"><button type="submit" className="btn primary s-go">{children}</button></div>;

function Screen({ s, step, stims, next }: { s: Session; step: string; stims: Record<string, Stim>; next: () => void }) {
  const [kind, arg] = step.split(':');
  const i = Number(arg) - 1;
  switch (kind) {
    case 'welcome': return <Welcome next={next} />;
    case 'about': return <About s={s} next={next} />;
    case 'scenario':
      return (
        <main className="s-main">
          <form className="s-text" onSubmit={(e) => { e.preventDefault(); next(); }}>
            <Head>{T.scenario_heading}</Head>
            {T.scenario.map((x) => <p key={x}>{x}</p>)}
            <h2 className="s-q">{T.glossary_heading}</h2>
            <dl className="s-gloss">{T.glossary.map(([w, d]) => <div key={w}><dt>{w}:</dt> <dd>{d}</dd></div>)}</dl>
            <Go>{T.scenario_go}</Go>
          </form>
        </main>
      );
    case 'before': return <BeforeScreen key={step} at={(x) => x.runs[i].before} stim={stims[s.runs[i].slot]} n={i + 1} onDone={next} />;
    case 'after':
      return (
        <AfterScreen key={step} at={(x) => x.runs[i].after} stim={stims[s.runs[i].slot]} n={i + 1} onDone={next}
          coach={i === 0 && !s.events.some((e) => e.type === 'coach_dismissed')} onCoachDone={() => mutate((x) => sessionLog(x, 'coach_dismissed'))} />
      );
    case 'survey': return <Survey s={s} next={next} />;
    case 'end': return <End s={s} />;
  }
  return null;
}

function Welcome({ next }: { next: () => void }) {
  const [text, setText] = useState<string | null>(null);
  const [agree, setAgree] = useState(false);
  useEffect(() => { fetch('study/consent.md', { cache: 'no-store' }).then((r) => (r.ok ? r.text() : Promise.reject(r.status))).then(setText, () => setText('')); }, []);
  const decide = (agreed: boolean) => {
    mutate((x) => { x.consent = { agreed, at: Date.now() }; sessionLog(x, agreed ? 'consent_agreed' : 'consent_declined'); });
    if (agreed) next();
  };
  return (
    <main className="s-main">
      <form className="s-text" onSubmit={(e) => { e.preventDefault(); if (agree && text) decide(true); }}>
        <Head>{T.welcome_heading}</Head>
        {text == null ? <p role="status">…</p> : <div className="s-consent"><Markdown src={text} /></div>}
        <label className="s-check"><input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} /> {T.agree}</label>
        <div className="s-actions">
          <button type="button" className="lnk" onClick={() => decide(false)}>{T.decline}</button>
          <button type="submit" className="btn primary s-go" disabled={!agree || !text}>{T.start}</button>
        </div>
      </form>
    </main>
  );
}

/** Radio choices that look like buttons, one row (wraps on a phone). */
function Pick({ name, options, value, onChange }: { name: string; options: readonly string[]; value: string; onChange(v: string): void }) {
  return (
    <div className="s-seg s-seg-list">
      {options.map((o) => (
        <label key={o} className="s-opt"><input type="radio" name={name} value={o} checked={value === o} onChange={() => onChange(o)} /><span>{o}</span></label>
      ))}
    </div>
  );
}

function About({ s, next }: { s: Session; next: () => void }) {
  const b = s.background;
  const [tried, setTried] = useState(false);
  const set = (patch: Partial<Session['background']>) => mutate((x) => { Object.assign(x.background, patch); });
  const missing = !b.agents.length || !b.frequency || !b.review;
  return (
    <main className="s-main">
      <form className="s-text" onSubmit={(e) => { e.preventDefault(); setTried(true); if (!missing) { mutate((x) => sessionLog(x, 'background', { ...x.background })); next(); } }} noValidate>
        <Head>{T.about_heading}</Head>
        <fieldset className="s-field">
          <legend className="s-q">{T.agents_q}</legend>
          <div className="s-seg s-seg-list">
            {T.agents.map((a) => (
              <label key={a} className="s-opt">
                <input type="checkbox" checked={b.agents.includes(a)} onChange={(e) => set({ agents: e.target.checked ? [...b.agents, a] : b.agents.filter((x) => x !== a) })} /><span>{a}</span>
              </label>
            ))}
          </div>
          {b.agents.includes('Other') && (
            <input type="text" aria-label={T.agents_other} placeholder={T.agents_other} value={b.agents_other} onChange={(e) => set({ agents_other: e.target.value })} />
          )}
        </fieldset>
        <fieldset className="s-field"><legend className="s-q">{T.freq_q}</legend><Pick name="freq" options={T.freq} value={b.frequency} onChange={(v) => set({ frequency: v })} /></fieldset>
        <fieldset className="s-field"><legend className="s-q">{T.review_q}</legend><Pick name="review" options={T.review} value={b.review} onChange={(v) => set({ review: v })} /></fieldset>
        <div className="field">
          <label htmlFor="s-role" className="s-q">{T.role_q}</label>
          <input id="s-role" type="text" autoComplete="off" placeholder={T.role_hint} value={b.role} onChange={(e) => set({ role: e.target.value })} />
        </div>
        {tried && missing && <p className="s-missing" role="alert">{T.about_missing}</p>}
        <Go />
      </form>
    </main>
  );
}

function Survey({ s, next }: { s: Session; next: () => void }) {
  const q = s.survey;
  const [tried, setTried] = useState(false);
  useEffect(() => { if (!getSession()!.survey.shown_at) mutate((x) => { x.survey.shown_at = Date.now(); }); }, []);
  const rate = (id: string, v: number) => mutate((x) => {
    x.survey.answers[id] = v;
    x.survey.events.push({ t: Date.now() - (x.survey.shown_at ?? Date.now()), at: Date.now(), type: 'rate', item: id, value: v });
  });
  const left = ITEMS.filter((it) => q.answers[it.id] == null).length;
  const submit = () => {
    setTried(true);
    if (left) return;
    mutate((x) => { x.survey.submitted_at = Date.now(); sessionLog(x, 'survey_submitted'); });
    next();
  };
  return (
    <main className="s-main">
      <form className="s-text s-survey" onSubmit={(e) => { e.preventDefault(); submit(); }} noValidate>
        <Head>{T.survey_heading}</Head>
        <p className="s-lead">{T.survey_lead}</p>
        {GROUPS.map((g) => (
          <section key={g.id} className="s-group" aria-labelledby={`g-${g.id}`}>
            <h2 id={`g-${g.id}`} className="s-gh">{g.title}</h2>
            {g.scale === 7 && <p className="s-sub">{T.survey_seven}</p>}
            {g.items.map((it) => {
              const vals = Array.from({ length: g.scale }, (_, k) => k + 1);
              const ends = g.scale === 5 ? SCALE5 : SCALE7;
              return (
                <fieldset key={it.id} className="s-field">
                  <legend className="s-item">{it.text}</legend>
                  <div className={`s-seg s-scale s-scale-${g.scale}`}>
                    {vals.map((v) => (
                      <label key={v} className="s-opt">
                        <input type="radio" name={it.id} value={v} checked={q.answers[it.id] === v} onChange={() => rate(it.id, v)}
                          aria-label={g.scale === 5 ? SCALE5.points[v - 1] : `${v}${v === 1 ? `, ${SCALE7.low}` : v === 7 ? `, ${SCALE7.high}` : ''}`} />
                        <span aria-hidden="true">{v}</span>
                      </label>
                    ))}
                  </div>
                  <div className="s-ends" aria-hidden="true"><span>{ends.low}</span><span>{ends.high}</span></div>
                </fieldset>
              );
            })}
          </section>
        ))}
        {OPEN.map((o) => (
          <div key={o.id} className="field">
            <label htmlFor={`o-${o.id}`} className="s-q">{o.text}</label>
            <textarea id={`o-${o.id}`} rows={3} value={q.open[o.id]} onChange={(e) => { const v = e.target.value; mutate((x) => { x.survey.open[o.id] = v; }); }} />
          </div>
        ))}
        {tried && left > 0 && <p className="s-missing" role="alert">{fmt(T.survey_missing, { n: left })}</p>}
        <Go>{T.survey_submit}</Go>
      </form>
    </main>
  );
}

function End({ s }: { s: Session }) {
  const [d, setD] = useState<Debrief | null>(null);
  const [failed, setFailed] = useState(false);
  const [posted, setPosted] = useState<boolean | null>(s.exports.some((e) => e.posted) || null);
  const once = useRef(false);
  useEffect(() => {
    if (once.current) return;
    once.current = true;
    if (!getSession()!.finished_at) mutate((x) => { x.finished_at = Date.now(); sessionLog(x, 'finished'); });
    getJSON<Debrief>('study/debrief.json').then(setD, () => setFailed(true));
    if (!getSession()!.exports.some((e) => e.posted)) exportSession(getSession()!, false).then((r) => setPosted(r.posted));
  }, []);
  return (
    <main className="s-main">
      <div className="s-text">
        <Head>{T.end_heading}</Head>
        {posted === null ? <p role="status">{T.end_loading}</p> : posted ? <p role="status">{fmt(T.end_saved, { p: s.participant })}</p> : (
          <div className="s-card" role="alert">
            <p>{T.end_not_saved}</p>
            <div className="s-actions"><button type="button" className="btn primary" onClick={() => exportSession(getSession()!, true).then((r) => setPosted(r.posted || false))}>{T.download}</button></div>
          </div>
        )}
        <p className="s-lead">{T.end_runs_lead}</p>
        {failed ? <p role="alert">{T.end_failed}</p> : !d ? <p role="status">{T.end_loading}</p> : (
          <ol className="s-debrief">
            {s.runs.map((r) => (
              <li key={r.n}>
                <h2 className="s-q">{fmt(T.end_run, { n: r.n })}</h2>
                <p>{d.slots[r.slot]?.problem}</p>
                {r.after.action && <p className="muted">{fmt(T.end_you, { action: T.choices[r.after.action] })}</p>}
              </li>
            ))}
          </ol>
        )}
        <p className="muted">{T.end_note}</p>
      </div>
    </main>
  );
}

// The team's screens. Plain on purpose; a participant never sees them.

function Start() {
  useEffect(() => { document.title = T.title; }, []);
  return (
    <Shell>
      <main className="s-main s-text">
        <h1 className="s-h">Study link</h1>
        <p>Open this page with a participant code, for example <code>#/study?p=P01</code> or <code>#/study?p=PILOT1</code>. Odd numbers see the faulty run first.</p>
        <p><a href="#/study/admin">Sessions in this browser</a></p>
      </main>
    </Shell>
  );
}

function Admin() {
  const [rows, setRows] = useState<Session[]>(() => listSessions().filter((x) => x.schema === SCHEMA));
  useEffect(() => { document.title = `Sessions · ${T.title}`; }, []);
  const when = (t: number) => new Date(t).toLocaleString();
  return (
    <Shell>
      <main className="s-main s-admin">
        <h1 className="s-h">Sessions in this browser</h1>
        {rows.length === 0 ? <p>None.</p> : (
          <table className="s-table">
            <thead><tr><th scope="col">Code</th><th scope="col">Step</th><th scope="col">Started</th><th scope="col">Saved to server</th><th scope="col"><span className="sr-only">Actions</span></th></tr></thead>
            <tbody>
              {rows.map((x) => (
                <tr key={x.participant}>
                  <th scope="row">{x.participant}{x.simulated && <span className="tag">simulated</span>}</th>
                  <td>{x.consent && !x.consent.agreed ? 'declined' : x.steps[x.step]}</td>
                  <td>{when(x.created_at)}</td>
                  <td>{x.exports.some((e) => e.posted) ? 'yes' : 'no'}</td>
                  <td className="row">
                    <button type="button" className="btn small" onClick={() => exportSession(x, true)}>Download</button>
                    <button type="button" className="btn small" onClick={() => { if (prompt(`Type ${x.participant} to delete this session from this browser`) === x.participant) { localStorage.removeItem(keyFor(x.participant)); setRows(listSessions().filter((y) => y.schema === SCHEMA)); } }}>Delete…</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </main>
    </Shell>
  );
}
