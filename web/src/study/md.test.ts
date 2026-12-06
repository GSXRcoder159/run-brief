import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { Markdown } from './md';

const html = (src: string) => renderToStaticMarkup(createElement(Markdown, { src }));

describe('markdown inline', () => {
  it('renders code inside bold and italic as code, with no backticks left', () => {
    expect(html('**Only `payment.settled` is checked.** Failed payments')).toBe('<p><b>Only <code>payment.settled</code> is checked.</b> Failed payments</p>');
    expect(html('*see `x`*')).toBe('<p><em>see <code>x</code></em></p>');
  });
  it('injects no HTML', () => {
    expect(html('<b>x</b>')).toBe('<p>&lt;b&gt;x&lt;/b&gt;</p>');
  });
});
