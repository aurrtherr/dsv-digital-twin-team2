import type { Kpi, ProjCard, ProjKpis } from '../types';
import { useApp } from '../ctx';
import { DayChartView, DockStrip, OnTimeBar, ProjChartView, useHoverTip, WeekBarsView } from './charts';
import { Pal, Status } from './common';
import i18n from '../i18n';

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
  <p className="klegend" title={i18n.t('dashboard.legendTip', { ontime })}>
    <Status s="act" /> <Status s="soon" /> <Status s="ok" /> <Status s="info" /> <span className="muted">· {i18n.t('dashboard.legend')}</span></p>
);

export function ProjCardView({ p }: { p: ProjCard }) {
  const c = p.chart;
  return (
    <div className={`kpi proj st-${p.st}`}>
      <div className="khead"><span className="lab">{p.lab}</span><span className={`st st-${p.st}`} style={{ border: '1px dashed currentColor', background: 'transparent' }}>{i18n.t('nav.projection')}</span></div>
      <div className="krow kwide"><span className="val">{p.val.main}{p.val.sub && <> <span className="muted small">{p.val.sub}</span></>}</span><div className="kside"><div className="def">{p.foot}</div></div></div>
      {c && <div className="pchart">{c.type === 'proj' ? <ProjChartView c={c} /> : c.type === 'ontime' ? <OnTimeBar o={c} /> : <DockStrip d={c} />}</div>}
    </div>
  );
}

export function ProjKpisView({ p }: { p: ProjKpis }) {
  if (!p.cards.length) return <div className="empty-card has-pal"><Pal /><p>{i18n.t('checks.noProj')}</p></div>;
  return (
    <>
      <div className="kpis projg">{p.cards.map((c, i) => <ProjCardView key={i} p={c} />)}</div>
      <p className="klegend">{p.legend}</p>
    </>
  );
}
