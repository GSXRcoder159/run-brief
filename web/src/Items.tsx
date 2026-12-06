// One item: a one-line row that opens in place to its evidence, Ask why and the user's actions.
import { useEffect, useState } from 'react';
import { effectOf } from './Decide';
import { Chev, Glyph, TONE } from './icons';
import { isIntent, isOpinion, useB, type Judged } from './model';
import type { Ev, Item } from './types';
import { CodeBlock, Hunk, MiniDiff, StepsView, stepLabel, wbr } from './viewers';
import { W, fmt } from './words';

const R = W.page.row;

/** Who is speaking: a glyph and the word, the model in the tooltip. */
export function Who({ speaker, model }: { speaker: string; model?: string }) {
  const word = (W.speakers as Record<string, string>)[speaker] ?? speaker;
  const glyph = speaker.startsWith('agent') ? 'agent' : speaker;
  return <span className="who" title={model ? `${word} · ${model}` : word}><Glyph k={glyph} />{word}</span>;
}

export const answerLine: Record<Judged, string> = {
  asked: W.brief.judgement_confirmed_yes, not_asked: W.brief.judgement_confirmed_no,
  matters: W.brief.judgement_matters, does_not_matter: W.brief.judgement_does_not_matter,
};
export const choicesFor = (it: Item): [Judged, string][] => (isIntent(it)
  ? [['asked', W.actions.judgement_yes], ['not_asked', W.actions.judgement_no]]
  : [['matters', W.judgement.matters], ['does_not_matter', W.judgement.does_not_matter]]);

/** Choose items for send back: one toggle, for one item or a whole card. */
export function SendBack({ ids, id, tool }: { ids: string[]; id?: string; tool?: boolean }) {
  const { ticked, act, mode } = useB();
  const on = ids.length > 0 && ids.every((x) => ticked.includes(x));
  if (mode === 'study') return null;   // the study decides with Accept or Send back only; ticks would go nowhere
  return (
    <button type="button" id={id} className={tool ? 'tbtn' : 'lnk'} title={W.page.item.send_back_tip} aria-pressed={on} onClick={() => act.tick(ids, !on)}>
      <Glyph k={on ? 'boxed' : 'box'} cls="s" />{on ? R.in_send_back : R.send_back}{ids.length > 1 && ` (${ids.length})`}
    </button>
  );
}

/** Focus an element once React has drawn it (resolving removes the focused button; Undo removes itself). */
export const focusSoon = (id: string) => requestAnimationFrame(() => requestAnimationFrame(() => document.getElementById(id)?.focus()));

/** The label word, or what the user made of the item ("dismissed · was: contradicted"). */
export function labelWord(it: Item, c: ReturnType<typeof useB>) {
  const label = c.r.labels[it.id];
  if (!c.r.resolved.includes(it.id)) return W.labels[label];
  const k = it.id in c.dismissed ? 'dismissed' : it.id in c.wrong ? 'wrong' : c.judgements[it.id] === 'does_not_matter' ? 'does_not_matter' : 'asked';
  return `${W.brief.resolved_chip[k]} · ${fmt(W.brief.was_label, { label: W.labels[label] })}`;
}

/** What the user did to an item, with Undo. */
export function Resolution({ it, where }: { it: Item; where: string }) {
  const c = useB();
  const j = c.judgements[it.id];
  if (!(it.id in c.dismissed) && !(it.id in c.wrong) && !j) return null;
  const text = it.id in c.dismissed ? fmt(W.brief.dismissed_because, { reason: c.dismissed[it.id] })
    : it.id in c.wrong ? (c.wrong[it.id] ? fmt(W.brief.marked_wrong_because, { reason: c.wrong[it.id] }) : W.brief.marked_wrong) : answerLine[j];
  return (
    <p className="res" role="status">
      {text}{' '}
      <button type="button" className="lnk accent" id={`undo-${where}-${it.id}`} onClick={() => { c.act.undo([it.id]); focusSoon(`more-${where}-${it.id}`); }}>{W.actions.undo}</button>
    </p>
  );
}

export function ItemRow({ it, where, siblings }: { it: Item; where: string; siblings?: string[] }) {
  const c = useB();
  const key = `${where}:${it.id}`, open = c.isOpen(key);
  const label = c.r.labels[it.id];
  const word = (W.speakers as Record<string, string>)[it.speaker] ?? it.speaker;
  const panel = (id: string) => ({ panel: 'evidence', item_id: id });
  // Within a part one item is open at a time: opening one closes the one before (and logs that it closed).
  const toggle = () => {
    if (!open) for (const id of siblings ?? []) if (id !== it.id && c.isOpen(`${where}:${id}`)) c.toggle(`${where}:${id}`, panel(id));
    c.toggle(key, panel(it.id));
  };
  return (
    <li className={`ri${open ? ' is-open' : ''}${c.r.resolved.includes(it.id) ? ' is-resolved' : ''}${isOpinion(it) ? ' is-opinion' : ''} l-${label.replace(/\W+/g, '-')}`} id={`row-${where}-${it.id}`} data-item={it.id} data-view={`item:${it.id}`}
      onKeyDown={(e) => { if (open && e.key === 'Escape' && !e.defaultPrevented) { e.preventDefault(); c.toggle(key, panel(it.id)); document.querySelector<HTMLElement>(`#row-${where}-${it.id} > .ri-h`)?.focus(); } }}>
      <button type="button" className="ri-h" aria-expanded={open} onClick={toggle}>
        <Glyph k={label} cls={TONE[label]} />
        <span className="ri-t">
          <span className="who is-glyph" title={it.model ? `${word} · ${it.model}` : word}><Glyph k={it.speaker.startsWith('agent') ? 'agent' : it.speaker} /><span className="sr-only">{word}</span></span>
          <span className="hl">{it.headline}</span>
        </span>
        <span className="ri-lab">{labelWord(it, c)}</span>
        <Chev />
      </button>
      <Resolution it={it} where={where} />
      {open && <ItemBody it={it} where={where} />}
    </li>
  );
}

/** The agent's quoted words without Markdown: emphasis, code ticks, and list or heading marks at line starts. */
export const cleanQuote = (t: string) => t.replace(/^\s*(?:[-*+]|\d+[.)]|#{1,6})\s+/gm, '').replace(/\*\*|__|`/g, '').trim();

const RANK = (id: string) => (id[0] === 'Z' ? 0 : 'PNC'.includes(id[0]) ? 1 : id[0] === 'M' ? 2 : id[0] === 'K' ? 3 : 4);
const strip = (s: string) => s.trim().replace(/[.\s]+$/, '').toLowerCase();

/** What the proof shows and what is only method, by evidence kind, so each fact is said once:
 * a checker finding whose own evidence is shown restates it; "found" restates any test, change, breakage,
 * reproducer or finding shown; the reproducer's "what it tries" goes with its test. */
function proofOf(it: Item, ev: Record<string, Ev>) {
  const ids = it.evidence_ids.filter((id) => ev[id]).sort((a, b) => RANK(a) - RANK(b));
  const restates = (id: string) => id[0] === 'K' && (ev[id].evidence ?? []).some((e) => ids.includes(e));
  const proof = ids.filter((id) => !restates(id));
  const method = ids.filter(restates).map((id) => ev[id].words ?? '').filter(Boolean);
  const factual = proof.some((id) => /^[PNCMZK]\d/.test(id));
  return { proof, method, showFound: !factual };
}

/** An item opened in place, as one bounded block: the proof, one quiet line on why it matters, how it was
 * checked behind a disclosure, then a toolbar. */
export function ItemBody({ it, where, shownWhy }: { it: Item; where: string; shownWhy?: string }) {
  const c = useB();
  const { brief, r } = c;
  const [more, setMore] = useState(false);
  const [form, setForm] = useState<'' | 'dismiss' | 'wrong'>('');
  const [reason, setReason] = useState('');
  const label = r.labels[it.id];
  const sfx = `${where}-${it.id}`;
  const so = brief.second_opinion;
  const soIndex = so?.item_ids.indexOf(it.id) ?? -1;
  const { proof, method, showFound } = proofOf(it, brief.evidence);
  const shown = more ? proof : proof.slice(0, 3);
  const kinds = new Set(shown.map((id) => (/\.H/.test(id) ? 'H' : id[0])));
  const passesOnBase = shown.some((id) => brief.evidence[id].verdict === 'passes_on_base');
  const why = it.consequence ?? (it.judgement && { text: it.judgement.text, model: it.judgement.model });
  const intentLine = isIntent(it) && !strip(it.headline).startsWith(strip(W.intent.intent_sentence));

  const cancel = () => { setForm(''); setReason(''); focusSoon(`more-${sfx}`); };
  const submit = () => {
    if (!reason.trim()) return;
    (form === 'wrong' ? c.act.wrong : c.act.dismiss)(it.id, reason.trim());
    setForm(''); setReason('');
    focusSoon(`undo-${sfx}`);
  };

  return (
    <div className={`ib l-${label.replace(/\W+/g, '-')}`}>
      {isOpinion(it) && <p className="small muted">{W.brief.opinion_note}</p>}
      {intentLine && <p className="small muted">{W.intent.intent_sentence}</p>}
      {it.claim && <blockquote className="claim"><Who speaker="agent" />{cleanQuote(it.claim.text)}</blockquote>}
      {showFound && <p className="found">{it.found}</p>}
      {shown.map((id) => <div className="ev" key={id}><Evidence id={id} itemId={it.id} tagged={kinds.size > 1} /></div>)}
      {proof.length > 3 && (
        <button type="button" className="lnk small" aria-expanded={more} onClick={() => setMore(!more)}><Chev />{more ? R.show_less : fmt(R.show_more, { n: proof.length - 3 })}</button>
      )}
      {passesOnBase && <p className="caption">{W.page.item.passes_on_base}</p>}
      {why && why.text !== it.headline && why.text !== shownWhy && <p className="mj"><Who speaker="model judgement" model={why.model} />{why.text}</p>}
      <details className="how">
        <summary><Chev />{W.page.item.how}</summary>
        <p><span className="k">{W.panel.looked_for}</span> {it.looked_for}</p>
        {!showFound && <p><span className="k">{W.panel.found}</span> {it.found}</p>}
        {method.map((m, i) => <p key={i} className="ev-words">{m}</p>)}
        {it.consequence && it.judgement && it.judgement.text !== it.consequence.text && <p className="mj"><Who speaker="model judgement" model={it.judgement.model} />{it.judgement.text}</p>}
        {so && soIndex >= 0 && <p>{fmt(W.panel.disagreement_n, { n: soIndex + 1, of: so.item_ids.length })}. {W.panel.examined} {so.examined.join(', ')}. {W.panel.not_examined} {so.not_examined.join(', ')}.</p>}
      </details>
      <Toolbar it={it} where={where} setForm={setForm} />
      <WhyLog it={it} />
      {form && (
        <form className="reason" onSubmit={(e) => { e.preventDefault(); submit(); }}
          onKeyDown={(e) => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); cancel(); } }}>
          <label htmlFor={`rs-${sfx}`}>{form === 'wrong' ? W.brief.wrong_reason_label : W.brief.dismiss_reason_label}</label>
          <textarea id={`rs-${sfx}`} rows={2} value={reason} autoFocus required aria-describedby={`rsh-${sfx}`} onChange={(e) => setReason(e.target.value)} />
          <span id={`rsh-${sfx}`} className="note">{form === 'wrong' ? W.brief.wrong_reason_hint : W.brief.dismiss_reason_hint}</span>
          <span className="row">
            <button type="submit" className="btn" disabled={!reason.trim()}>{form === 'wrong' ? W.actions.mark_wrong : W.actions.dismiss_confirm}</button>
            <button type="button" className="btn" onClick={cancel}>{W.actions.cancel}</button>
          </span>
        </form>
      )}
    </div>
  );
}

/** A small popover opened by a button: Escape or a click elsewhere closes it, focus goes back to the button. */
function usePop(id: string) {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => { if (!document.getElementById(`${id}-pop`)?.parentElement?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener('mousedown', away);
    return () => document.removeEventListener('mousedown', away);
  }, [open, id]);
  const onKeyDown = (e: React.KeyboardEvent) => { if (open && e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); setOpen(false); document.getElementById(id)?.focus(); } };
  return { open, setOpen, onKeyDown };
}

/** The item's actions: Ask why ▾, Send back, Useful, and ⋯ for Dismiss… and Mark as wrong. */
function Toolbar({ it, where, setForm }: { it: Item; where: string; setForm(f: '' | 'dismiss' | 'wrong'): void }) {
  const c = useB();
  const label = c.r.labels[it.id];
  const sfx = `${where}-${it.id}`;
  const resolved = c.r.resolved.includes(it.id);
  const set = it.id in c.dismissed || it.id in c.wrong;
  const useful = c.useful.includes(it.id);
  const needsReason = label === 'contradicted';
  const ask = usePop(`ask-${sfx}`), more = usePop(`more-${sfx}`);
  const whyEffect = effectOf('why', c.mode, 0).join(' ');
  const live = c.mode !== 'study';   // in the study these would change nothing the participant decides
  const canUseful = live && !(it.id in c.wrong);
  const canDismiss = live && !resolved && !(it.id in c.wrong) && label !== 'checked';
  const canWrong = live && !resolved && !(it.id in c.wrong);
  const markWrong = () => { more.setOpen(false); if (needsReason) setForm('wrong'); else { c.act.wrong(it.id, ''); focusSoon(`undo-${sfx}`); } };
  return (
    <div className="tb">
      <span className="tb-pop" onKeyDown={ask.onKeyDown}>
        <button type="button" className="tbtn" id={`ask-${sfx}`} aria-expanded={ask.open} aria-controls={`ask-${sfx}-pop`} title={whyEffect} aria-describedby={`why-eff-${it.id}`} onClick={() => ask.setOpen(!ask.open)}>
          <Glyph k="help" cls="s" />{W.page.item.ask}<Glyph k="caret" cls="s" />
        </button>
        <span id={`why-eff-${it.id}`} hidden>{whyEffect}</span>
        {ask.open && <div className="pop" id={`ask-${sfx}-pop`}><Ask it={it} done={() => ask.setOpen(false)} /></div>}
      </span>
      {label !== 'checked' && !set && <SendBack ids={[it.id]} tool />}
      {canUseful && (
        <button type="button" className="tbtn icon tb-wide" aria-label={W.actions.mark_useful} title={`${useful ? W.page.item.useful_on : W.actions.mark_useful}. ${W.page.item.useful_tip}`} aria-pressed={useful} onClick={() => c.act.useful(it.id, !useful)}><Glyph k="thumb" /></button>
      )}
      {(canDismiss || canWrong || canUseful) && (
        <span className="tb-pop" onKeyDown={more.onKeyDown}>
          <button type="button" className="tbtn icon" id={`more-${sfx}`} aria-label={W.page.item.more} title={W.page.item.more} aria-expanded={more.open} aria-controls={`more-${sfx}-pop`} onClick={() => more.setOpen(!more.open)}><Glyph k="more" /></button>
          {more.open && (
            <div className="pop end" id={`more-${sfx}-pop`}>
              {canUseful && <button type="button" className="tb-narrow" aria-pressed={useful} onClick={() => c.act.useful(it.id, !useful)}><Glyph k="thumb" cls="s" />{W.actions.mark_useful}</button>}
              {canDismiss && <button type="button" id={`dismiss-${sfx}`} onClick={() => { more.setOpen(false); setForm('dismiss'); }}>{W.actions.dismiss}</button>}
              {canWrong && <button type="button" id={`wrong-${sfx}`} onClick={markWrong}>{needsReason ? W.actions.mark_wrong_reason : W.actions.mark_wrong}</button>}
            </div>
          )}
        </span>
      )}
    </div>
  );
}

/** Ask why: the recorded answers on a recorded run; on a live run, the agent's resumed session, free text too. */
function Ask({ it, done }: { it: Item; done(): void }) {
  const c = useB();
  const [free, setFree] = useState('');
  const live = c.mode === 'live';
  const presets = ([['why', W.actions.why_preset], ['how', W.actions.how_preset]] as const).filter(([k]) => live || c.why[it.id]?.[k]);
  // What asking does to the agent's session: a fork when live, nothing at all on a recorded run (server.py why()).
  const whyEffect = effectOf('why', c.mode, 0).join(' ');
  return (
    <>
      {presets.length ? presets.map(([k, q]) => (
        <button key={k} type="button" title={whyEffect} aria-describedby={`why-eff-${it.id}`} onClick={() => { c.ask(it.id, q, k); done(); }}>{q}</button>
      )) : <span className="muted small">{W.panel.why_none_recorded}</span>}
      {live && (
        <form className="why-free" onSubmit={(e) => { e.preventDefault(); if (free.trim()) { c.ask(it.id, free.trim()); setFree(''); done(); } }}>
          <label htmlFor={`why-${it.id}`} className="sr-only">{W.panel.why_free_label}</label>
          <input id={`why-${it.id}`} type="text" placeholder={W.panel.why_free_label} value={free} onChange={(e) => setFree(e.target.value)} />
          <button type="submit" className="btn" disabled={!free.trim()} title={whyEffect} aria-describedby={`why-eff-${it.id}`}>{W.actions.ask}</button>
        </form>
      )}
    </>
  );
}

function WhyLog({ it }: { it: Item }) {
  const c = useB();
  const log = c.whyLog[it.id] ?? [];
  const who = c.mode === 'live' ? 'agent live' : 'agent recorded';
  if (!log.length) return null;
  return (
    <div aria-live="polite">
      {log.map((e, i) => (
        <div key={i} className="why">
          <p><Who speaker="you" />{e.q}</p>
          {e.state === 'pending' && <p className="muted">{W.panel.why_asking}</p>}
          {e.state === 'none' && <p className="muted">{W.panel.why_none}</p>}
          {e.state === 'unavailable' && <p className="muted">{W.panel.why_unavailable_replay}</p>}
          {e.state === 'failed' && <p role="alert">{fmt(W.panel.why_failed, { error: e.error ?? '' })}</p>}
          {e.a && (
            <>
              <p><Who speaker={who} />{e.a.answer}</p>
              {e.a.cites.some((x) => c.brief.evidence[x]) && (
                <p className="small muted">{W.panel.cites}:{' '}
                  {e.a.cites.filter((x) => c.brief.evidence[x]).map((x) => (
                    <button key={x} type="button" className="cite" onClick={() => c.openSheet('steps', x, it.id)}>
                      {fmt(W.panel.step, { n: c.brief.evidence[x].n ?? x })} · {stepLabel(c.brief.evidence[x])}
                    </button>
                  ))}
                </p>
              )}
              {e.a.case_against && <p className="small case-against"><Who speaker="model judgement" /><span className="k">{W.panel.case_against}:</span> {e.a.case_against}</p>}
            </>
          )}
        </div>
      ))}
      {c.mode !== 'live' && <p className="note">{W.panel.why_free_recorded}</p>}
    </div>
  );
}

/** Old code → final code, as two pills: the strip is the proof, no sentence repeats it. */
function Strip({ base, final }: { base?: string; final?: string }) {
  const pill = (where: string, v?: string) => (
    <span className={`pill-o${v === 'failed' || v === 'fail' ? ' is-fail' : v === 'passed' || v === 'pass' ? ' is-pass' : ''}`}>
      <span className="w">{where}</span>
      <Glyph k={v === 'passed' || v === 'pass' ? 'checked' : v === 'failed' || v === 'fail' ? 'contradicted' : "couldn't check"} cls="s" />
      {v ? (W.page.item.outcomes as Record<string, string>)[v] ?? v.replace(/_/g, ' ') : '—'}
    </span>
  );
  return <span className="strip-o">{pill(W.page.item.old_code, base)}<span className="arrow" aria-hidden="true">→</span>{pill(W.page.item.final_code, final)}</span>;
}

/** A test's name in mono with its file quieter, cut in the middle when long. */
function TestName({ nodeid = '' }: { nodeid?: string }) {
  const [file, test] = nodeid.split('::');
  return <span className="tname" title={nodeid}><span className="nm">{test ?? file}</span>{test && <span className="fl">{file}</span>}</span>;
}

/** pytest's failure, read for what it says: the assertion line, the "At index N diff" line when there is one, and
 * when the test's own assert compares to a literal, the values as got / expected. Hints such as "Use -v to get more
 * diff" are dropped; the whole output is one click away. */
export function readFailure(text: string, source = '') {
  const lines = text.split('\n').map((l) => l.trim()).filter((l) => l && !/^Use -v/.test(l) && !/^Full diff:/.test(l));
  const head = lines[0] ?? '';
  const index = lines.find((l) => /^At index \d+ diff:/.test(l));
  // got / expected only when pytest's line is "assert A == B" and the source's assert has a literal on the right.
  const m = /^AssertionError: assert (.+?) == (.+)$/.exec(head);
  const src = /assert\s+(.+?)\s*==\s*(.+?)\s*$/m.exec(source);
  const literal = src && /^[\d\s,.()[\]'"_-]+$/.test(src[2]);
  return { head, index, got: m && literal ? m[1] : undefined, expected: m && literal ? m[2] : undefined };
}
function Failure({ text, source }: { text: string; source?: string }) {
  const f = readFailure(text, source);
  return (
    <div className="failure">
      <code className="fail-line" data-code>{f.head}</code>
      {f.got != null && <span className="ge"><span><span className="k">{W.page.item.got}</span> <code data-code>{f.got}</code></span><span><span className="k">{W.page.item.expected}</span> <code data-code>{f.expected}</code></span></span>}
      {f.index && <code className="fail-sub" data-code>{f.index}</code>}
      {text.trim() !== [f.head, f.index].filter(Boolean).join('\n') && (
        <details className="how"><summary><Chev />{W.page.item.full_output}</summary><pre className="fail" data-code>{text}</pre></details>
      )}
    </div>
  );
}

/** One piece of evidence, by the kind its ID names, as a small picture of the fact. */
export function Evidence({ id, itemId, tagged = true }: { id: string; itemId: string; tagged?: boolean }) {
  const c = useB();
  const ev: Ev = c.brief.evidence[id];
  // The micro-label only when the proof has two or more kinds; the link into the sheet always.
  const tag = (t: string, open?: ['changes' | 'steps', string]) => (tagged || open) && (
    <p className="ev-tag" title={id}>{tagged && <span>{t}</span>}{open && <button type="button" className="lnk accent" onClick={() => c.openSheet(open[0], id, itemId)}>{open[1]} ↗</button>}</p>
  );
  if (/^F\d+\.H/.test(id)) {
    const path = c.brief.evidence[id.split('.')[0]]?.path;
    return <>{tag(path ?? W.panel.file, ['changes', W.page.sheet.open_changes])}<Hunk id={id} hunk={ev} path={path} /></>;
  }
  switch (id[0]) {
    case 'F': return <>{tag(W.panel.file, ['changes', W.page.sheet.open_changes])}<p className="testrow"><span className="fl strong">{wbr(ev.path)}</span><span className="outc">{ev.status} · <span className="plus">+{ev.added}</span> <span className="minus">−{ev.removed}</span></span></p></>;
    case 'X': return <>{tag(W.panel.transcript_title, ['steps', W.page.sheet.open_steps])}<StepsView evidence={{ [id]: ev }} /></>;
    case 'P':
    case 'N':
      return <>{tag(W.panel.test_run)}<p className="testrow"><TestName nodeid={ev.nodeid} /><Strip base={ev.on_base ?? ev.on_base_code} final={ev.on_final_code} /></p></>;
    case 'C':
      return (
        <>
          {tag(W.panel.test_change)}
          <MiniDiff before={ev.before ?? ''} after={ev.after ?? ''} path={ev.path} caption={<span className="mono">{ev.nodeid?.split('::')[1] ?? ev.words}</span>} />
          {ev.original_on_final_code && ev.original_on_final_code !== 'n/a' && <p className="small muted">{fmt(W.panel.original_on_final, { result: ev.original_on_final_code })}</p>}
        </>
      );
    case 'M':
      return (
        <>{tag(W.panel.mutant)}
          <p className="testrow"><span className="mut">{fmt(W.page.item.broke, { line: ev.line ?? '?' })} <span className="mono muted">{ev.path}:{ev.line}</span> <span className="muted">· {ev.words}</span></span>
            <span className={`pill-o ${ev.status === 'killed' ? 'is-pass' : 'is-fail'}`}><Glyph k={ev.status === 'killed' ? 'checked' : 'contradicted'} cls="s" />{(W.panel.mutant_status as Record<string, string>)[ev.status ?? ''] ?? ev.status}</span></p>
        </>
      );
    case 'U': return <>{tag(W.panel.uncovered)}<p className="mono small">{ev.path} {ev.start}–{ev.end}</p></>;
    case 'K': return <>{tag(W.panel.check)}<p className="fact"><Glyph k="checker" cls="s c-muted" />{ev.words}</p></>;
    case 'Z':
      return (
        <>
          {tag(W.panel.reproducer_title)}
          {ev.failure ? <Failure text={ev.failure} source={ev.test_source} /> : ev.outcome && <p className="small">{W.brief.reproducer_outcome[ev.outcome]}</p>}
          {(ev.test_source || ev.words) && (
            <details className="how">
              <summary><Chev />{W.page.item.show_test}</summary>
              {ev.words && <p className="small"><span className="k">{W.panel.reproducer_tries}</span> {ev.words}</p>}
              {ev.test_source && <CodeBlock src={ev.test_source} label={W.panel.reproducer_source} />}
            </details>
          )}
        </>
      );
    default: return <>{tag(id)}<p className="small">{ev.words}</p></>;
  }
}
