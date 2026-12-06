import type { ReactNode } from 'react';
import { Select } from './Select';
// Modal dialogs (native <dialog>): approve, dismiss, new task, look back, timeline range, order and ASN detail.
import { useEffect, useRef, useState } from 'react';
import type { AsnDetail, Card, Meta, OrderDetail } from '../types';
import { dayLabel, dayOf, fmt, hhmm, when } from '../format';
import i18n, { list } from '../i18n';

const tr = (k: string, o?: Record<string, unknown>) => i18n.t(`dialogs.${k}`, o ?? {}) as string;
import { Icon, StatusIcon } from './common';

export function Dialog({ children, onClose, wide }: { children: ReactNode; onClose: () => void; wide?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current!;
    const opener = document.activeElement as HTMLElement | null;
    if (!d.open) d.showModal();
    const first = d.querySelector<HTMLElement>('input:not([type=hidden]),select,textarea');
    first?.focus();
    return () => { if (opener && opener.isConnected) opener.focus(); };
  }, []);
  return (
    <dialog ref={ref} aria-labelledby="dlgTitle" onCancel={e => { e.preventDefault(); onClose(); }}>
      <div className="mod">{wide && <span className="drill" hidden />}{children}</div>
    </dialog>
  );
}

const Err = ({ msg }: { msg: string }) => (msg ? <p className="errmsg" role="alert"><Icon n="warn" size={16} /> {msg}</p> : null);

export function dueOptions(now: number): [number | '', string][] {
  const d = dayOf(now), h = now % 1440;
  const o: [number | '', string][] = [[now + 60, tr('due.h1')], [now + 120, tr('due.h2')]];
  if (h < 18 * 60) o.push([d * 1440 + 18 * 60, tr('due.today18')]);
  o.push([(d + 1) * 1440 + 9 * 60, tr('due.tom9')], ['', tr('due.none')]);
  return o;
}

function DueSelect({ t, pick }: { t: number; pick?: number }) {
  const p = pick ?? ((t % 1440) < 16 * 60 ? 2 : 1);
  const opts = dueOptions(t);
  return (
    <Select label={tr('due.label')} name="due" defaultValue={String(opts[Math.min(p, opts.length - 1)][0])}>
      {opts.map(([v, l]) => <option key={String(v) + l} value={String(v)}>{l}{v !== '' ? ` (${when(+v)})` : ''}</option>)}
    </Select>
  );
}

function WhoBoxes({ meta, pre }: { meta: Meta; pre: string[] }) {
  return (
    <fieldset className="whoset"><legend className="muted small">{tr('who')}</legend>
      {Object.keys(meta.assign).map(k => <label className="ck" key={k}><input type="checkbox" name="a" value={k} defaultChecked={pre.includes(k)} /> {i18n.t(`common.teams.${k}.name`)}</label>)}
    </fieldset>
  );
}

type Submit = (fd: FormData) => Promise<string | void> | string | void; // return an error message to keep the dialog open

function FormDialog({ title, children, ok, onClose, onSubmit }: { title: ReactNode; children: ReactNode; ok: string; onClose: () => void; onSubmit: Submit }) {
  const [err, setErr] = useState('');
  return (
    <Dialog onClose={onClose}>
      <form onSubmit={async e => { e.preventDefault(); const m = await onSubmit(new FormData(e.currentTarget)); if (m) setErr(m); else onClose(); }} style={{ display: 'contents' }}>
        <h3 id="dlgTitle">{title}</h3>
        {children}
        <Err msg={err} />
        <div className="row"><button className="btn" type="button" onClick={onClose}>{i18n.t('common.cancel')}</button><button className="btn pri" type="submit">{ok}</button></div>
      </form>
    </Dialog>
  );
}

export function ApproveDialog({ c, t, meta, onClose, onSubmit }: { c: Card; t: number; meta: Meta; onClose: () => void; onSubmit: (b: { assign: string[]; due: number | null; note: string }) => Promise<string | void> }) {
  const early = c.tier === 'prevent' && c.trig != null;
  const trig = c.trig ?? t;
  const before = Math.max(t + 30, trig - 60);
  // The card's own team is pre-selected (UX fix 1); "Change" opens the full list.
  const [changing, setChanging] = useState(false);
  const names = c.assign.map(a => (meta.assign[a] ? i18n.t(`common.teams.${a}.short`) : a));
  const to = list(names);
  const remind = c.sev === 'remind';   // reminders: a follow-up, not an approval
  const ok = early ? (changing ? tr('ap.early') : tr('ap.earlyFor', { to })) : remind ? (changing ? tr('ap.follow') : tr('ap.followTo', { to })) : (changing ? tr('ap.send') : tr('ap.sendTo', { to }));
  return (
    <FormDialog title={<>{early ? tr('ap.prevent') : remind ? tr('ap.followTitle') : tr('ap.title')} · {c.rule}</>} ok={ok} onClose={onClose}
      onSubmit={fd => {
        const assign = fd.getAll('a') as string[];
        if (!assign.length) return tr('err.tick');
        const due = fd.get('due') as string;
        return onSubmit({ assign, due: due ? +due : null, note: ((fd.get('note') as string) || '').trim() });
      }}>
      {early && <p className="small muted" style={{ margin: 0 }}>{trig >= (dayOf(t) + 1) * 1440 ? tr('ap.fireMid') : tr('ap.fireAt', { hm: hhmm(trig) })}</p>}
      <p className="muted" style={{ margin: 0 }}>{c.title}</p>
      <div><b>{tr('ap.task')}</b> {c.action}</div>
      {changing ? <WhoBoxes meta={meta} pre={c.assign} /> : (
        <div>{tr('ap.sendToLab')} <b>{to}</b> · <button type="button" className="lnk" onClick={() => setChanging(true)}>{tr('ap.change')}</button>
          {c.assign.map(a => <input key={a} type="hidden" name="a" value={a} />)}</div>
      )}
      {early ? (
        <Select label={tr('due.label')} name="due" defaultValue={String(before)}>
          <option value={String(before)}>{tr('ap.before', { when: when(before) })}</option>
          <option value={String(trig)}>{tr('ap.atFire', { when: when(trig) })}</option>
        </Select>
      ) : <DueSelect t={t} pick={c.rule === 'IN-01' ? 0 : undefined} />}
      <label className="small muted">{tr('note')}<textarea name="note" rows={2} /></label>
      <div className="muted small">{tr('ap.check', { done: c.done })} · {tr('ap.records', { count: c.nIds, n: fmt(c.nIds) })}</div>
    </FormDialog>
  );
}

const DISMISS = ['Already handled outside the twin', 'Data issue, not a real problem', 'Not a priority today', 'Other'];

export function DismissDialog({ c, onClose, onSubmit }: { c: Card; onClose: () => void; onSubmit: (reason: string, details: string) => Promise<string | void> }) {
  return (
    <FormDialog title={<>{c.sev === 'remind' ? i18n.t('common.card.markKnown') : i18n.t('common.card.dismiss')} · {c.rule}</>} ok={c.sev === 'remind' ? tr('dm.okKnown') : tr('dm.ok')} onClose={onClose}
      onSubmit={fd => {
        const r = fd.get('r') as string, d = ((fd.get('d') as string) || '').trim();
        if (r === 'Other' && !d) return tr('err.why');
        return onSubmit(r, d);
      }}>
      <p className="muted" style={{ margin: 0 }}>{c.title}</p>
      <Select label={tr('dm.reason')} name="r">
        {/* the value stays in English: it is stored with the decision */}
        {DISMISS.map((v, i) => <option key={v} value={v}>{tr(`dm.r${i}`)}</option>)}
      </Select>
      <label className="small muted">{i18n.t('common.details')}<textarea name="d" rows={2} /></label>
    </FormDialog>
  );
}

// init: a task started from somewhere else (Trends insight cards, UX fix 13) arrives filled in; the person can still edit it
export type TaskInit = { title?: string; assign?: string[]; note?: string };

export function NewTaskDialog({ t, role, meta, onClose, onSubmit, init }: { t: number; role: string; meta: Meta; onClose: () => void; onSubmit: (b: { title: string; assign: string[]; due: number | null; note: string; link: string }) => Promise<string | void>; init?: TaskInit }) {
  const pre = init?.assign ?? (role === 'plan' ? ['plan'] : role === 'mgr' ? ['mgr'] : role === 'dq' ? ['dq'] : [role, 'floor']);
  return (
    <FormDialog title={tr('nt.title')} ok={tr('nt.ok')} onClose={onClose}
      onSubmit={fd => {
        const title = ((fd.get('title') as string) || '').trim(), assign = fd.getAll('a') as string[];
        if (!title) return tr('err.what');
        if (!assign.length) return tr('err.tick');
        const due = fd.get('due') as string;
        return onSubmit({ title, assign, due: due ? +due : null, note: ((fd.get('note') as string) || '').trim(), link: ((fd.get('link') as string) || '').trim() });
      }}>
      <p className="muted small" style={{ margin: 0 }}>{tr('nt.intro')}</p>
      <label className="small muted">{tr('nt.what')}<input className="field" name="title" maxLength={120} placeholder={tr('nt.whatPh')} defaultValue={init?.title} /></label>
      <WhoBoxes meta={meta} pre={pre} />
      <DueSelect t={t} />
      <label className="small muted">{tr('note')}<textarea name="note" rows={2} defaultValue={init?.note} /></label>
      <label className="small muted">{tr('nt.link')}<input className="field" name="link" maxLength={40} placeholder={tr('nt.linkPh')} /></label>
    </FormDialog>
  );
}

export function EarlierDialog({ t: now, at, T0, onClose, onGo }: { t: number; at: number | null; T0: number; onClose: () => void; onGo: (t: number) => void }) {
  const d0 = dayOf(T0), d1 = dayOf(now), cur = at == null ? now : at;
  return (
    <FormDialog title={tr('ea.title')} ok={tr('ea.ok')} onClose={onClose}
      onSubmit={fd => {
        const v = +(fd.get('d') as string) * 1440 + +(fd.get('h') as string) * 60;
        if (v > now) return tr('err.before');
        onGo(v);
      }}>
      <p className="muted" style={{ margin: 0 }}>{tr('ea.intro')}</p>
      <div style={{ display: 'flex', gap: 10 }}>
        <Select label={tr('ea.day')} wrap="fld-grow" name="d" defaultValue={String(dayOf(cur))}>
          {Array.from({ length: d1 - d0 + 1 }, (_, k) => d0 + k).map(d => <option key={d} value={d}>{dayLabel(d)}</option>)}</Select>
        <Select label={tr('ea.hour')} wrap="fld-grow" name="h" defaultValue={String(Math.floor((cur % 1440) / 60))}>
          {Array.from({ length: 24 }, (_, h) => <option key={h} value={h}>{String(h).padStart(2, '0')}:00</option>)}</Select>
      </div>
    </FormDialog>
  );
}

export function RangeDialog({ meta, tlPast, tlNext, onClose, onApply }: { meta: Meta; tlPast: string; tlNext: string; onClose: () => void; onApply: (p: string, n: string) => void }) {
  const grp = (name: string, legend: string, opts: Record<string, string>, cur: string) => (
    <fieldset className="whoset"><legend className="muted small">{legend}</legend>
      {Object.entries(opts).map(([k, l]) => <label className="ck" key={k}><input type="radio" name={name} value={k} defaultChecked={k === cur} /> {i18n.t(`nav.tlRange.${name}.${k}`, { defaultValue: l })}</label>)}
    </fieldset>
  );
  return (
    <FormDialog title={tr('rg.title')} ok={tr('rg.ok')} onClose={onClose} onSubmit={fd => onApply(fd.get('p') as string, fd.get('n') as string)}>
      <p className="muted small" style={{ margin: 0 }}>{tr('rg.intro')}</p>
      {grp('p', tr('rg.back'), meta.tlPast, tlPast)}
      {grp('n', tr('rg.ahead'), meta.tlNext, tlNext)}
    </FormDialog>
  );
}

export function OrderDialog({ o, onClose, onTrace }: { o: OrderDetail; onClose: () => void; onTrace: (c: string) => void }) {
  const tag = o.stK === 'past' ? 'act' : o.stK === 'due' ? 'soon' : o.stK === 'handed' ? 'ok' : 'info';   // UX fix 16b: by code, the text is translated
  return (
    <Dialog onClose={onClose} wide>
      <h3 id="dlgTitle" className="drill">{tr('od.title', { key: o.key })}</h3>
      <div className="chips"><span className={`tag st-${tag}`}>{o.state}</span><span className="chip">{o.dn}</span><span className="chip">{o.lane}</span></div>
      <dl className="kv"><dt>{tr('od.created')}</dt><dd className="num">{o.created}</dd><dt>{i18n.t('common.glossary.planned.w')}</dt><dd>{o.planned}</dd><dt>{tr('od.packed')}</dt><dd className="num">{o.packed}</dd><dt>{tr('od.handed')}</dt><dd className="num">{o.handed}</dd></dl>
      <div className="tbl-wrap" style={{ maxHeight: 300, overflow: 'auto' }}><table><thead><tr><th>{tr('od.line')}</th><th>SKU</th><th className="r">{tr('od.qty')}</th><th>{tr('od.carton')}</th></tr></thead>
        <tbody>{o.lines.map((r, i) => <tr key={i}><td className="num">{r.line}</td><td className="num">{r.sku}</td><td className="r num">{r.qty}</td>
          <td className="num">{r.carton}{r.milk && <> <button type="button" className="lnk" onClick={() => onTrace(r.carton)}>{tr('od.trace')}</button></>}</td></tr>)}</tbody></table></div>
      <p className="muted small" style={{ margin: 0 }}>{o.foot}</p>
      <div className="row"><button className="btn pri" type="button" onClick={onClose}>{i18n.t('common.close')}</button></div>
    </Dialog>
  );
}

export function AsnDialog({ a, onClose }: { a: AsnDetail; onClose: () => void }) {
  return (
    <Dialog onClose={onClose} wide>
      <h3 id="dlgTitle" className="drill">ASN {a.asn}{a.ref ? ' · ' + tr('asn.shipment', { ref: a.ref }) : ''}</h3>
      <div className="chips"><span className="chip">{a.type}</span>{a.hv && <span className="tag st-info">{tr('asn.hv')}</span>}
        {a.got ? <span className={`tag ${a.bad ? 'st-act' : 'st-ok'}`}>{a.bad ? tr('asn.differ', { count: a.bad, n: fmt(a.bad) }) : tr('asn.allMatch')}</span> : <span className="tag st-soon">{tr('asn.notYet')}</span>}</div>
      <dl className="kv"><dt>{tr('asn.docked')}</dt><dd className="num">{a.docked}</dd><dt>{tr('asn.received')}</dt><dd className="num">{a.received}</dd></dl>
      <div className="tbl-wrap" style={{ maxHeight: 300, overflow: 'auto' }}><table><thead><tr><th>{tr('od.line')}</th><th>SKU</th><th>{tr('asn.packing')}</th><th className="r">{tr('asn.expected')}</th><th className="r">{tr('asn.received')}</th><th>{tr('asn.match')}</th><th>{tr('asn.zone')}</th></tr></thead>
        <tbody>{a.lines.map((r, i) => <tr key={i}><td className="num">{r.line}</td><td className="num">{r.sku}</td><td>{r.pack}</td><td className="r num">{r.exp}</td><td className="r num">{r.rcv}</td>
          <td>{r.match == null ? <span className="muted">—</span> : r.match ? <span className="ico-lab"><StatusIcon s="ok" /> {tr('asn.matchLow')}</span> : <b className="ico-lab" style={{ color: 'var(--late)' }}><StatusIcon s="action" /> {tr('asn.differs')}</b>}</td><td>{r.zone}</td></tr>)}</tbody></table></div>
      <p className="muted small" style={{ margin: 0 }}>{tr('asn.foot')}</p>
      <div className="row"><button className="btn pri" type="button" onClick={onClose}>{i18n.t('common.close')}</button></div>
    </Dialog>
  );
}
