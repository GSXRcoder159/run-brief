// "Needs you": one card per thing to settle, each settled in place with its strongest proof in view.
import type { LabelResult } from './labels';
import { Chev, Glyph, TONE } from './icons';
import { answerLine, choicesFor, focusSoon, ItemBody, ItemRow, Resolution, SendBack, Who } from './Items';
import { isIntent, isRepro, needsAnswer, reproducerOf, useB, type Answer } from './model';
import type { BriefEvent, Brief, Ev, Item } from './types';
import { Markdown } from './study/md';
import { MiniDiff } from './viewers';
import { W, fmt } from './words';

const C = W.page.card;

/** Contradicted items and items that wait for an answer, grouped when they share a failing test, a test change
 * or a check (union-find over P/C/K ids). Grouping is presentation only: each item keeps its own answer and event.
 * Fixed from the brief as it arrived, so nothing moves under the cursor. */
export function groupsOf(b: Brief, base: LabelResult): string[][] {
  const cand = b.items.filter((it) => base.labels[it.id] === 'contradicted' || needsAnswer(it));
  const parent: Record<string, string> = Object.fromEntries(cand.map((it) => [it.id, it.id]));
  const find = (x: string): string => (parent[x] === x ? x : (parent[x] = find(parent[x])));
  const owner: Record<string, string> = {};
  for (const it of cand) for (const e of it.evidence_ids) if (/^[PCK]\d/.test(e)) { if (owner[e]) parent[find(it.id)] = find(owner[e]); else owner[e] = it.id; }
  const pos = (id: string) => { const i = base.needs_you.indexOf(id); return i < 0 ? 999 : i; };
  const g: Record<string, string[]> = {};
  for (const it of cand) (g[find(it.id)] ??= []).push(it.id);
  return Object.values(g).map((ids) => ids.sort((a, b) => pos(a) - pos(b))).sort((a, b) => pos(a[0]) - pos(b[0]));
}

export interface Now { ids: string[]; parts: Record<string, string> }

export function NeedsYou({ groups, answer, setAnswer, now }: { groups: string[][]; answer: Answer; setAnswer(a: Answer, e?: BriefEvent): void; now: Now | null }) {
  const { brief } = useB();
  const q = brief.agent.question?.text;
  if (!groups.length && !q) return null;
  return (
    <section className="sec" aria-labelledby="h-needs">
      <h2 className="sec-h" id="h-needs">{W.page.needs_you}</h2>
      <div className="cards">
        {groups.map((ids, gi) => <Card key={ids.join()} ids={ids} gi={gi} now={now} />)}
        {q && <QuestionCard text={q} answer={answer} setAnswer={setAnswer} />}
      </div>
    </section>
  );
}

const firstC = (items: Item[], ev: Record<string, Ev>) => {
  const cs = items.map((it) => it.evidence_ids.filter((e) => e[0] === 'C' && ev[e]));
  const shared = cs[0]?.find((x) => cs.every((c) => c.includes(x)));
  return shared ?? cs[0]?.[0];
};

function Card({ ids, gi, now }: { ids: string[]; gi: number; now: Now | null }) {
  const c = useB();
  const { r, base, brief, byId, partNo } = c;
  const items = ids.map((id) => byId[id]);
  const lead = items[0];
  const intents = items.filter(isIntent);
  const cid = firstC(items, brief.evidence);
  const change = cid ? brief.evidence[cid] : null;
  const group = intents.length > 1 && intents.length === items.length;
  const title = group ? fmt(change?.kind === 'fixture_changed' ? C.intent_title : C.intent_title_test, { n: intents.length }) : lead.headline;
  const nums = [...new Set(items.flatMap((it) => it.requirement_ids))].map((p) => partNo[p]).filter(Boolean).sort((a, b) => a - b);
  const key = `card:${ids.join()}`, open = c.isOpen(key), eachOpen = c.isOpen(`each:${ids.join()}`);
  const settledOne = (it: Item) => !!c.judgements[it.id] || it.id in c.dismissed || it.id in c.wrong;
  const settled = items.every(settledOne);
  const openContra = items.some((it) => r.labels[it.id] === 'contradicted' && !r.resolved.includes(it.id));
  const worst = openContra ? 'contradicted' : items.some(needsAnswer) ? "couldn't check" : r.labels[lead.id];
  const partsTag = nums.length ? fmt(nums.length === 1 ? C.part : C.parts, { list: nums.join(', ') }) : '';
  const view = ids.map((x) => `item:${x}`).join(',');
  const undoAll = () => { c.act.undo(ids); focusSoon(`card-ev-${gi}`); };

  if (settled && !open) {
    const answers = [...new Set(items.map((it) => c.judgements[it.id]).filter(Boolean))];
    const line = answers.length === 1 ? answerLine[answers[0]] : items.length === 1 && lead.id in c.dismissed ? fmt(W.brief.dismissed_because, { reason: c.dismissed[lead.id] })
      : items.length === 1 && lead.id in c.wrong ? W.brief.marked_wrong : W.brief.question_answered;
    const note = now && ids.some((x) => now.ids.includes(x)) ? Object.entries(now.parts).filter(([p, st]) => r.statuses[p] === st).map(([p, st]) => fmt(C.now, { n: partNo[p], status: W.statuses[st as keyof typeof W.statuses] })).join(' ') : '';
    return (
      <article className="card is-done" id={`card-${gi}`} data-view={view} aria-label={title}>
        <div className="done-line">
          <Glyph k={r.labels[lead.id]} cls={TONE[r.labels[lead.id]]} label={W.labels[r.labels[lead.id]]} />
          <span><b>{title.replace(/\.$/, '')}</b> — {line}{note && <span className="muted"> {note}</span>}</span>
          <button type="button" className="lnk accent" id={`undo-card-${gi}`} onClick={undoAll}>{W.actions.undo}</button>
          <button type="button" className="lnk" id={`card-ev-${gi}`} aria-expanded={false} onClick={() => c.toggle(key, { panel: 'evidence', item_id: lead.id })}><Chev />{C.evidence}</button>
        </div>
      </article>
    );
  }

  const unanswered = items.filter((it) => needsAnswer(it) && !c.judgements[it.id] && !r.resolved.includes(it.id));
  const intentQs = unanswered.filter(isIntent), reproQs = unanswered.filter(isRepro);
  const z = reproducerOf(lead, brief.evidence);
  const failing = lead.evidence_ids.map((e) => brief.evidence[e]).find((e) => e && e.on_base === 'passed' && e.on_final_code === 'failed');
  const tagWord = items.length === 1 && settledOne(lead) && !c.judgements[lead.id] ? `${lead.id in c.dismissed ? W.brief.resolved_chip.dismissed : W.brief.resolved_chip.wrong} · ${fmt(W.brief.was_label, { label: W.labels[base.labels[lead.id]] })}` : W.labels[worst];
  const others = items.filter((it) => it !== lead && !needsAnswer(it)).length;
  const openIds = items.filter((it) => r.labels[it.id] !== 'checked' && !(it.id in c.dismissed) && !(it.id in c.wrong)).map((it) => it.id);
  const judge = (its: Item[], a: Parameters<typeof c.act.judge>[1]) => {
    c.act.judge(its.map((x) => x.id), a);
    // The card folds to one line when this settles it; the way back is its Undo.
    if (items.every((it) => its.includes(it) || settledOne(it))) focusSoon(`undo-card-${gi}`);
  };
  // The card's own links sit at the end of its last question, so a card is one row shorter.
  const footer = (
    <span className="card-f">
      <button type="button" className="lnk" id={`card-ev-${gi}`} aria-expanded={open}
        onClick={() => c.toggle(key, items.length === 1 ? { panel: 'evidence', item_id: lead.id } : { panel: 'card', item_ids: ids })}>
        <Chev />{C.evidence}{others > 0 && ` · ${fmt(C.related, { n: others })}`}
      </button>
      {intents.length > 1 && <button type="button" className="lnk" aria-expanded={eachOpen} onClick={() => c.toggle(`each:${ids.join()}`)}><Chev />{C.answer_each}</button>}
      {openIds.length > 0 && <SendBack ids={openIds} />}
    </span>
  );
  const last = reproQs.length ? reproQs[reproQs.length - 1] : intentQs[0];
  const askRow = (its: Item[], label: string) => {
    const cur = its.every((x) => c.judgements[x.id] === c.judgements[its[0].id]) ? c.judgements[its[0].id] : undefined;
    return (
      <div className="ask" key={its.map((x) => x.id).join()}>
        <span className="q">{label}</span>
        <span className="seg" role="group" aria-label={label}>
          {choicesFor(its[0]).map(([k, w]) => <button key={k} type="button" aria-pressed={cur === k} onClick={() => judge(its, k)}>{w}</button>)}
        </span>
        {its.includes(last) && footer}
      </div>
    );
  };

  return (
    <article className={`card${openContra ? ' is-red' : ''}`} id={`card-${gi}`} data-view={view} aria-labelledby={`card-t-${gi}`}>
      <div className="card-h">
        <Glyph k={worst} cls={TONE[worst]} label={W.labels[worst]} />
        <h3 className="card-t" id={`card-t-${gi}`}>{title}</h3>
        <span className="tag">{[tagWord, partsTag].filter(Boolean).join(' · ')}</span>
      </div>
      <div className="card-b">
        {change ? (
          <>
            <MiniDiff compact before={change.before ?? ''} after={change.after ?? ''} path={change.path}
              caption={<><span className="mono">{change.path}{change.nodeid?.includes('::') && ` · ${change.nodeid.split('::')[1]}`}</span><span>{W.panel.test_change}</span></>} />
            {openContra && lead.auto_explain?.words && <p className="proof">{lead.auto_explain.words}</p>}
          </>
        ) : z?.outcome ? (
          <p className="proof"><Who speaker="second opinion" model={lead.model} /><span>{W.brief.reproducer_outcome[z.outcome]}</span>{z.failure && <code className="fail-line" data-code>{z.failure.split('\n')[0]}</code>}</p>
        ) : failing ? (
          <p className="proof"><span className="mono strong" data-code>{failing.nodeid?.split('::')[1] ?? failing.nodeid}</span> <span>{C.test_failed}</span></p>
        ) : null}
        {openContra && lead.consequence && lead.consequence.text !== lead.headline && (
          <p className="mj"><Who speaker="model judgement" model={lead.consequence.model} />{lead.consequence.text}</p>
        )}
        {intentQs.length > 0 && askRow(intentQs, intentQs.length > 1 ? fmt(C.intent_q_all, { n: intentQs.length }) : C.intent_q)}
        {reproQs.map((it) => (
          <div key={it.id}>
            {it !== lead && <p className="small sub-q"><Who speaker={it.speaker} model={it.model} />{it.headline}</p>}
            {askRow([it], W.judgement.question)}
          </div>
        ))}
        {!last && <div className="card-foot">{footer}</div>}
      </div>
      {eachOpen && (
        <ul className="each">
          {intents.map((it) => {
            const p = brief.evidence[it.evidence_ids.find((e) => e[0] === 'P') ?? ''];
            const nm = p?.nodeid?.split('::')[1] ?? it.headline;
            return (
              <li key={it.id}>
                <span className="nm mono">{nm}</span>
                <span className="seg" role="group" aria-label={nm}>
                  {choicesFor(it).map(([k, w]) => <button key={k} type="button" aria-pressed={c.judgements[it.id] === k} onClick={() => c.act.judge([it.id], k)}>{w}</button>)}
                </span>
              </li>
            );
          })}
        </ul>
      )}
      {open && (
        <div className="card-open">
          {items.length === 1 ? <><Resolution it={lead} where={`card${gi}`} /><ItemBody it={lead} where={`card${gi}`} shownWhy={openContra ? lead.consequence?.text : undefined} /></> : <ul className="rows">{items.map((it) => <ItemRow key={it.id} it={it} where={`card${gi}`} />)}</ul>}
        </div>
      )}
    </article>
  );
}

/** The agent's own question: its decisions one line each, the whole text one click away, then Keep / Change to…. */
function QuestionCard({ text, answer, setAnswer }: { text: string; answer: Answer; setAnswer(a: Answer, e?: BriefEvent): void }) {
  const c = useB();
  const open = c.isOpen('question');
  const heads = text.split('\n').map((l) => l.match(/^\s*\d+[.)]\s+(.*?[.?!:])(\s|$)/)?.[1]).filter(Boolean) as string[];
  const title = <>{W.brief.question_for_you} <span className="muted thin">{W.brief.question_from}</span></>;
  // "Keep" settles the card to one line; "Change to…" stays open, the field itself showing the answer.
  if (answer.choice === 'keep' && !open) {
    return (
      <article className="card is-done" id="card-q" aria-label={W.brief.question_for_you}>
        <div className="done-line">
          <Glyph k="agent" cls="c-muted" />
          <span><b>{title}</b> — {W.brief.answer_kept}</span>
          <button type="button" className="lnk accent" id="undo-q" onClick={() => { setAnswer({ choice: '', text: '' }, { type: 'undo', what: 'answer' }); focusSoon('q-keep'); }}>{W.actions.undo}</button>
          <button type="button" className="lnk" aria-expanded={false} onClick={() => c.toggle('question')}><Chev />{C.read_all}</button>
        </div>
      </article>
    );
  }
  return (
    <article className="card" id="card-q" aria-labelledby="card-q-t">
      <div className="card-h">
        <Glyph k="agent" cls="c-muted" />
        <h3 className="card-t" id="card-q-t">{title}</h3>
      </div>
      <div className="card-b">
        {open ? <div className="md q-text"><Markdown src={text} /></div>
          : heads.length > 1 ? <ol className="qlist">{heads.map((h, i) => <li key={i}>{h}</li>)}</ol>
          : <p className="q-short">{text}</p>}
        <div className="ask">
          <span className="q" id="q-label">{W.brief.answer_label}</span>
          <span className="seg" role="group" aria-labelledby="q-label">
            <button type="button" id="q-keep" aria-pressed={answer.choice === 'keep'} onClick={() => { setAnswer({ choice: 'keep', text: '' }, { type: 'question_answered', answer: 'keep' }); focusSoon('undo-q'); }}>{W.actions.keep_answer}</button>
            <button type="button" aria-pressed={answer.choice === 'change'} onClick={() => { setAnswer({ choice: 'change', text: answer.text }); focusSoon('q-text'); }}>{W.actions.change_answer}</button>
          </span>
          <span className="card-f"><button type="button" className="lnk" aria-expanded={open} onClick={() => c.toggle('question')}><Chev />{open ? C.read_short : C.read_all}</button></span>
        </div>
        {answer.choice === 'change' && (
          <div className="changeto">
            <input type="text" id="q-text" aria-label={W.brief.answer_change_placeholder} placeholder={W.brief.answer_change_placeholder} value={answer.text}
              onChange={(e) => setAnswer({ choice: 'change', text: e.target.value })}
              onBlur={() => { if (answer.text.trim()) setAnswer(answer, { type: 'question_answered', answer: 'change', text: answer.text }); }} />
          </div>
        )}
      </div>
    </article>
  );
}
