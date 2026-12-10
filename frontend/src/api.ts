// Thin client for the Python backend. In development Vite proxies /api to http://localhost:8000.
import { isMsg, tx } from './i18n';
import type { ActionResult, AsnDetail, AsstAnswer, AsstStatus, Frame, Meta, OrderDetail } from './types';

const BASE = (import.meta as any).env?.VITE_API_BASE ?? '';

export class ApiError extends Error {}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(BASE + path, { headers: { 'Content-Type': 'application/json' }, ...init });
  if (!r.ok) {
    let msg = `${r.status} ${r.statusText}`;
    try { const j = await r.json(); if (j && j.detail) msg = typeof j.detail === 'string' ? j.detail : isMsg(j.detail) ? tx(j.detail) : JSON.stringify(j.detail); } catch { /* not JSON */ }
    throw new ApiError(msg);
  }
  return r.json() as Promise<T>;
}

const qs = (o: Record<string, unknown>) =>
  Object.entries(o).filter(([, v]) => v !== undefined && v !== null && v !== '').map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`).join('&');

export interface FrameQuery {
  t: number; at: number | null; role: string; view: string;
  obBy?: string; obSel?: string | null; obCap?: number; arSel?: string | null; traceQ?: string; trWk?: boolean; wi?: number; acH?: number;
  tlPast?: string; tlNext?: string; inZone?: string | null; trF?: string; trSel?: string | null;
}

export const api = {
  meta: () => req<Meta>('/api/meta'),
  frame: (q: FrameQuery, signal?: AbortSignal) => req<Frame>(`/api/frame?${qs({ ...q })}`, { signal }),
  frames: (q: FrameQuery, ats: (number | null)[], signal?: AbortSignal) =>
    req<{ frames: Frame[] }>(`/api/frames?${qs({ ...q, at: undefined, ats: ats.map(a => (a == null ? 'now' : a)).join(',') })}`, { signal }),
  // I51: several simulated nows (each hour as Now) in one response, for loading the whole week of the clock slider
  framesAt: (q: FrameQuery, ts: number[], signal?: AbortSignal) =>
    req<{ frames: Frame[] }>(`/api/frames?${qs({ ...q, at: undefined, ts: ts.join(',') })}`, { signal }),
  order: (i: number, t: number, at: number | null, role: string) => req<OrderDetail>(`/api/order/${i}?${qs({ t, at, role })}`),
  asn: (i: number, t: number, at: number | null, role: string) => req<AsnDetail>(`/api/asn/${i}?${qs({ t, at, role })}`),
  lookup: (q: string) => req<{ kind: 'order' | 'asn' | null; i?: number; msg?: string }>(`/api/lookup?${qs({ q })}`),
  whatif: (wi: number | string, prev: number) => req<any>(`/api/whatif?${qs({ wi: String(wi), prev })}`),   // wi as typed; the backend parses it
  act: (name: string, body: Record<string, unknown>) => req<ActionResult>(`/api/actions/${name}`, { method: 'POST', body: JSON.stringify(body) }),
  // Ask Dymos (UX fix 15): a key pasted in Settings goes in X-User-Key with each question; the backend never stores or logs it
  assistantStatus: (view: string, role: string) => req<AsstStatus>(`/api/assistant/status?${qs({ view, role })}`),
  ask: (body: Record<string, unknown>, key?: string) => req<AsstAnswer>('/api/assistant', {
    method: 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json', ...(key ? { 'X-User-Key': key } : {}) } }),
  login: (name: string, password: string) => req<{ name: string; role: string }>('/api/login', { method: 'POST', body: JSON.stringify({ name, password }) }),
};
