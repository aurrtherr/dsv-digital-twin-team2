import { useApp } from '../ctx';
import { KpiGrid } from '../components/Kpi';
import { PageCardsView } from '../components/Card';
import { JOB, Rich } from '../components/common';
import { useState } from 'react';
import i18n from '../i18n';

const tc = (k: string, o?: Record<string, unknown>) => i18n.t(`checks.${k}`, o ?? {}) as string;

export default function Checks() {
  const { frame, openOrder } = useApp();
  const d = frame.data;
  const [cmOpen, setCmOpen] = useState(false);
  return (
    <>
      <div className="head"><div><h1>{i18n.t('nav.views.checks')}</h1><p className="sub"><b>{JOB.checks}</b> <Rich r={d.lead} /></p></div><span className="chip">{tc('owner')} <b>{i18n.t('login.roles.dq.name')}</b></span></div>
      <div className="grid2">
        <section className="panel"><h2>{tc('h')}</h2><p className="sec-sub">{tc('sub')}</p>
          <div className="tbl-wrap"><table><thead><tr><th>{tc('rule')}</th><th>{tc('check')}</th><th className="r">{tc('count')}</th><th>{tc('unit')}</th><th>{tc('note')}</th></tr></thead>
            <tbody>{d.rows.map((r: any, i: number) => (
              <tr key={i}><td><span className="rid">{r.rule}</span></td><td>{r.check}</td>
                <td className="r num" style={{ whiteSpace: 'nowrap' }}>{r.count == null ? tc('live') : <>
                  <span style={{ display: 'inline-block', verticalAlign: 'middle', width: 60, height: 8, background: 'var(--surface-2)', borderRadius: 4, marginRight: 8, overflow: 'hidden' }} aria-hidden="true">
                    <span style={{ display: 'block', height: 8, background: r.rule === '—' ? 'var(--bar-2)' : 'var(--due)', width: `${(100 * r.frac).toFixed(0)}%` }} /></span>{r.countText}</>}</td>
                <td className="muted">{r.unit}</td><td className="muted">{r.note}</td></tr>
            ))}</tbody></table></div>
          <p className="muted small" style={{ margin: '10px 0 0' }}>{tc('resolved')}</p>
        </section>
        <div className="stick" style={{ display: 'flex', flexDirection: 'column', gap: 20, minWidth: 0 }}><PageCardsView p={d.cards} /></div>
      </div>
      <KpiGrid ks={d.kpis} />   {/* UX fix 9: below the lead table; numbers and comparisons, no tile charts */}
      {d.cm && d.cm.tot > 0 && (
        <section className="panel" style={{ marginTop: 20 }}>
          <h2>DQ-04 · {tc('cmH')} <span className="muted small">{tc('cmN', { n: d.cm.n, tot: d.cm.tot, at: d.cm.at })}</span></h2>
          <p className="sec-sub">{tc('cmSub')}</p>
          {d.cm.n ? (
              <details className="others" onToggle={e => setCmOpen((e.currentTarget as HTMLDetailsElement).open)}>
              <summary style={{ cursor: 'pointer' }}>{cmOpen ? '▾' : '▸'} {tc(cmOpen ? 'cmHide' : 'cmShow', { n: d.cm.n })}</summary>
              <div className="tbl-wrap" style={{ marginTop: 8 }}><table>
                <thead><tr><th>{i18n.t('outbound.tbl.order')}</th><th>{tc('left')}</th><th>SKU</th><th>{tc('lot')}</th><th className="r">{i18n.t('dialogs.asn.received')} <span className="muted small">{tc('inb')}</span></th><th className="r">{tc('shipped')} <span className="muted small">{tc('outb')}</span></th><th className="r">{tc('diff')}</th></tr></thead>
                <tbody>{d.cm.rows.flatMap((o: any) => o.lines.map((l: any, j: number) => (
                  <tr key={`${o.i}-${j}`}>
                    <td>{j === 0 && <button type="button" className="lnk num" onClick={() => openOrder(o.i)}>{o.order}</button>}</td>
                    <td className="num">{j === 0 ? o.handed : ''}</td>
                    <td className="num">{l.sku}</td><td className="num">{l.lot}</td>
                    <td className="r num">{l.rcv}</td><td className="r num">{l.shp}</td>
                    <td className="r num">{l.diff}{l.dbl && <> <span className="tag st-info">2×</span></>}</td>
                  </tr>)))}</tbody></table></div>
            </details>
          ) : <div className="empty">{tc('none')}</div>}
        </section>
      )}
    </>
  );
}
