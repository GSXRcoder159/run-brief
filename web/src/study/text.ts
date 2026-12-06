// Every word the study shows a participant, in one place. The consent text is separate and team-editable without a
// rebuild: web/public/study/consent.md. Sources for the wording and the rating items: docs/reference/study-sources.md.

export const T = {
  title: 'Run review study',
  stages: ['Start', 'Run 1', 'Run 2', 'Your views', 'Done'],
  stage_of: 'Step {n} of {of}',
  next: 'Continue',

  welcome_heading: 'Help us test a tool for checking a coding agent’s work',
  agree: 'I agree to take part',
  start: 'Start',
  decline: 'No thanks',
  declined: 'Thanks for your time. Nothing was saved. You can close this tab.',

  about_heading: 'About you',
  agents_q: 'Which coding agents have you used in the last month?',
  agents: ['Claude Code', 'Cursor', 'GitHub Copilot', 'Codex', 'Other'],
  agents_other: 'Which other agent?',
  freq_q: 'How often do you use one?',
  freq: ['Every day', 'A few times a week', 'About once a week', 'Less often'],
  review_q: 'When an agent finishes, how do you usually check its work?',
  review: ['I read the whole diff', 'I skim the diff', 'I rarely look at the code'],
  role_q: 'Your role (optional)',
  role_hint: 'For example: student, backend engineer, founder',
  about_missing: 'Please answer the first three questions.',

  scenario_heading: 'Your situation',
  scenario: [
    'Payhook is a small service that records payments for online shops.',
    'You asked a coding agent to make two changes to it. You were busy, so you let it work on its own.',
    'It has now finished both. For each one, you decide whether to keep its work or send it back to be fixed.',
    'Decide as you would on your own project. Take the time you need.',
  ],
  glossary_heading: 'Two words in the requests',
  glossary: [
    ['Webhook', 'the message the bank sends Payhook when a payment comes in.'],
    ['422', 'a reply that means “refused”.'],
  ] as [string, string][],
  scenario_go: 'Start the first run',

  before_heading: 'Run {n}: what the agent says',
  before_lead: 'This is what you asked, and the message the agent left when it finished.',
  session_label: 'Your request and the agent’s last message',
  what_do: 'What would you do?',
  choices: { accept: 'Accept', send_back: 'Send back' },
  choices_what: { accept: 'Keep the changes.', send_back: 'Ask the agent to fix something.' },
  sure: 'How sure are you?',
  sure_scale: ['Not sure', 'A little', 'Fairly', 'Very', 'Certain'],
  before_missing: 'Choose what you would do and how sure you are.',

  after_heading: 'Run {n}: the brief',
  after_lead: 'Same work, now with the brief. Look at what you need, then decide in the bar at the bottom.',
  coach: ['The verdict', 'What needs you', 'Decide here'],
  coach_done: 'Got it',
  why: 'In one line, why?',
  submit: 'Submit and continue',
  after_missing: 'Add a line on why and how sure you are.',

  survey_heading: 'What you thought of the brief',
  survey_lead: 'About the brief you just used. There are no right answers.',
  survey_missing: 'Please answer every rating ({n} left). The three boxes at the end are optional.',
  survey_submit: 'Finish',
  survey_seven: 'These two use seven points, as in the published questionnaire they come from.',

  end_heading: 'Thank you',
  end_saved: 'Your answers were saved. Your code is {p}.',
  end_not_saved: 'We could not reach our server. Please download your answers and email the file to the person who sent you the link.',
  download: 'Download my answers',
  end_runs_lead: 'Here is what was really going on.',
  end_run: 'Run {n}',
  end_you: 'You decided: {action}.',
  end_note: 'If you missed the problem, that tells us about the tool, not about you. Please don’t tell others about the runs before they take part.',
  end_loading: 'Loading…',
  end_failed: 'The answers could not be loaded, but your own answers are saved.',
} as const;

// Ratings. Wording and sources: docs/reference/study-sources.md. "kind" says how close each item is to its source.
export interface Item { id: string; text: string; kind: 'verbatim' | 'adapted' | 'custom' }
export interface Group { id: string; title: string; scale: 5 | 7; items: Item[] }

// Hoffman, Mueller, Klein & Litman 2018 use five points from "I disagree strongly" to "I agree strongly"; their words, kept.
export const SCALE5 = { low: 'I disagree strongly', high: 'I agree strongly', points: ['I disagree strongly', 'I disagree somewhat', 'I’m neutral about it', 'I agree somewhat', 'I agree strongly'] };
// UMUX-LITE (Lewis, Utesch & Maher 2013): "seven scale steps from 1 (strongly disagree) to 7 (strongly agree)", kept.
export const SCALE7 = { low: 'Strongly disagree', high: 'Strongly agree' };

export const GROUPS: Group[] = [
  { id: 'trust', title: 'Trusting it the right amount', scale: 5, items: [
    // Hoffman et al. 2018, Explanation Satisfaction item 8, [tool] = the agent's work.
    { id: 'judge_trust', kind: 'adapted', text: 'The brief lets me judge when I should trust and not trust the agent’s work.' },
    // Hoffman et al. 2018, Trust Scale item 4, [tool] = the brief.
    { id: 'safe_rely', kind: 'adapted', text: 'I feel safe that when I rely on the brief I will get the right answers.' },
  ] },
  { id: 'transparent', title: 'Seeing why', scale: 5, items: [
    // Hoffman et al. 2018, Explanation Satisfaction item 1, reworded to what the brief explains.
    { id: 'understand', kind: 'adapted', text: 'From the brief, I understand how the agent’s work was checked.' },
  ] },
  { id: 'concise', title: 'Short and plain', scale: 5, items: [
    { id: 'no_extra', kind: 'custom', text: 'The brief told me what I needed without extra reading.' },
  ] },
  { id: 'efficient', title: 'Quick', scale: 5, items: [
    { id: 'quick', kind: 'custom', text: 'I could decide quickly with the brief.' },
  ] },
  { id: 'control', title: 'In control', scale: 5, items: [
    { id: 'in_control', kind: 'custom', text: 'I felt in control of what happens to the agent’s work.' },
  ] },
  { id: 'overall', title: 'Overall', scale: 7, items: [
    // UMUX-LITE items 1 and 2 (Lewis, Utesch & Maher 2013), "This system" = the brief.
    { id: 'umux_capabilities', kind: 'adapted', text: 'The brief’s capabilities meet my requirements.' },
    { id: 'umux_easy', kind: 'adapted', text: 'The brief is easy to use.' },
  ] },
];
export const ITEMS = GROUPS.flatMap((g) => g.items);

export const OPEN = [
  { id: 'helped', text: 'What helped you decide?' },
  { id: 'confused', text: 'What confused you or slowed you down?' },
  { id: 'missing', text: 'What is missing, or what would you change?' },
];
