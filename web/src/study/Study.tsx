// The study harness: '#/study?p=P01' runs a whole session; '#/study/admin' is the facilitator's list.
// Ground truth lives only in public/study/debrief.json, fetched on the debrief screen, after the fourth
// decision and the second questionnaire. Nothing in this bundle knows which run is faulty.
import { useEffect, useMemo, useRef, useState } from 'react';
import type { Brief as BriefT, Ev, WhyFile } from '../types';
import { W, fmt } from '../words';
import { Markdown } from './md';
import { RunScreen, type Stim } from './Run';
import {
  exportSession, fileName, getSession, keyFor, listSessions, loadSession, mutate, newRun, sessionLog, setSession, useSession,
  type Action, type Cond, type RunRec, type Session,
} from './store';
import { ITEMS, Q_STEM, T, VIEW } from './text';
import './study.css';

const SLOTS = ['practice', 'X1', 'X2', 'S1', 'S2'];
const STEPS = ['consent', 'scenario', 'practice', 'look', 'ready', 'block:1', 'run:1', 'run:2', 'q:1', 'block:2', 'run:3', 'run:4', 'q:2', 'debrief'];

interface Table { participants: Record<string, number>; cells: Record<string, { slot: string; condition: Cond }[]> }
interface StimIndex { slots: Record<string, { source: string; placeholder: boolean }> }
interface Debrief { placeholder?: boolean; slots: Record<string, { correct: Action[]; problem: string }> }

async function getJSON<T>(url: string): Promise<T> {
  const r = await fetch(url, { cache: 'no-store' });
  if (!r.ok) throw new Error(`${url}: ${r.status} ${r.statusText}`);
  return r.json() as Promise<T>;
}

export function Study({ hash }: { hash: string }) {
  if (/^#\/study\/admin\b/.test(hash)) return <Admin />;
  const q = new URLSearchParams(hash.split('?')[1] ?? '');
  const p = (q.get('p') ?? '').trim();
  return p ? <Session_ p={p} cellParam={q.get('cell')} key={p} /> : <Start />;
}

function Shell({ progress, banner, children }: { progress?: { label: string; step: number; of: number }; banner?: boolean; children: React.ReactNode }) {
  return (
    <div className="app study">
      <header className="topbar">
        <span>{T.title}</span>
        {progress && (
          <span className="s-progress">
            <span>{progress.label}</span>
            <progress max={progress.of} value={progress.step} aria-label={progress.label} />
          </span>
        )}
      </header>
      {banner && <p className="s-banner">{T.placeholder_banner}</p>}
      {children}
    </div>
  );
}

function Session_({ p, cellParam }: { p: string; cellParam: string | null }) {
  const s = useSession();
  const [stims, setStims] = useState<Record<string, Stim> | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    document.title = T.title;
    (async () => {
      try {
        // All five stimuli are fetched up front, so a network drop mid-session cannot block a run.
        const [table, index] = await Promise.all([getJSON<Table>('study/counterbalance.json'), getJSON<StimIndex>('study/stimuli.json')]);
        const loaded = Object.fromEntries(await Promise.all(SLOTS.map(async (slot) => {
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
          const cell = cellParam ? Number(cellParam) : table.participants[p];
          if (!table.cells[String(cell)]) throw new Error(`${p} is not in the counterbalance table. Add &cell=1 to 8 to the link, for example #/study?p=${encodeURIComponent(p)}&cell=1`);
          const order = table.cells[String(cell)];
          const now = Date.now();
          const fresh: Session = {
            schema: 'runbrief-study/1', participant: p, cell, cell_source: cellParam ? 'link' : 'table',
            simulated: (window as { __RUNBRIEF_SIMULATED__?: boolean }).__RUNBRIEF_SIMULATED__ === true,
            placeholder_stimuli: SLOTS.some((x) => index.slots[x]?.placeholder !== false),
            stimuli: index.slots, created_at: now, user_agent: navigator.userAgent, consent: null,
            step: 0, steps: STEPS,
            practice: [newRun(0, 'practice', 'brief', 0, 'practice'), newRun(0, 'practice', 'baseline', 0, 'look')],
            runs: order.map((r, i) => newRun(i + 1, r.slot, r.condition, i < 2 ? 1 : 2, 'scored')),
            questionnaires: [1, 2].map((b) => ({ block: b, condition: order[(b - 1) * 2].condition, answers: Object.fromEntries(ITEMS.map((it) => [it.id, null])), shown_at: null, submitted_at: null, events: [] })),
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
  }, [p, cellParam]);

  const step = s ? s.steps[s.step] : '';
  // Move focus and scroll to the top of each new screen, so a keyboard or screen reader user starts there.
  useEffect(() => {
    window.scrollTo(0, 0);
    requestAnimationFrame(() => document.querySelector<HTMLElement>('[data-screen-head]')?.focus({ preventScroll: true }));
  }, [step]);

  if (error) return <Shell><main className="s-page"><h1>{T.title}</h1><p role="alert">{error}</p></main></Shell>;
  if (!s || !stims) return <Shell><main className="s-page"><p role="status">…</p></main></Shell>;

  const next = () => mutate((x) => { if (x.step < x.steps.length - 1) x.step += 1; sessionLog(x, 'step', { step: x.steps[x.step] }); });
  const [kind, arg] = step.split(':');
  const n = Number(arg);
  const label = kind === 'run' ? fmt(T.steps.run, { n }) : kind === 'block' ? fmt(T.steps.run, { n: n * 2 - 1 })
    : kind === 'q' ? fmt(T.steps.questions, { n }) : kind === 'practice' || kind === 'look' ? T.steps.practice : kind === 'debrief' ? T.steps.done : T.steps.intro;

  return (
    <Shell progress={{ label, step: s.step, of: s.steps.length - 1 }} banner={s.placeholder_stimuli}>
      <Screen key={step} s={s} step={step} stims={stims} next={next} />
    </Shell>
  );
}

const Head = ({ children }: { children: React.ReactNode }) => <h1 data-screen-head tabIndex={-1}>{children}</h1>;
const Next = ({ onClick, children = T.next }: { onClick: () => void; children?: React.ReactNode }) => (
  <div className="row s-actions"><button type="button" className="btn primary-outline" onClick={onClick}>{children}</button></div>
);

function Screen({ s, step, stims, next }: { s: Session; step: string; stims: Record<string, Stim>; next: () => void }) {
  const [kind, arg] = step.split(':');
  const n = Number(arg);
  const at = useMemo(() => {
    if (kind === 'practice') return (x: Session) => x.practice[0];
    if (kind === 'look') return (x: Session) => x.practice[1];
    if (kind === 'run') return (x: Session) => x.runs[n - 1];
    return null;
  }, [kind, n]);

  if (s.consent && !s.consent.agreed) return <main className="s-page"><Head>{T.consent_heading}</Head><p>{T.declined}</p></main>;

  switch (kind) {
    case 'consent': return <Consent next={next} />;
    case 'scenario':
      return <main className="s-page"><Head>{T.scenario_heading}</Head>{T.scenario.map((x, i) => <p key={i}>{x}</p>)}<Next onClick={next} /></main>;
    case 'practice':
    case 'look':
      return (
        <>
          <div className="s-page s-tutorial">
            <Head>{kind === 'practice' ? T.practice_heading : T.look_heading}</Head>
            {kind === 'practice' ? <ol className="s-list">{T.practice_steps.map((x, i) => <li key={i}>{x}</li>)}</ol> : <p>{T.look}</p>}
          </div>
          <RunScreen at={at!} stim={stims.practice} onDone={next} />
        </>
      );
    case 'ready':
      return <main className="s-page"><Head>{T.ready_heading}</Head>{T.ready.map((x, i) => <p key={i}>{x}</p>)}<Next onClick={next} /></main>;
    case 'block': {
      const cond = s.runs[(n - 1) * 2].condition;
      return <main className="s-page"><Head>{fmt(T.block_heading, { a: n * 2 - 1, b: n * 2 })}</Head><p className="s-big">{fmt(T.block, { view: VIEW[cond] })}</p><Next onClick={next} /></main>;
    }
    case 'run': {
      const r = s.runs[n - 1];
      return <RunScreen key={n} at={at!} stim={stims[r.slot]} onDone={next} />;
    }
    case 'q': return <Questions s={s} block={n} next={next} />;
    case 'debrief': return <DebriefScreen s={s} />;
  }
  return null;
}

function Consent({ next }: { next: () => void }) {
  const [text, setText] = useState<string | null>(null);
  const [agree, setAgree] = useState(false);
  useEffect(() => { fetch('study/consent.md', { cache: 'no-store' }).then((r) => (r.ok ? r.text() : Promise.reject(r.status))).then(setText, () => setText('')); }, []);
  const decide = (agreed: boolean) => {
    mutate((x) => { x.consent = { agreed, at: Date.now() }; sessionLog(x, agreed ? 'consent_agreed' : 'consent_declined'); });
    if (agreed) next();
  };
  return (
    <main className="s-page">
      <Head>{T.consent_heading}</Head>
      <div className="s-consent">{text == null ? <p role="status">…</p> : <Markdown src={text} />}</div>
      <label className="s-check"><input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} /> {T.consent_agree}</label>
      <div className="row s-actions">
        <button type="button" className="btn primary-outline" disabled={!agree || !text} onClick={() => decide(true)}>{T.next}</button>
        <button type="button" className="btn" onClick={() => decide(false)}>{T.consent_decline}</button>
      </div>
    </main>
  );
}

function Questions({ s, block, next }: { s: Session; block: number; next: () => void }) {
  const q = s.questionnaires[block - 1];
  const [tried, setTried] = useState(false);
  useEffect(() => { if (!getSession()!.questionnaires[block - 1].shown_at) mutate((x) => { x.questionnaires[block - 1].shown_at = Date.now(); }); }, [block]);
  const set = (id: string, v: number) => mutate((x) => {
    const qq = x.questionnaires[block - 1];
    qq.answers[id] = v;
    qq.events.push({ t: Date.now() - (qq.shown_at ?? Date.now()), at: Date.now(), type: 'q_answer', item: id, value: v });
  });
  const left = ITEMS.filter((it) => q.answers[it.id] == null).length;
  const submit = () => {
    setTried(true);
    if (left) return;
    mutate((x) => { x.questionnaires[block - 1].submitted_at = Date.now(); sessionLog(x, 'questionnaire_submitted', { block }); });
    next();
  };
  return (
    <main className="s-page s-qpage">
      <Head>{fmt(T.q_heading, { view: VIEW[q.condition] })}</Head>
      <p>{T.q_intro} {fmt(Q_STEM, { view: VIEW[q.condition] })}</p>
      <form onSubmit={(e) => { e.preventDefault(); submit(); }} noValidate>
        {ITEMS.map((it) => {
          const vals = it.scale === '7' ? [1, 2, 3, 4, 5, 6, 7] : Array.from({ length: 21 }, (_, i) => i * 5);
          return (
            <fieldset key={it.id} className={`s-q s-q-${it.scale}`}>
              <legend>{it.note && <span className="s-q-title">{it.note}</span>}{it.text}</legend>
              <div className="s-scale-row">
                {vals.map((v, i) => {
                  const end = i === 0 ? it.low : i === vals.length - 1 ? it.high : '';
                  return (
                    <label key={v} className="s-opt">
                      <input type="radio" name={`${block}-${it.id}`} value={v} checked={q.answers[it.id] === v} onChange={() => set(it.id, v)}
                        aria-label={it.scale === '7' ? `${v}${end ? ` ${end}` : ''}` : `${v} of 100${end ? ` ${end}` : ''}`} />
                      {it.scale === '7' && <span aria-hidden="true">{v}</span>}
                    </label>
                  );
                })}
              </div>
              <div className="s-scale small muted" aria-hidden="true"><span>{it.low}</span><span>{it.high}</span></div>
            </fieldset>
          );
        })}
        {tried && left > 0 && <p className="s-missing" role="alert">{fmt(T.q_missing, { n: left })}</p>}
        <div className="row s-actions"><button type="submit" className="btn primary-outline">{T.q_submit}</button></div>
      </form>
    </main>
  );
}

function DebriefScreen({ s }: { s: Session }) {
  const [d, setD] = useState<Debrief | null>(null);
  const [error, setError] = useState(false);
  const [saved, setSaved] = useState<{ file: string; posted: boolean; at: string } | null>(null);
  const once = useRef(false);
  useEffect(() => {
    if (once.current) return;
    once.current = true;
    if (!getSession()!.finished_at) mutate((x) => { x.finished_at = Date.now(); sessionLog(x, 'finished'); });
    getJSON<Debrief>('study/debrief.json').then(setD, () => setError(true));
    if (getSession()!.exports.length === 0) exportSession(getSession()!).then(setSaved);
  }, []);
  const act = (a: Action) => W.actions[a];
  return (
    <main className="s-page">
      <Head>{T.debrief_heading}</Head>
      <p>{T.debrief_intro}</p>
      {error ? <p role="alert">{T.debrief_failed}</p> : !d ? <p role="status">{T.debrief_loading}</p> : (
        <ol className="s-debrief">
          {s.runs.map((r) => {
            const k = d.slots[r.slot];
            return (
              <li key={r.n}>
                <h2>{fmt(T.steps.run, { n: r.n })} <span className="muted small">· {VIEW[r.condition]}</span></h2>
                <dl>
                  <dt>{T.debrief_cols.you}</dt><dd>{r.form.action ? act(r.form.action) : '—'}{r.form.reason && <span className="muted">: “{r.form.reason}”</span>}</dd>
                  <dt>{T.debrief_cols.answer}</dt><dd>{k ? k.correct.map((a, i) => (i ? act(a).toLowerCase() : act(a))).join(T.either) : '—'}</dd>
                  <dt>{T.debrief_cols.why}</dt><dd>{k?.problem ?? '—'}</dd>
                </dl>
              </li>
            );
          })}
        </ol>
      )}
      <div className="row s-actions">
        <button type="button" className="btn" onClick={() => exportSession(getSession()!).then(setSaved)}>{T.export}</button>
        <span className="muted small" role="status">{saved && `${fmt(T.exported, { file: saved.file, time: saved.at })}${saved.posted ? ` ${T.sent}` : ''}`}</span>
      </div>
    </main>
  );
}

// Facilitator screens. Plain on purpose; a participant never sees them.

function Start() {
  const [p, setP] = useState('');
  useEffect(() => { document.title = T.title; }, []);
  return (
    <Shell>
      <main className="s-page">
        <Head>Start a session</Head>
        <p>Open this page with a participant ID: <code>#/study?p=P01</code>. The ID picks the row in the counterbalance table; add <code>&amp;cell=3</code> to override it.</p>
        <form className="s-start" onSubmit={(e) => { e.preventDefault(); if (p.trim()) location.hash = `#/study?p=${encodeURIComponent(p.trim())}`; }}>
          <label htmlFor="s-p" className="s-label">Participant ID</label>
          <div className="row"><input id="s-p" type="text" value={p} onChange={(e) => setP(e.target.value)} autoComplete="off" /><button type="submit" className="btn">Start or resume</button></div>
        </form>
        <p><a href="#/study/admin">Stored sessions</a></p>
      </main>
    </Shell>
  );
}

function Admin() {
  const [rows, setRows] = useState<Session[]>(() => listSessions());
  const [confirm, setConfirm] = useState<{ p: string; typed: string } | null>(null);
  useEffect(() => { document.title = `Sessions · ${T.title}`; }, []);
  const done = (x: Session) => x.runs.filter((r: RunRec) => r.submitted_at).length;
  const last = (x: Session) => Math.max(x.created_at, ...x.events.map((e) => e.at), ...x.runs.flatMap((r) => r.events.map((e) => e.at)));
  const when = (t: number) => new Date(t).toLocaleString();
  return (
    <Shell>
      <main className="s-page s-admin">
        <Head>Stored sessions</Head>
        <p className="muted">Sessions live in this browser only. Export each one before clearing the browser.</p>
        {rows.length === 0 ? <p>No sessions in this browser.</p> : (
          <table className="s-table">
            <thead><tr><th scope="col">Participant</th><th scope="col">Cell</th><th scope="col">Where</th><th scope="col">Decisions</th><th scope="col">Last activity</th><th scope="col">Exported</th><th scope="col"><span className="sr-only">Actions</span></th></tr></thead>
            <tbody>
              {rows.map((x) => (
                <tr key={x.participant}>
                  <th scope="row"><a href={`#/study?p=${encodeURIComponent(x.participant)}`}>{x.participant}</a>{x.simulated && <span className="tag">simulated</span>}</th>
                  <td>{x.cell}</td>
                  <td>{x.consent && !x.consent.agreed ? 'declined' : x.steps[x.step]}</td>
                  <td>{done(x)} of 4</td>
                  <td>{when(last(x))}</td>
                  <td>{x.exports.length ? when(x.exports[x.exports.length - 1].at) : 'no'}</td>
                  <td className="row">
                    <button type="button" className="btn small" onClick={() => exportSession(x)}>Export {fileName(x)}</button>
                    <button type="button" className="btn small" onClick={() => setConfirm({ p: x.participant, typed: '' })}>Reset…</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {confirm && (
          <form className="s-reset" onSubmit={(e) => {
            e.preventDefault();
            if (confirm.typed !== confirm.p) return;
            localStorage.removeItem(keyFor(confirm.p));
            setConfirm(null);
            setRows(listSessions());
          }}>
            <label htmlFor="s-confirm" className="s-label">This deletes {confirm.p}’s session from this browser. Type {confirm.p} to confirm.</label>
            <div className="row">
              <input id="s-confirm" type="text" autoFocus autoComplete="off" value={confirm.typed} onChange={(e) => setConfirm({ ...confirm, typed: e.target.value })} />
              <button type="submit" className="btn" disabled={confirm.typed !== confirm.p}>Delete session</button>
              <button type="button" className="btn" onClick={() => setConfirm(null)}>{W.actions.cancel}</button>
            </div>
          </form>
        )}
      </main>
    </Shell>
  );
}
