# Changelog

## 6.25.1 — December 2026
- Journey videos re-recorded: `record_journeys.py` captures the browser on a virtual display (Xvfb + ffmpeg x11grab, lossless) instead of Playwright's 1 Mbit/s VP8 recorder, holds the page's fades still, and encodes with SVT-AV1 (`scm=1`, CRF 60, 15 fps), chapter by chapter so every chapter opens on a key frame. 10.3 → 4.1 MB, 1440 × 900.
- `JourneyPlayer`: message when the browser cannot play the video; media addresses carry the version (`?v=`), so a new release never plays yesterday's cached file.
- Fixed: `.fsec-h .aside` select overflowed its section (user form, Project memberships); no error notice for `password_change_required` at first sign-in.
- Brand PNGs in `public/brand` losslessly optimised (same pixels).

## 6.25.0 — December 2026
- `JourneyPlayer.jsx` rewritten as an in-page player (no modal): custom controls over a `<video preload="none">` — play / pause, speed 0.75 / 1 / 1.5 / 2 (localStorage `ipcm.journey.speed`), range seek bar with chapter marks, ±10 s, previous / next chapter, chapter list, captions on/off (textTracks), Fullscreen API on the player; keys on the focused player; pauses when the tab is hidden; reports the chapter playing (`onChapter`).
- Journeys page: the player sits under the journey switch (the separate video cards and the full-screen overlay were removed); *Play from here* sends `{ chapter, play }` to the player and scrolls to it; the step shown is outlined and badged *▶ Playing in the video*. Player chunk 3.1 KB JS + 1.7 KB CSS (gzip).

## 6.24.1 — December 2026
- Journey videos re-encoded from the original screen recordings with H.264 tuned for screen content (`-preset veryslow -crf 33/34`, `aq-mode=3`, `psy-rd=0.5`, `ref=6`, `bframes=8`, `keyint=480`, `me=umh`, `subme=10`): 12.9 MB → 10.3 MB (people 3.05 → 2.63 MB, constraint 7.02 → 5.38 MB, no-issue 2.81 → 2.25 MB). Same cut, resolution (1440 × 900), 24 fps and length to the frame, so the chapters and captions are unchanged; SSIM against the raw recordings equal or higher than 6.24.0 (people 0.9867 vs 0.9858, constraint 0.9840 vs 0.9833, no-issue 0.9821 vs 0.9810). VP9 and AV1 were tested: VP9 was larger, and AV1 does not play in Safari on older devices.
- `record_journeys.py` encodes with the same settings (CRF 33); posters regenerated.

## 6.24.0 — December 2026
- Journey videos: new `people.mp4` (7 chapters — administrator creates five users with project roles / department through *Users & access*, shows *Project teams* and *Roles & permissions*, first sign-in password change); `constraint.mp4` and `no-issue.mp4` re-recorded on the 6.23 interface with those users.
- `record_journeys.py`: `journey_people`, `first_passwords` (the other users' first-sign-in password change through `/api/auth/change-password/` between video 0 and video 1), `PEOPLE` with neutral names, `ADMIN_PASSWORD` / `JOURNEY_FIRST_PASSWORD` / `JOURNEY_PASSWORD`, `--only people`. `setup_db.py` removes the IMR PD, PCM, PM and Procurement memberships (deactivates the demo role accounts) so video 0 builds the team.
- Fix: forms proposed "today" in UTC (`toISOString().slice(0, 10)`), so between midnight and 03:00 in Riyadh they offered yesterday's date and the server refused it (e.g. a subtask completed at 100 %: *the completion date cannot be before the constraint was identified*). `todayIso()` in `utils.js` now gives today in IPCM's time zone (`/api/meta` → `time_zone`, from `TIME_ZONE`, default Asia/Riyadh) — used by the task and subtask forms, the activity forms, record validation, the time chart and acceptance cases.
- Journeys page: journey **0 · Project team — users and roles** (`PeopleJourney`, live from `/projects/<id>/team/`), third video card; `journeyVideos.js` maps the people chapters to its steps.

## 6.23.0 — December 2026
- `tableSort.js` (enabled in `main.jsx`): client-side sorting for every `<table>` with a one-row head — click / Enter on a heading cycles ascending, descending, original; type detection (dates `dd-MMM-yy`, `d MMM yyyy`, ISO, `Month yyyy`; numbers with K / M / B / %; text with a numeric collator); `data-sort` cell override; empty last; `aria-sort`; detail rows follow their row (`tr.act-children` or `data-child-of` ↔ `data-row-key`); re-applied when React adds or removes rows (per-tbody MutationObserver); remembered in sessionStorage per page and table. Skipped: `data-no-sort`, the user guide's tables, headings with a button, checkbox or no text (server-sorted DataTable columns keep their ordering buttons).
- Constraints Management and Clearance performance: expandable rows carry `data-row-key` / `data-child-of`; money and date cells carry `data-sort` values.
- Column resizing: the header dividers are always visible (`.col-resizer::after`).
- Sidebar: one-row brand header (Al-Ayuni badge, IPCM mark and name, collapse button), compact project scope; `NavSec` foldable menu sections (state in localStorage `ipcm.nav.closed`, CSS grid-row transition, dot for a folded section holding the active page via `:has`); the collapsed rail always shows every item.
- `ViewSwitch` (components/ui.jsx): option-card radio group for alternative views — used for the Constraints Management views and the Guided-journey choice; `.tabs` selected state made clearer.

## 6.22.0 — December 2026
- Journey videos are now recordings of the real screens: `tools/journey-videos/record_journeys.py` (Playwright) signs in as each IMR role and performs the cycles — 4M import with data date and file check, PCM action date, department task with two subtasks, progress to 100 %, task completion and closure request, PCM confirmation and release; PCM confirmation request, PD confirmation, PM classification, PCM classification as a constraint — drawing a pointer and a step / person card, writing chapters and captions (WebVTT) and a JSON index, encoding H.264 MP4 (CRF 30, veryfast, faststart) and a poster. `setup_db.py` prepares a throw-away database; README.
- `JourneyPlayer.jsx` rewritten around the native `<video>` (captions and chapters tracks, speed, chapter list, previous / next, end screen, Esc / P / N / 1–9 keys, pause when the tab is hidden); the animated scenes were removed (player chunk 2.4 KB gzip). `journeyVideos.js` maps chapters to page steps (*Play from here*, Exit).
- Journeys page: video cards with the poster, length and chapters read from `/journeys/<name>.json`.
- nginx: `/journeys/` location (video/mp4, text/vtt types, byte ranges, one-day cache).
- Journey 1, step 1: the importers are the Project Director and the PCM (the Planner does not import look-aheads).

## 6.21.1 — December 2026
- Fix: a fresh installation (e.g. `docker compose up` on a new database volume) stopped at `migrate` with `DataError: value too long for type character varying(300)` — the built-in PCM role description had grown to 314 characters in 6.18.0. The text is shortened (284 characters, same meaning); the role seeding migrations, the built-in role defaults and the lookup seeding now cap descriptions at the column length.
- Tests: `BuiltInTextsFitTheirFields` checks every built-in role and lookup text against its column.

## 6.21.0 — December 2026
- `JourneyPlayer.jsx` rewritten as a video player: chapters of 8 s on one timeline; poster, play / pause (CSS `animation-play-state`), seek bar with chapter marks (click to seek; negative `animation-delay` via `--seek` replays a chapter from any point), previous / next chapter, chapter list and menu, captions, Fullscreen API, end screen with *Replay* / *Play the other journey* / *Exit*; window-level keys (Space/K, ← →, Shift+← →, P/N, Home/End, 1–9, C, F, Esc).
- Performance: player lazy-loaded (`React.lazy`) with its own stylesheet `JourneyPlayer.css` (removed ~13 KB of `.jp-*` rules from `app.css`); no JS animation loops (count-ups removed), no `backdrop-filter`, no infinite animations; bars, lines and tokens animate `transform` only; single 250 ms clock while playing, paused on `visibilitychange`; memoised scenes; `contain: layout paint` on the player.
- Journeys page: two video cards (thumbnail, duration, chapters) replace *Play animated journey*; *Play from here* starts the video at the chapter; the player is keyed per journey; address `?play=poster|1&step=n`.
- User guide: *Journey videos* section; Help text.

## 6.20.0 — December 2026
- `pages/project/JourneyPlayer.jsx`: full-screen animated player (portal, `role=dialog`) for both journeys — one scene per step built from the journeys API (actors, animated hand-over connectors, flying request, stamp, count-up / count-down figures, growing bars, timeline of created → task end → action date); step track with jump, Next / Previous, Play / Pause with a 7 s auto-advance, keyboard ← → Home End 1–9 Space Esc; Exit / Finish return to the page at the step reached (`?play=1&step=n` in the address). CSS-only motion (`.jp-*`), disabled under `prefers-reduced-motion`.
- Journeys page: *Play animated journey* and *Play from here* on every step; steps scroll into view on exit.
- Journeys API: each task carries `start_date` and its `subtasks` (number, title, assignee, weight, progress, status, end date).
- User guide: *Animated journey* section; Help version.

## 6.19.0 — December 2026
- Guided journeys: `controls/journeys.py` (read-only) and `GET /api/projects/<id>/controls/journeys/?c=&department=&a=` — constraint cycle (latest 4M / 4W import with readiness split, flags and quality; register constraints with activities ticked in the file and held; the example constraint's facts, tasks, closure request and decision, events; project totals and releases this month; step state from the data) and No Issue cycle (`noissue.summary`, outcome examples from the activities and the audit trail, the example's trail and the constraint now holding it). Refused in the All projects view.
- Frontend: `pages/project/Journeys.jsx` (route `journeys`, menu Help → Guided journeys) with the step stepper, department / constraint pickers and outcome chips; Help section *Guided journeys*.
- Constraints Management: `due=month|quarter` filter on the constraint's action date (`report_lines`); totals `due_month*`, `due_quarter*`, `month_label`, `quarter_label` computed before the period filter; segment *Action date* and summary banner.
- Clearance performance: `period=quarter` (`_quarter_start`, `current_bounds`, labels `Q4 2026`, trend 4 / 8 / 12, default 4); Quarterly segment.
- Imports: `ImportBatch.details["constraints"]` keeps the synchronisation result of the import.
- `demo_journeys` management command (demonstration only; once per project).
- Tests: `GuidedJourneyTests` (both journeys after the demonstration cycles, this month / this quarter, quarterly performance).

## 6.18.0 — December 2026
- No direct closure: `services.act(..., "close")` is refused for every role (`DIRECT_CLOSE_MSG`); `close_line` refuses to release a constraint's last open activities. Constraints close through `services.close_constraint` only from the PCM's decision on a closure request (completed tasks → `confirmed`, department request → `no_issue`) or from look-ahead clearance (synchronisation).
- Frontend: *Close constraint* removed from the constraint panel actions and the Constraints Management rows (`CloseConstraint` modal removed); activity *Close* is unavailable for the last open activity and for a selection covering every open one; Help text updated.
- Roles: `manage_constraints` and the PCM description no longer mention a direct close.
- User guide: section 5 *How a constraint closes*, roles and permission groups (Tasks), Clearance Task Register notes, new section 23 *Release history — work done*.
- Tests updated to the closure flow.

## 6.17.4 — December 2026
- `seed_demo`: one Site Department account per active department on each project (`DEPT_TITLES`, else "<department> Engineer"), created with the project; `--department-accounts` adds the missing ones on an existing installation (idempotent).
- Departments API: `no_people_on` — projects where the department has open constraints and no Site Department member; shown in Reference data → Departments. Constraint detail: `owner_people`; the Tasks section explains when nobody of the department is on the project.
- PCM decision on a tasks closure request shows the open activities and 4W / 4M amount that confirming releases.
- Tests: `test_every_responsible_department_runs_the_cycle` — each department with open constraints on IMR creates and completes a task, the PCM confirms, the constraint closes with its amount released (revenue release notice).

## 6.17.3 — December 2026
- Renamed **Clearance Task Register** (was Clearance Action Plan): sidebar, page, panel and form titles, page titles, Help and user guide. Route `/p/:code/task-register`; `/action-plan` and `/tasks` redirect with the query kept; notification, inbox and constraint-panel links point to it. No data or API change.

## 6.17.2 — December 2026
- The Task register is renamed **Clearance Action Plan**: sidebar, page and panel titles, Help and user guide. Route `/p/:code/action-plan` (`/p/:code/tasks` redirects, query kept); notification and inbox links point to it. No data or API change (`/api/projects/<id>/controls/tasks/` stays).

## 6.17.1 — December 2026
- `tasks.constraint_facts(c)` — action date and days left, activities open / total, open critical activities, amount held and released 4W / 4M, need date, category, control, priority; in the task detail (`facts`) and the constraint detail (`facts`). Task list rows carry the constraint's amount held.
- Frontend: `ConstraintFacts` in the New task form and the task panel; register rows show the action date and amount held; empty form-section bodies are no longer drawn.

## 6.17.0 — December 2026
- Tasks are created, assigned, re-dated and cancelled by the constraint's responsible department: `manage_tasks` moves from PCM / Super Admin to Site Department (accounts 0013) and is scoped to `department_of(user) == constraint.owner_party`; the assignee must be a member of that department. End date ≤ the constraint's action date (`required_by`), not in the past, ≥ start.
- `SubTask` (task, seq → `T-0001.1`, title, assignee, start / end inside the task, weight 1–100, progress, status, completion) and `TaskUpdate.subtask` (controls 0015). Task progress = weighted average of active subtasks; completion needs every subtask completed. API `POST tasks/<pk>/subtasks/`, `POST tasks/<pk>/subtasks/<sid>/` (progress · edit · cancel). Subtask reminders and inbox entries.
- Completing the last open task creates `ConstraintRequest(kind="tasks", task=…)` instead of closing the constraint; `workflow.decide_tasks` — `confirmed` (close on the latest completion date with the task evidence, work released) or `returned` (note required; task reopened at its earlier progress). Requests filter `request=tasks`; not withdrawable.
- Inbox: `my_tasks` includes subtasks (`kind`), `tasks_attention` per department with `no_task`. Task list `can_create`, `my_department`, stats `awaiting`.
- Frontend: subtasks section and forms, closure banners (sent · confirmed · returned), department-only New task with action-date limit, PCM decision options, register tile *awaiting PCM confirmation*.
- Notifications: separate To / CC titles for task and subtask assignment.
- Tests: `TaskRegisterTests` rewritten (4).

## 6.16.0 — December 2026
- Task register: `ConstraintTask` (number T-0001 per project, constraint, title, description, department, assignee, priority, start / due, progress 0–100, status open · in_progress · completed · cancelled, completed date / by / note) and `TaskUpdate` history (controls 0014). Permissions `manage_tasks` (PCM, Super Admin) and `update_tasks` (Site Department) — accounts 0012 adds them to existing roles.
- `apps/controls/tasks.py` — create (single, bulk for open constraints without an open task), update, progress, complete, cancel, `cancel_open`, `reminders` (day before due, overdue; `NoticeLog`), candidates (department first). Completing the last open task calls `services.close_constraint` (refactored out of the close action) with the latest completion date and task notes as evidence; manual closure and the No Issue decision cancel open tasks.
- API: `GET/POST /api/projects/<id>/controls/tasks/`, `GET tasks/candidates/`, `GET/PATCH tasks/<pk>/`, `POST tasks/<pk>/progress|cancel/`; constraint detail returns `tasks` and `can_add_task`. Sweep runs task reminders; inbox `my_tasks` and `tasks_attention`.
- Frontend: `Tasks.jsx` (stats, filters, bulk creation), `TaskDrawer.jsx` (progress, completion, assignment, cancel, history, new task), Tasks section in the constraint panel, My tasks and Tasks needing attention cards in My approvals, sidebar entry.
- Tests: `TaskRegisterTests` (3).

## 6.15.1 — December 2026
- Frontend: `pages/admin/ReferenceData.jsx` (route `/admin/reference-data`, tabs `lists` · `departments` · `mapping` · `workflow`) hosts `Lookups`, `Departments`, `DepartmentMap` and the new `WorkflowSettings`; `/admin/lookups` and `/admin/departments` redirect; one sidebar entry *Reference data*. System settings no longer shows or sends the workflow deadlines.

## 6.15.0 — December 2026
- Departments: `LookupValue.aliases` (core 0029, default from `lookups.DEFAULT_ALIASES`); `departments.py` cached list and alias map (`invalidate()` on every change); API `GET/POST /api/departments/`, `GET/PATCH/DELETE /api/departments/<id>/` (rename / merge cascades through `lookups.rename` — Activity.action_by, Constraint.owner_party, ProjectMembership.department, User.department, ConstraintRequest.department / to_department, AcceptanceCase.party and the column mapping; the old name becomes an alias), `POST /api/departments/reorder/`. Meta `departments` (active).
- Roles: `Role.department_scope` ('' · member · head_office, accounts 0010–0011); `department_team`, `head_office`, `department_of`, `department_bound`, inbox and user / team validation use it. Built-in role permissions and department scope editable; `{"reset": true}` restores `roles.defaults_of`; `uncovered` permissions in the roles API; ADMIN keeps `administer`.
- SystemSetting: `ni_confirm_hours`, `ni_auto_confirm`, `la_confirm_hours`, `not_ours_days`, `reminder_days`, `overdue_escalation_days` (core 0029) used by `noissue` and `workflow.reminders`.
- Frontend: `pages/admin/Departments.jsx` (+ nav), role editor department and Restore defaults, Workflow & reminders settings, department pickers from meta.
- Tests: `ConfigurableDepartmentsTests` (3).

## 6.14.1 — December 2026
- `apps/core/departments.py` (departments, aliases, `column_map`, `for_column`); `SystemSetting.department_map` (core 0028); API `GET/PUT /api/settings/departments/` (administrators; `apply_open` moves open register constraints and notifies). `sync_register` and `party_of` use the mapping. `owner_party` and activity `action_by` validated against the Responsible department list and normalised on save; `LookupSelect` no longer adds departments from forms.
- Permissions: `can_edit_c` (Site Department: own department only), `can_comment` (Planner none; Focal Point / HoD on their department); action `withdraw` (`ConstraintRequest.status` withdrawn, controls 0013); PCM recipients fall back to Super Admins.
- Notifications: `tell()` skips the actor and now produces e-mails when e-mail is on; `Notification.email_status` / `email_to` / `email_note` (core 0028) — simulated, skipped (with reason), queued, sent, failed; CC e-mails marked “For information”; `GET /api/settings/email/outbox/`; `revenue_release_sync` after a person's import / approval / update; escalations CC the department's Focal Point and Head of Department when overdue. accounts 0009: e-mail switches per the matrix.
- Inbox: `department` (open · overdue · due in 7 days, also for Focal Point / HoD), `no_department`. Roles API `notifications`.
- Frontend: `DepartmentMap.jsx`, outbox in E-mail settings, Notifications To/CC filter and e-mail pill, withdraw, comment rights. @tanstack/react-query 5.109.0, @fontsource-variable/figtree 5.3.1.
- Tests: 4 more in `ConstraintWorkflowTests`.

## 6.14.0 — December 2026
- Roles matrix: `roles.BUILTIN` re-seeded (SUPER, PCM, PD, PM, SITE, FOCAL, HOD, PLAN, VP, CEO, BOARD, ADMIN); new permissions `request_confirmation`, `confirm_lookahead`, `review_no_issue`, `request_closure`, `escalate_overdue`, `follow_up_department`; PD no longer has `manage_constraints`; Planner read-only. `User.department`, `ProjectMembership.department` (accounts 0007); data migration accounts 0008 moves ENG / PROC / SITE / VIEW / HQ / AUDIT holders, renames departments (Engineering → Technical, PM → Project Management, Contractual & Commercial → Commercial) in the lookup, activities, constraints and memberships, keeps 6.9 confirmations. `access.department_of`, `access.department_bound` (Focal Point / HoD see their department only, list and detail).
- No Issue classification: `Activity.ni_state` (blank · pending · confirmed · not_confirmed), `ni_requested_at`, `ni_due`, `ni_auto`, `ni_note`, `ni_review_note`; `LookaheadConfirmation` (lookahead 0014). `apps/lookahead/noissue.py` — `request_confirmation`, `confirm_lookahead`, `classify` (PM), `review` (return / classify into a constraint column with action date and remarks, then synchronise), `auto_confirm` (24 h), `lookahead_overdue`, `summary`. API `GET /no-issue/`, `POST /no-issue/request/`, `POST /no-issue/confirm-lookahead/`; activity actions `classify`, `review`; bulk `classify`, `review`; filters `confirmation=not_requested|pending|not_confirmed|confirmed|auto|open`.
- Constraint workflow: `ConstraintRequest` and `Constraint.assigned_at` (controls 0012); `apps/controls/workflow.py` — `submit` (closure / not_ours, three-day window), `decide` (no_issue · uncontrolled · controlled → department · reassigned · rejected), `revenue_release`, `reminders` (7 d, 1 d, 1 d overdue; `NoticeLog`, core 0027). Actions `request_closure`, `not_ours`, `decide`; manual escalation of overdue constraints by the Head of Department; escalation CC to PCM and Super Admin.
- Notifications: `Notification.cc`; `services.tell(to, cc, …)` in-app only (`notify(..., email=False)`); `department_team`, `head_office`. Bell and Notifications page show To / CC.
- Sweep: `apps/core/sweep.py` (background thread after requests, every `IPCM_SWEEP_SECONDS`, row lock on `SweepState`), `manage.py run_sweep`.
- Frontend: `NoIssue.jsx` rewritten (request, look-ahead confirmation banner, PM classification, PCM / PD review and classify form); constraint drawer requests / decisions / request history; Constraints Management request tags and department banner; My approvals sections; department fields in Users and Project teams; Help and user guide updated.
- Tests: `NoIssueConfirmationTests` (4, rewritten), `ConstraintWorkflowTests` (4), roles tests updated.

## 6.13.0 — December 2026
- RBAC: `accounts.Role` (code, name, scope, description, permissions, is_system, is_active, email_notify, sort) seeded with 13 built-in roles (migrations accounts 0005–0006); `apps/accounts/roles.py` (permission catalogue, cached lookups, `has`, `with_perm`, `matrix`); `access.can()`; every role check in services/views replaced by permissions; recipients by permission (`team_with`, `global_with`); `User.global_role` / `ProjectMembership.role` hold any role code; `is_admin` / `sees_all_projects` from permissions. API `GET/POST /api/roles/`, `PATCH/DELETE /api/roles/<code>/`; `perms` on projects, memberships and activity detail.
- E-mail: `Role.email_notify` replaces `EmailSetting.roles` (migrated, core 0025); `User.email_notifications` (role / on / off), user list filter, System settings per-person switches.
- Performance: `gunicorn.conf.py` (gthread, 16 threads, keep-alive 75 s, max_requests 50,000); psycopg pool (`DB_POOL*`); `apps/core/perf.py` read cache tied to `DataRevision` (core 0026) bumped by `DataRevisionMiddleware` and the data commands; stale-while-revalidate and single-flight; GZipMiddleware; `SystemSetting.get()` per-process cache; `MALLOC_ARENA_MAX=2`. docs/PERFORMANCE.md and docs/locustfile.py.
- Security: Bandit findings reviewed (all false positives, annotated); vite 8.4.6, @tanstack/react-query 5.108.10, psycopg-pool 3.3.4.
- Frontend: `useProject().can(perm)`; `pages/admin/Roles.jsx`; per-person e-mail switches.

## 6.12.0 — December 2026
- `EmailSetting` singleton (migration core 0024): enabled, host, port, security, username, `password_enc` (Fernet, key from SHA-256 of DJANGO_SECRET_KEY), from_email / from_name / reply_to, timeout, app_url, roles, min_level, last test / sent / error.
- `apps/core/mailer.py`: `diagnose()` (step-by-step SMTP test with server replies and hints), `queue()` called by `notify()` — role and level filter, sent after commit in a daemon thread (`IPCM_EMAIL_ASYNC`, `IPCM_EMAIL_BACKEND` for tests).
- API (administrators only): `GET/PUT /api/settings/email/`, `POST /api/settings/email/test/`; not part of `/api/meta/` settings.
- Frontend: `EmailSettings.jsx` in System settings (presets, role picker, test with per-step result).
- requirements: `cryptography==51.0.1`. Tests: `EmailNotificationTests` (5).

## 6.11.1 — December 2026
- Look-ahead hub: tab `no-issue` (`/p/:code/lookahead/no-issue`) renders `NoIssue.jsx`; figure from portfolio `no_issue` / `no_issue_confirmed`. Menu item removed; `/p/:code/no-issue` redirects; Inbox and Overview links updated.

## 6.11.0 — December 2026
- Frontend: `PlanHub.jsx` — `LookAhead` (`/p/:code/lookahead/:hz`, `4w` · `4m` · `acceptance`, case drawer at `lookahead/acceptance/:caseId`) and `Schedule` (`/p/:code/schedule/:view`, `activities` · `critical-path` · `versions`; no Versions tab for All projects); tab key figures from the cached portfolio query; last tab per page in sessionStorage. `Moved` redirects for the older routes keep the query string and hash. Menu: *Look-ahead* and *Master schedule*; `PLAN` paths in hooks.js.
- Removed page access: `usePageAccess`, `PageGate`, the System settings section, `apps/core/pages.py`, the API gating in look-ahead and report views, the inbox filters, and `SystemSetting.admin_only_pages` (migration core 0023).
- Notification links now use the new addresses.

## 6.10.0 — December 2026
- `ToastProvider`: `toast(text, tone, { title })` or `toast({ title, text, tone })`, default titles per tone, countdown bar, `ipcm:toast` window event (`notify()` in api.js) for messages from outside React.
- `errorText`: status-aware plain-language messages (network, timeout, 401, 403, 404, 413, 429, 5xx, field errors); blob error bodies of Excel downloads are read.
- `download()`: success / failure notifications. `QueryCache.onError`: one notification when a page's data cannot be loaded (silent for polling and already-loaded data).
- Confirmation dialogs: drawer Approve / Discard / Confirm No Issue; bulk Approve / Submit / Confirm No Issue; No Issue *Confirm selected*; case decisions (accept, final acceptance, cost reduction, plan); remove a team member. ReturnModal validates the reason inline.
- Specific success messages across activity, constraint, case, lookup, project, team, user, settings, import, notification and theme actions; sign-out notice.

## 6.9.1 — December 2026
- Python 3.12.8 → **3.15.3** (`render.yaml` PYTHON_VERSION, `backend/Dockerfile`); Django 5.2.17 → **6.1.4**.
- requirements: django-filter 25.2 → 26.2, dj-database-url 3.1.2 → 3.2.0, psycopg 3.3.9 → 3.3.11, gunicorn 23.0.0 → 27.0.1, PyJWT 2.15.1 pinned (SimpleJWT dependency).
- frontend: vite 5.4.11 → 8.4.5, @vitejs/plugin-react 4.3.4 → 6.4.0 (GHSA-67mh-4wv8-2f99 and the Vite dev-server / `server.fs.deny` advisories), axios 1.23.0, react-router-dom 7.18.8, @tanstack/react-query 5.108.9; Node 22 → 24 (`render.yaml` NODE_VERSION, `frontend/Dockerfile`).
- No code or migration changes were needed; `makemigrations --check` reports no changes.

## 6.9.0 — December 2026
- `Activity.ni_confirmed`, `ni_confirmed_by`, `ni_confirmed_at` (migration lookahead 0013); `Activity.save()` and `apply_readiness` clear them when the readiness leaves No Issue; `no_issue_confirmation` property.
- `services.confirm_no_issue` (PD / PCM only, audited); `POST activities/<pk>/confirm/` and bulk action `confirm` (ids or `all_matching` + filters; returns `affected` / `skipped`).
- Activity list filter `confirmation=confirmed|not_confirmed`; `act_dict` adds `no_issue_confirmation`, `ni_confirmed_by`, `ni_confirmed_at`; `activities/stats` → `no_issue`; summary → `no_issue_confirmation`; project stats `no_issue` / `no_issue_confirmed`; inbox `no_issue`.
- Frontend: `NoIssue.jsx` page (`/p/:code/no-issue`), `NiPill`, drawer section, look-ahead column / filter / bulk button / tile, Overview tile and column, Inbox card.

## 6.8.0 — December 2026
- `SystemSetting.admin_only_pages` (JSON; missing key = administrators only) + `apps/core/pages.py` (`PAGES`, `allowed`, `require_page`); settings API `admin_only_pages` / `pages`. Enforced on `critical-path`, `summary` (by horizon), `versions*`, `cases*`, `not-escalated` and the Excel exports `lookahead.xlsx`, `summary.xlsx`, `acceptance.xlsx`, `plan-compare.xlsx`; inbox filters cases / readiness approvals. Migration core 0022.
- Frontend: `usePageAccess`, `PageGate`, `ProjectHome`; menu, Overview, Projects and Inbox links follow page access; System settings *Page access* section.
- `columnResize.js`: resizable columns for every `<table>` with a one-row header (pointer drag, ← / →, double-click reset, per-page widths in localStorage).

## 6.7.6 — December 2026
- `render.yaml`: `ayn-ipcm-api` on `runtime: python` (`rootDir: backend`, `PYTHON_VERSION 3.12.8`, `buildCommand`, `preDeployCommand`, `startCommand`) instead of Docker.

## 6.7.5 — December 2026
- `render.yaml`: plans `0.5c-512mb` (API) and `0.1c-256mb` (database), the smallest paid plans.

## 6.7.4 — December 2026
- `render.yaml`: `VITE_API_URL` set to `https://ayn-ipcm-api.onrender.com` (no `fromService … envVarKey` on another service's default variable); notes on the free-database limit.
- `apply_readiness`: one UPDATE per activity instead of a ~40-column `bulk_update` (peak memory of a 5,000-activity import ~400 MB → flat).
- `seed_demo`: reads the initial files with the read-only `open_workbook` (as uploads). First start: 649 MB / 64 s → 174 MB / 28 s.

## 6.7.3 — December 2026
- `render.yaml`: Render project `ayn-ipcm`, environment `test` — `ayn-ipcm-db`, `ayn-ipcm-api` (Docker, `ADMIN_ENABLED=0`, CORS limited to `ayn-ipcm*.onrender.com`), `ayn-ipcm` (static site, `VITE_ENV_LABEL=Test environment`, `X-Robots-Tag: noindex`); `VITE_API_URL` from the API's `RENDER_EXTERNAL_HOSTNAME`.
- Frontend: `ENV_LABEL` (pill in the top bar and sign-in page, browser-tab prefix).

## 6.7.2 — December 2026
- `LinesTable`: headers *Remarks* and *Action Date* (the source column in the header tooltip).

## 6.7.1 — December 2026
- `LinesTable(remarksFor)`: column headed *Remarks for <constraint>* / *Action date for <constraint>*; hidden for *No constraint selected* and manual constraints.
- Removed `no_remarks` (filter and per-constraint count) and `totals.without_remarks`; Excel *Without remarks* column removed, *Activities* headers *Remarks for the constraint* / *Action date for the constraint*.

## 6.7.0 — December 2026
- Constraint key `cst|<schedule>|<constraint>` (one per look-ahead constraint and schedule); `rebuild_keys` upgrades `con|…|<remarks>` and older keys (closed lines carried by activity and constraint; number of the earliest former constraint; fields kept where all former constraints agree). `line_remarks()`; `line_dict["remarks"]` = the constraint's own remarks of the activity.
- `constraints_report` returns a flat `constraints` list (no `groups`); `no_remarks` per constraint = activities without remarks; filters `no_remarks` and `q` read `r_<k>` of each activity. Excel sheets *Constraints*, *By responsible party*, *Activities*.
- Frontend: `ConstraintsManagement.jsx` two levels with Expand all / Collapse all; `LinesTable` Remarks column.
- Projects: `pd_id` / `pcm_id` optional on creation (validated when given, must differ); card hint *not assigned yet* with **Assign**.
- Tests: `test_management_constraint_then_activities`, `test_new_project_without_pd_and_pcm`.

## 6.6.0 — December 2026
- Constraint key `con|<schedule>|<constraint>|<remarks>` (was `act|<schedule>|<general remarks>|…`); `_wanted` reads only `r_<k>` / `d_<k>` (no fallback to the general Action Date, no calculated date). `rebuild_keys` (was `rebuild_per_action`) upgrades any older key, carrying closed lines and — for 1:1 mappings — number, party, owner, priority, critical, escalation, impact, conclusion, package, forecast. `roll_up`: required date = earliest own action date, or none.
- `constraints_report` (was `actions_report`): groups by constraint column → items (one per remark) → lines; `has_remarks`, `no_action_date`, `without_remarks` totals; filter `no_remarks=1`. API `controls/management/` (removed `controls/actions/`); Excel `constraints-management.xlsx`.
- Look-ahead: `remarks` / `action_date` removed from LA_FIELDS and MANUAL_FIELDS; `mandatory_checks` per constraint; `due_of`, comparison fields (`d_<k>`, `r_<k>`), `cu_constraints` / `cu_remarks` / `cu_action_date` per constraint; version activities list `constraints` with remarks and date; activity search over constraint remarks; templates and activity export without the general columns.
- Data rules: `remarks_action_date` per constraint, default off; `action_before_start` per constraint.
- Migrations: core 0020 (check off), core 0021 / lookahead 0012 / controls 0011 (labels), lookahead 0011 (clear general fields on activities).
- Frontend: `ConstraintsManagement.jsx` (tree, expand all / remarks only / collapse all), route `constraints-management` (`actions` redirects), Clearance performance `by=constraint`, wording.

## 6.5.0 — December 2026
- `lookahead.services.plan_vs_actual(a, b)`: planned starts / finishes of version *a* in [data date a, data date b) against version *b* (started = In Progress / Completed or actual start; finished = Completed or actual finish; activities missing from *b* counted apart and left out of rates); `by_readiness`, `ahead`, `late` (slip days). `latest_plan_vs_actual(project, kind)` for the two latest current files.
- API: `versions/compare` returns `pva`; `summary` returns `plan_vs_actual`. Excel `plan-compare.xlsx`: sheets *Actual vs planned* and *Not achieved*.
- Frontend: `components/PlanVsActual.jsx` on the 4W / 4M summary pages and the version comparison.
- Constraint lines: `closed_vs_plan` (closed on − action date), shown on closed activities.
- Test: `NewLookAheadFormat.test_actual_vs_planned_between_two_files`.

## 6.4.0 — December 2026
- `datarules.RULES`: one entry per check (id, kinds, level stop/error/warning, where import/form/both, default, optional SystemSetting field); stored per kind as `import_rules[kind]["checks"]`; `checks()`, `enabled()`; `check_record(on=…, form=…)` gates every check; `catalog()` returns `check_rules` and `levels`; `save_rules(checks)` validates ids and writes the linked SystemSetting fields (`la_require_remarks_action_date`, `la_4m_data_date_check`, `block_no_issue_constraints`, `require_action_dates`). The legacy `date_checks: false` reads as those checks off. `CHECKS` removed.
- New check `action_before_start` (warning, default off). `mandatory_checks` per-constraint remarks/date warnings follow `constraint_remarks_date`.
- System settings: the four check toggles moved to Import & data rules (links remain).
- Projects page: `ProjectCard` (click → Constraints Management, quick actions, details flip), one shared `projectColor` by project id (Layout); `project_stats` adds `cu_4m` and `last_import`.
- Fix: sheet auto-pick keeps the best-header sheet unless another sheet holds more of the project's activities.
- Test: `DataRulesTests.test_each_check_can_be_switched_off`.

## 6.3.0 — December 2026
- **Constraint per action:** `sync_register` key `act|<schedule>|<remarks key>|<constraint>|<remark key>`; `rebuild_per_action` turns 6.1–6.2 keys (`col|…`) into per-action constraints, carrying over lines closed by a person or with the constraint (run by `sync_register` itself and `sync_constraints`). Report totals and the party view count constraints as listed under their actions.
- Wording: “Constraint column(s)” → “Constraint(s)” in the UI, Help, Excel headers, messages and docs; “No constraint selected”.
- Clearance performance page rebuilt: headline, five key figures with change, two charts (CRR vs target, backlog), one ranking table (CRR, closed, open · overdue, released of revenue, overdue trend).
- Projects SSRR and GTE: `initial_data/4_Months_Look_Ahead-SSRR.xlsx`, `…-GTE.xlsx` (sheet *4 Months Look Ahead - GTE*), loaded without the mandatory Remarks + Action Date check (the files lack them); `seed_demo --add-missing` (entrypoint) adds missing initial projects unless an audit entry shows they were deleted.
- Sheet choice: `best_sheet(prefer, required)` returns the candidate sheets; `parse_plan(sheet)`, `import_plan(sheet)`, API field `sheet`; picker in the file check.

## 6.2.1 — December 2026
- Actions report totals add `critical` and `critical_open`; actions add `critical_open`; the `critical=1` filter now selects critical activities (`activity.critical`).
- **Fix:** activities that are not in a master schedule (e.g. the DGI project, loaded from its 4-month look-ahead only) now take their critical flag from the look-ahead's own *Critical* (total float) column — before, they were never flagged critical. Migration `lookahead.0010` re-flags existing activities.
- Constraints Management: Controlled / Uncontrolled / critical counts on each action and constraint, tiles for critical and Controlled · Uncontrolled, columns in *By constraint column*, *Critical activities only* filter. Excel: Controlled, Uncontrolled and Critical on the Actions and Constraints sheets, Critical on the Activities sheet.

## 6.2.0 — December 2026
- Page *Actions report* renamed **Constraints Management** (menu, titles, Excel title); levels Action → Constraint → Activities. *Constraints dashboard* page removed (`ConstraintDash.jsx`); its route opens Constraints Management; a *By constraint column* summary is on the page.
- `report_lines(status)` filters by constraint status (open / closed constraints with all their lines); `line` param filters lines. `line_dict` adds `revenue_v4w/v4m` (current value while open, released value once closed); constraints and actions carry `revenue_*` and `released_*` (actions and totals count each activity once — `_distinct_amounts`); totals add `constraints_closed`, `lines_open`, `lines_closed`.
- Lines table: per-activity **Close** / **Reopen** buttons, Revenue and Released columns; **Close constraint** per constraint.
- Performance: `overall.revenue` / `overall.released`; per party / column `revenue`, `released`, `lines`, `lines_released`; tiles and columns on the page.
- Simulated test data removed (`test_data/`, its test).

## 6.1.0 — December 2026
- **Model:** `Constraint.column`; new `ConstraintLine` (constraint, activity, status, action_date + date_source, identified, closed_on, closed_how source/person/constraint, closed_by, evidence, released_v4w/v4m). Migration `controls.0010` deletes the per-activity look-ahead constraints and gives manual constraints one line per linked activity; `sync_constraints` management command (entrypoint, `--if-needed`) rebuilds them.
- **Sync:** `sync_register` builds one constraint per (schedule, column, remarks key) — `NONE_COL` per activity Remarks when no column is ticked; lines open / close at source / reopen at source; lines closed by a person or with the constraint stay closed. `roll_up` sets status (auto close on the last line, reopen when a line opens), held amounts, required clearance, need date and control.
- **Actions:** `close` (releases all open lines), `close_line` / `reopen_line` (PD, PCM; evidence / reason), `reopen` (lines released by a person or with the constraint that the look-ahead still shows), `link` only for manual constraints.
- **Reports:** `actions_report` three levels (action → constraints → lines) over `report_lines` (filters: column, c, overdue, critical, unassigned, escalated, q on remarks / C-number / activity); `performance` from constraints and lines (`lines_released`, `lines_held`, amounts from lines; *By constraint column*); `kpis` adds `lines`, `by_column`, distinct-activity exposure. Excel: actions (4 sheets), performance, constraints.
- **Frontend:** new `ConstraintLines.jsx` (lines table with release / reopen, close dialog); Actions report rewritten; constraint drawer *Activities* tab with lines; register page replaced by a redirect (`/constraints…` → `/actions…`); menu entry removed; dashboard and performance updated.
- **Tests:** lines, release / close / reopen, sync, three-level report and performance.

## 6.0.0 — December 2026 (major)
- **New look-ahead layout:** `LA_FIELDS` reads “Remarks for <column>” (`r_<key>`) and “Action date for <column>” (`d_<key>`) for each of the eleven constraint columns; header on row 2 from column A (the previous layout still imports). New `Activity.r_<key>` text fields and `PlanLine.columns` (`{key: {remarks, date}}`) — migration `lookahead.0009`. `apply_readiness` stores and clears them with the column; `mandatory_checks` adds a warning (not blocking) for a ticked column without its own remarks or action date. PCM drafts and PD updates clear a column's remarks with its tick.
- **UI:** activity form *Constraints, remarks and action dates* (remarks field per ticked column), activity view, constraint details (table of constraint / remarks / action date), Actions report details, look-ahead Excel (*Remarks for …* / *Action date for …* after each column). Templates `4w` / `4m` in the new layout.
- **First project DGI:** `backend/initial_data/4_Months_Look_Ahead-DG_Infra.xlsx` (P6 update 03-Dec-2026). `seed_demo` creates DGI and imports it through `import_plan` with the mandatory checks on and the data date read from the file; IMR is created only when its files are in `--data` / `IPCM_INITIAL_DATA` (used by the tests).
- **Removed — engineering and procurement:** apps `engineering` and `procurement`, `core.logs`, `core.logversions`, `LogSnapshot`, `SystemSetting.log_constraints`, constraint sources `engineering` / `procurement` and links `deliverables` / `items`, import kinds and templates `eng` / `proc`, their lookup lists (`e_*`, `codes`, `p_*`, `hold`) and data rules, reports `engineering.xlsx`, `procurement.xlsx`, `log-compare.xlsx`, the frontend pages `EngDashboard`, `ProcDashboard`, `LogPage`, the log tabs of *Versions & comparison* and the log figures elsewhere. Migrations `core.0019` and `controls.0009` delete the related rows, drop the `engineering_*` / `procurement_*` tables and their migration records. Audit entries are kept (labelled “retired in 6.0”). The ENG / PROC project roles remain.
- **Tests:** new-format parsing, storage, version lines, API, constraint details, clearing and Excel; the shipped DGI file; data rules rewritten on look-ahead files; retired endpoints answer 404.

## 5.9.0 — December 2026
- **Renamed:** *Constraint removal performance* → **Constraint Clearance Performance** (menu *Clearance performance*, page `ClearancePerformance.jsx`, Excel `IPCM_<code>_constraint_clearance_<date>.xlsx`).
- **Changed — `controls.services.performance`:** `period=week|month`, `at` (selected period, last complete by default), `compare` (any period, the one before by default), `n` (trend length); returns `periods`, `sel`, `cmp`, and per party / action `sel`, `cmp`, `trend` (CRR, due, cleared on time, open, closed, new, overdue per period). A period that has not started is refused.
- **Dashboard:** period type and *Show* / *Compare with* pickers with swap; *At a glance* (CRR gauge, narrative, closed / open / overdue with change); period-comparison table with definitions, change and sparkline per measure; selected / compared periods marked on the charts (`marks` on `TrendLines` and `GroupedBars`); *Improved most* / *Needs attention*; CRR heat map party × period; ranking with both periods side by side; *How it is measured* panel.
- **Excel:** *Summary* (two periods side by side with the difference), *By week* / *By month*, *By responsible party*, *By action*.
- **Tests:** weekly default, any-period comparison, monthly, future period refused, Excel (weekly and monthly).

## 5.8.0 — December 2026
- **Added — log versions:** `core.LogSnapshot` (`core.0017`): the whole engineering / procurement log with status and delay as of the day — taken after every log import (`LogSpec.snapshot`), on request (`POST /api/projects/<id>/log-versions/`, PD / PCM) and once as a starting version for logs imported earlier. `GET …/log-versions/?kind=eng|proc`, `GET …/log-versions/compare/?a=&b=` (`core.logversions.compare`: counts, status movements, delay changes, field-by-field differences).
- **Added — comparison:** per-version *Compare* button with a version picker; comparison page with *Key numbers* (from / to / difference / %), version pickers and swap; plan comparison adds Controlled / Uncontrolled with remarks and action date, activity-status counts. Excel: `GET /api/reports/<id>/plan-compare.xlsx`, `…/log-compare.xlsx`. Page renamed *Versions & comparison* with log tabs.
- **Added — Constraint removal performance:** `GET /api/projects/<id>/controls/performance/` (`controls.services.performance`) — weekly CRR, due, removed on time, new, closed, closed late, net, open, overdue, average age, days to close, days late, amount held / released, for the project, each responsible party and each action, with the previous week and a weekly trend; `SystemSetting.crr_target` (`core.0018`, default 80). Page `RemovalPerformance.jsx`, chart `TrendLines`, Excel `…/performance.xlsx`.
- **Changed — Actions report:** activities open `ConstraintDrawer` in place.
- **Fixed — menu scroll:** `Suspense` moved inside the layout (the shell no longer unmounts while a page loads); the menu's scroll position is kept in session storage and restored; the active item is revealed if hidden.
- **Tests:** performance (CRR, weeks, parties, Excel, target validation), log versions (starting version, keep, compare, permissions, Excel), plan comparison Excel.

## 5.7.0 — December 2026
- **Added — Actions report, tab “Actions by responsible party”** (`?view=party`): parties built from the report data (`byParty` / `subgroup` in `ActionsReport.jsx`) — per party: actions, activities (C / U), overdue, critical, first action date, 4W / 4M amount; expandable to its actions and its activities without remarks, with the same drill-down and details. Sorted by overdue then amount, *Not assigned* last. Bar chart of overdue / not-overdue activities per party. Each party notes that recipients are not mapped to users yet.
- **Added — Excel:** *By responsible party* sheet (party × action, counts, action dates, amounts, activity IDs).
- **Fixed:** `owner_party=Not assigned` filter in `actions_report` matches constraints without a party.

## 5.6.0 — December 2026
- **Added — Actions report:** `GET /api/projects/<id>/controls/actions/` (`controls.services.actions_report`) — register constraints (`source="register"`, control Controlled / Uncontrolled) grouped by the normalised Remarks of their activity (case, spacing and line breaks ignored); one group per action with its children, parties, categories, selected constraints, action-date range, overdue / critical / open / closed counts and 4W / 4M amounts; a separate *without remarks* group. Filters: status (open default / closed / all), control, schedule, responsible party, area, horizon, search. Excel `GET /api/reports/<id>/actions.xlsx` (Actions + Activities sheets).
- **UI:** `pages/project/ActionsReport.jsx` — tiles, top-actions bar chart, amount-by-party donut, expandable action rows, details modal with searchable activity list; menu entry and route `/p/<code>/actions`; Help topic and user-guide section.
- **Fixed:** the constraint register Excel export still referred to the retired “awaiting verification” count (5.5.0) and failed; it now shows the closed count.
- **Tests:** `test_actions_report_groups_controlled_and_uncontrolled_by_remarks`.

## 5.5.0 — December 2026
- **Changed — logs and the constraint register:** `SystemSetting.log_constraints` (default **off**). `sync_engineering` / `sync_procurement` return `{"off": true}` while off; `access.constraint_q()` hides log constraints from the register list, detail, actions, KPIs, Excel report, inbox, alerts and portfolio counts. Turning it on synchronises every project. `meta.controls.types` lists the log types only while on.
- **Changed — constraint status:** `Open` / `Closed` only (`controls.0008`: in progress → open; resolved, cancelled → closed, with a history entry each). Actions `start`, `resolve`, `verify`, `reject` and `cancel` removed; new `close` (PD / PCM, evidence required, clearance date not in the future); `reopen` (PD / PCM, reason). Sources that clear close the constraint automatically. Lifecycle Identify → Register → Assign → Close. Inbox *verify* list, *awaiting verification* alert and `c_verify` removed.
- **Changed — manual constraints:** creating needs ≥ 1 visible activity; unlinking the last activity of a manual constraint is refused.
- **Added — look-ahead import checks** (`lookahead.services.mandatory_checks`, `core.0016`): `la_require_remarks_action_date` (on) — Controlled / Uncontrolled rows need Remarks and Action Date, missing columns block too; `la_4m_data_date_check` (on) — 4-month import needs `data_date`, and every Action Date ≥ data date. Failures are row-level errors plus blocking messages in the file report. The entered data date becomes the 4-month version's data date. `seed_demo` loads files with `enforce=False`.
- **UI:** constraint drawer (Close / Escalate / Reopen), register quick filters and Gantt legend, raise-constraint form (activities required), constraints dashboard, System settings (three switches), Data import (4-month *Data date* field, rule note), Help and user guide.
- **Tests:** controls (logs switch on/off, two states, retired actions, manual activity rule, auto-close and reopen), `LookAheadImportChecks` (remarks / action date, data date, switches).

## 5.4.1 — December 2026
- **Fixed — Docker Compose database sign-in:** the backend now connects with `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` directly (when `DB_HOST` is set) instead of a `DATABASE_URL` built in `docker-compose.yml`, so passwords containing `@ : / # % ? &` work.
- **Added:** `entrypoint.sh` signs in once before `migrate`; on `password authentication failed` it prints why (the volume keeps the values it was first created with) and the two fixes. README → Troubleshooting has the same.

## 5.4.0 — December 2026
- **Fixed — small amounts shown as 0.00 M:** `fmM()` / `mu()` in `utils.js` follow the new scale; in automatic mode the number carries its own K / M (`850.51 K` + `SAR`). New helpers `amt()`, `axisMoney()` (chart axes: 850K, 19.9M), `exact()`, `setMoneyScale()` / `moneyScale()`. Hard-coded `/ 1e6` removed from the readiness bar tooltip and the risk-threshold hints.
- **Added — `SystemSetting.money_scale`** (`auto` default, `K`, `M`, `full`; migration `core.0015`), validated in `PUT /api/settings/`, returned in `meta.settings`, audited in the settings diff; System settings → Currency → *Amounts shown as* with live examples.
- **Backend:** `currency.money_text()` applies the same rule to notifications, alerts and case notes (`money_m()` now calls it).
- **Tests:** `MoneyScaleTests` (formatting rules, validation, meta, audit).

## 5.3.0 — December 2026
- **Added — unified loading kit** `components/Loading.jsx`: `TopProgress` (thin bar under the scope banner, driven by an in-flight request counter in `api.js` — `inflight`; requests with `{ silent: true }` such as bell polling are not counted; shown after 200 ms), `Loading` (animated schedule-bar mark `LoadMark`, label, indeterminate or determinate bar, skeleton rows — replaces the old skeleton-only `Loading` everywhere it is used), `Refreshing` (dims content with an *Updating…* chip while data refetches), `Spinner` (busy buttons), `BusyPanel` (long operations: steps, real upload %, elapsed time), `DownloadChip` (Excel downloads, `downloads` counter in `api.js`).
- **Changed — Data import & quality:** *Check file* / *Import* open a blocking progress window (`busyoverlay` + `BusyPanel`) with upload progress from axios `onUploadProgress`; *Check again* shows a spinner and dims the report.
- **Changed — lists and Gantt:** `DataTable` and `TimeChart` take `loading`; pages pass `isFetching`. `useAllRows` reports `progress` ({done, total}) used by the Gantt loader. Master-schedule Gantt package rows and *Show more* use the spinner. Audit trail: *Verify integrity* spinner, table refresh state.
- **Styles:** `/* Unified loading */` block in `app.css`; reduced-motion respected.

## 5.2.0 — December 2026
- **Changed — sidebar brand:** `brandstack` with the Al-Ayuni card (`al-hero`, full logo, name, blue accent, entrance and glint) above the IPCM mark and name; collapsed rail shows both marks. Sign-in page uses the same order (`login-stack`).
- **Changed — IPCM animation:** firm press of the tile, traced control frame (`ip-frame`), bars slide and lock with a spring (`ip-lock`), stamped check (`ip-stamp`), repeating monitoring scan (`ip-scan`) and pulse; reduced-motion respected.

## 5.1.0 — December 2026
- **Changed — internal names ufuq → ipcm:** `docker-compose.yml` (project `ipcm`, defaults `POSTGRES_DB/USER/PASSWORD=ipcm`, volume `name: ${DB_VOLUME:-ipcm_pgdata}` so an old `ufuq_pgdata` volume can be kept), `.env.example`, `backend/Dockerfile` (user `ipcm`), `render.yaml` (`ipcm-db`, `ipcm-api`, `ipcm-web`), `settings.py` default `DATABASE_URL`, nginx `$ipcm_csp`, `frontend/package.json` (`ipcm-frontend`), browser storage `ipcm.*` (old `ufuq.*` keys migrated once in `api.js`), `IPCM_INITIAL_DATA` (falls back to `UFUQ_INITIAL_DATA`), workbook attribute `ipcm_hidden`. README: *Upgrading from Ufuq*.

## 5.0.1 — December 2026
- **Added — scope banner** (`Layout.jsx` `ScopeBanner`) under the top bar on every page: project code badge, name, business unit, client, role, import lock — or *All projects (N)* with each code; **Change** selector; `topwrap` keeps bar and banner sticky. Fixed colour per project from its code (`projectColor`, FNV-1a), also on the sidebar project box and collapsed rail. `document.title` = `<code or All projects> · <page> — IPCM`. Top-bar breadcrumb simplified (the banner carries the project).

## 5.0.0 — December 2026
- **Changed — product name IPCM** (Integrated Project Controls & Constraint Management), replacing “Ufuq” in the UI, reports, docs and admin; new animated mark `components/IpcmLogo.jsx`; favicon, Apple icon and `public/brand/ipcm-logo*.{svg,png}`; Al-Ayuni co-brand strip in the menu and card on the sign-in page. Internal identifiers (folder, database, storage keys) unchanged.
- **Fixed — project scope:** new `useScope()` / `setScope()` (one store for the URL project and the remembered choice); overview, projects, inbox, notifications, bells, sidebar counts and portfolio Excel pass `?project=`; backend `scoped_projects()` applies it inside the user's accessible projects (`portfolio`, `inbox`, `alerts`, `notifications`, `meta.wbs`, `reports/portfolio.xlsx`). Log filter choices come from the project's own values (`facets`). Switching scope on overview-level pages stays on the page. `meta.wbs` no longer includes projects the user cannot access.
- **Added — audit trail:** (migrations `core.0013`–`0014`) `AuditLog` gains `project_code`, `user_name`, `ip`, `user_agent`, `prev_hash`, `hash` (migration `core.0013`, backfilled); append-only model; project FK `SET_NULL`; `AuditContextMiddleware` captures IP / browser; `audit()` seals entries with a SHA-256 chain; `verify_chain()`; sign-in events from `security.event` written to the trail; new audits for project edits / deletion, team removal, lookup deletion, settings diffs and constraint actions. API `GET /api/audit/`, `POST /api/audit/verify/`, `GET /api/reports/audit.xlsx`; page `/audit`.
- **Added — data quality profile** (`datarules._profile`): `score`, `grade`, `completeness`, `new_values`, `variants`; `excel.unrecognised()` → `unrecognised_columns` with suggestions; shown in the file check, data quality and import history.
- **Security:** `User.must_change_password` (migration `accounts.0004`) + `PasswordChangeRequired` default permission; admin-set passwords are temporary; `seed_demo` has no default password; sign-in hint behind `VITE_SHOW_DEMO_HINT`; `defusedxml` for workbook XML (`requirements.txt`).
- **UI:** type tokens everywhere (`--t-3xl` added; 18 hard-coded sizes replaced); clickable table rows.
- **Docs:** user guide (scope, brand, file check, data quality, audit trail, security, corrected data-rule defaults), in-app help, SECURITY.md, README.
- **Tests:** `apps/core/tests_security.py` (11 tests).

## 4.13.0 — December 2026
- **Added — System settings → Excel imports:** `import_skip_hidden_sheets`, `import_skip_hidden_columns` (default on; migration `core.0012`).
- **Added — `excel.hidden_parts()`:** reads hidden / very hidden sheets and hidden or zero-width columns from the workbook XML at upload (`open_workbook`), since the fast reader does not expose them. `best_sheet()` skips hidden sheets and blanks hidden header cells, so hidden columns are never matched or read; the procurement *Quantity* sheet follows the same rules. Every import goes through `open_workbook` → `best_sheet`, so later file types inherit it.
- **Changed — file check:** shows *Ignored because hidden in the file* (sheets, columns); errors mention hidden sheets that were ignored.
- **Tests:** `DataRulesTests.test_hidden_sheets_and_columns_follow_settings`.

## 4.12.0 — December 2026
- **Fixed — wrong sheet on import:** `parse_plan` took the first sheet with an “Activity ID” header, so a workbook whose first sheet is a raw P6 export failed with “no Readiness Status column”. New `excel.best_sheet()` scores every sheet / header row (first 30 rows) by the number of expected columns matched; used by the master-schedule, look-ahead and log importers. A master-schedule import avoids sheets whose *Readiness Status* column has values.
- **Changed — header matching:** new `excel.hkey()` ignores case, spaces, line breaks, non-breaking spaces, dashes, brackets and other punctuation; the field label is also accepted as a header name. Order and position never matter; duplicate headers are still assigned in file order.
- **Added — clearer messages:** errors name the sheets checked; a look-ahead whose *Readiness Status* column is empty is identified as a master schedule; the file check shows the sheet used and “All N columns found” or each missing column by name.
- **Fixed — data rules:** *Critical* (P6 total float) may be negative.
- **Fixed — P6 dates with “*”** (set by a schedule constraint, e.g. “08-Dec-26*”) are read as dates instead of being reported as invalid.
- **Tests:** `DataRulesTests.test_lookahead_columns_any_order_any_sheet`.

## 4.11.0 — December 2026
- **Added — engineering KPIs** (`engineering/services.py`): submission and approval (code A/B) planned to date vs achieved with variance, achieved %, overdue (on-hold excluded), on time, average slip, planned in the next *due soon* days; client review (planned vs actual review days, open reviews with average / longest wait and count beyond the planned review time, reply-code mix, approval rate); per-group submissions / approvals planned to date.
- **Changed — engineering dashboard:** vs-plan tiles replace the plain submitted / approved tiles; new on-time and approval-rate tiles; under-review tile shows the average wait; new milestone, client-review and by-group tables.
- **Changed — engineering Excel:** new *Planned vs achieved* sheet; *By group* sheet adds planned-to-date columns.
- **Changed — left menu:** ERP number removed from the project scope box.
- **Fixed:** short dashboard tables no longer leave an empty band below them.
- **Tests:** `ControlsFlows.test_engineering_planned_to_date_vs_achieved`.

## 4.10.0 — December 2026
- **Added — procurement KPIs** (`procurement/services.py`): per-milestone total planned, planned to date, achieved, variance, achieved %, overdue, on-time count/%, average slip, planned in the next *due soon* days; cumulative curves (PO, delivery start); cycle times planned vs actual (PQD review, material review, PR→PO, PO→delivery start, delivery start→complete; only non-negative pairs); by lead type; quantity delivered (full / partial) when quantities exist.
- **Changed — procurement dashboard:** new headline figures (PO and delivery vs plan, on-time PO %, overdue), milestone table, two S-curves, cycle-time and lead-type tables; the plain "POs placed" / "delivery started" tiles replaced by the vs-plan tiles.
- **Changed — procurement Excel:** *Milestones* sheet extended; new *Cycle times* and *By lead type* sheets.
- **Tests:** `ControlsFlows.test_procurement_planned_to_date_vs_achieved` checks the KPIs against the items.

## 4.9.0 — December 2026
- **Removed — `backend/apps/core/initial_data/`** (the five IMR Excel files). The repository holds no project data.
- **Changed — `seed_demo`:** sets up lookups, settings, role accounts and an empty IMR project with its team; imports files only with `--data PATH` / `UFUQ_INITIAL_DATA` when all five are present.
- **Changed — tests:** `UfuqFlows`, `PlanningFlows`, `ControlsFlows` run only when `UFUQ_INITIAL_DATA` points at the files (skipped otherwise); `test_form_validation_returns_field_errors` creates its own drawing.
- **Docs:** README, user guide section 14 (import order on an empty system), `render.yaml` comment.

## 4.8.1 — December 2026
- **Changed — sidebar brand:** full logo (`variant="full"`, native 1174 px image) on a 64 px white tile beside *Ufuq* (52 px when collapsed — previously hidden there); brand text wraps instead of running under the collapse button.

## 4.8.0 — December 2026
- **Changed — logo:** `BrandLogo` now shows the supplied logo image (upscaled with EDSR ×4 twice, alpha-matted against the grey background, edges sharpened, colours snapped to brand blue #006FBA and ink #101921) instead of the redrawn vector; entrance and light-sweep animation kept (CSS mask). `components/brandPaths.js` and the SVG assets removed; `src/assets/al-ayuni-logo.png`, `al-ayuni-mark.png`; `public/brand/` PNG 512 / native 1174 / 2048, white JPG, mark, `app-icon-512.png`, `favicon-180.png`; favicon is now `favicon.png`.
- **Added — System settings → Schedules shown:** per-project choice (uses `PATCH projects/{id}/ schedule_view`, audited) with *Set every project to*; saved together with the other settings.

## 4.7.0 — December 2026
- **Added — Al-Ayuni logo:** `components/BrandLogo.jsx` (`variant="full"` / `"mark"`, inline SVG outlines in `components/brandPaths.js`) on the sign-in page, sidebar badge (collapsed rail too) and Help header; favicon and Apple touch icon; theme colour #006FBA.
- **Added — animation:** mountain rise, orbit sweep, names fade up, repeating light sweep on the mountain, small orbit turn on hover; all off under `prefers-reduced-motion`.
- **Added — assets:** `frontend/public/brand/` — `al-ayuni-logo.svg`, `al-ayuni-mark.svg`, `al-ayuni-logo-512/1024/2048.png`, `al-ayuni-mark-512.png`, `favicon-180.png`.
- **Fixed:** Help page crashed (`GanttChartSquare` icon not imported).

## 4.6.1 — December 2026
- **Changed — schedule visibility:** INT / EXT tags and the header chip are always shown (no longer only when a project has External data); *ANY* tag for constraints not tied to a schedule; schedule in the activity, constraint and case headers, the import history (`schedule` on import batches), project cards, overview and Gantt rows; Excel master and look-ahead activity sheets always carry a *Schedule* column. The Schedule filter still appears only when both schedules are shown.

## 4.6.0 — December 2026
- **Added — List / Gantt switch** (`view=gantt` in the page address) on the critical path, look-ahead activity lists, plan version lines, constraint register, engineering log and procurement log; `components/TimeChart.jsx` (grouped rows, zoom, today line, baseline, markers, tooltips; fetches every filtered row, up to 3,000) and `ViewSwitch`. The master schedule uses the same switch.
- **Changed:** critical path rows include `bl_start`; chart tooltips render at document level so they are never clipped.
- **Docs:** user guide section 2 *List or Gantt* (per-page table); in-app Help.

## 4.5.0 — December 2026
- **Added — Gantt view of the master schedule:** `GET projects/{id}/activities/gantt/` (roll-up per work category and work package with the list's filters: start, finish, baseline, counts, critical, budget); `components/Gantt.jsx` with zoom, today line, baseline, tooltips and lazy package loading; *List / Gantt* switch (`view=gantt` in the page address).
- **Docs:** user guide section 8 *List or Gantt*; in-app Help.

## 4.4.0 — December 2026
- **Added — schedules:** `schedule` (`int` / `ext`) on `Activity`, `PlanVersion`, `AcceptanceCase` and `Constraint` (blank for log and manual constraints); unique keys now include the schedule (migrations `core.0011`, `lookahead.0008`, `controls.0007` — existing data is Internal).
- **Added — import:** `schedule` field on plan imports; versions, baseline, window membership, readiness precedence and register sync run per schedule (register key `act|ext|<id>` for External). The master lock applies per schedule.
- **Added — `Project.schedule_view`** (`both` / `int` / `ext`, admin; Projects → Edit) with `access.shown()` / `sched_q()` applied to lists, stats, summaries, critical path, versions, constraints, cases, overview, inbox, alerts and reports; `All projects` uses each project's setting.
- **Added — UI:** Schedule choice on the import page, *Schedules shown* in the project form, header chip, INT / EXT tags and a Schedule filter when both are shown.
- **Docs:** user guide section 4 *Internal and External schedules*, import steps, projects, FAQ; in-app Help.

## 4.3.0 — December 2026
- **Data:** the updated master schedule (sheet *Master*, plus a *P6* sheet that is not read), 4-month and 4-week look-ahead files replace the earlier copies and are loaded from scratch.
- **Added — Work Category / Work Package:** `Activity.wbs_major`, `wbs_sub` and the same on `PlanLine` (migration `lookahead.0007`), read from *Major Wbs* / *Sub-Wbs*; filters `wbs_major`, `wbs_sub` (case-insensitive) on activities and version lines; `meta.wbs`; columns in the master export, the look-ahead *Activities* sheet and the templates.
- **Added — Financial constraint:** `c_fin` / `d_fin`, party *Finance*, between Design & Information and Permits & Regulatory (file order).
- **Changed — master import:** a *Readiness Status* column with no values (the new master sheet) no longer makes the file a look-ahead.
- **Changed — critical path:** `critical-path/?scope=all|4w|4m`; `categories` with `packages`, per-row `category` / `package`, `scopes` counts, `version`. The 4W / 4M scope uses the current version's own Critical, dates and activity status. New page with scope cards, category cards, work-package bars and URL-kept filters.
- **Removed — work-type configuration** (`SystemSetting.work_types`, migration `core.0010`) and its Activity ID prefix logic.

## 4.2.0 — December 2026
- **Added — critical path by work type:** `SystemSetting.work_types` (Activity ID prefix → work type; migration `core.0009`), `work_types` and per-row `work_type` in `critical-path/`, work-type table, filter and System settings editor.
- **Removed — Planning & controls page** and its endpoint `controls/planning/`; `/p/{code}` and `/p/{code}/planning` open the 4-week look-ahead.
- **Changed — wording:** “constraint column(s)” → “constraint(s)”, “ticked” → “selected” on screens and messages; “No constraint column ticked” → “No constraint selected” (migration `controls.0006`); file and P6 explanations removed from pages.
- **Changed — pages trimmed:** overview, look-ahead pages, critical path, constraints dashboard, engineering and procurement dashboards, plan versions, approvals, acceptance, logs. `FilterBar` supports `more` filters.
- **Docs:** user guide, in-app Help, README.

## 4.1.0 — December 2026
- **Data:** the updated *Imam_Muslim_Master_Schedule.xlsx*, *4_Months_Look_Ahead.xlsx* and *4_Weeks_Look_Ahead.xlsx* replace the earlier copies and are loaded from scratch.
- **Changed — master schedule page:** shows only the master file's columns (Activity ID, Activity Name, Budgeted Total Cost, Start, Finish, Critical, Activity Status); Excel export the same.
- **Removed — second “Material (Procurement)” column** (`c_mat2`, `d_mat2`); migration `lookahead.0006` merges it into Material (Procurement).
- **Changed — 4-week / 4-month pages:** list their own activities (current version: editable list with filters and bulk actions; earlier version: the file's lines with filters). The *Uncontrolled works — responsibility, acceptance and action timeline* block is removed and replaced by *Constraint actions by column* and *Critical activities not ready*. The Excel report adds an *Activities* sheet.
- **Changed — critical:** total float ≤ **2 days** (`critical_limit` default 2; migration `core.0008` sets it and re-flags activities). Labelled *Critical float limit* in System settings.
- **Added — data validation:** readiness *No Issue* with ticked constraint columns is counted in the file check, flagged (`data_issue`, filter, tile, alert) and refused in forms (with *Untick all columns*).
- **Added — settings:** `week_start_day`, `same_date_precedence`, `register_scope`, `require_action_dates`, `block_no_issue_constraints`, `lock_master_after_import`. The action-plan week grid settings are no longer shown.
- **Docs:** user guide, in-app Help, CONTROLS.md and README updated.

## 4.0.0 — December 2026
- **Changed — input files.** The Imam Muslim Road project is loaded from three new files: *Imam_Muslim_Master_Schedule.xlsx* (9,589 activities), *4_Months_Look_Ahead.xlsx* (1,265) and *4_Weeks_Look_Ahead.xlsx* (457). The earlier activity register with the P6 weekly spread is no longer read.
- **Added — master schedule import and baseline.** `PlanVersion(kind="ms")`; activity fields `activity_status`, `critical_value`, `in_master`, baseline `bl_budget`, `bl_start`, `bl_finish`, `bl_critical_value`. The first master version is the baseline; the PD can set another (`POST …/versions/{id}/baseline/`).
- **Added — weekly 4-week and monthly 4-month versions.** One version per week / month with revisions (`PlanVersion`, `PlanLine`), current-plan flags `in_4w` / `in_4m`, readiness from the governing version, version list and comparison (`/versions/`, `/versions/compare/`), *Plan versions* page, version choice on the 4W / 4M pages and in the Excel summary.
- **Changed — critical path** from the master schedule *Critical* column with a configurable critical limit (`SystemSetting.critical_limit`, default 0). Removed: `Relationship`, `cpm.py`, CPM fields, the Logic tab and logic import.
- **Added — constraint columns with action dates.** `Activity.c_*` / `d_*` for the eleven columns (the duplicated *Material (Procurement)* header is kept as two columns). The activity form opens an action-date field for each ticked column. The constraint register takes its categories, responsible party and required clearance date (earliest action date) from them.
- **Changed — imports:** master schedule locks for the PCM after import; weekly and monthly look-aheads open to PD and PCM. Data rules for *Master schedule* and *4-week / 4-month look-ahead*; the *merge duplicates* option is removed. New templates for the three files.
- **Removed — fields without a source in the new files:** package, sub-package, road, location, zone, section, S/C, material, engineering, finance, interface, constraint, conclusion and the matching lookup lists.
- **Migrations:** `lookahead.0004`–`0005`, `core.0007`. Activities from before 4.0 keep their readiness; their window values are cleared until the new files are imported.
- **Tests:** planning tests rewritten for versions, baseline, critical column and action dates.

## 3.4.0 — December 2026
- **Removed — 3-month look-ahead:** `Activity.v3m`, `SystemSetting.weeks_3m`, the *3 Months Value* import column, the 3-month menu item, page, tiles, register column and window filter, the planning level, the acceptance horizon and every 3M figure in reports and KPIs. Migration `lookahead.0003` moves 3-month acceptance cases to the 4-month horizon. The look-ahead sheet still lists the first 13 P6 weeks; P6 activities with value only after them are added as 4-month work (`SHEET_WEEKS`).
- **Changed — constraint register:**
  - One constraint per approved Controlled / Uncontrolled activity (`act|<id>`), replacing the Constraint + Action By + Conclusion groups. New fields `categories` (readiness column + item as written) and `required_source` (file / calculated / manual).
  - One constraint per delayed drawing (`eng|<code>`) and per delayed procurement item (`proc|<code>`), with the planned date from the log as the required date. Automatic activity links only through *P6 Referance*.
  - New `link` action to link or unlink activities by hand; synchronisation keeps manual links.
  - Migration `controls.0005` cancels the 3.3 grouped constraints with a note.
- **Changed — constraints dashboard:** by type (Controlled, Uncontrolled, Engineering log, Procurement log, Manual) with overdue counts, average and maximum days overdue and held value; Controlled and Uncontrolled split by readiness area and item; days-overdue buckets; timeline by type; log delays; most overdue list. Register: type tabs, readiness-area / item / link filters, activity or log-line column.
- **Removed — Standard reports** menu item and page. Excel downloads stay on each page; *Portfolio Excel* moved to the overview.
- **Docs:** user guide and in-app guide explain the constraint sources and the confirmed links between the files.
- **Tests:** 29 backend tests updated for the new register.

## 3.3.1 — December 2026
- **Fixed:** the Docker backend build failed at `apt-get install libpq5 netcat-openbsd` on networks without access to the Debian mirrors. The step is removed: `psycopg[binary]` bundles libpq, and the database wait in `entrypoint.sh` is now a Python socket check.
- **Added:** optional proxy build arguments (`HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`) for both images, a README troubleshooting table, and the version is set to 3.3.1.

## 3.3.0 — December 2026
- **Removed all sample data.**
  - Removed: the seven empty projects (SILZ, SRR, GT, MST, DIN, NEOM5, NEOM4), about 50 invented accounts, welcome notifications, the pre-converted JSON copies of the files, constraint owners assigned by the seed, and the ERP number, location and name suffix that were not in the files.
  - The initial load imports the three IMR Excel files through the normal importers and creates one account per role.
- **Import rules:** new error option *Import every row and flag the problems*, now the default. The IMR files contain rows that the old default blocked: 4 drawings with an actual approval before the actual submission, and 11 procurement items with an empty *Item*. They are now imported as delivered and reported in the file report and *Data quality*.
- **Uncontrolled works on the look-ahead pages:** full-screen button (native Fullscreen API, with an overlay fallback; Esc to leave), hand cursor with drag-to-scroll through the weeks, and a sticky responsible-party column.
- **Files:** the root `sample_data/` folder and `backend/apps/core/seed_data/` are replaced by `backend/apps/core/initial_data/`, which holds the three Excel files.
- **Tests:** a second project is created only inside the tests that need one.

## 3.2.0 — December 2026
- **Fixed:** hiding the side menu left empty space on wide screens, because the main area was capped at 1560 px and the guide at 1240 px. The page now always fills the width beside the menu, whether the menu is open or hidden.
- **Changed:** the Planning menu now follows the planning hierarchy from the top down: Master schedule → Critical path (CPM) → 4-month → 3-month → 4-week look-ahead, ending with the Planning & controls roll-up. The icons are consistent (calendar-clock / range / days).

## 3.1.0 — December 2026
- **Fixed:** in value tiles, long values (for example "21.68 M SAR") ran under the icon. The number and unit are now separate tokens, wrap, and the value shrinks before the icon.
- **Changed — icons:** currency-looking icons on value tiles are replaced. 4-weeks → calendar-days, 3-months → calendar-range, 4-months → calendar-clock, totals → Σ, cost-reduction plan → trending-down.
- **Changed — constraint sources:** a constraint must hold look-ahead work.
  - Look-ahead readiness: automatic (unchanged).
  - Engineering log: automatic only for overdue / resubmit drawings whose *P6 Referance* names unfinished look-ahead activities, linked to those activities with their exposure.
  - Procurement log: no automatic registration, because the log has no activity reference. It is raised by hand from the item.
- **Added:** a *Constraint register* section with *Raise a constraint* in the engineering and procurement drawers. The constraint form is pre-filled from the drawing or material.
- **Migration:** `controls.0003` cancels earlier automatic log constraints that held no look-ahead activity, with a note.
- **Tests:** 29 backend tests.

## 3.0.0 — December 2026 · CPM and data alignment
- **Added — Critical Path Method:**
  - new `Relationship` model; CPM fields on activities (early and late dates, total and free float, critical); actual-date flags read from P6 “A” markers
  - logic import from a *Predecessors* column or a *Relationships* sheet (replaces the project's logic; skipped rows reported; loops detected)
  - manual relationships on the activity *Logic (CPM)* tab (PD / PCM; loops refused; audited)
  - forward and backward pass in calendar days from the data date; logic checks
  - CPM page with critical path timeline, float distribution and relationships list
  - register *Total float* column and filters
  - constraints holding critical activities flagged automatically
  - near-critical setting
- **Added — templates:** agreed import templates for the activity register, engineering log and procurement log, using the exact sheet and column names of the project files.
- **Removed:**
  - weekly work plan and PPC (models, API, reports, lookups, settings, inbox items, screens)
  - daily-execution level, system landscape and integration content
  - illustrative SILZ / SRR / GT data, synthetic engineering history and seeded weekly plans
  - the priority-based "critical" flag (critical now means the CPM critical path)
- **Changed:**
  - Planning & controls shows levels 1–4, constraint management and key indicators
  - seed actual-date flags restored from the IMR workbook
  - user guide restructured (data sources, CPM); version shown in the app and `/api/health/`
- Tests: 28 backend tests (CPM, logic import, templates, constraints, flows).

## 2.0 — December 2026 · Integrated project controls
- Restructured around the planning hierarchy (master schedule → 4M → 3M → 4W → weekly work plan → daily), with constraint management across all of them; the project home is now **Planning & controls**.
- New `apps/controls` covering the constraint register:
  - models: Constraint, ConstraintEvent, WeeklyPlan, Commitment
  - lifecycle Identify → Register → Assign → Resolve → Verify → Close, with evidence, verification, send-back, escalation (PD / VP / CEO, notified), cancel and reopen
- Automatic synchronisation from the approved look-ahead readiness, the engineering log and the procurement log, hooked into imports, approvals, PD updates and log edits. Owner-managed fields are never overwritten.
- Constraints dashboard and register:
  - register with quick filters, search across linked activities, drawings and materials, raise-constraint form with an activity picker, detail drawer with linked work and history
  - dashboard with the KPIs, lifecycle, timeline, category and party charts, ageing and exposure
- Weekly work plan: ready-work release rule, PD override with reason, commit, record with reasons for non-completion, close with PPC; PPC trend and reasons charts.
- Management KPIs: look-ahead compliance, PPC, clearance rate, overdue, ageing, work readiness, critical exposure.
- Shown on Planning & controls, the dashboard, the portfolio overview, the bells and My approvals.
- Reports: constraint register, weekly plans & PPC; portfolio report adds constraint and PPC columns.
- Settings: clearance buffer and PPC target. Lookups: constraint category and reasons for non-completion; Action By renames reach constraints.
- Permission matrix extended.
- Seed:
  - registers IMR, SILZ, SRR and GT constraints from their data
  - rebuilds cleared engineering constraints from actual approval dates
  - adds an 8-week illustrative weekly-plan history
- Tests: 5 new API tests (25 in total). User guide restructured into six parts; new docs/CONTROLS.md.

## 1.4 — December 2026
- Currency setting (System settings → Currency): Saudi Riyal (SAR) or US Dollar (USD) with a configurable exchange rate (SAR per 1 USD, default 3.75). Data stays stored in SAR; every screen, chart, KPI, headline, notification, alert and Excel report shows the selected currency, and amounts typed into forms are converted back to SAR. Currency chip in the top bar.
- In-app user guide redesigned: hero with search and print, sticky contents with scroll tracking, numbered section cards, role cards, step lists, callouts, status tables, workflow journeys, FAQ accordion, print-friendly layout.
- `docs/USER_GUIDE.md` rewritten in five parts (getting started, daily work, data, administration, reference) with quick start, role table, field tables, status rules, keyboard tips and a currency section.

## 1.3 — December 2026
- Look-and-feel consistency pass: one typeface and an eight-step type scale (11–24 px) as design tokens; unified weights, control heights (40/32 px), radii, spacing and icon sizes across every page, dialog and form, in both themes.
- Consistent hierarchy: top-bar title, page headline, lead text, KPI tiles, card/section titles, table headers and cells.
- 97 inline styles replaced with utility classes; no off-scale font sizes remain (checked automatically on every page, desktop and phone).
- Polish: even KPI grids, compact team column, aligned banner icons, disclosure arrows, non-squeezing tabs and buttons, 16 px inputs on phones.
- New `docs/DESIGN.md` documents the tokens and the rules for new screens.

## 1.2 — December 2026
- One configurable frontend port (`FRONTEND_PORT`) for Dockerfile, nginx and Compose; API and database not published on the host.
- Import & data rules per file type: duplicates (block / keep first / keep last / merge), rows with errors (stop / skip), required vs optional fields, possible-duplicate detection, date & value checks, enforcement in forms.
- File check before import with duplicates, possible duplicates, errors and warnings by Excel row; CSV download; report stored with each import.
- Data-quality check on stored data (per project and all projects).
- Inline validation, error summaries, warning confirmations and friendly server messages across forms; stricter date and number parsing.
- Seed data: start/finish dates restored for 221 IMR activities.

## 1.1 — December 2026
- Project scope selector with **All projects** (read-only portfolio views; API scope `projects/0/`).
- Collapsible sidebar (icon rail, `Ctrl+B`, remembered per device).
- Redesigned add / edit / detail forms (sectioned, iconised, consistent grids, focus trap, bottom sheets on phones).
- Numbers centred in all table columns.
- Animated KPI tiles (count-up, meters, drill-down), animated interactive charts (tooltips, legend toggles, hover focus, click-to-drill, donuts, area S-curves).
- Lookups & reference data rebuilt (KPIs, area cards, global value search, list navigator, usage bars, add/rename dialogs).
- Security hardening to OWASP Top 10:2025 (see SECURITY.md): lockout, password policy, token rotation + blacklist + logout, in-memory access tokens, idle sign-out, security headers and CSP, upload validation, Excel formula-injection guard, safe error handling with atomic requests, security event logging, upgraded and audited dependencies, hardened containers.
- Fully responsive layout (360 px and up).
- Illustrative demo data for SILZ, SRR and GT.

## 1.0 — December 2026
- First release: look-ahead register, PCM → PD approval, 4W / 3M / 4M summaries, uncontrolled works acceptance, engineering and procurement logs, administration, reports, Docker and Render.
