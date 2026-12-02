// Side panel for one task (UX fix 4): full text, each part with "Mark my part done", edit due / team / note,
// history, and Cancel task (Undo comes from the toast).
import { useEffect, useRef, useState } from 'react';
import { useApp } from '../ctx';
import { useTranslation } from 'react-i18next';
import { when } from '../format';
import { CheckMenu, Icon, Status } from './common';
import { dueOptions } from './Dialogs';
import { Select } from './Select';

/** Task status in the one vocabulary (UX fix 8): state (act / ok / info) and word come from the backend (screens/tasks.py). */
export function TaskStatus({ s }: { s: { st: string; state: string; word: string } }) {
  return <Status s={s.state} bare>{s.word}</Status>;
}

export function TaskPanel({ row, onClose }: { row: any; onClose: () => void }) {
  const { meta, frame, tick, editTask, cancelTask, openOrder, openAsn } = useApp();
  const { t } = useTranslation();
  const ref = useRef<HTMLElement>(null);
  const [team, setTeam] = useState<string[]>(row.assign);
  const [err, setErr] = useState('');
  useEffect(() => { ref.current?.focus(); }, [row.id]);
  useEffect(() => { setTeam(row.assign); setErr(''); }, [row.id, row.assign.join(',')]);
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === 'Escape' && !document.querySelector('dialog[open]')) onClose(); };
    addEventListener('keydown', k); return () => removeEventListener('keydown', k);
  }, [onClose]);
  const opts = Object.keys(meta.assign).map(k => [k, t(`common.teams.${k}.name`), t(`common.teams.${k}.short`)] as [string, string, string]);
  const dues = dueOptions(frame.t).filter(([v]) => v !== '');
  return (
    <aside className="tpanel" ref={ref} tabIndex={-1} aria-labelledby="tp-title">
      <div className="tp-head">
        <span className="rid">{row.source}</span>
        <button type="button" className="tp-close" onClick={onClose} aria-label={t('tasks.panel.closeAria')}><Icon n="close" size={20} /></button>
      </div>
      <h2 id="tp-title">{row.title}</h2>
      <p className="muted small" style={{ margin: '0 0 10px' }}>{row.sub}</p>
      <div className="tp-facts">
        <TaskStatus s={row.status} />
        <span>{row.dueText}</span>
        <span>{row.team}</span>
      </div>
      <div className="tp-prog"><span className="tp-bar"><i style={{ width: row.progress.pct }} /></span><span className="small">{row.progress.text}</span></div>
      {(row.why || row.doer || row.note || row.link) && (
        <dl className="kv tp-text">
          {row.why && <><dt>{t('tasks.panel.why')}</dt><dd>{row.why}</dd></>}
          {row.doer && <><dt>{t('common.card.who')}</dt><dd>{row.doer}</dd></>}
          {row.confirm && <><dt>{t('common.card.confirmH')}</dt><dd>{row.confirm}</dd></>}
          {row.note && <><dt>{t('tasks.panel.note')}</dt><dd>{row.note}</dd></>}
          {row.link && <><dt>{t('tasks.panel.linked')}</dt><dd><button type="button" className="lnk" onClick={() => (row.link.kind === 'order' ? openOrder(row.link.i) : openAsn(row.link.i))}>{row.link.kind === 'order' ? t('tasks.panel.order') : 'ASN'} {row.link.label}</button></dd></>}
        </dl>
      )}
      <h3 className="tp-h">{t('common.card.who')}</h3>
      <div className="parts">
        {row.parts.map((pt: any) => (
          <div className={`part ${pt.state === 'ok' ? 'ok' : ''} ${pt.state === 'nn' ? 'nn' : ''}`} key={pt.a}>
            <span><span className="pn">{pt.short}{pt.suffix}</span> · {pt.state === 'nn' ? t('tasks.nn') : pt.doneText}</span>
            {pt.can && (pt.state === 'ok'
              ? <button type="button" className="lnk" onClick={() => tick(row.id, pt.a, false)}>{t('common.undo')}</button>
              : pt.state !== 'nn' && <button type="button" className="btn sm" onClick={() => tick(row.id, pt.a, true)}>{pt.btn}</button>)}
          </div>
        ))}
      </div>
      {row.canEdit && (
        <form className="tp-edit" key={row.id + frame.version} onSubmit={async e => {
          e.preventDefault();
          const fd = new FormData(e.currentTarget);
          const due = fd.get('due') as string;
          const b: Record<string, unknown> = { assign: team, note: ((fd.get('note') as string) || '').trim() };
          if (due === 'none') b.clearDue = true; else if (due !== 'keep') b.due = +due;
          const m = await editTask(row.id, b);
          setErr(m || '');
          if (!m) (e.target as HTMLFormElement).reset();
        }}>
          <h3 className="tp-h">{t('tasks.panel.change')}</h3>
          <Select label={t('tasks.panel.due')} name="due" defaultValue="keep">
            <option value="keep">{t('tasks.panel.keep', { v: row.due != null ? when(row.due) : t('tasks.panel.noDueLower') })}</option>
            {dues.map(([v, l]) => <option key={String(v)} value={String(v)}>{l} ({when(+v)})</option>)}
            <option value="none">{t('tasks.panel.noDue')}</option>
          </Select>
          <div className="small muted">{t('tasks.panel.team')}<CheckMenu label={t('tasks.panel.team')} opts={opts} value={team} onChange={setTeam} /></div>
          <label className="small muted">{t('tasks.panel.addNote')}<textarea name="note" rows={2} className="field" maxLength={200} /></label>
          {err && <p className="errmsg" role="alert"><Icon n="warn" size={16} /> {err}</p>}
          <div className="btns"><button className="btn pri" type="submit">{t('tasks.panel.save')}</button></div>
        </form>
      )}
      <h3 className="tp-h">{t('tasks.panel.history')}</h3>
      <ol className="tp-hist">{row.history.map((h: any, i: number) => <li key={i}><span className="num muted">{h.when}</span> <b>{h.who}</b> · {h.what}</li>)}</ol>
      {row.canCancel && <div className="btns" style={{ marginTop: 16 }}><button type="button" className="btn" onClick={() => { cancelTask(row.id).then(m => { if (!m) onClose(); else setErr(m); }); }}>{t('tasks.panel.cancel')}</button></div>}
    </aside>
  );
}
