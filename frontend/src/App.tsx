import type { ReactElement } from 'react';
import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api, ApiError, type FrameQuery } from './api';
import { AppCtx, clampFont, type App as AppT, type UiState } from './ctx';
import type { AsnDetail, Card, Frame, Meta, Mode, OrderDetail } from './types';
import { dayN, dayOf, fmt, when } from './format';
import { useTranslation } from 'react-i18next';
import i18n, { trDeep, tx } from './i18n';
import { Timeline } from './components/Timeline';
import { useNumberTween } from './components/tween';
import { DisplayMode, IDLE_CHOICES, IDLE_MS_PER_MIN, useIdleDisplay } from './components/DisplayMode';
import { WakeUp } from './components/WakeUp';
import { AskButton, Assistant } from './components/Assistant';
import { Bye, Tour, Welcome } from './components/Tour';
import { Help } from './components/Help';
import { allTour, fullTour, screenTour, shortTour, type TourRun } from './tour/steps';
import { Icon, Scene, Term } from './components/common';
// Header is navy (--header) in both themes, so it always uses the white mark (brand rule).
const MARK = new URL('./assets/brand/logo/dymos-mark-white.svg', import.meta.url).href;
import { Login, type User } from './components/Login';
import { ApproveDialog, AsnDialog, DismissDialog, EarlierDialog, NewTaskDialog, OrderDialog, RangeDialog, type TaskInit } from './components/Dialogs';
import Shift from './views/Shift';
import Priorities from './views/Priorities';
import Dashboard from './views/Dashboard';
import Outbound from './views/Outbound';
import Inbound from './views/Inbound';
import Trace from './views/Trace';
import Trends from './views/Trends';
import WhatIf from './views/WhatIf';
import Checks from './views/Checks';
import Rules from './views/Rules';
import AtRisk from './views/AtRisk';
import Settings from './views/Settings';
import Tasks from './views/Tasks';
import Work from './views/Work';
import Activity from './views/Activity';

const SCREENS: Record<string, () => ReactElement> = {
  dashboard: () => <Dashboard />, priorities: Priorities,
  shift: Shift, outbound: Outbound, inbound: Inbound, trace: Trace, trends: Trends, whatif: WhatIf,
  checks: Checks, rules: Rules, atrisk: AtRisk, settings: Settings, tasks: Tasks, activity: Activity, work: Work,
};
// UX fix 17: Priorities and Tasks are one Work page; their old links open Work on the matching tab
const WORK_TAB: Record<string, string> = { priorities: 'decide', tasks: 'progress' };

// UI preferences stay in this browser. Tasks, decisions and limits live on the backend.
const KEY = 'whtwin.ui.v1';
const DEFAULT_UI: UiState = {
  t: 20 * 1440 + 540, at: null, role: 'out', view: 'work', theme: null, fontScale: 100, tlPast: 'yday', tlNext: 'mid', tlOpen: false, protoHidden: false, idleOn: true, idleMin: 2, inZone: null, trF: '16-23|all|||A', trSel: null, trTabA: 'day', trTabB: 'waits',
  navOpen: {}, othersOpen: false, obBy: 'lane', obSel: null, obCap: 15, arSel: null, traceQ: '0000031762', trWk: true, wi: 0, acH: 3,
};
// What-if opens at 0% unless this browser's user picked a value (UX fix 7): an older saved wi of 20 was only the default
const loadUi = (): UiState => {
  try {
    const u = { ...DEFAULT_UI, ...JSON.parse(localStorage.getItem(KEY) || '{}') };
    if (WORK_TAB[u.view]) u.view = 'work';   // a saved Priorities or Tasks page opens Work
    return u.wiPicked ? u : { ...u, wi: 0 };
  } catch { return DEFAULT_UI; }
};
// Prototype log-in: the role chosen on this browser (no sign-in; see components/Login.tsx).
const USER_KEY = 'whtwin.user.v1';
const LAST_KEY = 'whtwin.lastRole.v1';   // shown as "Last used" on the role page
const loadUser = (): User | null => { try { return JSON.parse(localStorage.getItem(USER_KEY) || 'null'); } catch { return null; } };
const saveUser = (u: User | null) => { try { if (u) { localStorage.setItem(USER_KEY, JSON.stringify(u)); localStorage.setItem(LAST_KEY, u.role); } else localStorage.removeItem(USER_KEY); } catch { /* storage off */ } };
const lastRole = (): string | undefined => { try { return localStorage.getItem(LAST_KEY) || undefined; } catch { return undefined; } };

// UX fix 6: ping the server as soon as the page opens (a sleeping free server starts waking before log-in).
const WAKE: Promise<Meta> = api.meta();
const ONLINE = !!(import.meta as any).env?.VITE_API_BASE;   // online demo: free Render server with ~0.1 CPU
// A seen screen stays fresh for 5 minutes (30 online, where refetching is slow); after any action it is reloaded (I51: the old copy shows meanwhile)
const CACHE_MS = (ONLINE ? 30 : 5) * 60_000;
const CACHE_MAX = 3000;
// I51: the whole week of the clock slider (each hour as Now) loads behind the loading page, this many hours per request
// (fewer online, so a click is never queued behind a long request on the slow free server)
const WEEK_BATCH = ONLINE ? 6 : 24;
// Online demo: pre-load every page at the time on show first, then only the hours next to the clock, one request
// at a time, so the screen the person clicked is not queued behind background work. Local: whole timeline.
const IDLE_MS = ONLINE ? 1500 : 300;   // start pre-loading this long after a screen shows
const BATCH = 8;               // hours per /api/frames request when pre-loading the timeline
const PRELOAD_PAR = ONLINE ? 1 : 2;    // pre-load requests in flight at once
const PRELOAD_NEAR = ONLINE ? 2 : Infinity;   // timeline hours pre-loaded besides the one on show
const PLAY_MS = 2000;          // Play: one hour every 2 s

type Dlg =
  | { kind: 'approve'; c: Card } | { kind: 'dismiss'; c: Card } | { kind: 'task'; init?: TaskInit } | { kind: 'earlier' } | { kind: 'range' }
  | { kind: 'order'; o: OrderDetail } | { kind: 'asn'; a: AsnDetail } | null;

export default function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [frame, setFrame] = useState<Frame | null>(null);
  const [err, setErr] = useState<string>('');
  const [ui, setUi] = useState<UiState>(loadUi);
  const [user, setUser] = useState<User | null>(loadUser);
  // The role always follows the role picked on the log-in page
  useEffect(() => { if (user && ui.role !== user.role) setUi(u => ({ ...u, role: user.role })); }, [user, ui.role]);
  const [rev, setRev] = useState(0); // bump to refetch after an action
  const [dlg, setDlg] = useState<Dlg>(null);
  const [toast, setToast] = useState<{ msg: string; undo: Record<string, unknown> | null } | null>(null);
  const [playing, setPlaying] = useState(false);
  const [help, setHelp] = useState(false);
  // UX fix 12: the guided tour. Seen or skipped is saved per role in whtwin.ui.v1 (tourSeen); a role that has neither gets the welcome card
  const [tour, setTour] = useState<TourRun | null>(null);
  const [bye, setBye] = useState(false);
  const { t, i18n: i18 } = useTranslation();
  // UX fix 16: the language is part of the UI settings (saved in this browser) and switches at once, no reload
  useEffect(() => { const l = ui.lang || 'en'; if (i18.language !== l) i18.changeLanguage(l); }, [ui.lang]);
  const toastTm = useRef<number | undefined>(undefined);

  const set = useCallback((p: Partial<UiState>) => setUi(u => ({ ...u, ...p })), []);
  useEffect(() => { try { localStorage.setItem(KEY, JSON.stringify(ui)); } catch { /* storage off */ } }, [ui]);
  useEffect(() => { document.documentElement.dataset.theme = ui.theme || 'light'; }, [ui.theme]);
  useEffect(() => { document.documentElement.style.setProperty('--fs-scale', String(clampFont(ui.fontScale) / 100)); }, [ui.fontScale]);
  // The server was pinged when the page opened (WAKE below), so a sleeping free server is already waking.
  useEffect(() => { WAKE.then(setMeta).catch((e: Error) => setErr(String(e.message || e))); }, []);

  // ---- Screens (UX fix 6 / 6b): keep the current screen on show, cache every screen seen, pre-load the whole visible
  // timeline (nearest hours first), and scrub live: while the clock moves, a cached hour shows at once.
  // I51: an entry keeps the rev it was loaded at; one from before an action, or older than CACHE_MS, still shows at once
  // while a fresh copy loads, so a loaded hour is never dropped. Hours at Now (the week of the slider) are kept when full.
  const cache = useRef(new Map<string, { f: Frame; at: number; rev: number; now: boolean }>());    // key: time + role + screen (+ screen options)
  const inflight = useRef(new Map<string, Promise<Frame>>());
  const moveDim = useRef<'t' | 'at'>('t');      // which clock moved last: simulated now (t) or the timeline (at)
  const [loading, setLoading] = useState(false);
  const [pre, setPre] = useState<{ n: number; of: number }>({ n: 0, of: 0 });   // timeline hours cached so far
  const query = (p: Partial<FrameQuery> = {}): FrameQuery => ({ t: ui.t, at: ui.at, role: ui.role, view: ui.view, obBy: ui.obBy, obSel: ui.obSel,
    obCap: ui.obCap, arSel: ui.arSel, traceQ: ui.traceQ, trWk: ui.trWk, wi: ui.wi, acH: ui.acH, tlPast: ui.tlPast, tlNext: ui.tlNext, inZone: ui.inZone,
    trF: ui.trF, trSel: ui.trSel, ...p });
  const keyOf = (q: FrameQuery) => JSON.stringify({ ...q, wi: q.view === 'whatif' ? 0 : q.wi });   // What-if fetches its own answer
  const cached = (q: FrameQuery): Frame | null => {
    const hit = cache.current.get(keyOf(q));
    return hit && hit.rev === rev && Date.now() - hit.at < CACHE_MS ? hit.f : null;
  };
  const put = (q: FrameQuery, f: Frame, r = rev) => {
    const k = keyOf(q);
    cache.current.delete(k);    // a refreshed entry counts as the newest
    cache.current.set(k, { f, at: Date.now(), rev: r, now: q.at == null });
    if (cache.current.size > CACHE_MAX) {
      let drop: string | undefined;
      for (const [ck, e] of cache.current) if (!e.now) { drop = ck; break; }   // keep the week of the slider
      cache.current.delete(drop ?? cache.current.keys().next().value!);
    }
  };
  const getFrame = (q: FrameQuery, signal?: AbortSignal): Promise<Frame> => {
    const k = keyOf(q) + '|' + rev, hit = cached(q), r = rev;   // a request from before an action is never reused after it
    if (hit) return Promise.resolve(hit);
    let p = inflight.current.get(k);
    if (!p) {
      const mine: Promise<Frame> = api.frame(q, signal).then(f => { put(q, f, r); return f; })
        .finally(() => { if (inflight.current.get(k) === mine) inflight.current.delete(k); });
      p = mine;
      inflight.current.set(k, p);
      // A cancelled request must not be reused by the next caller for the same hour
      signal?.addEventListener('abort', () => { if (inflight.current.get(k) === mine) inflight.current.delete(k); });
    }
    return p;
  };
  // The hour nearest to q that is already cached, on the clock that is moving (shown while q loads)
  const nearest = (q: FrameQuery): Frame | null => {
    for (let k = 1; k <= 48; k++) for (const s of [-1, 1]) {
      let f: Frame | null;
      if (q.at != null || moveDim.current === 'at') { const a = (q.at ?? q.t) + s * 60 * k; f = cached({ ...q, at: a === q.t ? null : a }); }
      else f = cached({ ...q, t: q.t + s * 60 * k });
      if (f) return f;
    }
    return null;
  };
  const key = keyOf(query());
  useEffect(() => {
    const q = query(), hit = cached(q);
    if (hit) { setFrame(hit); setErr(''); setLoading(false); return; }
    // I51: an older copy of this hour shows at once. After your own action it carries the loading mark until the new
    // copy arrives; one that is only old (other people may have acted) is refreshed quietly if the clock stays here.
    const old = cache.current.get(keyOf(q));
    const quiet = !!old && old.rev === rev;
    if (old) { setFrame(old.f); setErr(''); }
    else { const near = nearest(q); if (near) setFrame(near); }   // keep the nearest cached hour on screen, with the loading mark
    setLoading(!quiet);
    const ac = new AbortController();    // cancelled as soon as the clock moves on: the request is no longer needed
    const tm = window.setTimeout(() => getFrame(q, ac.signal).then(f => { if (!ac.signal.aborted) { setFrame(f); setErr(''); setLoading(false); } })
      .catch(e => { if (!ac.signal.aborted && e.name !== 'AbortError') { if (!quiet) setErr(String(e.message || e)); setLoading(false); } }), quiet ? IDLE_MS : 0);
    return () => { window.clearTimeout(tm); ac.abort(); };
  }, [key, rev]);

  // ---- I51: the whole week of the clock slider. Every hour of the week as Now for the page on show (behind the loading
  // page after log-in), then the role's other own pages in the background, nearest hours first. After that the
  // slider never waits for the server. The server answers fast because its forecasts are pre-computed (forecast_table.py).
  const weekHours = (): number[] => {
    const hs: number[] = [];
    if (meta) for (let h = meta.T0; h <= meta.T1; h += 60) hs.push(h);
    return hs.sort((a, b) => Math.abs(a - ui.t) - Math.abs(b - ui.t));
  };
  const loadWeek = async (view: string, signal: AbortSignal, onBatch?: (n: number) => void) => {
    const r = rev, asQ = (h: number) => query({ view, t: h, at: null });
    const todo = weekHours().filter(h => !cached(asQ(h)));
    for (let i = 0; i < todo.length && !signal.aborted; i += WEEK_BATCH) {
      const b = todo.slice(i, i + WEEK_BATCH);
      const res = await api.framesAt(asQ(b[0]), b, signal);
      res.frames.forEach((f, j) => put(asQ(b[j]), f, r));
      onBatch?.(b.length);
    }
  };
  const weekKey = keyOf(query({ t: 0, at: null }));
  const [week, setWeek] = useState({ key: '', n: 0, of: 0, busy: false });
  useEffect(() => {
    if (!user || !meta) return;
    const ac = new AbortController(), hs = weekHours();
    const n0 = hs.filter(h => cached(query({ t: h, at: null }))).length;
    setWeek({ key: weekKey, n: n0, of: hs.length, busy: n0 < hs.length });
    if (n0 === hs.length) return;
    loadWeek(ui.view, ac.signal, k => setWeek(w => ({ ...w, n: Math.min(w.of, w.n + k) })))
      .catch(() => undefined)   // a failed request: those hours load one by one when shown
      .finally(() => { if (!ac.signal.aborted) setWeek(w => ({ ...w, busy: false })); });
    return () => ac.abort();
  }, [user, meta, weekKey, rev]);
  const weekDone = week.key === weekKey && !week.busy;
  const [opened, setOpened] = useState(false);   // the loading page stays until the opening page's week is loaded (once per log-in)
  useEffect(() => { if (weekDone && week.of > 0) setOpened(true); }, [weekDone, week.of]);
  const [bgBusy, setBgBusy] = useState(false);
  useEffect(() => {
    if (!user || !meta || !weekDone) return;
    const ac = new AbortController();
    const own = (meta.roleViews?.[ui.role] ?? meta.navGroups[0][2]).filter(v => v !== ui.view);
    setBgBusy(true);
    (async () => { for (const v of own) if (!ac.signal.aborted) await loadWeek(v, ac.signal).catch(() => undefined); })()
      .finally(() => { if (!ac.signal.aborted) setBgBusy(false); });
    return () => ac.abort();
  }, [user, meta, weekDone, weekKey, rev]);
  // The other pre-loads below wait for the loading page; online also for the weeks (the free server has little CPU)
  const holdPre = !opened || (ONLINE && (week.busy || bgBusy));

  // Pre-load every page in the menu at the time on show, one at a time, once the current page is on screen,
  // so moving between pages is instant afterwards. Online, the hour pre-loads below wait until this is done.
  const pagesKey = JSON.stringify({ t: ui.t, at: ui.at, role: ui.role, rev });
  const [pagesReady, setPagesReady] = useState('');
  useEffect(() => {
    if (!user || !meta || loading || holdPre) return;
    let stop = false;
    const pages = meta.navGroups.flatMap(g => g[2]).filter(v => v !== ui.view);
    const tm = window.setTimeout(async () => {
      for (const v of pages) {
        if (stop) return;
        if (!cached(query({ view: v }))) await getFrame(query({ view: v })).catch(() => undefined);
      }
      if (!stop) setPagesReady(pagesKey);
    }, IDLE_MS);
    return () => { stop = true; window.clearTimeout(tm); };
  }, [user, meta, loading, pagesKey, holdPre]);
  const hoursOk = (!ONLINE || pagesReady === pagesKey) && !holdPre;

  // Pre-load every hour in the visible timeline, nearest to the current time first, several hours per request.
  const tl = frame && frame.t === ui.t ? frame.timeline : null;
  const baseKey = keyOf(query({ at: null }));
  useEffect(() => {
    if (!user || !tl || !hoursOk) return;
    const ac = new AbortController();
    const from = ui.at ?? ui.t, hours: number[] = [];
    for (let h = Math.ceil(tl.w0 / 60) * 60; h <= tl.w1; h += 60) hours.push(h);
    hours.sort((a, b) => Math.abs(a - from) - Math.abs(b - from));
    hours.splice(PRELOAD_NEAR + 1);
    const asQ = (h: number) => query({ at: h === ui.t ? null : h });
    const todo = hours.filter(h => !cached(asQ(h)));
    setPre({ n: hours.length - todo.length, of: hours.length });
    const batches: number[][] = [];
    for (let i = 0; i < todo.length; i += BATCH) batches.push(todo.slice(i, i + BATCH));
    const worker = async () => {
      for (let b = batches.shift(); b && !ac.signal.aborted; b = batches.shift()) {
        try {
          const r = await api.frames(query(), b.map(h => (h === ui.t ? null : h)), ac.signal);
          r.frames.forEach((f, i) => put(asQ(b[i]), f));
          setPre(p => ({ ...p, n: Math.min(p.of, p.n + b.length) }));
        } catch { return; }
      }
    };
    const tm = window.setTimeout(() => { for (let i = 0; i < PRELOAD_PAR; i++) worker(); }, IDLE_MS);
    return () => { window.clearTimeout(tm); ac.abort(); };
  }, [user, baseKey, tl?.w0, tl?.w1, hoursOk, rev]);

  // Simulated now (prototype controls, Play): keep the next and previous 3 hours ready too
  useEffect(() => {
    if (!user || !frame || !meta || loading || !hoursOk) return;
    let stop = false;
    const tm = window.setTimeout(async () => {
      for (const d of ONLINE ? [60] : [60, -60, 120, -120, 180, -180]) {
        const t = ui.t + d;
        if (stop) return;
        if (t >= meta.T0 && t <= meta.T1) await getFrame(query({ t, at: null })).catch(() => undefined);
      }
    }, IDLE_MS * 3);
    return () => { stop = true; window.clearTimeout(tm); };
  }, [user, frame, loading, key, hoursOk]);

  // Dragging the timeline: move the clock at most once per animation frame; each hour comes from the cache
  const scrub = useRef<{ t: number | null; raf: number }>({ t: null, raf: 0 });
  const onScrub = (t: number | null) => {
    if (t == null) return;
    scrub.current.t = t;
    if (!scrub.current.raf) scrub.current.raf = requestAnimationFrame(() => {
      scrub.current.raf = 0;
      const v = scrub.current.t!;
      moveDim.current = 'at';
      setUi(u => ({ ...u, at: v === u.t ? null : v }));
    });
  };

  const showToast = useCallback((msg: string | null, undo: Record<string, unknown> | null = null) => {
    if (!msg) return;
    setToast({ msg, undo });
    window.clearTimeout(toastTm.current);
    toastTm.current = window.setTimeout(() => setToast(null), 10000);
  }, []);

  // Play: one hour every 2 s, and only once the screen for the current hour is shown (it never skips an hour)
  useEffect(() => {
    if (!playing || !meta || loading || !frame || frame.t !== ui.t) return;
    if (ui.t >= meta.T1) { setPlaying(false); return; }
    getFrame(query({ t: Math.min(meta.T1, ui.t + 60), at: null })).catch(() => undefined);   // load the next hour meanwhile
    const id = window.setTimeout(() => { moveDim.current = 't'; setUi(u => ({ ...u, t: Math.min(meta.T1, u.t + 60), at: null })); }, PLAY_MS);
    return () => window.clearTimeout(id);
  }, [playing, meta, loading, frame, ui.t]);

  // A new screen (other view or role) fades in; moving the clock instead animates numbers and bars between hours.
  const viewEl = useRef<HTMLDivElement>(null);
  const shown = useRef('');
  useEffect(() => {
    if (!frame) return;
    const id = `${frame.view}|${frame.role}`;
    if (shown.current && shown.current !== id && !matchMedia('(prefers-reduced-motion: reduce)').matches)
      viewEl.current?.animate([{ opacity: 0.55 }, { opacity: 1 }], { duration: 180, easing: 'ease-out' });
    shown.current = id;
  }, [frame]);
  useNumberTween(viewEl, !!(frame && user && meta && opened));

  const act = useCallback(async (name: string, body: Record<string, unknown>): Promise<string | void> => {
    try {
      const r = await api.act(name, { t: ui.t, role: ui.role, ...body });
      setRev(x => x + 1);
      showToast(r.toast, r.undo);
    } catch (e) {
      if (e instanceof ApiError) return e.message;
      return i18n.t('common.noBackend');
    }
  }, [ui.t, ui.role, showToast]);

  // ---- Display mode (UX fix 5b): the role's Dashboard after a set time with no input. The app stays mounted underneath.
  const [display, setDisplay] = useState(false);
  const [dash, setDash] = useState<Frame | null>(null);
  const idleMin = IDLE_CHOICES.includes(ui.idleMin) ? ui.idleMin : 2;
  // UX fix 12: no Display mode and no Ask Dymos panel while the welcome card, a tour or the goodbye card is on screen
  const welcome = !!(user && meta && frame && opened) && !ui.tourSeen?.[ui.role] && !tour;
  const touring = welcome || !!tour || bye;
  const touringRef = useRef(touring);
  touringRef.current = touring;
  useEffect(() => { if (touring && ui.asstOpen) set({ asstOpen: false }); }, [touring, ui.asstOpen]);
  const idle = useIdleDisplay({ enabled: !!(user && meta && frame) && opened && ui.idleOn !== false && !touring, ms: idleMin * IDLE_MS_PER_MIN, active: display,
    onStart: () => { if (!touringRef.current) setDisplay(true); }, onStop: () => { setDisplay(false); setDash(null); } });   // next time starts from the current hour
  useEffect(() => {   // keeps updating as the replay clock moves (and after any action)
    if (!display) return;
    let live = true;
    getFrame(query({ view: 'dashboard' })).then(f => { if (live) setDash(f); }).catch(() => undefined)
      .then(() => { if (live && playing && meta && ui.t < meta.T1) getFrame(query({ view: 'dashboard', t: ui.t + 60, at: null })).catch(() => undefined); });   // next hour ready
    return () => { live = false; };
  }, [display, ui.t, ui.at, ui.role, rev]);

  // UX fix 16b: the backend's messages in the current language (translated here, so a language switch needs no refetch)
  const fr = useMemo(() => (frame ? trDeep(frame) : null), [frame, i18.language]);
  const dashT = useMemo(() => (dash ? trDeep(dash) : null), [dash, i18.language]);
  const app: AppT | null = useMemo(() => {
    if (!meta || !frame || !fr) return null;
    const canAct = frame.mode === 'now';
    return {
      meta, frame: fr, ui, set, canAct,
      go: (to: string) => {
        const tab = WORK_TAB[to], view = tab ? 'work' : to;
        const own = meta.roleViews?.[ui.role] ?? meta.navGroups[0][2];   // UX fix 11: a screen under "More" opens More
        set({ view, navOpen: own.includes(view) ? ui.navOpen : { ...ui.navOpen, more: true }, ...(tab ? { workTab: { ...(ui.workTab || {}), [ui.role]: tab } } : {}) });
        window.scrollTo({ top: 0 });
      },
      jump: (t: number) => { set({ t, at: null }); window.scrollTo({ top: 0 }); },
      openOrder: (i: number) => { api.order(i, ui.t, ui.at, ui.role).then(o => setDlg({ kind: 'order', o })).catch(e => showToast(String(e.message))); },
      openAsn: (i: number) => { api.asn(i, ui.t, ui.at, ui.role).then(a => setDlg({ kind: 'asn', a })).catch(e => showToast(String(e.message))); },
      lookup: (q: string) => {
        api.lookup(q).then(r => {
          if (r.kind === 'order') app!.openOrder(r.i!); else if (r.kind === 'asn') app!.openAsn(r.i!); else showToast(r.msg || i18n.t('common.notFound'));
        });
      },
      trace: (q: string) => { setDlg(null); set({ traceQ: q, view: 'trace' }); window.scrollTo({ top: 0 }); },
      approve: (c: Card) => setDlg({ kind: 'approve', c }),
      dismiss: (c: Card) => setDlg({ kind: 'dismiss', c }),
      propose: (c: Card) => { act('propose', { key: c.key }).then(m => m && showToast(m)); },
      tick: (id: string, part: string, done: boolean) => { act('tick', { id, part, done }).then(m => m && showToast(m)); },
      newTask: () => setDlg({ kind: 'task' }),
      newTaskWith: (init: TaskInit) => setDlg({ kind: 'task', init }),
      editTask: (id: string, b: Record<string, unknown>) => act('task-edit', { id, ...b }),
      cancelTask: (id: string) => act('task-cancel', { id }),
      seed: () => { act('seed', {}).then(m => m && showToast(m)); },
      saveCfg: (values: Record<string, number | Record<string, string[]>>) => { act('cfg', { values }).then(m => m && showToast(m)); },
      resetCfg: () => { act('cfg-reset', {}).then(m => m && showToast(m)); },
      displayNow: () => { if (touringRef.current) return; idle.startNow(); document.documentElement.requestFullscreen?.().catch(() => undefined); },
    };
  }, [meta, frame, fr, ui, set, act, showToast, i18.language]);

  if (!user) return <Login last={lastRole()} lang={ui.lang || 'en'} onLang={l => set({ lang: l })} onLogin={u => { saveUser(u); setUser(u); setToast(null); set({ role: u.role, view: 'work', at: null }); }} />;   // UX fix 18: Tasks opens after log-in
  const logout = () => { saveUser(null); setUser(null); setDlg(null); setToast(null); setOpened(false); };
  const retry = () => { setErr(''); api.meta().then(setMeta).catch((e: Error) => setErr(String(e.message || e))); setRev(x => x + 1); };
  if (err && !frame) return (
    <main className="offline"><div className="offline-box">
      <Scene n="not-found" />
      <h1>{t('common.offline.h')}</h1>
      <p>{t('common.offline.p')}</p>
      <button type="button" className="btn pri" onClick={retry}>{t('common.offline.retry')}</button>
      <p className="detail">{t('common.offline.self')} <code>uvicorn app.main:app --port 8000</code> {t('common.offline.folder')}</p>
      <p className="detail">{t('common.offline.details', { err })}</p>
    </div></main>
  );
  if (!app || !meta || !frame || !opened) return <WakeUp progress={app && week.key === weekKey ? week : undefined} />;   // I51: then the week loads

  // The clock label and banner follow the clock at once; the screen below follows when it has loaded.
  const mode: Mode = ui.at == null ? 'now' : ui.at < ui.t ? 'past' : 'next';
  const now = ui.t, vt = ui.at ?? ui.t;
  const setAt = (t: number | null) => { moveDim.current = 'at'; set({ at: t == null || t === ui.t ? null : t }); };
  const setT = (t: number) => { moveDim.current = 't'; set({ t: Math.min(meta.T1, Math.max(meta.T0, t)), at: null }); };
  const step = (dm: number) => setT(ui.t + dm);
  const isDark = ui.theme === 'dark';
  const startTour = (kind: 'short' | 'full' | 'screen' | 'all') => {
    setHelp(false); setBye(false); setDisplay(false);
    const own = meta.roleViews?.[ui.role] ?? meta.navGroups[0][2];
    setTour(kind === 'short' ? shortTour(ui.role) : kind === 'full' ? fullTour(ui.role, own) : kind === 'all' ? allTour(own) : screenTour(ui.role, frame.view));
  };
  const View = SCREENS[frame.view] || Shift;
  const ownViews = meta.roleViews?.[ui.role] ?? meta.navGroups[0][2];
  const moreViews = meta.navGroups.flatMap(g => g[2]).filter(k => !ownViews.includes(k));
  const moreOpen = ui.navOpen.more === true || moreViews.includes(ui.view);   // remembered in whtwin.ui.v1; always open on a More screen
  const navItem = ([k, n]: [string, string]) => (
    <button type="button" onClick={() => app.go(k)} aria-current={ui.view === k ? 'page' : undefined}>
      {t(`nav.views.${k}`, { defaultValue: n })}{k === 'work' && (frame.workBadge ?? 0) > 0 && <span className="badge" aria-label={t('nav.workBadge', { n: fmt(frame.workBadge ?? 0) })}>{fmt(frame.workBadge ?? 0)}</span>}
    </button>
  );

  return (
    <AppCtx.Provider value={app}>
      <section className="proto" id="proto" aria-label={t('nav.proto.label')}>
        <div className="proto-in" hidden={ui.protoHidden}>
          <div className="proto-row"><span className="proto-lab">{t('nav.proto.label')} <span className="muted">· {t('nav.proto.notProduct')}</span></span>
            <span className="muted" role="status">{weekDone ? t('nav.proto.weekReady') : t('nav.proto.weekLoading', { n: fmt(week.n), of: fmt(week.of) })}</span>
            <button className="theme-btn" type="button" aria-pressed={isDark} onClick={() => set({ theme: isDark ? 'light' : 'dark' })}>{isDark ? t('nav.proto.light') : t('nav.proto.dark')}</button>
            {frame.mode === 'now' && <button className="theme-btn" type="button" onClick={() => app.seed()}>{t('nav.proto.seed')}</button>}
            {/* moved here from the sidebar (UX fix 5) so the Dashboard fits one screen; tasks and decisions are saved on the backend */}
            <button className="theme-btn" type="button" title={t('nav.proto.resetTip')} onClick={() => { if (confirm(t('nav.proto.resetAsk'))) api.act('reset', {}).then(() => { set({ t: DEFAULT_UI.t, at: null, view: 'work', tourSeen: {} }); setRev(x => x + 1); }); }}>{t('nav.proto.reset')}</button>
            <button className="theme-btn" type="button" aria-expanded="true" onClick={() => set({ protoHidden: true })}>{t('nav.proto.hide')}</button>
          </div>
          <div className="clock">
            <div className="now"><small>{t('nav.proto.now')}</small>{when(now)}</div>
            <button type="button" aria-label={t('nav.proto.back')} onClick={() => step(-60)}>{t('nav.proto.minus')}</button>
            <input type="range" min={meta.T0} max={meta.T1} step={60} value={ui.t} aria-label={t('nav.proto.slider')} onChange={e => setT(+e.target.value)} />
            <button type="button" aria-label={t('nav.proto.fwd')} onClick={() => step(60)}>{t('nav.proto.plus')}</button>
            <button type="button" onClick={() => setPlaying(p => !p)}>{playing ? t('nav.proto.pause') : t('nav.proto.play')}</button>
            <div className="days">{meta.days.map(([d]) => <button key={d} type="button" className={dayOf(ui.t) === d ? 'on' : ''} onClick={() => setT(d * 1440 + 540)}>{dayN(d)}</button>)}</div>
          </div>
        </div>
        <button type="button" className="proto-tab" aria-expanded="false" hidden={!ui.protoHidden} onClick={() => set({ protoHidden: false })}>{t('nav.proto.label')} <Icon n="chevron-down" size={16} /></button>
      </section>

      {/* UX fix 6: slim header (app, role, clock, Replay the week, ?); the timeline opens below it */}
      <header className={`top${ui.tlOpen ? ' open' : ''}`}>
        <div className="top-row">
          <div className="brand"><img className="mark" src={MARK} width={32} height={32} alt="" />
            <div className="brand-txt"><b>Dymos</b><span className="brand-role">{t(`login.roles.${meta.roles[ui.role] ? ui.role : frame.role}.name`)}</span></div>
            <button type="button" className="tl-btn sm" onClick={logout}>{t('nav.logout')}</button></div>
          <div className="tl-head">
            {mode !== 'now' && <span className={`tl-mode ${mode}`}>{mode === 'past' ? t('nav.lookingBack') : t('nav.projection')}</span>}
            <span className="tl-time num" aria-live="polite">{when(vt)}</span>
            {loading && <span className="tl-loading" role="status" aria-label={t('nav.loadingHour')} title={t('nav.loadingHour')} />}
            <button type="button" className="tl-btn" data-tour="replay" aria-expanded={ui.tlOpen} aria-controls="tl-panel" onClick={() => set({ tlOpen: !ui.tlOpen })}>
              <Icon n="replay" size={16} /> {t('nav.replay')}</button>
            <button type="button" className="tl-btn help-btn" aria-expanded={help} aria-controls="help-panel" aria-label={t('nav.helpAria')} onClick={() => setHelp(h => !h)}>?</button>
            {!display && <AskButton />}
          </div>
        </div>
        {ui.tlOpen && (
          <div className="tl-panel" id="tl-panel">
            <div className="tl-tools">
              <span className="tl-legend">{t('nav.tl.past')} &nbsp;|&nbsp; <span style={{ color: 'var(--gold)' }}><Term w="Expected" /> {t('nav.tl.pace')}</span>{vt < frame.timeline.w0 ? ` · ${t('nav.tl.before')}` : ''}
                <span className="tl-ready" data-cached={`${pre.n}/${pre.of}`}> · {pre.of && pre.n >= pre.of ? (ONLINE ? t('nav.tl.nearReady') : t('nav.tl.allReady')) : t('nav.tl.loading', { n: fmt(pre.n), of: fmt(pre.of) })}</span></span>
              <button type="button" className="tl-btn" onClick={() => setDlg({ kind: 'earlier' })}>{t('nav.tl.earlier')}</button>
              <button type="button" className="tl-btn" aria-haspopup="dialog" onClick={() => setDlg({ kind: 'range' })}>{t('nav.tl.range')}</button>
              <button type="button" className="tl-btn done" onClick={() => set({ tlOpen: false })}>{t('common.done')}</button>
            </div>
            <div title={t('nav.tl.keys')}><Timeline tl={fr!.timeline} at={ui.at} mode={mode} onSet={setAt} onDrag={onScrub} /></div>
          </div>
        )}
        {help && <Help onClose={() => setHelp(false)} onTour={startTour} />}
        <div className={`loadbar${loading ? ' on' : ''}`} aria-hidden="true" />
      </header>
      {mode === 'past' && <div className="replay-banner" role="status"><div><b>{t('nav.banner.past', { when: when(vt) })}</b> {t('nav.banner.pastNote')}
        <button type="button" className="btn sm" onClick={() => setAt(null)}>{t('nav.backNow')}</button></div></div>}
      {mode === 'next' && <div className="replay-banner next" role="status"><div><b>{t('nav.banner.next', { when: when(vt) })}</b>{' '}
        {meta.projViews.includes(ui.view) ? t('nav.banner.dashed') : t('nav.banner.noProj')}
        <button type="button" className="btn sm" onClick={() => setAt(null)}>{t('nav.backNow')}</button></div></div>}

      <div className={`shell${frame.view === 'dashboard' ? ' dash-shell' : ''}${frame.view === 'work' ? ' work-shell' : ''}${ui.asstOpen && !display && !touring ? ' asst-on' : ''}`}>
        <nav className="side" aria-label={t('nav.screens')}>
          {/* UX fix 11: the role's own screens first (Home first, no headings), then the rest under "More", collapsed until opened */}
          <ul className="nlist" id="ng-mine" aria-label={t('nav.groups.mine')}>{ownViews.map(k => <li key={k}>{navItem(meta.views.find(v => v[0] === k)!)}</li>)}</ul>
          <button type="button" className="ngrp nmore" aria-expanded={moreOpen} aria-controls="ng-more" onClick={() => set({ navOpen: { ...ui.navOpen, more: !moreOpen } })}>
            <span>{t('nav.groups.more')} <span className="gcount">({moreViews.length})</span></span><span className="chev" aria-hidden="true"><Icon n="chevron-down" size={16} /></span>
          </button>
          <ul className="nlist" id="ng-more" hidden={!moreOpen}>{moreViews.map(k => <li key={k}>{navItem(meta.views.find(v => v[0] === k)!)}</li>)}</ul>
        </nav>
        <main id="main">
          <div className="mobile-nav" aria-label={t('nav.screens')}>{[...ownViews, ...moreViews].map(k => <Fragment key={k}>{navItem(meta.views.find(v => v[0] === k)!)}</Fragment>)}</div>
          <div id="view" ref={viewEl} aria-busy={loading} data-vt={frame.at ?? frame.t}>
            <View />
          </div>
        </main>
        {!display && !touring && <Assistant />}   {/* UX fix 15e: a third column from 1280 px (the page moves over); narrower, slides over the page */}
      </div>

      {dlg?.kind === 'approve' && <ApproveDialog c={dlg.c} t={ui.t} meta={meta} onClose={() => setDlg(null)} onSubmit={b => act('approve', { key: dlg.c.key, ...b })} />}
      {dlg?.kind === 'dismiss' && <DismissDialog c={dlg.c} onClose={() => setDlg(null)} onSubmit={(reason, details) => act('dismiss', { key: dlg.c.key, reason, details })} />}
      {dlg?.kind === 'task' && <NewTaskDialog t={ui.t} role={ui.role} meta={meta} init={dlg.init} onClose={() => setDlg(null)} onSubmit={b => act('task', b)} />}
      {dlg?.kind === 'earlier' && <EarlierDialog t={ui.t} at={frame.at} T0={meta.T0} onClose={() => setDlg(null)} onGo={v => setAt(v)} />}
      {dlg?.kind === 'range' && <RangeDialog meta={meta} tlPast={ui.tlPast} tlNext={ui.tlNext} onClose={() => setDlg(null)}
        onApply={(p, n) => { set({ tlPast: p, tlNext: n, at: null }); showToast(t('nav.tl.rangeDone')); }} />}
      {dlg?.kind === 'order' && <OrderDialog o={trDeep(dlg.o)} onClose={() => setDlg(null)} onTrace={c => app.trace(c)} />}
      {dlg?.kind === 'asn' && <AsnDialog a={trDeep(dlg.a)} onClose={() => setDlg(null)} />}

      {display && dashT && (
        <DisplayMode time={when(ui.at ?? ui.t)}>
          <AppCtx.Provider value={{ ...app, frame: dashT, go: () => undefined }}><Dashboard big /></AppCtx.Provider>
        </DisplayMode>
      )}

      {/* UX fix 12: the welcome card (first log-in per role), the tour, and Pallet Pal's goodbye after a skip */}
      {welcome && !display && <Welcome role={ui.role} roleName={t(`login.roles.${ui.role}.name`)} dark={isDark}
        onTake={() => { set({ tourSeen: { ...(ui.tourSeen || {}), [ui.role]: 'seen' } }); startTour('short'); }}
        onSkip={() => { set({ tourSeen: { ...(ui.tourSeen || {}), [ui.role]: 'skipped' } }); setBye(true); }} />}
      {tour && <Tour key={JSON.stringify(tour.chapters.map(c => c.steps.map(s => s.id)))} run={tour} dark={isDark} view={frame.view} loading={loading} go={app.go}
        onEnd={how => { setTour(null); if (how === 'skip') setBye(true); }} />}
      {bye && !tour && <Bye dark={isDark} onClose={() => setBye(false)} />}

      <div className="toast" role="status" aria-live="polite" hidden={!toast}>
        <span>{tx(toast?.msg)}</span>
        {toast?.undo && <button type="button" onClick={() => { const u = toast.undo; setToast(null); api.act('undo', { token: u }).then(() => setRev(x => x + 1)); }}>{t('common.undo')}</button>}
      </div>
    </AppCtx.Provider>
  );
}

