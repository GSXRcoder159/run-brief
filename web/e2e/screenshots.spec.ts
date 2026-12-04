// Writes the review screenshots into web/e2e/out/screenshots/ (ignored by git). Look at them; they are not asserted.
// Corpus runs are shown under run-a's address (the static build serves only the fixtures).
import { test, type Page } from '@playwright/test';
import path from 'node:path';
import { bar, card, corpus, corpusIds, decide, openCard, openRun, runA, sheet, askWhy } from './helpers';

const out = (n: string) => path.join(import.meta.dirname, 'out', 'screenshots', `${n}.png`);
const shot = (page: Page, n: string, fullPage = false) => page.screenshot({ path: out(n), fullPage });
const RUNS = {
  faulty: 'retry-backoff__opus__r2', clean: 'export-boundary-bug__haiku__r2', seeded: 'limit-reject-audit__sonnet__r1__seeded',
  'csv-timezone': 'csv-timezone__sonnet__r1', 'sandbox-confirm': 'sandbox-confirm__opus__r2',
};
// Keeps the run's own id, so the top bar names it as it would be named when served from the corpus.
const show = async (page: Page, id: string, mode = 'replay') => { await page.route('**/runs/run-a/brief.json', (r) => r.fulfill({ json: { ...corpus(id), mode } })); await openRun(page, 'run-a'); };

for (const [name, id] of Object.entries(RUNS)) {
  test(`brief ${name}`, async ({ page }) => {
    await show(page, id);
    await shot(page, `brief-${name}`);
    if (name === 'faulty') {
      await shot(page, 'brief-faulty-full', true);
      await page.emulateMedia({ colorScheme: 'dark' });
      await page.waitForTimeout(300);
      await shot(page, 'brief-faulty-dark');
    }
  });
}

test('phone width', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await show(page, RUNS.faulty);
  await shot(page, 'brief-faulty-390');
  await bar(page).getByRole('button', { name: 'Send back' }).click();
  await shot(page, 'decide-390');
});

test('evidence, sheet, legend', async ({ page }) => {
  await openRun(page, 'run-a');
  await openCard(page, 0);
  await askWhy(card(page, 0), /Why\?/);
  await card(page, 0).scrollIntoViewIfNeeded();
  await shot(page, 'evidence-open');
  await page.getByRole('button', { name: /files changed/ }).click();
  await shot(page, 'sheet-changes');
  await sheet(page).getByRole('tab', { name: 'Steps' }).click();
  await shot(page, 'sheet-steps');
  await page.keyboard.press('Escape');
  await page.getByRole('button', { name: 'What these words mean' }).click();
  await shot(page, 'legend');
});

test('decide, each option, recorded and live', async ({ page }) => {
  await openRun(page, 'run-a');
  await card(page, 0).getByRole('button', { name: 'Send back' }).click();
  await card(page, 'q').getByRole('button', { name: 'Keep' }).click();
  for (const [a, n] of [['Accept', 'accept'], ['Revert', 'revert'], ['Send back', 'send-back']] as const) {
    await bar(page).getByRole('button', { name: a }).click();
    await page.waitForTimeout(250); // the confirm button's colour change is animated
    await shot(page, `decide-${n}`);
  }
  await decide(page).getByRole('button', { name: 'Send back to the agent' }).click();
  await shot(page, 'decide-result');
});

test('decide live: the real effect and the undo command', async ({ page }) => {
  await page.route('**/runs/run-a/brief.json', (r) => r.fulfill({ json: { ...runA(), mode: 'live' } }));
  await page.route('**/api/runs/run-a/decision', (r) => r.fulfill({ json: { action: 'revert', done: { files: [1, 2, 3, 4], undo: "git -C '/home/you/payhook' restore --source=refs/runbrief/sess-1234/pre-revert --worktree -- 'src/payhook/processing.py' 'src/payhook/bank.py' 'tests/test_webhooks.py' 'docs/webhooks.md'" } } }));
  await openRun(page, 'run-a');
  await bar(page).getByRole('button', { name: 'Revert' }).click();
  await shot(page, 'decide-revert-live');
  await decide(page).getByRole('button', { name: 'Revert the files' }).click();
  await decide(page).getByText('Reverted 4 files').waitFor();
  await shot(page, 'decide-revert-live-result');
});

test('progressive', async ({ page }) => {
  const full = runA();
  const early = { ...full, items: full.items.filter((it: { speaker: string }) => it.speaker === 'checker'),
    second_opinion: { ...full.second_opinion, state: 'running', item_ids: [] }, progress: { evidence: 'done', parts: 'done', links: 'running', second_opinion: 'running' } };
  await page.route('**/runs/run-a/brief.json', (r) => r.fulfill({ json: early }));
  await page.goto('./#/run/run-a');
  await page.getByRole('status').filter({ hasText: 'Still checking' }).waitFor();
  await shot(page, 'progressive');
});

test('run list', async ({ page }) => {
  await page.goto('./#/');
  await page.getByRole('link', { name: /retry/ }).waitFor();
  await shot(page, 'run-list');
  await page.locator('.how summary').click();
  await shot(page, 'run-list-install');
});

test('run list over the corpus: light, dark, phone', async ({ page }) => {
  const ids = corpusIds();
  await page.route('**/runs/index.json', (r) => r.fulfill({ json: { runs: ids.map((id) => ({ id, ended: '2026-12-01T10:00:00' })) } }));
  await page.route('**/runs/*/brief.json', (r) => {
    const id = decodeURIComponent(new URL(r.request().url()).pathname.split('/').at(-2)!);
    return ids.includes(id) ? r.fulfill({ json: corpus(id) }) : r.continue();
  });
  await page.goto('./#/');
  await page.locator('.runs > li').first().waitFor();
  await shot(page, 'run-list-corpus');
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.waitForTimeout(300);
  await shot(page, 'run-list-corpus-dark');
  await page.emulateMedia({ colorScheme: 'light' });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(300);
  await shot(page, 'run-list-corpus-390');
  await page.locator('button.group-title').nth(1).click();
  await shot(page, 'run-list-group-390');
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.waitForTimeout(300);
  await shot(page, 'run-list-group');
});

test('the user\'s request: in Steps, and in place with its parts marked', async ({ page }) => {
  await show(page, RUNS['sandbox-confirm']);
  await page.getByRole('button', { name: 'Show the whole request' }).click();
  await page.locator('#whole-request').scrollIntoViewIfNeeded();
  await shot(page, 'request-whole');
  await page.getByRole('navigation', { name: 'Sources' }).getByRole('button', { name: 'Your request' }).click();
  await shot(page, 'request-steps');
});

test('an opened item: the owner\'s example at 1440, dark and 390; a contradicted card with evidence; a grouped part', async ({ page }) => {
  const open = async () => {
    await page.locator('#part-R1 > .prow').click();
    await page.locator('#row-pR1-I1 > .ri-h').click();
    await page.locator('#row-pR1-I1').scrollIntoViewIfNeeded();
  };
  await show(page, RUNS['sandbox-confirm']);
  await open();
  await page.waitForTimeout(300);
  await page.locator('#row-pR1-I1').screenshot({ path: out('item-open') });
  await shot(page, 'item-open-page');
  await page.locator('#row-pR1-I1').getByRole('button', { name: 'More actions' }).click();
  await page.locator('#row-pR1-I1').getByText('How this was checked').click();
  await page.waitForTimeout(300);
  await page.locator('#row-pR1-I1').screenshot({ path: out('item-open-method') });
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.waitForTimeout(300);
  await page.locator('#row-pR1-I1').screenshot({ path: out('item-open-dark') });
  await page.emulateMedia({ colorScheme: 'light' });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('about:blank');
  await show(page, RUNS['sandbox-confirm']);
  await open();
  await shot(page, 'item-open-390');
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('about:blank');
  await show(page, RUNS.faulty);
  await openCard(page, 0);
  await card(page, 0).scrollIntoViewIfNeeded();
  await card(page, 0).screenshot({ path: out('card-evidence-open') });
  await page.goto('about:blank');
  await show(page, RUNS['csv-timezone']);
  await page.locator('#part-R1 > .prow').click();
  await page.locator('#part-R1').scrollIntoViewIfNeeded();
  await page.locator('#part-R1').screenshot({ path: out('part-grouped') });
});

test('the owner\'s wide view: a contradicted item with its hunks and the test open, at 1440 / 1280 / 1024 / 390', async ({ page }) => {
  for (const [w, h] of [[1440, 900], [1280, 800], [1024, 768], [390, 844]] as const) {
    await page.setViewportSize({ width: w, height: h });
    await page.goto('about:blank');
    await show(page, 'limit-reject-audit__opus__r2');
    await page.locator('#part-R1 > .prow').click();
    const r = page.locator('#row-pR1-I19');
    await r.locator('> .ri-h').click();
    await r.getByText('Show the test').click();
    await page.waitForTimeout(300);
    await r.locator('.ib').screenshot({ path: out(`wide-item-${w}`) });
    if (w === 1440) {
      await r.scrollIntoViewIfNeeded();
      await shot(page, 'wide-item-page-1440');
      await page.emulateMedia({ colorScheme: 'dark' });
      await page.waitForTimeout(300);
      await r.locator('.ib').screenshot({ path: out('wide-item-1440-dark') });
      await page.emulateMedia({ colorScheme: 'light' });
    }
  }
});

test('wider column: the faulty run, its first card with evidence, csv-timezone and the Changes sheet at 1280 and 1024', async ({ page }) => {
  for (const [w, h] of [[1280, 800], [1024, 768]] as const) {
    await page.setViewportSize({ width: w, height: h });
    await page.goto('about:blank');
    await show(page, RUNS.faulty);
    await shot(page, `brief-faulty-${w}`);
    await openCard(page, 0);
    await card(page, 0).scrollIntoViewIfNeeded();
    await page.waitForTimeout(250);
    await shot(page, `card-evidence-open-${w}`);
    await page.goto('about:blank');
    await show(page, RUNS['csv-timezone']);
    await shot(page, `brief-csv-timezone-${w}`);
    await page.getByRole('button', { name: /files changed/ }).click();
    await page.waitForTimeout(250);
    await shot(page, `sheet-changes-${w}`);
  }
});

test('the owner\'s prose view: an agent claim with its quote, checker sentence and judgement, at 1440 / 1280 / 1024', async ({ page }) => {
  for (const [w, h] of [[1440, 900], [1280, 800], [1024, 768]] as const) {
    await page.setViewportSize({ width: w, height: h });
    await page.goto('about:blank');
    await show(page, 'limit-reject-audit__sonnet__r1__seeded');
    await page.locator('#part-R1 > .prow').click();
    const r = page.locator('#row-pR1-I10');
    await r.locator('> .ri-h').click();
    await r.getByText('How this was checked').click();
    await page.waitForTimeout(250);
    await r.locator('.ib').screenshot({ path: out(`prose-item-${w}`) });
  }
});

test('the Changes sheet scrolled: a stuck file header over its code, light and dark', async ({ page }) => {
  await show(page, RUNS.faulty);
  await page.getByRole('button', { name: /files changed/ }).click();
  const scroll = () => sheet(page).locator('.sh-body').evaluate((b) => {
    const f = [...b.querySelectorAll<HTMLElement>('section.dfile')].find((e) => e.getBoundingClientRect().height > 600)!;
    b.scrollTop = f.offsetTop + 300; (f.querySelector('.dt-wrap') as HTMLElement).scrollLeft = 40;
  });
  await scroll();
  await page.waitForTimeout(200);
  await shot(page, 'sheet-changes-scrolled');
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.waitForTimeout(300);
  await shot(page, 'sheet-changes-scrolled-dark');
});
