import type { Kpi, ProjCard, ProjKpis } from '../types';
import { useApp } from '../ctx';
import { DayChartView, DockStrip, OnTimeBar, ProjChartView, useHoverTip, WeekBarsView } from './charts';
import { Pal, Status } from './common';

export function KpiCard({ k, big = true }: { k: Kpi; big?: boolean }) {
  const { go } = useApp();
  const tp = useHoverTip(k.tip, '.pchart');   // hover detail for the tile (UX fix 5d); the chart inside has its own
  const stat = <Status s={k.st}>{k.word}</Status>;
  const body = (
    <>
      <div className="khead"><span className="lab">{k.lab}</span>{stat}</div>
      {big ? (
        <div className="krow kwide"><span className="val">{k.valText}</span><div className="kside"><div className="cmp">{k.cmp}</div><div className="def">{k.def}</div></div></div>
      ) : (
        <><div className="krow"><span className="val">{k.valText}</span></div><div className="cmp">{k.cmp}</div><div className="def">{k.def}</div></>
      )}
      {big && k.chart && <div className="pchart">{k.chart.type === 'day' ? <DayChartView c={k.chart} /> : <WeekBarsView c={k.chart} />}</div>}
      {k.go && <div className="go">{k.goLab} →</div>}
      {tp.box}
    </>
  );
  return k.go
    ? <button type="button" className={`kpi st-${k.st}`} onClick={() => go(k.go!)} {...tp.props}>{body}</button>
    : <div className={`kpi st-${k.st}`} tabIndex={k.tip ? 0 : undefined} {...tp.props}>{body}</div>;
}

export const KpiGrid = ({ ks }: { ks: Kpi[] }) => <div className="kpis big">{ks.map((k, i) => <KpiCard key={i} k={k} />)}</div>;

// One line (UX fix 8); the thresholds sit in the tooltip
export const KpiLegend = ({ ontime }: { ontime: number }) => (
  <p className="klegend" title={`Compared with this week’s usual level at this time of day. OK: at or better than usual. Coming up: up to 25% worse (or up to 10 points under the ${ontime}% on-time target). Act now: more than 25% worse. Info: no good or bad direction. The operations manager can change these limits.`}>
    <Status s="act" /> <Status s="soon" /> <Status s="ok" /> <Status s="info" /> <span className="muted">· against this week’s usual level</span></p>
);

export function ProjCardView({ p }: { p: ProjCard }) {
  const c = p.chart;
  return (
    <div className={`kpi proj st-${p.st}`}>
      <div className="khead"><span className="lab">{p.lab}</span><span className={`st st-${p.st}`} style={{ border: '1px dashed currentColor', background: 'transparent' }}>Projection</span></div>
      <div className="krow kwide"><span className="val">{p.val.main}{p.val.sub && <> <span className="muted small">{p.val.sub}</span></>}</span><div className="kside"><div className="def">{p.foot}</div></div></div>
      {c && <div className="pchart">{c.type === 'proj' ? <ProjChartView c={c} /> : c.type === 'ontime' ? <OnTimeBar o={c} /> : <DockStrip d={c} />}</div>}
    </div>
  );
}

export function ProjKpisView({ p }: { p: ProjKpis }) {
  if (!p.cards.length) return <div className="empty-card has-pal"><Pal /><p>No projection for data checks: they are about records that already exist.</p></div>;
  return (
    <>
      <div className="kpis projg">{p.cards.map((c, i) => <ProjCardView key={i} p={c} />)}</div>
      <p className="klegend">{p.legend}</p>
    </>
  );
}
