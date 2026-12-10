import { Fragment, useState } from 'react';
import { useApp } from '../ctx';
import { PropItem, RuleCard } from '../components/Card';
import { Empty, JOB, Status, Term } from '../components/common';
import { TaskPanel, TaskStatus } from '../components/TaskPanel';
import { Select } from '../components/Select';
import type { Card } from '../types';
import { Goal, Packing } from './Priorities';
import i18n from '../i18n';
import { clearTourTab, useTourTab } from '../components/Tour';

// Home · Work (UX fix 17): Priorities and Tasks on one page. The goal bar, then three tabs: To decide (the Priorities
// cards and packing groups), In progress (open tasks with the Fix 4 filters and grouping) and Done (done, cancelled and
// dismissed). Layout only: screens/work.py puts priorities.py and tasks.py together and adds the counts and the tab
// to open on. Approving a card moves it to In progress on the same page.

const tw = (k: string, o?: Record<string, unknown>) => i18n.t(`work.${k}`, o ?? {}) as string;
const tt = (k: string, o?: Record<string, unknown>) => i18n.t(`tasks.${k}`, o ?? {}) as string;
const tp = (k: string, o?: Record<string, unknown>) => i18n.t(`priorities.${k}`, o ?? {}) as string;
export type WorkTab = 'decide' | 'progress' | 'done';
const TABS: WorkTab[] = ['decide', 'progress', 'done'];

function TaskRows({ rows, sel, onPick }: { rows: any[]; sel: string | null; onPick: (id: string) => void }) {
  return (
    <>{rows.map((r: any) => (
      <button type="button" key={r.id} className={`trow ${sel === r.id ? 'on' : ''}`} aria-pressed={sel === r.id} onClick={() => onPick(r.id)}>
        <span className="tr-title"><b>{r.title}</b><span className="muted small">{r.sub}</span></span>
        <span className={r.isRule ? 'rid' : 'tr-hand small muted'}>{r.source}</span>
        <span className="small">{r.team}</span>
        <span className="small num">{r.dueText}</span>
        <TaskStatus s={r.status} />
        <span className="tr-prog"><span className="small">{r.progress.text}</span><span className="tp-bar"><i style={{ width: r.progress.pct }} /></span></span>
      </button>
    ))}</>
  );
}

// UX fix 18: Act now, Coming up today, Waiting on others, Reminders, then Packing groups (collapsed, with its count);
// a section with nothing in it is hidden
function ToDecide({ d }: { d: any }) {
  const pk = d.packing?.lanes.length ? d.packing : null;
  const any = d.groups.some((g: any) => g.cards.length);
  return (
    <>
      {!any && !pk && <Empty card><p><b>{tp('nothing', { hh: d.hh })}</b></p></Empty>}
      {d.groups.map((g: any) => {
        if (!g.cards.length) return null;
        return (
          <div key={g.k} className="pgroup">
            <h3 className="tier-h">{g.k === 'soon' ? <Term w="Coming up">{g.name}</Term> : g.name} <span className="muted small">({g.cards.length})</span> <span className="tsub">· {g.sub}</span></h3>
            {g.k === 'now' && <p className="muted small" style={{ margin: '0 0 8px' }}><Status s="act">{i18n.t('common.st.act')}</Status> {tp('alreadyLate')} · <Status s="soon">{tp('actNext')}</Status> {tp('notLateYet')}</p>}
            <div className="cards">{g.cards.map((c: Card) => <RuleCard key={c.key} c={c} />)}</div>
          </div>
        );
      })}
      {pk && <div className="pgroup"><Packing p={pk} open={false} /></div>}
      {d.onTrack.n > 0 && (
        <details className="others"><summary>{d.onTrack.text}</summary>
          <div className="olist">{d.onTrack.rows.map((r: [string, string]) => <div className="orow" key={r[0]}><span className="rid">{r[0]}</span><span>{r[1]}</span></div>)}</div></details>
      )}
    </>
  );
}

// Mine · I assigned · All open (Fix 4) and Group by; they sit on the tab row (keeps the first task near the title)
function ProgressTools({ d, filter, setFilter, by, setBy, canAct, newTask }: { d: any; filter: string; setFilter: (k: string) => void;
  by: string; setBy: (k: string) => void; canAct: boolean; newTask: () => void }) {
  const filters = d.tabs.filter((x: any) => x.k !== 'done');
  return (
    <div className="wtools">
      <div className="ttabs" role="group" aria-label={tt('which')}>
        {filters.map((x: any) => <button key={x.k} type="button" aria-pressed={x.k === filter} onClick={() => setFilter(x.k)}>{x.lab} <span className="num">({x.n})</span></button>)}
      </div>
      <Select aria-label={tt('groupBy')} value={by} onChange={e => setBy(e.target.value)}>
        {d.groupBy.map(([k, l]: [string, string]) => <option key={k} value={k}>{l}</option>)}</Select>
      {canAct && <button className="btn pri sm" type="button" onClick={newTask}>{tt('newTask')}</button>}
    </div>
  );
}

function InProgress({ d, filter, by, sel, onPick }: { d: any; filter: string; by: string; sel: string | null; onPick: (id: string) => void }) {
  const filters = d.tabs.filter((x: any) => x.k !== 'done');
  const cur = filters.find((x: any) => x.k === filter) || filters[0];
  const groups: [string, any[]][] = (cur.grouped[by] || []).map(([g, ids]: [string, string[]]) => [g, ids.map(id => d.rows[id])]);
  return (
    <>
      {cur.ids.length === 0 ? <Empty>{tt('empty')}</Empty> : (
        <div className="trows">
          {groups.map(([g, rs]) => (
            <Fragment key={g || 'all'}>
              {g && <h3 className="tier-h">{g} <span className="muted small">({rs.length})</span></h3>}
              <TaskRows rows={rs} sel={sel} onPick={onPick} />
            </Fragment>
          ))}
        </div>
      )}
      {d.showProps && <details className="others"><summary>{tt('yourProps')} <span className="muted small">({d.props.length})</span></summary>
        <div className="cards" style={{ marginTop: 10 }}>{d.props.map((p: any, i: number) => <PropItem key={i} p={p} />)}</div></details>}
    </>
  );
}

function Done({ w, sel, onPick }: { w: any; sel: string | null; onPick: (id: string) => void }) {
  const d = w.tasks;
  const done = (d.tabs.find((x: any) => x.k === 'done')?.ids || []).map((id: string) => d.rows[id]);
  const cancelled = w.cancelled.map((id: string) => d.rows[id]);
  return (
    <>
      {done.length + cancelled.length + d.dismissed.length === 0 && <Empty>{tw('doneEmpty')}</Empty>}
      {done.length > 0 && <><h3 className="tier-h">{tw('done')} <span className="muted small">({done.length})</span></h3><div className="trows"><TaskRows rows={done} sel={sel} onPick={onPick} /></div></>}
      {cancelled.length > 0 && <><h3 className="tier-h">{tw('cancelledH')} <span className="muted small">({cancelled.length})</span></h3><div className="trows"><TaskRows rows={cancelled} sel={sel} onPick={onPick} /></div></>}
      {d.dismissed.length > 0 && <><h3 className="tier-h">{tt('dismissed')} <span className="muted small">({d.dismissed.length})</span></h3>
        <div className="cards">{d.dismissed.map((x: any, i: number) => (
          <div className="task" key={i}><div className="t1"><span className="rid">{x.rule}</span><span>{x.head}</span></div><div className="t2">{x.title}</div><div className="muted small">{tt('reason', { r: x.reason })}</div></div>))}</div></>}
      <details className="others"><summary>{tt('log')} <span className="muted small">({d.nActivity})</span></summary>
        {d.activity.length ? <div className="tbl-wrap"><table><thead><tr><th>{tt('when')}</th><th>{tt('who')}</th><th>{tt('what')}</th></tr></thead>
          <tbody>{d.activity.map((e: any, i: number) => <tr key={i}><td className="num">{e.when}</td><td>{e.who}</td><td>{e.what}</td></tr>)}</tbody></table></div> : <Empty>{tt('nothingYet')}</Empty>}
      </details>
    </>
  );
}

export default function Work() {
  const { frame, ui, set, newTask } = useApp();
  const w = frame.data, pri = w.pri, tk = w.tasks;
  // The tab picked last for this role (saved in whtwin.ui.v1); the first time, To decide when a card needs acting on now
  // (during the tour's Task step: To decide, without saving it; UX fix 12b)
  const tourTab = useTourTab() as WorkTab | null;
  const tab: WorkTab = tourTab || (ui.workTab?.[ui.role] as WorkTab) || w.openOn;
  const pick = (k: WorkTab) => { clearTourTab(); set({ workTab: { ...(ui.workTab || {}), [ui.role]: k } }); };
  const [sel, setSel] = useState<string | null>(null);
  const [filter, setFilter] = useState('mine');
  const [by, setBy] = useState('none');
  const open = sel ? tk.rows[sel] : null;
  const onPick = (id: string) => setSel(sel === id ? null : id);
  return (
    <div className={open ? 'tasks-with-panel' : undefined}>
      <div className="tasks-main">
        <div className="head"><div><h1><Term w="Priorities">{w.title}</Term></h1><p className="sub"><b>{JOB.work}</b> {pri.sub}</p></div></div>
        <Goal g={pri.goal} slim />
        <section className="panel tlist">
          <div className="wbar">
            <div className="ttabs wtabs" role="tablist" aria-label={tw('tabsAria')}>
              {TABS.map(k => (
                <button key={k} type="button" role="tab" id={`wt-${k}`} aria-selected={tab === k} aria-controls="wt-panel" onClick={() => { pick(k); setSel(null); }}>
                  {tw(`tab.${k}`)} <span className="num">({w.counts[k]})</span></button>
              ))}
            </div>
            {tab === 'progress' && <ProgressTools d={tk} filter={filter} setFilter={setFilter} by={by} setBy={setBy} canAct={tk.canAct} newTask={newTask} />}
          </div>
          <div role="tabpanel" id="wt-panel" aria-labelledby={`wt-${tab}`} className="wpanel">
            {tab === 'decide' && <ToDecide d={pri} />}
            {tab === 'progress' && <InProgress d={tk} filter={filter} by={by} sel={sel} onPick={onPick} />}
            {tab === 'done' && <Done w={w} sel={sel} onPick={onPick} />}
          </div>
        </section>
      </div>
      {open && <TaskPanel row={open} onClose={() => setSel(null)} />}
    </div>
  );
}
