import { useState } from 'react';
import { useApp } from '../ctx';
import { Empty, JOB, Rich } from '../components/common';
import i18n from '../i18n';
import { fmt } from '../format';

const ta = (k: string, o?: Record<string, unknown>) => i18n.t(`activity.${k}`, o ?? {}) as string;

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
      <div className="head"><div><h1>{i18n.t('nav.views.activity')}</h1><p className="sub"><b>{JOB.activity}</b> <Rich r={d.lead} /></p></div></div>
      <section className="panel"><h2>{ta('events')} <span className="muted small">({d.range})</span></h2>
        <p className="sec-sub">{ta('eventsSub')}</p>
        <div className="chips" role="group" aria-label={i18n.t('dialogs.rg.back')} style={{ marginBottom: 8 }}>
          <span className="muted small">{ta('lookBack')}</span>
          {d.hourOpts.map((h: number) => (
            <button key={h} type="button" className={`btn sm${d.hours === h ? ' pri' : ''}`} aria-pressed={d.hours === h} onClick={() => { set({ acH: h }); setCap(50); }}>{i18n.t('common.h', { n: h })}</button>
          ))}
        </div>
        <div className="chips" role="group" aria-label={ta('types')} style={{ marginBottom: 12 }}>
          {d.kinds.map((k: any) => (
            <button key={k.k} type="button" className={`btn sm${off.includes(k.k) ? '' : ' pri'}`} aria-pressed={!off.includes(k.k)} onClick={() => toggle(k.k)}>
              {k.lab} · {ta(`units.${k.unit}`, { n: k.nText })}
            </button>
          ))}
        </div>
        <div className="search" style={{ maxWidth: 420, marginBottom: 12 }}>
          <input value={q} onChange={e => { setQ(e.target.value); setCap(50); }} placeholder={ta('searchPh')} aria-label={ta('searchAria')} />
          {q && <button className="btn" type="button" onClick={() => setQ('')}>{ta('clear')}</button>}
        </div>
        {shown.length ? (
          <>
            <div className="tbl-wrap"><table>
              <thead><tr><th>{ta('time')}</th><th>{ta('event')}</th><th>{ta('number')}</th><th>{i18n.t('common.details')}</th></tr></thead>
              <tbody>{shown.slice(0, cap).map((e: any, n: number) => (
                <tr key={n}>
                  <td className="num">{e.at}</td>
                  <td>{e.what}</td>
                  <td><span className="muted small">{ta(`unit.${e.unit}`, { defaultValue: e.unit })} </span>
                    {e.unit !== 'Carton' ? <button type="button" className="lnk num" onClick={() => open(e)}>{e.id}</button> : <span className="num">{e.id}</span>}</td>
                  <td className="muted small">
                    {e.unit === 'Carton'
                      ? (e.open ? <>{ta('forOrder')} <button type="button" className="lnk num" onClick={() => open(e)}>{e.sub}</button></> : ta('forOrderMissing', { o: e.sub }))
                      : e.sub || '—'}
                  </td>
                </tr>))}</tbody>
            </table></div>
            <p className="muted small" style={{ margin: '10px 0 0' }}>
              {ta('showing', { a: fmt(Math.min(cap, shown.length)), b: fmt(shown.length) })}
              {shown.length > cap && <> <button type="button" className="btn sm" onClick={() => setCap(cap + 50)}>{i18n.t('shift.showMore', { n: 50 })}</button></>}
            </p>
          </>
        ) : <Empty>{qq ? ta('noMatch', { h: d.hours, q: q.trim() }) : off.length === d.kinds.length ? ta('allOff') : ta('noEvents', { h: d.hours })}</Empty>}
      </section>
      <section className="panel"><h2>{ta('perHour')} <span className="muted small">({d.chartRange})</span></h2>
        <p className="sec-sub">{ta('perHourSub')}</p>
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