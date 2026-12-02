import type { ReactNode } from 'react';
import { Fragment } from 'react';
import { useApp } from '../ctx';
import { KpiGrid, KpiLegend, ProjKpisView } from '../components/Kpi';
import { OtherList, PropItem, RuleCard, TaskItem } from '../components/Card';
import { Empty, HBarsView, LateChip } from '../components/common';
import type { Card } from '../types';
import i18n from '../i18n';

const ts = (k: string, o?: Record<string, unknown>) => i18n.t(`shift.${k}`, o ?? {}) as string;

function Recs({ r }: { r: any }) {
  const { jump } = useApp();
  if (r.kind === 'next') return (
    <>
      <p className="sec-sub">{ts('comingBefore', { when: r.atWhen })}</p>
      <div className="cards">{r.cards.length ? r.cards.map((c: Card) => <RuleCard key={c.key} c={c} />) : <div className="empty">{ts('nothingBefore', { hh: r.atHH })}</div>}</div>
    </>
  );
  if (r.kind === 'empty') return (
    <div className="cards"><Empty card>
      <p><b>{i18n.t('priorities.nothing', { hh: r.hh })}</b> {ts('watchKpis')}</p>
      {r.next && <><p>{ts('nextCard')} <span className="rid">{r.next.rule}</span> {r.next.title} · <b>{r.next.when}</b></p>
        <div><button type="button" className="btn" onClick={() => jump(r.next.t)}>{ts('jumpTo', { when: r.next.when })}</button></div></>}
    </Empty></div>
  );
  return (
    <>
      {r.tiers.map((tr: any) => {
        const body = (
          <>
            <div className="cards">{tr.shown.map((c: Card) => <RuleCard key={c.key} c={c} />)}</div>
            {tr.rest.length > 0 && <details className="others" style={{ marginTop: 10 }}><summary>{ts('showMore', { n: tr.rest.length })}</summary>
              <div className="cards" style={{ marginTop: 10 }}>{tr.rest.map((c: Card) => <RuleCard key={c.key} c={c} />)}</div></details>}
          </>
        );
        return tr.open ? (
          <Fragment key={tr.k}><h3 className="tier-h">{tr.name} <span className="muted small">({tr.n})</span> <span className="tsub">· {tr.sub}</span></h3>{body}</Fragment>
        ) : (
          <details key={tr.k} className="others" style={{ marginTop: 14 }}><summary>{tr.name} <span className="muted small">({tr.n}) · {tr.sub}</span></summary><div style={{ marginTop: 10 }}>{body}</div></details>
        );
      })}
    </>
  );
}

export function LookFirst({ lf }: { lf: any }) {
  const b = lf.body;
  let body: ReactNode;
  if (b.kind === 'empty') body = <div className="empty">{b.text}</div>;
  else if (b.kind === 'hbars') body = <HBarsView h={b} />;
  else if (b.kind === 'dock') body = (
    <>
      {b.rows.map((r: any, i: number) => (
        <div className="hbar" key={i}><span className="nm" title={r.nm}>{r.nm}</span>
          <span className="track"><span className={`fill ${r.over ? '' : 'acc'}`} style={{ width: `${(100 * r.frac).toFixed(1)}%`, display: 'block' }} /></span>
          <span className="n num">{i18n.t('common.h', { n: r.hText })}</span></div>
      ))}
      <p className="muted small" style={{ margin: '8px 0 0' }}>{ts('dockNote')}</p>
    </>
  );
  else body = b.rows.map((r: any, i: number) => (
    <div className="hbar" key={i}><span className="nm" title={r.nm}>{r.nm} <span className="muted small">{r.sub}</span></span>
      <span className="track"><span className={`fill ${r.red ? '' : 'acc'}`} style={{ width: `${(100 * r.frac).toFixed(1)}%`, display: 'block' }} /></span>
      <span className="n num">{r.vText}</span></div>
  ));
  return <section className="panel"><h2>{lf.h}</h2><p className="muted small" style={{ margin: '-6px 0 10px' }}>{lf.sub}</p>{body}</section>;
}

export default function Shift() {
  const { frame, go, ui, set, newTask, canAct } = useApp();
  const d = frame.data;
  const f = d.follow;
  return (
    <>
      <div className="head"><div><h1>{d.title}</h1><p className="sub">{d.intro}</p></div>
        <div className="chips">{d.lateChip && <LateChip />}<button type="button" className="btn" onClick={() => go(d.start.view)}>{d.start.label} →</button></div></div>
      {d.proj ? <ProjKpisView p={d.proj} /> : <><KpiGrid ks={d.kpis} /><KpiLegend ontime={frame.cfg.ontime} /></>}
      {d.hindsight && (
        <section className="panel" style={{ margin: '16px 0 20px' }}><h2>{ts('next')}</h2><p className="sec-sub">{d.hindsight.sub}</p>
          <div className="chips">
            <span className="chip"><b>{d.hindsight.approved}</b> {ts('actedOn')}</span><span className="chip"><b>{d.hindsight.dismissed}</b> {ts('dismissedW')}</span>
            <span className="chip"><b>{d.hindsight.self}</b> {ts('selfCleared')}</span><span className="chip"><b>{d.hindsight.open}</b> {ts('stillOpen')}</span>
            <span className="chip">{ts('pastThen', { n: d.hindsight.pastThen })} <b>{d.hindsight.gone}</b> {ts('leftSince')}</span>
          </div></section>
      )}
      <div className="grid2">
        <section className="panel"><h2>{ts('yourPri')} <span className="muted small">({d.nMine})</span></h2>
          <Recs r={d.recs} />
          {d.others.length > 0 && (
            <details className="others" open={ui.othersOpen} onToggle={e => set({ othersOpen: (e.currentTarget as HTMLDetailsElement).open })}>
              <summary>{ts('others')} <span className="muted small">{ts('viewOnlyN', { n: d.others.length })}</span></summary>
              <OtherList rows={d.others} full />
            </details>
          )}
        </section>
        <div className="stick" style={{ display: 'flex', flexDirection: 'column', gap: 20, minWidth: 0 }}>
          <LookFirst lf={d.lookFirst} />
          <section className="panel">
            <div className="head" style={{ alignItems: 'center', marginBottom: 12 }}><h2 style={{ margin: 0 }}>{ts('followUps')}</h2>
              {canAct && <button type="button" className="btn sm" onClick={newTask}>{i18n.t('tasks.newTask')}</button>}</div>
            <p className="sec-sub">{ts('fuSub')}</p>
            <div className="fu">
              <button type="button" onClick={() => go('tasks')}><div className="fn">{f.toDo}</div><div className="fl">{ts('myParts')}</div></button>
              <button type="button" onClick={() => go('tasks')}><div className="fn">{f.byMe}</div><div className="fl">{ts('byMe')}</div></button>
              <button type="button" onClick={() => go('tasks')}><div className="fn">{f.waitProps}</div><div className="fl">{ts('propsWaiting')}</div></button>
            </div>
            <div className="cards">
              {f.list.kind === 'tasks' ? f.list.items.map((x: any) => <TaskItem key={x.id} x={x} />)
                : f.list.kind === 'props' ? f.list.items.map((p: any, i: number) => <PropItem key={i} p={p} />)
                  : <div className="empty">{ts('nothingFu')}</div>}
            </div>
          </section>
        </div>
      </div>
      <p className="foot-note">{d.foot}</p>
    </>
  );
}
