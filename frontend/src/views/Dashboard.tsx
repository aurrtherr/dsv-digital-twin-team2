import type { ButtonHTMLAttributes, HTMLAttributes } from 'react';
import { useApp } from '../ctx';
import { BulletGraph, FlowChart, useHoverTip } from '../components/charts';
import { JOB, Status, StatusIcon } from '../components/common';
import { Proj } from '../components/Proj';
import type { Dashboard as D, Tip } from '../types';
import i18n from '../i18n';
import { fmt } from '../format';

const td = (k: string, o?: Record<string, unknown>) => i18n.t(`dashboard.${k}`, o ?? {}) as string;

// Home · Dashboard (UX fix 5): one screen per role for looking, not acting. KPI strip, main chart, where it is stuck,
// pipeline, and the top 3 items from Priorities as links. Every element opens its detail. Layout only: the numbers,
// statuses and words come from backend/app/screens/dashboard.py.
// Colour rule: grey and navy by default; red / amber only for values outside their limit, always with an icon and a word.
const COLOURED = (st: string) => st === 'act' || st === 'soon' || st === 'review';   // colour only for values outside their limit (Fix 5)
const State = ({ st, word }: { st: string; word: string }) => <Status s={st} bare>{word}</Status>;

// Hover detail (UX fix 5d): a button or block with the shared hover box. The box adds detail; every printed label stays.
function TipBtn({ tip, note, children, ...b }: ButtonHTMLAttributes<HTMLButtonElement> & { tip?: Tip; note?: string }) {
  const t = useHoverTip(tip ? { ...tip, note: note ?? tip.note } : null);
  return <button type="button" {...b} {...t.props}>{children}{t.box}</button>;
}
function TipDiv({ tip, skip, children, ...b }: HTMLAttributes<HTMLDivElement> & { tip?: Tip; skip?: string }) {
  const t = useHoverTip(tip, skip);
  return <div {...b} {...t.props}>{children}{t.box}</div>;
}

// big: the Display mode variant (UX fix 5b): larger numbers for reading from a few metres away, chart sized to the window
export default function Dashboard({ big = false }: { big?: boolean }) {
  const { frame, go, set, displayNow } = useApp();
  const toZone = (z: string) => { set({ inZone: z }); go('inbound'); };   // Inbound, received list filtered to that zone
  const d = frame.data as D;
  const c = d.chart, s = d.stuck;
  const lims = big ? [] : (s.limits ?? []);
  // with time-to-limit lines, show fewer bars (at least 3) so the Dashboard still fits one screen
  const nBars = Math.max(3, s.rows.length - lims.length - ((s.limitsMore ?? 0) > 0 && lims.length ? 1 : 0));
  const limRow = (l: { row: string | null }) => (l.row ? s.rows.slice(0, nBars).findIndex(r => r.nm.includes(l.row!)) : -1);
  const LimitLine = ({ l }: { l: { text: string; rule: string; at: string } }) => (
    <p className="lim-line"><span className="lim-txt" title={l.text}><b className="num">{l.at === 'midnight' ? td('midnight') : l.at}</b> {l.text}</span>
      <button type="button" className="lnk" onClick={() => go('rules')}>{l.rule} →</button></p>);
  const chartH = big ? Math.max(200, Math.min(440, window.innerHeight - 650)) : 196;
  return (
    <div className={`dash${big ? ' big' : ''}`}>
      <div className="dash-head"><h1>{d.title}</h1><span className="muted small"><b>{JOB.dashboard}</b> {d.at}{big ? '' : ` · ${td('clickAny')}`}</span>
        {!big && displayNow && <button type="button" className="btn sm dash-disp" onClick={displayNow}>{td('display')}</button>}</div>

      <div className="dash-kpis">
        {d.tiles.map((k, i) => (
          <TipBtn key={i} tip={k.tip} note={k.def} className={`dtile${COLOURED(k.st) ? ` st-${k.st}` : ''}`} onClick={() => k.go && go(k.go)} aria-label={k.aria}>
            <span className="dt-top"><span className="dt-lab">{k.lab}</span><State st={k.st} word={k.word} /></span>
            <span className="dt-val num">{k.valText}</span>
            <BulletGraph g={k.bullet} compact st={COLOURED(k.st) ? k.st : undefined} label={k.aria} />
            <span className="dt-cmp">{k.cmp}</span>
          </TipBtn>
        ))}
      </div>

      {/* UX fix 19: a Z layout, left 1fr and right 2fr on every row: Recommendations and the main chart, then where it
          is stuck and the pipeline (layout only: same panels, numbers, labels and links). One grid, so the seam between
          the two rows can step and the Dashboard still fits 1440 × 900 */}
      <div className="dash-z">
        <section className="panel dpanel dneed">
          <div className="dp-head"><h2>{td('recs', { n: fmt(d.need.n) })}</h2><button type="button" className="lnk" onClick={() => go('priorities')}>{td('openWork')}</button></div>
          {d.need.items.length === 0 ? <p className="muted small">{td('nothing')}</p> : (
            <div className="cards dcards">
              {/* the To decide card look from Tasks (status colour and icon), only its one-line recommendation; the title on
                  hover; deciding happens in Tasks, so the card opens it */}
              {d.need.items.map(x => (
                <button type="button" key={x.key} data-rule={x.rule} className={`card dcard st-${x.state}${x.early ? ' early' : ''}${x.mine ? '' : ' other'}`}
                  title={`${x.title}\n${x.action}`} onClick={() => go('priorities')}>
                  <StatusIcon s={x.state === 'act' ? 'action' : 'warn'} /><span className="dc-act">{x.action}</span>
                </button>
              ))}
            </div>
          )}
          {d.need.more > 0 && <button type="button" className="lnk dc-more" onClick={() => go('priorities')}>{td('recsMore', { n: fmt(d.need.more) })}</button>}
        </section>
        <section className="panel dpanel dchart" onClick={() => go(c.go)}>
          <div className="dp-head"><h2>{c.title}</h2><button type="button" className="lnk" onClick={e => { e.stopPropagation(); go(c.go); }}>{td('openDetail')}</button></div>
          <div className="dlegend">
            <span><i className="l-act" />{c.labs.actual} <b className="num">{c.nowText}</b></span>
            {c.labs.usual && <span><i className="l-usual" />{c.labs.usual} <b className="num">{c.usualText}</b></span>}
            {c.pj ? <span onClick={e => e.stopPropagation()}><i className="l-proj" /><Proj p={c.pj} /></span>
              : c.proj.length > 0 && <span><i className="l-proj" />{c.labs.proj} <b className="num">{c.projText}</b></span>}
          </div>
          <FlowChart c={c} height={chartH} fs={big ? 15 : 12} />
        </section>
        <section className="panel dpanel dstuck">
          <div className="dp-head"><h2>{td('stuck')}</h2><button type="button" className="lnk" onClick={() => go(s.go)}>{td('openDetail')}</button></div>
          <p className="dp-sub">{s.title} · {s.limitLab}</p>
          {s.rows.length === 0 ? <p className="muted small">{s.empty}</p> : (
            <ul className="sbars" aria-label={s.aria}>
              {s.rows.slice(0, nBars).map((r, i) => (
                <li key={i}>
                  <TipBtn tip={r.tip} onClick={() => go(s.go)} className={r.over && r.st ? `st-${r.st}` : ''}>
                    <span className="sb-nm">{r.nm}</span>
                    <span className="sb-track"><span className="sb-fill" style={{ width: `${(100 * r.frac).toFixed(1)}%` }} />
                      {s.limitFrac != null && <span className="sb-lim" style={{ left: `${(100 * s.limitFrac).toFixed(1)}%` }} />}</span>
                    <span className="sb-n num">{r.nText}</span>
                    {r.over && r.st ? <State st={r.st} word={i18n.t(`common.st.${r.st}`)} /> : <span className="sb-ok" />}
                  </TipBtn>
                  {lims.filter(l => limRow(l) === i).map((l, k) => <LimitLine key={k} l={l} />)}
                </li>
              ))}
            </ul>
          )}
          {/* UX fix 14h: time to limit, at most 2, next to the matching row or here; the rule that owns each limit */}
          {lims.filter(l => limRow(l) < 0).map((l, k) => <LimitLine key={k} l={l} />)}
          {(s.limitsMore ?? 0) > 0 && <p className="lim-more muted small">{td('limitsMore', { n: fmt(s.limitsMore ?? 0) })} · <button type="button" className="lnk" onClick={() => go('rules')}>{td('rulesLink')}</button></p>}
        </section>
        <section className="panel dpanel dpipe">
          <div className="dp-head"><h2>{td('pipeline')}</h2><span className="muted small">{td('pipelineSub')}</span></div>
          <ol className="pipe">
            {d.pipe.map((p, i) => p.kind === 'zones' ? (
              <li key={i} className="zli">
                <TipDiv className="pstage zstage" skip=".zbar, .zkey" tip={{ head: p.lab, rows: [{ name: td('nonAs'), val: p.nText }], cmp: p.cmp, note: p.def }}>
                  <span className="ps-lab">{p.lab}</span>
                  {p.segs && p.segs.length > 0 ? <>
                    <span className="zbar" role="group" aria-label={`${p.lab}: ${p.segs.map(s => `${s.lab} ${s.pctText}`).join(', ')}`}>
                      {p.segs.map(s => (
                        <TipBtn key={s.k} className={`zseg z-${s.k === '?' ? 'none' : s.k}`} style={{ width: `${Math.max(s.pct, 1.5)}%` }}
                          tip={{ head: td('zone', { z: s.lab }), rows: [{ name: td('zoneShare'), val: s.pctText, col: null }], cmp: p.cmp }}
                          onClick={() => toZone(s.k)} aria-label={td('zoneAria', { z: s.lab, v: s.pctText })} />
                      ))}
                    </span>
                    <span className="zkey">{p.segs.map(s => (
                      <button type="button" key={s.k} className="lnk" onClick={() => toZone(s.k)}><i className={`z-${s.k === '?' ? 'none' : s.k}`} />{s.lab} {s.pctText}</button>
                    ))}</span>
                  </> : <span className="ps-n num">{p.nText}</span>}
                  <span className="ps-cmp">{p.cmp}</span>
                  {COLOURED(p.st) && <State st={p.st} word={p.word} />}
                </TipDiv>
              </li>
            ) : (
              <li key={i}>
                <TipBtn className="pstage" disabled={!p.go} onClick={() => p.go && go(p.go)} tip={p.tip} note={p.def}>
                  <span className="ps-lab">{p.lab}</span>
                  <span className="ps-n num">{p.nText}</span>
                  {p.bullet && <BulletGraph g={p.bullet} compact st={COLOURED(p.st) ? p.st : undefined} label={`${p.lab}: ${p.nText}. ${p.cmp}`} />}
                  <span className="ps-cmp">{p.cmp}</span>
                  {COLOURED(p.st) && <State st={p.st} word={p.word} />}
                </TipBtn>
              </li>
            ))}
          </ol>
        </section>
      </div>
    </div>
  );
}
