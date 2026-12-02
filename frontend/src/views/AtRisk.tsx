import { useApp } from '../ctx';
import { KpiGrid } from '../components/Kpi';
import { RuleCard } from '../components/Card';
import { JOB, LateChip, Rich } from '../components/common';
import { OrderTable, ProjPanelView } from '../components/OrderTable';
import i18n from '../i18n';

const tr = (k: string, o?: Record<string, unknown>) => i18n.t(`atrisk.${k}`, o ?? {}) as string;

export default function AtRisk() {
  const { frame, set } = useApp();
  const d = frame.data;
  return (
    <>
      <div className="head"><div><h1>{tr('title')}</h1><p className="sub"><b>{JOB.atrisk}</b> <Rich r={d.lead} /></p></div><div className="chips"><LateChip /></div></div>
      <ProjPanelView p={d.proj} />
      <KpiGrid ks={d.kpis} />
      <div className="grid2">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20, minWidth: 0 }}>
          <section className="panel"><h2>{tr('unpacked')}</h2><p className="sec-sub">{tr('unpackedSub')}</p>
            {d.lanes.length ? (
              <div className="tbl-wrap"><table><thead><tr><th>{tr('lane')}</th><th className="r">{i18n.t('priorities.notPacked')}</th><th style={{ minWidth: 150 }}>{i18n.t('priorities.packedSoFar')}</th>{d.hasLate && <th className="r">{i18n.t('priorities.createdLate')}</th>}</tr></thead>
                <tbody>{d.lanes.map((g: any) => (
                  <tr key={g.k} style={g.sel ? { background: 'var(--accent-soft)' } : undefined}>
                    <td><button type="button" className="lnk" aria-pressed={g.sel} onClick={() => set({ arSel: g.k })}>{g.lab}</button></td>
                    <td className="r num"><b>{g.n}</b></td>
                    <td><div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span style={{ flex: 1, height: 10, background: 'var(--due-soft)', borderRadius: 5, display: 'block', overflow: 'hidden' }} role="img" aria-label={i18n.t('priorities.pkAria', { pk: g.pk, all: g.all })}>
                        <span style={{ display: 'block', height: 10, width: `${(100 * g.frac).toFixed(1)}%`, background: 'var(--ok)' }} /></span>
                      <span className="num small">{g.pk}/{g.all}</span></div></td>
                    {d.hasLate && <td className="r num">{g.late ?? ''}</td>}
                  </tr>))}</tbody></table></div>
            ) : <div className="empty">{i18n.t('priorities.allPacked')}</div>}
          </section>
          {d.sel && <section className="panel"><h2>{d.sel.lab} <span className="muted small">{i18n.t('priorities.nNotPacked', { n: d.sel.n })}</span></h2><OrderTable tb={d.sel.table} /></section>}
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20, minWidth: 0 }}>
          <section className="panel"><h2>{tr('suggestion')}</h2><p className="sec-sub">{tr('suggestionSub')}</p>
            <div className="cards">{d.cards.length ? d.cards.map((c: any) => <RuleCard key={c.key} c={c} />) : <div className="empty">{tr('noCard')}</div>}</div></section>
        </div>
      </div>
    </>
  );
}
