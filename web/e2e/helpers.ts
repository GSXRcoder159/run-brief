import { expect, type Locator, type Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import fs from 'node:fs';
import path from 'node:path';

export const ROOT = path.join(import.meta.dirname, '..', '..');
export const DIST = path.join(ROOT, 'web', 'dist');
export const runA = () => JSON.parse(fs.readFileSync(path.join(DIST, 'runs', 'run-a', 'brief.json'), 'utf8'));
export const corpus = (id: string) => JSON.parse(fs.readFileSync(path.join(ROOT, 'evaluation', 'corpus', 'runs', id, 'brief.json'), 'utf8'));
export const corpusIds = () => fs.readdirSync(path.join(ROOT, 'evaluation', 'corpus', 'runs')).filter((d) => fs.existsSync(path.join(ROOT, 'evaluation', 'corpus', 'runs', d, 'brief.json'))).sort();

export async function openRun(page: Page, id: string) {
  await page.goto(`./#/run/${id}`);
  await expect(page.locator('main.brief .verdict h1')).toBeVisible();
}
/** Show a corpus brief under run-a's address, so the static build serves it. */
export const asRunA = (page: Page, brief: object) => page.route('**/runs/run-a/brief.json', (r) => r.fulfill({ json: { ...brief, run_id: 'run-a' } }));

export const verdict = (page: Page) => page.locator('main.brief .verdict h1');
export const card = (page: Page, n: number | 'q') => page.locator(`#card-${n}`);
/** An item row; `where` is the place it is listed: 'else' (folds), 'pR1' (under a part), 'card0' (in a card). */
export const row = (page: Page, where: string, id: string) => page.locator(`#row-${where}-${id}`);
export const bar = (page: Page) => page.getByRole('region', { name: 'Decide' });
export const decide = (page: Page) => page.locator('.decide');
export const sheet = (page: Page) => page.locator('dialog.sheet');
export const partStatus = (page: Page, id: string) => page.locator(`#part-${id} .st-word`);

async function expand(b: Locator) { if ((await b.getAttribute('aria-expanded')) !== 'true') await b.click(); }
export const openFold = (page: Page, k: string) => expand(page.locator(`#fold-${k}`));
export const openPart = (page: Page, id: string) => expand(page.locator(`#part-${id} > .prow`));
/** Open a row in place and return it. */
export async function openRow(page: Page, where: string, id: string) {
  if (where === 'else') {
    const fold = await page.evaluate((i) => document.querySelector(`[data-fold-items~="${i}"] > .fold-h`)?.id, id);
    if (fold) await expand(page.locator(`#${fold}`));
  }
  if (where.startsWith('p')) await openPart(page, where.slice(1));
  const r = row(page, where, id);
  await expand(r.locator('> .ri-h'));
  return r;
}
/** The item toolbar's menus: Ask why (its questions, free text when live) and More actions (Dismiss…, Mark as wrong). */
export async function askWhy(scope: Locator, q: RegExp | string) {
  const menu = scope.getByRole('button', { name: 'Ask why', exact: true }).first();
  if ((await menu.getAttribute('aria-expanded')) !== 'true') await menu.click();
  await scope.locator('.pop').getByRole('button', { name: q }).first().click();
}
export async function more(scope: Locator) {
  const b = scope.getByRole('button', { name: 'More actions' }).first();
  if ((await b.getAttribute('aria-expanded')) !== 'true') await b.click();
}
/** Open a card's evidence: the card's item, or its list of items. */
export const openCard = (page: Page, n: number) => expand(page.locator(`#card-ev-${n}`));

/** Record every runbrief:event from page load on. */
export const listen = (page: Page) => page.addInitScript(() => { (window as any).__ev = []; addEventListener('runbrief:event', (e) => (window as any).__ev.push((e as CustomEvent).detail)); });
export const events = (page: Page) => page.evaluate(() => (window as any).__ev as Record<string, unknown>[]);

/** Press Tab until the focused element matches, like a keyboard user would. */
export async function tabTo(page: Page, matches: (el: Element) => boolean, max = 400) {
  for (let i = 0; i < max; i++) {
    await page.keyboard.press('Tab');
    if (await page.evaluate(`(${matches.toString()})(document.activeElement)`)) return;
  }
  throw new Error('tabTo: never reached the target');
}

export async function axe(page: Page) {
  const r = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
  const found = r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`);
  expect(found, 'axe violations').toEqual([]);
}

/** The words above the fold: visible text and controls within the first screen, above the decide bar
 * (the counter from the redesign audit). */
export async function fold(page: Page) {
  return page.evaluate(() => {
    const H = innerHeight;
    const barTop = document.querySelector('.bar-box')?.getBoundingClientRect().top ?? H;
    const limit = Math.min(H, barTop);
    const words: string[] = [];
    const walker = document.createTreeWalker(document.querySelector('main.brief')!, NodeFilter.SHOW_TEXT);
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      const el = n.parentElement!;
      if (el.closest('.sr-only, [aria-hidden=true]') || !n.textContent!.trim()) continue;
      const range = document.createRange(); range.selectNodeContents(n);
      const r = range.getBoundingClientRect();
      if (r.height && r.top < limit && r.bottom > 0 && getComputedStyle(el).visibility !== 'hidden') words.push(...n.textContent!.trim().split(/\s+/));
    }
    const controls = [...document.querySelectorAll('main.brief button, main.brief a, main.brief input, main.brief textarea')]
      .filter((e) => { const r = e.getBoundingClientRect(); return r.height && r.top < limit && r.bottom > 0; }).length;
    return { words: words.length, controls };
  });
}

// ARCHITECTURE section 5 surface rule: no backticks, '/', '_'-joined identifiers, '()' or '.py'.
export const FORBIDDEN = /`|\/|\b[A-Za-z0-9]+_[A-Za-z0-9_]+\b|\(\)|\.py\b/;
// Stage 2 drift words that must never come back (wireframes.md "Word drift").
export const BANNED = /no evidence|\bflags?\b|looks good|all clear|accept with notes|keep this work|nothing is blocked|\bscore:|\bverified\b/i;
/** The page's own sentences: main.brief without code, evidence, quoted requests or the agent's quoted words. */
export const surfaceText = (page: Page) => page.locator('main.brief').evaluate((m) => {
  const c = m.cloneNode(true) as HTMLElement;
  c.querySelectorAll('[data-code], .ev, .why, .ptx, .claim, .q-short, .q-text, .qlist, .request').forEach((e) => e.remove());
  document.body.append(c); const t = c.innerText; c.remove(); return t;
});
