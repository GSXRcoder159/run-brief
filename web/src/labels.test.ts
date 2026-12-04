import { describe, expect, test } from 'vitest';
import shared from '../../tests/fixtures/labels/cases.json';
import { compute, type LabelItem, type UserActions } from './labels';

describe('labels.ts against tests/fixtures/labels/cases.json', () => {
  test('has at least 15 cases', () => expect(shared.cases.length).toBeGreaterThanOrEqual(15));
  for (const c of shared.cases) {
    test(c.name, () => {
      const got = compute(c.requirements, c.items as LabelItem[], c.actions as UserActions);
      expect(got).toEqual(c.expected);
    });
  }
});

// labels.ts compares these literals; words.json must not drift from them (ARCHITECTURE section 8).
test('the label and status words labels.ts uses are the ones in words.json', async () => {
  const { W } = await import('./words');
  const same = (o: Record<string, string>) => Object.entries(o).every(([k, v]) => k === v);
  expect(same(W.labels) && same(W.statuses)).toBe(true);
});
