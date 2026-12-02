// UX fix 6b: when the clock moves, numbers count from the old hour's value to the new one instead of jumping.
// React keeps updating the same text node; this only animates its text in between and always ends on React's value.
import { type RefObject, useEffect } from 'react';
import { locale } from '../i18n';

const SEL = '.num, .dt-val, .ps-n, .sb-n, .val, .big';
const RX = /^([^0-9−-]*)(-?[0-9][0-9,]*(?:\.[0-9]+)?)([\s\S]*)$/;
const MS = 260;

const parse = (s: string) => {
  const m = RX.exec(s);
  if (!m) return null;
  const n = Number(m[2].replace(/,/g, ''));
  return Number.isFinite(n) ? { pre: m[1], n, post: m[3], dec: (m[2].split('.')[1] || '').length, comma: m[2].includes(',') || Math.abs(n) >= 1000 } : null;
};

export function useNumberTween(root: RefObject<HTMLElement | null>, on: boolean) {
  useEffect(() => {
    const el = root.current;
    if (!on || !el || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const mine = new WeakMap<Text, string>();      // text we wrote ourselves (ignored by the observer)
    const runs = new WeakMap<Text, number>();
    const obs = new MutationObserver(list => {
      for (const m of list) {
        if (m.type !== 'characterData') continue;
        const node = m.target as Text, now = node.data, old = m.oldValue ?? '';
        if (mine.get(node) === now || old === now) continue;
        if (!node.parentElement?.closest(SEL)) continue;
        const a = parse(old), b = parse(now);
        if (!a || !b || a.pre !== b.pre || a.post !== b.post || a.n === b.n) continue;
        cancelAnimationFrame(runs.get(node) || 0);
        const t0 = performance.now();
        const fmt = (v: number) => b.pre + (b.comma ? v.toLocaleString(locale(), { minimumFractionDigits: b.dec, maximumFractionDigits: b.dec })
          : v.toFixed(b.dec)) + b.post;
        const step = (ts: number) => {
          const k = Math.min(1, (ts - t0) / MS), e = 1 - (1 - k) ** 3;
          const txt = k >= 1 ? now : fmt(a.n + (b.n - a.n) * e);
          if (node.data !== txt) { mine.set(node, txt); node.data = txt; }
          if (k < 1) runs.set(node, requestAnimationFrame(step));
        };
        runs.set(node, requestAnimationFrame(step));
      }
    });
    obs.observe(el, { subtree: true, characterData: true, characterDataOldValue: true });
    return () => obs.disconnect();
  }, [root, on]);
}
