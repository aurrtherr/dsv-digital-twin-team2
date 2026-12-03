import { useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore } from 'react';
import i18n from '../i18n';
import { Mascot, preloadMascots } from './Mascot';
import type { TourRun, TourStep } from '../tour/steps';

// UX fix 12: the guided tour. Dims the page except the highlighted element(s), with Pallet Pal and a speech bubble beside
// them. Positions come from getBoundingClientRect every frame, so the highlight follows scrolling and layout changes;
// the bubble and Pallet Pal are placed where they never cover a highlighted element. No new package.
//   Next: click or tap the dimmed area, →, Enter or Space.  Back: ←.  Leave: Esc or "Skip tour" (on every step).
//   Clicking the highlighted element lets the person try it.

const tt = (k: string, o?: Record<string, unknown>) => i18n.t(`tour.${k}`, o ?? {}) as string;
const GAP = 12, EDGE = 8, RING = 6;
type R = { x: number; y: number; w: number; h: number };
type Geo = { holes: R[]; box: R; mascot: R; bubble: R; side: string; found: boolean };
const rOf = (d: DOMRect): R => ({ x: d.left, y: d.top, w: d.width, h: d.height });
const grow = (r: R, n: number): R => ({ x: r.x - n, y: r.y - n, w: r.w + 2 * n, h: r.h + 2 * n });
const hit = (a: R, b: R) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));

function targets(s: TourStep): Element[] {
  if (!s.target) return [];
  const vis = (e: Element | null | undefined): e is Element => !!e && (e as HTMLElement).getClientRects().length > 0;
  if (s.multi) return s.target.map(q => document.querySelector(q)).filter(vis);
  for (const q of s.target) {
    const e = s.nth != null && q === s.target[0] ? document.querySelectorAll(q)[s.nth] : document.querySelector(q);
    if (vis(e)) return [e];
  }
  return [];
}

/** Where Pallet Pal + bubble go: beside the first highlight (right, left, below, above), in a row or a column, fully on
 *  screen and clear of every highlight; else the spot that covers the least. No highlight: the middle of the screen. */
function place(holes: R[], vw: number, vh: number, bw: number, bh: number, ms: number): Omit<Geo, 'holes' | 'found'> {
  const blocks = [{ arr: 'row', w: ms + GAP + bw, h: Math.max(ms, bh) }, { arr: 'col', w: Math.max(ms, bw), h: ms + GAP + bh }];
  const lay = (box: R, side: string, arr: string) => {
    let m: R, b: R;
    if (arr === 'row') {
      const mFirst = side !== 'left';   // Pallet Pal on the side nearer the highlight
      m = { x: mFirst ? box.x : box.x + bw + GAP, y: box.y + box.h - ms, w: ms, h: ms };
      b = { x: mFirst ? box.x + ms + GAP : box.x, y: box.y + (box.h - bh) / 2, w: bw, h: bh };
    } else {
      const mTop = side !== 'above';
      m = { x: box.x + (box.w - ms) / 2, y: mTop ? box.y : box.y + bh + GAP, w: ms, h: ms };
      b = { x: box.x + (box.w - bw) / 2, y: mTop ? box.y + ms + GAP : box.y, w: bw, h: bh };
    }
    return { box, mascot: m, bubble: b, side };
  };
  if (!holes.length) {
    const k = blocks[1];
    return lay({ x: (vw - k.w) / 2, y: (vh - k.h) / 2, w: k.w, h: k.h }, 'none', 'col');
  }
  const t = holes[0], avoid = holes.map(h => grow(h, RING + 2));
  let best: { g: ReturnType<typeof lay>; cost: number } | null = null;
  for (const side of ['right', 'left', 'below', 'above']) for (const k of blocks) {
    let x: number, y: number;
    if (side === 'right' || side === 'left') {
      x = side === 'right' ? t.x + t.w + RING + GAP : t.x - RING - GAP - k.w;
      y = clamp(t.y + t.h / 2 - k.h / 2, EDGE, vh - k.h - EDGE);
    } else {
      y = side === 'below' ? t.y + t.h + RING + GAP : t.y - RING - GAP - k.h;
      x = clamp(t.x + t.w / 2 - k.w / 2, EDGE, vw - k.w - EDGE);
    }
    const box = { x, y, w: k.w, h: k.h };
    const g = lay(box, side, k.arr);
    const off = x < EDGE || y < EDGE || x + k.w > vw - EDGE || y + k.h > vh - EDGE;
    const cover = avoid.reduce((s, a) => s + [g.mascot, g.bubble].reduce((s2, p) => s2 + (hit(p, a)
      ? (Math.min(p.x + p.w, a.x + a.w) - Math.max(p.x, a.x)) * (Math.min(p.y + p.h, a.y + a.h) - Math.max(p.y, a.y)) : 0), 0), 0);
    if (!off && !cover) return g;
    const cost = (off ? 1e9 : 0) + cover;
    if (!best || cost < best.cost) best = { g, cost };
  }
  // nothing fits beside it (a very large highlight): the corner that covers it least
  for (const [cx, cy] of [[1, 1], [0, 1], [1, 0], [0, 0]]) for (const k of blocks) {
    const box = { x: cx ? vw - k.w - EDGE : EDGE, y: cy ? vh - k.h - EDGE : EDGE, w: k.w, h: k.h };
    const g = lay(box, cx ? 'left' : 'right', k.arr);
    const cover = avoid.reduce((s, a) => s + [g.mascot, g.bubble].filter(p => hit(p, a)).length, 0) * 1e6;
    if (!best || cover < best.cost) best = { g, cost: cover };
  }
  return best!.g;
}

// UX fix 12b: the Task tab a step shows (To decide). Held here, not in whtwin.ui.v1, so the person's own tab is kept.
let tourTab: string | null = null;
const tabSubs = new Set<() => void>();
const setTourTab = (v: string | null) => { if (v !== tourTab) { tourTab = v; tabSubs.forEach(f => f()); } };
export const clearTourTab = () => setTourTab(null);
export const useTourTab = () => useSyncExternalStore(f => { tabSubs.add(f); return () => { tabSubs.delete(f); }; }, () => tourTab);

const POINT: Record<string, string> = { right: 'point_left', left: 'point_right', below: 'point_up', above: 'point_down', none: 'idle_wait' };
const same = (a: Geo | null, b: Geo) => !!a && JSON.stringify(a) === JSON.stringify(b);

export function Tour({ run, dark, view, loading, go, onEnd }: {
  run: TourRun; dark: boolean; view: string; loading: boolean; go: (v: string) => void; onEnd: (how: 'done' | 'skip') => void;
}) {
  const [ci, setCi] = useState(0);
  const [si, setSi] = useState(0);
  const [brk, setBrk] = useState(false);              // full tour: the card between two chapters
  const [geo, setGeo] = useState<Geo | null>(null);
  const bubbleEl = useRef<HTMLDivElement>(null);
  const nextEl = useRef<HTMLButtonElement>(null);
  const back = useRef<Element | null>(null);
  const ch = run.chapters[ci], step = ch.steps[si];
  const full = run.kind === 'full' || run.kind === 'all', lastCh = ci === run.chapters.length - 1, lastStep = si === ch.steps.length - 1;
  const end = step.id === 'done';
  const counted = ch.steps.filter(s => s.counted !== false);
  const n = counted.indexOf(step) + 1;

  // focus moves into the bubble, and back to where it was afterwards
  useEffect(() => {
    back.current = document.activeElement;
    preloadMascots([...new Set(run.chapters.flatMap(c => c.steps.map(s => s.anim)))].concat(['point_left', 'point_right', 'point_up', 'point_down', 'idle_wait', 'skip_bye']), dark);
    return () => { const b = back.current as HTMLElement | null; (b && b !== document.body && document.contains(b) ? b : document.querySelector<HTMLElement>('.help-btn'))?.focus?.({ preventScroll: true }); };
  }, []);
  useEffect(() => { if (!brk && step.view && step.view !== view) go(step.view); }, [ci, si, brk]);
  useEffect(() => { setTourTab(!brk && step.tab ? step.tab : null); }, [ci, si, brk]);
  useEffect(() => clearTourTab, []);
  useEffect(() => { if (geo) nextEl.current?.focus({ preventScroll: true }); }, [ci, si, brk, !!geo]);   // once the bubble is placed (a hidden one can't take focus)

  // follow the highlighted element every frame (scrolling, layout changes, the screen loading)
  useLayoutEffect(() => {
    let raf = 0, scrolled = false;
    const t0 = performance.now();
    const tick = () => {
      const ready = brk || !step.view || (step.view === view && !loading);
      const els = ready && !brk ? targets(step) : [];
      if (els[0] && !scrolled) {
        scrolled = true;
        if (step.multi) els.forEach(e => { const r = e.getBoundingClientRect(); if (r.top < 0 || r.bottom > innerHeight) e.scrollIntoView({ block: 'nearest' }); });
        else {
          const r = els[0].getBoundingClientRect(), top = (document.querySelector('header.top')?.getBoundingClientRect().bottom ?? 0);
          if (r.top < top || r.bottom > innerHeight) els[0].scrollIntoView({ block: r.height > innerHeight - top ? 'start' : 'center' });
        }
      }
      const waiting = !brk && !!step.target && !els.length && performance.now() - t0 < 4000;
      const holes = els.map(e => rOf(e.getBoundingClientRect())).filter(r => r.w > 0 && r.h > 0).map(r => grow(r, RING));
      const vw = document.documentElement.clientWidth, vh = innerHeight;
      const bw = Math.min(360, vw - 2 * EDGE), bh = bubbleEl.current?.offsetHeight || 200;
      const ms = vw < 700 ? 88 : 120;
      const g: Geo = { holes, found: !waiting, ...place(holes.map(h => grow(h, -RING)), vw, vh, Math.min(bw, vw - ms - 3 * EDGE), bh, ms) };
      setGeo(p => (same(p, g) ? p : g));
      raf = requestAnimationFrame(tick);
    };
    tick();
    return () => cancelAnimationFrame(raf);
  }, [ci, si, brk, view, loading]);

  const next = () => {
    if (brk) { setBrk(false); setCi(ci + 1); setSi(0); return; }
    if (end || (lastStep && lastCh)) { onEnd('done'); return; }
    if (lastStep) { if (full) setBrk(true); else { setCi(ci + 1); setSi(0); } return; }
    setSi(si + 1);
  };
  const prev = () => {
    if (brk) { setBrk(false); return; }
    if (si > 0) setSi(si - 1);
    else if (ci > 0) { setCi(ci - 1); setSi(run.chapters[ci - 1].steps.length - 1); }
  };
  const keys = useRef({ next, prev, onEnd });
  keys.current = { next, prev, onEnd };
  useEffect(() => {
    const kd = (e: KeyboardEvent) => {
      if (document.querySelector('dialog[open]')) return;       // a dialog opened by trying the highlighted element
      const el = e.target as HTMLElement | null;
      const typing = !!el && (/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) || el.isContentEditable);
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); keys.current.onEnd('skip'); return; }
      if (typing) return;
      const pressable = !!el && !!el.closest('button, a, [role="button"], summary');   // Enter / Space on a button press that button
      if (e.key === 'ArrowRight' || ((e.key === 'Enter' || e.key === ' ') && !pressable)) { e.preventDefault(); e.stopPropagation(); keys.current.next(); }
      else if (e.key === 'ArrowLeft') { e.preventDefault(); e.stopPropagation(); keys.current.prev(); }
    };
    window.addEventListener('keydown', kd, true);
    return () => window.removeEventListener('keydown', kd, true);
  }, []);

  const g = geo;
  const vw = typeof window === 'undefined' ? 0 : document.documentElement.clientWidth, vh = typeof window === 'undefined' ? 0 : innerHeight;
  const anim = brk ? 'idle_wait' : step.anim === 'point' ? POINT[g?.side || 'none'] : step.anim;
  const nextCh = run.chapters[ci + 1];
  const chName = (c: { name: string }) => tt(`ch.${c.name}`);
  const first = ci === 0 && si === 0 && !brk;
  const head = brk ? tt('chEnd.h', { name: chName(ch) }) : tt(`${step.text}.h`, step.params);
  const body = brk ? tt('chEnd.p', { next: chName(nextCh) }) : tt(`${step.text}.p`, step.params);
  const path = g ? `M0 0H${vw}V${vh}H0Z` + g.holes.map(h => `M${h.x} ${h.y}v${h.h}h${h.w}v${-h.h}Z`).join('') : '';
  return (
    <div className="tour" data-step={brk ? `break-${ci}` : step.id} data-found={g?.found ? '1' : '0'}>
      <svg className="tour-dim" width={vw} height={vh} aria-hidden="true"><path d={path} fillRule="evenodd" onClick={next} /></svg>
      {g?.holes.map((h, i) => <div key={i} className="tour-ring" style={{ left: h.x, top: h.y, width: h.w, height: h.h }} />)}
      {g && <div className="tour-mascot" style={{ left: g.mascot.x, top: g.mascot.y }}><Mascot key={`${anim}-${ci}-${si}-${brk}`} name={anim} dark={dark} size={g.mascot.w} /></div>}
      <div ref={bubbleEl} className="tour-bubble" role="dialog" aria-modal="false" aria-labelledby="tour-h" aria-describedby="tour-p"
        style={g ? { left: g.bubble.x, top: g.bubble.y, width: g.bubble.w } : { visibility: 'hidden' }}>
        {full && <p className="tour-ch">{tt('chapter', { n: ci + 1, of: run.chapters.length, name: chName(ch) })}</p>}
        <h2 id="tour-h">{head}</h2>
        <p id="tour-p">{body}</p>
        {!brk && step.more && <p className="small tour-more">{tt('underMore')}</p>}
        {g && !g.found && step.target && !brk && <p className="muted small">{tt('notHere')}</p>}
        {!brk && !end && (
          <div className="tour-prog">
            {n > 0 && <span className="small">{tt('step', { n, of: counted.length })}</span>}
            <span className="tour-dots" aria-hidden="true">{counted.map((s, i) => <i key={i} className={n === 0 || i < n ? 'on' : ''} />)}</span>
          </div>
        )}
        <div className="tour-btns">
          {!end && <button type="button" className="lnk tour-skip" onClick={() => onEnd('skip')}>{brk ? tt('stop') : tt('skip')}</button>}
          <span className="tour-sp" />
          {!first && !end && <button type="button" className="btn sm" onClick={prev}>{tt('back')}</button>}
          <button ref={nextEl} type="button" className="btn pri sm" onClick={next}>
            {brk ? tt('nextCh') : end || (lastStep && lastCh) ? tt('doneBtn') : tt('next')}</button>
        </div>
        {first && <p className="muted small tour-hint">{tt('hint')}</p>}
      </div>
    </div>
  );
}

/** First log-in per role: Pallet Pal says hello; nothing starts until the person chooses. */
export function Welcome({ role, roleName, dark, onTake, onSkip }: { role: string; roleName: string; dark: boolean; onTake: () => void; onSkip: () => void }) {
  const take = useRef<HTMLButtonElement>(null);
  useEffect(() => { take.current?.focus(); }, []);   // the tour or the goodbye card takes focus next
  useEffect(() => {
    const kd = (e: KeyboardEvent) => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); onSkip(); } };
    window.addEventListener('keydown', kd, true);
    return () => window.removeEventListener('keydown', kd, true);
  }, [onSkip]);
  const anim = { in: 'role_inbound', out: 'role_outbound', plan: 'role_planner', mgr: 'role_manager', dq: 'role_dataowner' }[role] || 'welcome_wave';
  return (
    <div className="tour tour-modal">
      <div className="tour-back" aria-hidden="true" />
      <div className="tour-card" role="dialog" aria-modal="true" aria-labelledby="tw-h" aria-describedby="tw-p">
        <Mascot name={anim} dark={dark} size={160} />
        <div>
          <h2 id="tw-h">{tt('welcome.h')}</h2>
          <p id="tw-p">{tt('welcome.p', { role: roleName })}</p>
          <div className="tour-btns">
            <button ref={take} type="button" className="btn pri" onClick={onTake}>{tt('welcome.take')}</button>
            <button type="button" className="btn" onClick={onSkip}>{tt('welcome.skip')}</button>
          </div>
        </div>
      </div>
    </div>
  );
}

/** After skipping: Pallet Pal waves goodbye and says where the tour is. Closes by itself after a few seconds. */
export function Bye({ dark, onClose }: { dark: boolean; onClose: () => void }) {
  const ok = useRef<HTMLButtonElement>(null);
  useEffect(() => { ok.current?.focus({ preventScroll: true }); const tm = window.setTimeout(onClose, 6000); return () => window.clearTimeout(tm); }, []);
  return (
    <div className="tour-bye" role="status">
      <Mascot name="skip_bye" dark={dark} size={96} />
      <div><b>{tt('bye.h')}</b><p className="small">{tt('bye.p')}</p>
        <button ref={ok} type="button" className="btn sm" onClick={onClose}>{tt('bye.ok')}</button></div>
    </div>
  );
}
