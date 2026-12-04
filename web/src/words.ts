// The page's only source of wording: runbrief/words.json, bundled at build time.
import raw from '../../runbrief/words.json';

export const W = raw;

export function fmt(s: string, v: Record<string, string | number> = {}): string {
  return s.replace(/\{(\w+)\}/g, (_, k: string) => String(v[k] ?? `{${k}}`));
}
