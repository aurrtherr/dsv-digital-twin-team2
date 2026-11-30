import { useState } from 'react';
import { useApp } from '../ctx';
import { Rich } from '../components/common';

// I5: what the data recorded in the 3 hours up to the time on the timeline, newest first
export default function Activity() {
  const { frame, set, openOrder, openAsn } = useApp();
  const d = frame.data;
  const [off, setOff] = useState<string[]>([]);   // event types switched off
  const [q, setQ] = useState('');
  const [cap, setCap] = useState(50);
  const qq = q.trim().toLowerCase();
  const shown = d.events.filter((e: any) => !off.includes(e.k) && (!qq || e.id.toLowerCase().includes(qq) || e.sub.toLowerCase().includes(qq)));
  const toggle = (k: string) => { setOff(o => (o.includes(k) ? o.filter(x => x !== k) : [...o, k])); setCap(50); };
  const open = (e: any) => (e.open === 'asn' ? openAsn(e.i) : openOrder(e.i));
  return (
    <>
      <div className="head"><div><h1>Recent activity</h1><p className="sub"><Rich r={d.lead} /></p></div></div>
      <section className="panel"><h2>Recent warehouse events <span className="muted small">({d.range})</span></h2>
        <p className="sec-sub">Pick how far back to look and which event types to show. To look at an earlier time, move the timeline back.</p>
        <div className="chips" role="group" aria-label="Look back" style={{ marginBottom: 8 }}>
          <span className="muted small">Look back:</span>
          {d.hourOpts.map((h: number) => (
            <button key={h} type="button" className={`btn sm${d.hours === h ? ' pri' : ''}`} aria-pressed={d.hours === h} onClick={() => { set({ acH: h }); setCap(50); }}>{h} h</button>
          ))}
        </div>
        <div className="chips" role="group" aria-label="Event types" style={{ marginBottom: 12 }}>
          {d.kinds.map((k: any) => (
            <button key={k.k} type="button" className={`btn sm${off.includes(k.k) ? '' : ' pri'}`} aria-pressed={!off.includes(k.k)} onClick={() => toggle(k.k)}>
              {k.lab} · {k.nText} {k.unit === 'ASN' ? 'ASNs' : k.unit === 'Order' ? 'orders' : 'cartons'}
            </button>
          ))}
        </div>
        <div className="search" style={{ maxWidth: 420, marginBottom: 12 }}>
          <input value={q} onChange={e => { setQ(e.target.value); setCap(50); }} placeholder="Search ASN, order or carton (part of the number is fine)" aria-label="Search events" />
          {q && <button className="btn" type="button" onClick={() => setQ('')}>Clear</button>}
        </div>
        {shown.length ? (
          <>
            <div className="tbl-wrap"><table>
                <thead><tr><th>Time</th><th>Event</th><th>Number</th><th>Details</th></tr></thead>
              <tbody>{shown.slice(0, cap).map((e: any, n: number) => (
                <tr key={n}>
                  <td className="num">{e.at}</td>
                  <td>{e.what}</td>
                  <td><span className="muted small">{e.unit} </span>
                    {e.unit !== 'Carton' ? <button type="button" className="lnk num" onClick={() => open(e)}>{e.id}</button> : <span className="num">{e.id}</span>}</td>
                  <td className="muted small">
                    {e.unit === 'Carton'
                      ? (e.open ? <>for order <button type="button" className="lnk num" onClick={() => open(e)}>{e.sub}</button></> : `for order ${e.sub} (not in the order list)`)
                      : e.sub || '—'}
                  </td>
                </tr>))}</tbody>
            </table></div>
            <p className="muted small" style={{ margin: '10px 0 0' }}>
              Showing {Math.min(cap, shown.length).toLocaleString('en-US')} of {shown.length.toLocaleString('en-US')} events.
              {shown.length > cap && <> <button type="button" className="btn sm" onClick={() => setCap(cap + 50)}>Show 50 more</button></>}
            </p>
          </>
        ) : <div className="empty">{qq ? `No event in these ${d.hours} hours matches “${q.trim()}”.` : `No events recorded in these ${d.hours} hours.`}</div>}
      </section>
      <p className="foot-note">{d.foot}</p>
    </>
  );
}