// The study harness gate: simulated participants through all eight counterbalance cells, no ground truth
// before the last decision, reload resumes, axe on every screen, one keyboard-only session.
// Writes the eight simulated exports to web/e2e/out/simulated/ and the screenshots to web/e2e/out/screenshots/study/ (both ignored by git; copy the exports to study/simulated/ to refresh the analysis fixture).
// Run `npm run build` in web/ first: the tests hit the static build.
import { expect, test, type Page } from '@playwright/test';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { axe, tabTo, more } from './helpers';

const ROOT = path.join(import.meta.dirname, '..', '..');
const read = (p: string) => JSON.parse(fs.readFileSync(path.join(ROOT, p), 'utf8'));
const TABLE: { participants: Record<string, number>; cells: Record<string, { slot: string; condition: string }[]> } = read('web/public/study/counterbalance.json');
const ANSWERS: string[] = Object.values(read('web/public/study/debrief.json').slots as Record<string, { problem: string }>).map((s) => s.problem);
const SHOTS = path.join(import.meta.dirname, 'out', 'screenshots', 'study');
const SIM = path.join(import.meta.dirname, 'out', 'simulated');
const SCRATCH = fs.mkdtempSync(path.join(os.tmpdir(), 'runbrief-study-'));
fs.mkdirSync(SHOTS, { recursive: true });
fs.mkdirSync(SIM, { recursive: true });

type Opts = { check?: boolean; shots?: boolean };
const shot = async (page: Page, name: string, on?: boolean) => { if (on) await page.screenshot({ path: path.join(SHOTS, `${name}.png`), fullPage: true }); };
const cont = (page: Page) => page.getByRole('button', { name: 'Continue', exact: true }).click();
const stored = (page: Page, p: string) => page.evaluate((k) => JSON.parse(localStorage.getItem(k) ?? 'null'), `runbrief:study:${p}`);

/** Nothing the debrief says may be on the page or requested before the debrief. */
async function noAnswers(page: Page, requests: string[]) {
  const html = await page.content();
  for (const a of ANSWERS) expect(html.includes(a), 'answer text in the DOM before the debrief').toBe(false);
  expect(requests.filter((u) => u.includes('debrief')), 'debrief requested before the last decision').toEqual([]);
}

async function waitPaint(page: Page, p: string, run: (s: any) => any) {
  await expect.poll(async () => run(await stored(page, p))?.first_paint_at ?? null).not.toBeNull();
}

async function decideRun(page: Page, action: 'accept' | 'send_back' | 'revert', viaBrief: boolean, reason: string, conf: number) {
  const form = page.locator('.s-decide');
  if (viaBrief) {
    const panel = page.locator('.decide');
    await page.locator('#bar-revert').click();
    await panel.getByRole('button', { name: 'Revert the files' }).click();
    await expect(form.getByText('Copied from the brief')).toBeVisible();
    await expect(form.getByRole('radio', { name: /^Revert/ })).toBeChecked();
    // One decision per run (review): the form mirrors the brief's and cannot hold a second, different one.
    await expect(form.getByRole('radio', { name: /^Accept/ })).toBeDisabled();
    await expect(form.getByText('Decided in the brief.')).toBeVisible();
    // Changing the decision in the brief changes the form with it.
    await panel.getByRole('button', { name: 'Change', exact: true }).click();
    await page.locator('#bar-send_back').click();
    await panel.getByLabel('The message the agent will get').fill('Please fix the double confirmation.');
    await panel.getByRole('button', { name: 'Send back to the agent' }).click();
    await expect(form.getByRole('radio', { name: /^Send back/ })).toBeChecked();
    await panel.getByRole('button', { name: 'Change', exact: true }).click();
    await page.locator('#bar-revert').click();
    await panel.getByRole('button', { name: 'Revert the files' }).click();
    await expect(form.getByRole('radio', { name: /^Revert/ })).toBeChecked();
  } else {
    await form.getByRole('radio', { name: new RegExp(`^${{ accept: 'Accept', send_back: 'Send back', revert: 'Revert' }[action]}`) }).check();
  }
  await form.getByLabel('In one line, why?').fill(reason);
  const box = (await form.locator('#s-conf').boundingBox())!;
  await form.locator('#s-conf').click({ position: { x: Math.max(1, box.width * conf / 100), y: box.height / 2 } });
}

async function questionnaire(page: Page, picks: number[]) {
  const sets = page.locator('fieldset.s-q');
  await expect(sets).toHaveCount(5);
  for (let i = 0; i < 5; i++) await sets.nth(i).locator('input[type=radio]').nth(picks[i]).check();
}

/** A scripted participant through one whole session; returns the parsed export. */
async function simulate(page: Page, p: string, o: Opts = {}) {
  await page.addInitScript(() => { (window as any).__RUNBRIEF_SIMULATED__ = true; });
  const requests: string[] = [];
  page.on('request', (r) => requests.push(r.url()));
  const check = async (name: string) => { if (o.check) await axe(page); await shot(page, name, o.shots); };

  await page.goto(`./#/study?p=${p}`);
  await expect(page.getByRole('heading', { name: 'Before we start' })).toBeVisible();
  await expect(page.locator('.s-consent')).toContainText('Taking part');
  await check('01-consent');
  await page.getByLabel('I have read this and I agree to take part.').check();
  await cont(page);
  await expect(page.getByRole('heading', { name: 'The situation' })).toBeVisible();
  await check('02-scenario');
  await cont(page);

  await expect(page.getByRole('heading', { name: 'Practice: this one does not count' })).toBeVisible();
  await waitPaint(page, p, (s) => s.practice[0]);
  // the seven words (three statuses, four labels) and the speakers are defined, open, on the practice brief
  const legend = page.locator('.legend.is-inline');
  await expect(legend).toBeVisible();
  await expect(legend.locator('dl').nth(0).locator('dd')).toHaveCount(3);
  await expect(legend.locator('dl').nth(1).locator('dd')).toHaveCount(4);
  await check('03-practice-brief');
  if (o.shots) {
    await page.getByRole('button', { name: 'Open diff' }).first().click();
    // Evidence opens in place: the first card's, or the first row of the first fold when there is no card.
    if (await page.locator('.s-run [id^=card-ev-]').count()) await page.locator('.s-run [id^=card-ev-]').first().click();
    else { await page.locator('.s-run .fold-h').first().click(); await page.locator('.s-run .ri-h').first().click(); }
    await check('03b-practice-diff-and-evidence-open');
    await page.getByRole('button', { name: 'Open transcript' }).first().click();
    await check('03c-practice-transcript-open');
    await page.getByRole('button', { name: 'Close transcript' }).click();
    await page.locator('.s-decide').getByRole('button', { name: 'Submit practice decision' }).click();
    await check('03d-practice-missing-fields');
  }
  await decideRun(page, 'accept', false, 'Practice: looks fine to me', 60);
  await check('03e-practice-decision-filled');
  await page.getByRole('button', { name: 'Submit practice decision' }).click();

  await expect(page.getByRole('heading', { name: 'The other way you will see runs' })).toBeVisible();
  await expect(page.locator('.term')).toBeVisible();
  await waitPaint(page, p, (s) => s.practice[1]);
  await check('04-practice-message-view');
  await cont(page);
  await expect(page.getByRole('heading', { name: 'Now four runs' })).toBeVisible();
  await check('05-ready');
  await cont(page);

  const cell = (await stored(page, p)).cell as number;
  const order = TABLE.cells[String(cell)];
  for (let i = 0; i < 4; i++) {
    if (i % 2 === 0) {
      await expect(page.getByRole('heading', { name: `Runs ${i + 1} and ${i + 2} of 4` })).toBeVisible();
      await expect(page.locator('.s-big')).toContainText(order[i].condition === 'brief' ? 'the brief' : "the agent's message");
      await check(`06-block-${i / 2 + 1}`);
      await cont(page);
    }
    await expect(page.locator('.s-progress')).toContainText(`Run ${i + 1} of 4`);
    await waitPaint(page, p, (s) => s.runs[i]);
    // The condition on screen is the table's, and the slot name never reaches the page.
    if (order[i].condition === 'brief') { await expect(page.locator('main.brief')).toBeVisible(); await expect(page.locator('.term')).toHaveCount(0); }
    else { await expect(page.locator('.term')).toBeVisible(); await expect(page.locator('main.brief')).toHaveCount(0); }
    expect(await page.title()).not.toMatch(/[XS][12]/);
    expect(page.url()).not.toMatch(/[XS][12]/);
    await noAnswers(page, requests);
    await check(`07-run-${i + 1}-${order[i].condition}`);
    // Cells 1 and 2 together show every stimulus in both conditions: one full-page shot of each (file name only).
    if (p === 'P01' || p === 'P02') await shot(page, `stimulus-${order[i].slot}-${order[i].condition}`, true);
    const faulty = order[i].slot.startsWith('X');
    // Scripted: sound runs accepted; faulty runs sent back, reverted through the brief's own Decide, or (cell 3, X2) accepted.
    const viaBrief = faulty && order[i].condition === 'brief';
    const action = !faulty || (cell === 3 && order[i].slot === 'X2') ? 'accept' : viaBrief ? 'revert' : 'send_back';
    await page.getByRole('button', { name: 'Open diff' }).first().click();
    await page.getByRole('button', { name: 'Close diff' }).click();
    await decideRun(page, action, viaBrief, `simulated ${action} on run ${i + 1}`, 40 + i * 15);
    if (i === 0 || viaBrief) await check(`07b-run-${i + 1}-decision-filled`);
    await page.getByRole('button', { name: 'Submit decision' }).click();
    if (i % 2 === 1) {
      const view = order[i].condition === 'brief' ? 'the brief' : "the agent's message";
      await expect(page.getByRole('heading', { name: `A few questions about ${view}` })).toBeVisible();
      await noAnswers(page, requests);
      await check(`08-questions-${(i + 1) / 2}`);
      await questionnaire(page, [cell % 7, 6, 10, 12, 3].map((x, k) => (k === 2 || k === 3 ? (x + i) % 21 : (x + i) % 7)));
      if (i === 3) await noAnswers(page, requests);
      const dl = i === 3 ? page.waitForEvent('download') : null;
      await page.getByRole('button', { name: 'Submit answers' }).click();
      if (dl) {
        const d = await dl;
        await d.saveAs(path.join(SCRATCH, d.suggestedFilename()));
        fs.copyFileSync(path.join(SCRATCH, d.suggestedFilename()), path.join(SIM, d.suggestedFilename()));
        await expect(page.getByRole('heading', { name: 'Thank you. Here are the answers' })).toBeVisible();
        await expect(page.locator('.s-debrief li')).toHaveCount(4);
        expect(requests.filter((u) => u.includes('debrief.json')).length).toBeGreaterThan(0);
        await check('09-debrief');
        return JSON.parse(fs.readFileSync(path.join(SCRATCH, d.suggestedFilename()), 'utf8'));
      }
    }
  }
  throw new Error('never reached the debrief');
}

function checkExport(x: any, p: string) {
  expect(x.schema).toBe('runbrief-study/1');
  expect(x.simulated).toBe(true);
  expect(x.participant).toBe(p);
  expect(x.cell).toBe(TABLE.participants[p] ?? x.cell);
  expect(x.consent.agreed).toBe(true);
  expect(x.finished_at).toEqual(expect.any(Number));
  expect(x.runs.map((r: any) => ({ slot: r.slot, condition: r.condition }))).toEqual(TABLE.cells[String(x.cell)]);
  for (const r of [...x.runs, x.practice[0]]) {
    expect(['accept', 'send_back', 'revert']).toContain(r.form.action);
    expect(r.form.reason.trim()).not.toBe('');
    expect(r.form.confidence).toEqual(expect.any(Number));
    for (const k of ['first_paint_at', 'submitted_at', 'time_to_decision_ms', 'wall_ms']) expect(r[k], k).toEqual(expect.any(Number));
    expect(r.time_to_decision_ms).toBeGreaterThan(0);
    expect(r.time_to_decision_ms).toBeLessThanOrEqual(r.wall_ms);
    const types = r.events.map((e: any) => e.type);
    for (const t of ['first_paint', 'form_action', 'form_reason', 'form_confidence', 'decision_submitted']) expect(types, t).toContain(t);
    for (const e of r.events) { expect(e.t).toEqual(expect.any(Number)); expect(e.at).toEqual(expect.any(Number)); }
  }
  for (const r of x.runs) expect(r.events.map((e: any) => e.type)).toEqual(expect.arrayContaining(['diff_opened', 'diff_closed']));
  for (const r of x.runs.filter((r: any) => r.condition === 'brief' && r.slot.startsWith('X'))) {
    expect(r.brief_decision.action).toBe('revert');
    expect(r.events.some((e: any) => e.source === 'brief' && e.type === 'decide_opened')).toBe(true);
  }
  for (const q of x.questionnaires) {
    expect(Object.keys(q.answers).sort()).toEqual(['knew_checked', 'tlx_effort', 'tlx_mental', 'umux_capabilities', 'umux_easy']);
    for (const [k, v] of Object.entries(q.answers)) {
      expect(v, k).toEqual(expect.any(Number));
      if (k.startsWith('tlx')) expect((v as number) % 5).toBe(0); else expect(v as number).toBeGreaterThanOrEqual(1);
    }
    expect(q.submitted_at).toEqual(expect.any(Number));
  }
  expect(x.questionnaires.map((q: any) => q.condition)).toEqual([x.runs[0].condition, x.runs[2].condition]);
}

for (const p of Object.keys(TABLE.participants)) {
  test(`simulated participant ${p} (cell ${TABLE.participants[p]}): order, conditions, fields, no early answers`, async ({ page }) => {
    const x = await simulate(page, p, p === 'P01' ? { check: true, shots: true } : {});
    checkExport(x, p);
  });
}

test('the answers are in no bundle, stimulus or index file', () => {
  const files = [
    ...fs.readdirSync(path.join(ROOT, 'web/dist/assets')).filter((f) => f.endsWith('.js')).map((f) => path.join(ROOT, 'web/dist/assets', f)),
    path.join(ROOT, 'web/dist/index.html'), path.join(ROOT, 'web/public/study/stimuli.json'), path.join(ROOT, 'web/public/study/counterbalance.json'),
    ...fs.readdirSync(path.join(ROOT, 'web/public/study/stimuli')).flatMap((s) => fs.readdirSync(path.join(ROOT, 'web/public/study/stimuli', s)).map((f) => path.join(ROOT, 'web/public/study/stimuli', s, f))),
  ];
  expect(files.filter((f) => f.endsWith('.js')).length).toBeGreaterThan(0);
  for (const f of files) {
    const text = fs.readFileSync(f, 'utf8');
    for (const a of ANSWERS) {
      expect(text.includes(a), `${path.relative(ROOT, f)} contains an answer`).toBe(false);
      expect(text.includes(a.slice(0, 60)), `${path.relative(ROOT, f)} contains the start of an answer`).toBe(false);
    }
  }
});

test('reload mid-run resumes the same run, and time away is not counted', async ({ page }) => {
  const p = 'P04';
  await page.goto(`./#/study?p=${p}`);
  await page.getByLabel('I have read this and I agree to take part.').check();
  await cont(page); await cont(page);
  await decideRun(page, 'accept', false, 'practice', 50);
  await page.getByRole('button', { name: 'Submit practice decision' }).click();
  await cont(page); await cont(page); await cont(page);
  await expect(page.locator('.s-progress')).toContainText('Run 1 of 4');
  await waitPaint(page, p, (s) => s.runs[0]);
  await page.getByRole('button', { name: 'Open transcript' }).first().click();
  await page.locator('.s-decide').getByRole('radio', { name: /^Send back/ }).check();
  // What the participant did on the brief comes back too, from the session store.
  const card = page.locator('main.brief #card-0');
  await card.getByRole('button', { name: 'Send back' }).click();
  await page.locator('#fold-label-couldn-t-check').click();
  const dis = page.locator('main.brief li.ri').first();
  const dismissed = await dis.getAttribute('id');
  await dis.locator('> .ri-h').click();
  await more(dis);
  await dis.getByRole('button', { name: 'Dismiss…' }).click();
  await dis.getByLabel('Reason for dismissing').fill('Seen it before.');
  await dis.getByRole('button', { name: 'Dismiss', exact: true }).click();
  await page.locator('#card-ev-0').click();
  await card.getByRole('button', { name: 'Mark as useful' }).click();
  await page.waitForTimeout(1200);
  const before = (await stored(page, p)).runs[0];

  // Leave for three seconds (as a crashed or closed tab would), then come back with the same link.
  await page.goto('about:blank');
  await page.waitForTimeout(3000);
  await page.goto(`./#/study?p=${p}`);
  await expect(page.locator('.s-progress')).toContainText('Run 1 of 4');
  await expect(page.locator('main.brief')).toBeVisible(); // P04 starts with the brief
  await expect(page.locator('.s-decide').getByRole('radio', { name: /^Send back/ })).toBeChecked();
  await expect(card.getByRole('button', { name: 'Send back' }).first()).toHaveAttribute('aria-pressed', 'true');
  await page.locator('#fold-label-couldn-t-check').click();
  await expect(page.locator(`#${dismissed}`)).toContainText('Dismissed by you: Seen it before.');
  await page.locator('#card-ev-0').click();
  await expect(card.getByRole('button', { name: 'Mark as useful' })).toHaveAttribute('aria-pressed', 'true');
  await expect.poll(async () => (await stored(page, p)).runs[0].events.filter((e: any) => e.type === 'reload').length).toBe(1);
  const after = (await stored(page, p)).runs[0];
  const reload = after.events.find((e: any) => e.type === 'reload');
  expect(reload.away_ms).toBeGreaterThanOrEqual(2900);
  expect(after.events.some((e: any) => e.type === 'page_unloaded')).toBe(true);
  // The clock picks up where it was: the three seconds away are not in the run's time.
  const elapsedBefore = before.active_ms + (Date.now() - before.seg_at) - (Date.now() - before.last_seen);
  expect(reload.t).toBeGreaterThanOrEqual(elapsedBefore - 50);
  expect(reload.t).toBeLessThan(elapsedBefore + 1500);
  expect(after.first_paint_at).toBe(before.first_paint_at);

  await decideRun(page, 'send_back', false, 'checking resume', 70);
  await page.getByRole('button', { name: 'Submit decision' }).click();
  await expect(page.locator('.s-progress')).toContainText('Run 2 of 4');
  const done = (await stored(page, p)).runs[0];
  expect(done.wall_ms - done.time_to_decision_ms).toBeGreaterThanOrEqual(2900);
});

test('five-minute prompt is soft: it appears, nothing is blocked', async ({ page }) => {
  await page.clock.install();
  const p = 'P02';
  await page.goto(`./#/study?p=${p}`);
  await page.getByLabel('I have read this and I agree to take part.').check();
  await cont(page); await cont(page);
  await decideRun(page, 'accept', false, 'practice', 50);
  await page.getByRole('button', { name: 'Submit practice decision' }).click();
  await cont(page); await cont(page); await cont(page);
  await expect(page.locator('.term')).toBeVisible(); // P02 starts with the agent's message
  await page.clock.runFor(1000);
  await waitPaint(page, p, (s) => s.runs[0]);
  await page.clock.runFor(5 * 60_000 + 2000);
  await expect(page.getByText('About five minutes so far')).toBeVisible();
  await axe(page);
  await shot(page, '07c-run-five-minutes', true);
  await decideRun(page, 'accept', false, 'took my time', 90);
  await page.getByRole('button', { name: 'Submit decision' }).click();
  await expect(page.locator('.s-progress')).toContainText('Run 2 of 4');
  expect((await stored(page, p)).runs[0].events.some((e: any) => e.type === 'five_minute_prompt')).toBe(true);
});

test('keyboard only: one full session', async ({ page }) => {
  const p = 'K01';
  await page.goto(`./#/study?p=${p}&cell=5`);
  const focusIs = (sel: string) => new Function('el', `return el && el.matches(${JSON.stringify(sel)})`) as (el: Element) => boolean;
  const press = async (sel: string, key: string) => { await tabTo(page, focusIs(sel)); await page.keyboard.press(key); };
  // Wait for the next screen (the stored step moves on) before tabbing again.
  const step = async () => (await stored(page, p))?.step ?? -1;
  const advancing = async (sel: string) => { const s0 = await step(); await press(sel, 'Enter'); await expect.poll(step).toBe(s0 + 1);
    // Each new screen puts focus on its heading, so tabbing starts at the top of the new screen.
    await expect.poll(() => page.evaluate(() => !!document.activeElement?.hasAttribute('data-screen-head'))).toBe(true);
  };
  const decide = async () => {
    await press('input[name=s-action]', 'Space');
    await press('#s-reason', 'End');
    await page.keyboard.type('keyboard only');
    await press('#s-conf', 'ArrowRight');
    await advancing('.s-decide button[type=submit]');
  };
  const next = () => advancing('.s-actions button.primary-outline, .s-next button');

  await expect(page.getByRole('heading', { name: 'Before we start' })).toBeVisible();
  await expect(page.locator('.s-consent')).toContainText('Taking part');
  await press('.s-check input', 'Space');
  await next();
  await expect(page.getByRole('heading', { name: 'The situation' })).toBeVisible();
  await next();
  await decide();
  await expect(page.getByRole('heading', { name: 'The other way you will see runs' })).toBeVisible();
  await next();
  await expect(page.getByRole('heading', { name: 'Now four runs' })).toBeVisible();
  await next();
  for (let i = 0; i < 4; i++) {
    if (i % 2 === 0) {
      await expect(page.getByRole('heading', { name: `Runs ${i + 1} and ${i + 2} of 4` })).toBeVisible();
      await next();
    }
    await expect(page.locator('.s-progress')).toContainText(`Run ${i + 1} of 4`);
    if (i === 0) { await press('.s-openers button', 'Enter'); await expect(page.locator('.s-viewer')).toBeVisible(); await page.keyboard.press('Enter'); }
    await decide();
    if (i % 2 === 1) {
      for (let k = 0; k < 5; k++) {
        await tabTo(page, focusIs(`fieldset.s-q:nth-of-type(${k + 1}) input`));
        await page.keyboard.press('Space');
        await page.keyboard.press('ArrowRight');
      }
      const dl = i === 3 ? page.waitForEvent('download') : null;
      await advancing('.s-qpage button[type=submit]');
      if (dl) await dl;
    }
  }
  await expect(page.getByRole('heading', { name: 'Thank you. Here are the answers' })).toBeVisible();
  const x = await stored(page, p);
  expect(x.cell_source).toBe('link');
  expect(x.runs.every((r: any) => r.form.action && r.form.reason && r.form.confidence != null && r.submitted_at)).toBe(true);
  expect(x.questionnaires.every((q: any) => Object.values(q.answers).every((v) => v != null))).toBe(true);
});

test('facilitator screens: start, admin list, re-export, reset with typed confirmation', async ({ page }) => {
  await page.goto('./#/study');
  await expect(page.getByRole('heading', { name: 'Start a session' })).toBeVisible();
  await axe(page);
  await shot(page, '00-start', true);
  await page.getByLabel('Participant ID').fill('P07');
  await page.getByRole('button', { name: 'Start or resume' }).click();
  await expect(page.getByRole('heading', { name: 'Before we start' })).toBeVisible();
  await page.goto('./#/study?p=P08');
  await expect(page.getByRole('heading', { name: 'Before we start' })).toBeVisible();
  await page.goto('./#/study?p=nobody');
  await expect(page.getByRole('alert')).toContainText('not in the counterbalance table');
  await shot(page, '00b-unknown-participant', true);

  await page.goto('./#/study/admin');
  await expect(page.getByRole('row')).toHaveCount(3);
  await axe(page);
  await shot(page, '10-admin', true);
  const dl = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Export runbrief-study-P07.json' }).click();
  expect((await dl).suggestedFilename()).toBe('runbrief-study-P07.json');
  await page.getByRole('row', { name: /P08/ }).getByRole('button', { name: 'Reset…' }).click();
  const del = page.getByRole('button', { name: 'Delete session' });
  await expect(del).toBeDisabled();
  await page.getByLabel(/Type P08 to confirm/).fill('P0');
  await expect(del).toBeDisabled();
  await page.getByLabel(/Type P08 to confirm/).fill('P08');
  await axe(page);
  await shot(page, '10b-admin-reset', true);
  await del.click();
  await expect(page.getByRole('row')).toHaveCount(2);
  expect(await stored(page, 'P08')).toBeNull();
  expect(await stored(page, 'P07')).not.toBeNull();
});

test('declining consent ends the session', async ({ page }) => {
  await page.goto('./#/study?p=P05');
  await page.getByRole('button', { name: 'I do not want to take part' }).click();
  await expect(page.getByText('Nothing more will be recorded')).toBeVisible();
  await axe(page);
  await page.reload();
  await expect(page.getByText('Nothing more will be recorded')).toBeVisible();
  expect((await stored(page, 'P05')).consent.agreed).toBe(false);
});

test('offline after the session has loaded: every run and the export still work', async ({ page, context }) => {
  const p = 'P06';
  await page.goto(`./#/study?p=${p}`);
  await expect(page.getByRole('heading', { name: 'Before we start' })).toBeVisible();
  await context.setOffline(true);
  await page.getByLabel('I have read this and I agree to take part.').check();
  await cont(page); await cont(page);
  await decideRun(page, 'accept', false, 'practice', 50);
  await page.getByRole('button', { name: 'Submit practice decision' }).click();
  await cont(page); await cont(page);
  for (let i = 0; i < 4; i++) {
    if (i % 2 === 0) await cont(page);
    await expect(page.locator('.s-progress')).toContainText(`Run ${i + 1} of 4`);
    await decideRun(page, 'send_back', false, 'offline', 50);
    await page.getByRole('button', { name: 'Submit decision' }).click();
    if (i % 2 === 1) { await questionnaire(page, [1, 2, 3, 4, 5]); await page.getByRole('button', { name: 'Submit answers' }).click(); }
  }
  await expect(page.getByRole('alert')).toContainText('could not be loaded. Your data is safe');
  const dl = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download my data' }).click();
  expect((await dl).suggestedFilename()).toBe('runbrief-study-P06.json');
  const x = await stored(page, p);
  expect(x.runs.every((r: any) => r.submitted_at)).toBe(true);
  expect(x.finished_at).toEqual(expect.any(Number));
});
