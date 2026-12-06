// The floating decide bar: Revert / Accept / Send back, always in reach. Each opens above the bar with what it does
// in this run's terms. No option is chosen for the user, and none is highlighted by the model: the highlighted
// button follows only what the user did (items chosen, or "It matters" / "It did not" answered).
import { useEffect, useState, type ReactNode } from 'react';
import type { LabelResult } from './labels';
import { Glyph } from './icons';
import { STAND, useB, type Answer, type DecideResult } from './model';
import type { Brief, Decision } from './types';
import { wbr } from './viewers';
import { W, fmt } from './words';

type Action = Decision['action'];
/** Decide state lives in Brief, so closing the bar or reading evidence never loses a half-made decision. */
export interface DecideState { action: Action | ''; reason: string; message: string; edited: boolean; pending: boolean; result: DecideResult | null }
export const DECIDE_START: DecideState = { action: '', reason: '', message: '', edited: false, pending: false, result: null };
const REASON_MIN = 12;
const E = W.page.effect;

/** What an action does to the agent's session and the files (runbrief/server.py decision()), one line each.
 *  A recorded run says what the action would do on a live run, then that nothing reaches an agent here. The study
 *  says only the recorded note: the baseline condition's form has no such line, so the extra one would differ. */
export function effectOf(a: Action | 'why', mode: string, files: number): string[] {
  const live = a === 'why' ? E.why_live : a === 'accept' ? E.accept : a === 'send_back' ? E.send_back
    : files === 1 ? E.revert_one : files ? fmt(E.revert, { n: files }) : E.revert_any;
  if (mode === 'live') return [live];
  const note = a === 'why' ? E.why_recorded : E.recorded;
  return mode === 'study' ? [note] : [E.live_prefix + live[0].toLowerCase() + live.slice(1), note];
}

/** Open problems in this run's recomputed terms: parts not met / not shown, and contradicted items. */
function openProblems(b: Brief, r: LabelResult) {
  const nm = r.counts.statuses['not met'], ns = r.counts.statuses['not shown'], nc = r.counts.labels.contradicted;
  const contradicted = r.needs_you.filter((id) => r.labels[id] === 'contradicted').map((id) => b.items.find((it) => it.id === id)!).filter(Boolean);
  return { nm, ns, nc, open: nm + ns, contradicted };
}

function acceptWords(b: Brief, r: LabelResult, answered: boolean): string {
  const { nm, ns, nc, contradicted } = openProblems(b, r);
  const parts = [nm ? fmt(nm === 1 ? W.decide.accept_not_met_one : W.decide.accept_not_met, { n: nm }) : '', ns ? fmt(ns === 1 ? W.decide.accept_not_shown_one : W.decide.accept_not_shown, { n: ns }) : ''].filter(Boolean);
  const files = fmt(W.decide.accept_files, { files: b.decide.revert.files.length });
  const worst = contradicted[0] ? contradicted[0].consequence?.text ?? `${contradicted[0].headline}.` : '';
  const head = parts.length ? `${files}${fmt(W.decide.accept_open, { summary: parts.join(W.decide.accept_and) })}`
    : `${files}${b.checked_line.not_checked.length === 1 ? W.decide.accept_none_one : fmt(W.decide.accept_none, { k: b.checked_line.not_checked.length })}`;
  return head + (nc ? fmt(nc === 1 ? W.decide.accept_contradicted_one : W.decide.accept_contradicted, { n: nc, worst }) : '') + (answered ? W.decide.answer_not_sent : '');
}

/** The study's own decision (web/src/study/Run.tsx): two actions, its fields (why, how sure) in the panel, one submit. */
export interface StudyDecide { fields: ReactNode; ready: boolean; submit: string; missing: string; onSubmit(d: Decision): void }

export function DecideBar({ ds, setDs, answer, questions, onDecision, inline, study }: {
  ds: DecideState; setDs(f: (d: DecideState) => DecideState): void; answer: Answer; questions: number; onDecision?: (d: Decision) => void; inline: boolean; study?: StudyDecide;
}) {
  const [tried, setTried] = useState(false);
  const { brief, mode, r, ticked, wrong, dismissed, judgements, byId, act, emit } = useB();
  const set = (patch: Partial<DecideState>) => setDs((d) => ({ ...d, ...patch }));
  const { action, reason, edited, pending, result } = ds;
  const question = brief.agent?.question;
  const answerText = answer.choice === 'keep' ? W.brief.answer_kept : answer.choice === 'change' ? answer.text.trim() : '';
  const { open, contradicted } = openProblems(brief, r);
  const done = !!result && !result.error;
  const allMet = brief.request.parts.length > 0 && r.counts.statuses.met === brief.request.parts.length;

  // Highlight only what the user's own state points to.
  const standing = Object.values(judgements).some((a) => STAND.includes(a));
  const primary: Action | '' = study && action ? action : ticked.length || standing ? 'send_back' : allMet ? 'accept' : '';

  const composed = () => {
    const lines: string[] = [];
    const its = brief.items.filter((it) => ticked.includes(it.id));
    if (its.length) { lines.push(W.decide.message_intro); its.forEach((it, i) => lines.push(`${i + 1}. ${it.headline}${it.consequence ? ` ${it.consequence.text}` : ''}`)); }
    if (question && answerText) lines.push('', fmt(W.decide.message_answer, { question: question.text, answer: answerText }));
    return lines.join('\n').trim();
  };
  const message = edited ? ds.message : composed();
  const reasonShort = action === 'accept' && open > 0 && reason.trim().length < REASON_MIN;
  const ready = action !== '' && !pending && !done && !reasonShort && (action !== 'send_back' || message.trim() !== '');

  const choose = (a: Action) => {
    if (action === a && !result) return set({ action: '' });
    set({ action: a, result: null });
    emit({ type: 'panel_opened', panel: 'decide', action: a });
    emit({ type: 'decide_opened', action: a });
  };
  const close = () => set({ action: '' });
  useEffect(() => {
    if (!action) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape' && !e.defaultPrevented && !document.querySelector('dialog[open]')) { close(); document.getElementById(`bar-${action}`)?.focus(); } };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  });

  const submit = async () => {
    if (study && action) {
      setTried(true);
      if (!study.ready) return;
      const d: Decision = { action, item_ids: action === 'send_back' ? ticked : [], message: action === 'send_back' ? message : '', reason: '', answer: answerText, set_aside: { ...Object.fromEntries(Object.entries(wrong).map(([k, v]) => [k, v || W.brief.marked_wrong])), ...dismissed } };
      emit({ type: 'decision', action });
      return study.onSubmit(d);
    }
    if (!action || !ready) return;
    const d: Decision = {
      action, item_ids: action === 'send_back' ? ticked : [], message: action === 'send_back' ? message : '', reason: reason.trim(), answer: answerText,
      set_aside: { ...Object.fromEntries(Object.entries(wrong).map(([k, v]) => [k, v || W.brief.marked_wrong])), ...dismissed },
    };
    emit({ type: 'decision', action });
    const post = () => fetch(`api/runs/${encodeURIComponent(brief.run_id)}/decision`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(d) });
    if (mode !== 'live') {
      onDecision?.(d);
      post().catch(() => {}); // recorded when a server answers (runbrief serve); a static copy has none, and nothing is said
      return set({ result: { d, note: mode === 'study' ? W.decide.study_note : W.decide.replay_note } });
    }
    set({ pending: true });
    try {
      const res = await post();
      if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
      onDecision?.(d);
      // Say what actually happened, in the same terms as before it was done (the server's own record).
      const done = ((await res.json().catch(() => ({}))) as { done?: { undo?: string; files?: unknown[] } }).done;
      const n = done?.files?.length ?? brief.decide.revert.files.length;
      const note = action === 'send_back' ? E.sent : action === 'revert' ? (n === 1 ? E.reverted_one : fmt(E.reverted, { n })) : E.accepted;
      set({ pending: false, result: { d, note, undo: done?.undo, files: n } });
    } catch (e) {
      set({ pending: false, result: { d, note: fmt(W.decide.live_failed, { error: String(e) }), error: true } });
    }
  };

  const ans = question && answerText ? W.decide.send_back_answer : '';
  let panel: ReactNode = null;
  const resultView = (res: DecideResult) => {
    const x = res.d;
    return (
      <div className={`result${res.error ? ' is-error' : ''}`} aria-live="polite">
        <p><b>{res.note}</b>{res.undo && <> <code className="undo" data-code>{res.undo}</code></>}</p>
        {mode === 'live' && !res.error && x.action === 'send_back' && <FollowUp runId={brief.run_id} />}
        {(mode !== 'live' || res.error) && (
          <dl className="sent">
            <dt>{W.decide.sent_action}</dt><dd>{W.actions[x.action]}</dd>
            {x.action === 'send_back' && <><dt>{W.decide.sent_items}</dt><dd>{x.item_ids.length ? x.item_ids.map((id) => byId[id]?.headline ?? id).join('\n') : W.decide.none}</dd><dt>{W.decide.sent_message}</dt><dd>{x.message}</dd></>}
            <dt>{W.decide.sent_reason}</dt><dd>{x.reason || W.decide.none}</dd>
            {question && <><dt>{W.decide.sent_answer}</dt><dd>{x.answer || W.decide.none}</dd></>}
            {Object.keys(x.set_aside ?? {}).length > 0 && <><dt>{W.decide.sent_set_aside}</dt><dd>{Object.entries(x.set_aside ?? {}).map(([id, w]) => `${byId[id]?.headline ?? id}: ${w}`).join('\n')}</dd></>}
          </dl>
        )}
        {!res.error && mode !== 'live' && <div className="row"><button type="button" className="btn" onClick={() => set({ result: null, action: x.action })}>{W.actions.change_decision}</button></div>}
      </div>
    );
  };
  if (study && action) {
    panel = (
      <form className="decide" aria-label={W.actions[action]} onSubmit={(e) => { e.preventDefault(); submit(); }} noValidate>
        {action === 'accept' && <p>{acceptWords(brief, r, false)}</p>}
        {study.fields}
        {tried && !study.ready && <p className="s-missing" role="alert">{study.missing}</p>}
        <div className="row"><button type="submit" className="btn primary">{study.submit}</button></div>
      </form>
    );
  } else if (done) panel = <div className="decide">{resultView(result!)}</div>;
  else if (action) {
    panel = (
      <form className="decide" aria-label={W.actions[action]} onSubmit={(e) => { e.preventDefault(); submit(); }}>
        {action === 'accept' && (
          <>
            <p>{acceptWords(brief, r, !!(question && answerText))}</p>
            {open > 0 && (
              <>
                {contradicted.length > 0 && <><p className="small k">{W.decide.accept_covers}</p><ul className="plain small covers">{contradicted.map((it) => <li key={it.id}>{it.headline}</li>)}</ul></>}
                <label className="small k" htmlFor="accept-reason">{fmt(open === 1 ? W.decide.accept_reason_label_one : W.decide.accept_reason_label, { n: open })}</label>
                <textarea id="accept-reason" rows={2} value={reason} required minLength={REASON_MIN} aria-describedby="accept-reason-hint" autoFocus onChange={(e) => set({ reason: e.target.value })} />
                <p id="accept-reason-hint" className="note">{W.decide.accept_reason_hint}</p>
              </>
            )}
          </>
        )}
        {action === 'send_back' && (
          <>
            <p>{ticked.length === 0 ? fmt(W.decide.send_back_none, { answer: ans }) : fmt(ticked.length === 1 ? W.decide.send_back_one : W.decide.send_back_ticked, { n: ticked.length, answer: ans })}</p>
            {ticked.length > 0 && (
              <ul className="chips">
                {ticked.map((id) => (
                  <li key={id}><span>{byId[id]?.headline ?? id}</span>
                    <button type="button" aria-label={fmt(W.page.row.remove, { item: byId[id]?.headline ?? id })} onClick={() => act.tick([id], false)}><Glyph k="x" cls="s" /></button>
                  </li>
                ))}
              </ul>
            )}
            <label className="small k" htmlFor="send-message">{W.decide.message_label}</label>
            <textarea id="send-message" rows={6} value={message} aria-describedby="send-hint" onChange={(e) => set({ message: e.target.value, edited: true })} />
            <p id="send-hint" className="note">
              {!message.trim() ? W.decide.message_empty : edited ? W.decide.message_edited : ticked.length ? fmt(W.brief.ticked, { n: ticked.length }) : ''}{' '}
              {edited && <button type="button" className="lnk accent" onClick={() => set({ edited: false })}>{W.actions.rebuild_message}</button>}
            </p>
          </>
        )}
        {action === 'revert' && (
          <>
            <p>{brief.decide.revert.words}{question && answerText ? W.decide.answer_not_sent : ''}</p>
            <p className="small">{W.decide.revert_files}</p>
            <ul className="plain mono small files">{brief.decide.revert.files.map((f) => <li key={f}>{wbr(f)}</li>)}</ul>
          </>
        )}
        <div className="effect" id={`effect-${action}`}><Glyph k="help" cls="s c-faint" /><span><span className="sr-only">{E.title}: </span>{effectOf(action, mode, brief.decide.revert.files.length).map((l) => <span key={l} className="effect-line">{l}</span>)}</span></div>
        <div className="row">
          <button type="submit" className={`btn primary${action === 'revert' ? ' danger' : ''}`} disabled={!ready} aria-busy={pending || undefined} aria-describedby={reasonShort ? 'confirm-why' : undefined}>{W.decide.confirm[action]}</button>
          <button type="button" className="btn" onClick={() => { close(); document.getElementById(`bar-${action}`)?.focus(); }}>{W.actions.cancel}</button>
          {reasonShort && <span id="confirm-why" className="note">{fmt(W.decide.accept_reason_short, { n: REASON_MIN })}</span>}
        </div>
        {result?.error && resultView(result)}
      </form>
    );
  }

  const status = done ? <b>{fmt(W.brief.decided, { action: W.actions[result!.d.action] })}</b>
    : [questions > 0 && <b key="q">{questions === 1 ? W.page.bar.questions_one : fmt(W.page.bar.questions, { n: questions })}</b>,
      !study && ticked.length > 0 && <span key="t">{fmt(W.brief.ticked, { n: ticked.length })}</span>,
      !questions && (study ? allMet : !ticked.length) && <span key="n">{allMet ? `${fmt(W.decide.accept_files, { files: brief.decide.revert.files.length })}.` : W.brief.ticked_none}</span>,
    ].filter(Boolean).flatMap((x, i) => (i ? [' · ', x] : [x]));

  return (
    <div className={`bar${inline ? ' is-inline' : ''}`} role="region" aria-label={W.page.bar.decide}>
      <div className="bar-in">
        <div className="bar-box">
          {panel}
          <div className="bar-row">
            <span className="st" aria-live="polite">{status}</span>
            {!done && (study ? ['accept', 'send_back'] as const : ['revert', 'accept', 'send_back'] as const).map((a) => (
              <button key={a} type="button" id={`bar-${a}`} className={`btn${primary === a ? ' primary' : ''}`} aria-expanded={action === a}
                title={effectOf(a, mode, brief.decide.revert.files.length).join(' ')} aria-describedby={`tip-${a}`} onClick={() => choose(a)}>{W.actions[a]}{!study && a === 'send_back' && ticked.length > 0 && ` (${ticked.length})`}</button>
            ))}
            {(['revert', 'accept', 'send_back'] as const).map((a) => <span key={a} id={`tip-${a}`} hidden>{effectOf(a, mode, brief.decide.revert.files.length).join(' ')}</span>)}
          </div>
        </div>
      </div>
    </div>
  );
}

/** After a live Send back: the follow-up run's link once the agent has stopped and its run is captured. */
function FollowUp({ runId }: { runId: string }) {
  const [id, setId] = useState('');
  useEffect(() => {
    if (id) return;
    let stop = false;
    const look = () => fetch('runs/index.json', { cache: 'no-store' }).then((r) => r.json())
      .then((x: { runs: { id: string; follow_up_of?: string }[] }) => { const f = x.runs.find((r) => r.follow_up_of === runId); if (!stop && f) setId(f.id); })
      .catch(() => {});
    look();
    const t = window.setInterval(look, 5000);
    return () => { stop = true; clearInterval(t); };
  }, [runId, id]);
  return id ? <p><a href={`#/run/${encodeURIComponent(id)}`}>{E.follow_up_open}</a></p> : null;
}
