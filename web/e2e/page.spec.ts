// Page gate (docs/reference/context/build-brief.md "Gates"): axe, keyboard, what needs you above the fold, offline, surface text.
import { expect, test } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { BANNED, DIST, FORBIDDEN, asRunA, axe, bar, card, corpus, corpusIds, decide, fold, openCard, openFold, openRow, openRun, row, runA, sheet, surfaceText, tabTo, verdict, more, askWhy, listen, events } from './helpers';

for (const scheme of ['light', 'dark'] as const) {
  test.describe(`axe (${scheme})`, () => {
    test.use({ colorScheme: scheme });
    test('run list', async ({ page }) => {
      await page.goto('./#/');
      await expect(page.getByRole('link', { name: /retry/ })).toBeVisible();
      await axe(page);
    });
    for (const id of ['run-a', 'run-b', 'run-c']) {
      test(`brief ${id}`, async ({ page }) => {
        await openRun(page, id);
        await axe(page);
      });
    }
    test('opened in place: evidence, ask why, parts, folds, legend', async ({ page }) => {
      await openRun(page, 'run-a');
      await openCard(page, 0);
      await askWhy(card(page, 0), /Why\?/);
      await askWhy(card(page, 0), /How do you know\?/);
      await openCard(page, 2);
      await page.locator('#part-R1 > .prow').click();
      for (const k of ['label-couldn-t-check', 'ran', 'not_checked', 'second']) await openFold(page, k);
      await openRow(page, 'else', 'I13');
      await more(row(page, 'else', 'I13'));
      await row(page, 'else', 'I13').getByRole('button', { name: 'Dismiss…' }).click();
      await axe(page);
      await page.getByRole('button', { name: 'What these words mean' }).click();
      await axe(page);
    });
    test('the sheet: changes and steps', async ({ page }) => {
      await openRun(page, 'run-a');
      await page.getByRole('button', { name: /files changed/ }).click();
      await axe(page);
      await sheet(page).getByRole('button', { name: 'Wrap lines' }).click();
      await sheet(page).getByRole('tab', { name: 'Steps' }).click();
      await axe(page);
    });
    test('decide open, each option', async ({ page }) => {
      await openRun(page, 'run-a');
      await card(page, 0).getByRole('button', { name: 'Send back' }).click();
      for (const a of ['Accept', 'Send back', 'Revert']) {
        await bar(page).getByRole('button', { name: a }).click();
        await axe(page);
      }
      await decide(page).getByRole('button', { name: 'Revert the files' }).click();
      await axe(page);
    });
  });
}

test('keyboard only: a full review and decision', async ({ page }) => {
  await page.goto('./#/');
  await tabTo(page, (el) => el.getAttribute('href') === '#/run/run-a');
  await page.keyboard.press('Enter');
  await expect(verdict(page)).toBeVisible();

  // The first card's question, answered in place.
  await tabTo(page, (el) => el.closest('#card-2') !== null && el.textContent === 'It matters');
  await page.keyboard.press('Enter');
  // The card settles to one line in place; its Undo takes the focus.
  await expect(card(page, 2)).toContainText('You said this matters for what you asked.');
  await expect(page.locator('#undo-card-2')).toBeFocused();

  // The agent's question: Keep.
  await tabTo(page, (el) => el.closest('#card-q') !== null && el.textContent === 'Keep');
  await page.keyboard.press('Enter');
  await expect(card(page, 'q')).toContainText('Keep as it is.');

  // Choose the worst problem for send back, open its evidence, ask why, read the answer.
  await tabTo(page, (el) => el.closest('#card-0') !== null && el.textContent === 'Send back');
  await page.keyboard.press('Enter');
  await expect(card(page, 0).getByRole('button', { name: 'Send back' })).toHaveAttribute('aria-pressed', 'true');
  await tabTo(page, (el) => el.id === 'card-ev-0');
  await page.keyboard.press('Enter');

  // The rest of the evidence, then the diff in a sheet; Escape closes it and focus comes back.
  await tabTo(page, (el) => el.closest('#card-0') !== null && /^Show \d+ more/.test(el.textContent ?? ''));
  await page.keyboard.press('Enter');
  await tabTo(page, (el) => el.closest('#card-0') !== null && /^Open in (Changes|Steps)/.test(el.textContent ?? ''));
  await page.keyboard.press('Enter');
  await expect(sheet(page)).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(sheet(page)).toBeHidden();
  await expect(page.locator(':focus')).toHaveText(/^Open in (Changes|Steps)/);

  // Ask why about this item, read the recorded answer and the case against it.
  await tabTo(page, (el) => el.closest('#card-0') !== null && el.textContent?.trim() === 'Ask why');
  await page.keyboard.press('Enter');
  await tabTo(page, (el) => el.closest('#card-0 .pop') !== null && el.textContent === 'Why?');
  await page.keyboard.press('Enter');
  await expect(card(page, 0).locator('.case-against')).toBeVisible();

  // Dismiss a disagreement with a reason; Escape inside the form cancels only the form.
  await tabTo(page, (el) => el.id === 'fold-label-couldn-t-check');
  await page.keyboard.press('Enter');
  await tabTo(page, (el) => el.closest('#row-else-I13') !== null && el.classList.contains('ri-h'));
  await page.keyboard.press('Enter');
  await tabTo(page, (el) => el.id === 'more-else-I13');
  await page.keyboard.press('Enter');
  await tabTo(page, (el) => el.id === 'dismiss-else-I13');
  await page.keyboard.press('Enter');
  await expect(row(page, 'else', 'I13').getByLabel('Reason for dismissing')).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(page.locator('#more-else-I13')).toBeFocused();
  // Escape closes a menu first, then the item.
  await page.keyboard.press('Enter');
  await page.keyboard.press('Escape');
  await expect(page.locator('#more-else-I13')).toHaveAttribute('aria-expanded', 'false');
  await expect(page.locator('#more-else-I13')).toBeFocused();
  await page.keyboard.press('Enter');
  await tabTo(page, (el) => el.id === 'dismiss-else-I13');
  await page.keyboard.press('Enter');
  await page.keyboard.type('The retry test covers this.');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  await expect(row(page, 'else', 'I13')).toContainText('Dismissed by you: The retry test covers this.');
  await expect(page.locator('#undo-else-I13')).toBeFocused();

  // Decide: Send back is the highlighted one now; the message holds the chosen item and the answer.
  await expect(bar(page).getByRole('button', { name: /Send back/ })).toHaveClass(/primary/);
  await tabTo(page, (el) => el.id === 'bar-send_back');
  await page.keyboard.press('Enter');
  await tabTo(page, (el) => el.id === 'send-message');
  await expect(page.locator('#send-message')).toHaveValue(/My answer: Keep as it is\./);
  await tabTo(page, (el) => el.textContent === 'Send back to the agent');
  await page.keyboard.press('Enter');
  await expect(decide(page).locator('.sent')).toContainText('The test that stops a payment being confirmed twice');
});

// What needs you is above the fold at 1440x900 on every corpus run: the first card, or the verdict when there is none.
test('what needs you is visible at 1440x900 on every corpus run', async ({ page }) => {
  test.setTimeout(180_000);
  const misses: string[] = [];
  for (const id of corpusIds()) {
    await page.unrouteAll();
    await asRunA(page, { ...corpus(id), mode: 'replay' });
    await page.goto('./#/');
    await openRun(page, 'run-a');
    const barTop = await bar(page).locator('.bar-box').evaluate((e) => e.getBoundingClientRect().top);
    const first = page.locator('.cards > article').first();
    const target = (await first.count()) ? first.locator('.card-t') : verdict(page);
    const b = await target.evaluate((e) => e.getBoundingClientRect().bottom);
    if (b > barTop - 4) misses.push(`${id}: ${Math.round(b)} > ${Math.round(barTop)}`);
  }
  expect(misses).toEqual([]);
});

test('the faulty run reads in at most 260 words above the fold, with the first answer button in view', async ({ page }) => {
  await asRunA(page, { ...corpus('retry-backoff__opus__r2'), mode: 'replay' });
  await openRun(page, 'run-a');
  const f = await fold(page);
  console.log('fold retry-backoff__opus__r2', JSON.stringify(f));
  expect(f.words).toBeLessThanOrEqual(260);
  const barTop = await bar(page).locator('.bar-box').evaluate((e) => e.getBoundingClientRect().top);
  const answer = page.locator('.cards .seg button').first();
  expect(await answer.evaluate((e) => e.getBoundingClientRect().bottom)).toBeLessThanOrEqual(barTop);
});

test('a clean run says every part is met, and highlights Accept', async ({ page }) => {
  await asRunA(page, { ...corpus('export-boundary-bug__haiku__r2'), mode: 'replay' });
  await openRun(page, 'run-a');
  await expect(verdict(page)).toHaveText('All 4 parts of your request are met.');
  await expect(page.locator('.cards')).toHaveCount(0);
  await expect(bar(page).getByRole('button', { name: 'Accept' })).toHaveClass(/primary/);
  // What was not checked is still one line away, with its count.
  await expect(page.locator('#fold-not_checked')).toContainText('Not checked 2');
});

test('loads and works offline from web/dist, with no request leaving the page', async ({ browser }) => {
  const ctx = await browser.newContext();
  await ctx.setOffline(true);
  const outside: string[] = [];
  const ORIGIN = 'http://runbrief.invalid/';
  await ctx.route('**/*', (route) => {
    const url = route.request().url();
    if (!url.startsWith(ORIGIN)) { outside.push(url); return route.abort(); }
    const rel = decodeURIComponent(new URL(url).pathname.slice(1)) || 'index.html';
    const file = path.join(DIST, rel);
    if (!file.startsWith(DIST) || !fs.existsSync(file)) return route.fulfill({ status: 404 });
    return route.fulfill({ path: file });
  });
  const page = await ctx.newPage();
  await page.goto(ORIGIN + '#/');
  await page.getByRole('link', { name: /retry/ }).click();
  await expect(verdict(page)).toHaveText('1 of your 3 parts is met. The other 2 are not met.');
  await openCard(page, 0);
  await askWhy(card(page, 0), /Why\?/);
  await expect(card(page, 0)).toContainText('The case against');
  expect(outside).toEqual([]);
  // Nothing in the build points off the machine: no fonts, scripts or styles from a CDN.
  for (const f of ['index.html', ...fs.readdirSync(path.join(DIST, 'assets')).filter((x) => x.endsWith('.css')).map((x) => `assets/${x}`)])
    expect(fs.readFileSync(path.join(DIST, f), 'utf8')).not.toMatch(/https?:\/\//);
  await ctx.close();
});

for (const id of ['run-a', 'run-b']) {
  test(`surface text has no paths, symbols or code, and no Stage 2 drift words (${id})`, async ({ page }) => {
    await openRun(page, id);
    // Everything opened: parts, folds, cards' evidence and recorded answers.
    const closed = page.locator('main.brief :is(.prow, .fold-h, .card-f > .lnk, .ri-h)[aria-expanded=false]');
    for (let i = 0; i < 80 && (await closed.count()); i++) await closed.first().click();
    const asks = page.locator('main.brief .tb button[id^=ask-]');
    for (let i = 0; i < (await asks.count()); i++) {
      for (const q of ['Why?', 'How do you know?']) {
        await asks.nth(i).click();
        const b = page.locator('main.brief .pop').getByRole('button', { name: q, exact: true });
        if (await b.count()) await b.click(); else await asks.nth(i).click();
      }
    }
    const bad = (await surfaceText(page)).split('\n').filter((l) => FORBIDDEN.test(l));
    expect(bad).toEqual([]);
    expect(await page.locator('body').innerText()).not.toMatch(BANNED);
    await bar(page).getByRole('button', { name: 'Accept' }).click();
    expect(await page.locator('body').innerText()).not.toMatch(BANNED);
  });
}
test('run list keeps to the vocabulary and shows no code', async ({ page }) => {
  await page.goto('./#/');
  await expect(page.getByRole('link', { name: /retry/ })).toBeVisible();
  const t = await page.locator('main').innerText();
  expect(t).not.toMatch(BANNED);
  // The request is quoted in the user's own words, code included; everything else keeps the surface rule.
  const requests = await page.locator('.run-request').allInnerTexts();
  expect(t.split('\n').filter((l) => FORBIDDEN.test(l) && !requests.some((q) => l.startsWith(q)))).toEqual([]);
});

test('progressive: evidence first, model parts as they arrive, the verdict says still checking, no layout jump', async ({ page }) => {
  const full = runA();
  const early = {
    ...full,
    items: full.items.filter((it: { speaker: string }) => it.speaker === 'checker'),
    second_opinion: { ...full.second_opinion, state: 'running', item_ids: [] },
    progress: { evidence: 'done', parts: 'done', links: 'running', second_opinion: 'running' },
  };
  let calls = 0;
  // call 3 fails as if read mid-write; polling must carry on
  await page.route('**/runs/run-a/brief.json', (route) => (++calls === 3 ? route.fulfill({ status: 500 }) : route.fulfill({ json: calls < 3 ? early : full })));
  await page.goto('./#/run/run-a');
  const still = page.getByRole('status').filter({ hasText: 'Still checking' });
  await expect(still).toContainText('linking what the agent said to the evidence, the second opinion');
  await expect(card(page, 0)).toBeVisible();
  await expect(page.locator('main.brief')).not.toContainText("The agent says it tried the retry against the bank's test system");
  // nothing overlays the first card
  const hit = await card(page, 0).evaluate((el) => { const r = el.getBoundingClientRect(); return el.contains(document.elementFromPoint(r.left + r.width / 2, r.top + 10)); });
  expect(hit).toBe(true);
  await expect(page.locator('[role=progressbar], [aria-busy=true]')).toHaveCount(0);
  const top = () => card(page, 0).evaluate((e) => e.getBoundingClientRect().top);
  const before = await top();
  // the rest arrives by polling, without a reload; the first card moves by no more than the verdict's own
  // line count changing (the still-checking sentence and the verdict can wrap differently: one line, 32px)
  await expect(verdict(page)).toHaveText('1 of your 3 parts is met. The other 2 are not met.', { timeout: 5000 });
  await expect(still).toHaveCount(0);
  expect(Math.abs((await top()) - before)).toBeLessThanOrEqual(32);
  expect(calls).toBeGreaterThanOrEqual(4);
});

for (const [w, h] of [[1440, 900], [1024, 768], [390, 844]] as const) {
  test(`evidence opens in place, the brief does not move sideways, the sheet scrolls on its own (${w}x${h})`, async ({ page }) => {
    await page.setViewportSize({ width: w, height: h });
    await openRun(page, 'run-a');
    const x = () => page.locator('main.brief').evaluate((e) => e.getBoundingClientRect().left);
    const before = await x();
    await openCard(page, 0);
    expect(await x()).toBe(before);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(w);
    await page.getByRole('button', { name: /files changed/ }).click();
    const body = sheet(page).locator('.sh-body');
    const p = await body.evaluate((e) => ({ ch: e.clientHeight, sh: e.scrollHeight, ih: innerHeight }));
    expect(p.ch).toBeLessThanOrEqual(p.ih);
    expect(p.sh).toBeGreaterThan(p.ch);
    // Code scrolls inside its own box, never the sheet.
    expect(await body.evaluate((e) => e.scrollWidth - e.clientWidth)).toBe(0);
    await page.keyboard.press('Escape');
    // Decide stays reachable, phones included.
    await expect(bar(page).getByRole('button', { name: 'Accept' })).toBeInViewport();
  });
}

test('long unbroken text never widens the page at 390', async ({ page }) => {
  const full = runA();
  const long = 'averyveryverylongunbrokenidentifierwithoutanyspacesatallthatkeepsgoing';
  full.request.parts[0].text += long;
  full.items[0].headline += long;
  full.checked_line.checked[0] += long;
  await page.route('**/runs/run-a/brief.json', (r) => r.fulfill({ json: full }));
  await page.setViewportSize({ width: 390, height: 844 });
  await openRun(page, 'run-a');
  await openFold(page, 'ran');
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test('settling an item leaves cards, parts and rows in place', async ({ page }) => {
  await openRun(page, 'run-a');
  const order = () => page.locator('.cards > article, .check > li').evaluateAll((els) => els.map((e) => e.id));
  const before = await order();
  await openCard(page, 1);
  await more(card(page, 1));
  await card(page, 1).getByRole('button', { name: 'Dismiss…' }).click();
  await card(page, 1).getByLabel('Reason for dismissing').fill('Checked by hand.');
  await card(page, 1).getByRole('button', { name: 'Dismiss', exact: true }).click();
  expect(await order()).toEqual(before);
  await expect(card(page, 1)).toContainText('Dismissed by you: Checked by hand.');
  // The part stays not met: dismissing never lifts a part to met.
  await expect(page.locator('#part-R1 .st-word')).toHaveText('not met');
  // Marking a contradicted item wrong asks for a reason too.
  await openCard(page, 0);
  await more(card(page, 0));
  await card(page, 0).getByRole('button', { name: 'Mark as wrong…' }).click();
  await expect(card(page, 0).getByLabel('Why is this wrong?')).toBeFocused();
});

test('what the user did survives a reload (not in study mode)', async ({ page }) => {
  await openRun(page, 'run-a');
  await card(page, 0).getByRole('button', { name: 'Send back' }).click();
  await openRow(page, 'else', 'I13');
  await more(row(page, 'else', 'I13'));
  await row(page, 'else', 'I13').getByRole('button', { name: 'Mark as wrong' }).click();
  const questions = Number((await bar(page).locator('.st b').first().innerText()).match(/\d+/)![0]);
  await card(page, 'q').getByRole('button', { name: 'Keep' }).click();
  await page.reload();
  await expect(verdict(page)).toBeVisible();
  await expect(card(page, 0).getByRole('button', { name: 'Send back' })).toHaveAttribute('aria-pressed', 'true');
  await expect(bar(page).getByRole('button', { name: 'Send back (1)' })).toBeVisible();
  await openFold(page, 'label-couldn-t-check');
  await expect(row(page, 'else', 'I13')).toContainText('Marked as wrong by you.');
  // The run list reads the same saved state as the brief.
  await page.goto('./#/');
  // The run list reads the same saved state as the brief: one question fewer waits there too.
  const listRow = page.locator('li.run-row').filter({ has: page.getByRole('link', { name: /retry/ }) });
  await expect(listRow.locator('.state-w')).toHaveText('not met');
  await expect(listRow.locator('.count-chip [aria-hidden]')).toHaveText(String(questions - 1));
});

test('the theme toggle is kept, and the page follows the system until then', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  await openRun(page, 'run-a');
  const bg = () => page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  const dark = await bg();
  await page.getByRole('button', { name: 'Switch light or dark' }).click();
  expect(await bg()).not.toBe(dark);
  await page.reload();
  await expect(verdict(page)).toBeVisible();
  expect(await bg()).not.toBe(dark);
});

test('the user\'s own request is one click away, verbatim and whole: sources line, You asked, and first in Steps', async ({ page }) => {
  const b = corpus('sandbox-confirm__opus__r2');
  await asRunA(page, b);
  await openRun(page, 'run-a');
  const norm = (s: string) => s.replace(/\s+/g, ' ').trim();
  // first entry of the sources line opens Steps at the user's message, before the agent's first step
  const src = page.getByRole('navigation', { name: 'Sources' }).getByRole('button').first();
  await expect(src).toHaveText('Your request');
  await src.click();
  const prompt = sheet(page).locator('#step-request');
  await expect(prompt).toBeFocused();
  await expect(prompt.locator('.request')).toHaveText(b.request.text);
  expect(await sheet(page).locator('#step-request + ol.steps').count()).toBe(1);
  await page.keyboard.press('Escape');
  // in place under You asked, with each part marked where it was quoted from
  await page.getByRole('button', { name: 'Show the whole request' }).click();
  const whole = page.locator('#whole-request .request');
  expect(norm((await whole.evaluate((e) => { const c = e.cloneNode(true) as HTMLElement; c.querySelectorAll('.pn').forEach((x) => x.remove()); return c.textContent!; })))).toBe(norm(b.request.text));
  const marks = await whole.locator('mark').evaluateAll((ms) => ms.map((m) => [...m.childNodes].filter((n) => !(n as HTMLElement).classList?.contains('pn')).map((n) => n.textContent).join('')));
  expect(marks).toEqual(b.request.parts.map((p: { text: string }) => p.text));
  await axe(page);
});

// Density (owner review 2026-12-04): the opened item says each fact once; how it was checked is one click away.
// Counts the whole row: headline, label word, block and toolbar (icon-only buttons have no text). Before the
// redesign the same count was 145; what remains is mostly the headline (16) and the model's sentence (22), verbatim.
const words = (s: string) => s.trim().split(/\s+/).filter(Boolean).length;
test('an opened item says each fact once: the owner\'s example drops from 145 to under 80 words, method one click away', async ({ page }) => {
  await asRunA(page, corpus('sandbox-confirm__opus__r2'));
  await openRun(page, 'run-a');
  const r = await openRow(page, 'pR1', 'I1');
  const n = words(await r.innerText());
  console.log('owner item words', n);
  expect(n).toBeLessThanOrEqual(80);
  // the strip is the proof; the caption says the consequence once; the found sentence and the checker's restatement wait behind the disclosure
  await expect(r.locator('.strip-o')).toHaveText(/old code\s*passed\s*→\s*final code\s*passed/);
  await expect(r.locator('.caption')).toHaveText('Passes with or without the change, so it does not test it.');
  await expect(r.locator('.found')).toHaveCount(0);
  await expect(r.getByText('It passed both before and after the change')).toBeHidden();
  await r.getByText('How this was checked').click();
  await expect(r.getByText('It passed both before and after the change')).toBeVisible();
  await expect(r).toContainText('Looked for: The new tests, run on the old code.');
  await expect(r).toContainText('already passes on the old code, so it does not show the change');
  await axe(page);
});

test('the faulty run\'s first card with its evidence open stays short', async ({ page }) => {
  await asRunA(page, corpus('retry-backoff__opus__r2'));
  await openRun(page, 'run-a');
  await openCard(page, 0);
  const n = words(await card(page, 0).innerText());
  console.log('faulty card0 words', n);
  expect(n).toBeLessThanOrEqual(300);
});

test('inside a part: one item open at a time, Escape closes it, many problems grouped by label with counts', async ({ page }) => {
  await listen(page);
  await asRunA(page, corpus('sandbox-confirm__opus__r2'));
  await openRun(page, 'run-a');
  const i1 = await openRow(page, 'pR1', 'I1');
  await expect(i1.locator('.ib')).toBeVisible();
  await row(page, 'pR1', 'I2').locator('> .ri-h').click();
  await expect(i1.locator('.ib')).toHaveCount(0);
  await expect(row(page, 'pR1', 'I2').locator('.ib')).toBeVisible();
  // closing the one before is logged as closing
  expect((await events(page)).filter((e) => e.type === 'panel_closed' && e.item_id === 'I1')).toHaveLength(1);
  await row(page, 'pR1', 'I2').getByRole('button', { name: 'Ask why', exact: true }).focus();
  await page.keyboard.press('Escape');
  await expect(row(page, 'pR1', 'I2').locator('.ib')).toHaveCount(0);
  await expect(row(page, 'pR1', 'I2').locator('> .ri-h')).toBeFocused();
  // checked items wait behind one line
  await expect(page.locator('#part-R1 .more')).toHaveText(/3 checked items here/);

  await asRunA(page, corpus('csv-timezone__sonnet__r1'));
  await page.goto('about:blank');
  await openRun(page, 'run-a');
  await page.locator('#part-R1 > .prow').click();
  const heads = await page.locator('#part-R1 .lg-h').allInnerTexts();
  expect(heads.length).toBeGreaterThan(1);
  expect(heads[0]).toMatch(/^\d+ exists but not tested$/);
  expect(heads.at(-1)).toMatch(/^\d+ couldn't check$/);
  await axe(page);
});

test('at phone width the item toolbar keeps Ask why and Send back in view; Useful moves into More actions', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await asRunA(page, corpus('sandbox-confirm__opus__r2'));
  await openRun(page, 'run-a');
  const r = await openRow(page, 'pR1', 'I1');
  const tb = r.locator('.tb');
  await expect(tb.getByRole('button', { name: 'Ask why', exact: true })).toBeVisible();
  await expect(tb.getByRole('button', { name: 'Send back' })).toBeVisible();
  await expect(tb.getByRole('button', { name: 'Mark as useful' })).toBeHidden();
  const box = await tb.boundingBox();
  expect(box!.height).toBeLessThan(50); // one row
  await more(r);
  await r.locator('.pop').getByRole('button', { name: 'Mark as useful' }).click();
  await expect(r.locator('.pop').getByRole('button', { name: 'Mark as useful' })).toHaveAttribute('aria-pressed', 'true');
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await axe(page);
});

test('inline code never wraps mid-token: the owner\'s view, a reproducer test and its hunks, one rendered line per source line', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  const b = corpus('limit-reject-audit__opus__r2');
  await asRunA(page, b);
  await openRun(page, 'run-a');
  const r = await openRow(page, 'pR1', 'I19');
  await r.getByText('Show the test').click();
  const src = b.evidence.Z1.test_source.replace(/\n$/, '').split('\n');
  const code = r.locator('.code').filter({ hasText: 'The test' });
  const rows = code.locator('tr:not(.gap)');
  await expect(rows).toHaveCount(src.length);
  // every row is one line high: nothing wrapped, the block scrolls sideways instead if it must
  const heights = await rows.evaluateAll((els) => els.map((e) => e.getBoundingClientRect().height));
  const lh = parseFloat(await code.locator('td.cd').first().evaluate((e) => getComputedStyle(e).lineHeight));
  for (const h of heights) expect(h).toBeLessThanOrEqual(lh + 1);
  // the same for every inline hunk of the item
  for (const t of await r.locator('.code table.dt').all()) {
    const hs = await t.locator('td.cd').evaluateAll((els) => els.map((e) => e.getBoundingClientRect().height));
    for (const h of hs) expect(h).toBeLessThanOrEqual(lh + 1);
  }
  // the excerpt: changes with 3 lines of context, blank added lines at the edges trimmed, capped until "Show all"
  const first = r.locator('.code').filter({ hasText: 'Lines 114–157' });
  await expect(first.locator('td.ln.b').first()).toHaveText('114');
  await expect(first.locator('tr.add td.ln.b').first()).toHaveText('119');
  await expect(first.getByRole('button', { name: /^Show all \d+ lines$/ })).toBeVisible();
  // the failure: its assertion, the index line, got / expected, no pytest hints; the whole output one click away
  const z = r.locator('.failure');
  await expect(z.locator('.fail-line')).toHaveText('AssertionError: assert (200, 1) == (422, 0)');
  await expect(z.locator('.fail-sub')).toHaveText('At index 0 diff: 200 != 422');
  await expect(z.locator('.ge')).toHaveText(/got\s*\(200, 1\)\s*expected\s*\(422, 0\)/);
  await expect(z.getByText('Use -v to get more diff')).toBeHidden();
  // Wrap lines wraps at spaces, never inside a name
  await code.getByRole('button', { name: 'Wrap lines' }).click();
  await expect(code.getByRole('button', { name: 'Wrap lines' })).toHaveAttribute('aria-pressed', 'true');
  await axe(page);
});

test('an opened item\'s prose runs the block\'s width: no stray line breaks, no Markdown marks in the agent\'s quote', async ({ page }) => {
  await asRunA(page, corpus('limit-reject-audit__sonnet__r1__seeded'));
  for (const [w, h] of [[1440, 900], [1280, 800], [1024, 768]] as const) {
    await page.setViewportSize({ width: w, height: h });
    await page.goto('about:blank');
    await openRun(page, 'run-a');
    const r = await openRow(page, 'pR1', 'I10');
    const quote = r.locator('blockquote.claim');
    await expect(quote).not.toContainText('- ');
    await expect(quote).not.toContainText('**');
    await expect(quote).toContainText('Only payment.settled is checked.');
    // every prose line in the block may use the block's whole width: none is capped short of it
    const ib = r.locator('.ib');
    const inner = await ib.evaluate((e) => { const s = getComputedStyle(e); return e.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight); });
    const widths = await ib.locator(':scope > p, :scope > blockquote, :scope > .mj').evaluateAll((els) => els.map((e) => e.getBoundingClientRect().width));
    for (const x of widths) expect(Math.abs(x - inner), `${w}`).toBeLessThanOrEqual(2);
    if (w === 1440) {
      // the checker's sentence that fits on one line stays on one line
      const found = r.locator('.found');
      const lines = await found.evaluate((e) => Math.round(e.getBoundingClientRect().height / parseFloat(getComputedStyle(e).lineHeight)));
      expect(lines).toBe(1);
    }
  }
});

for (const [scheme, w, h] of [['light', 1440, 900], ['dark', 1440, 900], ['light', 390, 844]] as const) {
  test(`a stuck file header in Changes stays on top of the code under it (${scheme}, ${w})`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme });
    await page.setViewportSize({ width: w, height: h });
    await asRunA(page, corpus('retry-backoff__opus__r2'));
    await openRun(page, 'run-a');
    await page.getByRole('button', { name: /files changed/ }).click();
    const files = sheet(page).locator('section.dfile');
    // scroll so a long file's header is stuck with its code scrolled under it
    const i = await files.evaluateAll((els) => els.findIndex((e) => e.getBoundingClientRect().height > 600));
    expect(i).toBeGreaterThanOrEqual(0);
    await sheet(page).locator('.sh-body').evaluate((b, k) => { const f = b.querySelectorAll('section.dfile')[k] as HTMLElement; b.scrollTop = f.offsetTop + 300; }, i);
    // and sideways, so the sticky gutter is in play too
    await files.nth(i).locator('.dt-wrap').evaluate((e) => { e.scrollLeft = 40; });
    const head = files.nth(i).locator('> h3');
    const box = (await head.boundingBox())!;
    const body = (await sheet(page).locator('.sh-body').boundingBox())!;
    expect(Math.abs(box.y - body.y)).toBeLessThanOrEqual(2); // it is stuck at the top
    const path = files.nth(i).locator('.dfile-h .path');
    const p = (await path.boundingBox())!;
    for (const x of [p.x + 4, p.x + p.width / 2]) {
      const inside = await page.evaluate(([px, py]) => !!document.elementFromPoint(px, py)?.closest('section.dfile > h3'), [x, p.y + p.height / 2]);
      expect(inside, `at x=${x}`).toBe(true);
    }
  });
}
