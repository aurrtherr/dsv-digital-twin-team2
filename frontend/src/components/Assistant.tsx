// Ask Dymos (UX fix 15): a side panel that answers questions from the twin's own data (backend/app/assistant.py).
// It may draft a task the person clicks to create; it never approves cards or changes settings.
// At 1440 px and wider it docks at the right without moving the page; narrower, it slides over the page.
import { useEffect, useRef, useState } from 'react';
import { api, ApiError } from '../api';
import { useApp } from '../ctx';
import type { AsstAnswer, AsstStatus } from '../types';
import { Icon } from './common';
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

export function AskButton() {
  const { ui, set } = useApp();
  return (
    <button type="button" className="tl-btn asst-btn" aria-expanded={!!ui.asstOpen} aria-controls="asst-panel" onClick={() => set({ asstOpen: !ui.asstOpen })}>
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
  const close = () => set({ asstOpen: false });

  // Esc closes the panel (a dialog on top handles its own Esc first)
  useEffect(() => {
    if (!open) return;
    const on = (e: KeyboardEvent) => { if (e.key === 'Escape' && !document.querySelector('dialog[open]')) { close(); document.querySelector<HTMLElement>('.asst-btn')?.focus(); } };
    window.addEventListener('keydown', on);
    return () => window.removeEventListener('keydown', on);
  }, [open]);
  useEffect(() => { if (open) input.current?.focus(); }, [open]);
  useEffect(() => { box.current?.scrollTo({ top: box.current.scrollHeight }); }, [turns, busy]);
  // Docked (1440 px and wider): start below the header so its buttons stay usable; follows the header as the page scrolls
  const panel = useRef<HTMLElement>(null);
  useEffect(() => {
    if (!open) return;
    const fit = () => {
      const h = document.querySelector('header.top')?.getBoundingClientRect().bottom ?? 0;
      panel.current?.style.setProperty('--asst-top', `${Math.max(0, Math.round(h))}px`);
    };
    fit();
    window.addEventListener('scroll', fit, { passive: true }); window.addEventListener('resize', fit);
    const ro = new ResizeObserver(fit); const hd = document.querySelector('header.top'); if (hd) ro.observe(hd);
    return () => { window.removeEventListener('scroll', fit); window.removeEventListener('resize', fit); ro.disconnect(); };
  }, [open]);

  const ready = !!st && (ch.server || !!key);
  const keyBlocked = !!st && !ch.server && !!key && !secureLink();
  const viewName = (v: string) => SCREEN_NAME[v] || meta.views.find(x => x[0] === v)?.[1] || v;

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

  return (
    <>
      {open && <div className="asst-scrim" aria-hidden="true" onClick={close} />}
      <aside ref={panel} id="asst-panel" className={`asst${open ? ' open' : ''}`} aria-label="Ask Dymos" aria-hidden={!open} inert={!open}>
        <div className="asst-head">
          <h2>Ask Dymos</h2>
          <span className="muted small">{viewName(frame.view)} · {meta.roles[ui.role]?.name}{ready && ch.model ? ` · ${ch.models.find(m => m[0] === ch.model)?.[1] ?? ch.model}` : ''}</span>
          <button type="button" className="asst-x" aria-label="Close Ask Dymos" onClick={close}><Icon n="close" size={20} /></button>
        </div>
        <div className="asst-body" ref={box}>
          {!st && <p className="muted small">Checking the assistant…</p>}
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
          {ready && turns.length === 0 && <p className="muted small">Answers come from the twin’s own data at {frame.at == null ? 'now' : 'the time you are looking at'}, with the screen each number comes from. It describes patterns, not causes, and points to rule cards for what to do.</p>}
          {turns.map((t, i) => (
            <div key={i} className="asst-turn">
              <p className="asst-q">{t.q}</p>
              {!t.a && !t.err && <p className="muted small" role="status">Looking at the data…</p>}
              {t.err && <p className="asst-err">{t.err}</p>}
              {t.a && (
                <div className={`asst-a${t.a.ok ? '' : ' warn'}`}>
                  <p>{t.a.answer}</p>
                  {t.a.setup && <p><button type="button" className="lnk" onClick={() => app.go('settings')}>Open Settings › Assistant</button></p>}
                  {t.a.numbers.length > 0 && (
                    <ul className="asst-nums" aria-label="Numbers used">
                      {t.a.numbers.map((n, j) => (
                        <li key={j}><button type="button" className="lnk" onClick={() => goNumber(n.screen, n.record)}
                          title={n.record ? `Open ${n.record}` : `Go to ${viewName(n.screen)}`}><b className="num">{n.value}</b> {n.what}</button>
                          <span className="muted small"> · {n.record ? n.record : viewName(n.screen)}</span></li>
                      ))}
                    </ul>
                  )}
                  {t.a.task && (
                    <div className="asst-task"><span className="muted small">Draft task</span> <b>{t.a.task.title}</b>
                      <button type="button" className="btn sm" disabled={!app.canAct} title={app.canAct ? undefined : 'Back to now to create tasks'}
                        onClick={() => app.newTaskWith({ title: t.a!.task!.title, note: t.a!.task!.note })}>Create task…</button></div>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
        {ready && (
          <div className="asst-foot">
            {st && st.suggest.length > 0 && turns.length < 2 && (
              <div className="asst-sugg" aria-label="Suggested questions">
                {st.suggest.slice(0, 4).map(s => <button key={s} type="button" className="chip" disabled={busy} onClick={() => ask(s)}>{s}</button>)}
              </div>
            )}
            <form onSubmit={e => { e.preventDefault(); ask(q); }}>
              <label htmlFor="asst-q" className="sr-only">Your question</label>
              <textarea id="asst-q" ref={input} rows={2} maxLength={500} value={q} placeholder="Ask about this screen…" onChange={e => setQ(e.target.value)}
                onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); ask(q); } }} />
              <button type="submit" className="btn pri sm" disabled={busy || !q.trim() || left === 0}>Ask</button>
            </form>
            <p className="muted small asst-left">{left == null ? `${st?.perSession ?? 20} questions per session.` : `${left} question${left === 1 ? '' : 's'} left this session.`} It reads the data; it cannot approve cards or change settings.</p>
          </div>
        )}
      </aside>
    </>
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
