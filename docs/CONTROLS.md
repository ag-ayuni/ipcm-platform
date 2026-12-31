# Project controls — model and rules (v4.4.0)

IPCM is a stand-alone project controls application. **Its only inputs are Excel files in the agreed structure and
manual entry.** It does not connect to other systems.

| Input | Sheet read (header row with “Activity ID”) | Template (`GET /api/templates/{ms|4w|4m}.xlsx`) |
|---|---|---|
| Master schedule (P6) | first sheet with an “Activity ID” header (*Master*) | `IPCM_Template_Master_Schedule.xlsx` |
| 4-week look-ahead — weekly | *4 Weeks Look Ahead* | `IPCM_Template_4_Weeks_Look_Ahead.xlsx` |
| 4-month look-ahead — monthly | *4 Months Look Ahead* | `IPCM_Template_4_Months_Look_Ahead.xlsx` |

Anything that cannot be derived from these files is entered by hand: readiness drafts and approvals, the action date of
each ticked constraint, the responsible party, constraint ownership, dates and evidence, and acceptance decisions.

## 1. Planning levels and versions

| # | Level | IPCM object |
|---|---|---|
| 1 | Master schedule — baseline | `lookahead.Activity` (schedule fields, `bl_*` baseline fields, `critical_value`, `critical`), `PlanVersion(kind="ms")` |
| 2 | 4-month look-ahead | `PlanVersion(kind="4m")` per month, `Activity.in_4m` / `v4m`, `AcceptanceCase` |
| 3 | 4-week look-ahead | `PlanVersion(kind="4w")` per week, `Activity.in_4w` / `v4w`, readiness |

- **Import** (`POST /api/projects/{id}/imports/` with `kind` = `ms` / `4w` / `4m`, optional `period`, `baseline`, `note`, `preview`):
  every file becomes a `PlanVersion` with one `PlanLine` per row (the file as it was).
- **Data date** = earliest start of the *Not Started* rows. **Period**: 4W = Saturday on or before the data date (or chosen);
  4M = first day of the data date's month (or chosen); master = data date. The same `(kind, period)` again creates the next
  `revision`; earlier revisions get `superseded = true`.
- **Master schedule** updates `name, budget, start, finish, start_actual, finish_actual, activity_status, critical_value, critical`;
  activities no longer listed get `missing = true`, `in_master = false`. The first master version (or `baseline=1`, or
  `POST …/versions/{id}/baseline/` by the PD) copies `bl_budget, bl_start, bl_finish, bl_critical_value`.
- **Look-aheads**: `refresh_windows` sets `in_4w / in_4m` (listed in the newest week / month) and `v4w / v4m` (its Budgeted Total
  Cost there). `apply_readiness` gives each activity `status`, the eleven `c_*` flags, `action_date` and `remarks` from the
  governing version — ordering key `(data_date, plan chosen in SystemSetting.same_date_precedence (default 4W), imported_at)`. An unticked column clears its `d_*` action date.
  Activities only in a look-ahead are created with `in_master = false`.
- **Compare** (`GET …/versions/compare/?a=&b=`): added / removed activities, readiness movements and per-field differences
  (readiness, constraints, start, finish, budget, Critical, activity status, action date).

### Constraints

`CONSTRAINT_COLUMNS` (`apps/lookahead/models.py`) — key, header, responsible party (the discipline the header names in brackets):
`sub` Subcontractor (Procurement) · `mat` Material (Procurement) · `design` Design & Information (Engineering) · `fin` Financial (Finance) · `permits` Permits & Regulatory (Interface) · `site` Site, Space & Access (PM) · `manpower`
Manpower (PM) · `plant` Plant & Equipment (PM) · `hse` HSE · `quality` Quality · `commercial` Contractual & Commercial.
Each has `Activity.c_<key>` (ticked), `Activity.r_<key>` (its remarks) and `Activity.d_<key>` (its action date), read from the “Remarks for <header>” / “Action date for <header>” columns of the 6.0 layout or entered in IPCM. Plan version lines keep them in `PlanLine.columns` (`{key: {remarks, date}}`).

### Data validation

`data_issue = status == "No Issue" and any c_* ticked`. Imports count and flag it (`flag=issue`, alert); forms refuse it when
`SystemSetting.block_no_issue_constraints` (default on). `require_action_dates` (default off) makes every ticked column's
action date mandatory on submit / PD update.

### Settings

`critical_limit` (2) · `near_critical_days` (10) · `week_start_day` (5 = Saturday) · `same_date_precedence` (`4w` / `4m` / `latest`) ·
`register_scope` (`both` / `4w` / `4m`) · `block_no_issue_constraints` (on) · `require_action_dates` (off) · `lock_master_after_import` (on) ·
`clearance_buffer_days` (7).

### Internal and External schedules

Every activity, plan version, acceptance case and look-ahead constraint has `schedule` = `int` (Al-Ayuni) or `ext` (client). Imports, versions,
baseline, readiness precedence and register sync run per schedule. `Project.schedule_view` (`both` / `int` / `ext`) filters every read path
(`access.shown`, `access.sched_q`); manual constraints (blank schedule) always show.

### Work category and work package

`wbs_major` / `wbs_sub` from the *Major Wbs* / *Sub-Wbs* columns (master schedule and look-ahead files). Grouped case-insensitively; the label is the most frequent spelling.

## 2. Critical path

- Source: the master schedule's **Critical** column (`Activity.critical_value`). IPCM does not recalculate it.
- `critical = critical_value ≤ SystemSetting.critical_limit` (critical float limit, default **2 days**). Near-critical: `limit < value ≤ limit + near_critical_days`.
- Changing the limit (System settings) re-flags every project and re-synchronises the constraint register.
- `GET /api/projects/{id}/critical-path/`: counts, Critical-value distribution, critical activities by start month, the
  open critical activities in start order with baseline variance, project finish vs baseline.

## 3. Constraint lifecycle

```
Identify ─► Register ─► Assign ─► Resolve ─► Verify ─► Close
```

| Status | Transitions |
|---|---|
| `open` | `start` → in_progress · `resolve` → resolved · `cancel` |
| `in_progress` | `resolve` (evidence required) → resolved · `cancel` |
| `resolved` | `verify` → closed (PD/PCM) · `reject` → in_progress (note required) |
| `closed` / `cancelled` | `reopen` (note required) |

- `escalate` sets the level: 0 project team, 1 PD, 2 VP of PM, 3 CEO Infra BU. The person at that level is notified.
- An open constraint past `required_by` is overdue and is shown as an issue.

## 4. Where constraints come from

| Source | Key | Linked to | Rule |
|---|---|---|---|
| Look-ahead readiness `Controlled` / `Uncontrolled` of an activity in the current 4W or 4M plan, not completed | `act|<activity_id>` | the activity | automatic, one per activity. `control` = readiness; `categories` = `[{area, item, key, date, remarks}]` from the ticked `c_*` columns (area = the column's party); `category` = first area or “No constraint ticked”; `owner_party` = `party_of(...)` |
| Manual | — | at least one activity | raised by the team |

`required_source`: `action` (earliest `d_*` of the ticked columns), `file` (the Action Date of the sheet),
`calculated` (need date − clearance buffer) or `manual`.

`party_of(checked, action_by)`: the entered responsible party; otherwise the single party the ticked columns name;
“Multiple parties” / “Not assigned”. Used by the constraint register, the 4W/4M action plan and the acceptance cases.

The `link` action (`POST …/constraints/{id}/link/`, PD, PCM, ENG, PROC) links activities by hand; synchronisation only adds
links, so manual links are kept. No link is inferred from similar codes or names.

- **Runs after:** every master / look-ahead import, PD approval or update, and *Synchronise*.
- **Lines that disappear** (activity No Issue, completed or out of the current plans) become
  `resolved` and still need verification; lines that reappear are reopened.
- **Never overwritten:** owner user, forecast, priority after creation, escalation, evidence, manual links and a manually set required date.

## 5. Key indicators (`GET /api/projects/{id}/controls/constraints/stats/`, `/critical-path/`)

| Indicator | Formula |
|---|---|
| Look-ahead compliance | 4-month activities with readiness set ÷ 4-month activities |
| Work readiness | 4-week budget with No Issue and no open constraint ÷ 4-week budget |
| Overdue constraints | open and `required_by < today`, by type (`by_type`) |
| Days overdue | today − `required_by`; average, maximum, buckets 1–7 / 8–30 / 31–60 / 61–90 / > 90 (`overdue_buckets`) |
| Constraints | open Controlled / Uncontrolled constraints per party and ticked column (`areas`) |
| Clearance rate | of non-cancelled constraints with `required_by ≤ today`: closed with `actual_date ≤ required_by` |
| Ageing | mean(today − identified) for open; mean(actual − identified) for closed |
| Critical activities | `critical = true` and not completed |
| Later than baseline | not completed and `finish > bl_finish` |
| Critical constraint exposure | open constraints with `critical`; their 4W / 4M value |

## 6. Permissions

| Action | Roles |
|---|---|
| Import the weekly / monthly look-ahead | PD, PCM |
| Import the master schedule | PD; PCM while unlocked |
| Set the baseline | PD |
| Change the critical limit | System administrator |
| Raise / update constraints, start, resolve | PD, PCM, ENG, PROC, and the accountable owner |
| Assign owner, required date, priority, critical; verify, send back, escalate, cancel, reopen | PD, PCM |
| Read everything | every role on the project; global roles across projects |
