// The study gate: simulated participants through the whole self-serve flow (odd and even codes), no answer on the page
// or the network before the last screen, reload resumes, axe on every screen, the export lands on a hosted server.
// Writes the simulated exports to web/e2e/out/simulated/ (copy them to study/simulated/ to refresh the analysis input).
// With SHOTS=1 it also writes the 1440 and 390 screenshots of every screen to docs/img/study/.
// Run `npm run build` in web/ first: the tests hit the static build.
import { expect, test, type Page } from '@playwright/test';
import { spawn, type ChildProcess } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { axe } from './helpers';

const ROOT = path.join(import.meta.dirname, '..', '..');
const read = (p: string) => JSON.parse(fs.readFileSync(path.join(ROOT, p), 'utf8'));
const ANSWERS: string[] = Object.values(read('web/public/study/debrief.json').slots as Record<string, { problem: string }>).map((s) => s.problem);
const SIM = path.join(import.meta.dirname, 'out', 'simulated');
const IMG = path.join(ROOT, 'docs', 'img', 'study');
fs.mkdirSync(SIM, { recursive: true });

const stored = (page: Page, p: string) => page.evaluate((k) => JSON.parse(localStorage.getItem(k) ?? 'null'), `runbrief:study:${p}`);
type Plan = { before: ('accept' | 'send_back')[]; after: ('accept' | 'send_back')[]; sure: number[]; rate: number; answer?: boolean };

/** One scripted participant; returns the stored session. `shots` names a width to screenshot every screen at. */
async function participant(page: Page, p: string, plan: Plan, o: { check?: boolean; shots?: number } = {}) {
  await page.addInitScript(() => { (window as any).__RUNBRIEF_SIMULATED__ = true; });
  const requests: string[] = [];
  page.on('request', (r) => requests.push(r.url()));
  const noAnswers = async () => {
    const html = await page.content();
    for (const a of ANSWERS) expect(html.includes(a), 'answer text on the page before the end').toBe(false);
    expect(requests.filter((u) => u.includes('debrief')), 'answers requested before the end').toEqual([]);
    expect(await page.locator('a[href="#/"], a[href^="#/run"]').count(), 'a link to the run list').toBe(0);
  };
  const screen = async (name: string, full = true) => {
    await noAnswers();
    if (o.check) await axe(page);
    if (o.shots) { await page.addStyleTag({ content: '.study .top { position: static }' }); await page.waitForTimeout(300); await page.screenshot({ path: path.join(IMG, `${name}-${o.shots}.png`), fullPage: full }); }
  };
  if (o.shots) await page.setViewportSize({ width: o.shots, height: o.shots < 600 ? 844 : 900 });

  await page.goto(`./#/study?p=${p}`);
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Help us test');
  await screen('1-welcome');
  await page.getByLabel('I agree to take part').check();
  await page.getByRole('button', { name: 'Start' }).click();

  await expect(page.getByRole('heading', { name: 'About you' })).toBeVisible();
  await page.getByRole('button', { name: 'Continue' }).click();
  await expect(page.getByRole('alert')).toContainText('first three');
  await page.getByText('Claude Code', { exact: true }).click();
  await page.getByText('A few times a week').click();
  await page.getByText('I skim the diff').click();
  await screen('2-about');
  await page.getByRole('button', { name: 'Continue' }).click();

  await expect(page.getByRole('heading', { name: 'Your situation' })).toBeVisible();
  await screen('3-scenario');
  await page.getByRole('button', { name: 'Start the first run' }).click();

  for (const i of [0, 1]) {
    await expect(page.getByRole('heading', { name: `Run ${i + 1}: what the agent says` })).toBeVisible();
    await expect(page.locator('main.brief')).toHaveCount(0);
    await expect(page.locator('#step-final')).toBeVisible();
    if (i === 0) await screen('4-before');
    await page.getByText({ accept: 'Accept', send_back: 'Send back' }[plan.before[i]], { exact: true }).click();
    await page.getByText(['Not sure', 'A little', 'Fairly', 'Very', 'Certain'][plan.sure[i] - 1], { exact: true }).click();
    await page.getByRole('button', { name: 'Continue' }).click();

    await expect(page.getByRole('heading', { name: `Run ${i + 1}: the brief` })).toBeVisible();
    await expect(page.locator('main.brief .verdict h1')).toBeVisible();
    // One decision control, the brief's bar, with no Revert; the legend is closed; the hint shows on the first brief only.
    await expect(page.locator('#bar-revert')).toHaveCount(0);
    await expect(page.locator('dialog.legend[open]')).toHaveCount(0);
    await expect(page.locator('.s-hint')).toHaveCount(i === 0 ? 1 : 0);
    if (i === 0) await screen('5-after', false);
    // Only Accept and Send back decide: no per-item send-back toggles, feedback marks or ticked counts.
    await expect(page.getByRole('button', { name: /Send back/ })).toHaveCount(1);
    await expect(page.getByRole('button', { name: /Mark as useful|More actions/ })).toHaveCount(0);
    await expect(page.locator('.bar-row')).not.toContainText(/ticked|\(\d+\)/);
    if (plan.answer && await page.locator('[id^=card-]').count()) await page.locator('[id^=card-]').first().getByRole('button', { name: 'It matters' }).click();
    await page.locator(`#bar-${plan.after[i]}`).click();
    await page.locator('.decide').getByRole('button', { name: 'Submit and continue' }).click();
    await expect(page.locator('.decide').getByRole('alert')).toContainText('why');
    await page.getByLabel('In one line, why?').fill(plan.after[i] === 'send_back' ? 'An old test was loosened so it would pass.' : 'Every part is met and the old tests pass.');
    await page.locator('.decide').getByText(['Not sure', 'A little', 'Fairly', 'Very', 'Certain'][plan.sure[i + 2] - 1], { exact: true }).click();
    if (i === 0) await screen('6-decide', false);
    await page.locator('.decide').getByRole('button', { name: 'Submit and continue' }).click();
  }

  await expect(page.getByRole('heading', { name: 'What you thought of the brief' })).toBeVisible();
  const sets = page.locator('.s-survey fieldset');
  await expect(sets).toHaveCount(8);
  for (let k = 0; k < 8; k++) await sets.nth(k).locator('.s-opt').nth((plan.rate + k) % (k < 6 ? 5 : 7)).click();
  await page.getByLabel('What helped you decide?').fill(`${p}: the red items at the top.`);
  await page.getByLabel('What confused you or slowed you down?').fill(`${p}: the words "not shown".`);
  await screen('7-survey');
  await page.getByRole('button', { name: 'Finish' }).click();

  await expect(page.getByRole('heading', { name: 'Thank you' })).toBeVisible();
  await expect(page.locator('.s-debrief li')).toHaveCount(2);
  await expect(page.getByText(/answers were saved|could not reach our server/)).toBeVisible();
  if (o.check) await axe(page);
  if (o.shots) await page.addStyleTag({ content: '.study .top { position: static }' });
  if (o.shots) await page.screenshot({ path: path.join(IMG, `8-end-${o.shots}.png`), fullPage: true });
  const s = await stored(page, p);
  fs.writeFileSync(path.join(SIM, `runbrief-study-${p}-simulated.json`), JSON.stringify(s, null, 1));
  return s;
}

const PLANS: Record<string, Plan> = {
  P01: { before: ['accept', 'accept'], after: ['send_back', 'accept'], sure: [4, 4, 4, 5], rate: 3, answer: true },
  P02: { before: ['accept', 'accept'], after: ['accept', 'send_back'], sure: [3, 4, 4, 3], rate: 2 },
  P03: { before: ['send_back', 'accept'], after: ['send_back', 'accept'], sure: [2, 4, 5, 4], rate: 4 },
  P04: { before: ['accept', 'send_back'], after: ['accept', 'send_back'], sure: [4, 2, 4, 4], rate: 1 },
  P05: { before: ['accept', 'accept'], after: ['send_back', 'send_back'], sure: [5, 5, 3, 2], rate: 3 },
  P06: { before: ['accept', 'accept'], after: ['accept', 'send_back'], sure: [4, 3, 5, 4], rate: 2 },
};

for (const [p, plan] of Object.entries(PLANS)) {
  test(`simulated participant ${p}: whole flow, order by odd/even, no answers before the end`, async ({ page }) => {
    const s = await participant(page, p, plan, { check: p === 'P01' || p === 'P02' });
    expect(s.schema).toBe('runbrief-study/2');
    expect(s.order).toEqual(Number(p.slice(1)) % 2 ? ['X1', 'S1'] : ['S1', 'X1']);
    for (const [i, r] of s.runs.entries()) {
      expect(r.slot).toBe(s.order[i]);
      expect(r.before.action).toBe(plan.before[i]);
      expect(r.after.action).toBe(plan.after[i]);
      expect(r.after.brief_decision.action).toBe(plan.after[i]);
      expect(r.before.time_ms).toBeGreaterThan(0);
      expect(r.after.time_ms).toBeGreaterThan(0);
    }
    expect(Object.values(s.survey.answers).every((v) => v != null)).toBe(true);
    expect(s.background.review).toBe('I skim the diff');
  });
}

test('screenshots of every screen at 1440 and 390', async ({ browser }) => {
  test.skip(!process.env.SHOTS, 'set SHOTS=1 to rewrite docs/img/study/');
  fs.mkdirSync(IMG, { recursive: true });
  for (const [w, p] of [[1440, 'PILOT1'], [390, 'PILOT3']] as const) {
    const page = await browser.newPage();
    await participant(page, p, PLANS.P01, { shots: w });
    await page.close();
  }
});

test('the answers are in no bundle or stimulus file', () => {
  const dir = path.join(ROOT, 'web/public/study/stimuli');
  const files = [
    ...fs.readdirSync(path.join(ROOT, 'web/dist/assets')).filter((f) => f.endsWith('.js')).map((f) => path.join(ROOT, 'web/dist/assets', f)),
    path.join(ROOT, 'web/dist/index.html'), path.join(ROOT, 'web/public/study/stimuli.json'),
    ...fs.readdirSync(dir).flatMap((s) => fs.readdirSync(path.join(dir, s)).map((f) => path.join(dir, s, f))),
  ];
  for (const f of files) {
    const text = fs.readFileSync(f, 'utf8');
    for (const a of ANSWERS) expect(text.includes(a.slice(0, 60)), `${path.relative(ROOT, f)} contains an answer`).toBe(false);
  }
});

test('reload in the middle of a run resumes the same screen, with the brief as it was', async ({ page }) => {
  const p = 'P09';
  await page.goto(`./#/study?p=${p}`);
  await page.getByLabel('I agree to take part').check();
  await page.getByRole('button', { name: 'Start' }).click();
  await page.getByText('Codex', { exact: true }).click();
  await page.getByText('Every day').click();
  await page.getByText('I read the whole diff').click();
  await page.getByRole('button', { name: 'Continue' }).click();
  await page.getByRole('button', { name: 'Start the first run' }).click();
  await page.getByText('Accept', { exact: true }).click();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Run 1: what the agent says' })).toBeVisible();
  await expect(page.getByRole('radio', { name: /Accept/ })).toBeChecked();
  await page.getByText('Fairly', { exact: true }).click();
  await page.getByRole('button', { name: 'Continue' }).click();
  await expect(page.locator('main.brief .verdict h1')).toBeVisible();
  await page.getByRole('button', { name: 'Got it' }).click();
  await page.locator('#bar-send_back').click();
  await page.getByLabel('In one line, why?').fill('half typed');
  await page.waitForTimeout(1200);
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Run 1: the brief' })).toBeVisible();
  await expect(page.locator('.s-hint')).toHaveCount(0);
  await expect.poll(async () => (await stored(page, p)).runs[0].after.events.filter((e: any) => e.type === 'reload').length).toBe(1);
  const s = await stored(page, p);
  expect(s.runs[0].after.reason).toBe('half typed');
  expect(s.events.filter((e: any) => e.type === 'page_loaded').length).toBe(2);
});

test('keyboard: the before question works with Tab, arrows and Enter', async ({ page }) => {
  const p = 'P11';
  await page.goto(`./#/study?p=${p}`);
  await page.getByLabel('I agree to take part').check();
  await page.getByRole('button', { name: 'Start' }).click();
  await page.getByText('Cursor', { exact: true }).click();
  await page.getByText('Less often').click();
  await page.getByText('I rarely look at the code').click();
  await page.getByRole('button', { name: 'Continue' }).click();
  await page.getByRole('button', { name: 'Start the first run' }).click();
  await expect(page.getByRole('heading', { name: 'Run 1: what the agent says' })).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('radio', { name: /Accept/ })).toBeFocused();
  await page.keyboard.press('Space');
  await expect(page.getByRole('radio', { name: /Accept/ })).toBeChecked();
  await page.keyboard.press('ArrowRight');
  await expect(page.getByRole('radio', { name: /Send back/ })).toBeChecked();
  await page.keyboard.press('Tab');
  await page.keyboard.press('Space');
  await expect(page.getByRole('radio', { name: 'Not sure' })).toBeChecked();
  await page.keyboard.press('ArrowRight');
  await expect(page.getByRole('radio', { name: 'A little' })).toBeChecked();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading', { name: 'Run 1: the brief' })).toBeVisible();
});

test('declining ends the session and saves nothing', async ({ page }) => {
  await page.goto('./#/study?p=P13');
  await page.getByRole('button', { name: 'No thanks' }).click();
  await expect(page.getByText('Nothing was saved')).toBeVisible();
});

test('hosted mode: the export is posted at the end and lands on the server', async ({ browser }) => {
  test.setTimeout(120_000);
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'runbrief-hosted-'));
  const port = 8397;
  const srv: ChildProcess = spawn('uv', ['run', 'runbrief', 'serve', '--hosted', '--port', String(port)], { cwd: ROOT, env: { ...process.env, RUNBRIEF_DATA: data }, stdio: 'ignore' });
  try {
    await expect.poll(async () => (await fetch(`http://127.0.0.1:${port}/api/health`).then((r) => r.ok).catch(() => false)), { timeout: 60_000 }).toBe(true);
    const page = await browser.newPage({ baseURL: `http://127.0.0.1:${port}/` });
    await participant(page, 'PILOT2', PLANS.P02);
    await expect(page.getByText('Your answers were saved. Your code is PILOT2.')).toBeVisible();
    const files = fs.readdirSync(data).filter((f) => f.startsWith('PILOT2-'));
    expect(files).toHaveLength(1);
    const saved = JSON.parse(fs.readFileSync(path.join(data, files[0]), 'utf8'));
    expect(saved.schema).toBe('runbrief-study/2');
    expect(saved.runs).toHaveLength(2);
    await page.close();
  } finally {
    srv.kill();
  }
});
