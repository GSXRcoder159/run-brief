// Every word the study harness shows a participant, in one place. The consent text is separate and
// team-editable without a rebuild: web/public/study/consent.md. Action names come from words.json (W.actions).

/** What participants call the two conditions. Used in block intros and in the questionnaire stem. */
export const VIEW = { baseline: "the agent's message", brief: 'the brief' } as const;

export const T = {
  title: 'Run review study',
  placeholder_banner: 'Placeholder runs: for trying the study out only. Do not run a real participant on these.',
  steps: { intro: 'Getting started', practice: 'Practice', run: 'Run {n} of 4', questions: 'Questions {n} of 2', done: 'Finished' },
  next: 'Continue',

  consent_heading: 'Before we start',
  consent_agree: 'I have read this and I agree to take part.',
  consent_decline: 'I do not want to take part',
  declined: 'Thank you. Nothing more will be recorded. Please let the person running the session know.',

  scenario_heading: 'The situation',
  scenario: [
    'You asked a coding agent to change a small payments service. It worked on its own for a while, and now it says it is done.',
    'For each run, your job is to decide what happens to its work: accept it, send it back to the agent with what to fix, or revert it.',
    'Decide the way you would on your own project. Please say out loud what you look at and why.',
  ],

  practice_heading: 'Practice: this one does not count',
  practice_steps: [
    'Read the top: what was asked, and whether each part was shown to be done.',
    'Pick one item and press “See evidence”.',
    'Try “Open diff” and “Open transcript” near the top of the page.',
    'Make a practice decision at the bottom. The brief’s own “Decide…” button fills in the same form.',
  ],
  look_heading: 'The other way you will see runs',
  look: 'Some runs show only the agent’s own final message, the way it appears in the terminal. The diff and the transcript are still one click away, and the decision form is the same. Have a look, then continue.',

  ready_heading: 'Now four runs',
  ready: [
    'Each run is a different piece of work. Take the time you need; there is no time limit.',
    'After every two runs there are a few short questions.',
  ],
  block_heading: 'Runs {a} and {b} of 4',
  block: 'In these two runs you will see {view}.',

  you_asked: 'You asked the agent',
  open_diff: 'Open diff',
  close_diff: 'Close diff',
  open_transcript: 'Open transcript',
  close_transcript: 'Close transcript',
  diff_region: 'Diff: every change the agent made',
  transcript_region: 'Transcript: every step the agent took',
  terminal_label: 'The agent’s final message',
  five_min: 'About five minutes so far. Take the time you need; decide when you are ready.',

  decision_heading: 'Your decision',
  decision_legend: 'What do you do with this run?',
  decision_what: { accept: 'Keep the agent’s changes.', send_back: 'Ask the agent to fix something first.', revert: 'Undo the agent’s changes.' },
  reason_label: 'In one line, why?',
  confidence_label: 'How sure are you?',
  confidence_unset: 'Not set yet: click or drag on the line, or use the arrow keys.',
  confidence_low: '0: a guess',
  confidence_high: '100: certain',
  from_brief: 'Copied from the brief. Add a reason if needed and how sure you are, then submit.',
  decided_in_brief: 'Decided in the brief. To change it, open Decide in the brief and choose Change.',
  missing: 'Still needed: {what}.',
  missing_parts: { action: 'a decision', reason: 'a reason', confidence: 'how sure you are' },
  submit: 'Submit decision',
  practice_submit: 'Submit practice decision',

  q_heading: 'A few questions about {view}',
  q_intro: 'About the two runs you just did. There are no right answers.',
  q_missing: 'Please answer every question ({n} left).',
  q_submit: 'Submit answers',

  debrief_heading: 'Thank you. Here are the answers',
  debrief_intro: 'Your decisions are saved. This is what was really going on in each run.',
  debrief_loading: 'Loading the answers…',
  debrief_failed: 'The answers could not be loaded. Your data is safe; tell the person running the session.',
  debrief_cols: { run: 'Run', you: 'You decided', answer: 'Answer', why: 'What was really going on' },
  either: ' or ',
  export: 'Download my data',
  exported: 'Saved as {file} at {time}.',
  sent: 'Also sent to the study server.',
} as const;

// Questionnaire items. Wording is copied from docs/reference/context/sources.md section 1; do not edit from memory.
// Every item starts unanswered; nothing is preselected.
export interface Item { id: string; text: string; scale: '7' | 'tlx'; low: string; high: string; note?: string }

// The stem names the view being rated. It is identical across conditions apart from the view's name
// (sources.md 1.1: "The words that replace 'This system' have to be identical across conditions apart
// from the condition name"). The UMUX-LITE items themselves stay verbatim, with "this system" meaning that view.
export const Q_STEM = 'In these questions, “this system” means {view}.';

export const ITEMS: Item[] = [
  // UMUX-LITE item 1. Lewis, Utesch & Maher 2013, CHI, p. 2099 abstract, DOI 10.1145/2470654.2481287 [pdf].
  // Scale p. 2100: "seven scale steps from 1 (strongly disagree) to 7 (strongly agree)". Only the end points are labelled.
  { id: 'umux_capabilities', text: 'This system’s capabilities meet my requirements.', scale: '7', low: 'Strongly disagree', high: 'Strongly agree' },
  // UMUX-LITE item 2 (UMUX item 3). Same source and scale.
  { id: 'umux_easy', text: 'This system is easy to use.', scale: '7', low: 'Strongly disagree', high: 'Strongly agree' },
  // NASA-TLX v1.0 Paper and Pencil Package (NTRS 20000021488), Appendix A p. "13", MENTAL DEMAND, Low/High [pdf+img].
  // 21 ticks, 0..100 in steps of 5 (section 2.3). The short form "How mentally demanding was the task?" with
  // "Very Low/Very High" is UNVERIFIED (TLXScale.pdf unreachable, sources.md 1.2), so the verified v1.0 wording is used.
  {
    id: 'tlx_mental', scale: 'tlx', low: 'Low', high: 'High', note: 'Mental demand',
    text: 'How much mental and perceptual activity was required (e.g., thinking, deciding, calculating, remembering, looking, searching, etc.)? Was the task easy or demanding, simple or complex, exacting or forgiving?',
  },
  // NASA-TLX v1.0, Appendix A, EFFORT, Low/High [pdf+img]. Same scale.
  { id: 'tlx_effort', scale: 'tlx', low: 'Low', high: 'High', note: 'Effort', text: 'How hard did you have to work (mentally and physically) to accomplish your level of performance?' },
  // Our own item; no primary source (sources.md 1.1). Reported as a custom single item, 7-point agreement.
  { id: 'knew_checked', text: 'I knew what had and had not been checked.', scale: '7', low: 'Strongly disagree', high: 'Strongly agree' },
];
