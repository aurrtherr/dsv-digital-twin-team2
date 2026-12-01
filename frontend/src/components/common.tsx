/// <reference types="vite/client" />
import type { CSSProperties } from 'react';
import type { ReactNode } from 'react';
import { useId } from 'react';
import type { HBars, Rich as RichT, Tag as TagT } from '../types';

export const Rich = ({ r }: { r: RichT }) => (
  <>{r.map(([s, b], k) => (b ? <b key={k}>{s}</b> : <span key={k}>{s}</span>))}</>
);

export const Tag = ({ t }: { t: TagT | null | undefined }) => (t ? <span className={`tag st-${t[0] || 'info'}`}>{t[1]}</span> : null);

// Brand icons and mascot (frontend/src/assets/brand), as built asset URLs keyed by path.
const FILES = import.meta.glob('../assets/brand/{icons,mascot,scenes}/**/*.svg', { eager: true, query: '?url', import: 'default' }) as Record<string, string>;
const asset = (p: string) => FILES[`../assets/brand/${p}.svg`];

export type IconName = 'action' | 'chevron-down' | 'chevron-left' | 'chevron-right' | 'chevron-up' | 'close' | 'filter' | 'focus'
  | 'inbound' | 'low-confidence' | 'ok' | 'order' | 'outbound' | 'pending' | 'planner' | 'record' | 'replay' | 'search' | 'table' | 'warn';
/** Outline icon in the current text colour. 24px base, never below 16px. */
export const Icon = ({ n, size = 24 }: { n: IconName; size?: number }) => (
  <span className="ico" aria-hidden="true" style={{ width: Math.max(16, size), height: Math.max(16, size), ['--ico' as string]: `url("${asset(`icons/ink/${n}`)}")` }} />
);

export type StatusName = 'ok' | 'action' | 'warn' | 'pending' | 'low-confidence';
/** Coloured status icon for the current theme. Always put a text label next to it. */
export const StatusIcon = ({ s, size = 16 }: { s: StatusName; size?: number }) => (
  <>
    <img className="only-light" src={asset(`icons/status-light/${s}`)} width={Math.max(16, size)} height={Math.max(16, size)} alt="" />
    <img className="only-dark" src={asset(`icons/status-dark/${s}`)} width={Math.max(16, size)} height={Math.max(16, size)} alt="" />
  </>
);

/** Pallet pal, only for empty states ('empty') and onboarding or help ('carry'). Never in alerts, errors, late or at-risk orders, charts, tables or status chips. */
/** UX fix 8: the one status vocabulary. Act now (red), Coming up (amber), OK (green), Info (grey, no icon).
 *  Classes .st-act / .st-soon / .st-ok / .st-info are the only status classes in the app. */
export type St = 'act' | 'soon' | 'ok' | 'info';
const ST_ICONS: Record<string, StatusName | undefined> = { act: 'action', soon: 'warn', ok: 'ok' };
export const ST_LABEL: Record<St, string> = { act: 'Act now', soon: 'Coming up', ok: 'OK', info: 'Info' };
export function Status({ s, children, bare }: { s: string; children?: ReactNode; bare?: boolean }) {
  const st = (['act', 'soon', 'ok', 'info'].includes(s) ? s : 'info') as St;
  const ic = ST_ICONS[st];
  return <span className={`st st-${st}${bare ? ' bare' : ''}`}>{ic && <StatusIcon s={ic} />}{children ?? ST_LABEL[st]}</span>;
}

export const Pal = ({ pose = 'empty' }: { pose?: 'empty' | 'carry' }) => (
  <>
    <img className="pal only-light" src={asset(`mascot/pallet-pal-${pose}-light`)} alt="" />
    <img className="pal only-dark" src={asset(`mascot/pallet-pal-${pose}-dark`)} alt="" />
  </>
);

/** Brand scene (light version only: the brand pack has no dark scenes). Decorative: the page text says what it shows. */
export const Scene = ({ n }: { n: 'empty-state' | 'not-found' | 'onboarding' }) => <img className="scene" src={asset(`scenes/scene-${n}`)} alt="" />;

/** Empty state with Pallet pal. `card` uses the dashed empty-card box instead of a plain line. */
/** Dropdown checklist that opens inside its own table row, so only that row grows. At least one box stays ticked. */
export function CheckMenu({ opts, value, onChange, label }: { opts: [string, string, string][]; value: string[]; onChange: (v: string[]) => void; label: string }) {
  const chosen = opts.filter(o => value.includes(o[0])).map(o => o[2]);
  return (
    <details className="chkmenu">
      <summary aria-label={`${label}: ${chosen.join(', ')}. Change`}><span>{chosen.join(', ')}</span><Icon n="chevron-down" size={16} /></summary>
      <div className="chkmenu-list" role="group" aria-label={label}>
        {opts.map(([k, , short]) => {
          const on = value.includes(k);
          return (
            <label key={k} className="ck"><input type="checkbox" checked={on} disabled={on && value.length === 1}
              onChange={() => onChange(on ? value.filter(x => x !== k) : opts.map(o => o[0]).filter(x => x === k || value.includes(x)))} /> {short}</label>
          );
        })}
      </div>
    </details>
  );
}

export const Empty = ({ children, card }: { children: ReactNode; card?: boolean }) => (
  <div className={`${card ? 'empty-card' : 'empty'} has-pal`}><Pal /><div>{children}</div></div>
);

// ---------- UX fix 10: plain words. One tooltip component (an ⓘ next to a word) and one glossary.
export const GLOSSARY: Record<string, string> = {
  'Late': 'Handed over on a later calendar day than planned.',
  'Planned day': 'The day the order is planned to leave the warehouse (Planned Post Date in DSV’s report).',
  'Expected': 'What the twin expects from this week’s pace at this hour. It is not real data.',
  'Milkrun': 'A regular shuttle between DSV sites. It is the one flow where an inbound carton keeps its ID when it leaves, so it can be followed from dock to forwarder.',
  'ASN': 'Advance shipping notice: one inbound delivery and the lines DSV expects in it.',
  'LPN': 'Licence plate number: the ID on an inbound carton or pallet. For Milkrun it is also the outbound carton ID.',
  'Coming up': 'Will become a problem today if nothing changes. The time says when.',
  'Priorities': 'What needs you now, biggest first. Approving one turns it into a task.',
};
/** A word with an ⓘ that explains it on hover or keyboard focus. */
export function Term({ w, children }: { w: string; children?: ReactNode }) {
  const id = useId();
  return (
    <span className="term">{children ?? w}<button type="button" className="ti" aria-label={`What does “${w}” mean?`} aria-describedby={id}>ⓘ</button>
      <span role="tooltip" id={id} className="ti-tip">{GLOSSARY[w] ?? w}</span></span>
  );
}
export const LateChip = () => <span className="chip"><Term w="Late" /></span>;

/** UX fix 10: each screen's subtitle starts with its job. */
export const JOB: Record<string, string> = {
  dashboard: 'See how today is going.',
  priorities: 'Decide what to act on now.',
  tasks: 'Get the agreed work done and confirmed.',
  outbound: 'Outbound: get today’s orders handed over on their planned day.',
  inbound: 'Inbound: get today’s deliveries received on time.',
  activity: 'See what happened in the warehouse in the last few hours.',
  trends: 'Look back over the week, find what keeps going wrong and why, and decide what to change.',   // UX fix 13
  whatif: 'Plan the staff for a change in volume.',
  checks: 'Find the records that look wrong and mark them as checked.',
  rules: 'See every rule the twin watches, who acts on it and why.',
  settings: 'Set how the app looks, the alert limits and who gets each rule’s tasks.',
  atrisk: 'Pack today’s orders in the right order.',
};

export function HBarsView({ h }: { h: HBars }) {
  return (
    <>
      {h.rows.map((r, k) => (
        <div className="hbar" key={k}>
          <span className="nm" title={r.nm}>{r.nm}</span>
          <span className="track"><span className={`fill ${h.cls}`} style={{ width: `${(100 * r.frac).toFixed(1)}%`, display: 'block' }} /></span>
          <span className="n num">{r.nText}</span>
        </div>
      ))}
    </>
  );
}

export function Panel({ title, sub, children, style, className }: { title?: ReactNode; sub?: ReactNode; children?: ReactNode; style?: CSSProperties; className?: string }) {
  return (
    <section className={`panel ${className || ''}`} style={style}>
      {title != null && <h2>{title}</h2>}
      {sub != null && <p className="sec-sub">{sub}</p>}
      {children}
    </section>
  );
}

export const Col = ({ children, stick }: { children: ReactNode; stick?: boolean }) => (
  <div className={stick ? 'stick' : undefined} style={{ display: 'flex', flexDirection: 'column', gap: 20, minWidth: 0 }}>{children}</div>
);

export function Segments({ segs, height = 22, label }: { segs: [number, string, string][]; height?: number; label?: string }) {
  return (
    <div style={{ display: 'flex', height, borderRadius: 6, overflow: 'hidden', gap: 2 }} role="img" aria-label={label}>
      {segs.map(([n, bg, l], k) => (n ? <span key={k} title={`${l}: ${n.toLocaleString('en-US')}`} style={{ flex: n, background: bg, minWidth: 3 }} /> : null))}
    </div>
  );
}
