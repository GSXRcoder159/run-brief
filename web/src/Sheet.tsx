// The sheet: the agent's changes and its steps in one <dialog> with two tabs. And the legend.
import { useEffect, useRef, useState } from 'react';
import { Glyph, TONE } from './icons';
import { LABELS, STATUSES } from './labels';
import { Who } from './Items';
import { useB, type SheetTab } from './model';
import type { Brief } from './types';
import { DiffView, StepsView } from './viewers';
import { W } from './words';

const S = W.page.sheet;
const E = W.page.effect;

/** A modal dialog shown while open is set; Escape, the backdrop and the close button all call onClose. */
function useModal(open: boolean, onClose: () => void) {
  const ref = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLElement | null>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) { trigger.current = document.activeElement as HTMLElement | null; d.showModal(); }
    if (!open && d.open) d.close();
  }, [open]);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    const onCancel = (e: Event) => { e.preventDefault(); onClose(); };
    const onClick = (e: MouseEvent) => { if (e.target === d) onClose(); };
    d.addEventListener('cancel', onCancel);
    d.addEventListener('click', onClick);
    return () => { d.removeEventListener('cancel', onCancel); d.removeEventListener('click', onClick); };
  }, [onClose]);
  // Focus goes back where it came from, if that is still on the page.
  useEffect(() => { if (!open) { const t = trigger.current; trigger.current = null; if (t?.isConnected) t.focus(); } }, [open]);
  return ref;
}

export interface SheetState { tab: SheetTab; focus?: string; itemId?: string }

export function Sheet({ brief, state, setTab, onClose, needsYou, cited }: {
  brief: Brief; state: SheetState | null; setTab(t: SheetTab): void; onClose(): void; needsYou: string[]; cited: string[];
}) {
  const ref = useModal(!!state, onClose);
  const [wrap, setWrap] = useState(false);
  const tab = state?.tab ?? 'changes';
  return (
    <dialog ref={ref} className="sheet" aria-label={S.label}>
      {state && (
        <>
          <div className="sh-head">
            <div className="tabs" role="tablist" aria-label={S.label}>
              {(['changes', 'steps'] as const).map((t) => (
                <button key={t} type="button" role="tab" id={`tab-${t}`} aria-selected={tab === t} aria-controls="sheet-body" onClick={() => setTab(t)}>{S[t]}</button>
              ))}
            </div>
            {tab === 'changes' && <button type="button" className="btn" aria-pressed={wrap} onClick={() => setWrap(!wrap)}>{S.wrap}</button>}
            <button type="button" className="iconbtn" aria-label={W.actions.close} title={`${W.actions.close} (Esc)`} onClick={onClose}><Glyph k="x" /></button>
          </div>
          <div className="sh-body" id="sheet-body" role="tabpanel" aria-labelledby={`tab-${tab}`}>
            {tab === 'changes'
              ? <DiffView evidence={brief.evidence} focus={state.focus} wrap={wrap} needsYou={needsYou} />
              : <StepsView evidence={brief.evidence} focus={state.focus} cited={cited} final={brief.agent.final_message} request={brief.request.text} />}
          </div>
        </>
      )}
    </dialog>
  );
}

function LegendBody({ onClose }: { onClose(): void }) {
  const L = W.page.legend;
  const { mode } = useB();
  return (
    <>
      <div className="legend-head"><h2 id="legend-h">{W.legend.title}</h2><button type="button" className="iconbtn" aria-label={W.actions.close} onClick={onClose}><Glyph k="x" /></button></div>
      <h3>{L.statuses}</h3>
      <dl>{STATUSES.map((s) => <div key={s}><dt className={TONE[s]}><Glyph k={s} />{W.statuses[s]}</dt><dd>{W.legend.statuses[s]}</dd></div>)}</dl>
      <h3>{L.labels}</h3>
      <dl>{LABELS.map((l) => <div key={l}><dt className={TONE[l]}><Glyph k={l} />{W.labels[l]}</dt><dd>{W.legend.labels[l]}</dd></div>)}</dl>
      <h3>{L.speakers}</h3>
      <dl>{(['checker', 'agent', 'second opinion', 'model judgement'] as const).map((s) => <div key={s}><dt><Who speaker={s} /></dt><dd>{L.speaker_words[s]}</dd></div>)}</dl>
      <h3>{E.legend_title}</h3>
      {/* The study shows only the recorded note: the baseline condition has no such text (see Decide effectOf). */}
      {mode !== 'study' && <dl className="effects">{([[W.actions.ask_why, E.why_live], [W.actions.send_back, E.send_back], [W.actions.revert, E.revert_any], [W.actions.accept, E.accept]] as const).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>}
      {mode !== 'live' && <p className="note">{E.recorded} {E.why_recorded}</p>}
    </>
  );
}

/** What the words mean: a dialog from "?", or in place on the page when inline (the study's practice run). */
export function Legend({ open, inline, onClose }: { open: boolean; inline: boolean; onClose(): void }) {
  const ref = useModal(open && !inline, onClose);
  if (inline) return open ? <section className="legend is-inline" aria-labelledby="legend-h"><LegendBody onClose={onClose} /></section> : null;
  return <dialog ref={ref} className="legend" aria-labelledby="legend-h">{open && <LegendBody onClose={onClose} />}</dialog>;
}
