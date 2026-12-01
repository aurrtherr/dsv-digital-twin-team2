import type { OrderTable as T, ProjPanel } from '../types';
import { useApp } from '../ctx';
import { HBarsView, Rich, StatusIcon } from './common';
import { useHoverTip } from './charts';

const stateTag = (st: string) => (st === 'Past planned day' ? 'act' : st === 'Due today' ? 'soon' : 'info');

// UX fix 14c: "82% · 41 similar", with the reason in words in the shared hover box
function Likely({ l }: { l: { pct: number; text: string; why: string } }) {
  const tp = useHoverTip({ head: 'Similar orders were late', rows: [{ name: 'Late share', val: l.text }], note: l.why });
  return <span className={`likely${l.pct >= 50 ? ' hi' : ''}`} tabIndex={0} aria-label={`${l.text}. ${l.why}`} {...tp.props}>{l.text}{tp.box}</span>;
}

export function OrderTable({ tb }: { tb: T }) {
  const { openOrder } = useApp();
  return (
    <>
      <div className="tbl-wrap"><table>
        <thead><tr><th>Order</th>{!tb.hideC && <th>Country</th>}{!tb.hideF && <th>Forwarder</th>}<th>Planned</th><th>Status</th><th>Packed</th><th className="r">Lines</th><th className="r">Cartons</th>{tb.likelyCol && <th className="r">Likely late</th>}</tr></thead>
        <tbody>
          {tb.rows.map(o => (
            <tr key={o.i}>
              <td><button type="button" className="lnk num" onClick={() => openOrder(o.i)}>{o.key}</button></td>
              {!tb.hideC && <td>{o.country}</td>}{!tb.hideF && <td>{o.fwd}</td>}
              <td>{o.planned}</td><td><span className={`tag st-${stateTag(o.state)}`}>{o.state}</span></td>
              <td>{o.packed ? <span className="ico-lab"><StatusIcon s="ok" /> {o.packed}</span> : <span className="muted">not yet</span>}</td>
              <td className="r num">{o.lines}</td><td className="r num">{o.cartons}</td>
              {tb.likelyCol && <td className="r num">{o.likely ? <Likely l={o.likely} /> : <span className="muted">–</span>}</td>}
            </tr>
          ))}
        </tbody>
      </table></div>
      {tb.more && <p className="muted small" style={{ margin: '8px 0 0' }}>{tb.more}</p>}
      {tb.likelyNote && <p className="muted small" style={{ margin: '6px 0 0' }}>{tb.likelyNote} “–” = not due today, or too few similar orders.</p>}
    </>
  );
}

export function LookupForm() {
  const { lookup } = useApp();
  return (
    <form className="search" style={{ maxWidth: 420 }} onSubmit={e => { e.preventDefault(); const q = (new FormData(e.currentTarget).get('q') as string || '').trim(); if (q) lookup(q); }}>
      <input name="q" placeholder="Order key or ASN" aria-label="Open an order or ASN" /><button className="btn" type="submit">Open</button>
    </form>
  );
}

export function ProjPanelView({ p }: { p: ProjPanel | null }) {
  if (!p) return null;
  return (
    <section className="panel" style={{ marginBottom: 20, border: '1.5px dashed var(--due)' }}>
      <h2>Projection to {p.at} <span className="tag st-info" style={{ marginLeft: 6 }}>Projection</span></h2>
      {p.kind === 'inbound' ? (
        p.rows && p.rows.length ? (
          <div className="tbl-wrap"><table><thead><tr><th>ASN</th><th>Type</th><th>Docked</th><th>Passes usual time</th></tr></thead>
            <tbody>{p.rows.map((r, i) => <tr key={i}><td className="num">{r.asn}</td><td>{r.type}</td><td className="num">{r.docked}</td><td className="num"><b>{r.passes}</b></td></tr>)}</tbody></table></div>
        ) : <div className="empty">No delivery now at the dock passes its usual time before {p.at}.</div>
      ) : (
        <>
          <div className="chips" style={{ marginBottom: 10 }}>{(p.chips || []).map((c, i) => <span className="chip" key={i}><Rich r={c} /></span>)}</div>
          {p.method && <p className="muted small" style={{ margin: '0 0 10px' }}>How: {p.method}</p>}
          {p.lanes && p.lanes.length > 0 && (
            <>
              <p className="sec-sub">Groups that join the overdue list at midnight if not picked up:</p>
              <HBarsView h={{ kind: 'hbars', cls: '', rows: p.lanes.map(([nm, n]) => ({ nm, n, nText: n.toLocaleString('en-US'), frac: n / Math.max(1, ...p.lanes!.map(l => l[1])) })) }} />
            </>
          )}
        </>
      )}
    </section>
  );
}
