// UX fix 16: several languages. All UI text lives in locales/en.json and locales/zh.json, grouped by screen.
// Text the backend writes comes as { key, params } (a Msg) and is translated here from the same files.
// Rule IDs, forwarder and country codes, ASN, order and carton numbers and other data values are never translated:
// they reach the text as plain string params.
import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import en from './locales/en.json';
import zh from './locales/zh.json';
import type { Msg, Txt } from './types';

export const LANGS: [string, string][] = [['en', 'English'], ['zh', '中文']];
/** Languages whose translation a reader has not checked yet (Settings marks them "translation in review"). */
export const IN_REVIEW = ['zh'];
/** Intl locale for numbers and dates in each language. */
export const LOCALE: Record<string, string> = { en: 'en-US', zh: 'zh-CN' };
const DATE_LOCALE: Record<string, string> = { en: 'en-GB', zh: 'zh-CN' };

const saved = (): string => {
  try { const l = JSON.parse(localStorage.getItem('whtwin.ui.v1') || '{}').lang; return LANGS.some(x => x[0] === l) ? l : 'en'; } catch { return 'en'; }
};

i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, zh: { translation: zh } },
  lng: saved(), fallbackLng: 'en', interpolation: { escapeValue: false }, returnNull: false,
});
document.documentElement.lang = i18n.language === 'zh' ? 'zh-CN' : 'en';
i18n.on('languageChanged', l => { document.documentElement.lang = l === 'zh' ? 'zh-CN' : 'en'; });

export default i18n;
export const lang = () => (i18n.language === 'zh' ? 'zh' : 'en');
export const locale = () => LOCALE[lang()];

// ---- Numbers, days and times with Intl in the current language. Time is whole minutes since Sat 1 Aug 2026 00:00.
export const num = (n: number, digits?: number) =>
  new Intl.NumberFormat(locale(), digits == null ? { maximumFractionDigits: 3 } : { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(n);
const date = (d: number) => new Date(Date.UTC(2026, 7, 1 + d));
const dfmt = (o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat(DATE_LOCALE[lang()], { timeZone: 'UTC', ...o });
/** "Fri 21 Aug" / "8月21日周五" */
export const dayLong = (d: number) => dfmt({ weekday: 'short', day: 'numeric', month: 'short' }).format(date(d));
/** "Fri 21" / "21日周五" */
export const dayShort = (d: number) => dfmt({ weekday: 'short', day: 'numeric' }).format(date(d));
/** "Fri" / "周五" */
export const weekday = (d: number) => dfmt({ weekday: 'short' }).format(date(d));
export const hm = (t: number) => {
  const m = ((t % 1440) + 1440) % 1440;
  return String(Math.floor(m / 60)).padStart(2, '0') + ':' + String(Math.floor(m % 60)).padStart(2, '0');
};
export const whenT = (t: number) => `${dayLong(Math.floor(t / 1440))} ${hm(t)}`;
/** "2 h 5 min" / "2 小时 5 分钟" */
export const dur = (m: number) => (m < 60 ? i18n.t('common.min', { n: m }) : i18n.t('common.h', { n: Math.floor(m / 60) }) + (m % 60 ? ' ' + i18n.t('common.min', { n: m % 60 }) : ''));
export const list = (xs: string[]) => new Intl.ListFormat(locale(), { style: 'narrow', type: 'unit' }).format(xs);

// ---- Backend messages
// A backend message has exactly these fields (backend/app/i18n.py wire()); cards and rows also have a `key`, so check them all
export const isMsg = (v: unknown): v is Msg => !!v && typeof v === 'object' && !Array.isArray(v) && typeof (v as Msg).key === 'string'
  && 'params' in (v as object) && Object.keys(v as object).every(k => k === 'key' || k === 'params' || k === 'rich');

/** One message param in the current language. Typed params: {d} day, {ds} short day, {wd} weekday, {w} day and time,
 *  {hm} time, {f, n} number with n decimals, {m} duration in minutes, an array (joined with common.sep), a nested Msg, or a number. */
function param(name: string, v: any): unknown {
  if (v == null) return '';
  if (typeof v === 'number') return name === 'count' ? v : num(v);
  if (typeof v === 'string') return v;
  if (Array.isArray(v)) return v.map(x => String(param('', x))).join(i18n.t('common.sep'));
  if (isMsg(v)) return tx(v);
  if ('d' in v) return dayLong(v.d);
  if ('ds' in v) return dayShort(v.ds);
  if ('wd' in v) return weekday(v.wd);
  if ('w' in v) return v.w == null ? '—' : whenT(v.w);
  if ('hm' in v) return hm(v.hm);
  if ('f' in v) return num(v.f, v.n ?? 1);
  if ('m' in v) return dur(v.m);
  return String(v);
}

/** Backend text (plain string or Msg) in the current language, as plain text (<b> tags removed). */
export function tx(v: Txt | null | undefined): string {
  return txb(v).replace(/<\/?b>/g, '');
}
/** A whole backend response in the current language: every Msg becomes text, a rich Msg becomes [text, bold] segments.
 *  Run at render time (not when fetched), so switching the language needs no new request. */
export function trDeep<T>(v: T): T {
  if (v == null || typeof v !== 'object') return v;
  if (isMsg(v)) {
    if (!(v as Msg & { rich?: boolean }).rich) return tx(v) as unknown as T;
    return txb(v).split(/(<b>.*?<\/b>)/).filter(Boolean)
      .map(s => (s.startsWith('<b>') ? [s.slice(3, -4), true] : [s, false])) as unknown as T;
  }
  if (Array.isArray(v)) return v.map(trDeep) as unknown as T;
  const o: Record<string, unknown> = {};
  for (const [k, x] of Object.entries(v as Record<string, unknown>)) o[k] = trDeep(x);
  return o as T;
}

/** Like tx but keeps <b>…</b> for rich text. */
export function txb(v: Txt | null | undefined): string {
  if (v == null) return '';
  if (typeof v === 'string') return v;
  if (!isMsg(v)) return String(v);
  if (v.key === 'common.firstSentence') {   // the first sentence of a card's reason, cut after translating
    const s = txb(v.params?.v as Txt), m = s.match(/^.*?(\.(?= )|。)/);
    return m ? m[0] : s;
  }
  const p: Record<string, unknown> = {};
  for (const [k, x] of Object.entries(v.params || {})) p[k] = param(k, x);
  if (p.count != null && typeof p.count === 'number') p.n = p.n ?? num(p.count);
  return i18n.t(v.key, p) as string;
}
