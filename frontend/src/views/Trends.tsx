import { useState } from 'react';
import { useApp } from '../ctx';
import { Select } from '../components/Select';
import { Empty, JOB } from '../components/common';
import { SvgBars } from '../components/charts';
import { OrderTable } from '../components/OrderTable';
import i18n from '../i18n';
import { dayN, fmt } from '../format';

const tt = (k: string, o?: Record<string, unknown>) => i18n.t(`trends.${k}`, o ?? {}) as string;

// Trends · the weekly review (UX fix 13). Four questions, each with a one-line answer from the backend, insight cards for
// the manager rules that fire in the filtered period, and the orders or deliveries behind any bar. Layout only: every
// number, answer and card comes from backend/app/screens/trends.py. Filters live in the UI state (whtwin.ui.v1).

type Mini = { bars: { lab: string; frac: number; text: string; over: boolean }[]; refFrac: number | null; unit: string };

function MiniBars({ c, label }: { c: Mini; label: string }) {
  return (
    <div className="tr-mini" role="img" aria-label={`${label}: ${c.bars.map(b => `${b.lab} ${b.text}`).join(', ')}`}>
      {c.refFrac != null && <span className="tr-mini-ref" style={{ bottom: `${(100 * c.refFrac).toFixed(1)}%` }} />}
      {c.bars.map((b, i) => (
        <span key={i} className="tr-mini-col">
          <span className={`tr-mini-bar${b.over ? ' over' : ''}`} style={{ height: `${(100 * b.frac).toFixed(1)}%` }} />
          <span className="tr-mini-v num" style={{ bottom: `calc(${(100 * b.frac).toFixed(1)}% + 2px)` }}>{b.text}</span>
          <span className="tr-mini-l">{b.lab}</span>
        </span>
      ))}
    </div>
  );
}

function Tabs({ value, opts, onPick, label }: { value: string; opts: [string, string][]; onPick: (v: string) => void; label: string }) {
  return (
    <div className="tr-tabs" role="tablist" aria-label={label}>
      {opts.map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={value === k} className={value === k ? 'on' : ''} onClick={() => onPick(k)}>{l}</button>)}
    </div>
  );
}

export default function Trends() {
  const { frame, set, ui, go, newTaskWith } = useApp();
  const d = frame.data, F = d.filters;
  const [a, b, c, q] = d.sections;
  const parts = (ui.trF || '16-23|all|||A').split('|');
  const [from, to] = (parts[0] || '16-23').split('-');
  // Day chips: the first click picks one day; a second click (or shift-click) makes the range between the two
  const [anchor, setAnchor] = useState<number | null>(null);
  const pickDay = (k: number, shift: boolean, later: boolean) => {
    if (later) return;
    const a = shift ? (anchor ?? +from) : anchor;
    if (a != null && a !== k) { setF(0, `${Math.min(a, k)}-${Math.max(a, k)}`); setAnchor(null); }
    else { setF(0, `${k}-${k}`); setAnchor(k); }
  };
  const setF = (i: number, v: string) => { const p = [...parts]; while (p.length < 5) p.push(''); p[i] = v; set({ trF: p.join('|'), trSel: null }); };
  const pick = (r: { pick?: string }) => r.pick && set({ trSel: r.pick });
  const act = (x: any) => {
    const A = x.action;
    if (A.kind === 'whatif') return go('whatif');
    if (A.kind === 'limit' && d.isMgr) {
      go('settings');
      window.setTimeout(() => { const el = document.getElementById(`cfg_${x.limitKey}`) as HTMLInputElement | null; el?.focus(); el?.select?.(); }, 900);
      return;
    }
    newTaskWith({ title: A.title, assign: A.assign, note: `${x.rule}: ${x.finding}` });
  };
  const actLab = (x: any) => (x.action.kind === 'limit' && !d.isMgr ? i18n.t('dialogs.nt.ok') : x.action.lab);
  const tabA = ui.trTabA || 'day', tabB = ui.trTabB || 'waits';
  const LateRows = ({ rows, unit }: { rows: any[]; unit: string }) => rows.length ? (
    <ul className="tr-rank" aria-label={tt(`lateBy.${unit}`)}>
      {rows.map(r => (
        <li key={r.k}><button type="button" onClick={() => set({ trSel: r.k })}>
          <span className="tr-rank-nm">{r.nm}{r.flag && <span className="tag st-act" style={{ marginLeft: 6 }}>MGR-02</span>}</span>
          <span className="tr-rank-bar"><span style={{ width: `${(100 * r.frac).toFixed(1)}%` }} /></span>
          <span className="num tr-rank-n"><b>{r.share}</b> · {tt('lateOf', { late: r.late, n: r.n })}</span>
        </button></li>
      ))}
    </ul>
  ) : <Empty>{tt(`noEnough.${unit}`)}</Empty>;

  return (
    <>
      <div className="head"><div><h1>{tt('title')}</h1><p className="sub"><b>{JOB.trends}</b></p></div></div>

      <form className="tr-filters" aria-label={tt('filtersAria')} onSubmit={e => e.preventDefault()}>
        {/* 8 days: one row of chips instead of two date dropdowns. Click a day, then click (or shift-click) a second for a range. */}
        <div className="fld">
          <span className="fld-lab" id="tr-days-l">{tt('days')}</span>
          <div className="tr-days" role="group" aria-labelledby="tr-days-l">
            {F.days.map(([k]: [number, string, string]) => {
              const later = k > F.today, on = !later && k >= +from && k <= +to;
              return <button key={k} type="button" className="tr-day" aria-pressed={on} aria-disabled={later || undefined}
                title={later ? tt('notReached') : undefined} onClick={e => pickDay(k, e.shiftKey, later)}>{dayN(k)}</button>;
            })}
          </div>
        </div>
        <div className="fld">
          <span className="fld-lab" id="tr-wk-l">{tt('include')}</span>
          <div className="tr-seg" role="group" aria-labelledby="tr-wk-l">
            <button type="button" aria-pressed={!ui.trWk} onClick={() => set({ trWk: false, trSel: null })}>{tt('weekdays')}</button>
            <button type="button" aria-pressed={ui.trWk} onClick={() => set({ trWk: true, trSel: null })}>{tt('wholeWeek')}</button>
          </div>
        </div>
        <Select label={tt('flow')} wrap="tr-f-flow" value={F.flow} onChange={e => setF(1, e.target.value)}>{F.flows.map(([k, l]: string[]) => <option key={k} value={k}>{l}</option>)}</Select>
        <Select label={i18n.t('outbound.tbl.fwd')} wrap="tr-f-fwd" value={F.fwd ?? ''} onChange={e => setF(2, e.target.value)}><option value="">{tt('all')}</option>
          {F.fwds.map(([k, l]: [number, string]) => <option key={k} value={k}>{l}</option>)}</Select>
        <Select label={i18n.t('outbound.tbl.country')} wrap="tr-f-ctry" value={F.ctry ?? ''} onChange={e => setF(3, e.target.value)}><option value="">{tt('all')}</option>
          {F.ctrys.map(([k, l]: [number, string]) => <option key={k} value={k}>{l}</option>)}</Select>
        <Select label={tt('lateMeans')} wrap="tr-f-late" value={F.late} onChange={e => setF(4, e.target.value)}>{F.lates.map(([k, l]: string[]) => <option key={k} value={k}>{l}</option>)}</Select>
        <button type="button" className="btn tr-reset" onClick={() => { setAnchor(null); set({ trF: '16-23|all|||A', trWk: true, trSel: null }); }}>{i18n.t('settings.reset')}</button>
        <p className="tr-shown">{F.shown}. <span className="muted">{F.note}</span></p>
      </form>

      <div className="tr-grid">
        <section className="panel tr-sec" aria-labelledby="tr-a">
          <h2 id="tr-a">{a.q}</h2><p className="tr-ans">{a.answer}</p>
          <Tabs label={tt('tabsA')} value={tabA} onPick={v => set({ trTabA: v })} opts={[['day', tt('byDay')], ['fwd', tt('byFwd')], ['ctry', tt('byCtry')], ['mx', tt('overdueNow')]]} />
          {tabA === 'day' && <SvgBars spec={a.chart} onPick={pick} pickLabel={tt('pickLate')} />}
          {tabA === 'fwd' && <><LateRows rows={a.fwd} unit="forwarder" /><p className="muted small tr-foot">{a.fwdNote}</p></>}
          {tabA === 'ctry' && <><LateRows rows={a.ctry} unit="country" /><p className="muted small tr-foot">{tt('ctryNote')}</p></>}
          {tabA === 'mx' && (a.matrix ? (
            <div className="tbl-wrap"><table className="tr-mx"><thead><tr><th>{i18n.t('outbound.tbl.fwd')}</th>{a.matrix.cols.map((x: string) => <th key={x} className="r">{x}</th>)}
              {a.matrix.otherCol && <th className="r">{a.matrix.otherCol}</th>}<th className="r">{i18n.t('outbound.total')}</th></tr></thead>
              <tbody>{a.matrix.rows.map((r: any) => (
                <tr key={r.lab}><td>{r.lab}</td>{r.cells.map((x: any, i: number) => (
                  <td key={i} className="r num" style={{ background: x.shade ? `color-mix(in srgb, var(--late) ${x.shade}%, transparent)` : undefined }}>
                    {x.k ? <button type="button" className="lnk num" title={x.tip} onClick={() => { set({ obBy: 'lane', obSel: x.k }); go('outbound'); }}>{x.text}</button> : <span className="muted">{x.text ?? '–'}</span>}</td>))}
                  {a.matrix.otherCol && <td className="r num">{r.other ?? '–'}</td>}<td className="r num"><b>{r.total}</b></td></tr>
              ))}</tbody></table>
              <p className="muted small tr-foot">{tt('mxNote', { at: a.matrixAt })}</p></div>
          ) : <Empty>{tt('noneOverdue')}</Empty>)}
        </section>

        <section className="panel tr-sec" aria-labelledby="tr-b">
          <h2 id="tr-b">{b.q}</h2><p className="tr-ans">{b.answer}</p>
          <Tabs label={tt('tabsB')} value={tabB} onPick={v => set({ trTabB: v })} opts={[['waits', tt('waits')], ['rc', tt('receipts')], ['zn', tt('zones')]]} />
          {tabB === 'waits' && <SvgBars spec={b.waits} onPick={pick} pickLabel={tt('pickWaits')} />}
          {tabB === 'rc' && <SvgBars spec={b.receipts} onPick={pick} pickLabel={tt('pickRc')} />}
          {tabB === 'zn' && <><SvgBars spec={b.zones} onPick={pick} pickLabel={tt('pickZn')} /><p className="muted small tr-foot">{b.mix}</p></>}
        </section>

        <section className="panel tr-sec" aria-labelledby="tr-c">
          <h2 id="tr-c">{c.q}</h2><p className="tr-ans">{c.answer}</p>
          <SvgBars spec={c.chart} onPick={pick} pickLabel={tt('pickHand')} />
          <p className="muted small tr-foot">{c.basis} {c.busy && <button type="button" className="lnk" onClick={() => go('whatif')}>{tt('openWhatif', { day: c.busy })}</button>}</p>
        </section>

        <section className="panel tr-sec" aria-labelledby="tr-d">
          <h2 id="tr-d">{q.q}</h2><p className="tr-ans">{q.answer}</p>
          <SvgBars spec={q.chart} onPick={pick} pickLabel={tt('pickRecords')} />
          {q.table.length > 0 && <p className="muted small tr-foot">{q.table.slice(0, 4).map((r: any) => `${r.check} ${r.n}`).join(' · ')} · <button type="button" className="lnk" onClick={() => go('checks')}>{tt('openChecks')}</button></p>}
        </section>
      </div>

      {d.drill && (
        <section className="panel tr-drill" aria-live="polite" ref={el => el?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })}>
          <div className="dp-head"><h2>{d.drill.title} <span className="muted num">({fmt(d.drill.n)})</span></h2>
            <button type="button" className="btn sm" onClick={() => set({ trSel: null })}>{i18n.t('common.close')}</button></div>
          {d.drill.n === 0 ? <Empty>{tt('nothingBehind')}</Empty> : d.drill.kind === 'orders' ? <OrderTable tb={d.drill.table} /> : (
            <DrillAsns rows={d.drill.rows} />)}
          {d.drill.more && <p className="muted small tr-foot">{d.drill.more}</p>}
        </section>
      )}

      <section className="tr-cards" aria-label={tt('found')}>
        <h2>{tt('found')}</h2>
        {!d.canAct && <p className="muted small" style={{ margin: '0 0 10px' }}>{tt('readOnly')}</p>}
        {d.cards.length === 0 ? <Empty>{tt('noMgr')}</Empty> : (
          <div className="tr-card-grid">{d.cards.map((x: any) => (
            <article key={x.rule} className="panel tr-card">
              <div className="tr-card-top"><span className="rid">{x.rule}</span><span className="muted small">{tt('limit', { v: x.limit })}</span></div>
              <p className="tr-card-f">{x.finding}</p>
              <MiniBars c={x.chart} label={tt('evidence', { rule: x.rule })} />
              {d.canAct && <button type="button" className="btn sm pri" onClick={() => act(x)}>{actLab(x)}</button>}
            </article>
          ))}</div>
        )}
      </section>

      <ProjQuality q={d.projQuality} nd={d.nextDay} />

      <details className="others" style={{ marginTop: 20 }}>
        <summary>{tt('more')}</summary>
        <StageAndAccuracy d={d} />
      </details>
    </>
  );
}

function DrillAsns({ rows }: { rows: any[] }) {
  const { openAsn } = useApp();
  return (
    <div className="tbl-wrap"><table><thead><tr><th>ASN</th><th>{i18n.t('outbound.tbl.type')}</th><th>{i18n.t('dialogs.asn.docked')}</th><th>{i18n.t('dialogs.asn.received')}</th><th className="r">{tt('wait')}</th><th className="r">{i18n.t('outbound.tbl.lines')}</th><th className="r">{tt('toSeq')}</th></tr></thead>
      <tbody>{rows.map(r => (
        <tr key={r.i}><td><button type="button" className="lnk num" onClick={() => openAsn(r.i)}>{r.asn}</button></td><td>{r.type}</td><td>{r.docked}</td><td>{r.received}</td>
          <td className="r num">{r.wait}</td><td className="r num">{r.lines}</td><td className="r num">{r.seq}</td></tr>
      ))}</tbody></table></div>
  );
}

// UX fix 14d / 14i: every projection the screens make, scored against what happened, both ways, against two benchmarks
function ProjQuality({ q, nd }: { q: any; nd?: any }) {
  const cell = (c: any) => !c.n ? <td colSpan={5} className="muted">{tt('pq.noEarlier')}</td> : <>
    <td className="r num">{c.proj}</td><td className="r num">{c.usual}</td><td className="r num">{c.now}</td>
    <td>{c.method}</td><td className="r num">{c.coverage}{c.low && <span className="muted"> · {tt('pq.low')}</span>}</td></>;
  return (
    <section className="panel" style={{ marginTop: 20 }} aria-labelledby="pq-h">
      <h2 id="pq-h">{tt('pq.h')}</h2>
      <p className="tr-ans">{q.answer}</p>
      <div className="tbl-wrap"><table className="pq">
        <thead>
          <tr><th rowSpan={2}>{i18n.t('nav.projection')}</th><th rowSpan={2}>{tt('pq.madeAt')}</th><th colSpan={5} className="pq-grp">{tt('pq.loo')}</th>
            <th colSpan={5} className="pq-grp">{tt('pq.roll')}</th></tr>
          <tr><th className="r">{tt('pq.ours')}</th><th className="r">{i18n.t('common.proj.usual')}</th><th className="r">{tt('pq.asNow')}</th><th>{tt('pq.screensUse')}</th><th className="r">{tt('pq.inRange')}</th>
            <th className="r">{tt('pq.ours')}</th><th className="r">{i18n.t('common.proj.usual')}</th><th className="r">{tt('pq.asNow')}</th><th>{tt('pq.wouldUse')}</th><th className="r">{tt('pq.inRange')}</th></tr>
        </thead>
        <tbody>{q.rows.map((r: any, i: number) => (
          <tr key={i}><td>{r.where}</td><td className="num">{r.from} → {r.to}</td>{cell(r.loo)}{cell(r.roll)}</tr>
        ))}</tbody>
      </table></div>
      <p className="muted small" style={{ margin: '10px 0 0' }}>{tt('pq.foot')} {q.note}</p>
      {nd && <>   {/* UX fix 20: the next-day projection behind MGR-05 */}
        <h3 className="tier-h" style={{ marginTop: 18 }}>{nd.h}</h3>
        <p className="tr-ans">{nd.answer}</p>
        <div className="tbl-wrap"><table className="pq">
          <thead><tr><th>{tt('nd.days')}</th><th className="r">{tt('nd.proj')}</th><th className="r">{tt('nd.actual')}</th><th className="r">{tt('nd.err')}</th>
            <th className="r">{tt('nd.same')}</th><th className="r">{tt('nd.usual')}</th><th className="r">{tt('nd.range')}</th><th>{tt('nd.inside')}</th></tr></thead>
          <tbody>{nd.rows.map((r: any, i: number) => (
            <tr key={i}><td className="num">{r.pair}</td><td className="r num">{r.proj}</td><td className="r num">{r.actual}</td><td className="r num">{r.err}</td>
              <td className="r num">{r.same}</td><td className="r num">{r.usual}</td><td className="r num">{r.range}</td><td>{r.inside ? tt('nd.yes') : tt('nd.no')}</td></tr>
          ))}
            <tr><td><b>{tt('nd.avg')}</b></td><td /><td /><td className="r num"><b>{nd.avg.err}</b></td><td className="r num"><b>{nd.avg.same}</b></td>
              <td className="r num"><b>{nd.avg.usual}</b></td><td /><td className="num"><b>{nd.avg.cov}</b></td></tr></tbody>
        </table></div>
        <p className="muted small" style={{ margin: '10px 0 0' }}>{nd.note}</p>
      </>}
    </section>
  );
}

// Kept from the earlier Trends page (I4 stage timing), unchanged apart from sitting under "More"
function StageAndAccuracy({ d }: { d: any }) {
  return (
    <div style={{ display: 'grid', gap: 20, marginTop: 12 }}>
      <section className="panel"><h2>{tt('st.h')}</h2>
        <p className="sec-sub">{tt('st.sub', { n: d.stages.n, at: d.stages.at })}</p>
        {d.stages.chart.rows.length ? (
          <>
            <div className="legend" style={{ marginBottom: 6 }}><span><i style={{ background: 'var(--bar-2)' }} />{tt('st.median')}</span><span><i style={{ background: 'var(--bar)' }} />{tt('st.p90')}</span></div>
            <SvgBars spec={d.stages.chart} />
            <div className="tbl-wrap"><table><thead><tr><th>{tt('st.stage')}</th><th className="r">{tt('st.done')}</th><th className="r">{tt('st.median')}</th><th className="r">P90</th><th className="r">{tt('st.doneOver')}</th><th className="r">{tt('st.open')}</th><th className="r">{tt('st.openOver')}</th><th className="r">{tt('st.excl')}</th></tr></thead>
              <tbody>{d.stages.rows.map((r: any) => (
                <tr key={r.lab}><td>{r.lab}</td><td className="r num">{r.done}</td><td className="r num"><b>{r.median}</b></td><td className="r num"><b>{r.p90}</b></td><td className="r num">{r.doneOver}</td><td className="r num">{r.open}</td><td className="r num">{r.openOver}</td><td className="r num">{r.excluded}</td></tr>
              ))}</tbody></table></div>
          </>
        ) : <Empty>{tt('st.none')}</Empty>}
        <p className="muted small" style={{ margin: '10px 0 0' }}>{tt('st.foot')}</p>
      </section>
    </div>
  );
}
