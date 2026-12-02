import { useEffect, useRef, useState } from 'react';
import { useApp } from '../ctx';
import { api } from '../api';
import { SvgBars } from '../components/charts';
import { JOB } from '../components/common';

// UX fix 7 (redesign). One number drives the page: every control (typed box, slider, preset buttons) sends its value
// to the backend, which parses and clamps it; the page then shows only that one response, so the sentence, chart, sum,
// Details and table always agree. Older responses that arrive late are dropped.
const PRESETS = [-20, -10, 10, 20, 50];

// I8: earlier handover. The backend sends every step; the slider only picks which one to show.
function Handover({ h }: { h: any }) {
  const [mode, setMode] = useState(0);
  const [at, setAt] = useState<number[]>(h.modes.map((m: any) => m.start));
  const m = h.modes[mode], s = m.steps[at[mode]];
  const pick = (i: number) => setAt(a => a.map((v, k) => (k === mode ? i : v)));
  const rows = m.chart.rows.map((r: any) => ({ ...r, hl: r.h === s.h }));
  return (
    <>
      <div className="head" style={{ marginTop: 28 }}><div><h2>Looking back: earlier handover</h2><p className="sub">If this week’s orders had been handed to the forwarder sooner, how many late ones would have been on time? {h.n} orders planned 17–23 Aug, whole week. It does not follow the replay time.</p></div>
        <span className="chip">What happened: <b>{h.late0} late ({h.share0})</b></span></div>
      <div className="wi" style={{ marginBottom: 20 }}>
        <section className="panel">
          <div className="chips" role="group" aria-label="Type of change">
            {h.modes.map((x: any, i: number) => <button key={x.key} type="button" className={`btn sm${i === mode ? ' pri' : ''}`} aria-pressed={i === mode} onClick={() => setMode(i)}>{x.label}</button>)}
          </div>
          <p aria-live="polite" style={{ fontSize: 'var(--fs-lg)', lineHeight: 1.4, margin: '14px 0' }}><b>{s.answer}</b></p>
          <label htmlFor="ho-slider" className="muted small">{m.slider}: <b className="num" style={{ color: 'var(--ink)' }}>{s.hText}</b></label>
          <input id="ho-slider" type="range" min={0} max={m.steps.length - 1} step={1} value={at[mode]} aria-valuetext={s.hText} onChange={e => pick(+e.target.value)} />
          <div className="muted small" style={{ display: 'flex', justifyContent: 'space-between', marginTop: 4 }}><span>{m.steps[0].hText}</span><span>{m.steps[m.steps.length - 1].hText}</span></div>
          <div className="tbl-wrap" style={{ marginTop: 12 }}><table><thead><tr><th>Order type</th><th className="r">Orders</th><th className="r">Late</th><th className="r">Late in scenario</th></tr></thead>
            <tbody>{s.dn.map((r: any) => <tr key={r.name}><td>{r.name}</td><td className="r num">{r.orders}</td><td className="r num">{r.late0}</td><td className="r num"><b>{r.late}</b></td></tr>)}
              <tr><td><b>All</b></td><td className="r num"><b>{h.n}</b></td><td className="r num"><b>{h.late0}</b></td><td className="r num"><b>{s.late}</b></td></tr></tbody></table></div>
          <p className="muted small" style={{ margin: '10px 0 0' }}>{s.moved} of {h.n} orders move earlier in this scenario, including orders that were already on time.</p>
        </section>
        <section className="panel"><h2>Late orders by {m.label.toLowerCase()}</h2>
          <SvgBars spec={{ ...m.chart, rows }} />
          {h.facts.map((f: string) => <p key={f} className="small" style={{ margin: '8px 0 0' }}>{f}</p>)}
          <p className="muted small" style={{ margin: '10px 0 0' }}>A look back at what was recorded, not a forecast and not a plan. An order is never moved before it was created and fully packed. Pickup times, trucks, docks and people are not modelled, so it does not show that an earlier handover was possible. “Ready” is a scan time, not proof that the goods were standing idle.</p>
        </section>
      </div>
    </>
  );
}

export default function WhatIf() {
  const { frame, ui, set } = useApp();
  const [d, setD] = useState<any>(frame.data);
  const [draft, setDraft] = useState<string>(frame.data.pct);   // the % box while someone is typing
  const [slide, setSlide] = useState<number | null>(null);      // the slider while it is being dragged
  const seq = useRef(0), tm = useRef<number | undefined>(undefined), cur = useRef<number>(ui.wi);
  const apply = (raw: string | number, picked = true) => {   // picked: the user chose it, so the page reopens on it
    window.clearTimeout(tm.current);
    const n = ++seq.current;
    api.whatif(raw, cur.current).then(r => {
      if (n !== seq.current) return;                              // a newer value was asked for meanwhile
      cur.current = r.wi; setD(r); setDraft(r.pct); setSlide(null); set(picked ? { wi: r.wi, wiPicked: true } : { wi: r.wi });
    }).catch(() => setDraft(d.pct));
  };
  // On opening, and whenever the frame changes (for example a new cost on Settings): fetch the answer for the current value
  useEffect(() => { apply(cur.current, false); }, [frame.data]);   // eslint-disable-line react-hooks/exhaustive-deps
  const drag = (v: number) => { setSlide(v); window.clearTimeout(tm.current); tm.current = window.setTimeout(() => apply(v), 120); };
  return (
    <>
      <div className="head"><div><h1>What-if: volume vs people</h1><p className="sub"><b>{JOB.whatif}</b> If volume changes, how many people would the warehouse need, with each person handling the same work as today?</p></div>
        <span className="chip">Today: <b>{d.staff} people</b></span></div>
      <div className="wi">
        <section className="panel" aria-live="polite">
          <p className="wi-sentence">
            <label htmlFor="wi-pct">{d.before}</label>{' '}
            <input id="wi-pct" type="text" inputMode="text" value={draft} aria-describedby="wi-range"
              onChange={e => setDraft(e.target.value)} onBlur={e => e.currentTarget.value !== d.pct && apply(e.currentTarget.value)}
              onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); apply(e.currentTarget.value); } if (e.key === 'Escape') setDraft(d.pct); }} />
            {d.after}
          </p>
          <input type="range" min={-30} max={60} step={5} value={slide ?? d.wi} list="wiTicks" aria-label="Volume change in percent" onChange={e => drag(+e.target.value)} />
          <datalist id="wiTicks"><option value="-30" /><option value="0" /><option value="30" /><option value="60" /></datalist>
          <div id="wi-range" className="muted small" style={{ display: 'flex', justifyContent: 'space-between', marginTop: 4 }}><span>−30%</span><span>0</span><span>+30%</span><span>+60%</span></div>
          <div className="chips" style={{ marginTop: 10 }}>
            {PRESETS.map(v => <button key={v} type="button" className="btn sm" aria-pressed={d.wi === v} onClick={() => apply(v)}>{v > 0 ? `+${v}` : `−${-v}`}%</button>)}
            <button type="button" className="btn sm" onClick={() => apply(0)}>Reset</button>
          </div>
          <div className="wi-details">
            <h2 style={{ fontSize: 'var(--fs-md)', margin: '0 0 4px' }}>Details</h2>
            <p className="num">{d.speed}</p>
            <p className="num">{d.cost}</p>
            <p className="muted">{d.prodText}. Change the cost and the days on Settings.</p>
          </div>
        </section>
        <section className="panel"><h2>People needed each day</h2>
          <div className="wi-key" aria-hidden="true">
            <span><i style={{ background: 'color-mix(in srgb, var(--bar) 28%, transparent)' }} />{d.legend.base}</span>
            <span><i style={{ background: 'var(--bar)' }} />{d.legend.now}</span>
            <span><i style={{ background: 'var(--due)' }} />More than today’s {d.staff}</span>
            <span>Weekend muted: far less work</span>
          </div>
          <SvgBars spec={d.chart} />
          <p className="wi-sum num">{d.sum}</p>
          <details className="others" style={{ marginTop: 10 }}><summary>View as table</summary>
            <div className="tbl-wrap" style={{ marginTop: 8 }}><table><thead><tr><th>Day</th><th className="r">Lines today</th><th className="r">{d.linesHead}</th><th className="r">People today’s volume</th><th className="r">{d.peopleHead}</th><th>vs {d.staff}</th></tr></thead>
              <tbody>{d.table.map((r: any) => <tr key={r.day} className={r.weekend ? 'wkend' : ''}><td>{r.day}</td><td className="r num">{r.lines}</td><td className="r num">{r.linesX}</td><td className="r num">{r.people0}</td><td className="r num"><b>{r.people}</b></td><td style={{ color: r.over && !r.weekend ? 'var(--due)' : 'inherit' }}>{r.gap}</td></tr>)}</tbody></table></div></details>
        </section>
      </div>
      {frame.data.handover && <Handover h={frame.data.handover} />}
      <section className="panel"><h2>How it is worked out</h2><p className="muted" style={{ margin: 0 }}>People needed = lines that day × (1 + change) ÷ lines per person, rounded up. Lines per person = this week’s average lines a day ÷ today’s 20 people, on weekdays unless Settings says all 7 days, so at 0% a typical weekday needs today’s 20. Assumptions to confirm with the client: the 20 people cover inbound and outbound together, each person handles the same number of lines however busy it gets, and the cost per extra person-day. A prototype on one week of data.</p></section>
    </>
  );
}
