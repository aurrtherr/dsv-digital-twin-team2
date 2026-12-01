import { useApp } from '../ctx';
import { BulletGraph, FlowChart } from '../components/charts';
import { Icon, StatusIcon, type StatusName } from '../components/common';
import type { Dashboard as D, Status } from '../types';

// Home · Dashboard (UX fix 5): one screen per role for looking, not acting. KPI strip, main chart, where it is stuck,
// pipeline, and the top 3 items from Priorities as links. Every element opens its detail. Layout only: the numbers,
// statuses and words come from backend/app/screens/dashboard.py.
// Colour rule: grey and navy by default; red / amber only for values outside their limit, always with an icon and a word.
const ICON: Partial<Record<Status, StatusName>> = { watch: 'warn', act: 'action' };

function State({ st, word }: { st: Status; word: string }) {
  const ic = ICON[st];
  return <span className={`dstate ${ic ? st : 'plain'}`}>{ic ? <StatusIcon s={ic} /> : st === 'ok' ? <Icon n="ok" size={16} /> : null}{word}</span>;
}

// big: the Display mode variant (UX fix 5b): larger numbers for reading from a few metres away, chart sized to the window
export default function Dashboard({ big = false }: { big?: boolean }) {
  const { frame, go, set, displayNow } = useApp();
  const toZone = (z: string) => { set({ inZone: z }); go('inbound'); };   // Inbound, received list filtered to that zone
  const d = frame.data as D;
  const c = d.chart, s = d.stuck;
  const chartH = big ? Math.max(200, Math.min(440, window.innerHeight - 650)) : 196;
  return (
    <div className={`dash${big ? ' big' : ''}`}>
      <div className="dash-head"><h1>{d.title}</h1><span className="muted small">{d.at}{big ? '' : ' · Click any part for its detail'}</span>
        {!big && displayNow && <button type="button" className="btn sm dash-disp" onClick={displayNow}>Display mode</button>}</div>

      <div className="dash-kpis">
        {d.tiles.map((k, i) => (
          <button type="button" key={i} className={`dtile${ICON[k.st] ? ` is-${k.st}` : ''}`} onClick={() => k.go && go(k.go)} aria-label={k.aria} title={k.def}>
            <span className="dt-top"><span className="dt-lab">{k.lab}</span><State st={k.st} word={k.word} /></span>
            <span className="dt-val num">{k.valText}</span>
            <BulletGraph g={k.bullet} compact st={ICON[k.st] ? k.st : undefined} label={k.aria} />
            <span className="dt-cmp">{k.cmp}</span>
          </button>
        ))}
      </div>

      <div className="dash-mid">
        <section className="panel dpanel dchart" onClick={() => go(c.go)}>
          <div className="dp-head"><h2>{c.title}</h2><button type="button" className="lnk" onClick={e => { e.stopPropagation(); go(c.go); }}>Open detail</button></div>
          <div className="dlegend">
            <span><i className="l-act" />{c.labs.actual} <b className="num">{c.nowText}</b></span>
            {c.labs.usual && <span><i className="l-usual" />{c.labs.usual} <b className="num">{c.usualText}</b></span>}
            {c.proj.length > 0 && <span><i className="l-proj" />{c.labs.proj} <b className="num">{c.projText}</b></span>}
          </div>
          <FlowChart c={c} height={chartH} fs={big ? 15 : 12} />
        </section>
        <section className="panel dpanel dstuck">
          <div className="dp-head"><h2>Where it is stuck</h2><button type="button" className="lnk" onClick={() => go(s.go)}>Open detail</button></div>
          <p className="dp-sub">{s.title} · {s.limitLab}</p>
          {s.rows.length === 0 ? <p className="muted small">{s.empty}</p> : (
            <ul className="sbars" aria-label={s.aria}>
              {s.rows.map((r, i) => (
                <li key={i}>
                  <button type="button" onClick={() => go(s.go)} className={r.over ? `over ${r.st}` : ''}>
                    <span className="sb-nm" title={r.nm}>{r.nm}</span>
                    <span className="sb-track"><span className="sb-fill" style={{ width: `${(100 * r.frac).toFixed(1)}%` }} />
                      {s.limitFrac != null && <span className="sb-lim" style={{ left: `${(100 * s.limitFrac).toFixed(1)}%` }} />}</span>
                    <span className="sb-n num">{r.nText}</span>
                    {r.over && r.st ? <State st={r.st} word="Over" /> : <span className="sb-ok" />}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <div className="dash-bot">
        <section className="panel dpanel">
          <div className="dp-head"><h2>Pipeline</h2><span className="muted small">Today so far, against the usual by this hour</span></div>
          <ol className="pipe">
            {d.pipe.map((p, i) => p.kind === 'zones' ? (
              <li key={i} className="zli">
                <div className="pstage zstage" title={p.def}>
                  <span className="ps-lab">{p.lab}</span>
                  {p.segs && p.segs.length > 0 ? <>
                    <span className="zbar" role="group" aria-label={`${p.lab}: ${p.segs.map(s => `${s.lab} ${s.pctText}`).join(', ')}`}>
                      {p.segs.map(s => (
                        <button type="button" key={s.k} className={`zseg z-${s.k === '?' ? 'none' : s.k}`} style={{ width: `${Math.max(s.pct, 1.5)}%` }}
                          onClick={() => toZone(s.k)} aria-label={`${s.lab} ${s.pctText}: open Inbound for this zone`} title={`${s.lab} ${s.pctText}`} />
                      ))}
                    </span>
                    <span className="zkey">{p.segs.map(s => (
                      <button type="button" key={s.k} className="lnk" onClick={() => toZone(s.k)}><i className={`z-${s.k === '?' ? 'none' : s.k}`} />{s.lab} {s.pctText}</button>
                    ))}</span>
                  </> : <span className="ps-n num">{p.nText}</span>}
                  <span className="ps-cmp">{p.cmp}</span>
                  {ICON[p.st] && <State st={p.st} word={p.word} />}
                </div>
              </li>
            ) : (
              <li key={i}>
                <button type="button" className="pstage" disabled={!p.go} onClick={() => p.go && go(p.go)} title={p.def}>
                  <span className="ps-lab">{p.lab}</span>
                  <span className="ps-n num">{p.nText}</span>
                  {p.bullet && <BulletGraph g={p.bullet} compact st={ICON[p.st] ? p.st : undefined} label={`${p.lab}: ${p.nText}. ${p.cmp}`} />}
                  <span className="ps-cmp">{p.cmp}</span>
                  {ICON[p.st] && <State st={p.st} word={p.word} />}
                </button>
              </li>
            ))}
          </ol>
        </section>
        <section className="panel dpanel dneed">
          <div className="dp-head"><h2>{d.need.n} need{d.need.n === 1 ? 's' : ''} you</h2><button type="button" className="lnk" onClick={() => go('priorities')}>Open Priorities</button></div>
          {d.need.items.length === 0 ? <p className="muted small">Nothing needs you right now.</p> : (
            <ul className="nlinks">
              {d.need.items.map((x, i) => (
                <li key={i}><button type="button" className="lnk" onClick={() => go('priorities')}>
                  <span className="rid">{x.rule}</span> <span className="nl-t">{x.title}</span></button>
                  <span className="muted small">{x.word}{x.affects ? ` · ${x.affects}` : ''}{x.when ? ` · ${x.when}` : ''}</span></li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
