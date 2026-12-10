// Shapes of the JSON the Python backend returns (see backend/app/screens/).

/** UX fix 16: text the backend writes, as a message key and its values; the frontend translates it (i18n.ts). */
export interface Msg { key: string; params?: Record<string, unknown> }
export type Txt = string | Msg;

export type Rich = [string, boolean][];
export type Tag = [string, string]; // [css class, text]
export type Mode = 'now' | 'past' | 'next';
export type Status = 'ok' | 'soon' | 'act' | 'info' | 'review';   // UX fix 8: OK, Coming up, Act now, Info; Review = past planned day only (I46)

export interface Role { name: string; short: string }

export interface Meta {
  T0: number; T1: number;
  roles: Record<string, Role>;
  assign: Record<string, Role>;
  views: [string, string][];
  navGroups: [string, string, string[]][];
  roleViews: Record<string, string[]>;   // UX fix 11: each role's own screens, Home first; the rest go under "More"
  projViews: string[];
  cfgMeta: [string, string, string, string, number, number, number][];
  cfgDef: Record<string, number>;
  tlPast: Record<string, string>;
  tlNext: Record<string, string>;
  days: [number, string][];
}

// ---------- charts
/** Hover detail on charts (UX fix 5d): a head, one row per series (legend colour, name, value), the comparison. */
export interface Tip { head: string; rows: { name: string; val: string; col?: string | null; proj?: boolean }[]; cmp?: string | null; note?: string }
export type TipAt = Tip & { x: number };

export interface DayChart {
  type: 'day'; t0: number; t1: number; t: number; val: number; st: Status;
  today: [number, number][]; base: [number, number][]; after: [number, number][];
  aria: string; t0Lab: string; nowLab: string; t1Lab: string; hover?: TipAt[];
}
export interface WeekBars {
  type: 'week'; bars: { label: string; valText: string; frac: number; good: boolean; current: boolean; tip?: Tip }[];
  refFrac: number | null; info: boolean; aria: string; refLab: string; badLab: string;
}
export interface ProjChart {
  type: 'proj'; hist: [number, number][]; proj: [number, number, number, number][];
  t0: number; t1: number; now: number; marks?: [number, string][];
}
export interface OnTimeChart { type: 'ontime'; done: number; mid: number | null; mn: number | null; mx: number | null; target: number; doneText: string; midText: string }
export interface DockChart { type: 'dock'; points: { asn: string; atHH: string; left: number; type: string }[]; nowLab: string; endLab: string }

export interface Kpi {
  lab: string; valText: string; st: Status; icon: string; word: string; cmp: string; def: string;
  go: string | null; goLab: string | null; chart: DayChart | WeekBars | null; tip?: Tip;
}
export interface ProjCard { lab: string; val: { main: string; sub: string | null }; foot: string; st: Status; chart: ProjChart | OnTimeChart | DockChart | null }
export interface ProjKpis { cards: ProjCard[]; legend: string }

export interface BarsRow { label: string; sub?: string; vals: number[]; faint?: boolean; hl?: boolean; colors: string[]; tips: string[]; valLabels?: string[];
  head?: string; usual?: (string | null)[]; cmp?: (string | null)[]; pick?: string }
export interface BarsSpec { label: string; max: number; grid: [number, string][]; rows: BarsRow[]; ref: number | null; refLabel: string | null; names?: string[] | null; above?: boolean }

export interface HBars { kind: 'hbars'; rows: { nm: string; n: number; nText: string; frac: number }[]; cls: string }

// ---------- cards and tasks
export type Controls =
  | { kind: 'outcome'; k: string; text: string }
  | { kind: 'next' }
  | { kind: 'propose' }
  | { kind: 'waitPropose'; who: string }
  | { kind: 'owner'; early: boolean }
  | { kind: 'viewOnly'; who: string };

export interface Card {
  key: string; rule: string; sev: string; sevCls: string; sevLab: string; tier: string | null; tierTag: Tag | null;
  ownerName: string; notes: Tag[]; title: string; why: string; action: string; doer: string; done: string; mine: boolean;
  controls: Controls; assign: string[]; trig: number | null; nIds: number; early: boolean;
  affects?: string; when?: string;   // Priorities only (UX fix 2)
  reason: string; toText: string; statusWord: string;   // short card (UX fix 3)
  state: string;   // UX fix 8: act or soon
  confirm: string;   // UX fix 10: "the orders are handed over" (We’ll confirm when: …)
  proj?: Projection | null;   // UX fix 14b
}
/** UX fix 14b: one way to show a projection: 'Projected <what>', 'about 1,927 (1,696–2,158)', the method on hover. */
export interface Projection { label: string; text: string; method: string; done?: boolean; fallback?: boolean }
// Priorities goal bar: a bullet graph; positions are 0–100 along the scale, worked out in the backend
export interface GoalBar {
  lab: string; unit: string; better: 'up' | 'down'; st: 'ok' | 'soon' | 'act' | 'info'; word: string; sentence: string; note: string;
  now: number | null; target: number | null; proj: number | null; lo: number | null; hi: number | null;
  nowText: string; targetText: string; projText: string; scaleText: [string, string];
  statusText: string;   // "On track: heading for 76% by midnight (target 70%)" (UX fix 2b)
  nowWhat: string; targetWhat: string; projWhat: string;   // words after each value, e.g. "handed over so far"
  projMethod?: string | null; projDone?: boolean; projFallback?: boolean;   // UX fix 14b: how the projection was made (hover); true = the target time has passed
}
export interface OtherRow { rule: string; sevCls: string; sevLab: string; title: string; ownerShort: string; ownerName: string }
export interface PageCards { title: string; n: number; sub: string; mine: Card[]; rest: OtherRow[] }

export interface TaskPart { a: string; short: string; state: 'ok' | 'pending' | 'nn'; can?: boolean; suffix?: string; doneText?: string; btn?: string }
export interface TaskView {
  id: string; rule: string; head: string; statusTag: Tag; dueTag: Tag | null; extra: Tag[]; over: boolean; action: string; sub: string;
  progress: { kind: 'parts' | 'data'; n: number; tot: number; text: string } | null; parts: TaskPart[];
}
export interface PropView { rule: string; action: string; title: string; steps: Tag[]; reason: string | null }

export interface OrderTable {
  rows: { i: number; key: string; country: string; fwd: string; planned: string; state: string; stK?: string; packed: string | null; lines: number; cartons: number;
    likely?: { pct: number; n: number; late: number; text: string; why: string } | null }[];
  hideC: boolean; hideF: boolean; total: number; cap: number; more: string | null;
  likelyCol?: boolean; likelyNote?: string;   // UX fix 14c: Outbound "Likely late" column
}
export interface ProjPanel { at: string; kind: 'inbound' | 'orders'; rows?: { asn: string; type: string; docked: string; passes: string }[]; chips?: Rich[]; lanes?: [string, number][]; method?: string | null }

export interface Timeline { w0: number; w1: number; now: number; hs: [number, number][]; fs: [number, number][]; lms: [number, string][] }

export interface Frame<T = any> {
  t: number; at: number | null; mode: Mode; role: string; view: string; myOpen: number; cfg: Record<string, number>;
  workBadge?: number;   // UX fix 17: Act now cards + overdue tasks, shown on Work in the sidebar
  version: number; timeline: Timeline; noPlan: string; data: T;
}

export interface ActionResult { toast: string | null; undo: Record<string, unknown> | null }

export interface OrderDetail {
  i: number; key: string; state: string; stK?: string; dn: string; lane: string; created: string; planned: string; packed: string; handed: string;
  lines: { line: number; sku: string; qty: string; carton: string; milk: boolean }[]; foot: string;
}
export interface AsnDetail {
  i: number; asn: string; ref: string | null; type: string; hv: boolean; got: boolean; bad: number; docked: string; received: string;
  lines: { line: number; sku: string; pack: string; exp: string; rcv: string; match: boolean | null; zone: string }[];
}

// ---------- Dashboard (UX fix 5); all numbers, words and statuses come from backend/app/screens/dashboard.py
export interface BulletSpec { now: number | null; target: number | null; proj: number | null; lo: number | null; hi: number | null; refKind?: string }
export interface DashTile { lab: string; valText: string; st: Status; word: string; cmp: string; def: string; bullet: BulletSpec; go: string | null; aria: string; tip?: Tip }
export interface FlowChart {
  kind: 'time' | 'days'; title: string; unit: string; pct: boolean; x0: number; x1: number; now: number;
  actual: [number, number][]; usual: [number, number][]; proj: [number, number][]; target: number | null; targetLab: string | null;
  labs: { actual: string; usual: string; proj: string }; ticks: [number, string][]; nowText: string; usualText: string; projText: string; aria: string; go: string;
  hover?: TipAt[];
  pj?: Projection | null; band?: [number, number, number][];   // UX fix 14b: the projection and its range band
}
export interface StuckBars {
  title: string; unit: string; rows: { nm: string; n: number; nText: string; frac: number; over: boolean; st: Status | null; tip?: Tip }[];
  limitFrac: number | null; limitLab: string; nOver: number; empty: string; go: string; aria: string;
  limits?: { text: string; rule: string; at: string; row: string | null }[]; limitsMore?: number;   // UX fix 14h: time to limit
}
export interface PipeStage { lab: string; n: number | null; nText: string; cmp: string; bullet: BulletSpec | null; st: Status; word: string; def: string; go: string | null;
  kind?: 'zones'; segs?: { k: string; lab: string; pct: number; pctText: string }[]; tip?: Tip }   // kind zones: inbound "Going to (putaway zone)" (UX fix 5c)
export interface Dashboard {
  title: string; at: string; tiles: DashTile[]; chart: FlowChart; stuck: StuckBars; pipe: PipeStage[];
  need: { n: number; items: ({ rule: string; title: string; word: string; sev: string; affects: string; when?: string }
    & Pick<Card, 'key' | 'state' | 'early' | 'mine' | 'action'>)[]; more: number };   // more: To decide cards not shown
}

// Ask Dymos (UX fix 15)
export interface AsstNumber { value: string; what: string; screen: string; record: string }
export interface AsstAnswer {
  ok: boolean; answer: string; numbers: AsstNumber[]; task: { title: string; note: string } | null;
  left?: number; setup?: boolean; limit?: boolean; consulted?: { tool: string; screen?: string; record?: string }[];
  tiles?: Pick<DashTile, 'lab' | 'valText' | 'st' | 'word' | 'cmp' | 'bullet' | 'go' | 'aria'>[];   // the Dashboard KPI tiles the answer quotes
  chart?: AsstChart | null;   // a simple chart; every number checked against the tool results in backend/app/assistant.py (I38)
}
interface AsstChartHead { title: string; unit: string; screen: string; limitLabel: string }
export type AsstChart =
  | (AsstChartHead & { kind: 'bar'; limitFrac: number | null; rows: { nm: string; n: number; nText: string; frac: number; over: boolean; st: Status | null; hit: boolean }[] })
  | (AsstChartHead & { kind: 'pie'; slices: { nm: string; n: number; nText: string; pct: number; pctText: string; d: string; shade: number; hit: boolean }[] })
  | (AsstChartHead & { kind: 'heatmap'; cols: string[]; loText: string; hiText: string;
      rows: { nm: string; hit: boolean; cells: { text: string; lvl: number; over: boolean }[] }[] });
export interface AsstProvider { id: string; name: string; models: [string, string][]; serverKey: boolean }
export interface AsstStatus { serverKey: boolean; provider: string; model: string; perSession: number; providers: AsstProvider[]; suggest: string[] }
