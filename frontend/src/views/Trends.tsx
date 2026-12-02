import { useState } from 'react';
import { useApp } from '../ctx';
import { Select } from '../components/Select';
import { Empty, JOB } from '../components/common';
import { SvgBars } from '../components/charts';
import { OrderTable } from '../components/OrderTable';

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
  const actLab = (x: any) => (x.action.kind === 'limit' && !d.isMgr ? 'Create task' : x.action.lab);
  const tabA = ui.trTabA || 'day', tabB = ui.trTabB || 'waits';
  const LateRows = ({ rows, unit }: { rows: any[]; unit: string }) => rows.length ? (
    <ul className="tr-rank" aria-label={`Late orders by ${unit}`}>
      {rows.map(r => (
        <li key={r.k}><button type="button" onClick={() => set({ trSel: r.k })}>
          <span className="tr-rank-nm">{r.nm}{r.flag && <span className="tag st-act" style={{ marginLeft: 6 }}>MGR-02</span>}</span>
          <span className="tr-rank-bar"><span style={{ width: `${(100 * r.frac).toFixed(1)}%` }} /></span>
          <span className="num tr-rank-n"><b>{r.share}</b> · {r.late} of {r.n}</span>
        </button></li>
      ))}
    </ul>
  ) : <Empty>No {unit} with enough orders in this range.</Empty>;

  return (
    <>
      <div className="head"><div><h1>Trends: weekly review</h1><p className="sub"><b>{JOB.trends}</b></p></div></div>

      <form className="tr-filters" aria-label="Filters for every section and card" onSubmit={e => e.preventDefault()}>
        {/* 8 days: one row of chips instead of two date dropdowns. Click a day, then click (or shift-click) a second for a range. */}
        <div className="fld">
          <span className="fld-lab" id="tr-days-l">Days</span>
          <div className="tr-days" role="group" aria-labelledby="tr-days-l">
            {F.days.map(([k, , short]: [number, string, string]) => {
              const later = k > F.today, on = !later && k >= +from && k <= +to;
              return <button key={k} type="button" className="tr-day" aria-pressed={on} aria-disabled={later || undefined}
                title={later ? 'Not reached yet in the replay' : undefined} onClick={e => pickDay(k, e.shiftKey, later)}>{short}</button>;
            })}
          </div>
        </div>
        <div className="fld">
          <span className="fld-lab" id="tr-wk-l">Include</span>
          <div className="tr-seg" role="group" aria-labelledby="tr-wk-l">
            <button type="button" aria-pressed={!ui.trWk} onClick={() => set({ trWk: false, trSel: null })}>Weekdays only</button>
            <button type="button" aria-pressed={ui.trWk} onClick={() => set({ trWk: true, trSel: null })}>Whole week</button>
          </div>
        </div>
        <Select label="Flow" wrap="tr-f-flow" value={F.flow} onChange={e => setF(1, e.target.value)}>{F.flows.map(([k, l]: string[]) => <option key={k} value={k}>{l}</option>)}</Select>
        <Select label="Forwarder" wrap="tr-f-fwd" value={F.fwd ?? ''} onChange={e => setF(2, e.target.value)}><option value="">All</option>
          {F.fwds.map(([k, l]: [number, string]) => <option key={k} value={k}>{l}</option>)}</Select>
        <Select label="Country" wrap="tr-f-ctry" value={F.ctry ?? ''} onChange={e => setF(3, e.target.value)}><option value="">All</option>
          {F.ctrys.map(([k, l]: [number, string]) => <option key={k} value={k}>{l}</option>)}</Select>
        <Select label="Late means" wrap="tr-f-late" value={F.late} onChange={e => setF(4, e.target.value)}>{F.lates.map(([k, l]: string[]) => <option key={k} value={k}>{l}</option>)}</Select>
        <button type="button" className="btn tr-reset" onClick={() => { setAnchor(null); set({ trF: '16-23|all|||A', trWk: true, trSel: null }); }}>Reset</button>
        <p className="tr-shown">{F.shown}. <span className="muted">{F.note}</span></p>
      </form>

      <div className="tr-grid">
        <section className="panel tr-sec" aria-labelledby="tr-a">
          <h2 id="tr-a">{a.q}</h2><p className="tr-ans">{a.answer}</p>
          <Tabs label="On time views" value={tabA} onPick={v => set({ trTabA: v })} opts={[['day', 'By planned day'], ['fwd', 'By forwarder'], ['ctry', 'By country'], ['mx', 'Overdue now']]} />
          {tabA === 'day' && <SvgBars spec={a.chart} onPick={pick} pickLabel="Show the late orders" />}
          {tabA === 'fwd' && <><LateRows rows={a.fwd} unit="forwarder" /><p className="muted small tr-foot">{a.fwdNote}</p></>}
          {tabA === 'ctry' && <><LateRows rows={a.ctry} unit="country" /><p className="muted small tr-foot">Countries with enough orders in the range. A ranking, not a cause.</p></>}
          {tabA === 'mx' && (a.matrix ? (
            <div className="tbl-wrap"><table className="tr-mx"><thead><tr><th>Forwarder</th>{a.matrix.cols.map((x: string) => <th key={x} className="r">{x}</th>)}
              {a.matrix.otherCol && <th className="r">{a.matrix.otherCol}</th>}<th className="r">Total</th></tr></thead>
              <tbody>{a.matrix.rows.map((r: any) => (
                <tr key={r.lab}><td>{r.lab}</td>{r.cells.map((x: any, i: number) => (
                  <td key={i} className="r num" style={{ background: x.shade ? `color-mix(in srgb, var(--late) ${x.shade}%, transparent)` : undefined }}>
                    {x.k ? <button type="button" className="lnk num" title={x.tip} onClick={() => { set({ obBy: 'lane', obSel: x.k }); go('outbound'); }}>{x.text}</button> : <span className="muted">{x.text ?? '–'}</span>}</td>))}
                  {a.matrix.otherCol && <td className="r num">{r.other ?? '–'}</td>}<td className="r num"><b>{r.total}</b></td></tr>
              ))}</tbody></table>
              <p className="muted small tr-foot">Orders overdue at {a.matrixAt}, planned in the range. Pick a cell to open that lane on Outbound. A count, not a late rate.</p></div>
          ) : <Empty>Nothing is overdue at this time.</Empty>)}
        </section>

        <section className="panel tr-sec" aria-labelledby="tr-b">
          <h2 id="tr-b">{b.q}</h2><p className="tr-ans">{b.answer}</p>
          <Tabs label="Inbound views" value={tabB} onPick={v => set({ trTabB: v })} opts={[['waits', 'Dock waits by type'], ['rc', 'Receipts per day'], ['zn', 'Putaway zones']]} />
          {tabB === 'waits' && <SvgBars spec={b.waits} onPick={pick} pickLabel="Show the deliveries that waited longer than usual" />}
          {tabB === 'rc' && <SvgBars spec={b.receipts} onPick={pick} pickLabel="Show the deliveries received" />}
          {tabB === 'zn' && <><SvgBars spec={b.zones} onPick={pick} pickLabel="Show the deliveries with SEQ / HBS lines" /><p className="muted small tr-foot">{b.mix}</p></>}
        </section>

        <section className="panel tr-sec" aria-labelledby="tr-c">
          <h2 id="tr-c">{c.q}</h2><p className="tr-ans">{c.answer}</p>
          <SvgBars spec={c.chart} onPick={pick} pickLabel="Show the orders handed over that day" />
          <p className="muted small tr-foot">{c.basis} {c.busy && <button type="button" className="lnk" onClick={() => go('whatif')}>Open What-if for {c.busy} →</button>}</p>
        </section>

        <section className="panel tr-sec" aria-labelledby="tr-d">
          <h2 id="tr-d">{q.q}</h2><p className="tr-ans">{q.answer}</p>
          <SvgBars spec={q.chart} onPick={pick} pickLabel="Show the records behind it" />
          {q.table.length > 0 && <p className="muted small tr-foot">{q.table.slice(0, 4).map((r: any) => `${r.check} ${r.n}`).join(' · ')} · <button type="button" className="lnk" onClick={() => go('checks')}>Open Data checks →</button></p>}
        </section>
      </div>

      {d.drill && (
        <section className="panel tr-drill" aria-live="polite" ref={el => el?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })}>
          <div className="dp-head"><h2>{d.drill.title} <span className="muted num">({d.drill.n.toLocaleString('en-US')})</span></h2>
            <button type="button" className="btn sm" onClick={() => set({ trSel: null })}>Close</button></div>
          {d.drill.n === 0 ? <Empty>Nothing behind this bar with these filters.</Empty> : d.drill.kind === 'orders' ? <OrderTable tb={d.drill.table} /> : (
            <DrillAsns rows={d.drill.rows} />)}
          {d.drill.more && <p className="muted small tr-foot">{d.drill.more}</p>}
        </section>
      )}

      <section className="tr-cards" aria-label="What the rules found in this period">
        <h2>What the rules found in this period</h2>
        {!d.canAct && <p className="muted small" style={{ margin: '0 0 10px' }}>Read-only: the operations manager and the planner act on these, in Now.</p>}
        {d.cards.length === 0 ? <Empty>No manager rule fires in this range with these filters.</Empty> : (
          <div className="tr-card-grid">{d.cards.map((x: any) => (
            <article key={x.rule} className="panel tr-card">
              <div className="tr-card-top"><span className="rid">{x.rule}</span><span className="muted small">Limit: {x.limit}</span></div>
              <p className="tr-card-f">{x.finding}</p>
              <MiniBars c={x.chart} label={`${x.rule} evidence`} />
              {d.canAct && <button type="button" className="btn sm pri" onClick={() => act(x)}>{actLab(x)}</button>}
            </article>
          ))}</div>
        )}
      </section>

      <ProjQuality q={d.projQuality} />

      <details className="others" style={{ marginTop: 20 }}>
        <summary>More: stage timing (Milkrun)</summary>
        <StageAndAccuracy d={d} />
      </details>
    </>
  );
}

function DrillAsns({ rows }: { rows: any[] }) {
  const { openAsn } = useApp();
  return (
    <div className="tbl-wrap"><table><thead><tr><th>ASN</th><th>Type</th><th>Docked</th><th>Received</th><th className="r">Wait</th><th className="r">Lines</th><th className="r">To SEQ / HBS</th></tr></thead>
      <tbody>{rows.map(r => (
        <tr key={r.i}><td><button type="button" className="lnk num" onClick={() => openAsn(r.i)}>{r.asn}</button></td><td>{r.type}</td><td>{r.docked}</td><td>{r.received}</td>
          <td className="r num">{r.wait}</td><td className="r num">{r.lines}</td><td className="r num">{r.seq}</td></tr>
      ))}</tbody></table></div>
  );
}

// UX fix 14d / 14i: every projection the screens make, scored against what happened, both ways, against two benchmarks
function ProjQuality({ q }: { q: any }) {
  const cell = (c: any) => !c.n ? <td colSpan={5} className="muted">no earlier day to check</td> : <>
    <td className="r num">{c.proj}</td><td className="r num">{c.usual}</td><td className="r num">{c.now}</td>
    <td>{c.method}</td><td className="r num">{c.coverage}{c.low && <span className="muted"> · low</span>}</td></>;
  return (
    <section className="panel" style={{ marginTop: 20 }} aria-labelledby="pq-h">
      <h2 id="pq-h">How good are our projections?</h2>
      <p className="tr-ans">{q.answer}</p>
      <div className="tbl-wrap"><table className="pq">
        <thead>
          <tr><th rowSpan={2}>Projection</th><th rowSpan={2}>Made at</th><th colSpan={5} className="pq-grp">Leave one day out (the app’s method)</th>
            <th colSpan={5} className="pq-grp">Rolling origin (earlier days only)</th></tr>
          <tr><th className="r">Ours</th><th className="r">Usual</th><th className="r">As now</th><th>Screens use</th><th className="r">In range</th>
            <th className="r">Ours</th><th className="r">Usual</th><th className="r">As now</th><th>Would use</th><th className="r">In range</th></tr>
        </thead>
        <tbody>{q.rows.map((r: any, i: number) => (
          <tr key={i}><td>{r.where}</td><td className="num">{r.from} → {r.to}</td>{cell(r.loo)}{cell(r.roll)}</tr>
        ))}</tbody>
      </table></div>
      <p className="muted small" style={{ margin: '10px 0 0' }}>Average error of each method ({'“'}Ours{'”'} = our projection, {'“'}Usual{'”'} = usual for this hour, {'“'}As now{'”'} = same as now). {q.note}</p>
    </section>
  );
}

// Kept from the earlier Trends page (I4 stage timing), unchanged apart from sitting under "More"
function StageAndAccuracy({ d }: { d: any }) {
  return (
    <div style={{ display: 'grid', gap: 20, marginTop: 12 }}>
      <section className="panel"><h2>Stage timing</h2>
        <p className="sec-sub">How long Milkrun cartons take at each stage, from dock to handover. {d.stages.n} linked cartons received and ordered by {d.stages.at}; follows the replay time.</p>
        {d.stages.chart.rows.length ? (
          <>
            <div className="legend" style={{ marginBottom: 6 }}><span><i style={{ background: 'var(--bar-2)' }} />Median</span><span><i style={{ background: 'var(--bar)' }} />P90 (9 in 10 were done within this)</span></div>
            <SvgBars spec={d.stages.chart} />
            <div className="tbl-wrap"><table><thead><tr><th>Stage</th><th className="r">Completed</th><th className="r">Median</th><th className="r">P90</th><th className="r">Completed over P90</th><th className="r">Still waiting</th><th className="r">Waiting over P90</th><th className="r">Excluded</th></tr></thead>
              <tbody>{d.stages.rows.map((r: any) => (
                <tr key={r.lab}><td>{r.lab}</td><td className="r num">{r.done}</td><td className="r num"><b>{r.median}</b></td><td className="r num"><b>{r.p90}</b></td><td className="r num">{r.doneOver}</td><td className="r num">{r.open}</td><td className="r num">{r.openOver}</td><td className="r num">{r.excluded}</td></tr>
              ))}</tbody></table></div>
          </>
        ) : <Empty>No linked Milkrun carton has been received and ordered yet.</Empty>}
        <p className="muted small" style={{ margin: '10px 0 0' }}>Milkrun only: inbound LPN = outbound Carton ID. Inbound times include +8 h. Median and P90 use completed stages only. Excluded: missing start time or times out of sequence. About one in ten completed cartons is over the P90 by definition.</p>
      </section>
    </div>
  );
}
