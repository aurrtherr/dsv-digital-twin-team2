import { useApp } from '../ctx';
import { KpiGrid } from '../components/Kpi';
import { PageCardsView } from '../components/Card';
import { JOB, Rich } from '../components/common';
import { useState } from 'react';

export default function Checks() {
  const { frame, openOrder } = useApp();
  const d = frame.data;
  const [cmOpen, setCmOpen] = useState(false);
  return (
    <>
      <div className="head"><div><h1>Data checks</h1><p className="sub"><b>{JOB.checks}</b> <Rich r={d.lead} /></p></div><span className="chip">Owner: <b>Data owner</b></span></div>
      <div className="grid2">
        <section className="panel"><h2>This week’s checks</h2><p className="sec-sub">Counts up to the time on the timeline; each note gives the week’s total. “Live” checks raise cards as the replay runs.</p>
          <div className="tbl-wrap"><table><thead><tr><th>Rule</th><th>Check</th><th className="r">Count</th><th>Unit</th><th>Note</th></tr></thead>
            <tbody>{d.rows.map((r: any, i: number) => (
              <tr key={i}><td><span className="rid">{r.rule}</span></td><td>{r.check}</td>
                <td className="r num" style={{ whiteSpace: 'nowrap' }}>{r.count == null ? 'live' : <>
                  <span style={{ display: 'inline-block', verticalAlign: 'middle', width: 60, height: 8, background: 'var(--surface-2)', borderRadius: 4, marginRight: 8, overflow: 'hidden' }} aria-hidden="true">
                    <span style={{ display: 'block', height: 8, background: r.rule === '—' ? 'var(--bar-2)' : 'var(--due)', width: `${(100 * r.frac).toFixed(0)}%` }} /></span>{r.countText}</>}</td>
                <td className="muted">{r.unit}</td><td className="muted">{r.note}</td></tr>
            ))}</tbody></table></div>
          <p className="muted small" style={{ margin: '10px 0 0' }}>Already resolved: inbound times run 8 h behind outbound, a time-zone setting. The twin corrects this automatically.</p>
        </section>
        <div className="stick" style={{ display: 'flex', flexDirection: 'column', gap: 20, minWidth: 0 }}><PageCardsView p={d.cards} /></div>
      </div>
      <KpiGrid ks={d.kpis} />   {/* UX fix 9: below the lead table; numbers and comparisons, no tile charts */}
      {d.cm && d.cm.tot > 0 && (
        <section className="panel" style={{ marginTop: 20 }}>
          <h2>DQ-04 · Milkrun orders whose contents differ <span className="muted small">({d.cm.n} of {d.cm.tot} seen by {d.cm.at})</span></h2>
          <p className="sec-sub">An order appears once it has left the warehouse (handed over to the forwarder), so this list grows as the replay runs. Received = inbound Qty Rcvd for the order’s cartons; shipped = outbound Qty Shipped, once per order line. Compared per SKU + vendor lot.</p>
          {d.cm.n ? (
              <details className="others" onToggle={e => setCmOpen((e.currentTarget as HTMLDetailsElement).open)}>
              <summary style={{ cursor: 'pointer' }}>{cmOpen ? '▾ Hide' : '▸ Show'} the {d.cm.n} orders, most recent to leave first</summary>
              <div className="tbl-wrap" style={{ marginTop: 8 }}><table>
                <thead><tr><th>Order</th><th>Left warehouse</th><th>SKU</th><th>Vendor lot</th><th className="r">Received <span className="muted small">(inbound)</span></th><th className="r">Shipped out <span className="muted small">(outbound)</span></th><th className="r">Received − shipped</th></tr></thead>
                <tbody>{d.cm.rows.flatMap((o: any) => o.lines.map((l: any, j: number) => (
                  <tr key={`${o.i}-${j}`}>
                    <td>{j === 0 && <button type="button" className="lnk num" onClick={() => openOrder(o.i)}>{o.order}</button>}</td>
                    <td className="num">{j === 0 ? o.handed : ''}</td>
                    <td className="num">{l.sku}</td><td className="num">{l.lot}</td>
                    <td className="r num">{l.rcv}</td><td className="r num">{l.shp}</td>
                    <td className="r num">{l.diff}{l.dbl && <> <span className="tag st-info">2×</span></>}</td>
                  </tr>)))}</tbody></table></div>
            </details>
          ) : <div className="empty">None of these orders has left the warehouse yet at this time.</div>}
        </section>
      )}
    </>
  );
}
