# Who does what

Each feature has its own files, front and back, so people working on different features never edit the same file.

**How to use this page**
1. Pick a feature in Table 1 and put your name in the **Person** column. One person per feature.
2. Pick improvements in Table 2 that belong to your feature(s). Put your name there too, and set Status to *Doing*.
3. Only edit the files listed for your feature. If an improvement needs a file from another feature, message that feature's person first.
4. Merge into `main` through a pull request; the automatic check must be green.

Edit this file in the same pull request as your work (or straight on GitHub) so the table stays current.

## Table 1: Features

| # | Feature (screen) | What it does now | Backend file | Frontend file | Person |
|---|---|---|---|---|---|
| F1 | Operations overview | Start page for each role: headline numbers against target, rule cards to act on, projections to the cut-off, "look here first". Its tiles are replaced by the Dashboard (UX fix 5): one screen per role with KPI tiles, main chart, where it is stuck, pipeline and "N need you"; the overview screen stays reachable by link | `backend/app/screens/shift.py`, `backend/app/screens/dashboard.py` (Dashboard) | `frontend/src/views/Shift.tsx`, `frontend/src/views/Dashboard.tsx` (Dashboard) | |
| F2 | Packing priorities | Orders due today that are not fully packed, grouped; the planner proposes, the outbound supervisor approves | `backend/app/screens/atrisk.py` | `frontend/src/views/AtRisk.tsx` | |
| F3 | Tasks | Tasks created from approved cards, ticking parts done, proposals, dismissed cards, activity log | `backend/app/screens/tasks.py` | `frontend/src/views/Tasks.tsx` | |
| F4 | Outbound | Open orders grouped by lane, forwarder or country; overdue groups; order table | `backend/app/screens/outbound.py` | `frontend/src/views/Outbound.tsx` | |
| F5 | Inbound | Deliveries at the dock against their usual dock-to-receipt time; waiting list | `backend/app/screens/inbound.py` | `frontend/src/views/Inbound.tsx` | |
| F6 | Milkrun trace | Inbound LPN → outbound carton → order, with search (the only exact inbound-to-outbound link) | `backend/app/screens/trace.py` | `frontend/src/views/Trace.tsx` | |
| F7 | Trends | The weekly review (UX fix 13): four questions with one-line answers (on time, inbound, workload, data), insight cards for MGR-01..04 and repeating OUT-04/05, filters (dates, weekdays, flow, forwarder, country, late definition), drill-down behind every bar; stage timing (I4) and projection accuracy under "More" | `backend/app/screens/trends.py` | `frontend/src/views/Trends.tsx` | |
| F8 | What-if | Volume +X% → people needed (about 505 lines per person per day, range shown) | `backend/app/screens/whatif.py` | `frontend/src/views/WhatIf.tsx` | |
| F9 | Data checks | Counts of records to review: no planned date, planned before created, stuck at dock, identical rows, missing fields | `backend/app/screens/checks.py` | `frontend/src/views/Checks.tsx` | |
| F10 | Rules | Catalogue of the 22 rules (IN, OUT, DQ, MGR) and whether each is live | `backend/app/screens/rules.py` | `frontend/src/views/Rules.tsx` | |
| F11 | Settings | Limits such as cut-off hour and thresholds; only the operations manager can change them | `backend/app/screens/settings.py`, defaults in `backend/app/state.py` | `frontend/src/views/Settings.tsx` | |
| F12 | Header timeline and replay | Timeline in the header, replay clock, "look back" mode | `backend/app/screens/timeline.py` | `frontend/src/components/Timeline.tsx` | |
| F13 | Order and ASN details, lookup | Pop-up with an order's lines and cartons or an ASN's lines; search by order or ASN number | `backend/app/screens/details.py` | `frontend/src/components/Dialogs.tsx`, `OrderTable.tsx` | |
| F14 | Shared core: data and rules | Excel → data build, replay snapshot, all rule logic, projections, KPIs, tests | `backend/app/engine.py`, `dataset.py`, `build_data.py`, `screens/common.py`, `backend/tests/` | `frontend/src/types.ts`, `api.ts` | alicia |
| F15 | App shell and look | Sidebar, role switch, dark mode, colours and fonts, shared components and charts | none | `frontend/src/App.tsx`, `styles.css`, `components/common.tsx`, `charts.tsx`, `Kpi.tsx`, `Card.tsx`, `components/WakeUp.tsx` (loading screen; owned by aurrtherr, the product owner), `components/Login.tsx` (log-in / role page; owned by aurrtherr), `components/DisplayMode.tsx` (Dashboard as the idle screen, UX fix 5b), `components/tween.ts` (numbers animate between hours while replaying, UX fix 6b), `tokens.css`, `assets/brand/` | aurrtherr |
| F16 | Setup, check and hosting | Automatic check on pull requests, README, getting the demo online. API routes in both servers, including `/api/frames` (several hours of one screen in one response, for pre-loading the timeline; UX fix 6b) | `.github/`, `README.md`, `backend/app/main.py`, `dev_server.py` | `frontend/vite.config.ts`, `package.json` | aurrtherr |

F14 is used by every screen, so its person reviews any change to those files.

## Table 2: Improvements

Status: *To do*, *Doing*, *Done*, *Waiting for DSV* (cannot finish until DSV answers that Round 2 question), *Decide first* (the team needs to agree whether to build it).

"Review notebook" means `notebooks/Feasure_Final_review_16Nov.ipynb`; § numbers are its section headings.

| # | Improvement | Feature | Where it comes from | Person | Status |
|---|---|---|---|---|---|
| I1 | Hourly receiving-queue chart (ASNs docked, not yet received, hour by hour) | F5 | Review notebook §2.3 *Receiving work: dock states, waiting time and P90* (already works there: tick "Show hourly receiving queue trend (24h)"; not in the app yet) | alicia | Done |
| I2 | Count "lines per ASN" on the 3-part key (ASN# + Ref Line# + Functional Packing), not Ref Line# alone | F14, F5 | Review notebook §2.3 ("ASN lines" column still counts Ref Line# only, see the 🟨 note) and §2 setup code (`NOT CHANGED, TO DO` - Done) | Alicia | Done|
| I3 | Build rule DQ-04 "Contents mismatch" from the Milkrun content check (99.1% of 3,242 linked orders reconcile, 28 do not) | F14, F9, F10 | Review notebook §7.1 *Milk run quantity reconciliation by SKU and lot* | alicia | Decide first - done |
| I4 | Stage timing: median and P90 for dock → receipt → order → handover | F7 | Review notebook §3.1 *Elapsed process timing for linked milk run units* |Ming Kai | Done |
| I5 | Hourly event activity chart and a 3-hour "recent events" list | F1 or F3 | Review notebook §4 *Event activity and recent history* | alicia | Decide first - 3-hour list done; hourly charts done |
| I6 | Switch between lateness definitions A–D (23.4%, 4.1%, 58.5%, 21.5%) | F7, F11 | Review notebook §6 *Handover performance and group analysis*; DSV Round 2 Q1 | Ming Kai | Waiting for DSV |
| I7 | Forwarder × country matrix of overdue orders | F4 or F7 | Review notebook §6 *Handover performance and group analysis* | Ming Kai | Done |
| I8 | Earlier-handover what-if next to the staffing what-if | F8 | Review notebook §9 *Historical what-if: earlier handover and readiness* |Ming Kai | Done |
| I9 | Show a SKU + lot match as a clearly labelled "possible link" for non-Milkrun flows (never as an exact trace) | F6 | Review notebook §5.1 *Optional experiment: suggesting an ASN from SKU, lot and receipt time* | Alicia | Decide first - not doing bc only tested on Milkrun cartons|
| I10 | Shipped-quantity totals, counting Qty Shipped once per order line | F4 | Review notebook §2.1 *Outbound shipping activity and outstanding work*; Issue 1 (currently option D: no units total); DSV Round 2 Q5 | Ming Kai | Waiting for DSV - built on our assumption (WA-16), Done |
| I11 | Capacity what-if: change in the share of receipts to non-AS zones (HBS + SEQ) → location capacity needed | F8 | DSV B9 (their first suggested what-if) |Ming Kai | Waiting for Review |
| I12 | Use DSV's required shipment timing and forwarder cut-offs in OUT-02, OUT-03 and the "past planned day" logic | F14, F11 | DSV Round 2 Q1, Q2 | alicia | Waiting for DSV - Covered by assumptions: WA-05 (late = after planned date) and WA-24 (18:00 and 12:00, editable on Settings). |
| I13 | Use DSV's work per person and cost per extra person as the what-if baseline | F8 | DSV Round 2 Q3, Q4 |Ming Kai | Done |
| I14 | Set default limits and rule owners from DSV's answers on alert thresholds and who acts | F11, F14 | DSV Round 2 Q7, Q8, Q9 | Alicia | Waiting for DSV - Done |
| I15 | Order the cards by DSV's priority when several issues happen at once | F1, F14 | DSV Round 2 Q10 | Alicia | Waiting for DSV - Done (WA-21) |
| I16 | Update the identical-rows check for the 148 outbound identical rows once DSV says whether they are real | F9 | DSV Round 2 Q6 |Ming Kai | Waiting for DSV - in progress |
| I17 | Handle Urgent Flag and blank Shipment Ref the way DSV confirms | F9 | DSV Round 2 Q13, Q14 | Ming Kai| Waiting for DSV - in progress |
| I18 | Run the app from a fresh clone (`npm install`, `uvicorn`) and fix any install or type errors | F16 | Not yet tested with a real install | aurrtherr | Done |
| I19 | Put the demo online (frontend and backend on Render via `render.yaml`; frontend moved from GitHub Pages to https://dymos-digital-twin.onrender.com) | F16 | Team decision; check data privacy with Prof. Xu | aurrtherr | Doing |
| I20 | Match the screens to the Figma design: spacing, colours, wording | F15 | W10 Figma prototype | aurrtherr | DOing |
| I21 | Make the "This week's checks" table on Data checks follow the timeline | F9, F14 | table should change with the timeline (30 Nov) | alicia | Done |
| I22 | Apply the Dymos brand: tokens, logo, favicons, icons, Pallet pal on empty states, onboarding and the backend-not-connected page. Brand edits in F1, F3, F6, F7 and F13 files approved by the product owner | F15 (also F1, F3, F6, F7, F13) | Dymos brand assets (`docs/design/brand-assets.md`), product owner decisions 1 Dec 2026 | aurrtherr | Doing |
| I23 | UX fix 1: Approve dialog sends to the team on the card ("Send to: Transport desk · Change"); adds Transport desk, Packing team, Receiving team and DSV admin (IN-04), each ticked by its supervisor. All 18 rules that raise cards now pre-select the team on their card | F14, F13, F3 | `docs/ux/UX_FIX_PLAN.md` Fix 1; tester finding 1 Dec | aurrtherr | Doing (only the user re-test is left) |
| I24 | The operations manager can change who is in charge of each rule; the cards and the Approve dialog follow the choice | F11, F14 | Follow-up to I23 | aurrtherr | Doing (backend done in `backend/app/teams.py`; Settings screen still to build) |
| I25 | Log-in page: pick one of five role cards (image, name, short description); no sign-in. Role buttons removed from the prototype controls; Log out in the header returns to the page | F15 | Product owner request, 1 Dec 2026 | aurrtherr | Done |
| I26 | UX fix 2: Home · Priorities page per role (new `screens/priorities.py`, `views/Priorities.tsx`): goal bar with now, target and projection, each value saying what it counts; cards in Act now / Coming up today / Waiting on others, ranked by orders or deliveries affected; packing groups for the planner and outbound supervisor (Packing priorities leaves the sidebar) | F1, F2, F15, F14 | `docs/ux/UX_FIX_PLAN.md` Fix 2; tester finding 1 Dec | aurrtherr | Done |
| I27 | UX fix 3: shorter cards (title, one-line reason, action, meta line with buttons; Details opens the rest), at most 125 px collapsed | F15, F14 | `docs/ux/UX_FIX_PLAN.md` Fix 3 | aurrtherr | Done |
| I28 | UX fix 4: Home · Tasks page: Mine / I assigned / All open / Done tabs, group by status, due time or team, side panel to edit due, team and note, cancel with Undo, history per task; status worked out in `screens/tasks.py` | F3, F14, F16 | `docs/ux/UX_FIX_PLAN.md` Fix 4 | aurrtherr | Done |
| I29 | UX fix 6 / 6b: slim header (58 px) with Replay the week, banners when the clock is not at Now, cache and pre-load of every hour in the visible timeline, live scrubbing (the screen follows the slider), numbers and bars animate between hours, Play every 2 s, server ping on page open, contrast fixes (Back to now in dark mode). Files: `frontend/src/App.tsx`, `components/Timeline.tsx`, new `components/tween.ts`, `api.ts`, `styles.css`; new `/api/frames` route in `backend/app/main.py` and `dev_server.py` (with `service.frames`) | F15, F12, F16 | `docs/ux/UX_FIX_PLAN.md` Fix 6; tester P2 | aurrtherr | Done (re-test with people left) |
| I30 | UX fix 5 / 5b / 5c: Dashboard page per role (fits 1440 × 900), Display mode as the idle screen (Settings > Display: on/off, 1–15 min), inbound "Going to (putaway zone)" pipeline step with an Inbound zone filter. Files: new `backend/app/screens/dashboard.py`, new `frontend/src/views/Dashboard.tsx`, new `components/DisplayMode.tsx`, `components/charts.tsx` (BulletGraph compact, FlowChart), `views/Settings.tsx`, `ctx.ts`, `types.ts`; zone filter in `backend/app/screens/inbound.py` and `views/Inbound.tsx` (F5, small additive change) | F1, F15, F11, F5, F14 | `docs/ux/UX_FIX_PLAN.md` Fix 5, 5b | aurrtherr | Done (3-second test with people left) |
| I31 | UX fix 13: Trends becomes the weekly review for the manager and planner. Follows the replay clock (today partial, no later days); numbers equal what MGR-01..04 use (tests); cards state patterns, never causes. Also: `SvgBars` bars can be clicked (`onPick`), labels inside bars readable in dark mode (`--on-bar`), New task dialog can open filled in (`newTaskWith`), two frame parameters (`trF`, `trSel`) in `main.py` and `dev_server.py`. Lateness definitions B–D are offered as a filter (I6 still waits for DSV's choice) | F7, F15, F14, F13 | `docs/ux/UX_FIX_PLAN.md` Fix 13 | aurrtherr | Done (30-second test with a person left) |
| I32 | UX fix 15: Ask Dymos assistant panel. Backend `backend/app/assistant.py` (read-only tools: screen data, rules and limits, KPIs, projections from `forecast.py`, order/ASN lookup; provider and model chosen in Settings › Assistant: Claude (Sonnet, Opus or Haiku 5.5) or Gemini 3.5 Flash-Lite only; Messages API or Gemini generateContent tool loop; 600 output tokens, 30 s, 20 questions per session; key from `ANTHROPIC_API_KEY` / `GEMINI_API_KEY` or the browser's `X-User-Key` (one per provider), never stored, logged or returned; answers pass the client-name check), routes `POST /api/assistant` and `GET /api/assistant/status` in `main.py` and `dev_server.py`, tests in `backend/tests/test_assistant.py` (provider mocked). Frontend: new `components/Assistant.tsx` (header button, panel, Settings › Assistant), `App.tsx`, `views/Settings.tsx`, `api.ts`, `types.ts`, `ctx.ts`, `styles.css`. Also `render.yaml`, `.env.example`, `.gitignore` | F15, F16, F14 | `docs/ux/UX_FIX_PLAN.md` Fix 15 | aurrtherr | Done (live-tested with Gemini 3.5 Flash-Lite, 10 of 10 numbers match; Claude not live-tested, no key; data-privacy check with Prof. Xu still open under I19) |
| I33 | DQ-01 and DQ-02 wording follows DSV's 11 Nov answers: DQ-01 "Label these records as likely urgent orders", DQ-02 "Label these records as internal movements: not judged late"; same wording on Data checks and the no-planned-date tile | F14, F9 | DSV 11 Nov answers; team checklist "Match DSV's 11 Nov answers (do first)" | Alicia | Done |
| I34 | Card badges match their section: red "Act now" = already late, amber "Act next" = not late yet (was "Coming up"); manager cards say "For weekly review"; colour legend under Act now on Priorities. "Coming up" now only means the Coming up today predictions | F14, F15 | Test-run review (status words contradict their section); changes UX Fix 8 wording | Alicia | Done |

Add new rows at the bottom with the next number (I21, I22, …) and the feature they belong to.
