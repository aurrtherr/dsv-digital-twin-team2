import type { CSSProperties, ReactNode } from 'react';
import { useState } from 'react';
import i18n from '../i18n';
import type { Card, OtherRow, PageCards, PropView, TaskView } from '../types';
import { useApp } from '../ctx';
import { Status, StatusIcon, Tag } from './common';
import { Proj } from './Proj';

// UX fix 3: a collapsed card is four lines (status icon + title, one line of reason, the recommended action, then the
// meta line with the buttons). "Details" opens the full text and every other fact.
// UX fix 8: a card's state (act / soon) comes from the backend (card_view "state")

export function RuleCard({ c }: { c: Card }) {
  const { approve, dismiss, propose } = useApp();
  const [open, setOpen] = useState(false);
  const ctl = c.controls;
  const t = i18n.t.bind(i18n);
  // Reminders (client advice 4 Dec): a follow-up, not an approval, so the buttons say what they do
  const remind = c.sev === 'remind';
  const full = t(ctl.kind === 'owner' && ctl.early ? 'common.card.preventTo' : remind ? 'common.card.followUpTo' : 'common.card.approveTo', { to: c.toText });
  let btns: ReactNode;
  switch (ctl.kind) {
    case 'outcome': btns = <div className="outcome">{ctl.text}</div>; break;
    case 'next': btns = <span className="tag">{t('common.card.actInNow')}</span>; break;
    case 'propose': btns = <button className="btn sm pri" type="button" title={t('common.card.proposeTip')} aria-label={t('common.card.proposeTip')} onClick={() => propose(c)}>{t('common.card.propose')}</button>; break;
    case 'waitPropose': btns = <span className="tag">{t('common.card.waitPropose', { who: ctl.who })}</span>; break;
    case 'owner': btns = (
      <>
        {/* short labels; the full action in the tooltip and for screen readers (the dialog still says "Send to: … · Change") */}
        <button className="btn sm pri" type="button" title={full} aria-label={full} onClick={() => approve(c)}>{ctl.early ? t('common.st.act') : remind ? t('common.card.followUp') : t('common.card.approve')}</button>
        <button className="btn sm" type="button" onClick={() => dismiss(c)}>{remind ? t('common.card.markKnown') : t('common.card.dismiss')}</button>
      </>
    ); break;
    case 'viewOnly': btns = <span className="tag">{t('common.card.viewOnly', { who: ctl.who })}</span>; break;
  }
  const id = `cd-${c.key.replace(/[^a-zA-Z0-9_-]/g, '_')}`;
  return (
    <article data-rule={c.rule} className={`card st-${c.state} ${c.early ? 'early' : ''} ${c.mine ? '' : 'other'} ${open ? 'open' : ''}`}>
      <h3 className="card-title" title={c.title}><StatusIcon s={c.state === 'act' ? 'action' : 'warn'} /><span>{c.title}</span></h3>
      <p className="card-reason">{open ? c.why : c.reason}</p>
      {c.proj && <p className="card-proj"><Proj p={c.proj} /></p>}
      <div className="act"><b>{t('common.card.recommended')}</b> {c.action}</div>
      <div className="card-foot">
        <span className="card-meta"><span className="card-meta-txt"><span className={`st-${c.state} st-word`}>{c.statusWord}</span>{c.affects ? ` · ${c.affects}` : ''} · {t('common.card.confirmWhen', { what: c.confirm })}</span>
          <span className="rid">{c.rule}</span></span>
        <div className="btns">{btns}
          <button type="button" className="lnk" aria-expanded={open} aria-controls={id} onClick={() => setOpen(o => !o)}>{open ? t('common.less') : t('common.details')}</button></div>
      </div>
      {open && (
        <dl className="kv card-more" id={id}>
          <dt>{t('common.card.who')}</dt><dd>{c.doer}</dd>
          <dt>{t('common.card.confirmH')}</dt><dd>{c.confirm}</dd>
          <dt>{t('common.card.decidedBy')}</dt><dd>{c.ownerName}</dd>
          {c.tierTag && <><dt>{t('common.card.when')}</dt><dd>{c.tierTag[1]}</dd></>}
          {c.notes.length > 0 && <><dt>{t('common.card.notes')}</dt><dd className="chips">{c.notes.map((n, i) => <Tag key={i} t={n} />)}</dd></>}
        </dl>
      )}
    </article>
  );
}

export function OtherList({ rows, full, style }: { rows: OtherRow[]; full?: boolean; style?: CSSProperties }) {
  return (
    <div className="olist" style={style}>
      {rows.map((c, i) => (
        <div className="orow" key={i}>
          <span className="rid">{c.rule}</span><Status s={c.sevCls}>{c.sevLab}</Status>
          <span className={full ? 'tt' : undefined}>{c.title}</span>
          <span className="muted small">{i18n.t('common.card.decides', { who: full ? c.ownerName : c.ownerShort })}</span>
        </div>
      ))}
    </div>
  );
}

export function PageCardsView({ p }: { p: PageCards }) {
  return (
    <section className="panel">
      <h2>{p.title} <span className="muted small">({p.n})</span></h2>
      <p className="sec-sub">{p.sub}</p>
      <div className="cards">{p.mine.map(c => <RuleCard key={c.key} c={c} />)}</div>
      {p.rest.length > 0 && <OtherList rows={p.rest} style={{ marginTop: p.mine.length ? 12 : 0 }} />}
    </section>
  );
}

export function TaskItem({ x }: { x: TaskView }) {
  const { tick } = useApp();
  const p = x.progress;
  return (
    <div className={`task ${x.over ? 'st-act' : ''}`}>
      <div className="t1"><span className="rid">{x.rule}</span><span>{x.head}</span><Tag t={x.statusTag} /><Tag t={x.dueTag} />{x.extra.map((e, i) => <Tag key={i} t={e} />)}</div>
      <div className="t2">{x.action}</div>
      <div className="muted small">{x.sub}</div>
      {p && (
        <>
          <div className="prog" role="progressbar" aria-valuemin={0} aria-valuemax={p.tot} aria-valuenow={p.n} aria-label={p.text}><i style={{ width: `${(p.tot ? (100 * p.n) / p.tot : 0).toFixed(1)}%` }} /></div>
          <div className="muted small num">{p.text}</div>
        </>
      )}
      <div className="parts" aria-label={i18n.t('common.card.who')}>
        {x.parts.map(pt => pt.state === 'nn' ? (
          <div className="part nn" key={pt.a}><span className="pi" aria-hidden="true">–</span><span><span className="pn">{pt.short}</span> · {i18n.t('tasks.nn')}</span></div>
        ) : (
          <div className={`part ${pt.state === 'ok' ? 'ok' : ''}`} key={pt.a}>
            <span className="pi" aria-hidden="true">{pt.state === 'ok' && <StatusIcon s="ok" size={24} />}</span>
            <span><span className="pn">{pt.short}{pt.suffix}</span> · {pt.doneText}</span>
            {pt.can && (pt.state === 'ok'
              ? <button type="button" className="lnk" onClick={() => tick(x.id, pt.a, false)}>{i18n.t('common.undo')}</button>
              : <button type="button" className="btn sm" onClick={() => tick(x.id, pt.a, true)}>{pt.btn}</button>)}
          </div>
        ))}
      </div>
    </div>
  );
}

export function PropItem({ p }: { p: PropView }) {
  return (
    <div className="task">
      <div className="t1"><span className="rid">{p.rule}</span><span>{i18n.t('tasks.proposedByYou')}</span></div>
      <div className="t2">{p.action}</div>
      <div className="muted small">{p.title}</div>
      <div className="prop-steps">
        {p.steps.map((s, i) => <span key={i} style={{ display: 'contents' }}>{i > 0 && '→'}<span className={`st-${s[0]}`}>{s[1]}</span></span>)}
      </div>
      {p.reason && <div className="muted small">{i18n.t('tasks.reason', { r: p.reason })}</div>}
    </div>
  );
}
