import { useApp } from '../ctx';
import { PageCardsView } from '../components/Card';
import { Empty, HBarsView, JOB, LateChip, Rich, Status } from '../components/common';
import { SvgBars } from '../components/charts';

export default function Trends() {
  const { frame, set, ui } = useApp();
  const d = frame.data, a = d.accuracy;
  return (
    <>
      <div className="head"><div><h1>Trends</h1><p className="sub"><b>{JOB.trends}</b> <Rich r={d.sub} /></p></div>
        <div className="chips"><LateChip /><button type="button" className="btn sm" aria-pressed={ui.trWk} onClick={() => set({ trWk: !ui.trWk })}>{ui.trWk ? 'Hide' : 'Show'} weekend</button></div></div>
      <div className="kpis">{d.stats.map((s: any, i: number) => (
        <div key={i} className={`kpi st-${s.st}`}><div className="khead"><span className="lab">{s.lab}</span><Status s={s.st}>{s.word}</Status></div>
          <div className="krow"><span className="val">{s.val}</span></div><div className="def">{s.foot}</div></div>
      ))}</div>
      <div className="grid2">
        <section className="panel"><h2>Late rate by planned day</h2><SvgBars spec={d.lateChart} /><p className="muted small" style={{ margin: '6px 0 0' }}>{d.lateNote}</p></section>
        <section className="panel"><h2>Forwarders with the most late orders</h2><p className="sec-sub">Orders planned 17–23 Aug. A ranking, not a cause (MGR-02).</p>
          <HBarsView h={d.fwdBars} /><p className="muted small" style={{ margin: '8px 0 0' }}>Bar = late orders; % = share of that forwarder’s orders that left late.</p></section>
      </div>
      {/* UX fix 9: the day-by-day charts lead; the projection check follows them */}
      <section className="panel" style={{ marginTop: 20 }}><h2>How good were the projections?</h2>
        <p className="sec-sub">Each weekday at 09:00 the twin projects how many orders will be past their planned day at midnight, using only what it knew at 09:00. Here is what then happened.
          {a.scored > 0 && <> <b>{a.hits} of {a.scored}</b> landed inside the projected range.</>}</p>
        {a.rows.length ? (
          <div className="tbl-wrap"><table><thead><tr><th>Day</th><th className="r">Projected at 09:00</th><th className="r">Range</th><th className="r">Actual at midnight</th><th>Result</th></tr></thead>
            <tbody>{a.rows.map((r: any, i: number) => (
              <tr key={i}><td>{r.day}</td><td className="r num">{r.midText}</td><td className="r num">{r.rangeText}</td><td className="r num"><b>{r.actText}</b></td>
                <td>{r.mid == null ? <span className="muted small">First day: no earlier pace, worst case only</span> : r.ok ? <span className="tag st-ok">Inside range</span> : <span className="tag st-soon">Outside · off by {r.errText}</span>}</td></tr>
            ))}</tbody></table></div>
        ) : <Empty>Projections can be checked once the first midnight has passed.</Empty>}
        {a.lesson && <p style={{ margin: '10px 0 0', fontSize: 'var(--fs-sm)' }}><b>What this tells us:</b> one week of pace is not enough. Days differ a lot because pickups are lumpy: whole forwarder groups leave at once (313 HK orders with FORWARDER 013 in one go). The client’s pickup schedule would explain most of the gap; it is on our data request.</p>}
        <p className="muted small" style={{ margin: '10px 0 0' }}>Early actions taken on Coming up cards: <b>{a.early}</b>{a.early > 0 && <> · {a.avoided} cleared before the rule would have fired</>}. A simple pace-based projection (Stage 1.5); a forecasting model needs 4–8 weeks of data (Stage 2).</p>
      </section>
      <section className="panel" style={{ marginTop: 20 }}><h2>Stage timing</h2>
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
        <p className="muted small" style={{ margin: '10px 0 0' }}>Milkrun only: inbound LPN = outbound Carton ID. Inbound times include +8 h. Median and P90 use completed stages only, so handover stages can look shorter while slower cartons are still waiting. n/a: a carton is included only once it is received and has an order, so it cannot be waiting at that stage. Excluded: missing start time or times out of sequence. About one in ten completed cartons is over the P90 by definition.</p>
      </section>
      <div className="grid2" style={{ marginTop: 20 }}>
        <section className="panel"><h2>Workload per day</h2><p className="sec-sub">Outbound peaks early in the week at about twice inbound. The replay day is outlined.</p>
          <div className="legend" style={{ marginBottom: 6 }}><span><i style={{ background: 'var(--bar-2)' }} />Inbound lines received</span><span><i style={{ background: 'var(--bar)' }} />Outbound order lines handed over</span></div>
          <SvgBars spec={d.workChart} /><p className="muted small" style={{ margin: '6px 0 0' }}>Inbound lines are counted on the day they were received; outbound lines on the day they were handed over.</p></section>
        <div className="stick" style={{ display: 'flex', flexDirection: 'column', gap: 20, minWidth: 0 }}><PageCardsView p={d.cards} /></div>
      </div>
    </>
  );
}
