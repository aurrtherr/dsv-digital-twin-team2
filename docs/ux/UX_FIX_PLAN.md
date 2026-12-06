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
| 5b | Dashboard as the idle screen | Added 1 Dec: when nobody touches the app, it becomes a wall display; builds on Fix 5 | Half a day |
| 6 | Slim header, smooth and fast replay | Tester P2; replay is mandatory scope, so it stays visible | 1 day |
| 7 | What-if states its answer first | Tester P3; small | 2 hours |
| 8 | One status vocabulary | Easier once Fixes 2–5 have removed duplicate tiles | Half a day |
| 9 | Each screen answers its own question | Removes repeated tiles and charts on the other screens | 1 day |
| 10 | Plain language and tooltips | Best done once layouts are stable | 1 day |
| 5d | Hover values on every chart | Added 1 Dec; done 2 Dec | Half a day |
| 13 | Trends becomes the weekly review page | Added 1 Dec; done 2 Dec. Gives the manager-review rules (MGR) a home | 1.5 days |
| 14 | Prediction layer you can check | Added 2 Dec; done 2 Dec. Projections already exist on every role but disagree and are never checked | 2–3 days |
| 15 | Ask Dymos assistant panel | Added 2 Dec; done 2 Dec. After 14, so it can quote the projections | 2 days |
| 16 | Several languages (English and 中文) | Added 2 Dec. After 15 so the assistant's text is translated too; before 11 and 12 so the tour is written once in every language | 1.5 days |
| 17 | Priorities and Tasks become one Work page | Added 2 Dec. Deciding and tracking are one loop; before 11 and 12 so navigation and the tour are built on the final pages | 1 day |
| 11 | Each role sees its own screens | Safe once each screen has a clear job | Half a day |
| 12 | Guided tour with Pallet Pal (short and full, per role) and ? help | Explains the finished interface, so it is built last | 2–3 days |
| 12b | Tour additions: Task step in the short tour, a tour of every screen | Added 3 Dec. The short tour stopped before the priorities, and the full tour showed only "More" for screens outside the role | 1 day |
| Last | Re-test and compare | Evidence for the final presentation | 30 min |

**Build order from 2 Dec:** 14 (prediction) → 15 (assistant) → 16 (languages) → 17 (Work page) → 11 (role navigation) → 12 (tour) → the last step, the re-test. Fixes 1 to 10, 5b to 5d, 13, 14 and 15 are done; 16 is next.

After every fix: run `pytest` in `backend/` and `npm run build` in `frontend/`, check the five role flows still work, and tick the fix in `WORK_SPLIT.md`.

Ready-to-paste prompts for each fix, with the merge steps between them: Claude Code prompts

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

**Success criteria for Step 0:** at least 3 people tested; every row above filled in; a list of the words people asked about. Save this table: the last step repeats it with the same tasks.

**Results so far (1 Dec).** P1 completed all four tasks. Their times were entered in the "done?" columns: read as Task 1 in 1 min 08 s (68 s), Tasks 2 and 3 in 20 s each, Task 4 in 15 s. The baseline for the last step is therefore Task 1 = 68 s. P2 and P3 left notes but no times; add them if you can, and keep times and yes/no in separate columns so the last step compares like with like.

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

The Dashboard is for seeing, Priorities for deciding, Tasks for doing and checking. The Dashboard opens after login, so each person first sees how today is going and then goes to Priorities to act (changed 2 Dec; the first build opened Priorities, because testers went straight for the recommendations).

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

1. Add a page "Priorities", one click from the Dashboard (it opened by default after login until 2 Dec; the Dashboard opens first since then).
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

- Every role reaches Priorities in one click from the Dashboard, and its first action button is visible without scrolling at 1440 × 900.
- The goal bar shows current value, target and projection, and differs for each of the 5 roles.
- Packing groups appear only for the planner and the outbound supervisor.
- In the re-test, Task 1 median time is 41 s or less (40% faster than P1's 68 s), at least 4 of 5 people complete it, and nobody calls the page or its name confusing.

**How to test.** Switch through the 5 roles at Fri 21 Aug 09:00 and Tue 18 Aug 03:00. Each must land on its Dashboard and open Priorities with its own goal and list; approve one card and check it appears in Tasks.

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

## Fix 5b: Dashboard as the idle screen

**Why.** A twin often runs on a screen on the floor or in the supervisor's office. When nobody is using it, it should show how today is going, not whatever page was left open. This matches the at-a-glance purpose of a dashboard \[1\], \[5\].

**Change.**

1. After **2 minutes** with no mouse movement, click, key press, scroll or touch, switch to Display mode: the role's Dashboard filling the whole window, with no sidebar, header or prototype controls, and larger numbers for reading from a few metres away.
2. Do not start Display mode while a dialog, a form with typed text, the task side panel, the tour, or a slider drag is open.
3. In Display mode, keep updating as the replay clock moves, and show one quiet line at the bottom: "Display mode · move the mouse or press any key to return" with the time.
4. Any mouse movement, key press or touch returns to the exact screen and scroll position the person left. Nothing they had open is lost.
5. Browsers only allow true full screen after a click, so Display mode fills the window instead. A "Full screen" button in Display mode switches to true browser full screen for a wall screen.
6. Settings gets a **Display** section that every role can change (unlike the limits, which only the operations manager can change): "Show the Dashboard when idle" on or off (default on), and "After" with 1, 2, 5, 10 or 15 minutes (default 2). Saved per browser.

**Why 2 minutes.** One minute is too short: people read a card or wait on a phone call without touching the mouse for longer than that, and the screen would flip mid-task. Five minutes is long enough that a forgotten page shows for a while. Two minutes is a common screensaver-style default, and the setting covers other needs.

**Files.** `frontend/src/App.tsx` (idle timer and Display mode), new `components/DisplayMode.tsx`, `views/Dashboard.tsx` (large-type variant), `views/Settings.tsx` (Display section), `ctx.ts` (saved settings). No backend change.

**Success criteria.**

- With the default, Display mode starts 2 minutes (± 5 s) after the last input, for every role.
- It never starts while a dialog, typed form, task panel, tour or drag is open.
- Any input returns to the same screen and scroll position, with nothing lost.
- The Display section works for all 5 roles; "Off" stops Display mode, and the chosen time is still set after a page reload.
- Display mode fits 1440 × 900 and a 1920 × 1080 screen with no scrolling.
- The "After" setting is in minutes: set to 1 minute, Display mode starts at 60 s (± 5 s), not after a few seconds. (Added 1 Dec after the first build started after 2 s.)
- In Display mode no arrow, label or legend overlaps a card or another label, the mouse pointer is hidden until it moves, and nothing is cut off or scrolls sideways at 1024, 1280, 1440 and 1920 px wide.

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
3. The screen moves with the slider while dragging (live scrubbing): every hour in the visible timeline is pre-loaded in the background, so each hour the thumb passes shows at once from the cache, with numbers and bars animating between hours. An hour not yet cached shows the nearest cached hour with a small loading mark, and stale requests are cancelled. (Changed 1 Dec: earlier this said to fetch only when the drag stops.)
4. Play mode steps every 2 s and waits for the next screen before moving on, so it never skips.
5. On first load, show the existing loading screen with a progress estimate, and ping the server when the page opens so it is awake by the time the user clicks.

**Files.** `frontend/src/components/Timeline.tsx`, `App.tsx` (header and banner), `styles.css`. The UI state key `whtwin.ui.v1` gets a `tlOpen` flag. No backend change.

**Success criteria.**

- Header height is no more than 64 px when collapsed; the page content starts at least 45 px higher than today.
- Replay is reachable in one click from every screen, and the expanded timeline works exactly as before (drag, keys, landmarks).
- Whenever the clock is not at Now, the banner is visible.
- In the re-test, at least 4 of 5 people complete Task 3 ("see yesterday at 18:00").
- While dragging, the screen follows the slider: a cached hour shows in under 100 ms, and every hour in the visible timeline is cached within 30 s of opening the app.
- In the re-test, nobody describes the replay as jumping or slow (P2 did).
- With the prototype controls hidden (they are not part of the product), at least 3 collapsed cards fit on the first screen of Priorities, under the goal bar, for every role at 1440 × 900. Moved here from Fix 3 on 1 Dec: the cards are short enough, but today's header leaves room for only 2.
- Every header, banner and replay control (including "Back to now") has a text contrast of at least 4.5:1 in both light and dark mode.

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

## Fix 12: Guided tour with Pallet Pal

Pallet Pal walks each role through its own Dashboard in four steps (See, Diagnose, Predict, Recommend), and a longer tour, in short chapters, is there for anyone who wants it. Built last, once the screens stop changing.

**What the research says.**

- Length decides completion: 3-step tours are finished 72% of the time and 4-step tours 74%, but tours of 7 or more steps only 16% \[15\].
- Tours people start themselves (by a click) are finished 67% of the time, against 31% for tours that pop up after a delay \[15\].
- A progress indicator raises completion by about 12% and lowers dismissals by 20% \[16\].
- Users often skip tutorials shown at launch, and in a test with 70 users, a deck-of-cards tutorial did not improve task success \[17\], \[18\]. So the tour points at the real screen (not slides), stays short and can always be skipped; the screens themselves must still make sense without it.
- Motion that starts by itself and runs longer than 5 seconds needs a way to pause, stop or hide it \[19\], and the reduced-motion setting of the computer should be respected \[20\].

**The short tour (first log-in per role, 4 steps).**

1. A welcome card from Pallet Pal: "Take the 1-minute tour" or "Skip for now". Nothing starts until the person chooses.
2. Four steps on the role's own Dashboard, each highlighting the real element:

| Role | 1 See | 2 Diagnose | 3 Predict | 4 Recommend |
| --- | --- | --- | --- | --- |
| Inbound supervisor | Deliveries waiting at the dock (tile) | Where it is stuck, by delivery type | Dotted line: at the dock at 18:00 | "Need you": IN-01 card, then Act now |
| Outbound supervisor | Open orders past their planned day | Where it is stuck, by country and forwarder | Projected orders still open at the 18:00 cut-off | OUT-03 "Coming up" card, then Approve |
| Planner | Due today, not fully packed | Unpacked orders by country and forwarder | Packed share projected to the 12:00 check | OUT-06: propose to the supervisor |
| Operations manager | On time this week against 70% | Forwarders with the most overdue orders | Today's on-time projected to midnight | MGR cards and People needed, then What-if |
| Data owner | Open data issues | Issues by check | Open issues projected to 18:00 | DQ cards, then label the records |

3. A last card, "Where to find the rest": points at the sidebar groups, the ? menu and Ask Dymos, then "Done".

**The full tour (opt-in, from the ? menu).** Four chapters of at most 4 steps each, which a person can stop after any chapter: Home (Dashboard, Work), Floor (Outbound or Inbound, Milkrun trace), Analyse (Trends, What-if, projections), and Tools (Replay the week, Display mode, Ask Dymos, Settings). Each role sees only the screens it has after Fix 11.

**How it behaves.**

1. Click or tap anywhere on the dimmed area, or press →, Enter or Space, to go on; ← goes back. Clicking the highlighted element lets the person try it.
2. "Skip tour" is on every step, and Esc does the same. Skipped tours do not come back by themselves; the ? menu offers Short tour, Full tour and "Tour of this screen".
3. Progress shows as "Step 2 of 4" with dots; the full tour also shows "Chapter 1 of 4".
4. Pallet Pal stands beside the speech bubble and never covers the highlighted element; each step has its own animation. Each animation plays for at most 5 seconds, then holds its last frame; with reduced motion turned on, a still image shows instead.
5. Seen or skipped is remembered per role in `whtwin.ui.v1`; the idle Display mode never starts during a tour.
6. Tour text lives in the language files from Fix 16.

**Assets.** 26 Pallet Pal animations, listed in the brief on the Claude Code prompts tab, saved to `frontend/src/assets/brand/mascot/`.

**Files.** New `components/Tour.tsx`, `tour/steps.ts` (steps per role), `components/Mascot.tsx`; the ? menu in `Help.tsx`; `App.tsx`. Position the highlight with `getBoundingClientRect`, so it follows layout changes.

**Success criteria**

- A first-time user of each role sees the welcome card once; the short tour takes under 60 seconds.
- Skip, Esc, Back and Next work by mouse, touch and keyboard; focus moves into the bubble and returns afterwards.
- No step's highlight is off-screen or covered by the mascot at 1280 × 800 and 1440 × 900, light and dark.
- No animation plays longer than 5 seconds; reduced motion shows still images.
- In the re-test, at least 4 of 5 testers finish the short tour, and every tester can say what the Predict step showed.

## Fix 12b: Tour additions (Task step, tour of every screen)

Added 3 Dec, after Fix 12 was merged. Two gaps:

- The short tour ends on the Dashboard's "need you" panel. It never opens the Task page, where the priorities are ranked (Act now, Coming up, Waiting on others) and where the work is done.
- The full tour shows only the role's own screens. A screen outside that list either gets no step, or (for the manager) is covered by a single step pointing at "More". Nothing in the app walks through every module, and the demo needs that.

**Change 1: the short tour gets a fifth step, "Act: the Task page".**

1. It goes after Recommend and before "Where to find the rest". Recommend points at the cards, and this step shows where they are acted on.
2. The step opens Task on the **To decide** tab. It highlights the tab row and the top of the list: the first priority group, or the "nothing to decide" message when there are no cards.
3. The text is written for each role, like the other four steps. For example:
   - Outbound supervisor: "Act now first, then Coming up. Approve a card and it moves to In progress."
   - Planner: adds the packing groups.
   - Data owner: names the DQ cards.
4. The tour does not change the tab the person picked. When the tour ends, Task opens on the tab saved in `whtwin.ui.v1`, as before.
5. Progress now reads "Step n of 5". "Where to find the rest" and "Done" stay uncounted.

**Change 2: a fourth tour in the ? menu, "Tour of every screen".**

It covers every screen in the app, whatever the role, plus the tools. There are 5 chapters of at most 4 steps, and the person can stop after any chapter:

| Chapter | Steps |
| --- | --- |
| 1 Home | Dashboard · Task · the To decide / In progress / Done tabs |
| 2 Floor | Outbound · Inbound · Milkrun trace · Recent activity |
| 3 Analyse | Projections (Dashboard) · Trends · What-if |
| 4 Data and setup | Data checks · Rules · Settings |
| 5 Tools | Replay the week · Display mode · Ask Dymos · the ? menu |

1. That is 17 steps, about 5 minutes. It is opt-in only and never offered on first log-in, because the research above shows long tours are rarely finished \[15\].
2. If a screen is not one of the role's own, its step opens the "More" group (as clicking the link does) and adds one line: "For your role, this is under More."
3. Each step uses the existing `tour.screen.*` text. The only new texts are the ? menu step, the "under More" line and the chapter name "Data and setup".
4. The ? menu lists four tours:
   - Short tour (1 min)
   - Tour of my screens (the current full tour, renamed so the two long tours are told apart)
   - Tour of every screen (about 5 min)
   - Tour of this screen
5. Everything else works as in Fix 12:
   - Pallet Pal's placement and the 5-second animation limit, with a still image under reduced motion.
   - Keys, touch, Skip and Esc, and moving focus into the bubble and back.
   - Display mode and Ask Dymos stay off during a tour.
   - It does not change `tourSeen`.

**Files.**
- `tour/steps.ts`: the Task step, per role; `allTour()`.
- `components/Tour.tsx`: chapter count, the "under More" line.
- `components/Help.tsx`: the fourth button.
- `App.tsx`: the new tour kind.
- `views/Work.tsx`: a tab shown only during the tour, which is not saved.
- en.json and zh.json.

There are no backend, rule or number changes.

**Success criteria**

- Short tour: 5 counted steps for every role. Step 5 shows Task on To decide, and the highlight is on screen and not covered. Afterwards, Task opens on the tab the person had picked.
- The short tour still takes under 60 seconds, reading time included. If not, shorten the step texts rather than drop a step.
- Tour of every screen: for each of the 5 roles, all 11 screens get at least one step, plus Replay, Display mode, Ask Dymos and ?. No chapter has more than 4 steps, and stopping after a chapter works.
- On screens that are not the role's own, the More group is open and the "under More" line shows. On the role's own screens, the line does not show.
- No highlight is off-screen or covered by the mascot at 1280 × 800 and 1440 × 900, light and dark, in all 4 tours.
- Every new text is in English and 中文, and the client-name check passes.

## Fix 14: Prediction layer you can check

One forecast engine powers every projection in the app, each shown with a range and its method, and the replay scores each projection against what really happened. This turns the prediction layer from scattered dotted lines into evidence for the report.

**Problem (walkthrough of all 5 roles, Thu 20 Aug 14:00, 2 Dec).** Every role already projects something: the Dashboard's dotted line, the Priorities goal bar, and the "Coming up today" cards. But:

- the same measure gets two numbers: the data owner sees 113 open issues at 18:00 on the Dashboard and 90 on Priorities;
- outbound shows three related forecasts (1,565 handed over by 18:00, 1,927 still here at 18:00, 77% on time by midnight) with nothing saying how they relate;
- at 14:00 the planner's goal bar still projects the 12:00 packing check, which has already passed;
- Dashboard projections have no range, while goal bars and cards do;
- nothing says whether a projection came true, even though the replay knows;
- no order-level forecast: Outbound cannot say which open orders are likely to be late.

**How to make one week of data enough.** A forecast is only as good as its history, and we have 5 weekdays, 2 weekend days and Mon 24. These choices keep the predictions honest and still useful:

1. **Predict within the day only.** Project to the end of the shift (1 h, 3 h, the 12:00 check, the 18:00 cut-off, midnight). One week gives 5 comparable weekdays for that; it gives no evidence for next week, so the app never forecasts other days.
2. **Leave the day out.** A projection for Thursday uses the usual profile of the other weekdays, never Thursday itself (weekend days separately). In live use that profile would come from the previous 4 to 8 weeks; here the other days of the week stand in for them. Record this as a working assumption (WA-25) and say it in the demo.
3. **Also run the strict check.** Score the projections a second way, using only days before the replay date (rolling origin, \[12\]). It has less history but uses no future data, so the report can quote both.
4. **Beat two simple benchmarks.** A projection is shown only if it beats "usual for this hour" and "same as now". If it doesn't, the screen shows the usual level instead \[13\].
5. **Ranges from the spread.** Low and high come from the 10th to 90th percentile of the other days, and the accuracy panel reports how often the actual landed inside (target: 8 in 10).
6. **Lookup rates, not a model, for orders.** "Likely late" is the late share of similar orders on the other days (same forwarder, created before or after 12:00, packed or not by this hour), hidden when fewer than 20 orders are similar.

**Change.**

1. New `backend/app/forecast.py`: one function per projection, each returning value, low, high, the days used and a one-sentence method. Every current projection moves onto it: Dashboard lines for all 5 roles, Priorities goal bars, the "Coming up today" cards (OUT-03, IN-01, the manager's end-of-day on-time card) and the manager's "People needed today" tile.
2. One way to show it: the word "Projected", the range ("about 1,927 (1,696–2,158)"), the method on hover. Dashboard and Priorities show the same number for the same measure, and outbound labels which measure each one is.
3. When a target time passes, show the result, not a projection ("12:00 check: 99% packed, 36 orders short").
4. **Time to limit:** where a measure is heading over a limit, say when ("crosses the 20-order forwarder limit around 16:00"), and link to the card that acts on it.
5. **Outbound "Likely late" column** for open orders (point 6 above), with the reason in words. Priorities may use it as a tie-breaker only.
6. **Trends: "How good are our projections?"** For each projection, what it said at 09:00, 12:00 and 15:00 against what happened: average error, share inside the range, and whether it beat both benchmarks, by both checks.

**Wording.** "Projected", "usual", "similar orders were late". Never "will", "AI" or a cause, which keeps it inside the addendum's scope.

**Files.** New `backend/app/forecast.py` and tests; `screens/common.py`, `dashboard.py`, `priorities.py`, `outbound.py`, `trends.py`; `views/Dashboard.tsx`, `Priorities.tsx`, `Outbound.tsx`, `Trends.tsx`; `components/charts.tsx` for the range band.

**Success criteria**

- A test fails if any projection reads data from its own day.
- Dashboard and Priorities show the same value for the same measure at the same hour, for all 5 roles.
- Every projection on screen shows "Projected", a range and its method.
- No projection of a time that has passed.
- The accuracy panel lists every projection with its error, range coverage and benchmark result; at least the outbound cut-off projection beats both benchmarks, or the screen falls back to "usual".
- A tester answers "How many orders will still be here at 18:00, and how sure is that?" in under 15 seconds.

**Backtest results: tomorrow's lines (added 6 Dec with UX fix 20, rule MGR-05).** The one projection that looks past midnight: inbound + outbound lines for the next day, made at 15:00 the day before (the "Staffing check hour" on Settings). Outbound = lines on orders already planned for tomorrow ÷ (1 − the share of a day's outbound lines usually not yet on the books at that hour, from the other days of tomorrow's kind); when that share is over 90% (weekends) the usual number of those later lines is added instead. Inbound = the usual level for that kind of day. Tomorrow is always left out, so the projection never reads tomorrow's actual lines (test). Range = ± the 80th percentile of the errors on the other days.

| Made → for | Projected | Actual | Error | "Same as today" error | "Usual" error | Range | Inside? |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Mon 17 → Tue 18 | 13,021 | 15,349 | −2,328 | −944 | −4,108 | 10,892–15,151 | no |
| Tue 18 → Wed 19 | 9,411 | 9,236 | +175 | +6,113 | +3,533 | 6,808–12,015 | yes |
| Wed 19 → Thu 20 | 12,379 | 10,407 | +1,972 | −1,171 | +2,069 | 9,955–14,803 | yes |
| Thu 20 → Fri 21 | 8,280 | 10,915 | −2,635 | −508 | +1,434 | 6,423–10,138 | no |
| Fri 21 → Sat 22 | 5,731 | 4,643 | +1,088 | +6,272 | +1,091 | 3,149–8,313 | yes |
| Sat 22 → Sun 23 | 4,646 | 5,734 | −1,088 | −1,091 | −1,091 | 2,064–7,228 | yes |
| Sun 23 → Mon 24 | 13,291 | 10,722 | +2,569 | −4,988 | +1,340 | 10,964–15,619 | no |
| **Average error (lines)** | | | **1,694** | **3,012** | **2,095** | | **4 of 7** |

It beats both benchmarks on average, but not on every day: a benchmark is closer on 4 of the 7 (made Mon 17, Wed 19 and Thu 20: "same as today"; made Thu 20 and Sun 23: "usual"). Range coverage is 4 of 7, below the 8 in 10 target: with 7 days the range comes from only 6 errors, and the weekend days have one other weekend day to learn from. The card therefore shows the range and says it is "a simple ratio from 20 people, not a staffing plan". Shown on Trends › "How good are our projections?".

## Fix 15: Ask Dymos assistant panel

A panel on the right answers questions about the twin from the twin's own data. It quotes numbers, links to the screen or records behind them and names the rule that applies, but it never invents a number, a cause or a recommendation of its own.

**Why.** New users do not know which screen answers their question. The client asked for explainable, rule-based recommendations, so the assistant explains the twin rather than replacing its rules.

**Change.**

1. **Panel.** "Ask Dymos" opens from a button at the right of the header. At 1280 px and wider it is a third column beside the page (sidebar | page | panel, 380–420 px): the page moves over and shrinks, so the panel never covers it, and goes back to its normal width when the panel closes (changed 2 Dec; the first build sat in the right margin and covered part of the page at 1440 px). Narrower, it slides over the page with a dimmed background. It closes with Esc, remembers open or closed, and is hidden in Display mode and during the tour.
2. **It knows the context:** role, screen, replay time and filters. It starts with 3 suggested questions for that screen (Outbound: "Which forwarder should I call first?"). Clicking one fills the question box without sending it, so the person can edit it, then press Enter or Ask.
3. **It answers from tools, not memory.** Read-only backend functions: the current screen's data, rules and limits, KPIs, projections from Fix 14, and order or ASN lookup. Each answer shows the numbers it used and links to them.
4. **It cannot act on its own.** It can draft a task or point to a card; a person clicks to create or approve it. It cannot change limits or settings.
5. **Rules for its answers.** Patterns, never causes; "the client", never the client's name; "I can't tell from this data" when the data is not there.
6. **Limits.** At most 20 questions per session, 600 output tokens per answer and 30 seconds per answer, so a demo cannot run up a large bill.
7. **Provider and model.** Settings > Assistant lets each person choose Claude (Sonnet, Opus or Haiku 5.5) or Gemini (3.5 Flash-Lite only), with one key per provider. The server key (`ANTHROPIC_API_KEY` or `GEMINI_API_KEY`) decides the default provider.

**Where the API key lives.** Both ways work; use the first for the showcase.

| Option | How it works | Use for | Risk |
| --- | --- | --- | --- |
| Server key (recommended) | `GEMINI_API_KEY` or `ANTHROPIC_API_KEY` sits in the backend's environment on Render; the browser never sees it | The deployed demo and the showcase | Low; the team pays for every visitor's questions, so keep the limits on |
| Your own key in Settings | Settings > Assistant: choose the provider, paste its key, kept in this browser until "Forget key"; shown as its last 4 characters; it goes to our backend with each question and is never stored or logged there | Local testing; a teammate trying it | Anyone using that browser, or its developer tools, can read the key. The provider warns against keys held in a browser for this reason \[14\] |

If the backend has a key for the chosen provider, the app uses it and hides the key field. Never put a key in the code, the repo or `.env` files that are committed.

**Before using it with real data.** The assistant sends the client's data to an outside AI provider. Check with Prof. Xu first, together with the data-privacy question already open under I19.

**Files.** New `backend/app/assistant.py` (tools and the calls to Claude and Gemini) and `backend/tests/test_assistant.py`, routes in both `main.py` and `dev_server.py`; new `components/Assistant.tsx` (panel and Settings > Assistant), shown in `App.tsx` and `views/Settings.tsx`.

**Success criteria**

- 10 test questions (2 per role) are answered with numbers that match the screens.
- Asked "why is forwarder 013 late?", it describes the pattern and says it cannot tell the cause from this data.
- A saved key is never shown again in full and "Forget key" removes it.
- Without any key, the panel explains how to set one up instead of failing.
- At 1280 px and wider the panel never covers the page: nothing is cut off and nothing scrolls sideways with the panel open or closed; the panel is hidden in Display mode.
- No answer contains the client's name.

## Fix 16: Several languages

All text moves into one file per language, English and Simplified Chinese first, and each person picks a language in Settings > Display or on the log-in page.

**Change.**

1. `react-i18next`: `locales/en.json` and `locales/zh.json`, grouped by screen. No hard-coded text in the frontend; counts use plurals, never joined strings.
2. Text the backend writes (card titles and reasons, goal bars, what-if sentence, task history) comes back as a message key plus values, translated by the frontend.
3. Numbers, dates and times follow the language.
4. Rule IDs, forwarder and country codes, order, ASN and carton numbers stay as they are.
5. The assistant (Fix 15) answers in the chosen language.
6. A teammate who reads Chinese checks `zh.json` before the showcase; until then Settings marks it "translation in review".

**Success criteria**

- Switching language updates every screen at once, for all 5 roles, with no reload.
- A test finds every key used in code in both files, with no empty values.
- No text is cut off or overlaps at 1440 × 900 in either language, including Display mode.
- The client-name check also scans both language files.

## Fix 17: One Work page for Priorities and Tasks

Priorities (what to decide) and Tasks (what is being done) become one page, Work, so a person approves a card and sees it being tracked without leaving the page. Home then has two pages: Dashboard and Work.

**Why.** Approving a card on Priorities sends it to Tasks, so every decision means a page switch to check that it landed. The two pages share the same people, cards and teams; together they are one loop: decide, act, confirm.

**Change.**

1. One page, "Work · \<role>", with the goal bar from Priorities at the top.
2. Under it, three tabs with counts: **To decide** (the Priorities cards: Act now, Coming up, Waiting on others, and packing groups for the planner and outbound supervisor), **In progress** (open tasks, with the Mine / I assigned / All open filters and grouping from Fix 4) and **Done** (done, cancelled and dismissed, with history).
3. It opens on To decide when there is at least one Act now card, otherwise on In progress.
4. Approving a card moves it to In progress with a short message, "Moved to In progress · Undo", and both counts update. The task side panel (due, team, note, cancel) works as before.
5. The sidebar shows Work with one badge: Act now cards plus overdue tasks. The old Priorities and Tasks links open Work on the matching tab, and Dashboard's "need you" panel links to Work.
6. Every Fix 2 and Fix 4 success criterion still holds on the new page.

**Files.** New `views/Work.tsx` built from `Priorities.tsx` and `Tasks.tsx`; `screens/priorities.py` and `screens/tasks.py` stay as data sources; `service.py` (sidebar), `App.tsx` (routes), `views/Dashboard.tsx` (links), the assistant's suggested questions.

**Success criteria**

- A tester approves a card and finds it in In progress without leaving the page.
- Usability Task 1 (approve the right card) takes no longer than the 68 s baseline.
- Every Fix 2 and Fix 4 criterion passes on Work, for all 5 roles.
- Old links to Priorities and Tasks still work.
- At 1440 × 900, with the assistant panel open or closed, nothing is cut off.

## Last step: Re-test and compare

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

&#91;12\] I. Svetunkov, "Rolling origin," greybox package vignette, 2025, after L. J. Tashman, "Out-of-sample tests of forecasting accuracy: an analysis and review," *Int. J. Forecasting*, vol. 16, no. 4, 2000. \[Online\]. Available: https://cran.ms.unimelb.edu.au/web/packages/greybox/vignettes/ro.html

&#91;13\] R. J. Hyndman, "Measuring forecast accuracy," in *Business Forecasting: Practical Problems and Solutions*, summarised by SAS, 2016. \[Online\]. Available: https://blogs.sas.com/content/forecasting/2016/03/18/rob-hyndman-measuring-forecast-accuracy

&#91;14\] S. Willison, "Claude's API now supports CORS requests, enabling client-side applications," 23 Aug. 2024. \[Online\]. Available: https://simonwillison.net/2024/Aug/23/anthropic-dangerous-direct-browser-access

&#91;15\] Chameleon, "What 550M data points say about your product tour," 2025. \[Online\]. Available: https://www.chameleon.io/blog/mastering-product-tours

&#91;16\] Chameleon, "What we learned analyzing 15 million product tour interactions." \[Online\]. Available: https://www.chameleon.io/blog/product-tour-benchmarks-highlights

&#91;17\] Nielsen Norman Group, "Onboarding tutorials." \[Online\]. Available: https://www.nngroup.com/articles/onboarding-tutorials/

&#91;18\] Nielsen Norman Group, "Mobile tutorials." \[Online\]. Available: https://www.nngroup.com/articles/mobile-tutorials/

&#91;19\] W3C, "Understanding SC 2.2.2: Pause, Stop, Hide," WCAG 2.2. \[Online\]. Available: https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide

&#91;20\] web.dev, "Animation and motion," Learn Accessibility. \[Online\]. Available: https://web.dev/learn/accessibility/motion