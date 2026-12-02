// Ask Dymos (UX fix 15): a side panel that answers questions from the twin's own data (backend/app/assistant.py).
// It may draft a task the person clicks to create; it never approves cards or changes settings.
// At 1440 px and wider it docks at the right without moving the page; narrower, it slides over the page.
import { useEffect, useRef, useState } from 'react';
import { api, ApiError } from '../api';
import { useApp } from '../ctx';
import type { AsstAnswer, AsstStatus } from '../types';
import { Icon, Pal, Status } from './common';
import { BulletGraph } from './charts';
import { AsstChart } from './AsstChart';
import { when } from '../format';
import { Select } from './Select';

// ---- provider, model and the user's own key per provider: this browser only (the key until "Forget key").
// The key is never sent anywhere but our backend, with each question.
const KEY_STORE = 'whtwin.asstKey.v1';            // + '.<provider>'; the plain name is an older Claude key
const CHOICE_STORE = 'whtwin.asstChoice.v1';      // { provider, model }
const KEY_EVENT = 'whtwin-asst-key';
const keyName = (p: string) => `${KEY_STORE}.${p}`;
const ping = () => window.dispatchEvent(new Event(KEY_EVENT));
export const loadKey = (p: string): string => {
  try { return localStorage.getItem(keyName(p)) || (p === 'anthropic' ? localStorage.getItem(KEY_STORE) || '' : ''); } catch { return ''; }
};
export const saveKey = (p: string, k: string) => { try { localStorage.setItem(keyName(p), k.trim()); } catch { /* storage off */ } ping(); };
export const forgetKey = (p: string) => {
  try { localStorage.removeItem(keyName(p)); if (p === 'anthropic') localStorage.removeItem(KEY_STORE); } catch { /* storage off */ } ping();
};
export const maskKey = (k: string) => (k ? `•••• ${k.slice(-4)}` : '');
const loadChoice = (): { provider?: string; model?: string } => { try { return JSON.parse(localStorage.getItem(CHOICE_STORE) || '{}'); } catch { return {}; } };
export const saveChoice = (c: { provider: string; model: string }) => { try { localStorage.setItem(CHOICE_STORE, JSON.stringify(c)); } catch { /* storage off */ } ping(); };
/** The provider and model chosen in Settings (or the server's default), whether the server has a key for it, and this browser's key. */
export function useChoice(st: AsstStatus | null) {
  const [n, setN] = useState(0);
  useEffect(() => {
    const on = () => setN(x => x + 1);
    window.addEventListener(KEY_EVENT, on); window.addEventListener('storage', on);
    return () => { window.removeEventListener(KEY_EVENT, on); window.removeEventListener('storage', on); };
  }, []);
  void n;
  const c = loadChoice();
  const prov = st?.providers.find(p => p.id === c.provider) ?? st?.providers.find(p => p.id === st.provider);
  const provider = prov?.id ?? 'anthropic';
  const model = prov?.models.some(m => m[0] === c.model) ? c.model! : (prov?.models[0]?.[0] ?? '');
  return { provider, model, name: prov?.name ?? '', models: prov?.models ?? [], server: !!prov?.serverKey, key: loadKey(provider) };
}
// A pasted key only travels over HTTPS (or to a backend on this computer)
const BASE: string = (import.meta as any).env?.VITE_API_BASE ?? '';
export const secureLink = () => {
  const u = new URL(BASE || '/', location.href);
  return u.protocol === 'https:' || ['localhost', '127.0.0.1', '[::1]'].includes(u.hostname);
};

// The client-name check: every answer passes it before it is shown
const CLIENT = /\bdsv(?:['’]s)?\b/gi;
export const noClientName = (s: string) => (s || '').replace(CLIENT, 'the client');

// One id per browser session: the backend allows 20 questions per session
const sessionId = () => {
  try {
    let s = sessionStorage.getItem('whtwin.asstSession');
    if (!s) { s = Math.random().toString(36).slice(2) + Date.now().toString(36); sessionStorage.setItem('whtwin.asstSession', s); }
    return s;
  } catch { return 'nosession'; }
};

const SCREEN_NAME: Record<string, string> = { settings: 'Settings' };
type Turn = { q: string; a?: AsstAnswer; err?: string };

export function useAsstStatus(view: string, role: string): AsstStatus | null {
  const [st, setSt] = useState<AsstStatus | null>(null);
  useEffect(() => { let live = true; api.assistantStatus(view, role).then(s => { if (live) setSt(s); }).catch(() => undefined); return () => { live = false; }; }, [view, role]);
  return st;
}

// From 1280 px the panel is a column of the app shell (UX fix 15e): closing first animates the column away (200 ms)
const DOCKED = '(min-width: 1280px)';
export const showAsst = (open: boolean, set: (p: { asstOpen: boolean }) => void) => {
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (open || calm || !matchMedia(DOCKED).matches) { set({ asstOpen: open }); return; }
  const root = document.documentElement;
  root.dataset.asstClosing = '1';
  window.setTimeout(() => { set({ asstOpen: false }); delete root.dataset.asstClosing; }, 200);
};

export function AskButton() {
  const { ui, set } = useApp();
  return (
    <button type="button" className="tl-btn asst-btn" aria-expanded={!!ui.asstOpen} aria-controls="asst-panel" onClick={() => showAsst(!ui.asstOpen, set)}>
      <Icon n="search" size={16} /> Ask Dymos</button>
  );
}

export function Assistant() {
  const app = useApp();
  const { ui, set, meta, frame } = app;
  const open = !!ui.asstOpen;
  const st = useAsstStatus(ui.view, ui.role);
  const ch = useChoice(st);
  const key = ch.key;
  const [turns, setTurns] = useState<Turn[]>([]);
  const [q, setQ] = useState('');
  const [busy, setBusy] = useState(false);
  const [left, setLeft] = useState<number | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const close = () => showAsst(false, set);

  // The question box grows with the text, up to its CSS max-height, then scrolls
  useEffect(() => {
    const el = input.current; if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${el.scrollHeight + 2}px`;   // +2 = top and bottom border
  }, [q]);

  // Esc closes the panel (a dialog on top handles its own Esc first)
  useEffect(() => {
    if (!open) return;
    const on = (e: KeyboardEvent) => { if (e.key === 'Escape' && !document.querySelector('dialog[open]')) { close(); document.querySelector<HTMLElement>('.asst-btn')?.focus(); } };
    window.addEventListener('keydown', on);
    return () => window.removeEventListener('keydown', on);
  }, [open]);
  useEffect(() => { if (open) input.current?.focus(); }, [open]);
  useEffect(() => { box.current?.scrollTo({ top: box.current.scrollHeight }); }, [turns, busy]);
  // Docked (1280 px and wider): a sticky column under the header; its height is what is left of the window below its top edge
  const panel = useRef<HTMLElement>(null);
  useEffect(() => {
    if (!open) return;
    const fit = () => {
      const top = panel.current?.getBoundingClientRect().top ?? 0;
      panel.current?.style.setProperty('--asst-top', `${Math.max(0, Math.round(top))}px`);
    };
    fit();
    window.addEventListener('scroll', fit, { passive: true }); window.addEventListener('resize', fit);
    const ro = new ResizeObserver(fit); const hd = document.querySelector('header.top'); if (hd) ro.observe(hd);
    return () => { window.removeEventListener('scroll', fit); window.removeEventListener('resize', fit); ro.disconnect(); };
  }, [open]);

  const ready = !!st && (ch.server || !!key);
  const keyBlocked = !!st && !ch.server && !!key && !secureLink();
  const viewName = (v: string) => SCREEN_NAME[v] || meta.views.find(x => x[0] === v)?.[1] || v;

  // A suggested question fills the box (it is not sent): typed in quickly, at most 0.6 s; at once with reduced motion
  const typing = useRef<{ timer: number; text: string } | null>(null);
  const caretEnd = (text: string) => {
    const el = input.current; if (!el) return;
    el.focus();
    requestAnimationFrame(() => el.setSelectionRange(text.length, text.length));
  };
  const finishTyping = (): string | null => {   // stop the effect and put the full text in; returns that text
    const t = typing.current; if (!t) return null;
    window.clearInterval(t.timer); typing.current = null;
    setQ(t.text); caretEnd(t.text);
    return t.text;
  };
  useEffect(() => () => { if (typing.current) window.clearInterval(typing.current.timer); }, []);
  const fill = (text: string) => {
    const was = !!typing.current;
    if (typing.current) { window.clearInterval(typing.current.timer); typing.current = null; }
    if (was || matchMedia('(prefers-reduced-motion: reduce)').matches) { setQ(text); caretEnd(text); return; }
    const step = Math.max(1, Math.ceil(text.length / 40));   // 15 ms per tick, 40 ticks = 0.6 s at most
    let i = 0;
    setQ(''); input.current?.focus();
    const timer = window.setInterval(() => {
      i = Math.min(text.length, i + step);
      setQ(text.slice(0, i));
      if (i >= text.length) { window.clearInterval(timer); typing.current = null; caretEnd(text); }
    }, 15);
    typing.current = { timer, text };
  };
  const send = () => ask(finishTyping() ?? q);

  const ask = async (text: string) => {
    const question = text.trim();
    if (!question || busy) return;
    setQ(''); setBusy(true);
    setTurns(t => [...t, { q: question }]);
    const params = { obBy: ui.obBy, obSel: ui.obSel, arSel: ui.arSel, traceQ: ui.traceQ, inZone: ui.inZone, trF: ui.trF, trSel: ui.trSel, wi: ui.wi };
    let res: Turn = { q: question };
    try {
      const a = await api.ask({ question, role: ui.role, view: ui.view, t: ui.t, at: ui.at, params, session: sessionId(), provider: ch.provider, model: ch.model },
        !ch.server && key && secureLink() ? key : undefined);
      res = { q: question, a: { ...a, answer: noClientName(a.answer), numbers: (a.numbers || []).map(n => ({ ...n, what: noClientName(n.what) })),
        task: a.task ? { title: noClientName(a.task.title), note: noClientName(a.task.note) } : null } };
      if (typeof a.left === 'number') setLeft(a.left);
    } catch (e) {
      res = { q: question, err: e instanceof ApiError ? noClientName(e.message) : 'Could not reach the backend.' };
    }
    setTurns(t => [...t.slice(0, -1), res]);
    setBusy(false);
  };

  const goNumber = (screen: string, record: string) => {
    if (record) app.lookup(record); else app.go(screen);
  };

  const modelName = ch.models.find(m => m[0] === ch.model)?.[1] ?? ch.model;
  const asked = new Set(turns.map(t => t.q));
  const sugg = (st?.suggest ?? []).filter(x => !asked.has(x)).slice(0, 3);
  const empty = ready && turns.length === 0;

  return (
    <>
      {open && <div className="asst-scrim" aria-hidden="true" onClick={close} />}
      <aside ref={panel} id="asst-panel" className={`asst${open ? ' open' : ''}`} aria-label="Ask Dymos" aria-hidden={!open} inert={!open}>
        <div className="asst-head">
          <div className="asst-title">
            <h2 title={ready && modelName ? `Answers by ${modelName} (change it in Settings › Assistant)` : undefined}>Ask Dymos</h2>
            <button type="button" className="asst-x" aria-label="Close Ask Dymos" onClick={close}><Icon n="close" size={20} /></button>
          </div>
          <p className="asst-sub">{viewName(frame.view)} · {when(ui.at ?? ui.t)}</p>
        </div>
        <div className={`asst-body${empty ? ' empty' : ''}`} ref={box}>
          {!st && <p className="asst-muted">Checking the assistant…</p>}
          {st && !ready && (
            <div className="asst-setup" role="status">
              <p><b>Ask Dymos is not set up yet.</b> It needs an API key for {ch.name || 'the AI provider'}.</p>
              <ul>
                <li>The team can set <code>{ch.provider === 'gemini' ? 'GEMINI_API_KEY' : 'ANTHROPIC_API_KEY'}</code> on the server (Render → Environment). Then it works for everyone.</li>
                <li>Or choose a provider and paste your own key in <button type="button" className="lnk" onClick={() => app.go('settings')}>Settings › Assistant</button>. It stays in this browser only.</li>
              </ul>
            </div>
          )}
          {keyBlocked && <p className="asst-err" role="status">Your key is only sent over HTTPS. Open the app over HTTPS to use it.</p>}
          {empty && (
            <div className="asst-empty">
              <Pal />
              <h3>Ask about this screen</h3>
              <p>Answers use the twin’s own data, with the screen each number comes from.</p>
              <p>It reads the data; it cannot approve cards or change settings.</p>
              {sugg.length > 0 && (
                <div className="asst-sugg col" aria-label="Suggested questions">
                  {sugg.map(x => <button key={x} type="button" className="chip" onClick={() => fill(x)}>{x}</button>)}
                </div>
              )}
            </div>
          )}
          {turns.map((t, i) => (
            <div key={i} className="asst-turn">
              <p className="asst-q">{t.q}</p>
              {!t.a && !t.err && <div className="asst-a"><p className="asst-muted" role="status">Looking at the data…</p></div>}
              {t.err && <div className="asst-a"><p className="asst-err">{t.err}</p></div>}
              {t.a && <Answer a={t.a} viewName={viewName} goNumber={goNumber} canAct={app.canAct}
                onTask={() => app.newTaskWith({ title: t.a!.task!.title, note: t.a!.task!.note })} onSettings={() => app.go('settings')} />}
            </div>
          ))}
        </div>
        {ready && (
          <div className="asst-foot">
            {!empty && sugg.length > 0 && (
              <div className="asst-sugg row" aria-label="Suggested questions">
                {sugg.map(x => <button key={x} type="button" className="chip" title={x} onClick={() => fill(x)}>{x}</button>)}
              </div>
            )}
            <form className="asst-input" onSubmit={e => { e.preventDefault(); send(); }}>
              <label htmlFor="asst-q" className="sr-only">Your question</label>
              <textarea id="asst-q" ref={input} rows={1} maxLength={500} value={q} placeholder="Ask about this screen…" onChange={e => setQ(e.target.value)}
                onKeyDown={e => {
                  if (typing.current) {   // typing while a suggestion appears: finish it, then apply the key
                    e.preventDefault();
                    const full = finishTyping()!;
                    if (e.key.length === 1 && !e.ctrlKey && !e.metaKey) { setQ(full + e.key); caretEnd(full + e.key); }
                    return;
                  }
                  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); }
                }} />
              <button type="submit" className="btn pri" disabled={busy || !q.trim() || left === 0}>Ask</button>
            </form>
            <p className="asst-left">{left == null ? `${st?.perSession ?? 20} questions per session` : `${left} question${left === 1 ? '' : 's'} left`}</p>
          </div>
        )}
      </aside>
    </>
  );
}

// Paragraphs of at most 3 sentences; the numbers the answer used are bold links inside the text
const paras = (s: string): string[] => {
  const sent = (s || '').split(/(?<=[.!?])\s+/);   // only at a full stop followed by a space, so 2.4 h stays whole
  const out: string[] = [];
  for (let i = 0; i < sent.length; i += 3) out.push(sent.slice(i, i + 3).join(' ').trim());
  return out.filter(Boolean);
};
const esc = (x: string) => x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

function Answer({ a, viewName, goNumber, canAct, onTask, onSettings }: {
  a: AsstAnswer; viewName: (v: string) => string; goNumber: (screen: string, record: string) => void; canAct: boolean; onTask: () => void; onSettings: () => void;
}) {
  const nums = a.numbers.filter(n => n.value);
  const re = nums.length ? new RegExp(`(${[...new Set(nums.map(n => n.value))].sort((x, y) => y.length - x.length).map(esc).join('|')})`) : null;
  const linkOf = (v: string) => nums.find(n => n.value === v)!;
  const used = new Set<string>();
  const rich = (p: string) => !re ? p : p.split(re).map((part, k) => {
    if (k % 2 === 0 || used.has(part)) return part;
    used.add(part);
    const n = linkOf(part);
    return <button key={k} type="button" className="lnk num-link" onClick={() => goNumber(n.screen, n.record)}
      title={n.what ? `${n.what} · ${n.record || viewName(n.screen)}` : undefined}>{part}</button>;
  });
  const srcs = [...new Map(nums.map(n => [n.record || n.screen, n])).values()];
  return (
    <div className={`asst-a${a.ok ? '' : ' warn'}`}>
      {paras(a.answer).map((p, i) => <p key={i}>{rich(p)}</p>)}
      {a.chart && <AsstChart c={a.chart} open={() => goNumber(a.chart!.screen, '')} />}
      {(a.tiles ?? []).length > 0 && (   // the same KPI tiles as the Dashboard (backend copies them); red / amber only outside the limit
        <div className="asst-tiles">
          {a.tiles!.map(k => {
            const col = k.st === 'act' || k.st === 'soon';
            return (
              <button key={k.lab} type="button" className={`dtile${col ? ` st-${k.st}` : ''}`} aria-label={k.aria} onClick={() => k.go && goNumber(k.go, '')}>
                <span className="dt-top"><span className="dt-lab">{k.lab}</span><Status s={k.st} bare>{k.word}</Status></span>
                <span className="dt-val num">{k.valText}</span>
                <BulletGraph g={k.bullet} compact st={col ? k.st : undefined} label={k.aria} />
                <span className="dt-cmp">{k.cmp}</span>
              </button>
            );
          })}
        </div>
      )}
      {nums.filter(n => !used.has(n.value)).length > 0 && (
        <p className="asst-more">{nums.filter(n => !used.has(n.value)).map((n, i) => <span key={i}>{i > 0 && ' · '}
          <button type="button" className="lnk num-link" onClick={() => goNumber(n.screen, n.record)}>{n.value}</button> {n.what}</span>)}</p>
      )}
      {a.setup && <p><button type="button" className="lnk" onClick={onSettings}>Open Settings › Assistant</button></p>}
      {srcs.length > 0 && (
        <div className="asst-src" aria-label="Sources">
          {srcs.map(n => <button key={n.record || n.screen} type="button" className="chip sm" onClick={() => goNumber(n.screen, n.record)}>{n.record || viewName(n.screen)}</button>)}
        </div>
      )}
      {a.task && (
        <div className="asst-task"><span>Draft task: <b>{a.task.title}</b></span>
          <button type="button" className="btn sm" disabled={!canAct} title={canAct ? undefined : 'Back to now to create tasks'} onClick={onTask}>Create task</button></div>
      )}
    </div>
  );
}

// Settings › Assistant (every role): provider, model, and the server key or your own key for that provider
export function AssistantSettings() {
  const { ui } = useApp();
  const st = useAsstStatus('settings', ui.role);
  const ch = useChoice(st);
  const key = ch.key;
  const [draft, setDraft] = useState('');
  return (
    <section className="panel" aria-labelledby="set-asst">
      <h2 id="set-asst">Assistant</h2>
      {!st && <p className="sec-sub">Checking…</p>}
      {st && (
        <>
          <p className="sec-sub">Choose the AI that answers in Ask Dymos. Saved in this browser only.</p>
          <div className="disp asst-pick">
            <div className="disp-row"><label className="disp-lab" htmlFor="asst-prov">Provider</label>
              <Select id="asst-prov" value={ch.provider} onChange={e => { const p = st.providers.find(x => x.id === e.target.value)!; saveChoice({ provider: p.id, model: p.models[0][0] }); setDraft(''); }}>
                {st.providers.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></div>
            <div className="disp-row"><label className="disp-lab" htmlFor="asst-model">Model</label>
              <Select id="asst-model" value={ch.model} disabled={ch.models.length < 2} onChange={e => saveChoice({ provider: ch.provider, model: e.target.value })}>
                {ch.models.map(([id, lab]) => <option key={id} value={id}>{lab}</option>)}</Select></div>
          </div>
          {ch.server && <p className="sec-sub"><b>Using the server key.</b> Ask Dymos works for everyone with {ch.name}; no key is needed here.</p>}
          {!ch.server && (
            <>
              <p className="sec-sub">The server has no key for {ch.name}. Paste your own API key to use Ask Dymos in this browser. It is sent with each question over HTTPS and is never stored or logged on the server.</p>
              {key ? (
                <div className="disp-row"><span className="disp-lab">Your {ch.name} key</span>
                  <span className="num">{maskKey(key)}</span>
                  <button type="button" className="btn sm" onClick={() => forgetKey(ch.provider)}>Forget key</button></div>
              ) : (
                <form className="disp-row" onSubmit={e => { e.preventDefault(); if (draft.trim()) { saveKey(ch.provider, draft); setDraft(''); } }}>
                  <label className="disp-lab" htmlFor="asst-key">Your {ch.name} key</label>
                  <input className="ctl" id="asst-key" type="password" autoComplete="off" spellCheck={false} value={draft} onChange={e => setDraft(e.target.value)} style={{ width: 280 }} />
                  <button type="submit" className="btn pri sm" disabled={!draft.trim()}>Save key</button>
                </form>
              )}
              <p className="muted small asst-warn"><b>Anyone using this browser can read this key. Use it only on your own computer.</b></p>
              {key && !secureLink() && <p className="asst-err small">This page is not on HTTPS, so the key is not sent.</p>}
            </>
          )}
        </>
      )}
    </section>
  );
}
