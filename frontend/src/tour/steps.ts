// UX fix 12: the guided tour's steps. Layout only: each step names the screen it shows, the element it highlights
// (CSS selectors, the first one found is used), Pallet Pal's animation and its text keys (tour.* in the language files).

export interface TourStep {
  id: string;                 // text: tour.<text>.h and tour.<text>.p
  text: string;
  view?: string;              // the screen to open first (none: stay where the person is)
  target?: string[];          // selectors to highlight: the first one found, or with multi every one (several holes)
  multi?: boolean;
  nth?: number;               // which match of target[0] (e.g. the 3rd Dashboard tile)
  anim: string;               // manifest name; 'point' = point_left / point_right / point_up / point_down from the bubble's side
  counted?: boolean;          // false: not counted in "Step n of m" (the last card)
  params?: Record<string, string>;
  more?: boolean;             // tour of every screen: this screen is under More for the role (UX fix 12b)
  tab?: string;               // Task page: the tab shown during this step only (never saved; UX fix 12b)
}
export interface Chapter { name: string; steps: TourStep[] }
export interface TourRun { kind: 'short' | 'full' | 'screen' | 'all'; chapters: Chapter[] }

const DASH = {
  see: ['.dash-kpis .dtile'],
  diagnose: ['.dstuck'],
  predict: ['.dchart .dlegend', '.dchart'],
  recommend: ['.dneed'],
};
// the tile for "See", from the plan's role table (planner: "Due today, not fully packed" = Left to pack by 12:00)
const SEE_TILE: Record<string, number> = { in: 0, out: 0, plan: 2, mgr: 0, dq: 0 };
export const ROLE_ANIM: Record<string, string> = { in: 'role_inbound', out: 'role_outbound', plan: 'role_planner', mgr: 'role_manager', dq: 'role_dataowner' };

/** The four Dashboard steps (See, Diagnose, Predict, Recommend) of one role. */
export function dashSteps(role: string): TourStep[] {
  const r = ROLE_ANIM[role] ? role : 'out';
  return [
    { id: 'see', text: `short.${r}.see`, view: 'dashboard', target: DASH.see, nth: SEE_TILE[r], anim: 'see_binoculars' },
    { id: 'diagnose', text: `short.${r}.diagnose`, view: 'dashboard', target: DASH.diagnose, anim: 'diagnose_magnifier' },
    { id: 'predict', text: `short.${r}.predict`, view: 'dashboard', target: DASH.predict, anim: 'predict_forecast' },
    { id: 'recommend', text: `short.${r}.recommend`, view: 'dashboard', target: DASH.recommend, anim: 'recommend_checklist' },
  ];
}

const REST: TourStep = { id: 'rest', text: 'rest', target: ['nav.side', '.help-btn', '.asst-btn'], multi: true, anim: 'rest_signpost', counted: false };
const DONE: TourStep = { id: 'done', text: 'done', anim: 'finish_celebrate', counted: false };

/** UX fix 12b: after Recommend, the Task page on To decide, where the cards are ranked and acted on. */
const actStep = (role: string): TourStep => ({ id: 'act', text: `short.${ROLE_ANIM[role] ? role : 'out'}.act`, view: 'work', tab: 'decide',
  target: ['.wtabs', '.wpanel .pgroup .tier-h', '.wpanel > .empty-card'], multi: true, anim: 'tasks_handoff' });

/** The short tour: the role's Dashboard in 4 steps, its Task page, where to find the rest, done. */
export function shortTour(role: string): TourRun {
  return { kind: 'short', chapters: [{ name: '', steps: [...dashSteps(role), actStep(role), REST, DONE] }] };
}

// One step per screen for the full tour and "Tour of this screen"
const HEAD = ['#main .head', '#main .dash-head', '#main h1'];
const SCREEN_ANIM: Record<string, string> = {
  dashboard: 'see_binoculars', work: 'tasks_handoff', outbound: 'role_outbound', inbound: 'role_inbound', trace: 'trace_follow',
  activity: 'point', trends: 'trends_calendar', whatif: 'whatif_stack', checks: 'role_dataowner', rules: 'diagnose_magnifier', settings: 'settings_dial',
};
export const screenStep = (v: string): TourStep => ({ id: v, text: `screen.${v}`, view: v, target: HEAD, anim: SCREEN_ANIM[v] || 'point' });
const WORK_TABS: TourStep = { id: 'workTabs', text: 'screen.workTabs', view: 'work', target: ['.wtabs'], anim: 'point' };

/** The full tour: Home, Floor (Data & rules for the data owner), Analyse, Tools; only the role's own screens (UX fix 11). */
export function fullTour(role: string, own: string[]): TourRun {
  const has = (v: string) => own.includes(v);
  const floorViews = ['outbound', 'inbound', 'trace', 'activity'].filter(has);
  const dataViews = ['checks', 'rules'].filter(has);
  const second: Chapter = floorViews.length
    ? { name: 'floor', steps: floorViews.map(screenStep) }
    : dataViews.length ? { name: 'data', steps: dataViews.map(screenStep) }
      : { name: 'floor', steps: [{ id: 'more', text: 'screen.more', target: ['nav.side .nmore'], anim: 'point' }] };
  return {
    kind: 'full', chapters: [
      { name: 'home', steps: [screenStep('dashboard'), screenStep('work'), WORK_TABS] },
      second,
      { name: 'analyse', steps: [{ id: 'proj', text: 'screen.proj', view: 'dashboard', target: DASH.predict, anim: 'predict_forecast' },
        ...['trends', 'whatif'].filter(has).map(screenStep)].slice(0, 4) },
      { name: 'tools', steps: [
        { id: 'replay', text: 'screen.replay', target: ['[data-tour="replay"]'], anim: 'replay_rewind' },
        { id: 'display', text: 'screen.display', view: 'dashboard', target: ['.dash-disp'], anim: 'display_tv' },
        { id: 'ask', text: 'screen.ask', target: ['.asst-btn'], anim: 'assistant_chat' },
        ...(has('settings') ? [screenStep('settings')] : []),
      ] },
    ],
  };
}

/** UX fix 12b: the tour of every screen. Every screen whatever the role (5 chapters, at most 4 steps each); a screen that
 *  is not one of the role's own says it is under More (opening it opens the More group, as the link does). */
export function allTour(own: string[]): TourRun {
  const s = (v: string): TourStep => (own.includes(v) ? screenStep(v) : { ...screenStep(v), more: true });
  return {
    kind: 'all', chapters: [
      { name: 'home', steps: [s('dashboard'), s('work'), WORK_TABS] },
      { name: 'floor', steps: ['outbound', 'inbound', 'trace', 'activity'].map(s) },
      { name: 'analyse', steps: [{ id: 'proj', text: 'screen.proj', view: 'dashboard', target: DASH.predict, anim: 'predict_forecast' }, s('trends'), s('whatif')] },
      { name: 'setup', steps: ['checks', 'rules', 'settings'].map(s) },
      { name: 'tools', steps: [
        { id: 'replay', text: 'screen.replay', target: ['[data-tour="replay"]'], anim: 'replay_rewind' },
        { id: 'display', text: 'screen.display', view: 'dashboard', target: ['.dash-disp'], anim: 'display_tv' },
        { id: 'ask', text: 'screen.ask', target: ['.asst-btn'], anim: 'assistant_chat' },
        { id: 'help', text: 'screen.help', target: ['.help-btn'], anim: 'point' },
      ] },
    ],
  };
}

/** "Tour of this screen": the Dashboard's 4 steps, or the screen's own step(s). */
export function screenTour(role: string, view: string): TourRun {
  const steps = view === 'dashboard' ? dashSteps(role) : view === 'work' ? [screenStep('work'), WORK_TABS] : [screenStep(view)];
  return { kind: 'screen', chapters: [{ name: '', steps }] };
}
