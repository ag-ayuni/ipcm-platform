# IPCM — Integrated Project Controls & Constraint Management · v6.25.1

Al-Ayuni's (AICC, Infrastructure BU) project controls application. It works only from **Excel files in the agreed structure** — the
**master schedule** and the **4-week / 4-month look-aheads** (P6 exports) — plus **manual entry**. It does not integrate with other systems.

It provides:
- **Master schedule as baseline reference** — imported from P6 (budget, dates with actual markers, Critical, activity status); the first one is the baseline, with variances per activity.
- **Critical path** from the master schedule's *Critical* column (critical limit in System settings).
- **Weekly 4-week and monthly 4-month look-aheads**, each kept as a version, with revisions and side-by-side comparison.
- **Constraints with their own remarks and action dates**: each ticked column of the look-ahead carries its own remarks and action date, read from the file and editable in the activity form.
- **PCM → PD approval** of readiness.
- **Uncontrolled works acceptance**: PD → VP of Project Management → CEO Infrastructure BU → Board, with a cost-reduction loop.
- **Central constraint register**: every Controlled / Uncontrolled activity of the current plans, plus constraints raised by hand; Identify → Register → Assign → Resolve → Verify → Close.
- **Actions report** and **Constraint Clearance Performance** for following up the actions.

See [docs/CONTROLS.md](docs/CONTROLS.md) for the rules and [docs/USER_GUIDE.md](docs/USER_GUIDE.md) for the user guide.

| Layer | Technology |
|---|---|
| Frontend | React 18, Vite 5, React Router 7, TanStack Query 5, Recharts, Lucide icons, self-hosted Figtree font |
| Backend | Python 3.15.3, Django 6.1.4, Django REST Framework 3.18, SimpleJWT 5.5 (rotation + blacklist), Gunicorn 27, WhiteNoise, openpyxl |
| Database | PostgreSQL 16 |
| Packaging | Dockerfile per layer, `docker-compose.yml`, `render.yaml` blueprint |

## What's new in v6.25.1
- **Lighter, sharper journey videos:** recorded again from a lossless screen capture and stored as AV1 with its screen-content tools — **4.1 MB for the three videos instead of 10.3 MB**, same 1440 × 900, sharper text, one key frame per chapter so chapter jumps are immediate. Needs a current Edge, Chrome or Firefox (Safari on devices with an AV1 decoder); another browser gets a clear message and the steps below the player.
- **Fixed:** the *Project memberships* section of the user form ran out of the form; a first sign-in showed a needless “Could not load this information” notice.

## What's new in v6.25.0
- **Journey videos play inside the application:** on *Help → Guided journeys* the chosen journey's video plays in the page, above its steps, with IPCM's own controls — play / pause, speed **0.75× · 1× · 1.5× · 2×** (remembered), seek bar with chapter marks, 10 s back / forward, previous / next chapter, chapter list, captions and full screen; keys Space/K, ← →, P/N, C, F. The step shown in the video is highlighted (*▶ Playing in the video*), and *Play from here* plays from that step's chapter. Still light: nothing but the poster loads until Play.

## What's new in v6.24.1
- **Lighter journey videos:** 10.3 MB instead of 12.9 MB for the three (project team 2.6 MB, constraint clearance 5.4 MB, No Issue 2.3 MB) — same 1440 × 900 resolution, 24 fps, length, chapters and captions, and the same or better picture quality (measured with SSIM against the original screen recordings). Still H.264, so they play in every browser. The recorder encodes new recordings the same way.

## What's new in v6.24.0
- **Video 0 — Project team: users and roles** (*Help → Guided journeys*): the system administrator creates the people of the two cycles on the real screens — Adam Reed (Project Director), Lena Park (Project Controls Manager), Marco Silva (Project Manager), Nora Fischer and Sam Patel (Site Department · Procurement) — with their project roles and department, shows the team and the roles' permissions, and Adam Reed's first sign-in password change. Videos 1 and 2 are re-recorded on the 6.23 look and done by these same people, so the three videos are one story.
- **Journey 0** on the Guided journeys page: the project's live team per role and department (missing PD / PCM or departments without members are flagged), the first-sign-in rule, and who does what in journeys 1 and 2.
- **Fix:** between midnight and 03:00 (Riyadh) the forms proposed yesterday's date — for example as a subtask's completion date — and the save was refused; "today" now follows IPCM's time zone on every device.
- Recorder: `--only people`, the new people (neutral names) and passwords (`ADMIN_PASSWORD`, `JOURNEY_FIRST_PASSWORD`, `JOURNEY_PASSWORD`); `setup_db.py` clears the IMR team for video 0.

## What's new in v6.23.0
- **Sorting in every list table:** click a column heading — ▲ ascending, ▼ descending, then the list's own order (`tableSort.js`, like the column resizing it works on every table; amounts, numbers, percentages and dates by value; expandable rows keep their detail rows; remembered per page for the browser tab). Lists sorted by the server keep their ▲ buttons for those columns.
- **Column widths:** the column dividers are now visible in every table header (drag to resize, double-click to reset).
- **Sidebar:** compact header — Al-Ayuni badge, IPCM and the collapse button in one row — and a tighter project scope box; **menu sections fold and unfold** with a click on their heading (remembered; a dot marks a folded section holding the open page).
- **Clear view choice:** *Constraint → Activities* / *By responsible department* (and the two journeys in Guided journeys) are shown as a **View** switch of option cards with a description and a selected mark; selected page tabs stand out more.

## What's new in v6.22.0
- **Journey videos recorded on the real IPCM screens** (*Help → Guided journeys*): signed in as each role, the video shows the 4-month look-ahead import, the PCM's action date, the Procurement task and subtasks, progress to 100 %, the closure request, the PCM's confirmation and the amount released — and the No Issue confirmation cycle (PCM request, PD confirmation, PM classification, PCM classifying it as a constraint). Played in the browser's own video player with a chapter list, captions, speed (1–2×), previous / next chapter and Exit back to the matching step.
- Light: MP4 files in `frontend/public/journeys/` (≈ 10 MB for the three), streamed by nginx only when played (`/journeys/` location, byte ranges, one-day cache); the player is a 2.4 KB chunk.
- `tools/journey-videos/` — the Playwright recorder, its database setup and README, to record the videos again after the screens change.

## What's new in v6.21.1
- **Fix for new installations:** the backend container no longer stops at start-up with `value too long for type character varying(300)` (a built-in role description was over its column length). Existing databases are not affected.

## What's new in v6.21.0
- **Journey videos:** the two Guided journeys play like videos on the live data — poster with a play button, play / pause, a seek bar with chapter marks, previous / next chapter, chapter list and menu, captions, full screen, end screen (*Replay* · *Play the other journey* · *Exit*) and exit back to the page at the chapter reached. Keys: Space/K, ← →, P/N, 1–9, C, F, Esc.
- **Light:** the player (≈ 9 KB JS + 4 KB CSS gzipped) is a separate chunk loaded only when a video is played; motion is CSS only (transform / opacity, once per chapter, no blur or endless effects); one 250 ms clock runs only while playing and stops when the tab is hidden; chapter scenes are memoised. Measured ≈ 59 fps and no long tasks while playing.

## What's new in v6.20.0
- **Animated journeys:** *Help → Guided journeys → Play animated journey* (or *Play from here* on a step) plays each journey as a full-screen animated walkthrough on the project's live data — people, hand-overs and figures animate scene by scene. **Next / Previous**, a **step track** to go to any step, **Play / Pause** (about 7 s a step), keyboard (← → 1–9 Home End Space Esc) and **Exit**, which returns to the journey page at the step reached. Honours *reduce motion*.

## What's new in v6.19.0
- **Guided journeys** (*Help → Guided journeys*, `/p/<project>/journeys`): two end-to-end cycles step by step on the project's live data, each step with who acts, where, what happens and what the project shows now — (1) 4-month look-ahead import → constraints updated → the responsible department's constraint → task → subtasks and progress → 100 % → closure request → PCM confirmation → amount released and reflected in the dashboards, statistics and reports; (2) the No Issue activities confirmation cycle, with one example per outcome and its trail.
- **Constraints Management — Action date: This month / This quarter** (calendar month and quarter), with counts on the buttons and a summary banner; works with the Excel download.
- **Clearance performance — Quarterly** periods (Q1–Q4) besides weekly and monthly.
- Each look-ahead import records what it changed in the constraints.
- `python manage.py demo_journeys --project IMR` — **training / demonstration environments only**: runs both cycles once through the normal rules.

## What's new in v6.18.0
- **No direct closure of constraints:** the *Close constraint* buttons are removed from the constraint panel and the Constraints Management list, and the server refuses a direct closure. A constraint closes when the PCM confirms the closure request sent by its completed tasks (Clearance Task Register) — or decides a department's closure request *No Issue* — or when the look-ahead clears its activities. Single activities can still be released by the PCM, but not the last open ones: they are released with the closure.
- **User guide** brought up to date: how a constraint closes, roles and permissions, and a new *Release history — work done* section (6.14 → 6.18).

## What's new in v6.17.4
- **Every responsible party can run the cycle:** a Site Department account per department on each project (Interface, Project Management, HSE, Quality, Commercial, Finance, Logistics added to Technical, Procurement and Construction Management), so the department of any constraint creates its task, works on it, completes it and sends the closure request. `seed_demo --department-accounts` adds them to an existing installation.
- **Staffing checks:** the constraint panel says when nobody of the responsible department is on the project, and Reference data → Departments lists the projects where a department with open constraints has nobody.
- **PCM decision shows what is released:** confirming a task closure states the open activities and the 4W / 4M amount that will be released.

## What's new in v6.17.3
- **Clearance Task Register:** the task module is now called *Clearance Task Register* (Constraint management → Clearance Task Register, address `/p/<project>/task-register`; older `/action-plan` and `/tasks` links still open it).

## What's new in v6.17.2
- **Clearance Action Plan:** the Task register is renamed *Clearance Action Plan* (Constraint management → Clearance action plan, address `/p/<project>/action-plan`; old `/tasks` links open it).

## What's new in v6.17.1
- **Constraint details where the work is planned:** the New task form and the task panel show the constraint's action date and days left, open / total activities, critical activities, amount held and released (4W / 4M), work needed from, category, control and priority; the register shows the action date and amount held per task.

## What's new in v6.17.0
- **Task register — department ownership:** tasks are created only by the constraint's responsible department, assigned to one of its people, with an end date on or before the constraint's action date.
- **Subtasks:** a task can be divided among people (department first, then the project team) with their own dates and weights; the task's progress is their weighted average and the task is completed once every subtask is.
- **PCM confirmation:** completing the constraint's last task sends a closure request; the PCM confirms it (closed on the completion date, work released) or returns it to the department. The constraint is no longer closed directly by the task.

## What's new in v6.16.0
- **Task register** (Constraint management → Task register) — open constraints become tasks with a responsible department, an assignee, start and due dates, priority and progress 0–100 %. Created by the PCM from the constraint panel, the register, or in bulk for all open constraints; updated by the assignee from **My tasks**. When the last open task of a constraint is completed (100 %), the constraint closes automatically on the task's completion date, with the task notes as evidence, and its work is released. In-app notifications for assignment, due-date reminders, overdue tasks and completion.

## What's new in v6.15.1
- **Reference data** — one centralised page (Administration → Reference data) for every lookup and configurable reference value, in four tabs: **Lookup lists** · **Departments** · **Constraint departments** · **Workflow & reminders**. The separate Departments page is gone and the workflow deadlines moved out of System settings; old links open the right tab.

## What's new in v6.15.0
- **Departments** (now Reference data → Departments): add, rename everywhere (constraints, activities, people, requests, constraint columns — the former name stays as an alias), merge, other names, switch off, order, delete when unused; people per department with **Add person** (Head Office or project member); the constraint-column mapping on the same page.
- **Roles tied to departments are configurable:** each role says whether it works for one department per project, follows one department across projects, or neither — routing of department notifications, reminders, requests and the department-only view follow it, so custom roles can work for departments too.
- **Built-in roles editable** with **Restore defaults**; a warning lists permissions no active role holds; the System administrator always keeps *Administer IPCM*.
- **Workflow & reminders** in System settings: PM classification hours, automatic confirmation on/off, PD confirmation hours, Not Our Responsibility days, reminder days (e.g. 7, 1), overdue escalation days.

## What's new in v6.14.1
- **Constraint departments:** System settings → *Constraint departments* maps each look-ahead constraint column to a responsible department (default: the department its header names); changing it can move the open constraints still with the former department, notifying the new one. Department names are checked against the Responsible department list everywhere (forms, readiness, constraints); earlier names (Engineering, PM, Contractual & Commercial) are mapped automatically. Only administrators add departments.
- **Permissions fine-tuned:** a Site Department member changes and links only its own department's constraints (comments on any); the Planner is fully read-only (no comments); Focal Points and Heads of Department comment on their department's constraints; a department can withdraw its pending request; requests reach the Super Admin when a project has no PCM.
- **Notifications that simulate e-mail:** every in-app notification records the e-mail it stands for (To / CC, address) — *simulated* while e-mail is off, *sent* / *failed* once it is on; CC e-mails read “For information”. *System settings → Notification e-mails* lists them; the Notifications page shows each one and filters To / CC. The person who acts is not notified of their own action. Revenue release is also notified when the look-ahead clears work. E-mail switches follow the matrix (Planner off).
- **Inbox:** the department's open, overdue and due-in-7-days constraints for Site Departments, Focal Points and Heads of Department; constraints without a department for the PCM. Roles & permissions shows each role's notifications.
- Python 3.15.3 · Django 6.1.4 (latest stable); @tanstack/react-query 5.109.0.

## What's new in v6.14.0
- **Roles & Responsibilities matrix:** Super Admin (Head Office Management), PCM — Project Admin, Project Director, Project Manager (new), Site Department (with its department), Head Office Focal Point and Head of Department (assigned department), Planner (read-only); VP, CEO — Infrastructure BU, Board and System administrator unchanged. Former roles are migrated (Engineering coordinator → Site Department · Technical, Procurement officer → Site Department · Procurement, viewers / HQ / auditor → Planner). Departments renamed: Engineering → Technical, PM → Project Management, Contractual & Commercial → Commercial.
- **No Issue workflow:** the PCM sends the look-ahead for confirmation; the PD confirms it within one day; the PM classifies each No Issue activity as Confirmed or Not Confirmed (with notes) within 24 hours — then it is Confirmed automatically; the PCM / PD return a Not Confirmed activity for confirmation or classify it as a Controllable / Uncontrollable constraint with its action date and details.
- **Constraint requests:** the department submits a closure request or Not Our Responsibility (within three days, with a justification); the PCM decides — No Issue (closed, work released), Uncontrollable, Controllable and transferred to another department, reassign or reject. The PCM has the exclusive authority over constraints.
- **Reminders & escalations:** 7-day and 1-day reminders, one-day-overdue escalation to the Head of Department, manual escalation by the Head of Department, revenue release notifications — all **in the app** (header bell, To / CC); e-mail copies are not sent for them. A background sweep runs every 5 minutes (`IPCM_SWEEP_SECONDS`), or `python manage.py run_sweep`.

## What's new in v6.13.0

- **Role-based access control:** roles are sets of permissions (18 permissions in 5 groups) and every check uses the permission. 13 built-in roles with separation of duties — new **Planner / Scheduler**, **Site / Construction engineer** and **Auditor (read-only)** next to PD, PCM, Engineering, Procurement, Viewer, VP, CEO, Board, HQ and Administrator. **Add custom roles** (project or global) and give them exactly the permissions needed in *Users & access → Roles & permissions*; switch roles off or delete unused ones. Notifications go to whoever holds the duty (e.g. *approve readiness*). Audited and security-logged.
- **E-mail per role and per person:** the role switches now live on each role (also in *System settings → E-mail notifications*), and each person can be set to **Always**, **Never** or **Follow the role** from System settings.
- **500 people online at once:** Gunicorn gthread workers, a PostgreSQL connection pool, a revision-based read cache (never older than the last change), gzip, settings/roles caches and compact memory. Load test with 500 users: 134 requests/s, median 14 ms, 0 errors (docs/PERFORMANCE.md, with the Render sizing for 500 users).
- **Security & versions:** Python 3.15.3 and Django 6.1.4 confirmed as the latest stable releases; Bandit static scan clean; `pip-audit` and `npm audit` report no known vulnerabilities; Vite 8.4.6.

## What's new in v6.12.0

- **E-mail notifications (System settings → E-mail notifications, administrators only):** SMTP server, port, security (STARTTLS / SSL/TLS / None), user name, password (stored encrypted, never returned), From / Reply-to, timeout, IPCM address for links, the roles that receive e-mails and which notifications (all / warnings and urgent / urgent). Microsoft 365 and Google Workspace presets. When switched on, every in-app notification to a person with a selected role is also e-mailed (text + HTML, with a link to the page), in the background after the commit; the last sending problem is shown in the settings.
- **Send test e-mail** checks the values on screen step by step — DNS, connect, EHLO, STARTTLS, sign-in, send — and shows the step that failed, the server's own reply (e.g. `535 5.7.139 Authentication unsuccessful`) and what to do. Settings changes and tests are audited.

## What's new in v6.11.1

- **No Issue confirmation moved into the Look-ahead page** as its own tab (4-week · 4-month · **No Issue confirmation** · Uncontrolled acceptance), with *confirmed / No Issue activities* on the tab. It leaves the menu; *My approvals*, the Overview and older `/no-issue` links open the tab.

## What's new in v6.11.0

- **Six planning pages merged into two, open to everyone again:** **Look-ahead** (tabs 4-week · 4-month · Uncontrolled acceptance) and **Master schedule** (tabs Master schedule · Critical path · Versions & comparison). Each tab shows its key figure (value, % uncontrolled, open cases, critical activities), so the site team sees the essentials and switches views in one tap; each page reopens on the last tab used, and on phones the tabs scroll sideways. A project now opens on the Look-ahead page.
- **Page access removed:** the System settings switches and the administrator-only gate (pages, API and Excel) are gone — the pages show for everyone by role again; *My approvals* lists readiness approvals and acceptance cases as before. Older addresses (`/summary/4w`, `/cpm`, `/register`, `/versions`, `/cases/…`) redirect to the new tabs, filters kept, so earlier notifications still open.

## What's new in v6.10.0

- **Confirmations and notifications for every action:** approve, return, submit, discard, confirm No Issue (one, selected or all), acceptance decisions, team removal and other changes ask first, in plain words, saying what will happen and who is notified. Every action then shows a titled notification — green (done, and who was notified), amber (done in part, with the reason) or red (not done, with the reason and what to do) — with a countdown bar.
- **Friendly error messages everywhere:** no more raw "Request failed with status code …": connection problems, expired sessions, missing permissions, deleted records, too many attempts, server errors and field validation each have a clear message. Failed page loads and Excel downloads now say so; successful downloads confirm the file name. *Return to PCM* without a reason shows an inline message instead of doing nothing. Signing out confirms *You have signed out securely*.

## What's new in v6.9.1

- **Latest stable runtimes:** Python **3.15.3** (Render `PYTHON_VERSION`, API Docker image `python:3.15.3-slim`) and Django **6.1.4** — the December 2026 security release (two high, one moderate and four low severity fixes, including CVE-2026-132092, SQL injection in `range` / `in` lookups).
- **Dependencies updated:** django-filter 26.2, dj-database-url 3.2.0, psycopg 3.3.11, Gunicorn 27.0.1, PyJWT 2.15.1 pinned; frontend Vite 8.4.5 and @vitejs/plugin-react 6.4.0 (fixes the critical / moderate Vite and esbuild development-server advisories), axios 1.23, React Router 7.18.8, TanStack Query 5.108.9; Node 24 LTS for the build.
- **Audit:** `pip-audit` and `npm audit` (including development packages) report **0 known vulnerabilities**; `manage.py check` clean; all 66 backend tests pass on Python 3.15.3 / Django 6.1.4 with no deprecation warnings.

## What's new in v6.9.0

- **No Issue confirmation:** every activity with readiness **No Issue** is **Not Confirmed** by default; the Project Director or PCM confirms it — one activity (activity form), several (row selection) or every Not Confirmed activity matching the filters at once. New page *Planning → No Issue confirmation* (open to the project team, not affected by Page access), *My approvals* card for the PD / PCM, look-ahead tile, column and filter, Overview tile and per-project column. The confirmation is cleared when the readiness changes. Audit entry *No Issue confirmed*.

## What's new in v6.8.0

- **Page access (System settings):** Master schedule, Critical path, 4-month look-ahead, 4-week look-ahead, Versions & comparison and Uncontrolled acceptance can each be kept to **administrators only** — all six are on by default. For others the page is hidden from the menu, its address shows a notice, and the API refuses its data and Excel (403). Projects open on the first look-ahead page the person can see, otherwise Constraints Management; *My approvals* leaves out approvals of pages the person cannot open.
- **Resizable columns in every table:** drag the right edge of a column header to widen or narrow it (keyboard: ← / →; double-click to reset). The table scrolls sideways when wider than the page; widths are remembered per page and table in the browser.

## What's new in v6.7.6

- `render.yaml`: `ayn-ipcm-api` runs on Render's **Python** runtime (Python 3.15.3) instead of Docker — build: `pip install` + `collectstatic`; pre-deploy (once per deploy): migrations, first-time data load, constraint upgrade; start: Gunicorn. The Dockerfile is still used by docker-compose.

## What's new in v6.7.5

- `render.yaml`: the test environment uses the smallest **paid** plans — `ayn-ipcm-api` on `0.5c-512mb` (always on) and `ayn-ipcm-db` on `0.1c-256mb` (no expiry).

## What's new in v6.7.4

- **render.yaml fixed for Render:** the web app now gets the API address directly (`VITE_API_URL: https://ayn-ipcm-api.onrender.com`) instead of reading another service's built-in variable, which Render's Blueprint does not document. Notes on the one-free-database limit.
- **First start fits the free 512 MB instance:** loading the look-ahead files peaked at ~650 MB (the API would be stopped for running out of memory); it now peaks at ~175 MB and takes half the time. The same fix makes large look-ahead imports lighter.

## What's new in v6.7.3

- **Render test environment `ayn-ipcm`:** `render.yaml` now creates the Render project *ayn-ipcm* (environment *test*) with `ayn-ipcm-db`, `ayn-ipcm-api` and the web app `ayn-ipcm` — see *Deploy on Render*.
- Optional environment label (`VITE_ENV_LABEL`) shown next to the title, on the sign-in page and in the browser tab.
- Sign-in page text updated (no engineering / procurement modules).

## What's new in v6.7.2

- Constraints Management: the activity columns under a constraint are headed simply **Remarks** and **Action Date** (the constraint is named in the row above; hovering the header shows the look-ahead column it reads, e.g. *Remarks for Subcontractor (Procurement)*).

## What's new in v6.7.1

- Constraints Management: under each constraint the remarks column is now headed **Remarks for <constraint>** (e.g. *Remarks for Subcontractor (Procurement)*) and the date column **Action date for <constraint>** — they read only that constraint's own column of the look-ahead, never the general *Remarks* at the end of the sheet. The column is not shown for *No constraint selected* and constraints raised by hand.
- Removed the *activities without remarks* tile, filter and counts (screen and Excel). The Excel *Activities* sheet heads the columns *Remarks for the constraint* / *Action date for the constraint*.

## What's new in v6.7.0

- **Constraints Management has two levels: Constraint → Activities.** The remarks level is removed everywhere: there is one constraint per look-ahead constraint (and schedule) — e.g. *Subcontractor (Procurement)* — holding every activity that has it ticked. Each activity shows that constraint's own **remarks** (*Remarks for …*) and **action date** (*Action date for …*) on its own row. **Expand all / Collapse all** open or close every constraint (also in *By responsible party*). Search also finds an activity by its remarks. Excel: *Constraints*, *By responsible party*, *Activities* (with the remarks of each).
- **Upgrade:** at start-up the look-ahead constraints are rebuilt one per constraint. Activities closed by a person keep their closure; the new constraint keeps the C-number of the earliest former one, and the party, owner, priority, escalation and notes where the former constraints agreed.
- **New project:** the Project Director and the PCM are **optional** — assign them later from the team panel (the project card shows *not assigned yet* with **Assign**).

## What's new in v6.6.0

- **Constraints are read directly from each constraint's own columns.** The general *Remarks* and *Action Date* columns at the end of the look-ahead are no longer used anywhere (grouping, checks, forms, lists, Excel, comparison). The *Action* level is removed from the whole application.
- **Constraints Management is a tree: Constraint → its remarks → activities.** Level 1 is the look-ahead constraint (Subcontractor (Procurement), Site, Space & Access (PM) …, *No constraint selected*, *Raised by the team*); level 2 each remark of that constraint (*Remarks for …*), one closable constraint with its C-number and action dates; level 3 its activities with the constraint's own action date (*Action date for …*). A constraint ticked without remarks shows *No remarks given in the look-ahead*; a missing action date shows *none in the file* — no date is assumed.
- **Expand all · Remarks only · Collapse all** for the whole tree (also in the *By responsible party* tab).
- New tile and filter *without remarks of their own*; address `/p/<code>/constraints-management` (old links still work); Excel sheets *By constraint*, *Remarks*, *By responsible party*, *Activities*.
- **Checks:** *Remarks and action date* now applies to each constraint ticked on a Controlled / Uncontrolled activity (stops the import when switched on — **off after the upgrade**, since the shipped files have gaps: DGI 156 constraint lines without an action date, GTE 2,330 without remarks; they are listed as warnings). The 4-month data-date check reads each *Action date for …*.
- **Upgrade:** the look-ahead constraints are rebuilt per constraint and remark at start-up; activities closed by a person keep their closure, and when one former constraint maps to one new one, its C-number, responsible party, owner, priority, escalation and notes are kept. The general Remarks / Action Date copied onto the activities are cleared (the imported versions are unchanged).
- *Action / conclusion* field renamed *Conclusion*.

## What's new in v6.5.0

- **Actual vs planned**, from the look-ahead files only: what the earlier 4-week / 4-month file planned to start and finish up to the next file's data date, against what the next file reports (In Progress / Completed or an actual “A” date). Planned starts and finishes achieved (count and value), started ahead of plan, planned starts by readiness at planning, and each planned start / finish not achieved with its slip. Shown on the 4-week and 4-month look-ahead pages (the two latest files) and on every version comparison; the comparison Excel adds *Actual vs planned* and *Not achieved* sheets. It needs two files of the same kind — with one file per project it is not shown.
- **Constraints:** each closed activity shows its closing date against its action date (days before / after).

## What's new in v6.4.0

- **Each data check has its own on/off switch** (*Administration → Import & data rules → Checks*). Checks are grouped by effect — *Stops the import*, *Error*, *Warning* — and each shows where it applies (import, forms or both). **All on** and **Recommended** reset the switches. The four look-ahead checks that used to sit in System settings (Remarks and Action Date, 4-month data date, No Issue with constraints, action date per constraint) are now switched here; System settings links to them. The file check shows how many checks are on.
- **New optional check:** *Action Date not after the activity Start* (warning, off by default) — for activities not started, a constraint should be cleared before the work starts.
- **Projects page:** a minimal, colour-coded card per project — code badge and accent in the project's own colour (the same colour as the scope banner and sidebar), name, latest look-ahead date, a readiness bar of the 4-month value (No Issue · Controlled · Uncontrolled), and three figures: open constraints, overdue, 4-month value. Click a card to open its Constraints Management; hover for quick actions (4-month look-ahead, Import, Constraints); ⓘ turns the card over for the details (business unit, ERP, client, location, PD, PCM, team, schedules, activities).
- **Fix:** with several look-ahead sheets and no activity of the project in any of them, the sheet with the best-matching headers is kept (it was the first sheet).
- *Rows with errors* option labels: **Import & flag** · **Stop the import** · **Skip those rows**.

## What's new in v6.3.0

- **A constraint belongs to one action.** Action → Constraint → Activities: a constraint is one look-ahead constraint with its own remark *within one action* (6.1–6.2 let one constraint span several actions, so a party could show more actions than constraints). Every action has at least one constraint and every party at least as many constraints as actions; *Close constraint* closes only the activities listed under it. The upgrade rebuilds the look-ahead constraints and carries over every activity closed by a person or with its constraint.
- **“Constraint”, not “constraint column”** everywhere — pages, Help, Excel exports and the guide.
- **Clearance performance, to the point:** a one-line headline, five key figures with their change (CRR, constraints closed, overdue at the end, released amount, average days to close), two charts (CRR against the target, open / overdue backlog) and one ranking table. The detailed period table, heat map and movement lists are removed (all measures stay in the Excel export).
- **Two more projects: SSRR and GTE**, loaded from their 4-month look-aheads in `backend/initial_data/` — on a new installation and, on an existing one, at the next start (`seed_demo --if-empty --add-missing`; a project an administrator deleted is not added again).
- **Choosing the sheet to import:** when a file has several look-ahead sheets the file check lists them and you pick one (the GTE file has two: *4 Months Look Ahead - GTE* is the project's; *4 Months Look Ahead* holds another project's activities).

## What's new in v6.2.1

- **Constraints Management** shows, on every action and every constraint, how many of its activities are **Controlled**, **Uncontrolled** and **critical**; two new tiles (critical activities — total and still held; Controlled · Uncontrolled) filter the page when clicked; the *By constraint* table and the Excel export carry the same counts; new filter *Critical activities only*.
- **Fix — critical activities from the look-ahead:** an activity that no master schedule lists is now critical when the look-ahead's own *Critical* (total float) is at or below the critical limit (System settings, 2 days by default). Before, such activities were never critical; on DGI 3,029 of the 3,381 Controlled / Uncontrolled activities are now critical.

## What's new in v6.2.0

- **Constraints Management** replaces the *Actions report* name and the *Constraints dashboard* page (removed; old links open Constraints Management). Its levels are named **Action** (the look-ahead Remarks and Action Date) → **Constraint** (each constraint with its own remarks) → **Activities**.
- **Close constraint** in front of each constraint closes it and all its activities together; **Close** in front of each activity closes that activity only — the constraint closes by itself when its last activity is closed. Closed activities stay listed under open constraints; the status switch now chooses open / closed **constraints**.
- **Revenue amount** (budgeted total cost of the activities) and **Released amount** (of the closed ones) on every action, constraint and activity, in the tiles, in the new *By constraint* table (which replaces the dashboard) and in the Excel export.
- **Clearance performance:** all-time constraints and activities closed, revenue and released amounts, released in the selected period, and revenue / released per responsible party and constraint.
- **Data:** only the original DG Infra 4-month look-ahead; the simulated test sheet of 6.1 is removed.

## What's new in v6.1.0

- **A constraint is one constraint with one remark**, holding every activity that has that column ticked with that remark — one **line** per activity (not one constraint per activity any more). An activity with several columns ticked is held by several constraints.
- **Close at once or activity by activity.** The PD or PCM closes a constraint (all its activities are released with their amount) or releases selected activities; the constraint stays open until its last activity is released, then closes by itself. Activities cleared in the look-ahead are released by themselves. Every close and release shows at once on the **Constraints dashboard** and in **Clearance performance** (new measures: activities released and held, amounts released).
- **Actions report in three levels:** action (Remarks + Action Date) → constraints under it (column + its own remarks) → activities, with search (remarks, C-number, activity), column and overdue filters, **Close** / **Release**, **Raise constraint** and **Synchronise**. The separate *Constraint register* page is removed; old links open the Actions report.
- **Dashboard:** activities held / released, amounts released, and a *By constraint* table. Excel exports follow the three levels.
- **Upgrade:** migration `controls.0010` and `manage.py sync_constraints` (run at start-up) rebuild the look-ahead constraints from the current look-ahead; constraints raised by hand keep their history.

## What's new in v6.0.0 (major version)

- **New look-ahead file format.** The 4-week and 4-month look-ahead sheets now carry, for each of the eleven constraints, its own **“Remarks for …”** and **“Action date for …”** column, followed by the overall **Remarks** and **Action Date** (header on row 2, starting in column A). Both are stored per activity and per version, shown and edited in the activity form (*Constraints, remarks and action dates*), shown in the constraint details and the Actions report, and exported in the look-ahead Excel next to each constraint. A ticked constraint without its own remarks or action date is a **warning** in the file check (it does not stop the import). The import templates follow the new layout; files in the previous layout still import.
- **First project: Diriyah Gate Phase II Infrastructure Package 1 (DGI).** Its 4-month look-ahead (P6 update of 3 Dec 2026, 5,163 activities, 3,381 Controlled / Uncontrolled) ships in `backend/initial_data/` and is loaded through the normal importer on first start (`SEED_DEMO=1`), with the data date read from the file. The empty Imam Muslim Road project is no longer created.
- **Engineering and procurement modules removed** — the engineering and procurement dashboards and logs, their imports, templates, versions and comparisons, their Excel exports, their lookup lists and import rules, the *Logs feed the constraint register* setting, and the log figures on the overview, projects and constraint pages. An upgrade migration deletes their data and tables and the constraints that came from them; the audit trail keeps its entries. The **Engineering coordinator** and **Procurement officer** project roles remain: they raise, link and follow constraints.

## What's new in v5.9.0

- **Constraint Clearance Performance** (new name; Constraint management → Clearance performance) — reworked for following up and comparing periods: **weekly or monthly**, **any period compared with any other** (with swap), an *At a glance* summary with a CRR gauge against the target, a **period comparison** table of every measure with change and trend, the selected and compared periods marked on the charts, **Improved most / Needs attention** responsible parties, a **CRR heat map** (party × period, click to review a period), and a ranking by party or action with both periods side by side. Excel: *Summary*, *By week / month*, *By responsible party*, *By action*.

## What's new in v5.8.0

- **Versions & comparison** (Planning): a **Compare** button on every version (previous version proposed) and a detailed comparison page — key numbers side by side with the difference and %, movements, and every change field by field; switch or swap the two versions; Excel export. **Engineering and procurement logs now keep versions** (at every import, or on request by the PD / PCM) and compare the same way.
- **Constraint removal performance** (renamed *Constraint Clearance Performance* in 5.9): weekly Last Planner®-style KPIs for the Actions report constraints — constraint removal rate (CRR) against a target, closed / late, new, net, open and overdue at week end, average age, days to close, amount held and released — each against the week before; trends, ranking per responsible party and per action, drill-down, Excel. Target in System settings (80% default).
- **Actions report:** clicking an activity opens its constraint details on the same page.
- **Menu keeps its scroll position** when you open a page (pages now load inside the shell; the position also survives a reload).

## What's new in v5.7.0

- **Actions report → tab “Actions by responsible party”:** each responsible party with the actions (and activities) it has to act on — actions, Controlled / Uncontrolled activities, overdue, first action date and amount; open a party to see its actions and drill down to the activities. *Not assigned* is listed last. The first sorting for e-mail notifications once parties are mapped to users. The Excel export gains a *By responsible party* sheet.
- **Fixed:** the *Not assigned* responsible-party filter of the Actions report now returns the activities without a party.

## What's new in v5.6.0

- **Actions report** (Constraint management → Actions report): the Controlled and Uncontrolled activities of the constraint register grouped by their **Remarks** — one record per action with its activities, responsible parties, constraint categories, action dates and amount (4-month or 4-week). Drill down by row or open the details; activities without remarks form a separate group. Charts, filters, search, sorting and an Excel export with an *Actions* and an *Activities* sheet.

## What's new in v5.5.0

- **Engineering and procurement logs no longer feed the constraint register** by default. New setting *System settings → Planning & look-ahead → Logs feed the constraint register* (off): on adds every delayed drawing and item at once; off hides them again (nothing deleted).
- **Two constraint statuses: Open (default) and Closed.** No cancelling; the PD or PCM closes with evidence and can reopen with a reason. *In progress* constraints become Open; *Resolved* and *Cancelled* ones become Closed (noted in each history).
- **A constraint raised by hand is linked to at least one activity** (several allowed; the last one cannot be unlinked).
- **Mandatory look-ahead import checks** (*System settings → Look-ahead import checks*, both on by default): every Controlled and Uncontrolled activity needs **Remarks** and an **Action Date** (4-week and 4-month); the **4-month import asks for the data date** and every Action Date must be on or after it. Otherwise nothing is imported and the file check lists each row.

## What's new in v5.4.0

- **Every riyal visible:** amounts under one million are no longer rounded to “0.00 M”. By default they show in **M** from one million, **K** from one thousand, and as the amount itself below that (19.94 M SAR · 850.51 K SAR · 820 SAR) — on every page, chart, notification and alert, including *Uncontrolled works acceptance*.
- **New setting — System settings → Currency → Amounts shown as:** Automatic, Thousands (K) only, Millions (M) only, or Full amount to the riyal. Excel downloads always carry the full amount.

## What's new in v5.3.0

- **One loading style everywhere:** a thin progress line under the project banner for any server activity; animated schedule-bar loader for pages, lists and Gantt charts (with row count and percentage for large Gantt charts); lists and Gantt charts fade with an *Updating…* chip while filters, paging or List ↔ Gantt load; spinners in busy buttons; a *Preparing your Excel file…* card for downloads.
- **Check file and Import:** a progress window with the real upload percentage, the steps being carried out, elapsed time and a reminder to keep the page open.

## What's new in v5.2.0

- **Brand order:** the Al-Ayuni logo comes first — on a white card at the top of the menu and of the sign-in page — with IPCM under it.
- **Animation that says “in control”:** the IPCM mark settles with a firm press, a control frame is traced around it, the schedule bars slide in and lock into place and the check is stamped; a monitoring scan then passes over the plan every few seconds. The Al-Ayuni card rises in with a soft light passing over it. All motion stops when the device asks for reduced motion.

## What's new in v5.1.0

- **IPCM everywhere:** the remaining “ufuq” names are renamed to **ipcm** — Docker Compose project and database volume, default database name / user, container user, Render services, nginx variables, frontend package, browser storage keys and `IPCM_INITIAL_DATA`. Existing installations keep their data and sessions — see *Upgrading from Ufuq*.

## What's new in v5.0.1

- **Selected project always visible:** a banner under the top bar on every page shows the selected project — coloured code badge, full name, business unit, client, your role — or *All projects (N)* with every project code; a **Change** list switches project from any page. Each project has a fixed colour (also on the menu's project box), and the browser tab title starts with the project code.

## What's new in v5.0.0

- **New name and logo — IPCM, Integrated Project Controls & Constraint Management** (previously «IPCM»), with an animated product mark (schedule bars, today line and a cleared-constraint check) in the menu, sign-in page, user guide and browser tab; the Al-Ayuni logo stays under it.
- **Project scope applies everywhere:** the project chosen in the menu now also filters the overview, projects, my approvals, notifications, the bells, the portfolio Excel, the audit trail and the filter choices (work categories, log values). *All projects* shows everything you can see.
- **Audit trail** (Administration → Audit trail; PDs and PCMs for their projects): every change, approval, decision, import, setting, user / team change, project deletion and sign-in with user, role, time, IP address and old → new values. Append-only, sealed with a SHA-256 hash chain, **Verify integrity**, filters and Excel export.
- **Data quality:** a 0–100 quality score per file and per data check (kept in the import history), column completeness, values not in the agreed lists, the same value spelt differently, and headers IPCM does not use with *did you mean…?* suggestions.
- **Security (OWASP Top 10):** passwords set by an administrator must be changed at first sign-in; no built-in demo password (set `DEMO_PASSWORD`, or a random one is printed once); no account hints on the sign-in page; workbook XML parsed with `defusedxml`; audit entries outlive deleted projects. 11 new security / governance tests; `pip-audit` and `npm audit`: 0 known vulnerabilities.
- **Consistent styling:** every font size uses the type scale; new IPCM and Al-Ayuni brand assets in `frontend/public/brand/`.

## What's new in v4.13.0

- **Hidden sheets and hidden columns are ignored on import** — only what is visible in Excel is read, for every file type (master schedule, look-aheads, engineering and procurement logs, and any later import). Controlled by two new options in *System settings → Excel imports* (both on by default). The file check lists what was ignored; a needed column that is hidden is reported as not found.

## What's new in v4.12.0

- **Import fix — workbooks with several sheets:** a look-ahead file whose first sheet is a raw P6 export (e.g. the DG-Infra 4-month look-ahead) was read from the wrong sheet and rejected with "no Readiness Status column". IPCM now reads the sheet whose header row matches the most expected columns, in every import (master schedule, look-aheads, engineering and procurement logs).
- **Columns matched by name in any order:** order, position, capitals, extra spaces, line breaks and punctuation in headers no longer matter; the header row can be anywhere in the first 30 rows. The file check names the sheet used and says "All N columns found" or lists each missing column by its exact name.
- **Critical (total float) may be negative:** negative float is no longer reported as an error.
- **P6 dates marked with “*”** (e.g. “08-Dec-26*”) are now read as dates.

## What's new in v4.11.0

- **Engineering dashboard — planned to date vs achieved:** headline figures for submissions and approvals against plan, on-time submission %, approval rate and average client-review wait; a milestone table (planned, planned to date, achieved, variance, achieved %, overdue, on time %, average slip, planned in the next days); a client-review card (planned vs actual review time, drawings waiting and for how long, reply codes); a by-group table for system / design stage / discipline. Same figures in the engineering Excel.
- **Left menu:** the ERP number under the project selector is removed (it stays in Projects → Edit).

## What's new in v4.10.0

- **Procurement dashboard — planned to date vs achieved in full:** headline figures for purchase orders and deliveries against plan, on-time PO placement and overdue items; a milestone table (planned, planned to date, achieved, variance, achieved %, overdue, on time %, average slip, planned in the next days); cumulative planned-vs-actual curves for purchase orders and delivery to site; planned-vs-actual cycle times; long-lead vs bulk comparison. Same figures in the procurement Excel.

## What's new in v4.9.0

- **Clean start — no Excel data in the repository.** The five IMR files (master schedule, 4-month and 4-week look-ahead, engineering and procurement logs) are removed. A new installation has the lookups, settings, role accounts and an empty Imam Muslim Road project; import the files from the beginning in *Data import*.
- `seed_demo --data PATH` (or `IPCM_INITIAL_DATA`) can still load a folder of the five files in one go; the end-to-end tests use it and are skipped without it.

## What's new in v4.8.1

- **Sidebar logo:** the full Al-Ayuni logo (mountain, Arabic and English names) in high resolution on a white tile beside *IPCM*, also when the menu is collapsed and on phones.

## What's new in v4.8.0

- **Logo as supplied:** the original Al-Ayuni logo, upscaled about 15× (AI super-resolution, edges sharpened, background made transparent, colours kept) replaces the redrawn version. Files in `frontend/public/brand/` (PNG up to 2048 px, white-background JPG, mark, app icon).
- **Schedules shown in System settings:** a *Schedules shown — Internal / External* section lists every project with Internal and External · Internal only · External only, plus *Set every project to*. Saved with *Save settings*; still also in Projects → Edit.

## What's new in v4.7.0

- **Al-Ayuni logo** on the sign-in page, in the sidebar, on the Help page and as the browser icon, with an entrance animation and a soft light sweep (off when the device asks for reduced motion).
- **Fixed:** the Help page failed to open because of a missing icon import.

## What's new in v4.6.1

- **Schedule always visible:** header chip on every project page (*Internal (Al-Ayuni)*, *External (Client)*, *Internal + External*), INT / EXT tags on every activity, version, constraint (ANY for log / manual) and case — also in the Gantt views, form headers, import history, project cards, overview and a *Schedule* column in the Excel downloads — even when a project has only Internal data.

## What's new in v4.6.0

- **List / Gantt everywhere it fits:** critical path, 4-week and 4-month look-ahead activities, plan version lines, constraint register, engineering log and procurement log — same filters, grouped rows, zoom, today line, baseline where there is one, action-date / milestone / forecast markers, hover details and click-to-open. One shared component (`components/TimeChart.jsx`).

## What's new in v4.5.0

- **Master schedule — List or Gantt:** a switch next to the filters. The Gantt groups activities by work category → work package on a time scale (month / quarter / year), with summary bars, status and critical colours, milestones, a today line, optional baseline bars, hover details and click-to-open; packages load on demand. Same filters as the list.

## What's new in v4.4.0

- **Internal and External schedules** — import Al-Ayuni's (Internal) and the client's (External) master schedule, 4-week and 4-month look-ahead files for the same project, kept fully apart (activities, versions, baseline, readiness, constraints, acceptance cases).
- **Schedules shown** — a per-project administrator setting (System settings → *Schedules shown*, or Projects → Edit): Internal and External · Internal only · External only. Every page, chart, KPI, alert and Excel download follows it; the header shows it; rows carry INT / EXT tags and lists a Schedule filter when both are shown.

## What's new in v4.3.0

- **Updated Imam Muslim files loaded from scratch** — master schedule (9,589), 4-month (1,265) and 4-week (457) look-ahead.
- **Work Category and Work Package** — the files' *Major Wbs* and *Sub-Wbs* columns, on the master schedule (columns and filters), look-ahead lists, plan versions, Excel exports and templates.
- **Financial constraint** (party: Finance) — eleven constraints everywhere: forms, filters, register, summaries, reports, templates.
- **Critical path rebuilt:** a scope switch for the whole page — whole schedule (848 critical), current 4-month (98) or 4-week (4) look-ahead with each plan's own Critical values; work category cards, work package bars, readiness by start month and the list, all linked and filterable.
- **Work-type configuration removed** (Activity ID prefixes) — the WBS columns of the files replace it.

## What's new in v4.2.0

- **Critical path by work type** — Engineering, Procurement, Construction, Pre-construction, Testing & commissioning, Close-out and Milestones, from the Activity ID prefix (configurable in System settings). Imam Muslim: 814 of the 848 critical activities are construction; engineering and procurement have none.
- **Planning & controls page removed**; a project now opens on its 4-week look-ahead.
- **Plain product wording**: “Constraints” instead of “constraints”, no “as in the sheet / file” notes, no P6 jargon on screens.
- **Leaner pages** — only the key tiles and charts: overview (6 tiles), look-ahead pages (no file/lineage or explanation blocks), constraints dashboard (cut from 15 blocks to 5), engineering and procurement dashboards, plan versions, approvals, acceptance and logs.
- **More filters** toggle on the constraint register and look-ahead activity lists — main filters first, the rest one click away.

## What's new in v4.1.0

- **Updated Imam Muslim files loaded from scratch** — master schedule (9,589), 4-month (1,265) and 4-week (457) look-ahead.
- **Master schedule = reference only**: the seven columns of the master file (Activity ID, Activity Name, Budgeted Total Cost, Start, Finish, Critical, Activity Status).
- **One Material (Procurement) column** — the duplicate column is gone everywhere (ten constraints).
- **Look-ahead pages list their own activities** with the version selector and filters; the uncontrolled works action timeline is replaced by *Constraint actions by column* and *Critical activities not ready*.
- **Critical = total float ≤ 2 days**, configurable (System settings → Critical float limit) and applied everywhere.
- **Data validation**: readiness *No Issue* with ticked constraints is flagged (imports) and refused (forms).
- **New settings**: look-ahead week start day, same-date precedence, constraint register scope, action dates required, No Issue rule, master import lock.

## What's new in v4.0.0

- **New input files for Imam Muslim Road** — the master schedule, the 4-week look-ahead and the 4-month look-ahead replace the earlier single activity register (with its P6 weekly cost spread).
- **Master schedule import = baseline reference.** The first master schedule is the baseline; the PD can set another version as baseline. Baseline start, finish, budget and Critical are kept per activity, with the finish variance.
- **4-week look-ahead imported every week, 4-month every month** — each week / month is its own version (same period again = revision). The newest version updates readiness; earlier ones stay for reference. *Plan versions* lists them and compares any two.
- **Critical path from the master schedule's *Critical* column** (critical when ≤ the critical limit, default 0). The relationship-based CPM, its logic tab and relationships import are removed — the files carry no logic.
- **Constraints with action dates.** The eleven columns *Subcontractor (Procurement)* … *Contractual & Commercial* are stored per activity; ticking a column in the activity form opens its own action date field.
- Removed with the old file format: package, sub-package, road, location, zone, S/C / material / engineering / finance / interface text, constraint and conclusion fields, and the P6 weekly spread.

## What's new in v3.4.0

- **3-month look-ahead removed** everywhere: menu, page, register column and filter, overview and project tiles, planning level, acceptance horizon, settings (13-week horizon), import column, templates, reports and KPIs. Existing 3-month acceptance cases move to the 4-month horizon (migration). Look-ahead compliance now uses the 4-month window.
- **Constraint register holds every Controlled and Uncontrolled activity** — one constraint per activity, with its readiness items as written in the sheet (S/C, Material, Engineering, Finance, Interface) as categories and the sheet's action date as the required date (or start − buffer, marked *calculated*).
- **Delayed log lines are registered:** each delayed drawing (submission, approval or resubmission overdue) and each procurement item whose next milestone is late. Engineering links to activities only through *P6 Referance*; procurement has no activity column. Any constraint can be linked to activities by hand (*Linked work → Link activities*).
- **Constraints dashboard rebuilt:** register by type, Controlled vs Uncontrolled split by readiness area and item, days-overdue buckets, timeline by type, log delays, most overdue.
- **Standard reports menu and page removed**; Excel stays on each page (plus *Portfolio Excel* on the overview and *Excel* on the master schedule).

## What's new in v3.3.1

- **Docker build fix:** the backend image no longer runs `apt-get`. That step failed on networks that block the Debian mirrors (`ERROR [backend 3/7] RUN apt-get update && apt-get install … libpq5`). `psycopg[binary]` already ships libpq, and the database wait now uses Python instead of netcat.
- Optional `HTTP_PROXY` / `HTTPS_PROXY` / `NO_PROXY` in `.env`, passed to both image builds for corporate proxies.

## What's new in v3.3.0

- **Only your Excel data.** The seven empty sample projects, the invented accounts and the welcome notifications are removed.
  - The initial load imports the three IMR files through the normal importers, instead of a pre-converted copy.
  - The project carries only what the files state (*Imam Muslim Road*).
- **Import rules: new default “Import every row and flag the problems”.** The real files contain inconsistent rows: 4 drawings approved before submission, and 11 procurement items without an item type. These are now imported as they are and listed in the file report and in *Data quality*, instead of blocking the file. *Stop* and *Skip* remain available.
- **Uncontrolled works (4-week, 3-month and 4-month pages):**
  - **Full screen** button (Esc to leave).
  - **Hand cursor** with click-and-drag scrolling through the weeks.
  - The responsible-party column stays fixed while scrolling.

## What's new in v3.2.0

- **Hiding the side menu now widens the page.** The fixed 1560 px cap on the main area and the 1240 px cap on the user guide are removed, so the page always fills the space beside the menu.
- **Planning menu in hierarchy order:** Master schedule → Critical path (CPM) → 4-month → 3-month → 4-week look-ahead → Planning & controls (roll-up). Each look-ahead item has a matching calendar icon.

## What's new in v3.1.0

- **Value tiles fixed app-wide.** The number and unit (e.g. *21.68* *M SAR*) are separate, and the value wraps instead of running under the icon.
- **No currency icons on value tiles.** The 4-weeks, 3-months and 4-months values use calendar icons and summary totals use Σ.
- **Constraint sources made strict:**
  - Look-ahead readiness is registered automatically.
  - Engineering drawings are registered only when *P6 Referance* links them to look-ahead activities.
  - Procurement items are raised by hand from the item, with the activities they hold.
  - Earlier unlinked log constraints are retired by migration.
  - Engineering and procurement drawers show their constraints and a *Raise a constraint* action.

## What's new in v3.0.0

- **Critical Path Method (CPM).**
  - Logic-based scheduling from relationships (FS, SS, FF, SF with lag).
  - Relationships come from a *Predecessors* column or *Relationships* sheet in the activity register template, or are entered by hand on an activity.
  - Durations come from Start and Finish. P6 “A” actual dates are read from the file (221 actual starts in the IMR file).
  - Forward and backward pass, total and free float, critical and near-critical activities.
  - Logic checks; a critical path page with a timeline; float in the register; constraints flagged when they hold critical work.
- **Aligned with Al-Ayuni data only.**
  - Removed: the weekly work plan and PPC, the “daily execution” level, and the system-landscape and integration content.
  - Removed: the fabricated demo data for SILZ, SRR and GT and the synthetic history.
  - The seed loads only the IMR look-ahead, engineering log and procurement log.
- **Agreed import templates** for the three files, with the exact sheet and column names (Data import & quality → *Template*).
- Planning & controls page reduced to the planning levels, constraint management and key indicators. The user guide gains a *Data sources & planning levels* section and a CPM section.

## What's new in v1.1

- **Project scope "All projects"** in the menu: combined, read-only register, summaries (with a by-project chart), acceptance cases and engineering / procurement dashboards and logs. Opening a record takes you to its own project.
- **Collapsible menu** (button next to the logo or `Ctrl+B`) that folds into an icon rail; remembered per device.
- **Redesigned forms**: every add / edit / detail form uses titled sections with icons, consistent two- or three-column grids, required and locked markers, change highlighting, and a focus-trapped dialog with a coloured header.
- **Numbers centred** in every table column that holds numbers or amounts.
- **Animated and interactive data**: count-up KPI tiles with progress meters and drill-down links, animated charts with card tooltips, click-to-hide legends, hover focus, click-to-drill bars, donut charts and animated workflow steppers.
- **Lookups & reference data** rebuilt: KPIs, area cards, find-a-value across all lists, list navigator with usage coverage, per-list KPIs, usage bars, inline descriptions, add-many preview, rename/merge dialog.
- **Security hardening to OWASP Top 10:2025** — see [SECURITY.md](SECURITY.md).
- **Fully responsive** from 360 px phones to wide screens (bottom-sheet dialogs on phones, stacked filters, no horizontal page scrolling).
- (v1.1 demo projects — removed in v3.3.0.)

## What's new in v1.4

- **Currency setting** — show all amounts in Saudi Riyal or US Dollar (System settings → Currency, with the exchange rate). Data is stored in SAR; screens, charts, notifications and Excel reports follow the setting.
- **Redesigned user guide** — searchable, printable in-app guide and a restructured [docs/USER_GUIDE.md](docs/USER_GUIDE.md).

## What's new in v1.3

- Consistent look and feel: one font and type scale, unified control sizes, spacing, radii and icon sizes across the whole app and both themes — see [docs/DESIGN.md](docs/DESIGN.md).

## What's new in v1.2

- **Single configurable frontend port** (`FRONTEND_PORT` in `.env`) used by the Dockerfile, nginx and Compose; API and database are no longer published.
- **Import & data rules** (Administration → Import & data rules), per file type — look-ahead register, engineering log, procurement log:
  duplicates *not allowed* (import stops) or *allowed* (keep first / keep last / merge activities), what happens to rows with errors (stop or skip),
  which fields are **required** and which are optional, possible-duplicate detection, and date & value checks — also enforced in the add / edit forms.
- **File check before every import**: duplicates, possible duplicates (same content under different codes, in the file and against stored records),
  missing required columns and values, invalid and inconsistent dates and numbers — with Excel row numbers, search, CSV download, and a clear
  “will import / will skip / blocked” outcome. The report is stored with each import (History → Report).
- **Data quality** view: the same checks on the data already stored, per project or across all projects.
- **Validation everywhere**: inline field messages, an error summary that jumps to each field, warnings that ask to confirm, friendly server messages
  (no raw errors), longer-lasting dismissible notifications, and stricter date/number parsing (e.g. “31-Feb-26” is rejected, “1,234” and “(12)” are understood).

## Repository layout

```
ipcm/
├── backend/                 Django API
│   ├── config/              settings (12-factor, env-driven), urls, wsgi
│   ├── apps/accounts/       users (e-mail login, JWT), project memberships, theme
│   ├── apps/core/           projects, lookups, settings, notifications, alerts, audit, imports, access rules
│   ├── apps/lookahead/      master schedule, plan versions, approval workflow, summaries, acceptance cases, critical path
│   ├── apps/controls/       constraint register: lifecycle, synchronisation from the look-aheads, actions report, clearance performance
│   ├── initial_data/        4-month look-ahead of the first project (DGI), loaded on first start
│   ├── apps/reports/        standard Excel reports
│   ├── Dockerfile, entrypoint.sh
├── frontend/                React SPA
│   ├── src/pages/…          Overview, Inbox, Projects, Register, Summaries, Acceptance, Constraints, Imports, Admin, Help
│   ├── src/components/…     design-system components, charts, layout with bells
│   ├── Dockerfile, nginx.conf.template
├── docs/USER_GUIDE.md       full user guide
├── docs/CONTROLS.md         data sources, versions, critical path, constraint model, sync rules and KPI formulas
├── docs/DESIGN.md           design tokens (type scale, sizes, themes) and UI rules
├── docker-compose.yml       whole stack locally
├── render.yaml              Render blueprint
├── .env / .env.example      environment (local values / template)
```

## Run locally with Docker (recommended)

```bash
cp .env.example .env        # a ready-to-use local .env is already included
docker compose up --build
```

**One port.** Only the frontend is published on your machine, on `FRONTEND_PORT` from `.env` (default **8080**).
nginx listens on that port inside the container, Compose maps it 1:1, and it proxies `/api` and `/admin`
to the backend, which — like the database — stays on the private Compose network.
To use another port, change one line in `.env` (e.g. `FRONTEND_PORT=9090`, 1024 or above) and run `docker compose up --build`.

| URL (with the default port) | What |
|---|---|
| http://localhost:8080 | the application |
| http://localhost:8080/api/health/ | API health (through the frontend) |
| http://localhost:8080/admin/ | Django admin (superuser from `ADMIN_EMAIL` / `ADMIN_PASSWORD`) |

To reach the API or Postgres directly while debugging, uncomment the `ports:` lines marked in `docker-compose.yml`.

On first start the backend migrates the database and, with `SEED_DEMO=1`, sets up:
- the shared lookups and system settings
- **three projects** with their teams and **4-month look-aheads** from `backend/initial_data/`: Diriyah Gate Phase II Infrastructure Package 1 (**DGI**), **SSRR** and **GTE**
- one sign-in account per role

The only data shipped is the DGI 4-month look-ahead. Further files are imported in the application (*Data import*): **master schedule** (becomes the baseline), **4-month look-ahead**, **4-week look-ahead**. The set-up runs only when no project exists. Other projects are created in the app (*Projects*) and filled the same way.

Reset everything: `docker compose down -v` (drops the database volume).

### Upgrading from Ufuq (before v5.1)

Everything is now named **ipcm**: the Compose project and database volume, the default database name and user, the container user, the Render services (`ipcm-db`, `ipcm-api`, `ipcm-web`), the frontend package and the browser storage keys.

| You have | To keep your data |
|---|---|
| A Docker Compose installation started with the old files | In `.env`, keep your existing `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` (e.g. `ufuq`) and add `DB_VOLUME=ufuq_pgdata` (check the name with `docker volume ls`). Then `docker compose down` (old stack) and `docker compose up --build -d` (new). The old containers named `ufuq-…` can be removed with `docker compose -p ufuq down` — **without `-v`**, which would delete the data. |
| A Render deployment | The blueprint now creates `ipcm-…` services and a new `ipcm-db`. Either keep the existing services (edit `render.yaml` names back), or move the data: `pg_dump` the old database and `pg_restore` it into `ipcm-db`. |
| A fresh installation | Nothing to do. |

Users stay signed in and keep their settings: the browser keys are carried over from `ufuq.*` to `ipcm.*` on the first visit. The test / seed variable is now `IPCM_INITIAL_DATA` (`UFUQ_INITIAL_DATA` is still read).

### Troubleshooting the build

| Symptom | Cause | Fix |
|---|---|---|
| `RUN apt-get update && apt-get install … libpq5` fails (versions before 3.3.1) | The build machine cannot reach the Debian mirrors (proxy or firewall) | Use 3.3.1 or later — the backend build has no `apt-get` step |
| `pip install` or `npm ci` times out or is refused | Internet goes through a corporate proxy | Set `HTTP_PROXY` / `HTTPS_PROXY` in `.env`, then `docker compose build --no-cache` |
| `failed to resolve source metadata for docker.io/library/…` | Docker Hub is blocked | Allow `registry-1.docker.io`, or configure a registry mirror in Docker Desktop → Settings → Docker Engine |
| `django.db.utils.DataError: value too long for type character varying(300)` at start-up (6.18.0 – 6.21.0, new database only) | A built-in role description was longer than its column | Use 6.21.1 or later: `docker compose build --no-cache backend && docker compose up -d` (the failed migration was rolled back — no data to clean up) |
| Old error still shown after updating | Cached build layers | `docker compose build --no-cache && docker compose up -d` |
| `password authentication failed for user "ipcm"` | The database volume (`ipcm_pgdata`) was created earlier with a different `POSTGRES_PASSWORD` (or user / database name) — for example a first run before `.env` existed (default `ipcm`), or the password was changed in `.env` afterwards. PostgreSQL applies these values **only when the volume is first created**. | **Keep the data:** open the database shell with `docker compose exec db psql -U ipcm -d ipcm`, run `ALTER USER ipcm WITH PASSWORD 'the-password-in-.env';`, leave with `\q`, then `docker compose restart backend`. If the user or database name was changed too, put the original values back in `.env` instead. **Start empty** (deletes all data in the volume): `docker compose down -v` then `docker compose up -d`. From 5.4.1 the backend log explains this case. |

### Role accounts (password = `DEMO_PASSWORD`; if it is not set, a random one is printed once in the backend log)

> One account per role so the workflows can be used straight away. They are created directly and bypass the password policy: replace them with real people in *Users & access* (or start with `SEED_DEMO=0` and create users as administrator).

| Role | E-mail |
|---|---|
| System administrator | system.administrator@aicc.example |
| Super Admin (Head Office Management) | head.office.management@aicc.example |
| Project Director — DGI | project.director.dgi@aicc.example |
| PCM — DGI | project.controls.manager.dgi@aicc.example |
| Project Manager — DGI | project.manager.dgi@aicc.example |
| Planner — DGI | planner.dgi@aicc.example |
| Site Department — Technical · Procurement · Construction Management (DGI) | engineering.coordinator.dgi@ · procurement.officer.dgi@ · construction.manager.dgi@aicc.example |
| Site Department — every other department (DGI) | interface.engineer.dgi@ · project.engineer.dgi@ · hse.engineer.dgi@ · qa.qc.engineer.dgi@ · commercial.engineer.dgi@ · finance.officer.dgi@ · logistics.officer.dgi@aicc.example |
| Focal Point / Head of Department — Technical | focal.point.technical@ · head.of.technical.department@aicc.example |
| VP of Project Management | vp.of.project.management@aicc.example |
| CEO — Infrastructure BU | ceo.infrastructure.bu@aicc.example |
| Board member | board.member@aicc.example |

Every project gets the same project accounts with its own code (…`.imr@`, …`.gte@`). Each department has one Site Department account per project, so the department responsible for any constraint can create its tasks, complete them and send the closure request. On an installation created before 6.17.4, add the missing department accounts once with `python manage.py seed_demo --department-accounts` (it only adds a department that has nobody on a project). Reference data → Departments flags any department with open constraints on a project where it has nobody.

## Run without Docker (development)

```bash
# database
createdb ipcm   # or use any Postgres; set DATABASE_URL

# backend
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=postgres://ipcm:ipcm@localhost:5432/ipcm DJANGO_DEBUG=1 DJANGO_SECRET_KEY=dev
python manage.py migrate
python manage.py seed_demo            # lookups, settings, role accounts and the DGI project from backend/initial_data; --reset to rebuild
python manage.py runserver 8000

# frontend (new terminal) — Vite proxies /api to :8000
cd frontend && npm install && npm run dev   # http://localhost:5173
```

Tests: `cd backend && python manage.py test apps` — 56 tests, including `SecurityTests`, `DataRulesTests` and `GovernanceTests` (`apps/core/tests_security.py`: project-scope isolation, audit-trail integrity and access, forced password change, hostile Excel files, export safety). The end-to-end journeys (`IPCMFlows`, `PlanningFlows`, `ControlsFlows`) run on the Imam Muslim Road master schedule and look-aheads, which are not in the repository: put them in a folder and run `IPCM_INITIAL_DATA=/path/to/folder python manage.py test apps`; without it those tests are skipped and the security, data-rule and currency tests still run.

Dependency audit: `pip-audit -r backend/requirements.txt` and `cd frontend && npm audit --omit=dev` (both clean at release).

## Environment variables

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | Postgres connection string | set by compose / Render |
| `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY` | signing keys — **must** be long random values in production | — |
| `DJANGO_DEBUG` | `1` only for development | `0` |
| `DJANGO_ALLOWED_HOSTS` | comma list (`.onrender.com` suffixes allowed) | `localhost,127.0.0.1,backend` |
| `CORS_ALLOWED_ORIGINS`, `CORS_ALLOWED_ORIGIN_REGEXES` | front-end origins allowed to call the API | localhost ports |
| `CSRF_TRUSTED_ORIGINS` | for Django admin behind a proxy | `http://localhost:8080` |
| `SECURE_COOKIES` | secure admin cookies (set `0` for plain-http local) | `1` |
| `JWT_ACCESS_MINUTES`, `JWT_REFRESH_DAYS` | token lifetimes (refresh tokens rotate and are blacklisted) | 15 / 1 |
| `LOGIN_MAX_FAILURES`, `LOGIN_LOCK_MINUTES` | account lockout after failed sign-ins | 5 / 15 |
| `PASSWORD_MIN_LENGTH` | minimum password length | 10 |
| `THROTTLE_LOGIN`, `THROTTLE_USER` | rate limits | 10/minute, 1200/minute |
| `MAX_UPLOAD_MB` | Excel upload limit | 20 |
| `FRONTEND_PORT` | the only host port — nginx listens on it and Compose publishes it | 8080 |
| `NUM_PROXIES` | trusted reverse proxies (for client IP in security logs) | 1 |
| `ADMIN_URL`, `ADMIN_ENABLED` | move or disable the Django admin | `admin/`, 1 |
| `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS` | HTTPS enforcement | 0 / 0 (on in `render.yaml`) |
| `VITE_IDLE_MINUTES` (frontend build) | sign out after inactivity | 30 |
| `TIME_ZONE` | server time zone | `Asia/Riyadh` |
| `SEED_DEMO`, `DEMO_PASSWORD` | on first start, set up lookups, role accounts and the DGI project from `backend/initial_data`; role-account password | `0`, `IPCM@2026` |
| `IPCM_INITIAL_DATA` | other folder of project files for `seed_demo` (default `backend/initial_data`; the tests point it at the IMR files) | empty |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | optional extra superuser | — |
| `WEB_CONCURRENCY` | Gunicorn workers | 3 |
| `VITE_API_URL` (frontend build) | API origin; empty = same origin `/api` (nginx proxy) | empty |
| `VITE_ENV_LABEL` (frontend build) | label shown in the app and the browser tab, e.g. *Test environment* | empty |

## Deploy on Render — test environment `ayn-ipcm`

`render.yaml` is a Render Blueprint for the **test environment**. It creates the Render project **ayn-ipcm** with the environment **test**:

| Resource | Type | Address |
|---|---|---|
| `ayn-ipcm-db` | PostgreSQL 16, plan `0.1c-256mb` (smallest paid) | — |
| `ayn-ipcm-api` | Django API, Python web service (Gunicorn), plan `0.5c-512mb` (smallest paid) | `https://ayn-ipcm-api.onrender.com` |
| `ayn-ipcm` | React web app, static site | `https://ayn-ipcm.onrender.com` — open this one |

1. Push this repository to GitHub/GitLab.
2. Render → **New → Blueprint** → select the repository and branch → **Apply**.
3. Render asks for the secrets of `ayn-ipcm-api`: `DEMO_PASSWORD` (password of the seeded role accounts — left empty, a one-time password is printed in the API deploy log) and optionally `ADMIN_EMAIL` / `ADMIN_PASSWORD`.
4. The first start migrates the database, loads the lookups, the role accounts and the projects of `backend/initial_data` (DGI, SSRR, GTE), and builds the constraints. Set `SEED_DEMO=0` before the first deploy for an empty system.
5. Open `https://ayn-ipcm.onrender.com`. The web app calls the API at `https://ayn-ipcm-api.onrender.com` (`VITE_API_URL`, baked in at build time). If Render gives the API another address because the name is taken, set that address in `VITE_API_URL` of `ayn-ipcm` and redeploy it.

**Plans:** the smallest paid plans — the API is always on (no sleep) and the database does not expire. The web app is a static site (no plan).

Test settings: the app shows a **Test environment** label (`VITE_ENV_LABEL`; leave it empty in production), the Django admin is off (`ADMIN_ENABLED=0`), the site sends `X-Robots-Tag: noindex`, and the API accepts calls only from `ayn-ipcm*.onrender.com`. The first start (migrations and the three projects) takes about 30 seconds and stays under 200 MB of memory, within the 512 MB instance.

For production, make a copy of the Blueprint with its own names, paid plans, `SEED_DEMO=0`, no `VITE_ENV_LABEL`, and your custom domains in `DJANGO_ALLOWED_HOSTS` / `CORS_ALLOWED_ORIGINS`.

## API overview (all under `/api/`, JWT bearer auth)

| Area | Endpoints |
|---|---|
| Auth | `auth/login/`, `auth/refresh/`, `auth/logout/`, `auth/me/`, `auth/change-password/` |
| Reference | `meta/` (lookups, settings, roles, permission matrix, field definitions) |
| Portfolio | `portfolio/`, `inbox/`, `notifications/`, `alerts/` |
| Projects | `projects/`, `projects/{id}/`, `…/unlock/`, `…/team/`, `…/imports/`, `…/audit/` |
| Data rules | `data-rules/` (GET all users, PUT admin), `projects/{id}/quality/?kind=ms|la|eng|proc` |
| Portfolio scope | any `projects/0/…` read endpoint = all projects the user can access (read-only) |
| Look-ahead | `projects/{id}/activities/` (+ `stats/`, `bulk/`, `{pk}/`, `{pk}/{approve|return|submit|discard|pd-update}/`), `summary/`, `cases/`, `cases/not-escalated/`, `cases/{cid}/decide/` |
| Project controls | `projects/{id}/controls/constraints/` (+ `stats/`, `sync/`, `{pk}/`, `{pk}/{start|resolve|verify|reject|escalate|cancel|reopen|comment}/`) |
| Imports | `projects/{id}/imports/` (POST `kind=ms|4w|4m`, `period`, `baseline`, `note`, `preview`) |
| Plan versions | `projects/{id}/versions/` (+ `{vid}/`, `{vid}/baseline/`, `compare/?a=&b=`); summary `?version=` |
| Critical path | `projects/{id}/critical-path/`; activity list filters `critical=1|near|neg`, `column=<key>|none`, `window=v4w|v4m`, `flag=nodate|slipped|notmaster` |
| Templates | `templates/{ms|4w|4m}.xlsx` — the agreed import structures |
| Admin | `users/`, `lookups/`, `lookup-values/{pk}/`, `…/rename/`, `settings/` |
| Reports | `reports/portfolio.xlsx`, `reports/{id}/{lookahead|summary|acceptance|constraints|actions|performance}.xlsx` |

All list endpoints return `{count, page, pages, page_size, results}` and accept `page`, `page_size` (≤ 500),
`ordering` and the filters shown in the UI.

## Engineering practices applied

- Role-based access enforced on the server for every endpoint (project roles + global roles); the UI only mirrors it.
- Imported look-ahead values locked after import; PD changes require a reason; full audit history per record.
- Summaries computed from **approved** data only, with a preview mode for pending changes and visible data lineage.
- One shared, governed lookup catalogue with usage counts, rename/merge and duplicate detection.
- 12-factor configuration, non-root containers, health checks, static assets via WhiteNoise / nginx with long-lived caching.
- Filters in the URL (shareable views), server-side paging and sorting, debounced search, "Clear all filters" everywhere.

## Security

See [SECURITY.md](SECURITY.md) for the OWASP Top 10:2025 mapping and the production checklist.
