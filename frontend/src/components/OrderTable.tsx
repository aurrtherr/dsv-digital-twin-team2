import type { OrderTable as T, ProjPanel } from '../types';
import { useApp } from '../ctx';
import { HBarsView, Rich, StatusIcon } from './common';
import { useHoverTip } from './charts';
import i18n from '../i18n';
import { fmt } from '../format';

const t = (k: string, o?: Record<string, unknown>) => i18n.t(`outbound.tbl.${k}`, o ?? {}) as string;

// UX fix 16b: the state's code (stK) from the backend, since the state text is translated
const stateTag = (k?: string) => (k === 'past' ? 'act' : k === 'due' ? 'soon' : 'info');

// UX fix 14c: "82% · 41 similar", with the reason in words in the shared hover box
function Likely({ l }: { l: { pct: number; text: string; why: string } }) {
  const tp = useHoverTip({ head: t('likelyHead'), rows: [{ name: t('lateShare'), val: l.text }], note: l.why });
  return <span className={`likely${l.pct >= 50 ? ' hi' : ''}`} tabIndex={0} aria-label={`${l.text}. ${l.why}`} {...tp.props}>{l.text}{tp.box}</span>;
}

export function OrderTable({ tb }: { tb: T }) {
  const { openOrder } = useApp();
  return (
    <>
      <div className="tbl-wrap"><table>
        <thead><tr><th>{t('order')}</th>{!tb.hideC && <th>{t('country')}</th>}{!tb.hideF && <th>{t('fwd')}</th>}<th>{t('planned')}</th><th>{t('status')}</th><th>{t('packed')}</th><th className="r">{t('lines')}</th><th className="r">{t('cartons')}</th>{tb.likelyCol && <th className="r">{t('likely')}</th>}</tr></thead>
        <tbody>
          {tb.rows.map(o => (
            <tr key={o.i}>
              <td><button type="button" className="lnk num" onClick={() => openOrder(o.i)}>{o.key}</button></td>
              {!tb.hideC && <td>{o.country}</td>}{!tb.hideF && <td>{o.fwd}</td>}
              <td>{o.planned}</td><td><span className={`tag st-${stateTag(o.stK)}`}>{o.state}</span></td>
              <td>{o.packed ? <span className="ico-lab"><StatusIcon s="ok" /> {o.packed}</span> : <span className="muted">{t('notYet')}</span>}</td>
              <td className="r num">{o.lines}</td><td className="r num">{o.cartons}</td>
              {tb.likelyCol && <td className="r num">{o.likely ? <Likely l={o.likely} /> : <span className="muted">–</span>}</td>}
            </tr>
          ))}
        </tbody>
      </table></div>
      {tb.more && <p className="muted small" style={{ margin: '8px 0 0' }}>{tb.more}</p>}
      {tb.likelyNote && <p className="muted small" style={{ margin: '6px 0 0' }}>{tb.likelyNote} {t('dashNote')}</p>}
    </>
  );
}

export function LookupForm() {
  const { lookup } = useApp();
  return (
    <form className="search" style={{ maxWidth: 420 }} onSubmit={e => { e.preventDefault(); const q = (new FormData(e.currentTarget).get('q') as string || '').trim(); if (q) lookup(q); }}>
      <input name="q" placeholder={t('lookPh')} aria-label={t('lookAria')} /><button className="btn" type="submit">{t('open')}</button>
    </form>
  );
}

export function ProjPanelView({ p }: { p: ProjPanel | null }) {
  if (!p) return null;
  return (
    <section className="panel" style={{ marginBottom: 20, border: '1.5px dashed var(--due)' }}>
      <h2>{t('projTo', { at: p.at })} <span className="tag st-info" style={{ marginLeft: 6 }}>{i18n.t('nav.projection')}</span></h2>
      {p.kind === 'inbound' ? (
        p.rows && p.rows.length ? (
          <div className="tbl-wrap"><table><thead><tr><th>ASN</th><th>{t('type')}</th><th>{i18n.t('dialogs.asn.docked')}</th><th>{t('passes')}</th></tr></thead>
            <tbody>{p.rows.map((r, i) => <tr key={i}><td className="num">{r.asn}</td><td>{r.type}</td><td className="num">{r.docked}</td><td className="num"><b>{r.passes}</b></td></tr>)}</tbody></table></div>
        ) : <div className="empty">{t('noPass', { at: p.at })}</div>
      ) : (
        <>
          <div className="chips" style={{ marginBottom: 10 }}>{(p.chips || []).map((c, i) => <span className="chip" key={i}><Rich r={c} /></span>)}</div>
          {p.method && <p className="muted small" style={{ margin: '0 0 10px' }}>{t('how', { m: p.method })}</p>}
          {p.lanes && p.lanes.length > 0 && (
            <>
              <p className="sec-sub">{t('lanes')}</p>
              <HBarsView h={{ kind: 'hbars', cls: '', rows: p.lanes.map(([nm, n]) => ({ nm, n, nText: fmt(n), frac: n / Math.max(1, ...p.lanes!.map(l => l[1])) })) }} />
            </>
          )}
        </>
      )}
    </section>
  );
}
