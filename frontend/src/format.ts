// Small time and number helpers for labels the frontend draws itself (timeline, dialogs).
// Time is whole minutes since Sat 1 Aug 2026 00:00, as in the backend. UX fix 16: Intl in the current language.
import { dayLong, dayShort, hm, num, whenT } from './i18n';

export const dayOf = (t: number) => Math.floor(t / 1440);
export const dayLabel = (d: number) => dayLong(d);
export const dayN = (d: number) => dayShort(d);
export const hhmm = (t: number) => hm(t);
export const when = (t: number | null | undefined) => (t == null ? '—' : whenT(t));
export const fmt = (n: number) => num(Number(n));
