// Ask Dymos: the simple chart under an answer (I38): bar, pie or heat map. Layout only: the values, bar lengths, pie
// slices, heat-map shades and over-limit status come from backend/app/assistant.py (_chart), which checks every number
// against the tool results. Colour rule: navy and grey; red only for values over a limit, always with the status word.
import type { AsstChart as C } from '../types';
import { Status } from './common';
import i18n from '../i18n';

export function AsstChart({ c, open }: { c: C; open: () => void }) {
  return (
    <figure className={`asst-chart ac-${c.kind}`}>
      <figcaption className="ac-head">
        <b>{c.title}</b>{c.unit && <span className="muted"> · {c.unit}</span>}
        {c.limitLabel && <span className="muted"> · {c.limitLabel}</span>}
        <button type="button" className="lnk ac-open" onClick={open}>{i18n.t('assistant.open')}</button>
      </figcaption>
      {c.kind === 'bar' && (
        <ul className="sbars" aria-label={`${c.title}: ${c.rows.map(r => `${r.nm} ${r.nText}${r.over ? ` ${i18n.t('assistant.overLimit')}` : ''}`).join(', ')}`}>
          {c.rows.map((r, i) => (
            <li key={i}>
              <button type="button" onClick={open} className={`${r.over && r.st ? `st-${r.st}` : ''}${r.hit ? ' hit' : ''}`}>
                <span className="sb-nm" title={r.nm}>{r.nm}</span>
                <span className="sb-track"><span className="sb-fill" style={{ width: `${(100 * r.frac).toFixed(1)}%` }} />
                  {c.limitFrac != null && <span className="sb-lim" style={{ left: `${(100 * c.limitFrac).toFixed(1)}%` }} />}</span>
                <span className="sb-n num">{r.nText}</span>
                {r.over && r.st ? <Status s={r.st} bare>{i18n.t('common.st.act')}</Status> : <span className="sb-ok" />}
              </button>
            </li>
          ))}
        </ul>
      )}
      {c.kind === 'pie' && (
        <div className="ac-pie">
          <svg viewBox="0 0 120 120" width="120" height="120" role="img" aria-label={`${c.title}: ${c.slices.map(s => `${s.nm} ${s.nText} (${s.pctText})`).join(', ')}`}>
            {c.slices.map((s, i) => <path key={i} d={s.d} className={`ac-sh${s.shade}${s.hit ? ' hit' : ''}`} fillRule="evenodd" />)}
          </svg>
          <ul className="ac-legend">
            {c.slices.map((s, i) => (
              <li key={i} className={s.hit ? 'hit' : ''}><i className={`ac-sh${s.shade}`} /><span className="ac-nm" title={s.nm}>{s.nm}</span>
                <b className="num">{s.nText}</b><span className="muted num">{s.pctText}</span></li>
            ))}
          </ul>
        </div>
      )}
      {c.kind === 'heatmap' && (
        <div className="ac-heat-wrap">
          <table className="ac-heat">
            <thead><tr><th />{c.cols.map((h, i) => <th key={i} scope="col">{h}</th>)}</tr></thead>
            <tbody>
              {c.rows.map((r, i) => (
                <tr key={i} className={r.hit ? 'hit' : ''}>
                  <th scope="row">{r.nm}</th>
                  {r.cells.map((x, j) => (
                    <td key={j} className={`ac-h${x.lvl}${x.over ? ' over' : ''}`} title={`${r.nm} · ${c.cols[j]}: ${x.text}${x.over ? ' (over the limit)' : ''}`}>
                      <span className="sr-only">{x.text}</span>
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="ac-scale muted small"><span>{c.loText}</span><i className="ac-h0" /><i className="ac-h1" /><i className="ac-h2" /><i className="ac-h3" /><i className="ac-h4" /><span>{c.hiText}</span></p>
        </div>
      )}
    </figure>
  );
}
