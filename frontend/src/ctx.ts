// App-wide context: the current frame, metadata, UI settings and the actions screens can trigger.
import { createContext, useContext } from 'react';
import type { Card, Frame, Meta } from './types';

export interface UiState {
  t: number; at: number | null; role: string; view: string; theme: string | null; fontScale: number;
  // tlOpen: Replay the week expanded (UX fix 6)
  tlPast: string; tlNext: string; tlOpen: boolean; protoHidden: boolean; navOpen: Record<string, boolean>; othersOpen: boolean;
  obBy: string; obSel: string | null; obCap: number; arSel: string | null; traceQ: string; trWk: boolean; wi: number; wiPicked?: boolean; acH: number;
  // UX fix 5b: show the Dashboard when idle (per browser), after idleMin minutes
  idleOn: boolean; idleMin: number;
  inZone: string | null;
  lang?: string;
  workTab?: Record<string, string>;   // UX fix 17: the Work tab picked last, per role ('decide' | 'progress' | 'done')       // UX fix 16: 'en' or 'zh' (Settings › Display and the log-in page)
  tourSeen?: Record<string, string>;   // UX fix 12: per role, 'seen' or 'skipped' (no entry: the welcome card shows once)
  asstOpen?: boolean;   // UX fix 15: Ask Dymos panel open (remembered in this browser)
  // UX fix 13: Trends filters ("from-to|flow|fwd|ctry|late"), the bar opened below the sections, open tabs
  trF: string; trSel: string | null; trTabA: string; trTabB: string;   // UX fix 5c: Inbound received list filtered to one putaway zone (from the Dashboard)
}

export interface App {
  meta: Meta;
  frame: Frame;
  ui: UiState;
  set: (patch: Partial<UiState>) => void;
  go: (view: string) => void;
  jump: (t: number) => void;
  openOrder: (i: number) => void;
  openAsn: (i: number) => void;
  lookup: (q: string) => void;
  trace: (q: string) => void;
  approve: (c: Card) => void;
  dismiss: (c: Card) => void;
  propose: (c: Card) => void;
  tick: (id: string, part: string, done: boolean) => void;
  newTask: () => void;
  newTaskWith: (init: { title?: string; assign?: string[]; note?: string }) => void;   // a task started filled in (Trends cards, UX fix 13)
  // Tasks page (UX fix 4): resolve to an error message, or nothing when it worked (the toast says what changed)
  editTask: (id: string, b: { due?: number | null; clearDue?: boolean; assign?: string[]; note?: string }) => Promise<string | void>;
  cancelTask: (id: string) => Promise<string | void>;
  seed: () => void;
  saveCfg: (values: Record<string, number | Record<string, string[]>>) => void;
  resetCfg: () => void;
  displayNow?: () => void;   // UX fix 5b: start Display mode by hand (Dashboard button)
  canAct: boolean;
}

export const AppCtx = createContext<App | null>(null);
export const useApp = (): App => {
  const a = useContext(AppCtx);
  if (!a) throw new Error('AppCtx missing');
  return a;
};

// Text size limits for Settings › Display. The maximum was checked so no text leaves its box on any screen (1440 and 800 px).
export const FONT_SCALE = { min: 100, max: 125, step: 5 };
export const clampFont = (v: unknown) => Math.min(FONT_SCALE.max, Math.max(FONT_SCALE.min, Math.round(Number(v) || 100)));
