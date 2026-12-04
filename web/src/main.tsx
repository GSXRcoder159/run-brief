import { StrictMode, useEffect, useState, type KeyboardEvent } from 'react';
import { createRoot } from 'react-dom/client';
import { Brief, TopBar } from './Brief';
import { Glyph, StateMark, TONE } from './icons';
import { briefLabels, fill, loadSaved, openJudgements, runState, stillRunning, verdict, type RunState } from './model';
import type { Brief as BriefT, RunIndex, WhyFile } from './types';
import { W, fmt } from './words';
import { Study } from './study/Study';
import './styles.css';

// A light or dark choice the user made on this machine; without one the page follows the system.
try { const t = localStorage.getItem('runbrief:theme'); if (t === 'light' || t === 'dark') document.documentElement.dataset.theme = t; } catch { /* system theme */ }

// Hash routes: '#/' run list, '#/run/<id>' brief. Data is fetched relative to the page.
function useHash() {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const on = () => setHash(location.hash);
    addEventListener('hashchange', on);
    return () => removeEventListener('hashchange', on);
  }, []);
  return hash;
}

async function getJSON<T>(url: string): Promise<T> {
  const r = await fetch(url, { cache: 'no-store' });
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
  return r.json() as Promise<T>;
}

function App() {
  const hash = useHash();
  const m = hash.match(/^#\/run\/(.+)$/);
  useEffect(() => { window.scrollTo(0, 0); }, [hash]); // braces: scrollTo returns a promise in new Chromium
  if (hash.startsWith('#/study')) return <Study hash={hash} />;
  return m ? <RunPage id={decodeURIComponent(m[1])} key={m[1]} /> : <RunList />;
}

/** Loading and load errors: the same quiet block on both pages. */
function Waiting({ error, retry, loading, failed }: { error: string; retry(): void; loading: string; failed: string }) {
  return (
    <main className="loading" aria-busy={!error}>
      {error ? (
        <>
          <p role="alert">{failed}</p>
          <button type="button" className="btn" onClick={retry}>{W.actions.try_again}</button>
          <p className="muted small">{error}</p>
        </>
      ) : <p role="status">{loading}</p>}
    </main>
  );
}

function RunPage({ id }: { id: string }) {
  const [brief, setBrief] = useState<BriefT | null>(null);
  const [why, setWhy] = useState<WhyFile>({});
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const base = `runs/${encodeURIComponent(id)}/`;

  useEffect(() => {
    let stop = false;
    let timer = 0;
    let running = false; // was the last good brief still being written?
    const load = async () => {
      try {
        const b = await getJSON<BriefT>(base + 'brief.json');
        if (stop) return;
        setBrief(b);
        setError('');
        running = stillRunning(b);
        if (running) timer = window.setTimeout(load, 1000);
        else getJSON<WhyFile>(base + 'why.json').then((w) => !stop && setWhy(w), () => {});
      } catch (e) {
        if (stop) return;
        // A read can land mid-write while the brief is being built; keep polling then.
        if (running) timer = window.setTimeout(load, 1000);
        else setError(String(e));
      }
    };
    load();
    return () => { stop = true; clearTimeout(timer); };
  }, [base, attempt]);

  useEffect(() => {
    if (!brief) return;
    const b = fill(brief);
    document.title = `${stillRunning(b) ? W.brief.loading : verdict(b, briefLabels(b), openJudgements(b, {}), 'list').head} · ${W.run_list.app_name}`;
  }, [brief]);

  if (brief) {
    // Every interaction is also a DOM event, so a harness or a test can listen without embedding.
    return <Brief brief={brief} why={why} mode={brief.mode} onEvent={(e) => dispatchEvent(new CustomEvent('runbrief:event', { detail: e }))} />;
  }
  return (
    <>
      <TopBar />
      <Waiting error={error} retry={() => { setError(''); setAttempt((n) => n + 1); }} loading={W.brief.loading} failed={W.brief.load_failed} />
    </>
  );
}

interface Row { id: string; fixture: boolean; ended: string; parent?: string; brief: BriefT; state: RunState; waiting: number; waits: string; title: string }
const STATES: RunState[] = ['not met', 'needs you', 'not shown', 'all met', 'checking'];
// A run being built sorts first: it is the one just made. Then the order of the key.
const ORDER: Record<RunState, number> = { checking: 0, 'not met': 1, 'needs you': 2, 'not shown': 3, 'all met': 4 };

/** The run's title: the first sentence or clause of the request. */
const titleOf = (t: string) => (t.split(/\n|(?<=[.!?])\s/)[0] || t).trim();

function rowOf(r: { id: string; fixture?: boolean; ended?: string; follow_up_of?: string }, b: BriefT): Row {
  const mine = loadSaved(r.id);
  const judgements = mine.judgements ?? {};
  const lr = briefLabels(b, { dismissed: mine.dismissed, wrong: Object.keys(mine.wrong ?? {}), judgements });
  return { id: r.id, fixture: !!r.fixture, ended: r.ended ?? '', parent: r.follow_up_of, brief: b, ...runState(b, lr, judgements, mine.answer), title: titleOf(b.request.text) };
}

function RunList() {
  const [rows, setRows] = useState<Row[] | null>(null);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const [only, setOnly] = useState<RunState | ''>('');
  const [q, setQ] = useState('');
  const L = W.page.run_list;

  useEffect(() => {
    document.title = `${W.run_list.title} · ${W.run_list.app_name}`;
    (async () => {
      try {
        const idx = await getJSON<RunIndex>('runs/index.json');
        const loaded = await Promise.all(idx.runs.map(async (r) => rowOf(r, fill(await getJSON<BriefT>(`runs/${encodeURIComponent(r.id)}/brief.json`)))));
        // Not met, then needs you (most waiting first), not shown, all met; newest first within each.
        setRows(loaded.sort((a, b) => ORDER[a.state] - ORDER[b.state] || b.waiting - a.waiting || b.ended.localeCompare(a.ended) || a.id.localeCompare(b.id)));
      } catch (e) {
        setError(String(e));
      }
    })();
  }, [attempt]);

  const needle = q.trim().toLowerCase();
  const shown = (rows ?? []).filter((r) => (!only || r.state === only) && (!needle || `${r.brief.request.text} ${r.id}`.toLowerCase().includes(needle)));
  // Visible rows with the same title share one title row, placed where its first run sorts.
  const groups = new Map<string, Row[]>();
  for (const r of shown) groups.set(r.title, [...(groups.get(r.title) ?? []), r]);
  // Up and down move between rows and group titles; Enter opens the focused run or folds the group.
  const onKey = (e: KeyboardEvent<HTMLUListElement>) => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    const links = [...e.currentTarget.querySelectorAll<HTMLElement>('a.run-title, button.group-title')];
    const i = links.indexOf(document.activeElement as HTMLElement);
    const next = links[Math.max(0, Math.min(links.length - 1, i + (e.key === 'ArrowDown' ? 1 : -1)))];
    if (next) { e.preventDefault(); next.focus(); }
  };

  return (
    <>
      <TopBar back={false} title={W.run_list.app_name} />
      {(error || !rows) ? (
        <Waiting error={error} retry={() => { setError(''); setAttempt((n) => n + 1); }} loading={W.run_list.loading} failed={W.run_list.load_failed} />
      ) : (
        <main className="runlist">
          <h1>{W.run_list.title}</h1>
          <HowRunsGetHere />
          {rows.length > 0 && (
            <div className="list-tools">
              <div className="key" role="group" aria-label={L.key_label}>
                <button type="button" aria-pressed={!only} onClick={() => setOnly('')}>{L.all} <span className="n">{rows.length}</span></button>
                {STATES.filter((s) => rows.some((r) => r.state === s)).map((s) => (
                  <button key={s} type="button" aria-pressed={only === s} title={L.state_tip[s]} onClick={() => setOnly(only === s ? '' : s)}>
                    <Glyph k={s} cls={TONE[s] ?? ''} />{L.state[s]} <span className="n">{rows.filter((r) => r.state === s).length}</span>
                  </button>
                ))}
                <span className="key-parts" aria-hidden="true">{L.parts_key} {(['met', 'not shown', 'not met'] as const).map((s) => <span key={s}><Glyph k={s} cls={`s ${TONE[s] ?? ''}`} />{W.statuses[s]}</span>)}</span>
              </div>
              <input type="search" className="find" placeholder={L.search} aria-label={L.search} value={q} onChange={(e) => setQ(e.target.value)} />
            </div>
          )}
          <ul className="runs" onKeyDown={onKey}>{[...groups].map(([t, rs]) => rs.length === 1 ? <RunRow key={rs[0].id} row={rs[0]} /> : <RunGroup key={`${t}:${rs.length}`} title={t} rows={rs} />)}</ul>
          {rows.length === 0 ? <p>{W.run_list.empty}</p> : shown.length === 0 && <p className="muted">{L.no_match}</p>}
        </main>
      )}
    </>
  );
}

const ago = (iso: string) => {
  const t = Date.parse(iso);
  if (!t) return '';
  const s = (t - Date.now()) / 1000, f = new Intl.RelativeTimeFormat('en', { numeric: 'auto', style: 'short' });
  for (const [u, n] of [['year', 31536000], ['month', 2592000], ['day', 86400], ['hour', 3600], ['minute', 60]] as const)
    if (Math.abs(s) >= n) return f.format(Math.round(s / n), u);
  return f.format(0, 'minute');
};

/** One run, one line: its state, its title, a mark per part, then when and which model.
 *  In a group the title row says the request once, so a sub-row's link is its model and run number. */
function RunRow({ row, sub = false }: { row: Row; sub?: boolean }) {
  const { brief: b } = row;
  const L = W.page.run_list;
  const mine = loadSaved(row.id);
  const r = briefLabels(b, { dismissed: mine.dismissed, wrong: Object.keys(mine.wrong ?? {}), judgements: mine.judgements ?? {} });
  const n = /__r(\d+)$|__r(\d+)__/.exec(row.id);
  const which = [b.agent?.model, n && fmt(W.run_list.run_n, { n: n[1] ?? n[2] }), row.id.endsWith('__seeded') && W.run_list.seeded].filter(Boolean).join(' · ');
  return (
    <li className={`run-row is-${row.state.replace(' ', '-')}${sub ? ' is-sub' : ''}`} title={b.request.text}>
      <StateMark state={row.state} waiting={row.waiting} waits={row.waits} word={!sub} />
      {/* the link covers the whole row (CSS), so the follow-up link can sit in the meta */}
      <a href={`#/run/${encodeURIComponent(row.id)}`} className="run-title">{sub ? which || row.id : row.title}</a>
      <span className="run-parts">
        {b.request.parts.map((p, i) => { const st = r.statuses[p.id]; return st ? <Glyph key={p.id} k={st} cls={TONE[st] ?? ''} label={fmt(L.part, { n: i + 1, status: W.statuses[st] })} /> : null; })}
      </span>
      <span className="run-meta">
        {row.parent && <a className="run-follow" href={`#/run/${encodeURIComponent(row.parent)}`}>{fmt(L.follow_up_of, { n: /-(\d+)$/.exec(row.parent)?.[1] ?? row.parent })}</a>}
        {[row.ended && ago(row.ended), !sub && which].filter(Boolean).join(' · ')}
        {row.fixture && <span className="pill">{W.run_list.fixture}</span>}
      </span>
    </li>
  );
}

/** Runs of one request: the title once, the runs as compact sub-rows. More than three fold to the title and a strip
 *  of their state marks, one click (or Enter) away. */
function RunGroup({ title, rows }: { title: string; rows: Row[] }) {
  const L = W.page.run_list;
  const [open, setOpen] = useState(rows.length <= 3);
  const id = `g-${rows[0].id}`;
  return (
    <li className="run-group" title={rows[0].brief.request.text}>
      <div className="group-head">
        {rows.length > 3 ? (
          <button type="button" className="group-title" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}>
            <Glyph k="chev" cls={`chev s${open ? ' is-open' : ''}`} /><span className="t">{title}</span>
          </button>
        ) : <span className="group-title t">{title}</span>}
        {!open && <span className="strip">{rows.map((r) => <StateMark key={r.id} state={r.state} waiting={r.waiting} waits={r.waits} word={false} />)}</span>}
        <span className="run-meta">{fmt(L.runs, { n: rows.length })}</span>
      </div>
      {open && <ul className="subruns" id={id}>{rows.map((r) => <RunRow key={r.id} row={r} sub />)}</ul>}
    </li>
  );
}

/** How runs get here, one quiet line; the install steps one click away. */
function HowRunsGetHere() {
  const L = W.page.run_list;
  return (
    <details className="how">
      <summary>{L.how} <span className="lnk accent">{L.install}</span></summary>
      <ol>{L.install_steps.map((s, i) => <li key={i}><p>{s.say}</p><pre data-code>{s.cmd}</pre></li>)}</ol>
    </details>
  );
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
