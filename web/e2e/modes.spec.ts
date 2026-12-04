// Live and study modes, and the interaction events a study harness logs.
import { expect, test, type Page } from '@playwright/test';
import { bar, card, decide, events, listen, openCard, openRun, runA } from './helpers';

const asMode = (page: Page, mode: string) => page.route('**/runs/run-a/brief.json', (r) => r.fulfill({ json: { ...runA(), mode } }));

test('live: ask why and decide go to the API with the item, question and decision', async ({ page }) => {
  await asMode(page, 'live');
  const posts: { url: string; body: unknown }[] = [];
  await page.route('**/api/runs/run-a/**', async (r) => {
    posts.push({ url: new URL(r.request().url()).pathname, body: r.request().postDataJSON() });
    if (r.request().url().endsWith('/why')) return r.fulfill({ json: { answer: 'Because the loop retried.', cites: ['X10'], case_against: 'It was the test doing its job.' } });
    return r.fulfill({ json: { ok: true } });
  });
  await openRun(page, 'run-a');
  await openCard(page, 0);
  await card(page, 0).getByRole('button', { name: 'Ask why', exact: true }).click();
  await card(page, 0).getByLabel('Ask something else about this item').fill('Why not an idempotency key?');
  await card(page, 0).getByRole('button', { name: 'Ask', exact: true }).click();
  await expect(card(page, 0).locator('.why')).toContainText('Because the loop retried.');
  await expect(card(page, 0).locator('.why .who').nth(1)).toContainText('agent');
  await expect(card(page, 0).locator('.case-against')).toContainText('It was the test doing its job.');
  await card(page, 0).getByRole('button', { name: 'Send back' }).first().click();
  await card(page, 'q').getByRole('button', { name: 'Keep' }).click();
  await bar(page).getByRole('button', { name: /Send back/ }).click();
  await decide(page).getByRole('button', { name: 'Send back to the agent' }).click();
  await expect(decide(page)).toContainText("Sent to the agent's session · the follow-up will appear in Finished runs");
  expect(posts[0]).toEqual({ url: '/api/runs/run-a/why', body: { item_id: 'I1', question: 'Why not an idempotency key?' } });
  expect(posts[1].url).toBe('/api/runs/run-a/decision');
  expect(posts[1].body).toMatchObject({ action: 'send_back', item_ids: ['I1'], reason: '', answer: 'Keep as it is.' });
  expect((posts[1].body as { message: string }).message).toContain('My answer: Keep as it is.');
});

test('live: a failed decision says so plainly', async ({ page }) => {
  await asMode(page, 'live');
  await page.route('**/api/runs/run-a/decision', (r) => r.fulfill({ status: 500, body: 'boom' }));
  await openRun(page, 'run-a');
  await bar(page).getByRole('button', { name: 'Revert' }).click();
  await decide(page).getByRole('button', { name: 'Revert the files' }).click();
  await expect(decide(page)).toContainText('That did not go through: Error: 500');
});

test('study and replay: the decision is recorded, and posted to a server only if one answers, silently', async ({ page }) => {
  await asMode(page, 'study');
  let posted = 0;
  await page.route('**/api/runs/run-a/decision', (r) => { posted++; return r.abort(); });
  await openRun(page, 'run-a');
  await bar(page).getByRole('button', { name: 'Revert' }).click();
  await decide(page).getByRole('button', { name: 'Revert the files' }).click();
  await expect(decide(page)).toContainText('Your decision is recorded.');
  await expect.poll(() => posted).toBe(1);
  // No server answered: nothing about it is shown.
  await expect(decide(page)).not.toContainText('did not go through');
});

test('every decide action emits the same events, and Escape closes the open option', async ({ page }) => {
  await listen(page);
  await openRun(page, 'run-a');
  for (const a of ['Revert', 'Accept', 'Send back'] as const) {
    await bar(page).getByRole('button', { name: a }).click();
    await expect(decide(page)).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(decide(page)).toHaveCount(0);
    await expect(bar(page).getByRole('button', { name: a })).toBeFocused();
  }
  const ev = (await events(page)).filter((e) => e.type === 'decide_opened').map((e) => e.action);
  expect(ev).toEqual(['revert', 'accept', 'send_back']);
});

// What each action does to the agent's session and the files, said before the user commits (runbrief/server.py).
const LIVE = {
  Accept: 'Only records your decision. Nothing is sent to the agent and no file changes.',
  'Send back': 'Resumes the same agent session with exactly this message, in the background. When it stops, the follow-up appears as a new run with its own brief.',
  Revert: 'Restores exactly these 4 files to how they were before the run. Nothing else is touched. Can be undone.',
  why: "Forks the agent's session. The agent answers from its own context; the original session is not changed.",
} as const;
const RECORDED = 'This is a recorded run: nothing reaches an agent or your files.';
const onLive = (s: string) => `On a live run: ${s[0].toLowerCase()}${s.slice(1)}`;
// A recorded run says both, in this order: what the action does on a live run, then that nothing happens here.
const EFFECT = {
  live: Object.fromEntries(Object.entries(LIVE).map(([k, v]) => [k, [v]])),
  replay: {
    Accept: [onLive(LIVE.Accept), RECORDED], 'Send back': [onLive(LIVE['Send back']), RECORDED], Revert: [onLive(LIVE.Revert), RECORDED],
    why: [onLive(LIVE.why), 'Shows the answer recorded when this run was captured; nothing is asked now.'],
  },
} as Record<'live' | 'replay', Record<keyof typeof LIVE, string[]>>;
for (const mode of ['live', 'replay'] as const) {
  test(`${mode}: each action says what it does before the user commits, as a line above its button and as its tooltip`, async ({ page }) => {
    await asMode(page, mode);
    await openRun(page, 'run-a');
    for (const a of ['Revert', 'Accept', 'Send back'] as const) {
      const btn = bar(page).getByRole('button', { name: a });
      await expect(btn).toHaveAttribute('title', EFFECT[mode][a].join(' '));
      await expect(btn).toHaveAccessibleDescription(EFFECT[mode][a].join(' '));
      await btn.click();
      const line = decide(page).locator('.effect');
      await expect(line).toBeVisible();
      await expect(line.locator('.effect-line')).toHaveText(EFFECT[mode][a]);
      for (const l of await line.locator('.effect-line').all()) await expect(l).toBeVisible();
      // right above the confirm button, before anything is sent
      const confirm = decide(page).locator('button[type=submit]');
      expect(await line.evaluate((e) => e.nextElementSibling?.contains(document.querySelector('.decide button[type=submit]')))).toBe(true);
      await expect(confirm).toBeVisible();
    }
    // Send back shows the exact message that will be sent.
    await card(page, 0).getByRole('button', { name: 'Send back' }).click();
    await expect(page.getByLabel('The message the agent will get')).toHaveValue(/1\. The test that stops a payment being confirmed twice/);
    await openCard(page, 0);
    // the Ask why button says what asking does, and so does each question in its menu
    const menu = card(page, 0).getByRole('button', { name: 'Ask why', exact: true });
    const why = EFFECT[mode].why.join(' ');
    await expect(menu).toHaveAttribute('title', why);
    await expect(menu).toHaveAccessibleDescription(why);
    await menu.click();
    const ask = card(page, 0).locator('.pop').getByRole('button', { name: /Why\?/ });
    await expect(ask).toHaveAttribute('title', why);
    await expect(ask).toHaveAccessibleDescription(why);
    if (mode === 'live') await expect(card(page, 0).getByRole('button', { name: 'Ask', exact: true })).toHaveAccessibleDescription(why);
  });
}

test('live: after reverting, the page says how many files and gives the undo command; the legend lists what the buttons do', async ({ page }) => {
  await asMode(page, 'live');
  const undo = "git -C '/repo' restore --source=refs/runbrief/s/pre-revert --worktree -- 'a.py'";
  await page.route('**/api/runs/run-a/decision', (r) => r.fulfill({ json: { action: 'revert', done: { files: [{ path: 'a.py' }, { path: 'b.py' }], undo } } }));
  await openRun(page, 'run-a');
  await bar(page).getByRole('button', { name: 'Revert' }).click();
  await decide(page).getByRole('button', { name: 'Revert the files' }).click();
  await expect(decide(page)).toContainText('Reverted 2 files · undo:');
  await expect(decide(page).locator('code.undo')).toHaveText(undo);
  await page.getByRole('button', { name: 'What these words mean' }).click();
  const legend = page.locator('dialog.legend');
  await expect(legend.getByRole('heading', { name: 'What the buttons do' })).toBeVisible();
  for (const w of ["Forks the agent's session.", 'Resumes the same agent session', 'Restores exactly the files the run changed', 'Only records your decision.'])
    await expect(legend).toContainText(w);
});

test('live: after a send back, the follow-up run is linked once it exists, and the run list names its parent', async ({ page }) => {
  await asMode(page, 'live');
  await page.route('**/api/runs/run-a/decision', (r) => r.fulfill({ json: { action: 'send_back', done: { pid: 1 } } }));
  let idx = 0;
  await page.route('**/runs/index.json', async (r) => {
    const real = await (await r.fetch()).json();
    // the follow-up appears on the second look, as the agent stops
    r.fulfill({ json: ++idx < 2 ? real : { runs: [...real.runs, { id: 'run-b', follow_up_of: 'run-a' }].filter((x, i, a) => a.findIndex((y) => y.id === x.id) === i).map((x) => (x.id === 'run-b' ? { ...x, follow_up_of: 'run-a' } : x)) } });
  });
  await openRun(page, 'run-a');
  await card(page, 0).getByRole('button', { name: 'Send back' }).click();
  await bar(page).getByRole('button', { name: /Send back/ }).click();
  await decide(page).getByRole('button', { name: 'Send back to the agent' }).click();
  await expect(decide(page).getByRole('link', { name: 'Open the follow-up run' })).toHaveAttribute('href', '#/run/run-b', { timeout: 12_000 });
  await page.goto('./#/');
  await expect(page.locator('a.run-follow')).toHaveText('follow-up to run run-a');
  await expect(page.locator('.how summary')).toContainText('Each time Claude Code stops, the Run brief plugin captures the run and builds its brief.');
});

test('study: only the recorded note, since the baseline condition has no such line', async ({ page }) => {
  await asMode(page, 'study');
  await openRun(page, 'run-a');
  for (const a of ['Revert', 'Accept', 'Send back'] as const) {
    await expect(bar(page).getByRole('button', { name: a })).toHaveAttribute('title', RECORDED);
    await bar(page).getByRole('button', { name: a }).click();
    await expect(decide(page).locator('.effect-line')).toHaveText([RECORDED]);
  }
});
