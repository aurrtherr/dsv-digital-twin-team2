import { useApp } from '../ctx';
import { KpiGrid } from '../components/Kpi';
import { PageCardsView } from '../components/Card';
import { HBarsView, JOB, Rich, Status, Term } from '../components/common';
import { SvgBars } from '../components/charts';
import { LookupForm, ProjPanelView } from '../components/OrderTable';
import i18n from '../i18n';

const ti = (k: string, o?: Record<string, unknown>) => i18n.t(`inbound.${k}`, o ?? {}) as string;

function AsnBtn({ i, asn, hv }: { i: number; asn: string; hv: boolean }) {
  const { openAsn } = useApp();
  return <><button type="button" className="lnk num" onClick={() => openAsn(i)}>{asn}</button>{hv && <> <span className="tag st-info">{i18n.t('dialogs.asn.hv')}</span></>}</>;
}

function Row({ r }: { r: any }) {
  // short badges; the full wording in the tooltip (and for screen readers)
  const full = ti(r.st === 'dq' ? 'stDq' : r.st === 'over' ? 'stOver' : 'stOk');
  const tag = <span className="badge-wrap" title={full} aria-label={full}>{r.st === 'dq' ? <Status s="soon">{ti('dataIssue')}</Status> : r.st === 'over' ? <Status s="act" /> : <Status s="ok" />}</span>;
  const fill = r.st === 'dq' ? 'repeating-linear-gradient(135deg,var(--due) 0 4px,transparent 4px 7px)' : r.st === 'over' ? 'var(--late)' : 'var(--ok)';
  return (
    <tr>
      <td><AsnBtn i={r.i} asn={r.asn} hv={r.hv} /><div className="muted small">{r.ref ? r.ref + ' · ' : ''}{ti('docked', { at: r.docked })}</div></td>
      <td>{r.type}<div className="muted small">{ti('lines', { count: r.lines, n: r.lines })}</div></td>
      <td className="num" style={{ whiteSpace: 'nowrap', minWidth: 150 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span style={{ position: 'relative', flex: 1, height: 10, background: 'var(--surface-2)', borderRadius: 5, display: 'block' }} role="img" aria-label={ti('waitedAria', { w: r.waited, u: r.usual })}>
            <span style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: `${r.wf.toFixed(1)}%`, borderRadius: 5, background: fill }} />
            <span style={{ position: 'absolute', left: `${r.uf.toFixed(1)}%`, top: -3, bottom: -3, width: 2, background: 'var(--ink)' }} title={ti('usualTime')} />
          </span>
          <span><b>{r.waited}</b> / {i18n.t('common.h', { n: r.usual })}</span>
        </div>
      </td>
      <td style={{ whiteSpace: 'nowrap' }}>{tag}</td>
    </tr>
  );
}

export default function Inbound() {
  const { frame, set } = useApp();
  const d = frame.data;
  return (
    <>
      <div className="head"><div><h1>{i18n.t('nav.views.inbound')}</h1><p className="sub"><b>{JOB.inbound}</b> <Rich r={d.lead} /> {ti('leadEnd')}</p></div><div className="chips"><LookupForm /></div></div>
      <ProjPanelView p={d.proj} />
      <div className="grid2">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20, minWidth: 0 }}>
          <section className="panel"><h2>{ti('waiting')} <span className="muted small">({d.rows.length})</span></h2>
            <p className="sec-sub">{ti('waitingSub')}</p>
            {d.rows.length ? (
              <>
                <div className="tbl-wrap"><table><thead><tr><th><Term w="ASN" /></th><th>{i18n.t('outbound.tbl.type')}</th><th>{ti('waitedVs')} <span className="muted small">{ti('lineUsual')}</span></th><th>{i18n.t('outbound.tbl.status')}</th></tr></thead>
                  <tbody>{d.rows.slice(0, 10).map((r: any) => <Row key={r.i} r={r} />)}</tbody></table></div>
                {d.rows.length > 10 && <details className="others" style={{ marginTop: 12 }}><summary>{i18n.t('shift.showMore', { n: d.rows.length - 10 })}</summary>
                  <div className="tbl-wrap"><table><tbody>{d.rows.slice(10).map((r: any) => <Row key={r.i} r={r} />)}</tbody></table></div></details>}
              </>
            ) : <div className="empty">{ti('nothingWaiting')}</div>}
          </section>
          <section className="panel"><h2>{ti('queue')} <span className="muted small">({d.queueRange})</span></h2>
            <p className="sec-sub">{ti('queueSub')}</p>
            <SvgBars spec={d.queue} />
          </section>
          <section className="panel"><h2>{ti('received')} <span className="muted small">{ti('nDeliveries', { count: d.got, n: d.got })}</span></h2>
            {d.zone && <p className="zone-chip"><span>{ti('goingA')} <b>{d.zone.lab}</b> {ti('goingB')}</span>
              <button type="button" className="btn sm" onClick={() => set({ inZone: null })}>{ti('showAll')}</button></p>}
            <HBarsView h={d.byType} />
            <p className="muted small" style={{ margin: '8px 0 0' }}>{ti('byTypeNote')}</p>
            <details className="others" style={{ marginTop: 14 }}><summary>{ti('listN', { n: d.got })}</summary>
              <div className="tbl-wrap" style={{ marginTop: 8 }}><table><thead><tr><th>ASN</th><th>{ti('ref')}</th><th>{i18n.t('outbound.tbl.type')}</th><th>{i18n.t('dialogs.asn.docked')}</th><th>{i18n.t('dialogs.asn.received')}</th><th className="r">{i18n.t('outbound.tbl.lines')}</th></tr></thead>
                <tbody>{d.list.map((a: any) => <tr key={a.i}><td><AsnBtn i={a.i} asn={a.asn} hv={a.hv} /></td><td className="num">{a.ref}</td><td>{a.type}</td><td className="num">{a.docked}</td><td className="num">{a.received}</td><td className="r num">{a.lines}</td></tr>)}</tbody></table></div></details>
          </section>
        </div>
        <div className="stick" style={{ display: 'flex', flexDirection: 'column', gap: 20, minWidth: 0 }}><PageCardsView p={d.cards} /></div>
      </div>
      <KpiGrid ks={d.kpis} />   {/* UX fix 9: below the lead table; numbers and comparisons, no tile charts */}
      <p className="foot-note">{d.foot}</p>
    </>
  );
}
