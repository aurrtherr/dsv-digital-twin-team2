import { useState, useEffect } from 'react';
import { useApp } from '../ctx';
import { KpiCard } from '../components/Kpi';
import { Status, Term } from '../components/common';
import i18n from '../i18n';
import { fmt } from '../format';

const tt = (k: string, o?: Record<string, unknown>) => i18n.t(`trace.${k}`, o ?? {}) as string;

const COLS = ['var(--bar-2)', 'var(--accent)', 'var(--due)', 'var(--ok)'];

export default function Trace() {
  const { frame, trace } = useApp();
  const d = frame.data, cv = d.coverage, r = d.result;
  const [q, setQ] = useState(d.q);
  useEffect(() => setQ(d.q), [d.q]);
  return (
    <>
      <div className="head"><div><h1>{i18n.t('nav.views.trace')}</h1><p className="sub"><b>{tt('job')}</b> <Term w="Milkrun" /> {tt('lead1')} <Term w="LPN" /> {tt('lead2')} <Term w="ASN" />{tt('lead3')}</p></div></div>
      <div className="kpis big">
        <div className="kpi st-info"><div className="khead"><span className="lab">{tt('traceable')}</span><Status s="info" /></div>
          <div className="krow kwide"><span className="val">{cv.nM}</span><div className="kside"><div className="cmp">{tt('cmp', { pct: cv.pctText, n: cv.nC, all: fmt(15.9) })}</div>
            <div className="def">{tt('def')}</div></div></div>
          <div className="pchart">
            <div style={{ display: 'flex', height: 22, borderRadius: 6, overflow: 'hidden', gap: 2 }} role="img" aria-label={tt('segAria', { tot: cv.tot, m: cv.nM, miss: cv.miss, other: cv.other })}>
              {cv.segs.map((s: any, i: number) => <span key={i} title={`${s[2]}: ${fmt(s[0])}`} style={{ flex: s[0], background: s[1], minWidth: 3 }} />)}
            </div>
            <div className="legend" style={{ marginTop: 8 }}>
              <span><i style={{ background: 'var(--ok)' }} />{tt('lTrace')} <b className="num" style={{ color: 'var(--ink)' }}>{cv.nM}</b></span>
              <span><i style={{ background: 'var(--due)' }} />{tt('lMiss')} <b className="num" style={{ color: 'var(--ink)' }}>{cv.miss}</b></span>
              <span><i style={{ background: 'var(--bar-2)' }} />{tt('lOther')} <b className="num" style={{ color: 'var(--ink)' }}>{cv.other}</b></span>
            </div>
            <p className="muted small" style={{ margin: '6px 0 0' }}>{tt('allN', { n: cv.tot })}</p>
          </div>
        </div>
        <KpiCard k={d.kpi} />
      </div>
      <section className="panel">
        <form className="search" onSubmit={e => { e.preventDefault(); trace(q.trim()); }}>
          <input value={q} onChange={e => setQ(e.target.value)} placeholder={tt('ph')} aria-label={tt('searchAria')} />
          <button className="btn pri" type="submit">{tt('go')}</button>
        </form>
        <div className="chips" style={{ marginTop: 10 }}><span className="muted small">{tt('try')}</span>
          {d.examples.map(([l, v]: [string, string]) => <button key={v} type="button" className="btn sm" onClick={() => trace(v)}>{l} {v}</button>)}</div>
        {d.noHit && <div className="empty" style={{ marginTop: 12 }}>{tt('noHit')}</div>}
        {r && (
          <>
            <p className="muted small" style={{ margin: '12px 0 0' }}>{r.summary}</p>
            {r.time && (
              <div style={{ margin: '14px 0 6px' }}>
                <div className="muted small" style={{ marginBottom: 6 }}>{tt('timeWent', { total: r.time.total })}</div>
                <div style={{ display: 'flex', height: 16, borderRadius: 6, overflow: 'hidden', gap: 2 }} role="img" aria-label={r.time.parts.map((x: any) => `${x.lab} ${x.dur}`).join(', ')}>
                  {r.time.parts.map((x: any, k: number) => <span key={k} title={`${x.lab}: ${x.dur}`} style={{ flex: x.w, background: COLS[k], minWidth: 3 }} />)}
                </div>
                <div className="legend" style={{ marginTop: 8 }}>{r.time.parts.map((x: any, k: number) => <span key={k}><i style={{ background: COLS[k] }} />{x.lab} <b className="num" style={{ color: 'var(--ink)' }}>{x.dur}</b></span>)}</div>
              </div>
            )}
            <div className="steps">{r.steps.map((s: any, k: number) => (
              <div key={k} className={`step ${s.st}`}><div className="dot" /><div className="sl">{s.lab}</div><div className="sv">{s.val}</div><div className="sd">{s.sub}</div></div>
            ))}</div>
            <div className="tbl-wrap" style={{ marginTop: 18 }}><table>
              <thead><tr><th>{tt('carton')}</th><th>ASN</th><th>{i18n.t('outbound.tbl.order')}</th><th>{i18n.t('dialogs.asn.received')}</th><th>Cyclone</th><th>{i18n.t('dialogs.od.handed')}</th></tr></thead>
              <tbody>{r.rows.map((c: any) => <tr key={c.carton}><td className="num">{c.carton}</td><td className="num">{c.asn}</td><td className="num">{c.order}</td><td className="num">{c.received}</td><td className="num">{c.cyclone}</td><td className="num">{c.handed ?? <span className="muted">{i18n.t('outbound.tbl.notYet')}</span>}</td></tr>)}</tbody>
            </table></div>
            {r.more && <p className="muted small">{r.more}</p>}
          </>
        )}
      </section>
    </>
  );
}
