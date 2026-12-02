import { Fragment } from 'react';
import { useApp } from '../ctx';
import { JOB, Rich } from '../components/common';
import i18n from '../i18n';

const tr = (k: string, o?: Record<string, unknown>) => i18n.t(`rules.${k}`, o ?? {}) as string;

export default function Rules() {
  const { frame, go } = useApp();
  const d = frame.data;
  return (
    <>
      <div className="head"><div><h1>{i18n.t('nav.views.rules')}</h1><p className="sub"><b>{JOB.rules}</b> <Rich r={d.lead} /></p></div>
        <div className="chips"><button type="button" className="btn" onClick={() => go('settings')}>{tr('openSettings')}</button></div></div>
      <section className="panel"><h2>{tr('all')}</h2>
        <div className="tbl-wrap"><table><thead><tr><th>{i18n.t('checks.rule')}</th><th>{tr('when')}</th><th>{tr('limit')}</th><th>{tr('proto')}</th><th className="r">{tr('cardsNow')}</th></tr></thead>
          <tbody>{d.groups.map((g: any) => (
            <Fragment key={g.lab}>
              <tr><td colSpan={5} style={{ background: 'var(--surface-2)', fontWeight: 600, fontSize: 'var(--fs-sm)', letterSpacing: '.02em' }}>{g.lab}</td></tr>
              {g.rules.map((r: any) => (
                <tr key={r.id}><td><span className="rid">{r.id}</span></td><td>{r.name}</td><td className="num muted">{r.lim}</td>
                  <td>{r.live ? <span className="tag st-ok">{tr('live')}</span> : <span className="muted small">{r.note}</span>}</td>
                  <td className="r num">{r.now ? <b>{r.now}</b> : <span className="muted">–</span>}</td></tr>
              ))}
            </Fragment>
          ))}</tbody></table></div>
      </section>
      <section className="panel" style={{ marginTop: 20 }}><h2>{tr('kpiH')}</h2><p className="sec-sub">{tr('kpiSub')}</p>
        <div className="tbl-wrap"><table><thead><tr><th>KPI</th><th>{tr('def')}</th><th>{tr('watched')}</th><th>{tr('target')}</th></tr></thead>
          <tbody>{d.kpiReg.map((k: string[]) => <tr key={k[0]}><td><b>{k[0]}</b></td><td>{k[1]}</td><td className="muted">{k[2]}</td><td>{k[3]}</td></tr>)}</tbody></table></div>
      </section>
    </>
  );
}
