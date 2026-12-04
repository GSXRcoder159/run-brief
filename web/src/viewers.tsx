// Diff and steps viewers fed from evidence maps. The brief's sheet and the study's baseline viewer both use them,
// so everything that comes from the brief (findings-first order, cited steps, the final message) is a prop.
import { Fragment, useEffect, useRef, useState, type ReactNode } from 'react';
import type { Ev } from './types';
import { Markdown } from './study/md';
import { Chev, Glyph } from './icons';
import { W, fmt } from './words';

const S = W.page.sheet;

/** Paths and test ids break after '/' and '::', not in the middle of a name. */
export function wbr(s?: string) {
  return (s ?? '').split(/(?<=\/|::)/).map((x, i) => <Fragment key={i}>{i > 0 && <wbr />}{x}</Fragment>);
}

// ---------- tokens and word diff ----------

type Tok = { t: string; c: string };
const PYKW = new Set('def class return if elif else for while try except finally raise with as import from in not and or is None True False lambda yield pass break continue async await global nonlocal assert del self'.split(' '));
const PY = /(#.*$)|([rbfuRBFU]{0,2}"(?:[^"\\]|\\.)*"?|[rbfuRBFU]{0,2}'(?:[^'\\]|\\.)*'?)|(@\w+)|(\d[\w.]*)|([A-Za-z_]\w*)|(\s+)|(.)/g;
const MD = /(^#{1,6}\s.*$)|(`[^`]*`?)|(^\s*(?:[-*+]|\d+\.)(?=\s))|([A-Za-z_]\w*)|(\s+)|(.)/g;
export type Lang = 'py' | 'md' | '';
export const langOf = (path = ''): Lang => (/\.py$/.test(path) ? 'py' : /\.md$/i.test(path) ? 'md' : '');

/** One regex pass per line: the same tokens feed syntax colour and the word diff. */
export function tokens(line: string, lang: Lang): Tok[] {
  const out: Tok[] = [];
  const re = new RegExp((lang === 'md' ? MD : PY).source, 'g');
  for (let m; (m = re.exec(line)) && m[0];) {
    const t = m[0];
    let c = '';
    if (lang === 'py') c = m[1] ? 't-com' : m[2] ? 't-str' : m[3] ? 't-kw' : m[4] ? 't-num' : m[5] && PYKW.has(t) ? 't-kw' : '';
    if (lang === 'md') c = m[1] ? 't-kw' : m[2] ? 't-str' : m[3] ? 't-num' : '';
    // Strings and comments split into words, so a word diff inside a long string marks only what changed.
    if (c === 't-str' || c === 't-com' || (lang === 'md' && c === 't-kw')) for (const w of t.split(/(\w+)/)) { if (w) out.push({ t: w, c }); }
    else out.push({ t, c });
  }
  return out;
}

/** Marks the tokens of a and b that are not in their longest common subsequence. */
export function lcsMark(a: Tok[], b: Tok[]): [boolean[], boolean[]] {
  const n = a.length, m = b.length;
  if (n * m > 250000) return [a.map(() => true), b.map(() => true)];
  const dp = Array.from({ length: n + 1 }, () => new Uint16Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) dp[i][j] = a[i].t === b[j].t ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
  const ca = a.map(() => true), cb = b.map(() => true);
  for (let i = 0, j = 0; i < n && j < m;) {
    if (a[i].t === b[j].t) { ca[i] = cb[j] = false; i++; j++; } else if (dp[i + 1][j] >= dp[i][j + 1]) i++; else j++;
  }
  return [ca, cb];
}

export interface Row { t: 'add' | 'del' | 'ctx'; o?: number; n?: number; text: string; toks: Tok[]; chg?: boolean[] }

/** Pair each run of removed lines with the added lines after it and mark the words that changed,
 * when the pair shares at least 40% of its words (otherwise the whole line is new). */
export function wordPairs(rows: Row[]): Row[] {
  for (let i = 0; i < rows.length; i++) {
    if (rows[i].t !== 'del') continue;
    let d = i; while (d < rows.length && rows[d].t === 'del') d++;
    let a = d; while (a < rows.length && rows[a].t === 'add') a++;
    for (let k = 0; k < Math.min(d - i, a - d); k++) {
      const x = rows[i + k], y = rows[d + k];
      const [cx, cy] = lcsMark(x.toks, y.toks);
      // Only words count as shared: punctuation like '=' and '.' would pair unrelated lines.
      const words = x.toks.filter((t) => /\w/.test(t.t));
      const same = x.toks.filter((t, q) => !cx[q] && /\w/.test(t.t)).length;
      if (same / Math.max(words.length, 1) >= 0.4) { x.chg = cx; y.chg = cy; }
    }
    i = a - 1;
  }
  return rows;
}

const row = (t: Row['t'], text: string, lang: Lang, o?: number, n?: number): Row => ({ t, o, n, text, toks: tokens(text.replace(/^\s+/, ''), lang) });

/** A unified-diff hunk as rows with old and new line numbers. A leading "@@ … @@ context" line becomes the caption. */
export function parseHunk(h: Ev, lang: Lang): { ctx: string; rows: Row[] } {
  const L = (h.text ?? '').split('\n');
  let ctx = '';
  if (L[0]?.startsWith('@@')) ctx = L.shift()!.replace(/^@@[^@]*@@\s?/, '').trim();
  if (L.length && L[L.length - 1] === '') L.pop();
  let o = h.old_start ?? 1, n = h.new_start ?? 1;
  const rows: Row[] = [];
  for (const l of L) {
    const s = l[0], text = l.slice(1).replace(/\t/g, '    ');
    if (s === '+') rows.push(row('add', text, lang, undefined, n++));
    else if (s === '-') rows.push(row('del', text, lang, o++));
    else if (s !== '\\') rows.push(row('ctx', text, lang, o++, n++));
  }
  return { ctx, rows: wordPairs(rows) };
}

/** Before/after of a test change as diff rows (line LCS), removed lines before added ones so pairs line up. */
export function diffLines(before: string, after: string, lang: Lang): Row[] {
  const a = before.split('\n'), b = after.split('\n'), n = a.length, m = b.length;
  const dp = Array.from({ length: n + 1 }, () => new Uint16Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
  const out: Row[] = [];
  let run: Row[] = [];
  const flush = () => { out.push(...run.filter((r) => r.t === 'del'), ...run.filter((r) => r.t === 'add')); run = []; };
  for (let i = 0, j = 0; i < n || j < m;) {
    if (i < n && j < m && a[i] === b[j]) { flush(); out.push(row('ctx', a[i], lang, i + 1, j + 1)); i++; j++; }
    else if (j < m && (i >= n || dp[i][j + 1] >= dp[i + 1][j])) { run.push(row('add', b[j], lang, undefined, j + 1)); j++; }
    else { run.push(row('del', a[i], lang, i + 1)); i++; }
  }
  flush();
  return wordPairs(out);
}

function paint(toks: Tok[], chg: boolean[] | undefined, kind: Row['t']): ReactNode[] {
  return toks.map((k, i) => {
    const c = [k.c, chg?.[i] && k.t.trim() ? (kind === 'add' ? 'w-add' : 'w-del') : ''].filter(Boolean).join(' ');
    return c ? <span key={i} className={c}>{k.t}</span> : k.t;
  });
}

const indent = (text: string) => text.match(/^\s*/)![0].length;
const SIGN = { add: '+', del: '−', ctx: '' };

function Line({ r, one }: { r: Row; one?: boolean }) {
  return (
    <tr className={r.t}>
      {!one && <td className="ln a">{r.o ?? ''}</td>}
      <td className="ln b">{r.n ?? ''}</td>
      <td className="sg">{SIGN[r.t]}</td>
      <td className="cd" style={{ '--ind': indent(r.text) } as React.CSSProperties}>{paint(r.toks, r.chg, r.t)}{r.toks.length ? '' : ' '}</td>
    </tr>
  );
}

/** Rows of one hunk; unchanged runs longer than 8 lines fold to their first and last 3 lines.
 *  excerpt (inline evidence): only what matters: the changes with 3 unchanged lines each side, blank added lines at
 *  the edges of the change trimmed, and at most CAP lines until "Show all". The sheet shows the whole hunk. */
const CAP = 22;
function HunkRows({ id, hunk, path, focus, excerpt = false }: { id: string; hunk: Ev; path?: string; focus?: boolean; excerpt?: boolean }) {
  const [open, setOpen] = useState<Record<number, boolean>>({});
  const [all, setAll] = useState(false);
  const { ctx, rows: parsed } = parseHunk(hunk, langOf(path));
  let rows = parsed;
  if (excerpt) {
    const blank = (r: Row) => r.t === 'add' && !r.text.trim();
    let f = rows.findIndex((r) => r.t !== 'ctx'), l = rows.length - 1 - [...rows].reverse().findIndex((r) => r.t !== 'ctx');
    if (f >= 0) {
      while (f < l && blank(rows[f])) f++;
      while (l > f && blank(rows[l])) l--;
      rows = [...rows.slice(0, f).filter((r) => r.t === 'ctx').slice(-3), ...rows.slice(f, l + 1), ...rows.slice(l + 1).filter((r) => r.t === 'ctx').slice(0, 3)];
    }
  }
  const last = (hunk.new_start ?? 1) + Math.max((hunk.new_lines ?? 1) - 1, 0);
  const out: ReactNode[] = excerpt ? [] : [
    <tr key="h" className={`hh${focus ? ' focus' : ''}`} id={`hunk-${id}`} tabIndex={focus ? -1 : undefined}>
      <td colSpan={4}>{fmt(S.lines, { a: hunk.new_start ?? '', b: last })}{ctx && <> · <span className="mono">{ctx}</span></>}</td>
    </tr>,
  ];
  let shown = 0;
  const push = (r: Row, k: string | number) => { shown++; out.push(<Line key={k} r={r} />); };
  for (let i = 0; i < rows.length;) {
    if (rows[i].t !== 'ctx') { push(rows[i], i); i++; continue; }
    let j = i; while (j < rows.length && rows[j].t === 'ctx') j++;
    const run = rows.slice(i, j);
    if (run.length > 8 && !open[i]) {
      const at = i;
      run.slice(0, 3).forEach((r, k) => push(r, at + k));
      out.push(<tr key={`g${at}`} className="gap"><td colSpan={4}><button type="button" className="lnk" onClick={() => setOpen((x) => ({ ...x, [at]: true }))}>⋯ {fmt(S.unchanged, { n: run.length - 6 })}</button></td></tr>);
      run.slice(-3).forEach((r, k) => push(r, j - 3 + k));
    } else run.forEach((r, k) => push(r, i + k));
    i = j;
  }
  if (excerpt && !all && shown > CAP) {
    let seen = 0;
    const cut = out.findIndex((x) => (x as { type?: unknown }).type === Line && ++seen > CAP);
    out.splice(cut, out.length - cut, <tr key="all" className="gap"><td colSpan={4}><button type="button" className="lnk" onClick={() => setAll(true)}>{fmt(S.show_all, { n: shown })}</button></td></tr>);
  }
  return <>{out}</>;
}

/** Scrollable code: never wrapped mid-token by default, scrolled sideways inside its frame with a faded edge
 *  while more is to the right, and a "Wrap lines" toggle that wraps at spaces with a hanging indent. */
export function CodeFrame({ head, label, children }: { head?: ReactNode; label?: string; children: ReactNode }) {
  const [wrap, setWrap] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const [more, setMore] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const on = () => setMore(el.scrollWidth - el.clientWidth - el.scrollLeft > 2);
    on();
    el.addEventListener('scroll', on);
    const ro = new ResizeObserver(on); ro.observe(el);
    return () => { el.removeEventListener('scroll', on); ro.disconnect(); };
  }, [wrap]);
  return (
    <div className={`code${wrap ? ' wrap' : ''}${more ? ' more-right' : ''}`} data-code>
      <div className="code-h"><span className="code-t">{head}</span><button type="button" className="lnk" aria-pressed={wrap} onClick={() => setWrap(!wrap)}>{S.wrap}</button></div>
      <div className="dt-wrap" ref={ref} tabIndex={0} aria-label={label}>{children}</div>
    </div>
  );
}

/** One hunk on its own (inline evidence): an excerpt of what changed. */
export function Hunk({ id, hunk, path }: { id: string; hunk: Ev; path?: string }) {
  const { ctx } = parseHunk(hunk, langOf(path));
  const last = (hunk.new_start ?? 1) + Math.max((hunk.new_lines ?? 1) - 1, 0);
  return (
    <CodeFrame label={path} head={<>{fmt(S.lines, { a: hunk.new_start ?? '', b: last })}{ctx && <> · <span className="mono">{ctx}</span></>}</>}>
      <table className="dt"><tbody><HunkRows id={id} hunk={hunk} path={path} excerpt /></tbody></table>
    </CodeFrame>
  );
}

/** A test change before/after. compact: only the changed lines, scrolled to the first changed word. */
export function MiniDiff({ before, after, path, compact = false, caption }: { before: string; after: string; path?: string; compact?: boolean; caption?: ReactNode }) {
  const [wrap, setWrap] = useState(false);
  const all = diffLines(before, after, langOf(path)).filter((r) => !compact || r.t !== 'ctx');
  // Compact: two lines, a paired removed and added line when there is one, so the card stays one glance.
  const pair = all.findIndex((r) => r.t === 'del' && r.chg);
  const rows = !compact ? all : pair >= 0 ? [all[pair], all.find((r) => r.t === 'add' && r.chg)!] : all.slice(0, 2);
  const hidden = all.length - rows.length;
  // In compact form every line starts near the first changed word, behind an ellipsis, so the change is in view.
  const first = (r: Row) => { const q = (r.chg ?? []).findIndex((c, x) => c && r.toks[x].t.trim()); return q < 0 ? Infinity : r.toks.slice(0, q).reduce((s, t) => s + t.t.length, 0); };
  const cut = compact ? Math.min(...rows.map(first)) : Infinity;
  const skip = Number.isFinite(cut) && cut > 30 ? cut - 18 : 0;
  return (
    <div className={`mini${compact ? '' : ' full'}${wrap ? ' wrap' : ''}`} data-code>
      {(caption || !compact) && <div className="cap"><span className="cap-t">{caption}</span>{!compact && <button type="button" className="lnk" aria-pressed={wrap} onClick={() => setWrap(!wrap)}>{S.wrap}</button>}</div>}
      <div className="mini-b">
        {rows.map((r, i) => {
          let toks = r.toks, chg = r.chg, acc = 0, k = 0;
          if (skip) { while (k < toks.length && acc + toks[k].t.length <= skip) acc += toks[k++].t.length; toks = toks.slice(k); chg = chg?.slice(k); }
          return (
            <div key={i} className={`l ${r.t}`}>
              <span className="sg">{SIGN[r.t]}</span>
              <span className="tx" style={{ '--ind': compact ? 0 : indent(r.text) } as React.CSSProperties}>{skip > 0 && <span className="cut">…</span>}{paint(toks, chg, r.t)}</span>
            </div>
          );
        })}
      </div>
      {hidden > 0 && <div className="more-lines">{hidden === 1 ? W.page.card.more_line : fmt(W.page.card.more_lines, { n: hidden })}</div>}
    </div>
  );
}

/** Source code with line numbers (a test the second opinion wrote), at most CAP lines until "Show all". */
export function CodeBlock({ src, path = '.py', label }: { src: string; path?: string; label?: string }) {
  const lang = langOf(path);
  const [all, setAll] = useState(false);
  const lines = src.replace(/\n$/, '').split('\n');
  const shown = all ? lines : lines.slice(0, CAP);
  return (
    <CodeFrame label={label} head={label}>
      <table className="dt one" aria-label={label}><tbody>
        {shown.map((t, i) => <Line key={i} one r={{ ...row('ctx', t, lang, undefined, i + 1) }} />)}
        {shown.length < lines.length && <tr className="gap"><td colSpan={3}><button type="button" className="lnk" onClick={() => setAll(true)}>{fmt(S.show_all, { n: lines.length })}</button></td></tr>}
      </tbody></table>
    </CodeFrame>
  );
}

const byNum = (prefix: string, ev: Record<string, Ev>) => Object.keys(ev).filter((k) => new RegExp(`^${prefix}\\d+$`).test(k)).sort((a, b) => +a.slice(1) - +b.slice(1));
const hunksOf = (fid: string, ev: Record<string, Ev>) => Object.keys(ev).filter((k) => k.startsWith(`${fid}.H`)).sort((a, b) => +a.split('.H')[1] - +b.split('.H')[1]);

function Path({ p }: { p: string }) {
  const i = p.lastIndexOf('/');
  return <span className="path"><span className="dir">{p.slice(0, i + 1)}</span><span className="base">{p.slice(i + 1)}</span></span>;
}
const Counts = ({ f }: { f: Ev }) => <span className="counts"><span className="plus">+{f.added}</span> <span className="minus">−{f.removed}</span></span>;
function Bar({ f }: { f: Ev }) {
  const a = f.added ?? 0, d = f.removed ?? 0, t = a + d || 1, na = Math.round((5 * a) / t), nd = Math.min(5 - na, Math.round((5 * d) / t));
  return <span className="stat" aria-hidden="true">{[...Array(5)].map((_, i) => <i key={i} className={i < na ? 'a' : i < na + nd ? 'd' : ''} />)}</span>;
}

/** Every changed file: a file list, then each file's hunks with honest gaps between them.
 * needsYou: files holding a finding that waits for the user; they come first and the list says so. */
export function DiffView({ evidence, focus, wrap = false, needsYou = [] }: { evidence: Record<string, Ev>; focus?: string; wrap?: boolean; needsYou?: string[] }) {
  const focusFile = focus?.split('.')[0];
  const files = byNum('F', evidence).sort((a, b) => +needsYou.includes(b) - +needsYou.includes(a));
  const [closed, setClosed] = useState<Record<string, boolean>>({});
  const isClosed = (fid: string) => closed[fid] ?? (!!evidence[fid].is_test && (evidence[fid].added ?? 0) > 80 && fid !== focusFile);
  const jump = (fid: string) => {
    setClosed((c) => ({ ...c, [fid]: false }));
    requestAnimationFrame(() => document.getElementById(`file-${fid}`)?.scrollIntoView({ block: 'start' }));
  };
  useScrollTo(focus && (focus.includes('.H') ? `hunk-${focus}` : `file-${focus}`));
  return (
    <div className="diff">
      {needsYou.length > 0 && <p className="small muted flist-note">{S.needs_you_first}</p>}
      <div className="flist">
        {files.map((fid) => {
          const f = evidence[fid];
          return (
            <button type="button" key={fid} onClick={() => jump(fid)}>
              <span className="fst" title={f.status}>{(f.status ?? '?')[0].toUpperCase()}</span>
              <span className="flist-p"><Path p={f.path ?? fid} />{needsYou.includes(fid) && <span className="pill warn">{S.needs_you_file}</span>}</span>
              <Counts f={f} /><Bar f={f} />
            </button>
          );
        })}
      </div>
      {files.map((fid) => {
        const f = evidence[fid];
        const shut = isClosed(fid);
        let prevEnd = 0;
        return (
          <section key={fid} className="dfile" id={`file-${fid}`} aria-label={f.path}>
            <h3>
              <button type="button" className="dfile-h" aria-expanded={!shut} onClick={() => setClosed((c) => ({ ...c, [fid]: !shut }))}>
                <Chev /><Path p={f.path ?? fid} />{f.is_test && <span className="pill">{S.test}</span>}{needsYou.includes(fid) && <span className="pill warn">{S.needs_you_file}</span>}
                <span className="spacer" /><Counts f={f} />
              </button>
            </h3>
            {!shut && (
              <div className={`dt-wrap${wrap ? ' wrap' : ''}`} data-code tabIndex={0} aria-label={f.path}>
                <table className="dt"><tbody>
                  {hunksOf(fid, evidence).map((hid) => {
                    const h = evidence[hid];
                    const gap = (h.old_start ?? 1) - 1 - prevEnd;
                    prevEnd = (h.old_start ?? 1) + (h.old_lines ?? 0) - 1;
                    return (
                      <Fragment key={hid}>
                        {gap > 0 && <tr className="gap"><td colSpan={4}>⋯ {gap === 1 ? S.gap_one : fmt(S.gap, { n: gap })}</td></tr>}
                        <HunkRows id={hid} hunk={h} path={f.path} focus={hid === focus} />
                      </Fragment>
                    );
                  })}
                </tbody></table>
              </div>
            )}
          </section>
        );
      })}
    </div>
  );
}

// ---------- steps ----------

const toolOf = (s: Ev) => (S.tool as Record<string, string>)[s.kind ?? 'other'] ?? S.tool.other;
const failed = (s: Ev) => !!s.is_error || (s.exit_code != null && s.exit_code !== 0);
const said = (s: Ev) => (s.words ?? '').replace(/^said:\s*/, '');

/** The short label of a step, for a cited-step chip. */
export function stepLabel(s: Ev): string {
  if (s.kind === 'message') return said(s).slice(0, 60);
  if (s.kind === 'command') { const c = (s.command ?? s.words ?? '').split('\n')[0]; return `${toolOf(s)} ${c.length > 44 ? `${c.slice(0, 44)}…` : c}`; }
  return `${toolOf(s)} ${s.files?.[0] ?? s.url ?? ''}`.trim();
}

function Result({ s }: { s: Ev }) {
  let text = '';
  if (s.tests) text = [s.tests.failed ? fmt(S.failed, { n: s.tests.failed }) : '', s.tests.passed != null ? fmt(S.passed, { n: s.tests.passed }) : ''].filter(Boolean).join(', ');
  else if (s.kind === 'read' && failed(s)) text = S.could_not_read;
  else if (s.exit_code) text = fmt(W.panel.exit, { code: s.exit_code });
  else if (s.kind === 'network' || failed(s)) text = (s.words ?? '').split(': ').slice(1).join(': ');
  if (!text) return null;
  return <span className={`out${failed(s) || s.tests?.failed ? ' bad' : ''}`}>⎿ {text}</span>;
}

function Step({ s, focus, cited }: { s: Ev; focus: boolean; cited: boolean }) {
  const [full, setFull] = useState(false);
  const cls = `step${failed(s) ? ' is-err' : ''}${focus ? ' focus' : ''}${cited ? ' cited' : ''}`;
  const id = `step-X${s.n}`;
  if (s.kind === 'message') return <li className={cls} id={id} tabIndex={focus ? -1 : undefined}><span className="n">{s.n}</span><Dot /><span className="say"><Inline s={said(s)} /></span></li>;
  const arg = s.kind === 'command' ? (s.command ?? (s.words ?? '').replace(/^ran\s+/, '')).split('\n')[0].slice(0, 110)
    : s.kind === 'network' ? s.url ?? '' : (s.files ?? []).join(', ') || s.words || '';
  const long = !!s.command && (s.command.length > 110 || s.command.includes('\n'));
  return (
    <li className={cls} id={id} tabIndex={focus ? -1 : undefined}>
      <span className="n">{s.n}</span><Dot />
      <span>
        <span className="tool">{toolOf(s)}</span> <span className="arg">{arg}</span>
        {long && <> <button type="button" className="exp" aria-expanded={full} onClick={() => setFull(!full)}>{full ? S.less : S.full_command}</button></>}
        <Result s={s} />
        {full && <pre data-code>{s.command}</pre>}
      </span>
    </li>
  );
}

function Reads({ run }: { run: Ev[] }) {
  const [open, setOpen] = useState(false);
  return (
    <li className="step">
      <span className="n">{run[0].n}–{run[run.length - 1].n}</span><Dot />
      <span>
        <span className="tool">{fmt(S.read_n, { n: run.length })}</span>{' '}
        <button type="button" className="exp" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? S.hide : S.show}</button>
        <span className="out">⎿ {open ? run.map((x) => <span key={x.n} className="mono block">{x.files?.[0]}</span>) : run.map((x) => (x.files?.[0] ?? '').split('/').pop()).join(', ')}</span>
      </span>
    </li>
  );
}

/** The agent's steps as Claude Code shows tool calls: tool, target, a ⎿ result line, prose between steps;
 * three or more reads in a row fold into one line. final: the agent's last message, shown last. */
/** The run's steps, like a Claude Code transcript: the user's message first (when given), the agent's final message last. */
export function StepsView({ evidence, focus, cited = [], final, request }: { evidence: Record<string, Ev>; focus?: string; cited?: string[]; final?: string; request?: string }) {
  const steps = byNum('X', evidence).map((k) => evidence[k]);
  useScrollTo(focus && `step-${focus}`);
  const out: ReactNode[] = [];
  for (let i = 0; i < steps.length;) {
    const s = steps[i];
    let j = i;
    while (j < steps.length && steps[j].kind === 'read' && !failed(steps[j])) j++;
    const run = steps.slice(i, j);
    if (run.length > 2 && !run.some((x) => `X${x.n}` === focus || cited.includes(`X${x.n}`))) { out.push(<Reads key={s.n} run={run} />); i = j; continue; }
    out.push(<Step key={s.n} s={s} focus={`X${s.n}` === focus} cited={cited.includes(`X${s.n}`)} />);
    i++;
  }
  return (
    <>
      {request != null && (
        <section className={`prompt${focus === 'request' ? ' focus' : ''}`} id="step-request" tabIndex={-1} aria-labelledby="prompt-h">
          <h3 id="prompt-h"><span className="who"><Glyph k="you" />{W.speakers.you}</span> {W.page.request.title}</h3>
          <p className="request">{request}</p>
        </section>
      )}
      <ol className="steps">{out}</ol>
      {final != null && (
        <section className={`final${focus === 'final' ? ' focus' : ''}`} id="step-final" tabIndex={-1} aria-labelledby="final-h">
          <h3 id="final-h"><span className="who"><Glyph k="agent" />{W.speakers.agent}</span> {W.page.sources.final}</h3>
          <div className="md"><Markdown src={final} /></div>
        </section>
      )}
    </>
  );
}

function Inline({ s }: { s: string }) {
  return <>{s.split(/(`[^`]+`)/).map((t, i) => (t.startsWith('`') && t.endsWith('`') && t.length > 1 ? <code key={i}>{t.slice(1, -1)}</code> : t))}</>;
}

/** Scroll an element into view (and focus it) once each time the target changes. */
function useScrollTo(id?: string | false) {
  useEffect(() => {
    if (!id) return;
    const t = requestAnimationFrame(() => {
      const el = document.getElementById(id);
      el?.scrollIntoView({ block: id.startsWith('file-') ? 'start' : 'center' });
      if (el?.tabIndex === -1) el.focus({ preventScroll: true });
    });
    return () => cancelAnimationFrame(t);
  }, [id]);
}

const Dot = () => <span className="dot"><Glyph k="dot" cls="s" /></span>;
