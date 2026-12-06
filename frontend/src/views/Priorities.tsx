import { useApp } from '../ctx';
import { RuleCard } from '../components/Card';
import { BulletGraph } from '../components/charts';
import { Empty, JOB, LateChip, Rich, Status, Term } from '../components/common';
import { OrderTable } from '../components/OrderTable';
import type { Card, GoalBar } from '../types';
import i18n from '../i18n';

const tp = (k: string, o?: Record<string, unknown>) => i18n.t(`priorities.${k}`, o ?? {}) as string;

// Home · Priorities (UX fix 2): the role's goal, then what to act on, ranked by orders or deliveries affected.

// also used by Tasks (UX fix 17). slim (UX fix 18): one block about 64 px tall (title and status on one row, the bar,
// one line of legend); the note moves into the bar's hover box, which opens below the bar so it never covers the status
export function Goal({ g, slim }: { g: GoalBar; slim?: boolean }) {
  return (
    <section className={`panel goal${slim ? ' slim' : ''}`} aria-label={tp('goal')}>
      <div className="goal-head">
        <h2 title={slim ? g.lab : undefined}>{g.lab}</h2>
        <Status s={g.st}>{g.statusText}</Status>
      </div>
      <BulletGraph g={g} note={slim ? g.note : undefined} below={slim} />
      {!slim && <p className="muted small goal-note">{g.note}</p>}
    </section>
  );
}

export function Packing({ p, open }: { p: any; open: boolean }) {
  const { set } = useApp();
  const body = (
    <>
      <p className="sec-sub" style={{ marginTop: 8 }}><Rich r={p.lead} /></p>
      <div className="chips" style={{ marginBottom: 10 }}><LateChip /></div>
      {p.lanes.length ? (
        <div className="tbl-wrap"><table><thead><tr><th>{tp('lane')}</th><th className="r">{tp('notPacked')}</th><th style={{ minWidth: 150 }}>{tp('packedSoFar')}</th>{p.hasLate && <th className="r">{tp('createdLate')}</th>}</tr></thead>
          <tbody>{p.lanes.map((g: any) => (
            <tr key={g.k} style={g.sel ? { background: 'var(--accent-soft)' } : undefined}>
              <td><button type="button" className="lnk" aria-pressed={g.sel} onClick={() => set({ arSel: g.k })}>{g.lab}</button></td>
              <td className="r num"><b>{g.n}</b></td>
              <td><div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span className="pk-track" role="img" aria-label={tp('pkAria', { pk: g.pk, all: g.all })}><span style={{ width: `${(100 * g.frac).toFixed(1)}%` }} /></span>
                <span className="num small">{g.pk}/{g.all}</span></div></td>
              {p.hasLate && <td className="r num">{g.late ?? ''}</td>}
            </tr>))}</tbody></table></div>
      ) : <Empty>{tp('allPacked')}</Empty>}
      {p.sel && <div style={{ marginTop: 12 }}><h3 className="small" style={{ margin: '0 0 6px' }}>{p.sel.lab} <span className="muted">{tp('nNotPacked', { n: p.sel.n })}</span></h3><OrderTable tb={p.sel.table} /></div>}
    </>
  );
  return open
    ? <div className="pack"><h3 className="tier-h">{tp('packGroups')} <span className="muted small">({p.lanes.length})</span> <span className="tsub">· {tp('packSubOpen')}</span></h3>{body}</div>
    : <details className="others pack"><summary>{tp('packGroups')} <span className="muted small">({p.lanes.length}) · {tp('packSub')}</span></summary>{body}</details>;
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
        {!any && !pk && <Empty card><p><b>{tp('nothing', { hh: d.hh })}</b></p></Empty>}
        {d.groups.map((g: any) => {
          const packHere = pk && g.k === 'soon';
          if (!g.cards.length && !packHere) return null;
          return (
            <div key={g.k} className="pgroup">
              <h3 className="tier-h">{g.k === 'soon' ? <Term w="Coming up">{g.name}</Term> : g.name} <span className="muted small">({g.cards.length})</span> <span className="tsub">· {g.sub}</span></h3>
              {g.k === 'now' && g.cards.length > 0 && <p className="muted small" style={{ margin: '0 0 8px' }}><Status s="act">{i18n.t('common.st.act')}</Status> {tp('alreadyLate')} · <Status s="soon">{tp('actNext')}</Status> {tp('notLateYet')}</p>}   {/* I34: colour legend */}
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
