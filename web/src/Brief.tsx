// The brief page, verdict first: one sentence built from the part statuses, the sources in one line, the things
// that need the user as cards settled in place, the request as a checklist, everything else folded, and one
// floating bar to decide. Evidence opens in place; the diff and the steps open in one sheet.
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import type { UserActions } from './labels';
import { groupsOf, NeedsYou, type Now } from './Cards';
import { DECIDE_START, DecideBar, type DecideState, type StudyDecide } from './Decide';
import { Chev, Glyph, StateMark, TONE } from './icons';
import { ItemRow } from './Items';
import {
  BriefCtx, briefLabels, fill, runState, isOpinion, loadSaved, openJudgements, runName, save, STAND, useB, verdict,
  type Answer, type Ctx, type Judged, type Saved, type SheetTab, type WhyEntry,
} from './model';
import { Legend, Sheet, type SheetState } from './Sheet';
import type { Brief as BriefT, BriefEvent, Decision, Item, Mode, WhyAnswer, WhyFile } from './types';
import { StepsView } from './viewers';
import { W, fmt } from './words';

export interface BriefProps {
  brief: BriefT;
  mode: Mode;
  why?: WhyFile;
  onEvent?: (e: BriefEvent) => void;
  onDecision?: (d: Decision) => void;
  /** Study mode: what the participant did before a reload, from the harness's own session store. */
  restore?: Saved;
  /** Study mode: the study's own fields and submit inside the decide bar (Decide.tsx StudyDecide). */
  study?: StudyDecide;
}

const THEME = 'runbrief:theme';
/** Light or dark, kept in this browser. Without a stored choice the page follows the system. */
export function ThemeButton() {
  const sys = () => (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme ?? sys());
  const flip = () => {
    const next = (document.documentElement.dataset.theme ?? sys()) === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem(THEME, next); } catch { /* not kept: still switches */ }
    setTheme(next);
  };
  return <button type="button" className="iconbtn" aria-label={W.page.theme} title={W.page.theme} onClick={flip}><Glyph k={theme === 'dark' ? 'sun' : 'moon'} /></button>;
}

/** The slim bar on every page: the way back, what this is, then the page's own tools. */
export function TopBar({ title, meta, back = true, children }: { title?: string; meta?: string; back?: boolean; children?: ReactNode }) {
  return (
    <header className="top">
      <div className="top-in">
        {back && <a className="crumb" href="#/"><Glyph k="back" cls="s" />{W.actions.finished_runs}</a>}
        {back && title && <span className="c-faint" aria-hidden="true">/</span>}
        {title && <span className="run-title">{title}</span>}
        {meta && <span className="run-meta">{meta}</span>}
        <span className="spacer" />
        {children}
        <ThemeButton />
      </div>
    </header>
  );
}

/** Keyed by run so a harness showing several briefs in turn never carries anything across runs. */
export function Brief(props: BriefProps) {
  const brief = useMemo(() => fill(props.brief), [props.brief]);
  return <BriefInner key={props.brief.run_id} {...props} brief={brief} />;
}

const asActions = (dismissed: Record<string, string>, wrong: Record<string, string>, judgements: Record<string, Judged>): UserActions =>
  ({ dismissed, wrong: Object.keys(wrong), judgements });
const without = <T,>(o: Record<string, T>, ids: string[]) => Object.fromEntries(Object.entries(o).filter(([k]) => !ids.includes(k)));

function BriefInner({ brief, mode, why = {}, onEvent, onDecision, restore, study: studyBar }: BriefProps) {
  const emit = useCallback((e: BriefEvent) => onEvent?.({ ...e, t: Date.now() }), [onEvent]);
  const study = mode === 'study';
  const [saved] = useState<Saved>(() => (study ? restore ?? {} : loadSaved(brief.run_id)));
  const [ticked, setTicked] = useState<string[]>(saved.ticked ?? []);
  const [auto, setAuto] = useState<string[]>(saved.auto ?? []);
  const [dismissed, setDismissed] = useState<Record<string, string>>(saved.dismissed ?? {});
  const [wrong, setWrong] = useState<Record<string, string>>(saved.wrong ?? {});
  const [useful, setUseful] = useState<string[]>(saved.useful ?? []); // feedback only: never an input to labels
  const [judgements, setJudgements] = useState<Record<string, Judged>>(saved.judgements ?? {});
  const [answer, setAnswerState] = useState<Answer>(saved.answer ?? { choice: '', text: '' });
  const [ds, setDs] = useState<DecideState>(saved.result ? { ...DECIDE_START, action: saved.result.d.action, result: saved.result } : DECIDE_START);
  const [whyLog, setWhyLog] = useState<Record<string, WhyEntry[]>>({});
  const [open, setOpenMap] = useState<Record<string, boolean>>({});
  const [sheet, setSheet] = useState<SheetState | null>(null);
  const [legend, setLegend] = useState(false);
  const [now, setNow] = useState<Now | null>(null);
  const [flash, setFlash] = useState<Record<string, boolean>>({});

  useEffect(() => {
    if (study) return;
    const result = ds.result && !ds.result.error ? ds.result : undefined;
    save(brief.run_id, { ticked, auto, dismissed, wrong, useful, judgements, answer, result });
  }, [study, brief.run_id, ticked, auto, dismissed, wrong, useful, judgements, answer, ds.result]);

  const r = useMemo(() => briefLabels(brief, asActions(dismissed, wrong, judgements)), [brief, dismissed, wrong, judgements]);
  const base = useMemo(() => briefLabels(brief), [brief]);
  const byId = useMemo(() => Object.fromEntries(brief.items.map((it) => [it.id, it])), [brief.items]);
  const parts = brief.request.parts;
  const partNo = useMemo(() => Object.fromEntries(parts.map((p, i) => [p.id, i + 1])), [parts]);
  const groups = useMemo(() => groupsOf(brief, base), [brief, base]);
  const inCard = useMemo(() => new Set(groups.flat()), [groups]);

  // ---- actions: every one is also an event for the study log ----
  const setTicks = (ids: string[], on: boolean, isAuto = false) => {
    const change = ids.filter((id) => ticked.includes(id) !== on);
    if (!change.length) return;
    setTicked((t) => (on ? [...t, ...change] : t.filter((x) => !change.includes(x))));
    setAuto((a) => (on && isAuto ? [...a, ...change] : a.filter((x) => !change.includes(x))));
    for (const id of change) emit({ type: 'item_ticked', item_id: id, ticked: on, ...(isAuto ? { auto: true } : {}) });
  };
  // A dismissed or wrong item is not sent back and keeps no answer.
  const putAside = (id: string) => { setTicks([id], false); setJudgements((j) => without(j, [id])); };
  const act: Ctx['act'] = {
    tick: (ids, on) => setTicks(ids, on),
    dismiss: (id, reason) => { putAside(id); setDismissed((d) => ({ ...d, [id]: reason })); emit({ type: 'dismissed', item_id: id, reason }); },
    wrong: (id, reason) => { putAside(id); setUseful((u) => u.filter((x) => x !== id)); setWrong((w) => ({ ...w, [id]: reason })); emit({ type: 'marked_wrong', item_id: id, reason }); },
    useful: (id, on) => { setUseful((u) => (on ? [...u, id] : u.filter((x) => x !== id))); emit({ type: 'marked_useful', item_id: id, useful: on }); },
    judge: (ids, a) => {
      const next = { ...judgements, ...Object.fromEntries(ids.map((id) => [id, a])) };
      const after = briefLabels(brief, asActions(dismissed, wrong, next)).statuses;
      const moved = Object.fromEntries(parts.filter((p) => after[p.id] !== r.statuses[p.id]).map((p) => [p.id, after[p.id]]));
      setJudgements(next);
      for (const id of ids) emit({ type: 'judgement_confirmed', item_id: id, answer: a });
      // "It did not" / "It matters": the item goes into the send-back message; the other answer takes that tick away.
      if (STAND.includes(a)) setTicks(ids, true, true);
      else setTicks(ids.filter((id) => auto.includes(id)), false);
      setNow({ ids, parts: moved });
      setFlash(Object.fromEntries(Object.keys(moved).map((p) => [p, true])));
    },
    undo: (ids) => {
      setDismissed((d) => without(d, ids));
      setWrong((w) => without(w, ids));
      setJudgements((j) => without(j, ids));
      setTicks(ids.filter((id) => auto.includes(id)), false);
      setNow(null);
      for (const id of ids) emit({ type: 'undo', item_id: id });
    },
  };
  useEffect(() => { if (!Object.keys(flash).length) return; const t = setTimeout(() => setFlash({}), 1700); return () => clearTimeout(t); }, [flash]);

  const setAnswer = (a: Answer, e?: BriefEvent) => { setAnswerState(a); if (e) emit(e); };
  const toggle: Ctx['toggle'] = (key, panel) => {
    const on = !open[key];
    setOpenMap((o) => ({ ...o, [key]: on }));
    if (!panel) return;
    emit({ type: on ? 'panel_opened' : 'panel_closed', ...panel });
    if (on && panel.panel === 'evidence') emit({ type: 'item_opened', item_id: panel.item_id });
  };
  const sheetEvents = (tab: SheetTab, focus?: string, itemId?: string) => {
    emit({ type: 'panel_opened', panel: tab === 'changes' ? 'diff' : 'transcript', item_id: itemId, focus });
    emit(tab === 'changes' ? { type: 'diff_opened', focus } : { type: 'transcript_opened', focus });
    if (tab === 'steps' && focus === 'final') emit({ type: 'final_message_opened' });
  };
  const openSheet: Ctx['openSheet'] = (tab, focus, itemId) => { setSheet({ tab, focus, itemId }); sheetEvents(tab, focus, itemId); };
  const closeSheet = useCallback(() => setSheet((s) => { if (s) emit({ type: 'panel_closed', panel: s.tab === 'changes' ? 'diff' : 'transcript' }); return null; }), [emit]);

  const ask: Ctx['ask'] = async (itemId, q, preset) => {
    emit({ type: 'ask_why', item_id: itemId, question: q, preset: preset ?? null });
    const push = (e: WhyEntry, replaceLast = false) =>
      setWhyLog((l) => { const cur = l[itemId] ?? []; return { ...l, [itemId]: replaceLast ? [...cur.slice(0, -1), e] : [...cur, e] }; });
    if (mode !== 'live') {
      const a = preset ? why[itemId]?.[preset] : undefined;
      return push(a ? { q, state: 'done', a } : { q, state: preset ? 'none' : 'unavailable' });
    }
    push({ q, state: 'pending' });
    try {
      const res = await fetch(`api/runs/${encodeURIComponent(brief.run_id)}/why`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ item_id: itemId, question: q }),
      });
      if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
      push({ q, state: 'done', a: (await res.json()) as WhyAnswer }, true);
    } catch (e) {
      push({ q, state: 'failed', error: String(e) }, true);
    }
  };

  // 'viewed': each card, item row and fold, once, when at least half of it has been on screen for 500 ms.
  const seen = useRef(new Set<string>());
  const io = useRef<IntersectionObserver | null>(null);
  const watched = useRef(new WeakSet<Element>());
  useEffect(() => {
    if (typeof IntersectionObserver === 'undefined') return;
    const timers = new Map<Element, number>();
    const fire = (key: string) => {
      if (seen.current.has(key)) return;
      seen.current.add(key);
      const [what, id] = key.split(':');
      emit(what === 'not_checked' ? { type: 'viewed', what } : what === 'item' ? { type: 'viewed', what, item_id: id } : { type: 'viewed', what, fold: id });
    };
    io.current = new IntersectionObserver((entries) => {
      for (const e of entries) {
        if (e.intersectionRatio >= 0.5 && !timers.has(e.target)) {
          timers.set(e.target, window.setTimeout(() => (e.target as HTMLElement).dataset.view!.split(',').forEach(fire), 500));
        } else if (e.intersectionRatio < 0.5 && timers.has(e.target)) {
          clearTimeout(timers.get(e.target));
          timers.delete(e.target);
        }
      }
    }, { threshold: [0, 0.5, 1] });
    return () => { io.current?.disconnect(); io.current = null; watched.current = new WeakSet(); timers.forEach((t) => clearTimeout(t)); };
  }, [emit]);
  // Watch new cards, rows and folds after every render (the observer exists from the first effect on).
  useEffect(() => {
    if (!io.current) return;
    document.querySelectorAll<HTMLElement>('main.brief [data-view]').forEach((el) => {
      if (watched.current.has(el) || el.dataset.view!.split(',').every((k) => seen.current.has(k))) return;
      watched.current.add(el);
      io.current!.observe(el);
    });
  });

  // "?" opens the legend anywhere outside a text field.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === '?' && !/INPUT|TEXTAREA/.test((e.target as HTMLElement).tagName)) setLegend(true); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, []);

  // The floating bar never covers the end of the page or a focused row.
  const bar = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const el = bar.current?.querySelector('.bar-box');
    if (!el || study) return;
    const ro = new ResizeObserver(() => document.documentElement.style.setProperty('--bar-h', `${(el as HTMLElement).offsetHeight + 28}px`));
    ro.observe(el);
    return () => { ro.disconnect(); document.documentElement.style.removeProperty('--bar-h'); };
  });

  const running = Object.entries(brief.progress).filter(([, v]) => v === 'running' || v === 'pending').map(([k]) => (W.brief.progress_names as Record<string, string>)[k] ?? k);
  const early = parts.length === 0 && brief.items.length === 0;
  const questions = openJudgements(brief, judgements) + (brief.agent.question && answer.choice !== 'keep' && !(answer.choice === 'change' && answer.text.trim()) ? 1 : 0);
  const v = verdict(brief, r, openJudgements(brief, judgements), 'brief');
  // Files holding a finding that waits for the user, for the diff's order.
  const needsFiles = useMemo(() => {
    const fid = (e: string) => (/^F\d+/.exec(e)?.[0]) ?? Object.keys(brief.evidence).find((k) => /^F\d+$/.test(k) && brief.evidence[k].path === brief.evidence[e]?.path && /^[CZ]/.test(e));
    return [...new Set(groups.flat().filter((id) => !r.resolved.includes(id)).flatMap((id) => byId[id].evidence_ids.map(fid)).filter(Boolean) as string[])];
  }, [groups, r.resolved, byId, brief.evidence]);
  const cited = sheet?.itemId ? [...byId[sheet.itemId].evidence_ids.filter((e) => e[0] === 'X'), ...(whyLog[sheet.itemId] ?? []).flatMap((e) => e.a?.cites ?? [])] : [];

  const ctx: Ctx = {
    brief, mode, why, r, base, byId, partNo, ticked, dismissed, wrong, useful, judgements, act,
    isOpen: (k) => !!open[k], toggle, openSheet, whyLog, ask, emit,
  };
  const { name, meta } = runName(brief);
  const whole = !!open.request;

  return (
    <BriefCtx.Provider value={ctx}>
      {study ? (
        <div className="study-tools"><LegendButton onClick={() => setLegend(!legend)} open={legend} /></div>
      ) : (
        <TopBar title={name} meta={meta}><LegendButton onClick={() => setLegend(!legend)} open={legend} /></TopBar>
      )}
      <div className="brief-wrap">
        <main className={`brief${study ? ' in-study' : ''}`} id="brief">
          <Legend open={legend} onClose={() => setLegend(false)} />
          <section className="verdict" aria-label={W.page.where}>
            <p className="state-line"><StateMark {...runState(brief, r, judgements, answer)} /></p>
            <h1>{running.length ? <span role="status">{fmt(W.brief.still_checking, { what: running.join(', ') })}</span> : v.head}</h1>
            {!running.length && v.sub && <p className="sub">{v.sub}</p>}
            <Sources open={() => { setOpenMap((o) => ({ ...o, 'fold:not_checked': true })); emit({ type: 'panel_opened', panel: 'not_checked' }); requestAnimationFrame(() => { const t = document.getElementById('fold-not_checked'); t?.scrollIntoView({ block: 'center' }); t?.focus({ preventScroll: true }); }); }} />
          </section>

          {early ? (
            <>
              <section className="sec" aria-labelledby="h-asked">
                <h2 className="sec-h" id="h-asked">{W.brief.you_asked}</h2>
                <p className="request">“{brief.request.text}”</p>
                <p className="small muted">{W.brief.parts_pending}</p>
              </section>
              {Object.keys(brief.evidence).some((k) => /^X\d+$/.test(k)) && (
                <section className="sec" aria-labelledby="h-steps">
                  <h2 className="sec-h" id="h-steps">{W.brief.steps_heading}</h2>
                  <StepsView evidence={brief.evidence} />
                </section>
              )}
            </>
          ) : (
            <>
              <NeedsYou groups={groups} answer={answer} setAnswer={setAnswer} now={now} />
              <section className="sec" aria-labelledby="h-asked">
                <div className="sec-hrow">
                  <h2 className="sec-h" id="h-asked">{W.brief.you_asked}</h2>
                  {parts.length > 0 && <button type="button" className="lnk small" aria-expanded={whole} aria-controls="whole-request" onClick={() => toggle('request', { panel: 'request' })}><Chev />{whole ? W.page.request.hide : W.page.request.show}</button>}
                </div>
                {whole && <WholeRequest />}
                {parts.length ? <Checklist flash={flash} /> : <p className="request">“{brief.request.text}”</p>}
              </section>
              <section className="sec" aria-labelledby="h-else">
                <h2 className="sec-h" id="h-else">{W.page.everything_else}</h2>
                <Folds rest={brief.items.filter((it) => !inCard.has(it.id))} groups={groups} />
              </section>
            </>
          )}
        </main>
        {!early && brief.decide && (
          <div ref={bar}><DecideBar ds={ds} setDs={setDs} answer={answer} questions={questions} onDecision={onDecision} inline={study} study={studyBar} /></div>
        )}
      </div>
      <Sheet brief={brief} state={sheet} setTab={(t) => { setSheet((s) => (s ? { ...s, tab: t, focus: undefined } : s)); sheetEvents(t, undefined, sheet?.itemId); }}
        onClose={closeSheet} needsYou={needsFiles} cited={cited} />
    </BriefCtx.Provider>
  );
}

function LegendButton({ onClick, open }: { onClick(): void; open: boolean }) {
  return <button type="button" className="iconbtn" aria-label={W.legend.title} title={`${W.legend.title} (?)`} aria-expanded={open} onClick={onClick}><Glyph k="help" /></button>;
}

/** The user's message verbatim and whole, each part highlighted where it was quoted from (when the spans hold). */
function WholeRequest() {
  const { brief, partNo } = useB();
  const { text, parts } = brief.request;
  const spans = [...parts].sort((a, b) => a.start - b.start);
  const ok = spans.every((p, i) => text.slice(p.start, p.end) === p.text && (i === 0 || spans[i - 1].end <= p.start));
  const out: ReactNode[] = [];
  let at = 0;
  if (ok) for (const p of spans) { out.push(text.slice(at, p.start), <mark key={p.id} title={`${partNo[p.id]}`}><span className="pn">{partNo[p.id]}</span>{p.text}</mark>); at = p.end; }
  out.push(text.slice(at));
  return (
    <div className="whole" id="whole-request">
      <p className="request">{out}</p>
      {ok && <p className="note">{W.page.request.marks}</p>}
    </div>
  );
}

/** One line of sources: the diff, the steps, the agent's own words, and what was not checked. */
function Sources({ open }: { open(): void }) {
  const { brief, openSheet } = useB();
  const P = W.page.sources;
  const files = Object.keys(brief.evidence).filter((k) => /^F\d+$/.test(k)).map((k) => brief.evidence[k]);
  const add = files.reduce((s, f) => s + (f.added ?? 0), 0), del = files.reduce((s, f) => s + (f.removed ?? 0), 0);
  const steps = Object.keys(brief.evidence).filter((k) => /^X\d+$/.test(k)).length;
  const nc = brief.checked_line.not_checked.length;
  return (
    <nav className="sources" aria-label={P.label}>
      <button type="button" onClick={() => openSheet('steps', 'request')}><Glyph k="you" />{P.request}</button>
      {files.length > 0 && <button type="button" onClick={() => openSheet('changes')}><Glyph k="diff" />{files.length === 1 ? P.files_one : fmt(P.files, { n: files.length })} <span className="plus">+{add}</span><span className="minus">−{del}</span></button>}
      {steps > 0 && <button type="button" onClick={() => openSheet('steps')}><Glyph k="steps" />{steps === 1 ? P.steps_one : fmt(P.steps, { n: steps })}</button>}
      {brief.agent.final_message && <button type="button" onClick={() => openSheet('steps', 'final')}><Glyph k="msg" />{P.final}</button>}
      {nc > 0 && <button type="button" onClick={open}><Glyph k="gap" cls="c-amber" />{nc === 1 ? W.brief.not_checked_count_one : fmt(W.brief.not_checked_count, { n: nc })}</button>}
    </nav>
  );
}

/** "You asked": each part with its status word and icon; opening it shows the rule sentence and its items. */
function Checklist({ flash }: { flash: Record<string, boolean> }) {
  const c = useB();
  const { brief, r, partNo } = c;
  return (
    <ol className="check">
      {brief.request.parts.map((p) => {
        const st = r.statuses[p.id], key = `part:${p.id}`, open = c.isOpen(key), ck = `pchk:${p.id}`;
        const under = brief.items.filter((it) => it.requirement_ids.includes(p.id));
        const problems = under.filter((it) => r.labels[it.id] !== 'checked' || r.resolved.includes(it.id));
        const ok = under.filter((it) => r.labels[it.id] === 'checked' && !r.resolved.includes(it.id));
        const sib = under.map((it) => it.id);
        return (
          <li key={p.id} id={`part-${p.id}`} className={flash[p.id] ? 'flash' : undefined}>
            <button type="button" className="prow" aria-expanded={open} onClick={() => c.toggle(key, { panel: 'part', part_id: p.id })}>
              <span className={`pst ${TONE[st] ?? ''}`} title={W.legend.short[st]}><Glyph k={st} /><span className="st-word">{W.statuses[st]}</span></span>
              <span className="ptx"><span className="pn">{partNo[p.id]}</span>“{p.text}”</span>
              <Chev />
            </button>
            {open && (
              <div className="pbody">
                <p className="rule">{(W.status_rules as Record<string, string>)[r.status_rules[p.id]]}</p>
                {problems.length > 4 ? LABEL_ORDER.map((l) => {
                  // More than four: grouped by label, problem labels first, each with a small count header.
                  const its = problems.filter((it) => r.labels[it.id] === l);
                  return its.length ? (
                    <div key={l} className="lgroup">
                      <p className={`lg-h ${TONE[l] ?? ''}`}><Glyph k={l} cls="s" />{fmt(W.page.item.group, { n: its.length, label: W.labels[l] })}</p>
                      <ul className="rows">{its.map((it) => <ItemRow key={it.id} it={it} where={`p${p.id}`} siblings={sib} />)}</ul>
                    </div>
                  ) : null;
                }) : problems.length > 0 && <ul className="rows">{problems.map((it) => <ItemRow key={it.id} it={it} where={`p${p.id}`} siblings={sib} />)}</ul>}
                {ok.length > 0 && (
                  <>
                    <button type="button" className="lnk small more" aria-expanded={c.isOpen(ck)} onClick={() => c.toggle(ck)}><Chev />{ok.length === 1 ? W.page.row.checked_here_one : fmt(W.page.row.checked_here, { n: ok.length })}</button>
                    {c.isOpen(ck) && <ul className="rows">{ok.map((it) => <ItemRow key={it.id} it={it} where={`p${p.id}`} siblings={sib} />)}</ul>}
                  </>
                )}
                {!under.length && <p className="small muted">{W.brief.part_no_items}</p>}
              </div>
            )}
          </li>
        );
      })}
    </ol>
  );
}

const LABEL_ORDER = ['contradicted', 'exists but not tested', "couldn't check", 'checked'] as const;
const labelFold = (l: string) => `label-${l.replace(/\W+/g, '-')}`;

function Fold({ k, icon, title, def, panel, children, view, items }: { k: string; icon: ReactNode; title: ReactNode; def: string; panel: string; children: ReactNode; view?: string; items?: string[] }) {
  const c = useB();
  const open = c.isOpen(`fold:${k}`);
  return (
    <div className="fold" data-view={view ?? `fold:${k}`} data-fold-items={items?.join(' ')}>
      <button type="button" className="fold-h" id={`fold-${k}`} aria-expanded={open} onClick={() => c.toggle(`fold:${k}`, { panel })}>
        {icon}<b>{title}</b><span className="def">{def}</span><Chev />
      </button>
      {open && <div className="fold-b">{children}</div>}
    </div>
  );
}

/** Everything that needs nothing from the user right now, one line each with a count. */
function Folds({ rest, groups }: { rest: Item[]; groups: string[][] }) {
  const c = useB();
  const { brief, r, byId } = c;
  const { checked, not_checked } = brief.checked_line;
  const so = brief.second_opinion;
  const goto = (id: string) => {
    const gi = groups.findIndex((g) => g.includes(id));
    if (gi >= 0) { const t = document.getElementById(`card-${gi}`); t?.scrollIntoView({ block: 'center' }); t?.querySelector<HTMLElement>('button')?.focus({ preventScroll: true }); return; }
    const l = r.labels[id];
    if (!c.isOpen(`fold:${labelFold(l)}`)) c.toggle(`fold:${labelFold(l)}`, { panel: `label:${l}` });
    if (!c.isOpen(`else:${id}`)) c.toggle(`else:${id}`, { panel: 'evidence', item_id: id });
    requestAnimationFrame(() => { const t = document.getElementById(`row-else-${id}`); t?.scrollIntoView({ block: 'center' }); t?.querySelector<HTMLElement>('button')?.focus({ preventScroll: true }); });
  };
  const soLine = !so ? '' : so.state === 'running' || so.state === 'pending' ? W.panel.second_running
    : so.state !== 'done' ? fmt(so.state === 'failed' ? W.panel.second_failed : W.panel.second_skipped, { note: so.note ?? '' })
    : so.item_ids.length === 0 ? W.panel.disagreements_none : so.item_ids.length === 1 ? W.panel.disagreements_one : fmt(W.panel.disagreements, { n: so.item_ids.length });
  return (
    <>
      {(['contradicted', 'exists but not tested', "couldn't check", 'checked'] as const).map((l) => {
        const its = rest.filter((it) => r.labels[it.id] === l);
        if (!its.length) return null;
        return (
          <Fold key={l} k={labelFold(l)} items={its.map((x) => x.id)} panel={`label:${l}`} icon={<Glyph k={l} cls={TONE[l]} />} title={`${its.length} ${W.labels[l]}`} def={W.legend.short[l]}>
            <ul className="rows">{[...its.filter((x) => !isOpinion(x)), ...its.filter(isOpinion)].map((it) => <ItemRow key={it.id} it={it} where="else" />)}</ul>
          </Fold>
        );
      })}
      <Fold k="ran" panel="checked" icon={<Glyph k="checker" cls="c-muted" />} title={<>{W.page.fold.ran} <span className="count">{checked.length}</span></>} def={checked[0] ?? W.brief.checked_nothing}>
        <ul className="bullets">{checked.map((x, i) => { const [what, ...res] = x.split(': '); return <li key={i}><Glyph k="dot" cls="s c-faint" /><span>{what}{res.length > 0 && <span className="out">⎿ {res.join(': ')}</span>}</span></li>; })}</ul>
      </Fold>
      <Fold k="not_checked" view="not_checked" panel="not_checked" icon={<Glyph k="gap" cls="c-amber" />} title={<>{W.page.fold.not_checked} <span className="count">{not_checked.length}</span></>} def={not_checked.join('; ') || W.decide.none}>
        <ul className="plain">{not_checked.map((x, i) => <li key={i}>{x}</li>)}</ul>
      </Fold>
      {so && (
        <Fold k="second" panel="second" icon={<Glyph k="second opinion" cls="c-muted" />} title={<>{W.speakers['second opinion']} <span className="count">· {so.model}</span></>}
          def={`${soLine} · ${so.same_family_as_agent ? `${W.family.same}${so.note ? ` (${W.family.fallback})` : ''}` : W.family.different}`}>
          <p className="small"><span className="k">{W.panel.examined}</span> {so.examined.join(', ')}.</p>
          <p className="small"><span className="k">{W.panel.not_examined}</span> {so.not_examined.join(', ')}.</p>
          {so.note && <p className="small muted">{so.note}</p>}
          <p className="small muted">{W.panel.no_final_message} {W.panel.no_score}</p>
          {so.item_ids.length > 0 && <ul className="plain">{so.item_ids.filter((id) => byId[id]).map((id) => <li key={id}><button type="button" className="lnk accent" onClick={() => goto(id)}>{byId[id].headline}</button></li>)}</ul>}
        </Fold>
      )}
    </>
  );
}

