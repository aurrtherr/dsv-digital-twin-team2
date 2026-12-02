// UX fix 5b: Dashboard as the idle screen. After a set time with no input, the role's Dashboard fills the window
// (no sidebar, header or prototype controls, larger numbers). Any mouse movement, click, key, scroll or touch returns
// to the screen and scroll position the person left: the app stays mounted underneath, so nothing is lost.
import { type ReactNode, useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';

/** Milliseconds per "minute" of the idle setting. Kept as a constant so tests can shorten it; 60 000 in the product. */
export const IDLE_MS_PER_MIN = 60_000;
export const IDLE_CHOICES = [1, 2, 5, 10, 15];
const GRACE_MS = 700;        // inputs right after Display mode starts do not count (the browser re-sends pointer events)
const MOVE_PX = 3;           // a pointer has to really move, not just be re-reported where it already was

// Text fields someone has typed into, with the value they had before the typing started
const typed = new Map<HTMLInputElement | HTMLTextAreaElement, string>();
const startVal = new WeakMap<EventTarget, string>();
const isText = (el: EventTarget | null): el is HTMLInputElement | HTMLTextAreaElement =>
  el instanceof HTMLTextAreaElement || (el instanceof HTMLInputElement && !['range', 'checkbox', 'radio', 'button', 'submit', 'reset', 'color', 'file'].includes(el.type));

/** True while something is open that Display mode must not interrupt. */
function busy(): boolean {
  if (document.querySelector('dialog[open], .tpanel, .tour, [aria-modal="true"]')) return true;
  // a form with typed text: a field someone typed into that still differs from what it held before
  for (const [el, v] of typed) {
    if (!el.isConnected || el.value === v) typed.delete(el);
    else return true;
  }
  return false;
}

/** Starts Display mode after `ms` with no input; any input during Display mode stops it. */
export function useIdleDisplay({ enabled, ms, active, onStart, onStop }: { enabled: boolean; ms: number; active: boolean; onStart: () => void; onStop: () => void }) {
  const last = useRef(Date.now());
  const since = useRef(0);          // when Display mode started
  const pos = useRef<[number, number] | null>(null);
  const down = useRef(false);       // a slider (or anything) is being dragged
  const st = useRef({ enabled, ms, active, onStart, onStop });
  st.current = { enabled, ms, active, onStart, onStop };

  useEffect(() => {
    const input = (e: Event) => {
      if (e.type === 'focusin') { if (isText(e.target) && !typed.has(e.target)) startVal.set(e.target, e.target.value); return; }
      if (e.type === 'input') { if (isText(e.target) && !typed.has(e.target)) typed.set(e.target, startVal.get(e.target) ?? ''); last.current = Date.now(); return; }
      if (e.type === 'pointermove' || e.type === 'mousemove') {
        if ((e as MouseEvent).buttons === 0) down.current = false;
        const m = e as MouseEvent, p = pos.current;
        pos.current = [m.screenX, m.screenY];
        if (p && Math.abs(p[0] - m.screenX) < MOVE_PX && Math.abs(p[1] - m.screenY) < MOVE_PX) return;
        // moving over Display mode's own bar (to reach "Full screen") does not end it
        if (st.current.active && (e.target as Element | null)?.closest?.('.dm-bar')) return;
      }
      if (e.type === 'pointerdown') down.current = true;
      if (['pointerup', 'pointercancel', 'touchend', 'touchcancel'].includes(e.type)) down.current = false;
      last.current = Date.now();
      if (st.current.active && Date.now() - since.current > GRACE_MS) {
        if ((e.target as Element | null)?.closest?.('.dm-bar') && e.type !== 'keydown') return;   // clicks on its own buttons
        if (e.cancelable && ['wheel', 'keydown', 'touchstart'].includes(e.type)) e.preventDefault();   // the input only wakes the app
        st.current.onStop();
      }
    };
    const evs = ['mousemove', 'pointermove', 'pointerdown', 'pointerup', 'pointercancel', 'keydown', 'wheel', 'touchstart', 'touchend', 'touchcancel',
      'scroll', 'focusin', 'input'];
    evs.forEach(n => window.addEventListener(n, input, { capture: true, passive: !['wheel', 'keydown', 'touchstart'].includes(n) }));
    const id = window.setInterval(() => {
      const s = st.current;
      if (!s.enabled || s.active || down.current) return;
      if (Date.now() - last.current >= s.ms) {
        if (busy()) return;
        since.current = Date.now();
        s.onStart();
      }
    }, 250);
    return () => { evs.forEach(n => window.removeEventListener(n, input, { capture: true })); window.clearInterval(id); };
  }, []);

  // Started by hand (button): give the hand time to leave the mouse
  return { startNow: () => { since.current = Date.now(); last.current = Date.now(); st.current.onStart(); } };
}

export function DisplayMode({ children, time }: { children: ReactNode; time: string }) {
  const { t } = useTranslation();
  useEffect(() => {
    const html = document.documentElement, prev = html.style.overflow;
    html.style.overflow = 'hidden';                // the page underneath keeps its scroll position
    return () => {
      html.style.overflow = prev;
      if (document.fullscreenElement) document.exitFullscreen().catch(() => undefined);
    };
  }, []);
  const full = () => {
    const el = document.documentElement;
    if (document.fullscreenElement) document.exitFullscreen().catch(() => undefined);
    else el.requestFullscreen?.().catch(() => undefined);
  };
  return (
    <div className="display" role="region" aria-label={t('common.display.aria')}>
      <div className="dm-body">{children}</div>
      <div className="dm-bar">
        <span>{t('common.display.bar')} · <span className="num">{time}</span></span>
        <button type="button" className="btn sm" onClick={full}>{document.fullscreenElement ? t('common.display.leaveFull') : t('common.display.full')}</button>
      </div>
    </div>
  );
}
