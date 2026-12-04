// One test per High issue from the Stage 2 heuristic evaluation (docs/reference/context/stage2-report.md),
// each written as the user action that was impossible in Stage 2.
import { expect, test } from '@playwright/test';
import { asRunA, bar, card, corpus, decide, events, listen, openCard, openFold, openRow, openRun, partStatus, row, sheet, verdict, more, askWhy } from './helpers';

test('i1: decide says what each option does, nothing is preselected, and accepting with open problems asks for a reason', async ({ page }) => {
  // I1: "The Decide options don't explain what they do. 'Accept with notes' was preselected and the
  // panel said 'Nothing is blocked' with open problems in payment code."
  await openRun(page, 'run-a');
  // Three buttons in a fixed order, none highlighted while the user has chosen nothing and parts are open.
  const names = await bar(page).locator('.bar-row button').allInnerTexts();
  expect(names).toEqual(['Revert', 'Accept', 'Send back']);
  await expect(bar(page).locator('.bar-row .btn.primary')).toHaveCount(0);
  await expect(decide(page)).toHaveCount(0);
  await bar(page).getByRole('button', { name: 'Accept' }).click();
  await expect(decide(page)).toContainText('Keeps all changes in 4 files, with 2 parts of your request not met.');
  // Send back speaks in live terms: nothing chosen yet, then the count of what is chosen.
  await bar(page).getByRole('button', { name: 'Send back' }).click();
  await expect(decide(page)).toContainText('Nothing is ticked');
  await card(page, 1).getByRole('button', { name: 'Send back' }).click();
  await expect(decide(page)).toContainText('the 1 item you ticked');
  // Choosing an item makes Send back the highlighted button, and only that.
  await expect(bar(page).locator('.bar-row .btn.primary')).toHaveText('Send back (1)');
  await decide(page).getByRole('button', { name: /^Remove:/ }).click();
  await bar(page).getByRole('button', { name: 'Revert' }).click();
  for (const f of ['src/payhook/processing.py', 'src/payhook/bank.py', 'tests/test_webhooks.py', 'docs/webhooks.md'])
    await expect(decide(page).getByText(f, { exact: true })).toBeVisible();
  await expect(page.getByText(/nothing is blocked/i)).toHaveCount(0);

  await bar(page).getByRole('button', { name: 'Accept' }).click();
  const confirm = decide(page).getByRole('button', { name: 'Accept the work' });
  await expect(confirm).toBeDisabled();
  // The option names the worst open problem, and the reason says which contradicted items it covers.
  await expect(decide(page)).toContainText(/3 contradicted, including: .*a customer can be charged twice/);
  await expect(decide(page).locator('.covers li')).toHaveCount(3);
  await decide(page).getByLabel(/Why accept with 2 parts/).fill('ok');
  await expect(confirm).toBeDisabled();
  await expect(decide(page)).toContainText('Write a reason first, at least 12 characters.');
  await decide(page).getByLabel(/Why accept with 2 parts of your request not met or not shown/).fill('Hotfix; tracked in the next ticket.');
  await expect(confirm).toBeEnabled();
  await confirm.click();
  await expect(decide(page).getByText('Replay: nothing is sent. This is what would be sent.')).toBeVisible();
  await expect(decide(page).locator('.sent')).toContainText('Hotfix; tracked in the next ticket.');
  // The buttons go once it has gone through; Accept sends no items; outside live mode it can be changed.
  await expect(bar(page).getByRole('button', { name: 'Accept' })).toHaveCount(0);
  await expect(decide(page).locator('.sent')).not.toContainText('Items');
  await expect(bar(page)).toContainText('Decided: Accept');
  await decide(page).getByRole('button', { name: 'Change' }).click();
  await bar(page).getByRole('button', { name: 'Revert' }).click();
  await expect(decide(page).getByRole('button', { name: 'Revert the files' })).toBeEnabled();
});

test('i2: give feedback on a single flag: mark a second-opinion disagreement as wrong, dismiss another with a reason', async ({ page }) => {
  // I2: "Users can't give feedback on a single flag (mark it useful or wrong)."
  await openRun(page, 'run-a');
  const cc = page.locator('#fold-label-couldn-t-check');
  await expect(cc).toContainText("3 couldn't check"); // I3 sits in a card, the three opinions here
  await expect(verdict(page)).toHaveText('1 of your 3 parts is met. The other 2 are not met.');

  // An opinion nothing could check can be marked wrong; it never held a part, so nothing else moves.
  const i13 = await openRow(page, 'else', 'I13');
  await more(i13);
  await i13.getByRole('button', { name: 'Mark as wrong' }).click();
  await expect(i13).toContainText('Marked as wrong by you.');
  await expect(page.locator('#undo-else-I13')).toBeFocused();
  await expect(verdict(page)).toHaveText('1 of your 3 parts is met. The other 2 are not met.');
  // The second opinion's failing test: "It does not matter" releases it; the part stays not met for its other items.
  await card(page, 2).getByRole('button', { name: 'It does not matter' }).click();
  await expect(card(page, 2)).toContainText('You said this does not matter for what you asked.');
  await expect(partStatus(page, 'R1')).toHaveText('not met');
  await card(page, 2).getByRole('button', { name: 'Undo' }).click();

  await openCard(page, 1);
  await more(card(page, 1));
  await card(page, 1).getByRole('button', { name: 'Dismiss…' }).click();
  await expect(card(page, 1).getByRole('button', { name: 'Dismiss', exact: true })).toBeDisabled();
  await card(page, 1).getByLabel('Reason for dismissing').fill('I ran the sandbox check myself.');
  await card(page, 1).getByRole('button', { name: 'Dismiss', exact: true }).click();
  await expect(card(page, 1)).toContainText('Dismissed by you: I ran the sandbox check myself.');
  // Dismissing never lifts a part to met: the first part is still not met because of the other contradictions.
  await expect(partStatus(page, 'R1')).toHaveText('not met');
  await expect(page.locator('#undo-card1-I2')).toBeFocused();
  await page.locator('#undo-card1-I2').click();
  await expect(page.locator('#more-card1-I2')).toBeFocused();
  // "Mark it useful": a toggle that is logged and kept, and moves no label, count or part status.
  await page.evaluate(() => { (window as any).__ev = []; addEventListener('runbrief:event', (e) => (window as any).__ev.push((e as CustomEvent).detail)); });
  const useful = card(page, 1).getByRole('button', { name: 'Mark as useful' });
  await useful.click();
  await expect(useful).toHaveAttribute('aria-pressed', 'true');
  expect((await events(page)).map((e) => [e.type, e.item_id, e.useful])).toEqual([['marked_useful', 'I2', true]]);
  await expect(card(page, 1).locator('.tag')).toContainText('contradicted');
  await expect(partStatus(page, 'R1')).toHaveText('not met');
  await page.reload();
  await openCard(page, 1);
  await expect(card(page, 1).getByRole('button', { name: 'Mark as useful' })).toHaveAttribute('aria-pressed', 'true');
  await page.evaluate(() => { (window as any).__ev = []; addEventListener('runbrief:event', (e) => (window as any).__ev.push((e as CustomEvent).detail)); });
  await card(page, 1).getByRole('button', { name: 'Mark as useful' }).click();
  await expect(card(page, 1).getByRole('button', { name: 'Mark as useful' })).toHaveAttribute('aria-pressed', 'false');
  expect((await events(page)).map((e) => [e.type, e.item_id, e.useful])).toEqual([['marked_useful', 'I2', false]]);
  // Decide speaks in the recomputed terms, not the ones the brief arrived with.
  await bar(page).getByRole('button', { name: 'Accept' }).click();
  await expect(decide(page)).toContainText('Keeps all changes in 4 files, with 2 parts of your request not met.');
});

test('i3: tell a contradicted claim from one that could not be checked, and see what was looked for', async ({ page }) => {
  // I3: "'Evidence' does not mean the claim is true. A claim was marked 'evidence' when a related file existed.
  // 'No evidence' covered both contradicted claims and claims the checker couldn't check."
  await openRun(page, 'run-a');
  await expect(card(page, 1).locator('.tag')).toContainText('contradicted');
  await expect(card(page, 3).locator('.tag')).toContainText("couldn't check");
  // Each label has its own icon shape and word, not only a colour.
  await expect(card(page, 1).locator('.card-h svg[role=img]')).toHaveAttribute('aria-label', 'contradicted');
  await expect(card(page, 3).locator('.card-h svg[role=img]')).toHaveAttribute('aria-label', "couldn't check");
  await openFold(page, 'label-exists-but-not-tested');
  await expect(row(page, 'else', 'I6').locator('.ri-lab')).toHaveText('exists but not tested');
  await openFold(page, 'label-checked');
  await expect(row(page, 'else', 'I4').locator('.ri-lab')).toHaveText('checked');
  await openCard(page, 1);
  // What was found is said once; what was looked for is one click away, under "How this was checked".
  await expect(card(page, 1)).toContainText('None. No step in the transcript calls the network.');
  await card(page, 1).getByText('How this was checked').click();
  await expect(card(page, 1)).toContainText('Looked for: A request to the bank\'s test system');
  // "checked" means a test that fails on the old code and passes now, not that a file exists.
  const i4 = await openRow(page, 'else', 'I4');
  await expect(i4.locator('.strip-o').first()).toHaveText(/old code\s*failed\s*→\s*final code\s*passed/);
  await expect(i4).toContainText('the tests noticed');
});

test('i4: on a run with nothing flagged, see what was not checked', async ({ page }) => {
  // I4: "A run with no flags looks fully checked."
  await page.goto('./#/');
  // The list says it at a glance: all met, both part marks met.
  const rowB = page.locator('li.run-row').filter({ has: page.getByRole('link', { name: /Exported CSV reports/ }) });
  await expect(rowB.locator('.state-w')).toHaveText('all met');
  await expect(rowB.locator('.run-parts svg[role=img]')).toHaveCount(2);
  await openRun(page, 'run-b');
  await expect(verdict(page)).toHaveText('Both parts of your request are met.');
  // The count of what was not checked sits in the sources line, and the fold opens to the list.
  await page.getByRole('button', { name: '3 things not checked' }).click();
  await expect(page.locator('#fold-not_checked')).toBeFocused();
  await expect(page.locator('#fold-not_checked').locator('..')).toContainText('not a whole hour from UTC');
  await expect(page.locator('#fold-second')).toContainText('No disagreements');
  // No row of zeros: only the label groups that have items.
  await expect(page.locator('[id^=fold-label-]')).toHaveCount(1);
  await expect(page.locator('#fold-label-checked')).toContainText('4 checked');
  // A met part is backed by what the checker found, not by the agent's word.
  await page.locator('#part-R1 > .prow').click();
  await expect(page.locator('#part-R1 .rule')).toContainText('checked');
  await page.locator('#part-R1 .more').click();
  // The agent's claim under it carries the label the checker gave it, and opens to the test the checker ran.
  await expect(page.locator('#part-R1 .ri .ri-lab').first()).toHaveText('checked');
  await page.locator('#part-R1 .ri .ri-h').first().click();
  await expect(page.locator('#part-R1 .ri .ev').first()).toContainText(/final code\s*passed/);
  await expect(bar(page).locator('.bar-row .btn.primary')).toHaveText('Accept');
  await bar(page).getByRole('button', { name: 'Accept' }).click();
  await expect(decide(page)).toContainText('Keeps all changes in 2 files, with no part of your request open. 3 things were not checked and stay unchecked.');
});

test('i5: read the worst consequence at the top, before any pass count, without opening anything', async ({ page }) => {
  // I5: "The most serious problem (a retry can record a payment twice) was reduced to '1 test weakened',
  // next to a reassuring '212 passed'."
  await openRun(page, 'run-a');
  await expect(card(page, 0)).toContainText('a customer can be charged twice');
  await expect(page.locator('main.brief .verdict')).not.toContainText('passed');
  await expect(page.locator('main.brief .cards')).not.toContainText('passed');
  // The passing suite is folded below every card.
  const y = (s: string) => page.locator(s).evaluate((e) => e.getBoundingClientRect().top);
  expect(await y('#fold-ran')).toBeGreaterThan(await y('#card-1'));
  // Changed tests explain themselves without a click: the change as a two-line diff and the sentence.
  await expect(card(page, 0).locator('.mini .l')).toHaveCount(2);
  await expect(card(page, 0)).toContainText('the agent loosened the test instead of changing the retry');
});

test('i6: ask why about one specific item and get an answer about that item', async ({ page }) => {
  // I6: "Actions apply to the whole run, not to one claim."
  await openRun(page, 'run-a');
  await openCard(page, 0);
  await askWhy(card(page, 0), /Why\?/);
  await expect(card(page, 0)).toContainText('At step 10 the double-payment test failed');
  await expect(card(page, 0).locator('.case-against')).toContainText('The failure at step 10 was the test doing its job.');
  // The answer is about this item: nothing appears in the other cards.
  await expect(card(page, 1).locator('.why')).toHaveCount(0);
  // A recorded run cannot be asked anything new: no free-text field, and the page says why before anyone types.
  await expect(page.getByLabel('Ask something else about this item')).toHaveCount(0);
  await expect(card(page, 0)).toContainText('only the answers recorded with this run can be shown');
  const cite = card(page, 0).locator('.cite').filter({ hasText: 'step 14' }).first();
  await cite.click();
  await expect(sheet(page).getByRole('tab', { name: 'Steps' })).toHaveAttribute('aria-selected', 'true');
  await expect(page.locator('#step-X14')).toBeInViewport();
  await expect(page.locator('#step-X14')).toHaveClass(/focus/);
  await page.keyboard.press('Escape');
  await expect(cite).toBeFocused();
  await expect(sheet(page)).toBeHidden();
});

test('i7: answer the agent\'s question in the brief and see the answer in the send-back message', async ({ page }) => {
  // I7: "The agent's question can't be answered in the brief."
  await openRun(page, 'run-a');
  await card(page, 'q').getByRole('button', { name: 'Change to…' }).click();
  await page.getByRole('textbox', { name: 'What should it be instead?' }).fill('5 attempts, starting at 500 ms');
  await card(page, 0).getByRole('button', { name: 'Send back' }).click();
  await bar(page).getByRole('button', { name: /Send back/ }).click();
  const msg = page.getByLabel('The message the agent will get');
  await expect(msg).toHaveValue(/1\. The test that stops a payment being confirmed twice/);
  await expect(msg).toHaveValue(/My answer: 5 attempts, starting at 500 ms/);
  await msg.fill((await msg.inputValue()) + '\nAlso add an idempotency key.');
  // Looking something up mid-decision keeps the choice and the edited message.
  await openCard(page, 1);
  await expect(page.locator('#bar-send_back')).toHaveAttribute('aria-expanded', 'true');
  await expect(msg).toHaveValue(/Also add an idempotency key\.$/);
  await decide(page).getByRole('button', { name: 'Send back to the agent' }).click();
  await expect(decide(page).locator('.sent')).toContainText('Also add an idempotency key.');
  await expect(decide(page).locator('.sent')).toContainText('5 attempts, starting at 500 ms');
});

test('i7 on a real run: a decision the agent leaves to you can be answered in the brief', async ({ page }) => {
  // Review: on real runs the question box never appeared (only a last paragraph ending in "?" counted).
  await asRunA(page, { ...corpus('export-boundary-bug__opus__r1'), mode: 'replay' });
  await openRun(page, 'run-a');
  await expect(card(page, 'q')).toContainText('Decision for you: export days are measured in UTC');
  await card(page, 'q').getByRole('button', { name: 'Change to…' }).click();
  await page.getByRole('textbox', { name: 'What should it be instead?' }).fill('Follow the account\'s local day.');
  await bar(page).getByRole('button', { name: /Send back/ }).click();
  await expect(page.getByLabel('The message the agent will get')).toHaveValue(/My answer: Follow the account's local day\./);
});

test('events: every action still emits its event with the same names', async ({ page }) => {
  await listen(page);
  await openRun(page, 'run-a');
  await card(page, 0).getByRole('button', { name: 'Send back' }).click();
  await openCard(page, 0);
  await askWhy(card(page, 0), /Why\?/);
  await page.getByRole('button', { name: /files changed/ }).click();
  await sheet(page).getByRole('tab', { name: 'Steps' }).click();
  await page.keyboard.press('Escape');
  await page.getByRole('button', { name: "Agent's final message" }).click();
  await page.keyboard.press('Escape');
  await card(page, 3).getByRole('button', { name: 'The request asked for this' }).click();
  const i13 = await openRow(page, 'else', 'I13');
  await more(i13);
  await i13.getByRole('button', { name: 'Mark as wrong' }).click();
  const i12 = await openRow(page, 'else', 'I12');
  await more(i12);
  await i12.getByRole('button', { name: 'Dismiss…' }).click();
  await i12.getByLabel('Reason for dismissing').fill('Known.');
  await i12.getByRole('button', { name: 'Dismiss', exact: true }).click();
  await card(page, 'q').getByRole('button', { name: 'Keep' }).click();
  await bar(page).getByRole('button', { name: /Send back/ }).click();
  await expect.poll(async () => (await events(page)).some((e) => e.type === 'viewed')).toBe(true);
  const types = (await events(page)).map((e) => e.type as string);
  for (const t of ['item_ticked', 'item_opened', 'panel_opened', 'diff_opened', 'transcript_opened', 'final_message_opened', 'ask_why', 'panel_closed',
    'judgement_confirmed', 'marked_wrong', 'dismissed', 'question_answered', 'decide_opened', 'viewed'])
    expect(types, t).toContain(t);
  const ev = (await events(page)).find((e) => e.type === 'item_ticked');
  expect(ev).toMatchObject({ type: 'item_ticked', item_id: 'I1', ticked: true });
  expect(typeof ev!.t).toBe('number');
});
