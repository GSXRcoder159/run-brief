// Requirement status from item labels plus the user's actions. Pure; no I/O.
// ARCHITECTURE section 4. Item labels themselves are set by runbrief/labels.py from evidence;
// this file only applies user actions on top and recomputes requirement status and counts.
// Shared cases: tests/fixtures/labels/cases.json (the Python port is tested against the same file).

export type Label = 'contradicted' | 'checked' | 'exists but not tested' | "couldn't check";
export type Status = 'met' | 'not shown' | 'not met';
export type StatusRule =
  | 'contradicted_item'
  | 'overridden_contradiction'
  | 'unconfirmed_judgement'
  | 'checked_item'
  | 'no_checked_item';

export const LABELS: Label[] = ['contradicted', "couldn't check", 'exists but not tested', 'checked'];
export const STATUSES: Status[] = ['not met', 'not shown', 'met'];

export interface LabelItem {
  id: string;
  speaker: string; // 'agent' | 'checker' | 'second opinion'
  label: Label;
  requirement_ids: string[];
  label_rule?: string;
  judgement?: { needs_confirmation: boolean } | null;
}

// Answers to a judgement: an intent item ("did the request ask for this?") or a failing reproducer
// ("does this matter for what you asked?"). One releases the item, the other makes it stand as contradicted.
export type JudgementAnswer = 'asked' | 'not_asked' | 'matters' | 'does_not_matter';
const RELEASE: readonly string[] = ['asked', 'does_not_matter'];
const STAND: readonly string[] = ['not_asked', 'matters'];

export interface UserActions {
  dismissed?: Record<string, string>; // item id -> reason
  wrong?: string[]; // item ids marked as wrong
  judgements?: Record<string, JudgementAnswer>; // items whose judgement needs the user's answer
}

export interface LabelResult {
  labels: Record<string, Label>; // effective label per item
  resolved: string[]; // items the user dismissed, marked wrong, or released with an answer
  statuses: Record<string, Status>;
  status_rules: Record<string, StatusRule>;
  counts: { labels: Record<Label, number>; statuses: Record<Status, number> };
  needs_you: string[]; // open items in priority order
}

const COUNT_ONLY = 'suite_count_matches';
const needsAnswer = (it: LabelItem) => !!it.judgement?.needs_confirmation;

export function compute(requirementIds: string[], items: LabelItem[], actions: UserActions = {}): LabelResult {
  // A dismissal needs a reason.
  const dismissed = Object.entries(actions.dismissed ?? {}).filter(([, r]) => typeof r === 'string' && r.trim() !== '');
  const dismissedIds = new Set(dismissed.map(([id]) => id));
  const wrong = new Set(actions.wrong ?? []);
  const judged = actions.judgements ?? {};
  const answer = (it: LabelItem): string | undefined => (needsAnswer(it) ? judged[it.id] : undefined);

  const labels: Record<string, Label> = {};
  const setAside = new Set<string>(); // dismissed or marked wrong
  const resolved = new Set<string>();
  for (const it of items) {
    // "It did not" / "It matters": the item stands as contradicted.
    labels[it.id] = STAND.includes(answer(it) ?? '') ? 'contradicted' : it.label;
    if (dismissedIds.has(it.id) || wrong.has(it.id)) setAside.add(it.id);
    if (setAside.has(it.id) || RELEASE.includes(answer(it) ?? '')) resolved.add(it.id);
  }
  const open = (it: LabelItem) => !resolved.has(it.id);
  const unconfirmed = (it: LabelItem) => needsAnswer(it) && !RELEASE.includes(answer(it) ?? '') && !STAND.includes(answer(it) ?? '');

  const statuses: Record<string, Status> = {};
  const status_rules: Record<string, StatusRule> = {};
  for (const r of requirementIds) {
    const under = items.filter((it) => it.requirement_ids.includes(r));
    let rule: StatusRule;
    if (under.some((it) => open(it) && !unconfirmed(it) && labels[it.id] === 'contradicted')) rule = 'contradicted_item';
    // Setting a contradiction aside never lifts a part to met.
    else if (under.some((it) => setAside.has(it.id) && labels[it.id] === 'contradicted')) rule = 'overridden_contradiction';
    else if (under.some(unconfirmed)) rule = 'unconfirmed_judgement';
    // A claim checked only by a whole-suite test count (label_rule suite_count_matches) never makes a part met.
    else if (under.some((it) => open(it) && labels[it.id] === 'checked' && it.label_rule !== COUNT_ONLY)) rule = 'checked_item';
    else rule = 'no_checked_item';
    status_rules[r] = rule;
    statuses[r] = rule === 'contradicted_item' ? 'not met' : rule === 'checked_item' ? 'met' : 'not shown';
  }

  const counts = {
    labels: Object.fromEntries(LABELS.map((l) => [l, 0])) as Record<Label, number>,
    statuses: Object.fromEntries(STATUSES.map((s) => [s, 0])) as Record<Status, number>,
  };
  for (const it of items) if (open(it)) counts.labels[labels[it.id]]++;
  for (const r of requirementIds) counts.statuses[statuses[r]]++;

  // Priority: contradicted, unconfirmed judgement, second opinion, couldn't check, exists but not tested.
  const rank = (it: LabelItem) =>
    labels[it.id] === 'contradicted' ? 0
    : unconfirmed(it) ? 1
    : it.speaker === 'second opinion' ? 2
    : labels[it.id] === "couldn't check" ? 3
    : labels[it.id] === 'exists but not tested' ? 4
    : 9;
  const needs_you = items
    .map((it, i) => ({ it, i, r: rank(it) }))
    .filter(({ it, r }) => open(it) && r < 9)
    .sort((a, b) => a.r - b.r || a.i - b.i)
    .map(({ it }) => it.id);

  return { labels, resolved: items.filter((it) => resolved.has(it.id)).map((it) => it.id), statuses, status_rules, counts, needs_you };
}
