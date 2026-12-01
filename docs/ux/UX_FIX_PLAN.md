# Warehouse Twin: UX fix plan (in order)

Nov 27, 2026 · @esther

## Start here

**Fix first: Fix 1, the Approve dialog. Then rebuild Home as three pages, in this order: Priorities (Fix 2), Tasks (Fix 4), Dashboard (Fix 5).** Testing on 1 Dec confirmed the main problem: people could not find what to act on, and the recommendations were the part they valued most. The deployed prototype, checked on 1 Dec, still shows every issue below; none of the fixes is in it yet.

The order follows one rule: make the main job work (find the problem, act on it, track it), then make the screens calm and fast, then teach. A tour comes last because it should explain a finished interface, not cover for a confusing one.

| Order | Fix | Why it is in this position | Size |
| --- | --- | --- | --- |
| 0 | Baseline usability test | Done 1 Dec (P1–P3); finish P2 and P3's rows | 30 min |
| 1 | Approve dialog matches the card | Smallest change; still wrong in the live app | Half a day |
| 2 | Home · Priorities page, per role | Testers' top problem; replaces "Recommendations for you" and Packing priorities | 1.5 days |
| 3 | Shorter cards | Needed so at least 3 priorities fit on one screen | Half a day |
| 4 | Home · Tasks page | Where approved priorities go; add, edit and track work | 1.5 days |
| 5 | Home · Dashboard page | Moves the distracting tiles off the work page and brings them to industry standard | 2 days |
| 6 | Slim header, smooth and fast replay | Tester P2; replay is mandatory scope, so it stays visible | 1 day |
| 7 | What-if states its answer first | Tester P3; small | 2 hours |
| 8 | One status vocabulary | Easier once Fixes 2–5 have removed duplicate tiles | Half a day |
| 9 | Each screen answers its own question | Removes repeated tiles and charts on the other screens | 1 day |
| 10 | Plain language and tooltips | Best done once layouts are stable | 1 day |
| 11 | Each role sees its own screens | Safe once each screen has a clear job | Half a day |
| 12 | 3-step tour and ? help | Explains the finished interface | 1 day |
| Fix 13 | Trends becomes the weekly review | The manager and planner find what keeps going wrong and decide what to change; do before the re-test | 1.5 days |
| 13 | Re-test and compare | Evidence for the final presentation | 30 min |

After every fix: run `pytest` in `backend/` and `npm run build` in `frontend/`, check the five role flows still work, and tick the fix in `WORK_SPLIT.md`.

## What testing and the live prototype showed (1 Dec)

Three testers and a walk through the deployed prototype changed the plan in five places. Each finding below points to the fix that handles it.

| Finding | Evidence | What changes in this plan |
| --- | --- | --- |
| People could not find what to act on, and the top tiles distract | P1 scrolled to find the page, said there was too much information, stared at the top tiles, and named "Recommendations for you" as the most important part | Priorities gets its own Home page (Fix 2); the tiles move to a Dashboard page (Fix 5) |
| "Recommendations for you" is a confusing name | P1: it should be called tasks | Items to act on are listed on Priorities; once approved they become Tasks (Fixes 2 and 4) |
| The replay slider jumps | P2. In the live app every hour step waits for the server: median 1.5 s per screen over 23 requests, up to 26 s while the free server wakes | Fix 6 adds pre-loading and an animated slider |
| The What-if insight is missed and wordy | P3. At 0% change the page says 24 people are needed "(+4 vs today)" while today shows 20, which reads as a contradiction | New Fix 7 |
| Packing priorities is the same for every role | Live app: the page shows identical outbound content for all 5 roles | Becomes part of the planner's and outbound supervisor's Priorities (Fix 2) |
| The Approve dialog still lists roles, not the team on the card | Live app, OUT-01: six role checkboxes, no transport desk | Fix 1, unchanged |

## Step 0: Baseline test (before any change)

Test the current app with 3–5 people who have not used it, so each fix can be compared against real numbers. Use classmates outside the team; the TA is ideal.

**Setup.** Open the app at Fri 21 Aug 09:00 with the backend reset (Reset demo). Say only: "You are the outbound supervisor at a DSV warehouse. Think aloud." Do not explain the screen. Time each task with a phone.

**Tasks (give them in this order):**

1. "Find the most urgent problem right now and do something about it." Success = approves OUT-01 (313 HK orders, forwarder 013) and assigns it.
2. "Who did you send it to, and how will you know it was done?" Success = finds the task in follow-ups or Tasks and explains the twin check.
3. "What time is it in the app, and how would you see what happened yesterday at 18:00?" Success = says Fri 21 Aug 09:00 and moves the timeline back.
4. Switch the role to inbound supervisor: "Which delivery has waited longest at the dock?" Success = opens ASN 0000032060.

**Record per person:**

| Person | Task 1 time (s) | Task 1 done? | Task 2 done? | Task 3 done? | Task 4 done? | Words they did not understand | Where they hesitated |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P1 |  | 1.08 | 20s | 20s | 15s | Recommendations for you --> should be task rather than that because that is confusing  | Task 1: which page to find they scrolled through the thing; too much information; they would stare at the top dashboard and it is distracting; recommended for you is actually is the most important one |
| P2 |  |  |  |  |  |  | the time slider (part of the prototype) is not smooth because its like jumpng --> make it smooth |
| P3 |  |  |  |  |  |  | in the whatif the sentence have insight and it is so wordy and doesnt even know that its there |

**Success criteria for Step 0:** at least 3 people tested; every row above filled in; a list of the words people asked about. Save this table: Step 13 repeats it with the same tasks.

**Results so far (1 Dec).** P1 completed all four tasks. Their times were entered in the "done?" columns: read as Task 1 in 1 min 08 s (68 s), Tasks 2 and 3 in 20 s each, Task 4 in 15 s. The baseline for Step 13 is therefore Task 1 = 68 s. P2 and P3 left notes but no times; add them if you can, and keep times and yes/no in separate columns so Step 13 compares like with like.

## Fix 1: Approve dialog matches the card

**Problem.** The OUT-01 card says "Who does it: Transport desk books the pickup". Clicking Approve & assign opens a dialog listing six roles as checkboxes, with Outbound supervisor already ticked; the transport desk is not an option. The app contradicts itself at the moment of action.

**Cause in the code.** Cards name a team in their `doer` text (`engine.py`: "Transport desk", "Packing team lead", "Receiving team lead", "Floor team"), but the dialog's options come from `ASSIGN` in `engine.py` line 31, which holds only the five roles plus "Floor team". The pre-selection is the card owner's role.

**Change.**

1. Add the teams to `ASSIGN`: `transport` (Transport desk), `packing` (Packing team), `receiving` (Receiving team), keeping `floor`. Each team is ticked off by its supervisor, as Floor team is today.
2. Give every card a `team` key next to `doer` (OUT-01, OUT-03, OUT-04 → transport; OUT-06 → packing; IN-01, IN-02, IN-03 → receiving; IN-05 → floor; DQ and MGR cards → the owning role). Send it as the card's default `assign`.
3. In `Dialogs.tsx`, replace the checkbox list with one line: "Send to: **Transport desk** · Change". "Change" opens the full list, with the card's team ticked.
4. Rename the dialog button from "Approve & assign" to "Approve and send to Transport desk" (the team name changes per card).
5. Update `can_tick` so the team's supervisor can tick a team part (transport and packing → outbound supervisor; receiving and floor → inbound supervisor).

**Success criteria.**

- For every card type, the team pre-selected in the dialog is the one in the card's "Who does it" line (check all 22 rules in the Rules screen).
- Approving takes 2 clicks (Approve on the card, Approve and send in the dialog) with no checkbox changes.
- In the re-test, at least 4 of 5 people answer Task 2 ("who did you send it to?") correctly.
- `pytest` passes, with a new test: approve OUT-01 → the task's `assign` is `["transport"]` and the outbound supervisor can tick it.

**How to test.** Outbound supervisor, Fri 09:00: approve OUT-01 and check the dialog shows "Send to: Transport desk". Repeat for OUT-06 (packing, after the planner proposes) and IN-05 as the inbound supervisor (floor).

## The new Home: Dashboard, Priorities, Tasks

Home becomes three pages with one job each, so no page mixes looking, deciding and tracking. Today's Operations overview, Packing priorities and Tasks are replaced by them; every role gets all three, filled for its own goal.

&#91;embedded content: new Home · 3 pages, one loop\]

The Dashboard is for seeing, Priorities for deciding, Tasks for doing and checking. Priorities opens by default after login, because testers went straight for the recommendations.

**Why this split matches industry practice.**

| Principle | Source | What it means here |
| --- | --- | --- |
| A dashboard shows the most important information for a job on one screen, read at a glance | Few \[1\]; NN/g \[5\] | Dashboard fits 1440 × 900 with no scrolling; detail opens on click |
| Operational dashboards (monitor now, act fast) differ from analytical ones (explore, compare) | NN/g \[5\]; Sarikaya et al. \[3\] | Dashboard = operational; Trends and What-if stay the analytical screens |
| Awareness has three levels: what is happening, what it means, what happens next | Endsley \[7\] | Each Dashboard chart shows now, against usual or target, and the projection to the cut-off |
| Use length and position, not angles, for numbers; save strong colour for the one thing that matters | NN/g \[5\]; Few's bullet graph \[2\] | Bullet graphs and bars, no gauges or donuts |
| Muted screen, colour only for abnormal states, alarms coded by shape, colour and text together | ISA-101 \[8\]; Hollifield \[9\] | Grey and navy by default; red and amber only on things outside their limit, always with an icon and words |
| Control towers sense, then manage exceptions with an action | Gartner, via Supply Chain Dive \[10\] | Dashboard senses; Priorities is the exception list with actions; Tasks executes |
| Show system status and support recognition over recall | Nielsen \[6\] | Tasks show who, by when and what the twin has seen so far |
| Warehouses track on-time shipments and dock-to-stock time first | WERC DC Measures \[11\] | These two lead the outbound and inbound Dashboards |
| Common dashboard patterns: KPI strip, small multiples, detail on demand | Bach et al. \[4\] | The layout in Fix 5 uses these three patterns |

**What to take from the example dashboards you shared.**

| Example | Keep | Avoid |
| --- | --- | --- |
| Unified Distribution Control (dark facility console) | Inbound and outbound shown as pipelines side by side; one row per department | Radial gauges; seven equal-weight time tiles at the top |
| WMS employee dashboard | Clear card titles with a subtitle saying the period | Donut with overlapping labels; four coloured circles that all look urgent |
| Geckoboard warehouse dashboard | Very large numbers with "vs same day last week"; one red exception tile that stands out | Gauge for one number |
| Camelot 3PL inventory | Totals row; sortable table for drill-down | Dense table as the main view |
| Power BI warehousing | Filter panel; navigation between analysis pages | Gauge, treemap and donut on one page; decoration over data |

## Fix 2: Home · Priorities page, per role

**Problem.** Testers had to scroll past four tiles to reach "Recommendations for you", the part they found most useful, and P1 found its name confusing. In the live app, Packing priorities shows the same outbound content to all five roles, so it is not tied to anyone's goal.

**Change.**

1. Add a page "Priorities" and open it by default after login and after a role switch.
2. At the top, a goal bar: the role's goal for today as a bullet graph \[2\] with the current value, the target and the projection to the cut-off. Example for the outbound supervisor: "Hand over 70% of today's orders on their planned day · now \[current\]", then a status in words with the projection: "✓ On track: heading for 76% by 18:00 (target 70%)", "● At risk: heading for 68%, 2 points short of 70%" or "▲ Behind: heading for 61%, 9 points short of 70%". At risk = within 5 points of the target (a setting the operations manager can change).
3. Under it, three groups of short cards (Fix 3), ranked by orders or deliveries affected: **Act now**, **Coming up today** (with the time it becomes a problem), **Waiting on others** (proposals). A collapsed line closes the list: "On track: 4 checks need nothing from you".
4. Each card has one main action. Approving moves it to Tasks and shows "Added to Tasks · Undo". This answers P1's naming point: the page lists what to act on, and only approved work is called a task.
5. Fold today's Packing priorities into this page for the planner (as their main list) and the outbound supervisor (under Coming up). Remove Packing priorities from the sidebar.

| Role | Goal bar at the top | What the list holds | Replaces |
| --- | --- | --- | --- |
| Outbound supervisor | Today's orders handed over on their planned day, against the 70% target | Overdue groups, pickups to confirm before 18:00, planner proposals to approve | Recommendations panel on the overview |
| Planner | Orders due today packed before the 12:00 packing check | Packing groups by country and forwarder, each with "Propose to supervisor" | Packing priorities page |
| Inbound supervisor | Deliveries received within their usual dock-to-receipt time | Deliveries waiting longest, returns to inspect | Inbound cards |
| Operations manager | This week's on-time share against the 70% target | Escalations, forwarders over the overdue limit, days the What-if says are short of people | Manager cards on the overview |
| Data owner | Open records with data issues | Records to label, by check | Data check cards |

**Files.** New `backend/app/screens/priorities.py` (reuses the card builders in `common.py` and the grouping in `atrisk.py`), new `frontend/src/views/Priorities.tsx`, register `priorities` in `screens/__init__.py` and the sidebar in `service.py`.

**Success criteria.**

- Every role lands on Priorities after login, and its first action button is visible without scrolling at 1440 × 900.
- The goal bar shows current value, target and projection, and differs for each of the 5 roles.
- Packing groups appear only for the planner and the outbound supervisor.
- In the re-test, Task 1 median time is 41 s or less (40% faster than P1's 68 s), at least 4 of 5 people complete it, and nobody calls the page or its name confusing.

**How to test.** Switch through the 5 roles at Fri 21 Aug 09:00 and Tue 18 Aug 03:00. Each must land on Priorities with its own goal and list; approve one card and check it appears in Tasks.

## Fix 3: Shorter, scannable cards

**Problem.** Each card is 210–265 px tall: rule chip, status chip, owner, title, two lines of reason, "Recommended:", then separate chips for "Who does it" and "Twin checks", then two buttons. Five cards take about 1,250 px, so even with Fix 2 only one card fits on the first screen.

**Change.**

1. Collapsed card (default) shows four things: status icon + title, one line of reason, the recommended action, and the buttons.
2. Put "who does it" into the button (from Fix 1) and drop it as a chip.
3. Merge the meta into one grey line under the action: "OUT-01 · Twin confirms when the orders are handed over".
4. "Details" expands the full text (second reason line, proposer, fire time).
5. Keep the coloured left border; drop the separate "Overdue" chip when the border colour and icon already say it.

**Files.** `frontend/src/components/Card.tsx` (`RuleCard`), `styles.css` (`.card`), and `screens/common.py` (`card_view`: add a one-line `reason` field).

**Success criteria.**

- A collapsed card is no taller than 130 px at 1440 px wide.
- Every collapsed card is short enough that three fit in 400 px. (Three cards on the first screen of Priorities is checked in Fix 6, once the header is slim.)
- Every fact on today's card is still reachable through Details (compare old and new for OUT-01, OUT-06, IN-01, DQ-01, MGR-01).
- In the re-test, people can say what the top card wants them to do in under 10 seconds.

## Fix 4: Home · Tasks page

**Problem.** Tasks opens with an explanation, then a full-width bar that shows the number 1, then four sections that are mostly empty. A task cannot be edited once created: there is no way to change its due time or team, add a note, or cancel it. The demo button "Add example tasks" sits next to "+ New task" as if it were a product feature.

**Change.**

1. One list for all tasks, with tabs and counts: **Mine** (my part not done) · **I assigned** · **All open** · **Done**. Opens on Mine.
2. Each row shows: title, source (rule tag such as OUT-01, or "Added by hand"), team, due time, status, and the twin's progress in words: "0 of 331 orders handed over" with a thin bar.
3. Five statuses, each with icon, word and colour \[6\], \[9\]: To do · In progress · Waiting for data · Done · Overdue.
4. Clicking a row opens a side panel: the full card text, each role's part with "Mark my part done", edit due time, change team, add a note, and a history (approved, ticked, twin checks, edits). "Cancel task" with Undo.
5. "+ New task" opens a short form: title, team, due, note, and an optional order or ASN number to link.
6. A "Group by" control: status, due time or team. No drag-and-drop board: status follows the data and people's ticks, so dragging would let the board disagree with the twin.
7. Move "Add example tasks" into the prototype controls bar.
8. Empty state: "Nothing to do. Tasks appear here when you approve a priority or add one."

**Files.** `backend/app/service.py` (new `edit_task` and `cancel_task`), `backend/app/main.py` and `dev_server.py` (routes `/api/actions/task-edit`, `/api/actions/task-cancel`), `backend/app/screens/tasks.py`, `frontend/src/views/Tasks.tsx`, new `components/TaskPanel.tsx`.

**Success criteria.**

- Create, edit (due, team, note), mark part done, cancel and undo all work without reloading, and each change appears in the task's history.
- Overdue tasks show icon, word and colour together.
- The first task row is within 300 px of the page title.
- New tests in `backend/tests/` for editing and cancelling a task; `pytest` passes.
- In the re-test, at least 4 of 5 people complete Task 2 ("who did you send it to, and how will you know it was done?") in 20 s or less, matching P1.

## Fix 5: Home · Dashboard page

**Problem.** Today's tiles sit on top of the work page, where P1 found them distracting, and each tile is a number with a small chart that has no target or limit on it. Testers asked for a real live dashboard; the examples you shared show the industry bar, and research says what separates a good one from a busy one \[1\]–\[5\].

**Change.** A one-screen operational dashboard per role, at 1440 × 900 with no scrolling \[1\], \[5\]:

&#91;embedded content: Dashboard wireframe · outbound supervisor, 1440 × 900\]

1. **KPI strip (top row, 4 tiles).** Each tile: label with status icon, the number, and a bullet graph \[2\] showing the value against its target or usual level. No gauges, donuts or 3D \[2\], \[5\].
2. **Main chart (middle left).** The role's flow through today: actual so far (solid), usual for this weekday (dashed), and the projection to the cut-off (dotted). This covers all three levels of awareness: now, compared, and what comes next \[7\].
3. **Where it is stuck (middle right).** Ranked horizontal bars of the biggest problem groups; only the bars over the limit are coloured \[8\], \[9\].
4. **Pipeline (bottom left).** The stages of the role's flow as small multiples, each a count and a comparison with usual \[4\].
5. **"Need you" panel (bottom right).** The top 3 items from Priorities as links, not actions, so the Dashboard stays for looking \[10\].
6. Every element opens its detail on click (the order table, the delivery list, the trend) \[4\].
7. Colour rules: grey and navy by default; red, amber and green only for states, always with an icon and a word \[8\], \[9\].
8. Refresh: follows the replay clock; when the clock moves, numbers animate rather than redraw (pairs with Fix 6).

| Role | KPI strip | Main chart | Where it is stuck | Pipeline |
| --- | --- | --- | --- | --- |
| Outbound supervisor | Past planned day · due, not packed · largest overdue group · on-time yesterday | Handovers today vs usual, to 18:00 | Overdue by country and forwarder | Open → packed → handed over |
| Planner | Due today · packed so far · left to pack by 12:00 · proposals waiting | Packing today vs usual, to the 12:00 check | Unpacked by country and forwarder | Created → packed |
| Inbound supervisor | At the dock · waiting longer than usual · received last 24 h · dock-to-receipt time \[11\] | Deliveries at the dock by hour vs usual | Longest waits by delivery type | Docked → received → put away |
| Operations manager | On-time this week vs 70% · past planned day · forwarders over limit · people needed today | On-time share by day vs target | Forwarders by overdue orders | Inbound and outbound side by side |
| Data owner | Open data issues · new today · labelled today · oldest open | Open issues through the day | Issues by check | Found → labelled |

**Files.** New `backend/app/screens/dashboard.py` (reuses `kpi_card`, `day_chart`, `proj_series` and `bars_spec` from `common.py`), new `frontend/src/views/Dashboard.tsx`, a new `BulletGraph` in `components/charts.tsx`. The old Operations overview tiles are retired.

**Success criteria.**

- For all 5 roles, the whole Dashboard fits 1440 × 900 without scrolling.
- Every KPI tile shows a target or usual level, and the main chart shows actual, usual and projection.
- No gauges, donuts or pie charts anywhere on the page.
- Colour appears only on values outside their limit, each with an icon and a word.
- The 3-second test: shown the Dashboard for 3 seconds, at least 4 of 5 testers can say whether today is going well or badly, and name the biggest problem.

Fix 5b: Dashboard as the idle screen
Why. A twin often runs on a screen on the floor or in the supervisor's office. When nobody is using it, it should show how today is going, not whatever page was left open. This matches the at-a-glance purpose of a dashboard [1], [5].
Change.
1.  After 2 minutes with no mouse movement, click, key press, scroll or touch, switch to Display mode: the role's Dashboard filling the whole window, with no sidebar, header or prototype controls, and larger numbers for reading from a few metres away.
2.  Do not start Display mode while a dialog, a form with typed text, the task side panel, the tour, or a slider drag is open.
3.  In Display mode, keep updating as the replay clock moves, and show one quiet line at the bottom: "Display mode · move the mouse or press any key to return" with the time.
4.  Any mouse movement, key press or touch returns to the exact screen and scroll position the person left. Nothing they had open is lost.
5.  Browsers only allow true full screen after a click, so Display mode fills the window instead. A "Full screen" button in Display mode switches to true browser full screen for a wall screen.
6.  Settings gets a Display section that every role can change (unlike the limits, which only the operations manager can change): "Show the Dashboard when idle" on or off (default on), and "After" with 1, 2, 5, 10 or 15 minutes (default 2). Saved per browser.
Why 2 minutes. One minute is too short: people read a card or wait on a phone call without touching the mouse for longer than that, and the screen would flip mid-task. Five minutes is long enough that a forgotten page shows for a while. Two minutes is a common screensaver-style default, and the setting covers other needs.
Added while building (kept, 2 Dec):
•  Moving the pointer over Display mode's own bottom bar does not end Display mode, so the "Full screen" button can be reached and clicked. Any other movement, key, scroll, touch or click still returns.
•  A "Display mode" button on the Dashboard starts Display mode by hand and asks for full screen in the same click (browsers only allow full screen after a click). Pointer movement in the first 0.7 s after it is ignored, so the hand leaving the mouse does not end it.
Files. frontend/src/App.tsx (idle timer and Display mode), new components/DisplayMode.tsx, views/Dashboard.tsx (large-type variant), views/Settings.tsx (Display section), ctx.ts (saved settings). No backend change.
Success criteria.
• With the default, Display mode starts 2 minutes (± 5 s) after the last input, for every role.
• It never starts while a dialog, typed form, task panel, tour or drag is open.
• Any input returns to the same screen and scroll position, with nothing lost.
• The Display section works for all 5 roles; "Off" stops Display mode, and the chosen time is still set after a page reload.
• Display mode fits 1440 × 900 and a 1920 × 1080 screen with no scrolling.

### Fix 5d: Hover values on charts

**Why.** The charts show shapes and a few printed numbers. To read an exact value at a given hour, or how far a bar is from its usual or target, people had to guess from the axis.

**Change.** One shared hover box in `components/charts.tsx`, used by every chart: Dashboard, Trends, What-if, Inbound and Outbound. The backend sends what the box says (value, usual or target, difference), so the frontend only places it.

1. Line charts: on pointer move, a thin vertical guide snaps to the nearest hour, and one box lists each series at that hour with its legend colour and name, e.g. "14:00 · At the dock 38 · Usual 31 · +7 above usual". Points after Now say "projected".
2. Bars, bullet bars and KPI tiles: the box shows the value, the usual or target, and the difference, or the ratio with 2 decimals when it rounds to 1.0 (e.g. "1.04× usual").
3. Touch: a tap shows the box, a tap elsewhere hides it. Keyboard: each chart is focusable; left and right arrows step through the hours (or bars) and show the box; Esc hides it. The box has aria-live="polite".

**Files.** `frontend/src/components/charts.tsx` (the box, the line guide, bars), `components/Kpi.tsx`, `views/Dashboard.tsx`, `views/Inbound.tsx` (its queue chart now uses the shared bars), `types.ts`, `styles.css`; `backend/app/screens/common.py` (`tip_cmp`, `kpi_tip`, `bars_spec` names and comparisons), `dashboard.py`, `trends.py`, `inbound.py`, `whatif.py`.

**Success criteria** (checked in light and dark at 1440 × 900 for all 5 roles).

- Line charts: the guide snaps to the nearest hour and the box lists every series at that hour with its legend colour and name; points after Now say "projected".
- Bars, bullet bars and KPI tiles show the value, the usual or target, and the difference or ratio (2 decimals when it rounds to 1.0) wherever the chart has a usual or target.
- The box stays inside the chart's panel (flipping left or up near the edges), never covers the hovered point, uses the theme colours, has text contrast of at least 4.5:1 in light and dark, and appears within 100 ms.
- Touch: tap shows the box, tap elsewhere hides it. Keyboard: every chart can take focus, left and right arrows step through it and show the box, Esc hides it. The box has aria-live="polite".
- Display mode shows no box and no guide line.
- Every label printed before is still printed; the box only adds detail.
- Hovering never opens the detail; clicking still opens it as before.

## Fix 6: Slim header, smooth and fast replay

**Problem.** The navy header is about 110 px on every screen and is the first thing the eye lands on. It holds a full timeline with hatched projection shading, "Earlier…" and "Range…" buttons, a yellow "Now" chip, landmark labels and a line of keyboard instructions. Most visits never use it. But event replay is mandatory scope in the course addendum, so it cannot be hidden.

**Change.**

1. Default header (about 56 px): "Warehouse Twin · Outbound supervisor" on the left; on the right "Fri 21 Aug, 09:00" and a button "▶ Replay the week".
2. "Replay the week" expands today's timeline below the header (same component, no logic change). A "Done" button collapses it.
3. Move the keyboard hints from the header into the ? help panel (Fix 12) and a tooltip on the timeline.
4. When the clock is not at Now, show a yellow banner across the page: "You are looking back at Thu 20 Aug, 18:00. Actions are off. Back to now". When viewing the projection: "Projection from this week's pace, not real data."
5. Keep "Earlier…" and "Range…" inside the expanded timeline only.

**Smooth and fast replay (tester P2).** The slider jumps because every hour step asks the server for a whole new screen: on 1 Dec the live app took a median 1.5 s per screen over 23 requests, and up to 26 s while the free server woke up.

1. When the clock moves, keep the current screen on show and fetch in the background; swap in the new screen with a short fade instead of a blank reload.
2. Pre-load the next and previous 3 hours while the user is idle, and cache screens already seen (key: time + role + screen).
3. The screen moves with the slider while dragging (live scrubbing): every hour in the visible timeline is pre-loaded in the background, so each hour the thumb passes shows at once from the cache, with numbers and bars animating between hours. An hour not yet cached shows the nearest cached hour with a small loading mark, and stale requests are cancelled.
4. Play mode steps every 2 s and waits for the next screen before moving on, so it never skips.
5. On first load, show the existing loading screen with a progress estimate, and ping the server when the page opens so it is awake by the time the user clicks.

**Files.** `frontend/src/components/Timeline.tsx`, `App.tsx` (header and banner), `styles.css`. The UI state key `whtwin.ui.v1` gets a `tlOpen` flag. No backend change.

**Success criteria.**

- Header height is no more than 64 px when collapsed; the page content starts at least 45 px higher than today.
- Replay is reachable in one click from every screen, and the expanded timeline works exactly as before (drag, keys, landmarks).
- Whenever the clock is not at Now, the banner is visible.
- In the re-test, at least 4 of 5 people complete Task 3 ("see yesterday at 18:00").
- While dragging, the screen follows the slider: a cached hour shows in under 100 ms, and every hour in the visible timeline is cached within 30 s of opening the app.
- Every header, banner and replay control (including Back to now) has a text contrast of at least 4.5:1 in both light and dark mode.
- In the re-test, nobody describes the replay as jumping or slow (P2 did).
- With the prototype controls hidden (they are not part of the product), at least 3 collapsed cards fit on the first screen of Priorities, under the goal bar, for every role at 1440 x 900. Moved here from Fix 3 on 1 Dec: the cards are short enough, but today's header leaves room for only 2.

## Fix 7: What-if states its answer first

**Problem.** P3 missed the What-if's main finding: it sits in a wordy sentence under the slider. The sentence also reads as a contradiction: at 0% change it says a typical weekday needs 24 people "(+4 vs today)" while the page shows "Today: 20 people". The 4 extra come from this week's actual workload, not from the change, but the page does not say so.

**Change.**

1. Put the answer at the top of the result panel as a headline: "At +20% volume: 29 people on a typical weekday (9 more than today's 20)".
2. Split the difference into two plain parts under it: "This week already needs 24 (4 more than today's 20)" and "+20% volume adds 5".
3. Move cost, range and productivity into a smaller "Details" block below.
4. Show the headline in the chart's title too, so it is read even if the sentence is not.

**Files.** `backend/app/screens/whatif.py`, `frontend/src/views/WhatIf.tsx`.

**Success criteria.**

- The headline is the largest text in the result panel and is visible without scrolling.
- At 0% the page no longer shows a "+4 vs today" without saying where it comes from.
- In the re-test, at least 4 of 5 people can say how many people +20% needs, without help, within 15 s.

**Redesign (1 Dec, "Clearer what-if").** Bugs found after the first version: the % box dropped the minus sign ("-20" became "020" = +20%), and after typing a value the chart, headline and table could disagree. Now every control sends its value to the backend, which parses and clamps it (-30 to +60), and the whole page shows that one answer. The page opens at 0%, or at the last value this user chose (kept in the browser). The headline, bullets and chart title became one sentence that holds the % box: "If volume goes [ +20 ]%, you need 24 people on a typical weekday: 4 more than today's 20. Busiest day: Tue, 31." The chart shows people needed at 0% (faint) and with the change (solid) for each day, with a dashed line at today's 20 and "short X" / "spare X" under each weekday; under it, the busiest day's sum ("Tue: 18,419 lines ÷ 603 per person = 31 people"). Details: the range if people work 10% faster or slower, and the extra cost a day.

**Assumptions to confirm with DSV.**

- **Lines per person come from weekdays.** Average inbound + outbound lines on Mon–Fri ÷ today's 20 people (603 lines per person a day), so at 0% a typical weekday needs exactly today's 20. Settings "Base productivity on" can switch to all 7 days (505 lines per person; 0% then reads 24 on a typical weekday, as before). Changed number: at +20%, a typical weekday needs 24 (was 29), range 22–27 (was 27–32), busiest day 31 (was 37).
- **The manager Dashboard's "People needed today"** uses the same lines per person and the same Settings choice, so it matches the What-if at 0% for that day.
- **Cost per extra person-day** is S$92 (the old placeholder: S$2,200 a month, 44 h a week, 8 h a day), set on Settings. A monthly wage saved by the old version is converted once (÷ 23.83 working days a month, as the old cost did) and the old setting removed. Basic pay only; CPF, overtime and temp premiums are not included.

## Fix 8: One status vocabulary everywhere

**Problem.** The app uses at least nine status words for overlapping ideas: Act now, Watch, On track, To review, For context, Exact link on tiles; Overdue, Due soon, Prevent on cards. Users must learn each one, and the same colour means different words on different screens.

**Change.** Use four states on every tile, card and check:

| State | Icon + colour | Meaning | Replaces |
| --- | --- | --- | --- |
| Act now | ▲ red (late) | A problem exists now | Act now, Overdue |
| Coming up | ● amber (due) | Will become a problem today if nothing changes | Watch, Due soon, Prevent, To review |
| OK | ✓ green (ok) | At or better than usual | On track |
| Info | no icon, grey | Context with no good or bad direction | For context, Exact link |

1. Map every status in `screens/common.py` (tile and card builders) and `screens/checks.py` to one of the four.
2. On cards, show the time in plain words next to Coming up: "Coming up · at 12:00".
3. Define the four in one CSS class set (`.st-act`, `.st-soon`, `.st-ok`, `.st-info`) and delete the old status classes.

**Success criteria.**

- A search of `frontend/src` and `backend/app/screens` finds none of the old labels (Watch, To review, For context, Due soon, Prevent as a status).
- Every status on every screen is one of the four, with the same icon and colour (check the 11 screens).
- The legend paragraph on the overview fits in one line or one tooltip.

## Fix 9: Each screen answers its own question

**Problem.** Outbound opens with the same four tiles as the overview (1,460 / 81 / 313 / 61.1%), so users cannot tell they moved. Almost every tile carries a small chart, including Data checks counts of 20, 15 and 1, where the trend says nothing useful. Repetition and decoration hide what is new on each screen.

**Change.** Give each screen one question, and lead with the element that answers it:

| Screen | Its question | Lead with | Remove or move |
| --- | --- | --- | --- |
| Dashboard | How is today going? | KPI strip and main chart (Fix 5) | Nothing to act on here; actions live on Priorities |
| Priorities | What should I act on? | Goal bar and ranked cards (Fix 2) | Tiles and charts |
| Tasks | Is the work getting done? | Task list (Fix 4) | Glance bar |
| Outbound | Which orders are stuck, and where? | Grouped order list (lane, forwarder, country) | The four tiles repeated from Home |
| Inbound | Which deliveries are waiting too long? | "Waiting at the dock" table | Tile charts |
| Milkrun trace | Where did this carton go? | Search box and the dock-to-handover timeline | Keep as is |
| Trends | Is it getting better or worse? | The day-by-day charts | Nothing; charts live here |
| What-if | What if volume changes? | The answer as a headline (Fix 7) | Wordy result sentence |
| Data checks | Which records look wrong? | List of records to label | Charts on tiles with counts under 50 |

Rule for charts: keep a chart only where the shape over time changes a decision (on-time share, open orders through the day). Everywhere else, show the number and its comparison text.

**Success criteria.**

- No two screens open with the same set of tiles.
- Each screen's first 900 px shows its lead element from the table.
- Charts on tiles drop from about 20 to 8 or fewer across the app.
- In the re-test, when asked "what is this screen for?", people's answers match the question column on at least 7 of 9 screens.

## Fix 10: Plain language and tooltips

**Problem.** Users meet internal terms with no explanation: rule IDs as the first word of every card, "Prevent · fires at 12:00 (in 3 h)", "Twin checks", "Act early", "projection", "planned day", "Label each record; never delete". Step 0 will add the words your testers actually asked about; start with those.

**Change.** Replace these strings (most live in `backend/app/engine.py` and `screens/*.py`, a few in `views/*.tsx`):

| Now | Becomes |
| --- | --- |
| Prevent · fires at 12:00 (in 3 h) | Coming up · at 12:00 (in 3 h) |
| Twin checks: Order handed over | We’ll confirm when: the orders are handed over |
| Act early | Act now to prevent it |
| Late = handed over on a later calendar day than planned | ⓘ next to "Late" with that text |
| Next · projection | Expected (from this week’s pace) |
| Label each record; never delete | Mark each record as checked; nothing is deleted |
| OUT-01 as the first word | Small grey tag at the end of the meta line (Fix 3) |

1. Add an ⓘ tooltip component (`components/common.tsx`) and use it for: Late, Planned day, Expected, Milkrun, ASN, LPN, Coming up.
2. Keep rule IDs visible as tags: they prove each recommendation is explainable, which DSV asked for.
3. Write page subtitles as the screen's job: "Inbound: get today’s deliveries received on time."

**Success criteria.**

- Every word on the Step 0 "did not understand" list is either replaced or has an ⓘ.
- A search of `frontend/src` and `backend/app` finds none of the strings in the left column.
- In the re-test, people ask about at most 1 term each (baseline: count from Step 0).

## Fix 11: Each role sees its own screens

**Problem.** All 11 screens appear in the sidebar for every role, under four headings. An inbound supervisor sees Packing priorities, What-if and Settings, which are not their job, and has to work out which of 11 links matter.

**Change.** Show each role its own screens in a short list; put the rest under a collapsed "More" group, so every module stays one click away for the demo.

| Role | Own screens (Home first) | Under "More" |
| --- | --- | --- |
| Outbound supervisor | Dashboard, Priorities, Tasks, Outbound, Milkrun trace | the rest |
| Planner | Dashboard, Priorities, Tasks, Outbound, What-if | the rest |
| Inbound supervisor | Dashboard, Priorities, Tasks, Inbound, Milkrun trace | the rest |
| Operations manager | Dashboard, Priorities, Tasks, Trends, What-if, Settings | the rest |
| Data owner | Dashboard, Priorities, Tasks, Data checks, Rules | the rest |

1. Add a `ROLE_VIEWS` map next to `NAV_GROUPS` in `backend/app/service.py` and send it in `/api/meta`.
2. In `App.tsx`, render the role's own screens first (no headings), then "More" collapsed. Remember the open/closed state in `whtwin.ui.v1`.
3. Check the table above with the team before building; the planner and manager lists are the ones most open to debate.

**Success criteria.**

- Each role sees 4–6 links before "More".
- Every screen is still reachable within 2 clicks for every role.
- The Figma user flows are re-recorded after this fix (the plugin holds screens captured from the app, so the sidebar change shows only in a new recording).
- In the re-test, people open the right screen for Task 4 (inbound) on the first try.

## Fix 12: 3-step first-login tour and ? help

**Problem.** New users get no orientation: nothing says the app is a replay of one real week, what the cards are, or what happens after Approve. A tour cannot fix a confusing screen, which is why it comes after Fixes 1–9.

**Change.**

1. The first time a role opens the app, show 3 steps as small popovers pointing at the real elements, with Next and Skip on each:
   1. Header clock: "This is Fri 21 Aug, 09:00 in DSV’s real week (17–24 Aug). Replay the week here."
   2. Priorities list: "These need you. Each card says what is wrong and what to do."
   3. Approve button: "Approve sends the task to the right team. Follow-ups shows when we confirm it’s done."
2. Write the text per role (the inbound supervisor’s step 2 points at dock waits; the data owner’s at records to check).
3. Add a ? button in the header that opens a help panel: "Show the tour again", what each status means (Fix 8), what Late means, the keyboard keys (moved from the header in Fix 6).
4. Show a one-line banner on first visit only: "A replay of one real week of the client’s data. Nothing here changes DSV’s systems."
5. Store "tour seen" per role in `whtwin.ui.v1`; Reset demo clears it.

**Files.** New `frontend/src/components/Tour.tsx` and `Help.tsx`, `App.tsx`, `styles.css`. Build the popovers in-house (no new package), positioned from each target element’s `getBoundingClientRect()`.

**Success criteria.**

- The tour has at most 3 steps per role, each under 25 words, and can be skipped in one click.
- The tour never covers the element it points at, at 1440 × 900 and 1280 × 800.
- The tour is keyboard accessible: Tab reaches Next and Skip, Esc closes it, and focus returns to the page.
- It does not reappear after Skip or after the last step, until Reset demo or "Show the tour again".
- In the re-test (run half the people with the tour), the tour group is not slower on Task 1 than the no-tour group. If they are, cut or shorten the tour.

## Fix 13: Trends becomes the weekly review

**Purpose (shown under the page title).** "Look back over the week, find what keeps going wrong and why, and decide what to change." Main users: operations manager and planner. Others can open it read-only.

**Problem.** Trends was a set of week-level charts with no answer, did not follow the replay clock, and gave no way to act or to see the orders behind a bar.

**Change.**

1. Four sections, each a question with a one-line answer at the top worked out from the data:
   - "Are we shipping on time?" On time by planned day against the on-time target (Settings), by forwarder and by country, and the I7 forwarder × country matrix of orders overdue now. Example answer: "On time 2 of 4 weekdays; Thu 20 lowest at 61% (target 70%). 6 forwarders left 90%+ late, most late orders: FORWARDER 112 (575)."
   - "Is inbound keeping up?" Dock waits against usual by delivery type, receipts per day, and the SEQ / HBS share of received lines against the MGR-03 limit (with the AS / SEQ / HBS mix).
   - "Is the workload above what 20 people can handle?" Lines per day against the MGR-04 limit (1.25× the weekday average), with people needed on the What-if basis and an "Open What-if" link.
   - "Can we trust the data?" Data-check counts per day.
2. Insight cards: one per manager rule that fires in the filtered period (MGR-01 to MGR-04), plus OUT-04 / OUT-05 groups over their limit at the end of 2 or more days. Each card: the finding in one sentence with numbers, a small chart, the rule ID and limit, and one action (Create task, filled in; Change limit for the manager; Open What-if). Cards and answers state patterns, never causes (DSV addendum): no "bottleneck", "because" or "slowest stage".
3. A filter bar that stays at the top: dates (17–24 Aug), weekdays only or whole week, flow (Milkrun / Normal / other), forwarder, country and the definition of late (I6: A–D). Every section, chart and card follows it; forwarder and country apply to the outbound parts only. Kept in `whtwin.ui.v1`.
4. Follows the replay clock: days after the current time are not shown; today so far is marked "partial" and is not judged.
5. Click any bar, forwarder or country row to list the orders or deliveries behind it (each opens its dialog); a matrix cell opens that lane on Outbound.
6. Uses the shared bar chart (`SvgBars`, now clickable). The Fix 5d hover box comes when that branch is merged.
7. Stage timing (I4) and projection accuracy stay, under "More" at the bottom.

**Files.** `backend/app/screens/trends.py`, `backend/app/main.py` and `dev_server.py` (two filter parameters), `backend/tests/test_engine.py`; `frontend/src/views/Trends.tsx`, `components/charts.tsx` (`SvgBars` `onPick`; bar labels readable in dark mode), `components/Dialogs.tsx` (New task can arrive filled in), `App.tsx`, `ctx.ts`, `api.ts`, `types.ts`, `styles.css`. `engine.py` is unchanged: the page reuses `fwd_late`, `on_time`, `work`, `WEEK` and the same fields as MGR-01..04.

**Success criteria.**

- A manager can answer "Which forwarder should we review this week, and why?" in under 30 s (test with a person in Step 13).
- Each of the four sections shows its one-line answer above the fold at 1440 × 900.
- Every insight card names the rule, the limit, the evidence and one action.
- Changing any filter updates every section and card it applies to.
- No card or answer line claims a cause.
- Text contrast of at least 4.5:1 in light and dark.
- On time per day, forwarder late share, zone share and workload ratio equal the values the rules use (tests).

## Step 13: Re-test and compare

Run the Step 0 test again with 3–5 new people (not the same ones; they would remember the app), same setup and same four tasks. Add one question per screen from Fix 9, the 3-second test from Fix 5 and the What-if question from Fix 7: "What is this screen for?"

**Compare in one table for the final presentation:**

| Measure | Before (Step 0) | After | Target |
| --- | --- | --- | --- |
| Task 1 median time (s) | 68 (P1) |  | 41 or less |
| Task 1 completed | 1 of 1 timed | / 5 | at least 4 of 5 |
| Task 2 completed | 1 of 1 timed | / 5 | at least 4 of 5, in 20 s or less |
| Task 3 completed | 1 of 1 timed | / 5 | at least 4 of 5 |
| Task 4 completed | 1 of 1 timed | / 5 | at least 4 of 5 |
| Terms asked about (per person) | 1 ("Recommendations for you") |  | at most 1 |
| "What is this screen for?" correct | n/a | / 9 | at least 7 of 9 |
| Dashboard 3-second test (Fix 5) | n/a | / 5 | at least 4 of 5 |
| What-if answer found in 15 s (Fix 7) | missed (P3) | / 5 | at least 4 of 5 |
| What-if: how many extra people on Tuesday if volume grows 20%? (Fix 7) | n/a | / 5 | under 10 s |
| Trends: "Which forwarder should we review this week, and why?" (Fix 13, managers) | n/a | / 5 | under 30 s |
| Replay described as jumping or slow | yes (P2) |  | nobody |

**Success criteria for the whole plan:** every target in the table is met. Any target that is missed points back to its fix; note it as a next step in the presentation rather than hiding it.

## References

IEEE style. Web sources accessed 1 Dec 2026.

&#91;1\] S. Few, *Information Dashboard Design: The Effective Visual Communication of Data*. Sebastopol, CA, USA: O'Reilly Media, 2006.

&#91;2\] S. Few, "Bullet graph design specification," Perceptual Edge, Oct. 2013. \[Online\]. Available: <https://www.telerik.com/docs/default-source/blogs-docs/bullet_graph_design_spec-pdf>

&#91;3\] A. Sarikaya, M. Correll, L. Bartram, M. Tory, and D. Fisher, "What do we talk about when we talk about dashboards?," *IEEE Trans. Vis. Comput. Graphics*, vol. 25, no. 1, pp. 682–692, Jan. 2019, doi: 10.1109/TVCG.2018.2864903. \[Online\]. Available: [https://www.tableau.com/research/publications/what-do-we-talk-about-when-we-talk-about-dashboards](https://tableau.com/research/publications/what-do-we-talk-about-when-we-talk-about-dashboards)

&#91;4\] B. Bach, E. Freeman, A. Abdul-Rahman, C. Turkay, S. Khan, Y. Fan, and M. Chen, "Dashboard design patterns," *IEEE Trans. Vis. Comput. Graphics*, vol. 29, no. 1, pp. 342–352, Jan. 2023, doi: 10.1109/TVCG.2022.3209448. \[Online\]. Available: <https://dashboarddesignpatterns.github.io>

&#91;5\] P. Laubheimer, "Dashboards: Making charts and graphs easier to understand," Nielsen Norman Group. \[Online\]. Available: <https://www.nngroup.com/articles/dashboards-preattentive/>

&#91;6\] J. Nielsen, "10 usability heuristics for user interface design," Nielsen Norman Group. \[Online\]. Available: [https://www.nngroup.com/articles/ten-usability-heuristics/](https://nngroup.com/articles/ten-usability-heuristics/)

&#91;7\] M. R. Endsley, "Toward a theory of situation awareness in dynamic systems," *Human Factors*, vol. 37, no. 1, pp. 32–64, 1995, doi: 10.1518/001872095779049543.

&#91;8\] *Human Machine Interfaces for Process Automation Systems*, ANSI/ISA-101.01-2015, International Society of Automation, 2015. Summary: <https://control.com/technical-articles/going-gray/>

&#91;9\] B. R. Hollifield, "How to maximize operator effectiveness with a high-performance HMI," ISA Interchange. \[Online\]. Available: <https://blog.isa.org/the-high-performance-hmi>

&#91;10\] C. Titze, "What supply chain managers should know about control towers," Supply Chain Dive (Gartner opinion piece). \[Online\]. Available: <https://www.supplychaindive.com/news/gartner-what-supply-chain-managers-should-know-about-control-towers/574098/>

&#91;11\] Warehousing Education and Research Council (WERC), "Top 12 distribution center metrics," from the 2025 DC Measures Report, Yale Materials Handling, 2025. \[Online\]. Available: <https://www.yale.com/globalassets/coms/yale/north-america/documents/white-papers/snack-drawer/YALE-1520_WERC-DC-Metrics-infographic.pdf>
