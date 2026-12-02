import { useState } from 'react';
import { clampFont, FONT_SCALE, useApp } from '../ctx';
import { IDLE_CHOICES } from '../components/DisplayMode';
import { Select } from '../components/Select';
import { CheckMenu, JOB } from '../components/common';
import { AssistantSettings } from '../components/Assistant';

type TeamRow = { rule: string; lab: string; def: string[]; defText: string; now: string[]; nowText: string; changed: boolean };

export default function Settings() {
  const { frame, saveCfg, resetCfg } = useApp();
  const d = frame.data;
  return (
    <>
      <div className="head"><div><h1>Settings</h1><p className="sub"><b>{JOB.settings}</b></p></div></div>
      <DisplayPanel />
      <AssistantSettings />
      <section className="panel">
        <h2>Alert limits</h2>
        <p className="sec-sub">{d.can ? 'You can change them; each change is logged and the cards update at once.' : 'Only the operations manager can change these. You can see what each one does.'}</p>
        <form key={frame.version} onSubmit={e => {
          e.preventDefault();
          const fd = new FormData(e.currentTarget), v: Record<string, number> = {};
          for (const r of d.rows) v[r.k] = Number(fd.get(r.k));
          saveCfg(v);
        }}>
          <div className="tbl-wrap"><table><thead><tr><th>Limit</th><th>Used by</th><th className="r">Value</th><th>Default</th></tr></thead>
            <tbody>{d.rows.map((r: any) => (
              <tr key={r.k}><td><label htmlFor={`cfg_${r.k}`}>{r.lab}</label></td><td><span className="rid">{r.rule}</span></td>
                <td className="r">{r.opts
                  ? <Select id={`cfg_${r.k}`} name={r.k} defaultValue={r.value} disabled={!d.can}>{r.opts.map(([v, lab]: [number, string]) => <option key={v} value={v}>{lab}</option>)}</Select>
                  : <><input className="ctl" id={`cfg_${r.k}`} name={r.k} type="number" min={r.min} max={r.max} step={r.step} defaultValue={r.value} disabled={!d.can} style={{ width: 96 }} /> <span className="muted small">{r.unit}</span></>}</td>
                <td className="muted num">{r.def}{r.changed && <> · <b style={{ color: 'var(--due)' }}>changed</b></>}</td></tr>
            ))}</tbody></table></div>
          {d.can && <div className="row" style={{ marginTop: 14, display: 'flex', gap: 10 }}><button className="btn pri" type="submit">Save limits</button><button className="btn" type="button" onClick={resetCfg}>Back to defaults</button></div>}
        </form>
        <p className="muted small" style={{ margin: '12px 0 0' }}>Defaults are our proposals from one week of data (appendix A4–A5). Targets are for the client to confirm.</p>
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
      <h2>Display</h2>
      <p className="sec-sub">Saved in this browser only. Anyone can change these.</p>
      <div className="disp">
        <div className="disp-row"><span className="disp-lab" id="disp-theme">Theme</span>
          <div className="seg" role="radiogroup" aria-labelledby="disp-theme">
            <button type="button" role="radio" aria-checked={!dark} onClick={() => set({ theme: 'light' })}>Light mode</button>
            <button type="button" role="radio" aria-checked={dark} onClick={() => set({ theme: 'dark' })}>Dark mode</button>
          </div></div>
        <div className="disp-row"><label className="disp-lab" htmlFor="disp-size">Text size</label>
          <div className="disp-size"><span className="muted small" aria-hidden="true">{FONT_SCALE.min}%</span>
            <input id="disp-size" type="range" min={FONT_SCALE.min} max={FONT_SCALE.max} step={FONT_SCALE.step} value={size}
              aria-valuetext={`${size}%`} onChange={e => set({ fontScale: clampFont(e.target.value) })} />
            <span className="muted small" aria-hidden="true">{FONT_SCALE.max}%</span>
            <b className="num" aria-live="polite">{size}%</b>
            <button type="button" className="btn sm" disabled={size === FONT_SCALE.min} onClick={() => set({ fontScale: FONT_SCALE.min })}>Reset</button>
          </div></div>
        {/* UX fix 5b: Dashboard as the idle screen (every role; this browser only) */}
        <div className="disp-row"><span className="disp-lab" id="disp-idle">Show the Dashboard when idle</span>
          <div className="seg" role="radiogroup" aria-labelledby="disp-idle">
            <button type="button" role="radio" aria-checked={ui.idleOn !== false} onClick={() => set({ idleOn: true })}>On</button>
            <button type="button" role="radio" aria-checked={ui.idleOn === false} onClick={() => set({ idleOn: false })}>Off</button>
          </div></div>
        <div className="disp-row"><label className="disp-lab" htmlFor="disp-after">After</label>
          <div className="disp-size"><Select id="disp-after" value={IDLE_CHOICES.includes(ui.idleMin) ? ui.idleMin : 2} disabled={ui.idleOn === false}
            onChange={e => set({ idleMin: Number(e.target.value) })}>
            {IDLE_CHOICES.map(m => <option key={m} value={m}>{m} minute{m > 1 ? 's' : ''}</option>)}</Select>
            <span className="muted small">with no mouse, key, scroll or touch, the Dashboard fills the window until someone moves the mouse or presses a key.</span></div></div>
      </div>
    </section>
  );
}

// Section 3
function TeamsPanel({ rows, opts, can, onSave }: { rows: TeamRow[]; opts: [string, string, string][]; can: boolean; onSave: (team: Record<string, string[]>) => void }) {
  const [pick, setPick] = useState<Record<string, string[]>>(() => Object.fromEntries(rows.map(r => [r.rule, r.now])));
  return (
    <section className="panel">
      <h2>Who each rule’s tasks go to</h2>
      <p className="sec-sub">{can ? 'The teams ticked here are pre-selected when someone approves a card. A team is ticked off by its supervisor.' : 'Only the operations manager can change who each rule’s tasks go to.'}</p>
      <div className="tbl-wrap"><table><thead><tr><th>Rule</th><th>What it watches</th><th>Goes to</th><th>Default</th></tr></thead>
        <tbody>{rows.map(r => (
          <tr key={r.rule}><td><span className="rid">{r.rule}</span></td><td>{r.lab}</td>
            <td>{can ? <CheckMenu label={`${r.rule} goes to`} opts={opts} value={pick[r.rule]} onChange={v => setPick(p => ({ ...p, [r.rule]: v }))} /> : r.nowText}</td>
            <td className="muted">{r.defText}{r.changed && <> · <b style={{ color: 'var(--due)' }}>changed</b></>}</td></tr>
        ))}</tbody></table></div>
      {can && <div className="row" style={{ marginTop: 14, display: 'flex', gap: 10 }}><button className="btn pri" type="button" onClick={() => onSave(pick)}>Save teams</button></div>}
    </section>
  );
}
