import { cleanQuote, readFailure } from './Items';
import { describe, expect, it } from 'vitest';
import { diffLines, parseHunk } from './viewers';

describe('diff rows', () => {
  it('numbers old and new lines from the hunk start and keeps the @@ context as caption', () => {
    const { ctx, rows } = parseHunk({ id: 'F1.H1', kind: 'hunk', old_start: 10, new_start: 12, text: '@@ -10,3 +12,3 @@ def retry():\n a = 1\n-b = 2\n+b = 3\n c = 4\n' } as never, 'py');
    expect(ctx).toBe('def retry():');
    expect(rows.map((r) => [r.t, r.o, r.n])).toEqual([['ctx', 10, 12], ['del', 11, undefined], ['add', undefined, 13], ['ctx', 12, 14]]);
  });

  it('marks only the changed word inside a paired line, even inside a string', () => {
    const rows = diffLines("x = 'one two three'", "x = 'one TWO three'", 'py');
    const del = rows.find((r) => r.t === 'del')!, add = rows.find((r) => r.t === 'add')!;
    expect(del.toks.filter((_, i) => del.chg![i]).map((t) => t.t)).toEqual(['two']);
    expect(add.toks.filter((_, i) => add.chg![i]).map((t) => t.t)).toEqual(['TWO']);
  });

  it('does not pair lines that share too little', () => {
    const rows = diffLines('alpha beta gamma', 'completely different words here', '');
    expect(rows.every((r) => !r.chg)).toBe(true);
  });
});

describe('readFailure', () => {
  const out = 'AssertionError: assert (200, 1) == (422, 0)\n  \n  At index 0 diff: 200 != 422\n  Use -v to get more diff';
  it('keeps the assertion and index lines, drops hints, and reads got / expected against a literal', () => {
    const f = readFailure(out, '    assert (response.status_code, fake_bank.confirm_calls) == (422, 0)\n');
    expect(f).toEqual({ head: 'AssertionError: assert (200, 1) == (422, 0)', index: 'At index 0 diff: 200 != 422', got: '(200, 1)', expected: '(422, 0)' });
  });
  it('says nothing about got / expected when the right side is not a literal', () => {
    const f = readFailure('AssertionError: assert 2 == 1\n +  where 2 = len(x)', '    assert len(confirmations_for(e)) == expected\n');
    expect(f.got).toBeUndefined();
    expect(f.head).toBe('AssertionError: assert 2 == 1');
  });
});

describe('cleanQuote', () => {
  it('drops list and heading marks at line starts, emphasis and code ticks, and nothing else', () => {
    expect(cleanQuote("- **Only `payment.settled` is checked.** Failed payments move no money")).toBe('Only payment.settled is checked. Failed payments move no money');
    expect(cleanQuote('1. First\n## Second\n* third - not a marker')).toBe('First\nSecond\nthird - not a marker');
  });
});
