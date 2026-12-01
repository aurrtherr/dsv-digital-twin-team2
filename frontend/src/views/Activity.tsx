import { useState } from 'react';
import { useApp } from '../ctx';
import { Empty, JOB, Rich } from '../components/common';

// I5 part 2: hourly bars with a hover box showing the exact count (same look as the Inbound receiving-queue chart)
function HourChart({ spec, unit }: { spec: any; unit: string }) {
  const [hov, setHov] = useState<number | null>(null);
  const W = 640, H = 240, L = 40, R = 10, T = 18, B = 42;
  const bw = (W - L - R) / Math.max(spec.rows.length, 1);
  const y = (v: number) => T + (H - T - B) * (1 - v / spec.max);
  const tip = hov === null ? null : spec.rows[hov];
  const tw = 200, th = 42;
  const tx = hov === null ? 0 : Math.min(Math.max(L + hov * bw + bw / 2 - tw / 2, L), W - R - tw);
  const ty = tip ? Math.max(0, y(tip.vals[0]) - th - 6) : 0;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={spec.label} style={{ maxHeight: 300 }} onMouseLeave={() => setHov(null)}>
      {spec.grid.map(([g, lab]: [number, string]) => (
        <g key={g}><line x1={L} x2={W - R} y1={y(g)} y2={y(g)} stroke="var(--line)" /><text x={L - 6} y={y(g) + 4} fontSize="12.5" textAnchor="end" fill="var(--muted)">{lab}</text></g>
      ))}
      {spec.rows.map((r: any, k: number) => (
        <g key={k} onMouseEnter={() => setHov(k)}>
          <rect x={L + k * bw} y={T} width={bw} height={H - T - B} fill="transparent" />
          <rect x={L + k * bw + bw * 0.15} y={y(r.vals[0])} width={bw * 0.7} height={Math.max(0, y(0) - y(r.vals[0]))} rx="3"
            fill="var(--bar)" opacity={hov === null || hov === k ? 1 : 0.4} />
          {r.label && <text x={L + k * bw + bw / 2} y={H - B + 16} fontSize="13" textAnchor="middle" fill="var(--muted)">{r.label}</text>}
          {r.sub && <text x={L + k * bw + bw / 2} y={H - B + 31} fontSize="12" textAnchor="middle" fill="var(--muted)">{r.sub}</text>}
        </g>
      ))}
      {tip && (
        <g pointerEvents="none">
          <rect x={tx} y={ty} width={tw} height={th} rx="6" fill="var(--ink)" />
          <text x={tx + 10} y={ty + 17} fontSize="13" fontWeight="700" fill="var(--surface)">{tip.vText} {unit}</text>
          <text x={tx + 10} y={ty + 33} fontSize="12" fill="var(--surface)">{tip.time}</text>
        </g>
      )}
    </svg>
  );
}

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
      <div className="head"><div><h1>Recent activity</h1><p className="sub"><b>{JOB.activity}</b> <Rich r={d.lead} /></p></div></div>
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
        ) : <Empty>{qq ? `No event in these ${d.hours} hours matches “${q.trim()}”.` : off.length === d.kinds.length ? 'All event types are switched off. Click one above to show it.' : `No events recorded in these ${d.hours} hours.`}</Empty>}
      </section>
      <section className="panel"><h2>Work done each hour, last 24 h <span className="muted small">({d.chartRange})</span></h2>
        <p className="sec-sub">One bar per hour. Each event type has its own chart because ASNs, orders and cartons are different units. Hover over a bar to see its exact count.</p>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 28 }}>
          {d.charts.map((c: any) => (
            <div key={c.k}>
              <h3 style={{ margin: '0 0 2px', fontSize: 'var(--fs-md, 1rem)' }}>{c.lab}</h3>
              <p className="muted small" style={{ margin: '0 0 6px' }}>{c.total} {c.unit} · {c.peak}</p>
              <HourChart spec={c.spec} unit={c.unit} />
              {c.note && <p className="muted small" style={{ margin: '4px 0 0' }}>{c.note}</p>}
            </div>
          ))}
        </div>
      </section>
      <p className="foot-note">{d.foot}</p>
    </>
  );
}