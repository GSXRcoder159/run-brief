// One 16px icon set. Shape carries the meaning, never colour alone; the word always sits beside it.
import type { ReactNode } from 'react';
import type { RunState } from './model';
import { W, fmt } from './words';


const P: Record<string, ReactNode> = {
  met: <><circle cx="8" cy="8" r="6.6" fill="none" stroke="currentColor" strokeWidth="1.4" /><path d="M5.2 8.2l1.9 1.9 3.8-4" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></>,
  'not shown': <circle cx="8" cy="8" r="6.6" fill="none" stroke="currentColor" strokeWidth="1.4" strokeDasharray="2.6 2.2" />,
  'not met': <><circle cx="8" cy="8" r="6.6" fill="currentColor" /><path d="M5.6 5.6l4.8 4.8M10.4 5.6l-4.8 4.8" stroke="var(--bg)" strokeWidth="1.6" strokeLinecap="round" /></>,
  contradicted: <><path d="M8 1.6l6.4 6.4L8 14.4 1.6 8z" fill="currentColor" /><path d="M6.2 6.2l3.6 3.6M9.8 6.2l-3.6 3.6" stroke="var(--bg)" strokeWidth="1.5" strokeLinecap="round" /></>,
  checked: <path d="M3.5 8.4l2.9 2.9 6.1-6.6" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />,
  'exists but not tested': <><circle cx="8" cy="8" r="6" fill="none" stroke="currentColor" strokeWidth="1.4" /><path d="M8 2a6 6 0 0 1 0 12z" fill="currentColor" /></>,
  "couldn't check": <><circle cx="8" cy="8" r="6.2" fill="none" stroke="currentColor" strokeWidth="1.3" strokeDasharray="2 2" /><circle cx="8" cy="8" r="1.3" fill="currentColor" /></>,
  chev: <path d="M6 4l4 4-4 4" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />,
  checker: <><rect x="1.5" y="2.5" width="13" height="11" rx="2" fill="none" stroke="currentColor" strokeWidth="1.4" /><path d="M4.5 6.5l2 1.5-2 1.5M8 10h3.5" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" /></>,
  agent: <path d="M8 1.5v13M1.5 8h13M3.4 3.4l9.2 9.2M12.6 3.4l-9.2 9.2" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />,
  'second opinion': <><circle cx="5.8" cy="8" r="4.3" fill="none" stroke="currentColor" strokeWidth="1.4" /><circle cx="10.2" cy="8" r="4.3" fill="none" stroke="currentColor" strokeWidth="1.4" /></>,
  'model judgement': <path d="M2 3.5h12v7H7l-3 2.5v-2.5H2z" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" />,
  you: <><circle cx="8" cy="5.5" r="2.8" fill="none" stroke="currentColor" strokeWidth="1.4" /><path d="M2.8 14c.6-2.8 2.7-4.3 5.2-4.3s4.6 1.5 5.2 4.3" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" /></>,
  diff: <path d="M4 2v7M1 5.5h6M9 12.5h6" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />,
  steps: <path d="M2 3.5h1M2 8h1M2 12.5h1M6 3.5h8M6 8h8M6 12.5h5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />,
  msg: <path d="M2 3h12v8H6l-3 2.5V11H2z" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" />,
  sun: <><circle cx="8" cy="8" r="3" fill="none" stroke="currentColor" strokeWidth="1.4" /><path d="M8 1v1.6M8 13.4V15M1 8h1.6M13.4 8H15M3 3l1.1 1.1M11.9 11.9L13 13M3 13l1.1-1.1M11.9 4.1L13 3" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" /></>,
  moon: <path d="M13.5 9.8A5.8 5.8 0 0 1 6.2 2.5a5.8 5.8 0 1 0 7.3 7.3z" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" />,
  help: <><circle cx="8" cy="8" r="6.6" fill="none" stroke="currentColor" strokeWidth="1.4" /><path d="M6.2 6.2a1.9 1.9 0 1 1 2.6 1.8c-.5.2-.8.6-.8 1.1v.4" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" /><circle cx="8" cy="11.6" r=".8" fill="currentColor" /></>,
  back: <path d="M10 3L5 8l5 5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />,
  x: <path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />,
  dot: <circle cx="8" cy="8" r="3.2" fill="currentColor" />,
  box: <rect x="2.5" y="2.5" width="11" height="11" rx="3" fill="none" stroke="currentColor" strokeWidth="1.4" />,
  boxed: <><rect x="2.5" y="2.5" width="11" height="11" rx="3" fill="currentColor" /><path d="M5.2 8.1l1.9 1.9 3.7-3.9" fill="none" stroke="var(--bg)" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></>,
  'needs you': <><circle cx="8" cy="8" r="6.8" fill="currentColor" /><path d="M8 4.4v4.4" stroke="var(--bg)" strokeWidth="1.8" strokeLinecap="round" /><circle cx="8" cy="11.4" r="1.05" fill="var(--bg)" /></>,
  'all met': <><circle cx="8" cy="8" r="6.6" fill="none" stroke="currentColor" strokeWidth="1.4" /><path d="M5.2 8.2l1.9 1.9 3.8-4" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></>,
  checking: <><circle cx="8" cy="8" r="6" fill="none" stroke="currentColor" strokeOpacity=".25" strokeWidth="1.6" /><path className="spin" d="M8 2a6 6 0 0 1 6 6" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" /></>,
  thumb: <path d="M5.2 7.2L7.6 2.4c1 0 1.7.8 1.5 1.8L8.7 6.4h3.6c.9 0 1.5.8 1.3 1.6l-1 4.6c-.2.6-.7 1-1.3 1H5.2zM2.2 7.2h3v6.4h-3z" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinejoin="round" />,
  more: <><circle cx="3.5" cy="8" r="1.3" fill="currentColor" /><circle cx="8" cy="8" r="1.3" fill="currentColor" /><circle cx="12.5" cy="8" r="1.3" fill="currentColor" /></>,
  caret: <path d="M4.5 6.5L8 10l3.5-3.5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />,
  gap: <><circle cx="8" cy="8" r="6.3" fill="none" stroke="currentColor" strokeWidth="1.4" /><path d="M3.6 12.4l8.8-8.8" stroke="currentColor" strokeWidth="1.4" /></>,
};
/** Status and label colour: red for not met / contradicted, amber for not shown / exists but not tested, ink otherwise. */
export const TONE: Record<string, string> = { 'needs you': 'c-amber', checking: 'c-muted', 'not met': 'c-red', 'not shown': 'c-amber', contradicted: 'c-red', 'exists but not tested': 'c-amber', "couldn't check": 'c-muted', checked: 'c-muted' };
export function Glyph({ k, cls = '', label }: { k: string; cls?: string; label?: string }) {
  return (
    <svg className={`i ${cls}`} viewBox="0 0 16 16" {...(label ? { role: 'img', 'aria-label': label } : { 'aria-hidden': true })}>
      {label && <title>{label}</title>}{P[k]}
    </svg>
  );
}
export const Chev = () => <Glyph k="chev" cls="chev s" />;

/** A run's one state: the mark, its word and how many things wait for the user. The run list and the brief share it.
 *  The count chip and the mark's tooltip say what waits ("1 question from the agent"). */
export function StateMark({ state, waiting, waits = '', word = true }: { state: RunState; waiting: number; waits?: string; word?: boolean }) {
  const L = W.page.run_list;
  return (
    <span className={`state ${TONE[state] ?? ''}`} data-state={state} title={[L.state_tip[state], waits && fmt(L.waits_title, { waits })].filter(Boolean).join(' ')}>
      <Glyph k={state} cls="big" label={word ? undefined : L.state[state]} />
      {word && <span className="state-w">{L.state[state]}</span>}
      {waiting > 0 && <span className="count-chip" title={waits} aria-label={waits} role="img"><span aria-hidden="true">{waiting}</span></span>}
    </span>
  );
}
