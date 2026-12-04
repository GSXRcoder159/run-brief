// The run list over the whole corpus: find a run fast, read its state at a glance, see what waits for you.
import { expect, test, type Page } from '@playwright/test';
import { axe, corpus, corpusIds } from './helpers';

const IDS = corpusIds();
async function corpusList(page: Page) {
  await page.route('**/runs/index.json', (r) => r.fulfill({ json: { runs: IDS.map((id) => ({ id, ended: '2026-12-01T10:00:00' })) } }));
  await page.route('**/runs/*/brief.json', (r) => {
    const id = decodeURIComponent(new URL(r.request().url()).pathname.split('/').at(-2)!);
    return IDS.includes(id) ? r.fulfill({ json: corpus(id) }) : r.continue();
  });
  await page.goto('./#/');
  await expect(page.locator('.runs > li').first()).toBeVisible();
}
/** Unfold every group of more than three runs, so each run has its row. */
async function expandAll(page: Page) {
  const folded = page.locator('button.group-title[aria-expanded=false]');
  while (await folded.count()) await folded.first().click();
}
const key = (page: Page, name: RegExp) => page.getByRole('group', { name: 'Show runs that are' }).getByRole('button', { name });
const RANK: Record<string, number> = { 'not met': 0, 'needs you': 1, 'not shown': 2, 'all met': 3 };
const idOf = async (row: ReturnType<Page['locator']>) => decodeURIComponent((await row.locator('a.run-title').getAttribute('href'))!.replace('#/run/', ''));

test('each run: one state, a count that says what waits, a mark per part matching the brief', async ({ page }) => {
  await corpusList(page);
  await expandAll(page);
  const rows = page.locator('li.run-row');
  await expect(rows).toHaveCount(IDS.length);
  const seen = new Set<string>();
  for (const row of await rows.all()) {
    const id = await idOf(row);
    const parts = corpus(id).request.parts.map((p: { status: string }) => p.status);
    const labels = await row.locator('.run-parts svg[role=img]').evaluateAll((els) => els.map((e) => e.getAttribute('aria-label')));
    expect(labels, id).toEqual(parts.map((s: string, i: number) => `part ${i + 1}: ${s}`));
    const state = (await row.locator('.state').getAttribute('data-state'))!;
    const chip = row.locator('.count-chip');
    const n = (await chip.count()) ? Number(await chip.innerText()) : 0;
    // not met when a part is not met; needs you exactly when something answerable waits; not shown when a part is
    // not shown and nothing waits; else all met
    const want = parts.includes('not met') ? 'not met' : n > 0 ? 'needs you' : parts.includes('not shown') ? 'not shown' : 'all met';
    expect(state, id).toBe(want);
    if (state === 'needs you') expect(n, id).toBeGreaterThan(0);
    if (n) {
      // the chip says what waits, and its parts add up to the number
      const what = (await chip.getAttribute('aria-label'))!;
      expect(await chip.getAttribute('title'), id).toBe(what);
      expect(what.split(', ').reduce((t, p) => t + Number(/^\d+/.exec(p)![0]), 0), `${id}: ${what}`).toBe(n);
      expect(await row.locator('.state').getAttribute('title'), id).toContain(what);
    }
    seen.add(state);
    await expect(row).not.toContainText('things not checked');
  }
  expect([...seen].sort()).toEqual(['all met', 'needs you', 'not met', 'not shown']);
});

test('a run whose parts are all met but whose agent asked something reads needs you 1, and says it is the agent', async ({ page }) => {
  await corpusList(page);
  await expandAll(page);
  const row = page.locator('li.run-row').filter({ has: page.locator('.count-chip[aria-label="1 question from the agent"]') })
    .filter({ hasNot: page.locator('.run-parts svg[aria-label$="not shown"], .run-parts svg[aria-label$="not met"]') }).first();
  await expect(row.locator('.state')).toHaveAttribute('data-state', 'needs you');
  await expect(row.locator('.state')).toHaveAttribute('title', /Waiting for you: 1 question from the agent\./);
});

test('the key counts and filters; the order is not met, needs you (most first), not shown, all met', async ({ page }) => {
  await corpusList(page);
  const n = async (s: string) => Number((await key(page, new RegExp(`^${s}`)).locator('.n').innerText()).trim());
  const counts = Object.fromEntries(await Promise.all(Object.keys(RANK).map(async (s) => [s, await n(s)] as const)));
  console.log('corpus states', JSON.stringify(counts));
  expect(Object.values(counts).reduce((a, b) => a + b, 0)).toBe(IDS.length);
  for (const s of Object.keys(RANK)) expect(counts[s], s).toBeGreaterThan(0);
  for (const s of Object.keys(RANK)) {
    await key(page, new RegExp(`^${s}`)).click();
    await expandAll(page);
    await expect(page.locator('li.run-row')).toHaveCount(counts[s]);
    for (const st of await page.locator('li.run-row .state').all()) await expect(st).toHaveAttribute('data-state', s);
    await key(page, new RegExp(`^${s}`)).click();
  }
  await expandAll(page);
  // Groups sit where their first run sorts; inside a group, runs keep the order.
  const sortKey = async (row: ReturnType<Page['locator']>) => {
    const st = (await row.locator('.state').first().getAttribute('data-state'))!;
    const chip = row.locator('.count-chip').first();
    return RANK[st] * 1000 - ((await chip.count()) ? Number(await chip.innerText()) : 0);
  };
  const firsts: number[] = [];
  for (const li of await page.locator('.runs > li').all()) {
    const rs = await li.locator('li.run-row').count() ? await li.locator('li.run-row').all() : [li];
    const ks = await Promise.all(rs.map(sortKey));
    expect(ks).toEqual([...ks].sort((a, b) => a - b));
    firsts.push(ks[0]);
  }
  expect(firsts).toEqual([...firsts].sort((a, b) => a - b));
});

test('runs of one request share a title row; more than three fold to a strip of marks', async ({ page }) => {
  await corpusList(page);
  // every top-level entry has its own title
  const titles = await page.locator('.runs > li').evaluateAll((els) => els.map((e) => (e.querySelector('.group-title .t, .group-title, :scope > a.run-title') as HTMLElement).innerText));
  expect(new Set(titles).size).toBe(titles.length);
  const big = page.locator('li.run-group').filter({ has: page.locator('button.group-title') }).first();
  await expect(big.locator('.strip .state')).toHaveCount(Number(/\d+/.exec(await big.locator('.group-head .run-meta').innerText())![0]));
  await expect(big.locator('li.run-row')).toHaveCount(0);
  // two runs of one request: the title once, both runs under it, no fold
  await page.getByRole('searchbox', { name: 'Find a run' }).fill('csv-timezone__opus');
  const g = page.locator('li.run-group');
  await expect(g).toHaveCount(1);
  await expect(g.locator('button.group-title')).toHaveCount(0);
  await expect(g.locator('li.run-row a.run-title')).toHaveText([/opus.*run 1|opus.*run 2/, /opus.*run 1|opus.*run 2/]);
  // one run stays one row
  await page.getByRole('searchbox', { name: 'Find a run' }).fill('csv-timezone__opus__r1');
  await expect(page.locator('li.run-group')).toHaveCount(0);
  await expect(page.locator('.runs > li.run-row')).toHaveCount(1);
});

test('search narrows; arrows move between titles and runs; Enter unfolds a group and opens a run', async ({ page }) => {
  await corpusList(page);
  await page.getByRole('searchbox', { name: 'Find a run' }).fill('timezone');
  await expandAll(page);
  const found = await page.locator('li.run-row').count();
  expect(found).toBeGreaterThan(0);
  expect(found).toBeLessThan(IDS.length);
  for (const r of await page.locator('li.run-row').all()) expect(((await r.getAttribute('title')) + await idOf(r)).toLowerCase()).toContain('timezone');
  await page.getByRole('searchbox', { name: 'Find a run' }).fill('');

  const first = page.locator('button.group-title').first();
  await first.focus();
  await page.keyboard.press('ArrowDown');
  await expect(page.locator('button.group-title').nth(1)).toBeFocused();
  await page.keyboard.press('ArrowUp');
  await expect(first).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(first).toHaveAttribute('aria-expanded', 'true');
  await page.keyboard.press('ArrowDown');
  const sub = page.locator('li.run-group').first().locator('li.run-row').first();
  await expect(sub.locator('a.run-title')).toBeFocused();
  const state = (await sub.locator('.state').getAttribute('data-state'))!;
  const chip = await sub.locator('.count-chip').count() ? Number(await sub.locator('.count-chip').innerText()) : 0;
  await page.keyboard.press('Enter');
  await expect(page.locator('main.brief .verdict h1')).toBeVisible();
  // the brief shows the same state, and its decide bar counts the same questions
  await expect(page.locator('.verdict .state')).toHaveAttribute('data-state', state);
  if (chip) await expect(page.locator('.bar .st')).toContainText(chip === 1 ? '1 question for you' : `${chip} questions for you`);
});

for (const [scheme, w] of [['light', 1440], ['dark', 1440], ['light', 390]] as const) {
  test(`run list over the corpus is accessible (${scheme}, ${w})`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme });
    await page.setViewportSize({ width: w, height: 900 });
    await corpusList(page);
    await page.locator('button.group-title').first().click();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(w);
    await axe(page);
  });
}
