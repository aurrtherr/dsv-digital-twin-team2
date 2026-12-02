import { Fragment, useState } from 'react';
import { useApp } from '../ctx';
import { PropItem } from '../components/Card';
import { Empty, JOB } from '../components/common';
import { TaskPanel, TaskStatus } from '../components/TaskPanel';
import { Select } from '../components/Select';
import i18n from '../i18n';

const tt = (k: string, o?: Record<string, unknown>) => i18n.t(`tasks.${k}`, o ?? {}) as string;

// Home · Tasks (UX fix 4): one list with tabs; a row opens the side panel.
export default function Tasks() {
  const { frame, newTask } = useApp();
  const d = frame.data;
  const [tab, setTab] = useState('mine');
  const [by, setBy] = useState('none');
  const [sel, setSel] = useState<string | null>(null);
  const cur = d.tabs.find((x: any) => x.k === tab) || d.tabs[0];
  // Groups and their order come from the backend (screens/tasks.py); this file only lays them out.
  const groups: [string, any[]][] = (cur.grouped[by] || []).map(([g, ids]: [string, string[]]) => [g, ids.map(id => d.rows[id])]);
  const empty = cur.ids.length === 0;
  const open = sel ? d.rows[sel] : null;
  return (
    <div className={open ? 'tasks-with-panel' : undefined}>
      <div className="tasks-main">
        <div className="head"><div><h1>{d.title}</h1><p className="sub"><b>{JOB.tasks}</b></p></div>
          {d.canAct && <div className="chips"><button className="btn pri" type="button" onClick={newTask}>{tt('newTask')}</button></div>}</div>
        <section className="panel tlist">
          <div className="tbar">
            <div className="ttabs" role="tablist" aria-label={tt('which')}>
              {d.tabs.map((x: any) => <button key={x.k} type="button" role="tab" aria-selected={x.k === cur.k} onClick={() => setTab(x.k)}>{x.lab} <span className="num">({x.n})</span></button>)}
            </div>
            <Select label={tt('groupBy')} wrap="tgroup" value={by} onChange={e => setBy(e.target.value)}>
              {d.groupBy.map(([k, l]: [string, string]) => <option key={k} value={k}>{l}</option>)}</Select>
          </div>
          {empty ? <Empty>{tt('empty')}</Empty> : (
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
                      <span className="tr-prog"><span className="small">{r.progress.text}</span><span className="tp-bar"><i style={{ width: r.progress.pct }} /></span></span>
                    </button>
                  ))}
                </Fragment>
              ))}
            </div>
          )}
        </section>
        {d.showProps && <details className="others"><summary>{tt('yourProps')} <span className="muted small">({d.props.length})</span></summary>
          <div className="cards" style={{ marginTop: 10 }}>{d.props.map((p: any, i: number) => <PropItem key={i} p={p} />)}</div></details>}
        <details className="others"><summary>{tt('log')} <span className="muted small">({d.nActivity})</span></summary>
          {d.activity.length ? <div className="tbl-wrap"><table><thead><tr><th>{tt('when')}</th><th>{tt('who')}</th><th>{tt('what')}</th></tr></thead>
            <tbody>{d.activity.map((e: any, i: number) => <tr key={i}><td className="num">{e.when}</td><td>{e.who}</td><td>{e.what}</td></tr>)}</tbody></table></div> : <Empty>{tt('nothingYet')}</Empty>}
        </details>
        {d.dismissed.length > 0 && <details className="others"><summary>{tt('dismissed')} <span className="muted small">({d.dismissed.length})</span></summary>
          <div className="cards" style={{ marginTop: 10 }}>{d.dismissed.map((x: any, i: number) => (
            <div className="task" key={i}><div className="t1"><span className="rid">{x.rule}</span><span>{x.head}</span></div><div className="t2">{x.title}</div><div className="muted small">{tt('reason', { r: x.reason })}</div></div>))}</div></details>}
      </div>
      {open && <TaskPanel row={open} onClose={() => setSel(null)} />}
    </div>
  );
}
