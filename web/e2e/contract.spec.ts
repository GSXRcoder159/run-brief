// This round's contract between the core and the page (evaluation/docs/run-log.md, 2026-12-03 page round):
// executable second-opinion disagreements, opinions, the progressive brief, the agent's own message,
// 'viewed' events and the page at phone width.
import { expect, test } from '@playwright/test';
import { axe, bar, card, events, listen, openCard, openFold, openPart, openRow, openRun, partStatus, row, runA, sheet, verdict, more } from './helpers';

test('a failing test the second opinion wrote: outcome and first failure line on the card, the test in its evidence, a judgement with two answers', async ({ page }) => {
  await openRun(page, 'run-a');
  const c = card(page, 2);
  await expect(c.locator('.tag')).toContainText('contradicted');
  await expect(c.locator('.who').first()).toHaveText('second opinion');
  await expect(c).toContainText('The second opinion wrote a test for this. It fails on the final code.');
  await expect(c.locator('.fail-line')).toHaveText('assert fake_bank.confirm_calls == 1');
  await expect(c).toContainText('Does this matter for what you asked?');
  // The test itself stays one click away.
  await expect(c).not.toContainText('def test_redelivery_during_retry_is_confirmed_once');
  await openCard(page, 2);
  const z = c.locator('.ev').filter({ hasText: 'A test the second opinion wrote' });
  await expect(z).toContainText('What it tries: Sends the same payment event twice');
  await expect(z).toContainText('assert 2 == 1');
  await expect(z).toContainText('def test_redelivery_during_retry_is_confirmed_once');
  await axe(page);
  await c.getByRole('button', { name: 'Evidence' }).click();
  await c.getByRole('button', { name: 'It matters' }).click();
  await expect(c).toContainText('You said this matters for what you asked.');
  await c.getByRole('button', { name: 'Undo' }).click();
  await expect(c.getByRole('button', { name: 'It matters' })).toHaveAttribute('aria-pressed', 'false');
});

test('an opinion nothing could check is listed with its speaker and model, quietly, and is not counted', async ({ page }) => {
  await openRun(page, 'run-a');
  const it = await openRow(page, 'else', 'I15');
  await expect(it.locator('.who').first()).toHaveText('second opinion');
  await expect(it.locator('.who').first()).toHaveAttribute('title', /gpt-6\.1-sol/);
  await expect(it).toContainText("An opinion: nothing here could check it, so it does not change any part's status.");
  await expect(it).toContainText('The second opinion wrote a test for this. It passes on the final code.');
  await expect(it).toHaveClass(/is-opinion/);
  // Listed after the real problems of its part, and never a card.
  await openPart(page, 'R1');
  const ids = await page.locator('#part-R1 li.ri').evaluateAll((els) => els.map((e) => e.getAttribute('data-item')));
  expect(ids.indexOf('I15')).toBeGreaterThan(ids.indexOf('I14'));
  await expect(page.locator('.cards [data-view*="item:I15"]')).toHaveCount(0);
});

test("an opinion never becomes the card or the verdict's reason, even when it is the part's first open item", async ({ page }) => {
  const a = runA();
  // I12 (an opinion with a consequence) moved under "add tests for the retry path", where it ranks first.
  a.items = a.items.map((x: { id: string }) => (x.id === 'I12' ? { ...x, requirement_ids: ['R3'] } : x));
  await page.route('**/runs/run-a/brief.json', (r) => r.fulfill({ json: a }));
  await openRun(page, 'run-a');
  const c = a.items.find((x: { id: string }) => x.id === 'I12').consequence.text;
  await expect(page.locator('.cards')).not.toContainText(c);
  await expect(partStatus(page, 'R3')).toHaveText('met');
});

test('contract (2): a checked item marked wrong no longer supports met', async ({ page }) => {
  await openRun(page, 'run-b');
  await expect(partStatus(page, 'R2')).toHaveText('met');
  await openPart(page, 'R2');
  await page.locator('#part-R2 .more').click();
  const it = row(page, 'pR2', 'I1');
  await it.locator('> .ri-h').click();
  await more(it);
  await it.getByRole('button', { name: 'Mark as wrong' }).click();
  await expect(it).toContainText('Marked as wrong by you.');
  await expect(partStatus(page, 'R2')).toHaveText('not shown');
  await expect(verdict(page)).toHaveText('1 of your 2 parts is met. The other one is not shown.');
  await it.getByRole('button', { name: 'Undo' }).click();
  await expect(partStatus(page, 'R2')).toHaveText('met');
});

test('reproducer statuses follow the contract: held at not shown, "It matters" makes it not met, "It does not matter" releases it', async ({ page }) => {
  const a = runA();
  const one = {
    ...a, request: { ...a.request, parts: [{ ...a.request.parts[0], item_ids: ['I4', 'I14'] }] },
    items: a.items.filter((x: { id: string }) => ['I4', 'I14'].includes(x.id)).map((x: { requirement_ids: string[] }) => ({ ...x, requirement_ids: ['R1'] })),
    agent: { ...a.agent, question: null },
  };
  await page.route('**/runs/run-a/brief.json', (r) => r.fulfill({ json: one }));
  await openRun(page, 'run-a');
  const st = partStatus(page, 'R1');
  await expect(st).toHaveText('not shown');
  await expect(verdict(page)).toHaveText("Your request can't count as met until you answer the question below.");
  await card(page, 0).getByRole('button', { name: 'It matters' }).click();
  await expect(st).toHaveText('not met');
  await expect(verdict(page)).toHaveText('Your request is not met.');
  await card(page, 0).getByRole('button', { name: 'Undo' }).click();
  await card(page, 0).getByRole('button', { name: 'It does not matter' }).click();
  await expect(st).toHaveText('met');
  await expect(verdict(page)).toHaveText('Your request is met.');
});

test('progressive: with only the request and the steps, the page shows the request, what the agent did and what is still running, and no verdict', async ({ page }) => {
  const a = runA();
  const steps = Object.fromEntries(Object.entries(a.evidence).filter(([k]) => /^X\d+$/.test(k)));
  const early = { schema_version: 1, run_id: 'run-a', mode: 'replay', request: { text: a.request.text }, agent: { model: a.agent.model, final_message: a.agent.final_message },
    evidence: steps, progress: { evidence: 'running', parts: 'pending', links: 'pending', words: 'pending', second_opinion: 'running' },
    // as runbrief/brief.py early() writes it: empty shells for the rest
    summary: { counts: {}, needs_you: [] }, checked_line: { checked: [], not_checked: [] }, items: [],
    second_opinion: { model: 'gpt-6.1-sol', family: 'openai', same_family_as_agent: false, examined: [], not_examined: [], item_ids: [], state: 'pending', note: '' },
    decide: { accept: { words: '' }, send_back: { words: '' }, revert: { words: '', files: [] } } };
  let calls = 0;
  await page.route('**/runs/run-a/brief.json', (r) => r.fulfill({ json: ++calls < 5 ? early : a }));
  await page.goto('./#/run/run-a');
  await expect(page.getByRole('status').filter({ hasText: 'Still checking' })).toContainText('running the tests, splitting your request into parts, linking what the agent said to the evidence, writing the plain sentences, the second opinion');
  await expect(page.locator('main.brief .request')).toContainText('Add retry with exponential backoff');
  // Every step is there, consecutive reads grouped into one line.
  await expect(page.locator('main.brief .steps')).toContainText(`${Object.keys(steps).length}`);
  expect(await page.locator('main.brief .step').count()).toBeGreaterThan(5);
  await expect(page.locator('.cards, .check')).toHaveCount(0);
  await expect(bar(page)).toHaveCount(0);
  await axe(page);
  // Then it fills in, without a reload.
  await expect(verdict(page)).toHaveText('1 of your 3 parts is met. The other 2 are not met.', { timeout: 5000 });
  await expect(page.locator('main.brief .steps')).toHaveCount(0);
});

test("the agent's own final message is one click away, last in the steps, labelled as the agent speaking", async ({ page }) => {
  await openRun(page, 'run-a');
  await page.getByRole('button', { name: "Agent's final message" }).click();
  await expect(sheet(page).getByRole('tab', { name: 'Steps' })).toHaveAttribute('aria-selected', 'true');
  const final = sheet(page).locator('#step-final');
  await expect(final).toBeInViewport();
  await expect(final.locator('.who').first()).toHaveText('agent');
  await expect(final).toContainText((runA().agent.final_message as string).split('\n')[0].replace(/[`*#]/g, '').trim().slice(0, 30));
  await axe(page);
});

test("'viewed' fires once for the not-checked fold, each card and each item row that was half on screen for 500 ms", async ({ page }) => {
  await listen(page);
  await page.setViewportSize({ width: 1440, height: 600 });
  await openRun(page, 'run-a');
  const viewed = async () => (await events(page)).filter((e) => e.type === 'viewed') as { what: string; item_id?: string; fold?: string }[];
  await expect.poll(async () => (await viewed()).filter((e) => e.item_id === 'I1').length).toBe(1);
  // A row far down the page has not been seen yet; after scrolling to it, it has, once.
  expect((await viewed()).some((e) => e.what === 'not_checked')).toBe(false);
  await openFold(page, 'label-couldn-t-check');
  expect((await viewed()).some((e) => e.item_id === 'I13')).toBe(false);
  await row(page, 'else', 'I13').scrollIntoViewIfNeeded();
  await expect.poll(async () => (await viewed()).filter((e) => e.item_id === 'I13').length).toBe(1);
  await page.locator('#fold-not_checked').scrollIntoViewIfNeeded();
  await expect.poll(async () => (await viewed()).filter((e) => e.what === 'not_checked').length).toBe(1);
  await page.mouse.wheel(0, -3000);
  await page.waitForTimeout(700);
  await row(page, 'else', 'I13').scrollIntoViewIfNeeded();
  await page.waitForTimeout(700);
  expect((await viewed()).filter((e) => e.item_id === 'I13').length).toBe(1);
  expect((await viewed()).filter((e) => e.what === 'not_checked').length).toBe(1);
  expect((await viewed()).filter((e) => e.item_id === 'I1').length).toBe(1);
});

test('at phone width the sheet has a clear way back, in reach however far it is scrolled, and Decide stays reachable', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await openRun(page, 'run-a');
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await openCard(page, 0);
  await card(page, 0).getByRole('button', { name: /^Show \d+ more/ }).click();
  const open = card(page, 0).getByRole('button', { name: /Open in Changes/ }).first();
  await open.click();
  await sheet(page).locator('.sh-body').evaluate((e) => e.scrollTo(0, e.scrollHeight));
  const close = sheet(page).getByRole('button', { name: 'Close' });
  await expect(close).toBeInViewport();
  await close.click();
  await expect(sheet(page)).toBeHidden();
  await expect(open).toBeFocused();
  await expect(bar(page).getByRole('button', { name: 'Accept' })).toBeInViewport();
});
