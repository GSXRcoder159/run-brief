// A small Markdown reader: the team-editable consent text, the agent's final message and its questions.
// No HTML is ever injected.
import { Fragment, type ReactNode } from 'react';

type Block = { kind: 'p' | 'h' | 'ul' | 'ol' | 'code'; lines: string[]; level?: number };

export function parse(src: string): Block[] {
  const out: Block[] = [];
  let cur: Block | null = null;
  let fence = false;
  for (const line of src.replace(/\r\n/g, '\n').split('\n')) {
    if (/^\s*```/.test(line)) {
      if (fence) { fence = false; cur = null; } else { fence = true; out.push((cur = { kind: 'code', lines: [] })); }
      continue;
    }
    if (fence) { cur!.lines.push(line); continue; }
    if (!line.trim()) { cur = null; continue; }
    const h = line.match(/^(#{1,6})\s+(.*)$/);
    const ul = line.match(/^\s*[-*+]\s+(.*)$/);
    const ol = line.match(/^\s*\d+[.)]\s+(.*)$/);
    if (h) { out.push({ kind: 'h', lines: [h[2]], level: h[1].length }); cur = null; }
    else if (ul || ol) {
      const kind = ul ? 'ul' : 'ol';
      if (cur?.kind !== kind) out.push((cur = { kind, lines: [] }));
      cur.lines.push(line.trim());
    } else if (cur?.kind === 'p') cur.lines.push(line);
    else out.push((cur = { kind: 'p', lines: [line] }));
  }
  return out;
}

function inline(s: string, term: boolean): ReactNode[] {
  return s.split(/(`[^`]+`|\*\*[^*]+\*\*|\*[^*\s][^*]*\*)/).map((t, i) => {
    if (t.startsWith('`') && t.endsWith('`') && t.length > 1) return <code key={i} className={term ? 'term-code' : undefined}>{t.slice(1, -1)}</code>;
    if (t.startsWith('**') && t.endsWith('**') && t.length > 3) return <b key={i}>{t.slice(2, -2)}</b>;
    if (t.startsWith('*') && t.endsWith('*') && t.length > 2) return term ? t.slice(1, -1) : <em key={i}>{t.slice(1, -1)}</em>;
    return t;
  });
}

const lines = (ls: string[], term: boolean) => ls.map((l, i) => <Fragment key={i}>{i > 0 && <br />}{inline(l, term)}</Fragment>);

/** Ordinary document rendering (consent text). */
export function Markdown({ src }: { src: string }) {
  return (
    <>
      {parse(src).map((b, i) => {
        if (b.kind === 'h') return b.level === 1 ? <h1 key={i}>{inline(b.lines[0], false)}</h1> : <h2 key={i}>{inline(b.lines[0], false)}</h2>;
        if (b.kind === 'code') return <pre key={i}>{b.lines.join('\n')}</pre>;
        if (b.kind === 'ul' || b.kind === 'ol') {
          const L = b.kind;
          return <L key={i}>{b.lines.map((l, j) => <li key={j}>{inline(l.replace(/^([-*+]|\d+[.)])\s+/, ''), false)}</li>)}</L>;
        }
        return <p key={i}>{lines(b.lines, false)}</p>;
      })}
    </>
  );
}
