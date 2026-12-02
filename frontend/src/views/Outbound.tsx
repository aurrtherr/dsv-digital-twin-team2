import { useApp } from '../ctx';
import { PageCardsView } from '../components/Card';
import { SvgBars } from '../components/charts';
import { HBarsView, JOB, LateChip, Rich, Term } from '../components/common';
import { LookupForm, OrderTable, ProjPanelView } from '../components/OrderTable';

// I7: compact cells so the matrix fits the column
const MX = { padding: 4, verticalAlign: 'middle' };

export default function Outbound() {
  const { frame, set, ui } = useApp();
  const d = frame.data;
  const tabs: [string, string][] = [['lane', 'Country · forwarder'], ['fwd', 'Forwarder'], ['ctry', 'Country']];
  return (
    <>
      <div className="head"><div><h1>Outbound</h1><p className="sub"><b>{JOB.outbound}</b> <Rich r={d.lead} /> Open any order to see its lines and cartons.</p></div>
        <div className="chips"><LateChip /><LookupForm /></div></div>
      <ProjPanelView p={d.proj} />
      <div className="grid2">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20, minWidth: 0 }}>
          {/* UX fix 9: the screen's question is "which orders are stuck, and where?", so the grouped list leads */}
          <section className="panel">
            <div className="head" style={{ alignItems: 'center', marginBottom: 6 }}><h2 style={{ margin: 0 }}>Where the overdue orders sit</h2>
              <div className="chips" role="group" aria-label="Group by">
                {tabs.map(([k, l]) => <button key={k} type="button" className={`btn sm${d.by === k ? ' pri' : ''}`} aria-pressed={d.by === k} onClick={() => set({ obBy: k, obSel: null })}>{l}</button>)}
              </div></div>
            <p className="sec-sub">Sorted by orders past their planned day. Pick a row to see its orders.</p>
            <div className="tbl-wrap"><table>
              <thead><tr><th>{d.groupHead}</th><th style={{ width: '34%' }}>Past <Term w="Planned day">planned day</Term></th><th className="r">Due today</th><th className="r">Not packed</th></tr></thead>
              <tbody>{d.rows.map((r: any) => (
                <tr key={r.k} style={r.sel ? { background: 'var(--accent-soft)' } : undefined}>
                  <td><button type="button" className="lnk" aria-pressed={r.sel} onClick={() => set({ obSel: r.k, obCap: 15 })}>{r.lab}</button>{r.tk && <> <span className="tag st-info">{r.tk} task open</span></>}</td>
                  <td><div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <span className="track" style={{ flex: 1, height: 8, background: 'var(--surface-2)', borderRadius: 4, display: 'block' }}><span style={{ display: 'block', height: 8, borderRadius: 4, width: `${(100 * r.frac).toFixed(1)}%`, background: 'var(--late)' }} /></span>
                    <b className="num" style={{ minWidth: 42, textAlign: 'right' }}>{r.pastText}</b></div></td>
                  <td className="r num">{r.due ?? <span className="muted">–</span>}</td>
                  <td className="r num">{r.np ? <b style={{ color: 'var(--due)' }}>{r.np}</b> : <span className="muted">–</span>}</td>
                </tr>))}</tbody>
            </table></div>
            <p className="muted small" style={{ margin: '10px 0 0' }}>{d.groupsNote}</p>
          </section>
          <section className="panel"><h2>{d.total} open orders at {d.hh}</h2>
            <div style={{ display: 'flex', height: 22, borderRadius: 6, overflow: 'hidden', gap: 2 }}>
              {d.seg.map((x: any, i: number) => (x[1] ? <span key={i} title={`${x[0]}: ${x[3]}`} style={{ flex: x[1], background: x[2] }} /> : null))}
            </div>
            <div className="legend" style={{ marginTop: 10 }}>{d.seg.map((x: any, i: number) => <span key={i}><i style={{ background: x[2] }} />{x[0]} <b className="num" style={{ color: 'var(--ink)' }}>{x[3]}</b></span>)}</div>
          </section>
          <section className="panel"><h2>How long the overdue orders have waited</h2><p className="sec-sub"><Rich r={d.age.sub} /></p><HBarsView h={d.age.bars} /></section>
          <section className="panel"><h2>Overdue orders by forwarder and country</h2>
            {d.matrix ? (
              <>
                <p className="sec-sub"><Rich r={d.matrix.sub} /> Pick a cell to see that lane’s orders below.</p>
                <div className="tbl-wrap"><table>
                  <thead><tr><th style={MX}>Forwarder</th>{d.matrix.cols.map((c: string) => <th key={c} className="r" style={MX}>{c}</th>)}
                    {d.matrix.otherCol && <th className="r" style={MX}>{d.matrix.otherCol}</th>}<th className="r" style={MX}>Total</th></tr></thead>
                  <tbody>{d.matrix.rows.map((r: any) => (
                    <tr key={r.lab}><td style={{ ...MX, whiteSpace: 'nowrap' }}>{r.lab}</td>
                      {r.cells.map((c: any, i: number) => (
                        <td key={i} className="r num" title={c.tip} style={{ ...MX, background: c.shade ? `color-mix(in srgb, var(--late) ${c.shade}%, transparent)` : undefined, boxShadow: c.sel ? 'inset 0 0 0 2px var(--ink)' : undefined }}>
                          {c.k ? <button type="button" className="lnk num" style={{ color: 'var(--ink)', padding: 0, width: '100%', textAlign: 'right' }} aria-pressed={c.sel} aria-label={c.tip} onClick={() => set({ obBy: 'lane', obSel: c.k, obCap: 15 })}>{c.text}</button>
                            : c.text ?? <span className="muted">–</span>}
                        </td>))}
                      {d.matrix.otherCol && <td className="r num" style={MX}>{r.other ?? <span className="muted">–</span>}</td>}
                      <td className="r num" style={MX}><b>{r.total}</b></td></tr>))}
                    <tr><td style={MX}><b>Total</b></td>{d.matrix.colTotals.map((n: string, i: number) => <td key={i} className="r num" style={MX}><b>{n}</b></td>)}
                      {d.matrix.otherCol && <td className="r num" style={MX}><b>{d.matrix.otherTotal}</b></td>}<td className="r num" style={MX}><b>{d.matrix.total}</b></td></tr>
                  </tbody>
                </table></div>
                <p className="muted small" style={{ margin: '10px 0 0' }}>{d.matrix.note}</p>
              </>
            ) : <div className="empty">No orders are past their planned day.</div>}
          </section>
          {d.sel && (
            <section className="panel"><h2>{d.sel.lab} <span className="muted small">({d.sel.open} open)</span></h2><p className="sec-sub">Order → lines → cartons: open an order key.</p>
              {d.sel.dueTable && <>   {/* UX fix 14c */}
                <h3 className="tp-h" style={{ margin: '4px 0 6px' }}>Due today in this group, most likely late first</h3>
                <OrderTable tb={d.sel.dueTable} />
                <h3 className="tp-h" style={{ margin: '16px 0 6px' }}>All open orders in this group, oldest planned day first</h3>
              </>}
              <OrderTable tb={d.sel.table} />
              {d.sel.moreBtn && <button type="button" className="btn sm" style={{ marginTop: 10 }} onClick={() => set({ obCap: ui.obCap > 15 ? 15 : 60 })}>Show {d.sel.moreBtn}</button>}
            </section>
          )}
          <section className="panel"><h2>Shipped quantity (handed over to forwarder)</h2><p className="sec-sub"><Rich r={d.qty.sub} /></p>
            <div style={{ display: 'flex', gap: 28, flexWrap: 'wrap', marginBottom: 14 }}>{d.qty.tiles.map((x: any) => (
              <div key={x.lab}><div className="muted small">{x.lab}</div><div className="big" title={x.full}>{x.val}</div><div className="muted small">{x.foot}</div></div>))}</div>
            <SvgBars spec={d.qty.chart} />
            {d.qty.rows.length ? (
              <div className="tbl-wrap"><table>
                <thead><tr><th>{d.groupHead}</th><th className="r">Today</th><th className="r">This week</th><th className="r">Share</th><th className="r">Lines</th></tr></thead>
                <tbody>{d.qty.rows.map((r: any) => <tr key={r.lab}><td>{r.lab}</td><td className="r num">{r.today ?? <span className="muted">–</span>}</td><td className="r num"><b>{r.week}</b></td><td className="r num">{r.share}</td><td className="r num">{r.lines}</td></tr>)}
                  <tr><td><b>{d.qty.total.lab}</b></td><td className="r num"><b>{d.qty.total.today ?? '–'}</b></td><td className="r num"><b>{d.qty.total.week}</b></td><td className="r num"><b>{d.qty.total.share}</b></td><td className="r num"><b>{d.qty.total.lines}</b></td></tr></tbody>
              </table></div>
            ) : <div className="empty">Nothing has been handed over yet this week.</div>}
            <p className="muted small" style={{ margin: '10px 0 0' }}>{d.qty.note}</p>
          </section>
        </div>
        <div className="stick" style={{ display: 'flex', flexDirection: 'column', gap: 20, minWidth: 0 }}><PageCardsView p={d.cards} /></div>
      </div>
      <p className="foot-note">{d.foot}</p>
    </>
  );
}
