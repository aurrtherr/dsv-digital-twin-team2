import type { CSSProperties, FocusEvent as RFocusEvent, KeyboardEvent as RKeyboardEvent, MouseEvent as RMouseEvent, PointerEvent as RPointerEvent, ReactNode, RefObject } from 'react';
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
// Charts. The backend sends the numbers; this file only turns them into SVG.
import type { BarsSpec, BulletSpec, DayChart, DockChart, FlowChart as FlowSpec, GoalBar, OnTimeChart, ProjChart, Tip, WeekBars } from '../types';
import { fmt, hhmm, when } from '../format';
import i18n from '../i18n';

const tc = (k: string, o?: Record<string, unknown>) => i18n.t(`common.chart.${k}`, o ?? {}) as string;

const colOf = (st: string) => (st === 'act' ? 'var(--late)' : st === 'soon' ? 'var(--due)' : st === 'ok' ? 'var(--ok)' : 'var(--accent)');

const Lab = ({ x, W, children, al }: { x: number; W: number; children: ReactNode; al?: string }) => (
  <span style={{ position: 'absolute', left: `${((100 * x) / W).toFixed(1)}%`, transform: `translateX(${al || '-50%'})`, whiteSpace: 'nowrap' }}>{children}</span>
);

// ================================================================ hover detail (UX fix 5d)
// One shared tooltip for every chart, bar and tile. The backend sends what it says (Tip); this code only places it:
// next to the hovered point or bar, inside the chart's panel, flipping left or up near the edges, never over the point.
// Mouse: hover. Touch: a tap shows it (that tap does not open the detail), a tap elsewhere hides it. Keyboard: the
// chart is focusable, left and right arrows step through its hours or bars, Esc hides. None in Display mode.

/** Where the hovered thing is, in screen pixels. h: place the box beside it (left or right) only. */
type Anchor = { l: number; r: number; t: number; b: number };
type Hit = { i: number; tip: Tip; a: Anchor; h?: boolean; on?: number; below?: boolean };   // below: always under the anchor (UX fix 18)
const BOUND = '.panel, .dpanel, .kpi, .dash, .prio-goal, main';
const GAP = 10;
const inDisplay = (el: Element | null) => !!el?.closest('.display');
const pt = (x: number, y: number): Anchor => ({ l: x, r: x, t: y, b: y });
/** Screen point → SVG user units, and back (works with any viewBox / preserveAspectRatio). */
export const toSvg = (svg: SVGSVGElement, cx: number, cy: number) => {
  const m = svg.getScreenCTM(); if (!m) return { x: 0, y: 0 };
  const p = new DOMPoint(cx, cy).matrixTransform(m.inverse()); return { x: p.x, y: p.y };
};
const toScreen = (svg: SVGSVGElement, x: number, y: number) => {
  const m = svg.getScreenCTM(); if (!m) return { x: 0, y: 0 };
  const p = new DOMPoint(x, y).matrixTransform(m); return { x: p.x, y: p.y };
};

function TipBox({ hit, host }: { hit: Hit | null; host: RefObject<HTMLElement | null> }) {
  const box = useRef<HTMLSpanElement>(null);
  useLayoutEffect(() => {
    const el = box.current, h = host.current;
    if (!el) return;
    if (!h || !hit) { el.style.left = '-9999px'; return; }   // off screen but present, so aria-live announces the next box
    const w = el.offsetWidth, ht = el.offsetHeight, a = hit.a;
    const br = (h.closest(BOUND) ?? h).getBoundingClientRect();
    const B = { l: Math.max(br.left, 4), r: Math.min(br.right, window.innerWidth - 4), t: Math.max(br.top, 4), b: Math.min(br.bottom, window.innerHeight - 4) };
    const cl = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(v, Math.max(lo, hi)));
    const midY = (a.t + a.b) / 2 - ht / 2, midX = (a.l + a.r) / 2 - w / 2;
    const c = [
      { x: a.r + GAP, y: cl(midY, B.t, B.b - ht), ok: a.r + GAP + w <= B.r },            // right
      { x: a.l - GAP - w, y: cl(midY, B.t, B.b - ht), ok: a.l - GAP - w >= B.l },        // left
      // above / below: first choice for a point, fallback for wide bars when neither side has room
      { x: cl(midX, B.l, B.r - w), y: a.t - GAP - ht, ok: a.t - GAP - ht >= B.t },      // above
      { x: cl(midX, B.l, B.r - w), y: a.b + GAP, ok: a.b + GAP + ht <= B.b },          // below
    ];
    if (hit.below) {   // UX fix 18: under the anchor, never moved up over what sits above it (the goal bar's status)
      el.style.left = `${Math.round(cl(midX, 4, window.innerWidth - 4 - w))}px`;
      el.style.top = `${Math.round(a.b + GAP)}px`;
      return;
    }
    const order = hit.h ? c : [c[2], c[3], c[0], c[1]];
    const room = [B.r - a.r, a.l - B.l, a.t - B.t, B.b - a.b];
    const pick = order.find(o => o.ok) ?? c[room.indexOf(Math.max(...room))];
    el.style.left = `${Math.round(cl(pick.x, B.l, B.r - w))}px`;     // always inside the panel
    el.style.top = `${Math.round(cl(pick.y, B.t, B.b - ht))}px`;
  });
  // rendered in <body>, so no panel's overflow, filter or transform can clip or shift it
  return createPortal(
    <span ref={box} className={`ctip${hit ? ' on' : ''}`} aria-live="polite" role="status">
      {hit && <>
        <span className="ctip-h">{hit.tip.head}</span>
        {hit.tip.rows.map((r, k) => (
          <span key={k} className={`ctip-r${hit.on === k ? ' cur' : ''}`}>
            {r.col ? <i style={{ background: r.col }} aria-hidden="true" /> : null}
            <span className="ctip-n">{r.name}</span>{r.val && <b className="num">{r.val}</b>}{r.proj && <em>{tc('projected')}</em>}
          </span>
        ))}
        {hit.tip.cmp && <span className="ctip-c">{hit.tip.cmp}</span>}
        {hit.tip.note && <span className="ctip-note">{hit.tip.note}</span>}
      </>}
    </span>, document.body);
}

/** Shared hover / tap / keyboard behaviour. pick: the item under a screen point; at: item i (for the arrow keys).
 *  Keyboard and focus go to the closest button or link around the chart, or to the chart itself (tabIndex 0). */
export function useChartTip(o: { n: number; pick: (cx: number, cy: number) => Hit | null; at: (i: number) => Hit | null; start?: () => number }) {
  const wrap = useRef<HTMLDivElement>(null);
  const [hit, setHit] = useState<Hit | null>(null);
  const cur = useRef<Hit | null>(null), opt = useRef(o), swallow = useRef(false);
  cur.current = hit; opt.current = o;
  const show = (h: Hit | null) => { if (h && inDisplay(wrap.current)) h = null; setHit(h); };
  const [inBtn, setInBtn] = useState(false);
  useEffect(() => {
    const w = wrap.current; if (!w) return;
    const host = (w.parentElement?.closest('button, a') as HTMLElement | null) ?? w;
    setInBtn(host !== w);
    const key = (e: KeyboardEvent) => {
      const O = opt.current;
      if ((e.key === 'ArrowRight' || e.key === 'ArrowLeft') && O.n > 0 && !inDisplay(w)) {
        const c = cur.current, i = c ? Math.max(0, Math.min(O.n - 1, c.i + (e.key === 'ArrowRight' ? 1 : -1))) : (O.start?.() ?? 0);
        show(O.at(i)); e.preventDefault(); e.stopPropagation();
      } else if (e.key === 'Escape' && cur.current) { show(null); e.stopPropagation(); }
    };
    const blur = () => show(null);
    host.addEventListener('keydown', key); host.addEventListener('blur', blur);
    return () => { host.removeEventListener('keydown', key); host.removeEventListener('blur', blur); };
  }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // a tap or click elsewhere hides the box
    if (!hit) return;
    const off = (e: PointerEvent) => { if (!wrap.current?.contains(e.target as Node)) setHit(null); };
    document.addEventListener('pointerdown', off, true);
    return () => document.removeEventListener('pointerdown', off, true);
  }, [hit]);
  const props = {
    ref: wrap, tabIndex: inBtn ? undefined : 0, className: 'ctip-host',
    onPointerMove: (e: RPointerEvent) => { if (e.pointerType !== 'touch') show(opt.current.pick(e.clientX, e.clientY)); },
    onPointerLeave: (e: RPointerEvent) => { if (e.pointerType !== 'touch') show(null); },
    onPointerDown: (e: RPointerEvent) => {
      if (e.pointerType !== 'touch') return;
      const h = opt.current.pick(e.clientX, e.clientY);
      swallow.current = !!h && (!cur.current || cur.current.i !== h.i);   // first tap on a point only shows its box
      show(h);
    },
    onClickCapture: (e: RMouseEvent) => { if (swallow.current) { swallow.current = false; e.stopPropagation(); e.preventDefault(); } },
  };
  return { props, hit, box: <TipBox hit={hit} host={wrap} /> };
}

/** The same box for one element (a KPI tile, a bar, a pipeline step): hover, tap, keyboard focus, Esc.
 *  Spread props on the element and render box inside it. skip: a selector inside the element that has its own box. */
export function useHoverTip(tip: Tip | null | undefined, skip?: string, below?: boolean) {
  const ref = useRef<HTMLElement | null>(null);
  const setRef = useRef((el: HTMLElement | null) => { if (el) ref.current = el; }).current;   // stable, so the box can always find its element
  const [hit, setHit] = useState<Hit | null>(null);
  const swallow = useRef(false);
  const show = (h: Hit | null) => { if (h && inDisplay(ref.current)) h = null; setHit(h); };
  const own = (e: { target: EventTarget }) => !(skip && (e.target as Element).closest?.(skip));
  const at = (): Hit | null => { const r = ref.current?.getBoundingClientRect(); return tip && r ? { i: 0, tip, a: { l: r.left, r: r.right, t: r.top, b: r.bottom }, below } : null; };
  // below: the box goes under the whole element, at the pointer's x (UX fix 18)
  const ptAt = (x: number, y: number): Hit => { const r = ref.current?.getBoundingClientRect(); return below && r ? { i: 0, tip: tip!, a: { l: x, r: x, t: r.top, b: r.bottom }, below } : { i: 0, tip: tip!, a: pt(x, y) }; };
  useEffect(() => {
    if (!hit) return;
    const off = (e: PointerEvent) => { if (!ref.current?.contains(e.target as Node)) setHit(null); };
    document.addEventListener('pointerdown', off, true);
    return () => document.removeEventListener('pointerdown', off, true);
  }, [hit]);
  const props = {
    ref: setRef,
    onPointerMove: (e: RPointerEvent) => { if (tip && e.pointerType !== 'touch') show(own(e) ? ptAt(e.clientX, e.clientY) : null); },
    onPointerLeave: (e: RPointerEvent) => { if (e.pointerType !== 'touch') show(null); },
    onPointerDown: (e: RPointerEvent) => {
      if (!tip || e.pointerType !== 'touch' || !own(e)) return;
      swallow.current = !hit;                       // the first tap only shows the box; the next one opens the detail
      show(ptAt(e.clientX, e.clientY));
    },
    onClickCapture: (e: RMouseEvent) => { if (swallow.current) { swallow.current = false; e.stopPropagation(); e.preventDefault(); } },
    onFocus: (e: RFocusEvent) => { if (e.target === e.currentTarget && (e.currentTarget as HTMLElement).matches(':focus-visible')) show(at()); },
    onBlur: () => show(null),
    onKeyDown: (e: RKeyboardEvent) => {
      if (e.key === 'Escape' && hit) { show(null); e.stopPropagation(); }
      else if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') show(null);   // a chart inside takes over
    },
  };
  return { props, box: <TipBox hit={hit} host={ref} /> };
}

/** Hover over a line chart: the hover entry nearest the pointer, a guide line there, the box beside it. */
function useLineTip(svg: RefObject<SVGSVGElement | null>, hover: { x: number; head: string; rows: Tip['rows']; cmp?: string | null }[] | undefined,
  xOf: (v: number) => number, now: number) {
  const hv = hover ?? [];
  const hitAt = (i: number, cy?: number): Hit | null => {
    const el = svg.current, e = hv[i]; if (!el || !e) return null;
    const r = el.getBoundingClientRect(), p = toScreen(el, xOf(e.x), 0);
    return { i, tip: e, a: pt(p.x, cy ?? r.top + r.height / 2), h: true };
  };
  const near = (sx: number) => { let b = -1, d = Infinity; hv.forEach((e, i) => { const k = Math.abs(xOf(e.x) - sx); if (k < d) { d = k; b = i; } }); return b; };
  return useChartTip({
    n: hv.length,
    pick: (cx, cy) => { const el = svg.current; if (!el || !hv.length) return null; return hitAt(near(toSvg(el, cx, cy).x), cy); },
    at: i => hitAt(i),
    start: () => near(xOf(now)),
  });
}

export function DayChartView({ c }: { c: DayChart }) {
  const W = 600, H = 120, x = (u: number) => ((u - c.t0) / (c.t1 - c.t0)) * W;
  const mx = Math.max(1, ...c.today.map(p => p[1]), ...c.base.map(p => p[1]), ...c.after.map(p => p[1])) * 1.12;
  const y = (v: number) => H - 6 - ((H - 14) * v) / mx;
  const path = (pts: [number, number][]) => pts.map(([u, v], i) => `${i ? 'L' : 'M'}${x(u).toFixed(1)} ${y(v).toFixed(1)}`).join(' ');
  const col = colOf(c.st);
  const xt = x(c.t);
  const svg = useRef<SVGSVGElement>(null);
  const tp = useLineTip(svg, c.hover, x, c.t);
  const g = tp.hit ? c.hover?.[tp.hit.i] : null;
  return (
    <div {...tp.props}>
      <svg ref={svg} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" width="100%" height={H} role="img" aria-label={c.aria}>
        <line x1="0" x2={W} y1={H - 6} y2={H - 6} stroke="var(--line)" />
        {c.base.length > 0 && <path d={path(c.base)} fill="none" stroke="var(--muted)" strokeWidth="1.5" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />}
        <path d={`${path(c.today)} L${xt.toFixed(1)} ${H - 6} L${x(c.today[0][0]).toFixed(1)} ${H - 6} Z`} fill={col} fillOpacity=".12" />
        <path d={path(c.today)} fill="none" stroke={col} strokeWidth="2.2" vectorEffect="non-scaling-stroke" />
        {c.after.length > 0 && (
          <path d={`M${xt.toFixed(1)} ${y(c.val).toFixed(1)} ${path(c.after).replace(/^M/, 'L')}`} fill="none" stroke="var(--muted)" strokeWidth="2" strokeDasharray="1 3" vectorEffect="non-scaling-stroke" />
        )}
        <line x1={xt} x2={xt} y1="0" y2={H - 6} stroke="var(--ink)" strokeDasharray="2 3" vectorEffect="non-scaling-stroke" />
        {g && <line className="cguide" x1={x(g.x)} x2={x(g.x)} y1="0" y2={H - 6} vectorEffect="non-scaling-stroke" />}
      </svg>
      <div className="plabs">
        <Lab x={x(c.t0)} W={W} al="0">{c.t0Lab}</Lab>
        <Lab x={xt} W={W} al={xt > W * 0.85 ? '-100%' : '-50%'}><b>{c.nowLab}</b></Lab>
        {xt < W * 0.85 && <Lab x={x(c.t1)} W={W} al="-100%">{c.t1Lab}</Lab>}
      </div>
      <div className="legend" style={{ marginTop: 4 }}>
        <span><i style={{ background: col }} />{tc('today')}</span>
        {c.base.length > 0 && <span><i style={{ background: 'var(--muted)' }} />{tc('usualDashed')}</span>}
        {c.after.length > 0 && <span><i style={{ background: 'var(--muted)' }} />{tc('nextDotted')}</span>}
      </div>
      {tp.box}
    </div>
  );
}

export function WeekBarsView({ c }: { c: WeekBars }) {
  const H = 110;
  const cols = useRef<(HTMLSpanElement | null)[]>([]);
  const hitAt = (i: number): Hit | null => {
    const el = cols.current[i], b = c.bars[i]; if (!el || !b?.tip) return null;
    const r = el.getBoundingClientRect(); return { i, tip: b.tip, a: { l: r.left, r: r.right, t: r.top, b: r.bottom }, h: true };
  };
  const tp = useChartTip({
    n: c.bars.length, at: hitAt, start: () => Math.max(0, c.bars.findIndex(b => b.current)),
    pick: cx => { const i = cols.current.findIndex(el => { const r = el?.parentElement?.getBoundingClientRect(); return !!r && cx >= r.left - 5 && cx <= r.right + 5; }); return i < 0 ? null : hitAt(i); },
  });
  return (
    <div {...tp.props}>
      <div style={{ position: 'relative', height: H, display: 'flex', alignItems: 'flex-end', gap: 10, borderBottom: '1px solid var(--line)' }} role="img" aria-label={c.aria}>
        {c.refFrac != null && <span style={{ position: 'absolute', left: 0, right: 0, bottom: `${(100 * c.refFrac).toFixed(1)}%`, borderTop: '2px dashed var(--ink)', opacity: 0.55 }} />}
        {c.bars.map((b, k) => (
          <div key={k} style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'flex-end', height: '100%' }}>
            <span className="num small" style={{ fontWeight: b.current ? 700 : 400 }}>{b.valText}</span>
            <span ref={el => { cols.current[k] = el; }} style={{ width: '70%', height: `${(100 * b.frac).toFixed(1)}%`, borderRadius: '4px 4px 0 0', background: c.info ? 'var(--accent)' : b.good ? 'var(--ok)' : 'var(--late)', opacity: tp.hit?.i === k ? 1 : b.current ? 1 : 0.45, outline: tp.hit?.i === k ? '2px solid var(--ink)' : undefined }} />
          </div>
        ))}
      </div>
      <div style={{ display: 'flex', gap: 10, marginTop: 4 }}>
        {c.bars.map((b, k) => <span key={k} className="small muted" style={{ flex: 1, textAlign: 'center', fontWeight: b.current ? 700 : 400 }}>{b.label}</span>)}
      </div>
      <div className="legend" style={{ marginTop: 4 }}>
        <span><i style={{ background: 'var(--ink)', opacity: 0.55 }} />{c.refLab} (dashed)</span>
        {!c.info && <span><i style={{ background: 'var(--late)' }} />{c.badLab}</span>}
      </div>
      {tp.box}
    </div>
  );
}

export function ProjChartView({ c }: { c: ProjChart }) {
  const W = 600, H = 130, { hist, proj, t0, t1, now } = c, marks = c.marks || [];
  const x = (t: number) => ((t - t0) / (t1 - t0)) * W;
  const mx = Math.max(1, ...hist.map(h => h[1]), ...proj.map(p => p[3])) * 1.1;
  const y = (v: number) => H - 6 - ((H - 14) * v) / mx;
  const hp = hist.map(([t, v], i) => `${i ? 'L' : 'M'}${x(t).toFixed(1)} ${y(v).toFixed(1)}`).join(' ');
  const ha = hp + ` L${x(now).toFixed(1)} ${H - 6} L${x(hist[0][0]).toFixed(1)} ${H - 6} Z`;
  const last = hist[hist.length - 1];
  const band = proj.length ? `M${x(now).toFixed(1)} ${y(last[1]).toFixed(1)} ` + proj.map(p => `L${x(p[0]).toFixed(1)} ${y(p[3]).toFixed(1)}`).join(' ') + ' ' + proj.slice().reverse().map(p => `L${x(p[0]).toFixed(1)} ${y(p[2]).toFixed(1)}`).join(' ') + ' Z' : '';
  const mid = proj.length ? `M${x(now).toFixed(1)} ${y(last[1]).toFixed(1)} ` + proj.map(p => `L${x(p[0]).toFixed(1)} ${y(p[1]).toFixed(1)}`).join(' ') : '';
  const endP = proj[proj.length - 1];
  const al = (t: number, a: 'left' | 'right' | 'center') => (a === 'left' ? '0' : a === 'right' ? '-100%' : '-50%');
  const mk = marks.filter(([t]) => t > t0 && t < t1);
  const pid = `pjh${Math.round(t0)}${Math.round(t1)}`;
  return (
    <>
      {mk.length > 0 && <div className="plabs">{mk.map(([t, l], k) => <Lab key={k} x={x(t)} W={W} al={al(t, x(t) > W * 0.85 ? 'right' : 'center')}><span style={{ color: 'var(--late)' }}>{l}</span></Lab>)}</div>}
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" width="100%" height={H} role="img"
        aria-label={endP ? tc('histProjAt', { v: fmt(endP[1]), lo: fmt(endP[2]), hi: fmt(endP[3]), when: when(endP[0]) }) : tc('histProj')}>
        <defs><pattern id={pid} width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="2.5" height="6" fill="var(--due)" fillOpacity=".35" /></pattern></defs>
        <line x1="0" x2={W} y1={H - 6} y2={H - 6} stroke="var(--line)" />
        <path d={ha} fill="var(--accent-soft)" />
        <path d={hp} fill="none" stroke="var(--accent)" strokeWidth="2" vectorEffect="non-scaling-stroke" />
        {band && <><path d={band} fill={`url(#${pid})`} /><path d={mid} fill="none" stroke="var(--due)" strokeWidth="2" strokeDasharray="5 4" vectorEffect="non-scaling-stroke" /></>}
        <line x1={x(now)} x2={x(now)} y1="0" y2={H - 6} stroke="var(--ink)" strokeDasharray="2 3" vectorEffect="non-scaling-stroke" />
        {marks.map(([t], k) => (t > t0 && t < t1 ? <line key={k} x1={x(t)} x2={x(t)} y1="0" y2={H - 6} stroke="var(--late)" strokeDasharray="4 3" vectorEffect="non-scaling-stroke" /> : null))}
      </svg>
      <div className="plabs">
        <Lab x={x(t0)} W={W} al="0">{hhmm(t0)}</Lab>
        <Lab x={x(now)} W={W} al={x(now) > W * 0.85 ? '-100%' : '-50%'}><b>{tc('now')}</b> {fmt(last[1])}</Lab>
        {endP && <Lab x={x(t1)} W={W} al="-100%"><b style={{ color: 'var(--due)' }}>{fmt(endP[1])}</b></Lab>}
      </div>
      <div className="legend" style={{ marginTop: 4 }}>
        <span><i style={{ background: 'var(--accent)' }} />{tc('soFar')}</span>
        {proj.length > 0 && <span><i style={{ background: 'var(--due)' }} />{tc('projHatched')}</span>}
      </div>
    </>
  );
}

export function OnTimeBar({ o }: { o: OnTimeChart }) {
  const tg = o.target;
  const hatch = 'repeating-linear-gradient(135deg,var(--due) 0 3px,transparent 3px 7px)';
  const seg = (a: number, b: number, bg: string, extra: CSSProperties = {}) => (
    <span style={{ position: 'absolute', top: 0, bottom: 0, left: `${a.toFixed(1)}%`, width: `${Math.max(0, b - a).toFixed(1)}%`, background: bg, ...extra }} />
  );
  return (
    <>
      <div style={{ position: 'relative', height: 26, borderRadius: 6, background: 'var(--surface-2)', overflow: 'hidden', marginTop: 6 }} role="img"
        aria-label={tc('ontimeAria', { done: o.doneText, mid: o.midText, tg })}>
        {seg(0, o.done, 'var(--ok)')}
        {o.mid != null && o.mn != null && o.mx != null ? <>{seg(o.done, o.mn, 'var(--ok-soft)')}{seg(o.mn, o.mx, hatch, { opacity: 0.6 })}</> : seg(o.done, 100, hatch, { opacity: 0.4 })}
        {o.mid != null && <span style={{ position: 'absolute', top: 0, bottom: 0, left: `${o.mid.toFixed(1)}%`, width: 3, background: 'var(--due)' }} />}
        <span style={{ position: 'absolute', top: -2, bottom: -2, left: `${tg}%`, width: 2, background: 'var(--ink)' }} />
      </div>
      <div className="plabs" style={{ marginTop: 4 }}>
        <span style={{ position: 'absolute', left: 0 }}>0%</span>
        <span style={{ position: 'absolute', left: `${tg}%`, transform: 'translateX(-50%)' }}>{tc('targetPct', { tg })}</span>
        <span style={{ position: 'absolute', right: 0 }}>100%</span>
      </div>
      <div className="legend" style={{ marginTop: 4 }}>
        <span><i style={{ background: 'var(--ok)' }} />{tc('leftOnTime', { v: o.doneText })}</span>
        <span><i style={{ background: 'var(--due)' }} />{tc('projRange')}</span>
      </div>
    </>
  );
}

export function DockStrip({ d }: { d: DockChart }) {
  return (
    <>
      <div style={{ position: 'relative', height: 44, marginTop: 8 }}>
        <span style={{ position: 'absolute', left: 0, right: 0, top: 20, height: 4, borderRadius: 2, background: 'repeating-linear-gradient(90deg,var(--due) 0 6px,transparent 6px 10px)' }} />
        {d.points.map((p, k) => (
          <span key={k} title={tc('asnAt', { asn: p.asn, at: p.atHH })} style={{ position: 'absolute', left: `${p.left.toFixed(1)}%`, top: 14, width: 16, height: 16, marginLeft: -8, borderRadius: '50%', background: 'var(--late)', border: '2px solid var(--surface)' }} />
        ))}
      </div>
      <div className="plabs"><span style={{ position: 'absolute', left: 0 }}><b>{tc('now')}</b> {d.nowLab}</span><span style={{ position: 'absolute', right: 0 }}>{d.endLab}</span></div>
      {d.points.length > 0 && (
        <div className="olist" style={{ marginTop: 10 }}>
          {d.points.slice(0, 4).map((p, k) => <div className="orow" key={k}><span className="num">{p.asn}</span><span className="muted small">{p.type}</span><span style={{ marginLeft: 'auto' }}><b>{p.atHH}</b></span></div>)}
        </div>
      )}
    </>
  );
}

// Grouped bar chart (Trends, What-if). onPick (UX fix 13): each day or group becomes a button that opens what is behind it.
export function SvgBars({ spec, onPick, pickLabel }: { spec: BarsSpec; onPick?: (r: BarsSpec['rows'][number]) => void; pickLabel?: string }) {
  const W = 640, H = 240, L = 40, R = 10, T = 18, B = 42, n = spec.rows.length, bw = (W - L - R) / Math.max(n, 1);
  const max = spec.max;
  const y = (v: number) => T + (H - T - B) * (1 - v / max);
  const svg = useRef<SVGSVGElement>(null);
  const tipOf = (k: number, j: number): Tip => {
    const r = spec.rows[k];
    const rows: Tip['rows'] = r.vals.map((_, q) => ({ name: spec.names?.[q] ?? '', val: r.tips[q], col: r.faint ? 'var(--bar-2)' : r.colors[q] }));
    r.usual?.forEach(u => { if (u != null) rows.push({ name: i18n.t('common.proj.usual'), val: u, col: 'var(--muted)' }); });
    if (spec.ref != null && spec.refLabel) rows.push({ name: spec.refLabel, val: '', col: null });
    return { head: r.head || [r.label, r.sub].filter(Boolean).join(' · '), rows, cmp: r.cmp?.[j] ?? null };
  };
  // cy: the pointer, so a box flipped above or below the bars also stays clear of where the pointer rests
  const hitAt = (k: number, j = 0, cy?: number): Hit | null => {
    const el = svg.current, r = spec.rows[k]; if (!el || !r) return null;
    const a = toScreen(el, L + k * bw + bw * 0.15, y(Math.max(...r.vals, 0))), b = toScreen(el, L + k * bw + bw * 0.85, y(0));
    return { i: k, on: r.vals.length > 1 ? j : undefined, tip: tipOf(k, j), h: true,
      a: { l: a.x, r: b.x, t: Math.min(a.y, cy ?? a.y), b: Math.max(b.y, cy ?? b.y) } };
  };
  const tp = useChartTip({
    n, at: k => hitAt(k, 0), start: () => Math.max(0, spec.rows.findIndex(r => r.hl)),
    pick: (cx, cy) => {
      const el = svg.current; if (!el) return null;
      const p = toSvg(el, cx, cy), k = Math.floor((p.x - L) / bw);
      if (k < 0 || k >= n || p.y < 0 || p.y > H) return null;
      const k0 = spec.rows[k].vals.length, j = Math.max(0, Math.min(k0 - 1, Math.floor((p.x - (L + k * bw + bw * 0.15)) / ((bw * 0.7) / k0))));
      return hitAt(k, j, cy);
    },
  });
  const on = tp.hit?.i;
  return (
    <div {...tp.props}>
      {spec.ref != null && (
        <div className="legend" style={{ marginBottom: 4 }}>
          <span><svg width="22" height="8" aria-hidden="true" style={{ verticalAlign: 1, marginRight: 6 }}><line x1="0" x2="22" y1="4" y2="4" stroke="var(--ink)" strokeDasharray="4 3" /></svg>{spec.refLabel}</span>
        </div>
      )}
      <svg ref={svg} viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={spec.label} style={{ maxHeight: 300 }}>
        {spec.grid.map(([g, lab]) => (
          <g key={g}><line x1={L} x2={W - R} y1={y(g)} y2={y(g)} stroke="var(--line)" /><text x={L - 6} y={y(g) + 4} fontSize="12.5" textAnchor="end" fill="var(--muted)">{lab}</text></g>
        ))}
        {spec.rows.map((r, k) => {
          const k0 = r.vals.length, gw = (bw * 0.7) / k0;
          return (
            <g key={k} opacity={on == null || on === k ? 1 : 0.45}>
              {r.vals.map((v, j) => {
                const x = L + k * bw + bw * 0.15 + j * gw;
                const inside = !spec.above && y(0) - y(v) > 24;   // above: every value label sits over its bar (What-if, readable on any bar colour)
                return (
                  <g key={j}>
                    <rect x={x + 1} y={y(v)} width={gw - 2} height={Math.max(0, y(0) - y(v))} rx="3" fill={r.faint ? 'var(--bar-2)' : r.colors[j]} />
                    {r.valLabels && <text x={x + gw / 2} y={inside ? y(v) + 17 : y(v) - 5} fontSize="12.5" fontWeight="600" textAnchor="middle" fill={inside && !r.faint ? 'var(--on-bar)' : 'var(--ink)'}>{r.valLabels[j]}</text>}
                  </g>
                );
              })}
              {r.hl && <rect x={L + k * bw + bw * 0.08} y={T - 4} width={bw * 0.84} height={H - B - T + 8} rx="6" fill="none" stroke="var(--ink)" strokeDasharray="3 3" />}
              {onPick && r.pick && <rect className="bar-hit" x={L + k * bw} y={T} width={bw} height={H - T} fill="transparent" role="button" tabIndex={0}
                aria-label={`${r.label}: ${r.tips.join('; ')}. ${pickLabel ?? tc('openBehind')}`}
                onClick={() => onPick(r)} onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onPick(r); } }} />}
              <text x={L + k * bw + bw / 2} y={H - B + 16} fontSize="13" textAnchor="middle" fill="var(--muted)">{r.label}</text>
              {r.sub && <text x={L + k * bw + bw / 2} y={H - B + 31} fontSize="12" textAnchor="middle" fill="var(--muted)">{r.sub}</text>}
            </g>
          );
        })}
        {spec.ref != null && <line x1={L} x2={W - R} y1={y(spec.ref)} y2={y(spec.ref)} stroke="var(--ink)" strokeDasharray="4 4" />}
      </svg>
      {tp.box}
    </div>
  );
}

/** Bullet graph (Few): bar = value now, tick = target, diamond = projection, band = projection range.
 *  Positions come from the backend as 0–100 along the scale. */
export function BulletGraph({ g, compact, st, label, note, below }: { g: GoalBar | BulletSpec; compact?: boolean; st?: string; label?: string; note?: string; below?: boolean }) {
  const at = (v: number) => `${v.toFixed(1)}%`;
  const full = !compact && 'nowText' in g ? (g as GoalBar) : null;
  // the goal bar's own hover box (UX fix 5d); compact bullets sit in a tile or step that has its box already
  const tp = useHoverTip(full ? { head: full.sentence, rows: [{ name: tc('nowWhat', { what: full.nowWhat }), val: full.nowText, col: 'var(--primary)' },
    { name: tc('targetWhat', { what: full.targetWhat }), val: full.targetText, col: 'var(--ink)' }, { name: `${i18n.t(full.projDone ? 'common.proj.result' : full.projFallback ? 'common.proj.usual' : 'common.proj.projected')} ${full.projWhat}`, val: full.projText, col: 'var(--due)', proj: true }], cmp: note ?? null, note: full.projMethod ?? undefined } : null, undefined, below);
  return (
    <div {...(full ? { ...tp.props, tabIndex: 0 } : {})} className={`bullet${compact ? ' compact' : ''}${st ? ` st-${st}` : ''}`} role="img" aria-label={label ?? (full ? full.sentence : '')}>
      <div className="bullet-track">
        {g.lo != null && g.hi != null && <span className="bullet-band" style={{ left: at(g.lo), width: at(Math.max(0, g.hi - g.lo)) }} />}
        {g.now != null && <span className="bullet-now" style={{ width: at(g.now) }} />}
        {g.target != null && <span className="bullet-target" style={{ left: at(g.target) }} />}
        {g.proj != null && <span className="bullet-proj" style={{ left: at(g.proj) }} />}
      </div>
      {full && (
        <div className="bullet-key">
          <span><i className="k-now" aria-hidden="true" /><b className="num">{full.nowText}</b> {full.nowWhat}</span>
          <span><i className="k-target" aria-hidden="true" />{tc('target')} <b className="num">{full.targetText}</b> {full.targetWhat}</span>
          <span><i className="k-proj" aria-hidden="true" />{i18n.t(full.projDone ? 'common.proj.result' : full.projFallback ? 'common.proj.usual' : 'common.proj.projected')} <b className="num">{full.projText}</b> {full.projWhat}</span>
        </div>
      )}
      {full && tp.box}
    </div>
  );
}

/** Dashboard main chart (UX fix 5): actual so far (solid), usual (dashed), projection (dotted), optional target line.
 *  kind "time": x = minutes, lines through the day. kind "days": x = day, actual per day as dots joined by a line. */
export function FlowChart({ c, height = 220, fs = 12 }: { c: FlowSpec; height?: number; fs?: number }) {
  // drawn at the panel's real width, so text stays its true size and the chart fills the panel at any screen size
  const box = useRef<HTMLDivElement>(null);
  const [W, setW] = useState(640);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setW(Math.max(320, Math.round(el.clientWidth))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const H = height, L = 4 * fs, R = 12, T = 10, B = 2 * fs;
  const ys = [...c.actual, ...c.usual, ...c.proj].map(p => p[1]).concat(c.target != null ? [c.target] : []);
  const raw = Math.max(1, ...ys) * 1.1, mag = 10 ** Math.floor(Math.log10(raw)), top = c.pct ? 100 : Math.ceil(raw / (mag / 2)) * (mag / 2);   // a round top value
  const bot = c.pct ? Math.max(0, Math.min(...ys, c.target ?? 100) - 10) : 0;
  const lo = c.pct ? Math.floor(bot / 10) * 10 : 0;
  const x = (v: number) => L + ((v - c.x0) / (c.x1 - c.x0)) * (W - L - R);
  const y = (v: number) => T + (H - T - B) * (1 - (v - lo) / (top - lo || 1));
  const path = (pts: [number, number][]) => pts.map(([a, b], i) => `${i ? 'L' : 'M'}${x(a).toFixed(1)} ${y(b).toFixed(1)}`).join(' ');
  const grid = [lo, lo + (top - lo) / 2, top];
  const f = (v: number) => (c.pct ? `${Math.round(v)}%` : fmt(Math.round(v)));
  const svg = useRef<SVGSVGElement>(null);
  const tp = useLineTip(svg, c.hover, x, c.now);
  const gd = tp.hit ? c.hover?.[tp.hit.i] : null;
  const lastA = c.actual[c.actual.length - 1];
  const projPts: [number, number][] = c.kind === 'days' && lastA && c.proj.length ? [lastA, ...c.proj] : c.proj;
  return (
    <div ref={box}><div {...tp.props}><svg ref={svg} viewBox={`0 0 ${W} ${H}`} width="100%" height={H} role="img" aria-label={c.aria} className="flow">
      {grid.map(g => <g key={g}><line x1={L} x2={W - R} y1={y(g)} y2={y(g)} stroke="var(--line)" /><text x={L - 6} y={y(g) + 4} fontSize={fs} textAnchor="end" fill="var(--muted)">{f(g)}</text></g>)}
      {c.target != null && <><line x1={L} x2={W - R} y1={y(c.target)} y2={y(c.target)} stroke="var(--ink)" strokeWidth="1.5" strokeDasharray="10 4" />
        <text x={W - R} y={y(c.target) - 5} fontSize={fs} textAnchor="end" fill="var(--ink)">{c.targetLab}</text></>}
      {c.usual.length > 1 && <path d={path(c.usual)} fill="none" stroke="var(--muted)" strokeWidth="2.5" strokeDasharray="7 5" />}
      {projPts.length > 1 && <path d={path(projPts)} fill="none" stroke="var(--primary)" strokeWidth="2.5" strokeDasharray="1.5 4" strokeLinecap="round" />}
      {c.actual.length > 1 && <path d={path(c.actual)} fill="none" stroke="var(--primary)" strokeWidth="2.5" />}
      {c.kind === 'days' && c.actual.map(([a, b]) => <circle key={a} cx={x(a)} cy={y(b)} r="4" fill="var(--primary)" />)}
      {c.kind === 'days' && c.proj.map(([a, b]) => <circle key={a} cx={x(a)} cy={y(b)} r="4" fill="var(--surface)" stroke="var(--primary)" strokeWidth="2" />)}
      {c.kind === 'time' && <line x1={x(c.now)} x2={x(c.now)} y1={T} y2={H - B} stroke="var(--ink)" strokeDasharray="2 3" opacity=".6" />}
      {c.band && c.band.length > 1 && (   /* UX fix 14b: the projected range (10th to 90th percentile of the other days) */
        <path className="proj-band" d={`M${c.band.map(([u, lo]) => `${x(u).toFixed(1)} ${y(lo).toFixed(1)}`).join(' L')} L${c.band.slice().reverse().map(([u, , hi]) => `${x(u).toFixed(1)} ${y(hi).toFixed(1)}`).join(' L')} Z`} />
      )}
      {c.ticks.map(([a, l], k) => (c.kind === 'time' && a !== c.now && Math.abs(x(a) - x(c.now)) < 40) ? null   // hide a tick label the Now marker would overlap (UX fix 5c)
        : <text key={k} x={x(a)} y={H - 6} fontSize={fs} fill="var(--muted)"
        textAnchor={c.kind === 'days' ? 'middle' : k === 0 ? 'start' : k === c.ticks.length - 1 ? 'end' : 'middle'}>{l}</text>)}
      {gd && <line className="cguide" x1={x(gd.x)} x2={x(gd.x)} y1={T} y2={H - B} />}
    </svg>{tp.box}</div></div>
  );
}
