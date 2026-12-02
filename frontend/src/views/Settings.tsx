import { useState } from 'react';
import { clampFont, FONT_SCALE, useApp } from '../ctx';
import { IDLE_CHOICES } from '../components/DisplayMode';
import { Select } from '../components/Select';
import { CheckMenu, JOB } from '../components/common';
import { AssistantSettings } from '../components/Assistant';
import i18n, { IN_REVIEW, LANGS } from '../i18n';

const ts = (k: string, o?: Record<string, unknown>) => i18n.t(`settings.${k}`, o ?? {}) as string;

type TeamRow = { rule: string; lab: string; def: string[]; defText: string; now: string[]; nowText: string; changed: boolean };

export default function Settings() {
  const { frame, saveCfg, resetCfg } = useApp();
  const d = frame.data;
  return (
    <>
      <div className="head"><div><h1>{i18n.t('nav.views.settings')}</h1><p className="sub"><b>{JOB.settings}</b></p></div></div>
      <DisplayPanel />
      <AssistantSettings />
      <section className="panel">
        <h2>{ts('limits')}</h2>
        <p className="sec-sub">{d.can ? ts('canChange') : ts('onlyMgr')}</p>
        <form key={frame.version} onSubmit={e => {
          e.preventDefault();
          const fd = new FormData(e.currentTarget), v: Record<string, number> = {};
          for (const r of d.rows) v[r.k] = Number(fd.get(r.k));
          saveCfg(v);
        }}>
          <div className="tbl-wrap"><table><thead><tr><th>{i18n.t('rules.limit')}</th><th>{ts('usedBy')}</th><th className="r">{ts('value')}</th><th>{ts('default')}</th></tr></thead>
            <tbody>{d.rows.map((r: any) => (
              <tr key={r.k}><td><label htmlFor={`cfg_${r.k}`}>{ts(`cfg.${r.k}.lab`, { defaultValue: r.lab })}</label></td><td><span className="rid">{ts(`cfg.${r.k}.rule`, { defaultValue: r.rule })}</span></td>
                <td className="r">{r.opts
                  ? <Select id={`cfg_${r.k}`} name={r.k} defaultValue={r.value} disabled={!d.can}>{r.opts.map(([v, lab]: [number, string]) => <option key={v} value={v}>{lab}</option>)}</Select>
                  : <><input className="ctl" id={`cfg_${r.k}`} name={r.k} type="number" min={r.min} max={r.max} step={r.step} defaultValue={r.value} disabled={!d.can} style={{ width: 96 }} /> <span className="muted small">{ts(`cfg.${r.k}.unit`, { defaultValue: r.unit })}</span></>}</td>
                <td className="muted num">{r.def}{r.changed && <> · <b style={{ color: 'var(--due)' }}>{ts('changed')}</b></>}</td></tr>
            ))}</tbody></table></div>
          {d.can && <div className="row" style={{ marginTop: 14, display: 'flex', gap: 10 }}><button className="btn pri" type="submit">{ts('saveLimits')}</button><button className="btn" type="button" onClick={resetCfg}>{ts('defaults')}</button></div>}
        </form>
        <p className="muted small" style={{ margin: '12px 0 0' }}>{ts('defaultsNote')}</p>
      </section>
      <TeamsPanel key={`teams-${frame.version}`} rows={d.teams} opts={d.teamOpts} can={d.can} onSave={team => saveCfg({ team })} />
    </>
  );
}

// Section 1: per-browser view settings (anyone can change them; saved in this browser only)
function DisplayPanel() {
  const { ui, set } = useApp();
  const dark = ui.theme === 'dark';
  const size = clampFont(ui.fontScale);
  return (
    <section className="panel">
      <h2>{ts('display')}</h2>
      <p className="sec-sub">{ts('displaySub')}</p>
      <div className="disp">
        {/* UX fix 16: language, for every role; switches at once, saved in this browser with the other display settings */}
        <div className="disp-row"><span className="disp-lab" id="disp-lang">{ts('language')}</span>
          <div className="seg" role="radiogroup" aria-labelledby="disp-lang">
            {LANGS.map(([k, n]) => <button key={k} type="button" role="radio" lang={k === 'zh' ? 'zh-CN' : 'en'} aria-checked={(ui.lang || 'en') === k} onClick={() => set({ lang: k })}>{n}</button>)}
          </div>
          {IN_REVIEW.includes(ui.lang || 'en') && <span className="tag st-info">{ts('inReview')}</span>}</div>
        <div className="disp-row"><span className="disp-lab" id="disp-theme">{ts('theme')}</span>
          <div className="seg" role="radiogroup" aria-labelledby="disp-theme">
            <button type="button" role="radio" aria-checked={!dark} onClick={() => set({ theme: 'light' })}>{i18n.t('nav.proto.light')}</button>
            <button type="button" role="radio" aria-checked={dark} onClick={() => set({ theme: 'dark' })}>{i18n.t('nav.proto.dark')}</button>
          </div></div>
        <div className="disp-row"><label className="disp-lab" htmlFor="disp-size">{ts('textSize')}</label>
          <div className="disp-size"><span className="muted small" aria-hidden="true">{FONT_SCALE.min}%</span>
            <input id="disp-size" type="range" min={FONT_SCALE.min} max={FONT_SCALE.max} step={FONT_SCALE.step} value={size}
              aria-valuetext={`${size}%`} onChange={e => set({ fontScale: clampFont(e.target.value) })} />
            <span className="muted small" aria-hidden="true">{FONT_SCALE.max}%</span>
            <b className="num" aria-live="polite">{size}%</b>
            <button type="button" className="btn sm" disabled={size === FONT_SCALE.min} onClick={() => set({ fontScale: FONT_SCALE.min })}>{ts('reset')}</button>
          </div></div>
        {/* UX fix 5b: Dashboard as the idle screen (every role; this browser only) */}
        <div className="disp-row"><span className="disp-lab" id="disp-idle">{ts('idle')}</span>
          <div className="seg" role="radiogroup" aria-labelledby="disp-idle">
            <button type="button" role="radio" aria-checked={ui.idleOn !== false} onClick={() => set({ idleOn: true })}>{ts('on')}</button>
            <button type="button" role="radio" aria-checked={ui.idleOn === false} onClick={() => set({ idleOn: false })}>{ts('off')}</button>
          </div></div>
        <div className="disp-row"><label className="disp-lab" htmlFor="disp-after">{ts('after')}</label>
          <div className="disp-size"><Select id="disp-after" value={IDLE_CHOICES.includes(ui.idleMin) ? ui.idleMin : 2} disabled={ui.idleOn === false}
            onChange={e => set({ idleMin: Number(e.target.value) })}>
            {IDLE_CHOICES.map(m => <option key={m} value={m}>{ts('minutes', { count: m, n: m })}</option>)}</Select>
            <span className="muted small">{ts('idleNote')}</span></div></div>
      </div>
    </section>
  );
}

// Section 3
function TeamsPanel({ rows, opts, can, onSave }: { rows: TeamRow[]; opts: [string, string, string][]; can: boolean; onSave: (team: Record<string, string[]>) => void }) {
  const [pick, setPick] = useState<Record<string, string[]>>(() => Object.fromEntries(rows.map(r => [r.rule, r.now])));
  return (
    <section className="panel">
      <h2>{ts('teams')}</h2>
      <p className="sec-sub">{can ? ts('teamsCan') : ts('teamsOnlyMgr')}</p>
      <div className="tbl-wrap"><table><thead><tr><th>{i18n.t('checks.rule')}</th><th>{ts('watches')}</th><th>{ts('goesTo')}</th><th>{ts('default')}</th></tr></thead>
        <tbody>{rows.map(r => (
          <tr key={r.rule}><td><span className="rid">{r.rule}</span></td><td>{r.lab}</td>
            <td>{can ? <CheckMenu label={ts('ruleGoesTo', { rule: r.rule })} opts={opts.map(([k]) => [k, i18n.t(`common.teams.${k}.name`), i18n.t(`common.teams.${k}.short`)] as [string, string, string])} value={pick[r.rule]} onChange={v => setPick(p => ({ ...p, [r.rule]: v }))} /> : r.nowText}</td>
            <td className="muted">{r.defText}{r.changed && <> · <b style={{ color: 'var(--due)' }}>{ts('changed')}</b></>}</td></tr>
        ))}</tbody></table></div>
      {can && <div className="row" style={{ marginTop: 14, display: 'flex', gap: 10 }}><button className="btn pri" type="button" onClick={() => onSave(pick)}>{ts('saveTeams')}</button></div>}
    </section>
  );
}
