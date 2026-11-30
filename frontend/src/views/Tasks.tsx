import { Fragment, useState } from 'react';
import { useApp } from '../ctx';
import { PropItem } from '../components/Card';
import { Empty } from '../components/common';
import { TaskPanel, TaskStatus } from '../components/TaskPanel';

// Home · Tasks (UX fix 4): one list with tabs; a row opens the side panel.
export default function Tasks() {
  const { frame, newTask } = useApp();
  const d = frame.data;
  const [tab, setTab] = useState('mine');
  const [by, setBy] = useState('none');
  const [sel, setSel] = useState<string | null>(null);
  const cur = d.tabs.find((x: any) => x.k === tab) || d.tabs[0];
  const rows = cur.ids.map((id: string) => d.rows[id]);
  const groups: [string, any[]][] = [];
  if (by === 'none') groups.push(['', rows]);
  else {
    const order: string[] = d.groupOrder[by] || [];
    for (const r of rows) { const k = r.groups[by]; let g = groups.find(x => x[0] === k); if (!g) groups.push(g = [k, []]); g[1].push(r); }
    groups.sort((a, b) => (order.indexOf(a[0]) + 99 * +(order.indexOf(a[0]) < 0)) - (order.indexOf(b[0]) + 99 * +(order.indexOf(b[0]) < 0)));
  }
  const open = sel ? d.rows[sel] : null;
  return (
    <div className={open ? 'tasks-with-panel' : undefined}>
      <div className="tasks-main">
        <div className="head"><div><h1>{d.title}</h1></div>
          {d.canAct && <div className="chips"><button className="btn pri" type="button" onClick={newTask}>+ New task</button></div>}</div>
        <section className="panel tlist">
          <div className="tbar">
            <div className="ttabs" role="tablist" aria-label="Which tasks">
              {d.tabs.map((x: any) => <button key={x.k} type="button" role="tab" aria-selected={x.k === cur.k} onClick={() => setTab(x.k)}>{x.lab} <span className="num">({x.n})</span></button>)}
            </div>
            <label className="small muted tgroup">Group by <select value={by} onChange={e => setBy(e.target.value)}>
              {d.groupBy.map(([k, l]: [string, string]) => <option key={k} value={k}>{l}</option>)}</select></label>
          </div>
          {rows.length === 0 ? <Empty>Nothing to do. Tasks appear here when you approve a priority or add one.</Empty> : (
            <div role="tabpanel" className="trows">
              {groups.map(([g, rs]) => (
                <Fragment key={g || 'all'}>
                  {g && <h3 className="tier-h">{g} <span className="muted small">({rs.length})</span></h3>}
                  {rs.map((r: any) => (
                    <button type="button" key={r.id} className={`trow ${sel === r.id ? 'on' : ''}`} aria-pressed={sel === r.id} onClick={() => setSel(sel === r.id ? null : r.id)}>
                      <span className="tr-title"><b>{r.title}</b><span className="muted small">{r.sub}</span></span>
                      <span className={r.isRule ? 'rid' : 'tr-hand small muted'}>{r.source}</span>
                      <span className="small">{r.team}</span>
                      <span className="small num">{r.dueText}</span>
                      <TaskStatus s={r.status} />
                      <span className="tr-prog"><span className="small">{r.progress.text}</span><span className="tp-bar"><i style={{ width: `${(100 * r.progress.frac).toFixed(1)}%` }} /></span></span>
                    </button>
                  ))}
                </Fragment>
              ))}
            </div>
          )}
        </section>
        {d.showProps && <details className="others"><summary>Your proposals <span className="muted small">({d.props.length})</span></summary>
          <div className="cards" style={{ marginTop: 10 }}>{d.props.map((p: any, i: number) => <PropItem key={i} p={p} />)}</div></details>}
        <details className="others"><summary>Activity log <span className="muted small">({d.nActivity})</span></summary>
          {d.activity.length ? <div className="tbl-wrap"><table><thead><tr><th>When</th><th>Who</th><th>What</th></tr></thead>
            <tbody>{d.activity.map((e: any, i: number) => <tr key={i}><td className="num">{e.when}</td><td>{e.who}</td><td>{e.what}</td></tr>)}</tbody></table></div> : <Empty>Nothing yet.</Empty>}
        </details>
        {d.dismissed.length > 0 && <details className="others"><summary>Dismissed cards <span className="muted small">({d.dismissed.length})</span></summary>
          <div className="cards" style={{ marginTop: 10 }}>{d.dismissed.map((x: any, i: number) => (
            <div className="task" key={i}><div className="t1"><span className="rid">{x.rule}</span><span>{x.head}</span></div><div className="t2">{x.title}</div><div className="muted small">Reason: {x.reason}</div></div>))}</div></details>}
      </div>
      {open && <TaskPanel row={open} onClose={() => setSel(null)} />}
    </div>
  );
}
