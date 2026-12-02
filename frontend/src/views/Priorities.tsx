import { useApp } from '../ctx';
import { RuleCard } from '../components/Card';
import { BulletGraph } from '../components/charts';
import { Empty, JOB, LateChip, Rich, Status, Term } from '../components/common';
import { OrderTable } from '../components/OrderTable';
import type { Card, GoalBar } from '../types';

// Home · Priorities (UX fix 2): the role's goal, then what to act on, ranked by orders or deliveries affected.

function Goal({ g }: { g: GoalBar }) {
  return (
    <section className="panel goal" aria-label="Today’s goal">
      <div className="goal-head">
        <h2>{g.lab}</h2>
        <Status s={g.st}>{g.statusText}</Status>
      </div>
      <BulletGraph g={g} />
      <p className="muted small goal-note">{g.note}</p>
    </section>
  );
}

function Packing({ p, open }: { p: any; open: boolean }) {
  const { set } = useApp();
  const body = (
    <>
      <p className="sec-sub" style={{ marginTop: 8 }}><Rich r={p.lead} /></p>
      <div className="chips" style={{ marginBottom: 10 }}><LateChip /></div>
      {p.lanes.length ? (
        <div className="tbl-wrap"><table><thead><tr><th>Country · forwarder</th><th className="r">Not packed</th><th style={{ minWidth: 150 }}>Packed so far</th>{p.hasLate && <th className="r">Created late</th>}</tr></thead>
          <tbody>{p.lanes.map((g: any) => (
            <tr key={g.k} style={g.sel ? { background: 'var(--accent-soft)' } : undefined}>
              <td><button type="button" className="lnk" aria-pressed={g.sel} onClick={() => set({ arSel: g.k })}>{g.lab}</button></td>
              <td className="r num"><b>{g.n}</b></td>
              <td><div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span className="pk-track" role="img" aria-label={`${g.pk} of ${g.all} packed`}><span style={{ width: `${(100 * g.frac).toFixed(1)}%` }} /></span>
                <span className="num small">{g.pk}/{g.all}</span></div></td>
              {p.hasLate && <td className="r num">{g.late ?? ''}</td>}
            </tr>))}</tbody></table></div>
      ) : <Empty>Everything due today is packed. Only pickups are left.</Empty>}
      {p.sel && <div style={{ marginTop: 12 }}><h3 className="small" style={{ margin: '0 0 6px' }}>{p.sel.lab} <span className="muted">({p.sel.n} not packed)</span></h3><OrderTable tb={p.sel.table} /></div>}
    </>
  );
  return open
    ? <div className="pack"><h3 className="tier-h">Packing groups <span className="muted small">({p.lanes.length})</span> <span className="tsub">· by country and forwarder, biggest first</span></h3>{body}</div>
    : <details className="others pack"><summary>Packing groups <span className="muted small">({p.lanes.length}) · by country and forwarder</span></summary>{body}</details>;
}

export default function Priorities() {
  const { frame } = useApp();
  const d = frame.data;
  const pk = d.packing;
  const any = d.groups.some((g: any) => g.cards.length);
  return (
    <>
      <div className="head"><div><h1><Term w="Priorities">{d.title}</Term></h1><p className="sub"><b>{JOB.priorities}</b> {d.sub}</p></div></div>
      <Goal g={d.goal} />
      <section className="panel">
        {!any && !pk && <Empty card><p><b>Nothing needs your decision at {d.hh}.</b></p></Empty>}
        {d.groups.map((g: any) => {
          const packHere = pk && g.k === 'soon';
          if (!g.cards.length && !packHere) return null;
          return (
            <div key={g.k} className="pgroup">
              <h3 className="tier-h">{g.k === 'soon' ? <Term w="Coming up">{g.name}</Term> : g.name} <span className="muted small">({g.cards.length})</span> <span className="tsub">· {g.sub}</span></h3>
              {g.k === 'now' && g.cards.length > 0 && <p className="muted small" style={{ margin: '0 0 8px' }}><Status s="act">Act now</Status> already late · <Status s="soon">Act next</Status> not late yet</p>}   {/* I34: colour legend */}
              {g.cards.length > 0 && <div className="cards">{g.cards.map((c: Card) => <RuleCard key={c.key} c={c} />)}</div>}
              {packHere && <Packing p={pk} open={pk.where === 'main'} />}
            </div>
          );
        })}
        {d.onTrack.n > 0 && (
          <details className="others"><summary>{d.onTrack.text}</summary>
            <div className="olist">{d.onTrack.rows.map((r: [string, string]) => <div className="orow" key={r[0]}><span className="rid">{r[0]}</span><span>{r[1]}</span></div>)}</div></details>
        )}
      </section>
    </>
  );
}
