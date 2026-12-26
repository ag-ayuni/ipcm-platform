<div align="center">

# IPCM — User Guide

**Integrated Project Controls & Constraint Management · Al-Ayuni Investment & Contracting (AICC)**

Version 6.13.0 · December 2026

*Master schedule & critical path · weekly 4W and monthly 4M look-ahead versions · Constraints Management · Clearance performance · Approvals*

</div>

---

> [!TIP]
> **New to IPCM?** Read [Quick start](#1-quick-start) and then find your role in [Who does what](#3-who-does-what). Everything else is reference you can come back to.
> The same guide is available inside the application under **Help → User guide**, with search and a *Print / save as PDF* button.

## Contents

| Part | Sections |
|---|---|
| **A · Getting started** | [1 Quick start](#1-quick-start) · [2 Finding your way](#2-finding-your-way) · [3 Who does what](#3-who-does-what) |
| **B · Planning, critical path & constraints** | [4 Data sources, planning levels & versions](#4-data-sources-planning-levels--versions) · [5 Constraint management](#5-constraint-management) · [6 Critical path](#6-critical-path) · [7 Key indicators](#7-key-indicators) |
| **C · Look-ahead & approvals** | [8 Master schedule & activity form](#8-master-schedule--activity-form) · [9 PCM → PD approval](#9-pcm--pd-approval) · [10 4-week and 4-month look-ahead pages](#10-4-week-and-4-month-look-ahead-pages) · [11 Uncontrolled works acceptance](#11-uncontrolled-works-acceptance) |
| **D · Data** | [12 Importing Excel files](#12-importing-excel-files) · [13 Import rules, duplicates & data quality](#13-import-rules-duplicates--data-quality) · [14 Validation & messages](#14-validation--messages) · [15 Excel downloads](#15-excel-downloads) |
| **E · Administration** | [16 Users, projects & lookups](#16-users-projects--lookups) · [17 System settings & currency](#17-system-settings--currency) · [18 Security & sessions](#18-security--sessions) |
| **F · Reference** | [19 Calculation standards](#19-calculation-standards) · [20 Status rules](#20-status-rules) · [21 Keyboard & tips](#21-keyboard--tips) · [22 Questions & answers](#22-questions--answers) |

---

# Part A · Getting started

## 1. Quick start

| Step | What to do | Where |
|:---:|---|---|
| **1** | Sign in with your company e-mail. Tick *Keep me signed in* only on your own device. | Sign-in page |
| **2** | Choose a **project** — or **All projects** — in the *Project scope* box at the top of the menu. **Every page then shows that project only** (or every project you can see). The Al-Ayuni and IPCM logos at the top of the menu take you back to the overview. | Left menu |
| **3** | Open **My approvals** to see everything waiting for you, each with a direct link. | Menu → Portfolio |
| **4** | Open the **4-week look-ahead** to see this week's readiness, constraints and critical activities not ready. | Menu → Planning → **Look-ahead** |
| **5** | Import the **4-week look-ahead every week** and the **4-month look-ahead every month**; enter the remarks and action date of each selected constraint; work your **constraints** and watch the critical path. | Data import & quality · Master schedule · Constraint management · Critical path |

> [!NOTE]
> IPCM shows **approved data** in summaries and reports. Drafts and changes waiting for the Project Director are visible in the register and can be previewed in a summary, but they never change official figures until approved.

## 2. Finding your way

| Element | What it does |
|---|---|
| **Project scope** | One project, or **All projects** — a combined, read-only view with a *Project* column and by-project charts. **The choice applies to every page**: overview, projects, my approvals, notifications, the bells, the audit trail, filter choices, every planning, constraint, engineering, procurement and data page, and — for administrators — *Users & access* (pre-filtered to the project; remove the chip to see everyone) and the *Schedules shown* table in System settings. A pill such as *DGI only* or *All projects (2)* on overview-level pages shows the scope in force. Opening a record takes you to its own project, with your role there. |
| **Selected project banner** | Under the top bar on **every page**: a coloured badge with the project code, the **project name**, business unit, client, your role there and *import locked* if so — or **All projects (N)** with the codes of every project included. Each project keeps its own colour (also on the edge of the *Project scope* box), and the browser tab starts with the project code (e.g. *IMR · 4-week look-ahead — IPCM*). **Change** on the banner switches project from any page. |
| **Brand** | The **Al-Ayuni** logo card at the top of the menu (and of the sign-in page), with **IPCM** — *Integrated Project Controls & Constraint Management* — under it. Both take you to the overview. |
| **Menu** | Portfolio · Planning (**Look-ahead** · **Master schedule**) · Constraint management · Data · Administration (admins, with *Audit trail*) · Governance (*Audit trail* for PDs and PCMs) · Help. Hiding the menu gives its width to the page. Fold it into an icon rail with the panel button next to the logo or **Ctrl + B**; on phones it opens from ☰. |
| **Top bar** | Breadcrumb, page title, **currency chip** (SAR or USD), the three bells and your user menu. |
| **Bells** | 🔴 **Danger** — overdue uncontrolled works, cost-reduction requests. 🟠 **Warning** — approvals waiting, stale cases. 🔔 **Notifications** — your messages; mark one or all as read. |
| **User menu** | Theme (*Horizon* blue or *Desert* teal & sand), My profile (password), User guide, Sign out. |

**Column widths.** In **every table** of IPCM, drag the right edge of a column header to **widen or narrow** that column — the other columns keep their width and the table scrolls sideways when it is wider than the page. With the keyboard: Tab to the edge of a header and use ← / →. **Double-click** an edge to give the table back its automatic widths. Widths are remembered per page and table in your browser.

**Lists and filters.** Every list has search, dropdown filters, column sorting (click a header; click again to reverse) and paging (10–200 rows). Active filters appear as chips — remove one with ×, or press **Clear all filters**. Filters live in the page address, so a bookmarked link reopens the same view.

**List or Gantt.** Lists of dated work have a **List / Gantt** switch on the right of their filters. *List* is the table; *Gantt* draws the same rows — with the same filters — on a time scale. The choice stays in the page address.

| Page | Gantt rows grouped by | Bar | Colour | Markers |
|---|---|---|---|---|
| **Master schedule** | Work category → work package → activity (packages load when opened) | Start → finish | Status (Not Started, In Progress, Completed); red = critical | Baseline (optional), diamond = milestone |
| **Critical path** | Work category → work package → activity | Start → finish | Readiness (Uncontrolled, Controlled, No Issue, not set) | Baseline (optional, whole schedule) |
| **4-week / 4-month look-ahead** — activities | Work category → work package → activity | Start → finish | Readiness; red outline = critical | ◆ action date of each selected constraint (green once passed); baseline (optional) |
| **Plan versions** — an opened version | Work category → work package → activity | Start → finish | Readiness (look-ahead) or status (master) | — |

In every Gantt: **Month / Quarter / Year** zoom, **Expand / Collapse all** (large lists open collapsed), **Today** scrolls to the red dashed today line, **Show baseline** where a baseline exists. Group bars run from the earliest to the latest date of their rows. **Hover** a bar for its details; **click** a row or bar to open the record. Up to 3,000 rows are drawn — narrow the filters for more.

**Charts.** Hover for exact values · click a legend item to hide or show a series · click a bar to drill into that project, constraint or group. KPI tiles with a hover effect open the matching filtered list.

**When IPCM is working.** The same signals are used on every page:

| You see | It means |
|---|---|
| A thin moving line under the project banner | IPCM is talking to the server — loading, saving or filtering. Quick actions do not show it. |
| Three schedule bars filling in, with *Loading…* and a moving bar | A page, list or Gantt chart is loading for the first time. Large Gantt charts count the rows as they arrive, e.g. *1,500 of 5,163 · 29 %*. |
| The list or Gantt fades, with an **Updating…** chip | You changed a filter, a page, the sort or List ↔ Gantt; the current rows stay on screen until the new ones arrive. |
| A window with steps, a progress bar and the elapsed time | **Check file** or **Import** is running: *Uploading the file* (with the real percentage), then finding the sheet and columns, reading rows, checking quality, saving and updating constraints and registers. Keep the page open; the window closes by itself and the report or result appears. |
| A spinning ring in a button | That action — sign in, *Check again*, *Verify integrity*, *Show more* — is running; the button is disabled until it ends. |
| **Preparing your Excel file…** at the bottom right | An Excel download is being built; it starts by itself. |

## 3. Who does what

| Role | Scope | Main responsibilities | Start at |
|---|---|---|---|
| **PCM — Project Controls** | Project | Imports the 4-week look-ahead weekly and the 4-month look-ahead monthly · enters readiness and the action dates of the selected constraints as drafts and submits them · confirms No Issue activities · runs the constraint register (assign, close, reopen) · compares plan versions | My approvals · Master schedule |
| **Project Director (PD)** — one per project | Project | Approves or returns changes · confirms No Issue activities · updates values directly with a reason · submits uncontrolled works for acceptance · answers cost-reduction requests · imports the master schedule and sets the baseline · controls the import lock | My approvals |
| **Planner / Scheduler** | Project | Supports the PCM: imports the 4-week and 4-month look-ahead · drafts readiness and submits it to the PD · raises constraints | Look-ahead |
| **Site / Construction engineer** | Project | Raises and follows site constraints · links the activities a constraint holds | Constraints Management |
| **Engineering coordinator** | Project | Raises and follows design and information constraints · links the activities a constraint holds | Constraints Management |
| **Procurement officer** | Project | Raises and follows subcontractor and material constraints · links the activities a constraint holds | Constraints Management |
| **Project viewer** | Project | Read-only | Overview |
| **VP of Project Management** | Global | Acceptance — step 1: accept or require cost reduction | Uncontrolled acceptance |
| **CEO — Infrastructure BU** | Global | Acceptance — step 2 | Uncontrolled acceptance |
| **Board** | Global | Acceptance — final confirmation | Uncontrolled acceptance |
| **HQ** | Global | Read-only portfolio view | Overview · Reports |
| **Auditor (read-only)** | Global | Reads every project and the audit trail — internal audit and ISO 27001 reviews | Audit trail |
| **System administrator** | Global | Projects, users & teams · lookups · import & data rules · system settings and currency | Administration |

The complete permission matrix is in the application under **Help → Your role** and **Users & access → Roles & permissions**. Every rule is enforced by the server, not only hidden on screen.

### Roles & permissions (role-based access)

> **Where:** Administration → Users & access → tab **Roles & permissions** (administrators)

Each role is a **set of permissions**; IPCM checks the permission, never the role name. The built-in roles follow **separation of duties** — the PCM (or Planner) prepares, the PD approves, executives decide acceptance, administrators administer and do not approve project data — and their permissions are **fixed** so the approval chain always works. The PD, PCM and administrator roles cannot be switched off.

| Permission group | Permissions |
|---|---|
| Look-ahead | Import the 4-week / 4-month look-ahead · import the master schedule while unlocked · control the master schedule (import any time, lock / unlock, baseline) |
| Readiness | Draft and submit readiness · approve or return · change directly with a reason · confirm No Issue · edit version notes |
| Acceptance | Submit uncontrolled works and answer cost reduction · decide step 1 (VP) · step 2 (CEO) · final (Board) |
| Constraints | Raise / update / link / comment · assign, escalate, close, reopen, synchronise · add dropdown values (when allowed) |
| Organisation | See every project · see the audit trail · administer IPCM |

**Add a role.** Press **New role**, enter a short **code** (capitals, e.g. `QS`) and a **name**, choose **Project role** (given per project in *Project teams*) or **Global role** (every project the person sees), optionally **Start from** an existing role to copy its permissions, tick the permissions and **Create role**. Organisation-wide permissions (acceptance decisions, see every project, administer) need a global role. Then give the role to people in **Users** or **Project teams**.

**Change or remove a role.** Open it in the list: custom roles can be renamed, given other permissions or **switched off** (people keep it but lose its permissions); a custom role can be deleted once nobody has it. Built-in roles allow name, description and the e-mail switch. Every change is recorded in the audit trail and the security log, and applies within 30 seconds on every server. Notifications follow duties: e.g. submissions go to whoever may **approve readiness** on the project, acceptance cases to whoever may decide the step.

---

# Part B · Planning, critical path & constraints

## 4. Data sources, planning levels & versions

### Where the data comes from

IPCM is a stand-alone application. **It does not connect to other systems.** All data comes from Excel files in the agreed structure, or is entered by hand:

| Input | How often | Template (Data import & quality → *Template*) | What it provides |
|---|---|---|---|
| **Master schedule** (P6) | When the programme is issued or revised | `IPCM_Template_Master_Schedule.xlsx` — sheet *Master* | **Major Wbs** (work category), **Sub-Wbs** (work package), Activity ID, Activity Name, Budgeted Total Cost, Start, Finish (P6 “A” = actual), **Critical**, Activity Status. The first one imported is the **baseline**. |
| **4-week look-ahead** | **Every week** | `IPCM_Template_4_Weeks_Look_Ahead.xlsx` — sheet *4 Weeks Look Ahead* | The same schedule columns, plus **Readiness Status**, the eleven **constraints** (Subcontractor (Procurement) … Contractual & Commercial, including **Financial**, ticked TRUE/FALSE), each followed by its own **Remarks for …** and **Action date for …** column, then the overall Remarks and Action Date |
| **4-month look-ahead** | **Every month** | `IPCM_Template_4_Months_Look_Ahead.xlsx` — sheet *4 Months Look Ahead* | The same columns for the next 4 months |
| **Manual entry** | Any time | — | Readiness drafts and approvals, the **remarks and action date of each selected constraint**, responsible party, constraints (owner, dates, evidence), acceptance decisions |

**Several look-ahead sheets in one file?** The file check lists every sheet that looks like a look-ahead (with its number of rows) and lets you choose the one with this project's activities; the check runs again on the chosen sheet.

The templates keep the layout of the project files (header on row 2; look-ahead sheets start in column A, the master schedule in column B). **Column order and position do not matter** — each column is found by its header name:

- **Order, capital letters, extra spaces, line breaks and punctuation** in the header are ignored: *Readiness Status*, *READINESS  STATUS*, *readiness status* and a header split over two lines all match. The name itself must be right (e.g. *Readiness Status*, not *Status of Readiness*).
- **The header row** can be anywhere in the first 30 rows, and the columns can start in any column.
- **Hidden sheets and hidden columns are ignored** (default; *System settings → Excel imports*): only what is visible in Excel is read, for every file type. A needed column that is hidden is reported as not found. The file check lists what was ignored.
- **Workbooks with several sheets**: IPCM reads the visible sheet whose header row matches the most expected columns — a raw P6 export, notes or a pivot in other sheets of the same file are ignored, whatever the sheet order. The *File check* shows which sheet was used.
- **File check**: shows **"All N columns found"**, or lists by exact name each column it could not find, so a misspelt header is caught before importing. Required columns (*System settings → Data rules*) that are missing block the import.

> [!NOTE]
> The look-ahead sheets have one **Material (Procurement)** column (the duplicate column of earlier files is merged into it on upgrade).

### Internal and External schedules

A project can hold two sets of work activities, kept fully apart:

| Schedule | What it is | Tag on screen |
|---|---|---|
| **Internal (Al-Ayuni)** | Al-Ayuni's own work activities — the files imported so far | <kbd>INT</kbd> (blue) |
| **External (Client)** | The client's / external work activities of the same project | <kbd>EXT</kbd> (orange) |
| *Not tied to a schedule* | Constraints raised by hand — always shown | <kbd>ANY</kbd> (grey) |

**Where you see it — always, even when the project has only Internal data:**

| Place | What it shows |
|---|---|
| **Header chip** (next to SAR / USD) on every project page | *Internal (Al-Ayuni)*, *External (Client)* or *Internal + External* — what the pages show. *· only* is added when the setting limits it. Hover for the setting and what has been imported. |
| **Rows** | INT / EXT tag next to the Activity ID or number: master schedule (list and Gantt), critical path, 4-week and 4-month look-ahead pages, plan versions and their activities, constraint register (ANY for constraints raised by hand), uncontrolled acceptance cases. |
| **Look-ahead page header and version list** | The schedule of the version shown (*INT + EXT* when both current versions are shown); every version in the list is named Internal or External. |
| **Forms** | Activity, constraint and acceptance case headers name the schedule. |
| **Data import → History** | A *Schedule* column for every master schedule and look-ahead import. |
| **Projects and Overview** | INT / EXT tags for the schedules imported and shown; *Internal only* / *External only* when the setting limits them. |
| **Excel downloads** | A *Schedule* column on the master schedule and look-ahead *Activities* sheets. |

- **Importing:** on *Data import & quality*, the master schedule, 4-week and 4-month look-ahead each have a **Schedule** choice — *Internal (Al-Ayuni)* (default) or *External (Client)*. Use the same templates; the file layout does not change.
- **Kept apart:** each schedule has its own activities (the same Activity ID can exist in both), its own versions (weeks, months, revisions), its own baseline, readiness, constraints with action dates, register entries and acceptance cases. A file never changes the other schedule.
- **What is shown — project setting:** the administrator sets **Schedules shown** per project (*System settings → Schedules shown — Internal / External*, one row per project; also *Projects → Edit*):

| Setting | Every page of the project shows |
|---|---|
| **Internal and External** (default) | Both — tiles and charts add both up; lists get a *Schedule* filter |
| **Internal only** | Only Al-Ayuni's work activities |
| **External only** | Only the client's work activities |

The setting applies to the whole project and to everyone: master schedule, critical path, look-ahead pages, plan versions, Constraints Management and register (constraints raised by hand always show), uncontrolled acceptance, overview, approvals, alerts and Excel downloads. *All projects* follows each project's own setting. The **Schedule** filter appears on the lists once a project shows both schedules.

> [!NOTE]
> With both shown, the look-ahead page header reads *INT + EXT* and adds the current week (or month) of each schedule; the version list names the schedule of every earlier version. The master schedule import lock applies per schedule — the first External master can be imported by the PCM even while the Internal one is locked.

### Planning levels

| Level | Source | In IPCM |
|:---:|---|---|
| **1** Master schedule — baseline reference | Master schedule file | **Master schedule** · **Critical path** |
| **2** 4-month look-ahead | Monthly 4-month file | **4-month look-ahead** · **Uncontrolled acceptance** |
| **3** 4-week look-ahead | Weekly 4-week file | **4-week look-ahead** · **Constraints Management** |

The **Planning** menu has two pages, each with a tab per view, so site teams reach everything in one tap:

| Page | Tabs (each shows its key figure) | Address |
|---|---|---|
| **Look-ahead** | **4-week look-ahead** (value of the next 4 weeks) · **4-month look-ahead** (value and % uncontrolled) · **No Issue confirmation** (confirmed / No Issue activities) · **Uncontrolled acceptance** (open cases) | `/p/<project>/lookahead/4w`, `/4m`, `/no-issue`, `/acceptance` |
| **Master schedule** | **Master schedule** (all activities, List or Gantt) · **Critical path** (critical activities to complete) · **Versions & comparison** | `/p/<project>/schedule/activities`, `/critical-path`, `/versions` |

Opening a project lands on the **Look-ahead** page; each page reopens on the tab you used last. On a phone the tabs scroll sideways. Links in notifications, e-mails and bookmarks to the older addresses open the same view, filters included.

### Versions — one per week, one per month

| Rule | In IPCM |
|---|---|
| Data date | The earliest start of the *Not Started* activities in the file. |
| 4-week version | One per **week**. The week starts on the Saturday on or before the data date, or the week you choose at import. |
| 4-month version | One per **month** — the month of the data date, or the month you choose. |
| Same week / month again | Becomes **revision 2, 3…**. The latest revision is used; earlier revisions stay for reference. |
| Current version | The newest week (4W) and the newest month (4M). Its activities make up the 4-week / 4-month pages, the register's *current plan* filters and the constraint register. |
| Readiness of an activity | Taken from the **newest version that lists it**: the later data date wins; on the same data date the 4-week plan wins over the 4-month plan; then the later import. Importing an older week afterwards does not overwrite a newer one. |
| Schedule data | Name, budget, start, finish, activity status and Critical come from the **master schedule**. Activities found only in a look-ahead are added and marked *not in master*. |
| Baseline | The first master schedule imported. The PD can set another master version as baseline (*Versions & comparison → Set as baseline*); baseline start, finish, budget and Critical are then replaced and variances recalculated. |

### Versions & comparison

> **Where:** Planning → **Master schedule** → tab **Versions & comparison** · tabs *4-week look-ahead*, *4-month look-ahead*, *Master schedule*

Every import is kept as a version. **Open** a plan version to see its activities as they were in the file. To compare, press **Compare** on any version and choose the other one (the previous version is proposed), or tick two versions. The older one is the reference (*From*). On the comparison page you can change either version or swap them, and download the comparison to **Excel** (*Summary* and *Differences* sheets, plus *Actual vs planned* and *Not achieved* for two look-aheads).

| Part of the comparison | 4-week / 4-month look-ahead · master schedule |
|---|---|
| **Key numbers** — From · To · Difference · % (green = better, red = worse) | Activities, budget, critical, not started / in progress / completed; readiness by activities and by value; each constraint ticked; Controlled / Uncontrolled activities, their ticked constraints and how many have their own remarks and action date |
| **Counts** | In both, added, no longer listed, readiness changed, constraints changed, became / no longer critical, dates changed |
| **Movements** | Readiness from → to (e.g. Controlled → No Issue) |
| **Differences** | Every activity, field by field (from → to), filtered by kind of change and field |

The 4-week and 4-month pages also have a version list to show an earlier week or month.

### Actual vs planned

The look-ahead files hold planned dates and the activity status at their data date, so a single file cannot show what was achieved: actual vs planned needs **two files of the same kind** (two 4-week or two 4-month look-aheads, same schedule), the later one with a later data date. It compares what the earlier file planned **between its data date and the later file's data date** with what the later file reports — nothing else is assumed.

| Measure | How it is counted |
|---|---|
| **Planned starts** | Activities *Not Started* in the earlier file whose start falls in the period. **Started** = *In Progress* or *Completed* in the later file (or an actual start, “A”). |
| **Planned finishes** | Activities not *Completed* in the earlier file whose finish falls in the period. **Finished** = *Completed* in the later file (or an actual finish). |
| **Not in the later file** | Planned activities the later file no longer lists — their progress is not known, so they are shown apart and left out of the rates. |
| **Achieved %** | Achieved ÷ (planned − not in the later file), by activities and by budget. |
| **Started ahead of plan** | Planned to start after the period but already started in the later file. |
| **By readiness at planning** | Planned starts and how many started, by the readiness the earlier file gave them (No Issue / Controlled / Uncontrolled) — shows whether activities marked ready really started. |
| **Planned but not achieved** | Each planned start / finish not achieved: planned date, date in the later file, slip in days, readiness and remarks when planned, critical now, value. |

**Where:** the **4-week / 4-month look-ahead** pages (the two latest files of that kind) and every **version comparison** (From → To). The comparison's Excel adds the sheets *Actual vs planned* and *Not achieved*. It appears from the second import of a look-ahead kind; with one file per project it is not shown.

For constraints, planned vs actual is the **action date vs the date closed**: each closed activity in Constraints Management shows how many days before or after its action date it was closed, and Clearance performance measures it as the CRR (cleared on or before the required date).


## 5. Constraint management

> **Who:** everyone (raise and update: PD, PCM, engineering coordinator, procurement officer · close, release activities, reopen, escalate: PD, PCM) · **Where:** Constraint management → **Constraints Management** (search, follow up and close) · **Clearance performance**

Constraints are searched, followed up and closed on one page, **Constraints Management**. The former *Constraint register*, *Constraints dashboard* and *Actions report* pages are replaced by it; old links open it with the same filter.

### Risk, constraint or issue?

| Concept | Meaning | Example | Where it is managed |
|---|---|---|---|
| Risk | Something that **might** happen | Supplier may delay delivery | Outside IPCM |
| **Constraint** | Something **preventing work from being ready** | Required material has not arrived | **IPCM — Constraints Management** |
| Issue | Something that **has already happened** | Supplier missed the delivery date | An open constraint past its required date is shown as an issue and escalated |

### What a constraint is

Constraints are read **directly from the constraint columns of the look-ahead**. A constraint is one of the look-ahead constraints — for example *Subcontractor (Procurement)* — and it holds **every activity** that has it ticked (one **line** per activity). Each activity line carries that constraint's **own remarks** (*Remarks for …*) and **own action date** (*Action date for …*). The general **Remarks** and **Action Date** columns at the end of the sheet are **not used**.

| What the look-ahead row has | Constraints it gives |
|---|---|
| Two constraints ticked, e.g. *Subcontractor* (remark “Sub Contractor to expedite”) and *Material* (remark “Rebar delivery”) | The activity is under **two** constraints, with “Sub Contractor to expedite” on its *Subcontractor* line and “Rebar delivery” on its *Material* line |
| The same constraint on 250 activities, with different remarks | **One** constraint holding 250 activities, each with its own remarks |
| A ticked constraint with no remark of its own | The activity is listed under that constraint with an empty *Remarks for …* (—) |
| *Controlled* / *Uncontrolled* with no constraint ticked | One constraint per schedule, *No constraint selected* |
- **Responsible party:** the party the constraint names (Subcontractor / Material → Procurement, Design → Engineering, Permits → Interface, Site / Manpower / Plant → PM, HSE, Quality, Contractual & Commercial); it can be changed on the constraint.
- **Action date of each activity:** the constraint's own *Action date for …*. When the file leaves it empty, the activity shows *none in the file* (and counts as *without action date*) — no date is assumed.
- **Required clearance of the constraint:** the earliest action date of its open activities.
- **Held amount:** the 4-week / 4-month value of the activities it still holds; **released amount:** the value of the activities released from it.
- **Raised by the team:** a constraint raised by hand (**Raise constraint** on Constraints Management, or from an activity) holds the activities chosen — at least one; more can be linked or unlinked.

### Closing: at once, or activity by activity

| How | What happens | Who |
|---|---|---|
| **Close the constraint** | Every activity it still holds is **released** with its amount; the constraint is **Closed** with the evidence and the clearance date | PD, PCM |
| **Release activities** (tick them → *Release*) | Only those activities are released and their amount is released; the constraint **stays open** while any activity is still held | PD, PCM |
| **Last activity released** | The constraint **closes by itself** on that date | Automatic |
| **Cleared in the look-ahead** (activity set to *No Issue*, constraint unticked, completed or no longer in the current plans) | That activity's line is released by itself; if it was the last one, the constraint closes | Automatic |
| **Reopen** (with a reason) | The constraint and the activities released by a person or with the constraint come back, if the look-ahead still shows them under it | PD, PCM |

- Evidence (a reference, document, approval or inspection) is required to close a constraint or release activities.
- Activities released by a person stay released at every synchronisation; activities cleared in the look-ahead come back by themselves if a later file shows them again.
- Releasing in IPCM does not change the look-ahead file or the activity's readiness — the next file should reflect it.
- **Two statuses only:** **Open** and **Closed**; a constraint cannot be cancelled.
- Every close and reopen is written in the constraint's history and reflected at once on **Constraints Management** and in **Clearance performance**.

Synchronisation runs after every look-ahead import, PD approval and PD update, and on **Synchronise** (Constraints Management, PD / PCM). Owner, forecast, priority, escalation, evidence and a required date set by hand are never overwritten.

### Constraint Clearance Performance

> **Where:** Constraint management → **Clearance performance** · everyone who sees the project (read-only) · also in *All projects*

Answers one question — **are constraints cleared by their required date?** — per **week or month**, the selected period against **any other**, in line with Last Planner® System practice.

**Controls** (bar at the top): **Weekly / Monthly** · **Show** (the period to review; the current one shows *to date*) · **Compare with** (⇄ swaps) · trend length · 4-month or 4-week amounts · the same filters as Constraints Management.

**The page, top to bottom:**

1. **Headline** — one sentence: how many constraints were due and cleared on time (CRR) against the target, how many closed and new, and how many are open and overdue at the end.
2. **Five key figures**, each with its change against the compared period (green = better, red = worse):

| Figure | How it is calculated | Better when |
|---|---|---|
| **CRR — constraint removal rate** | Constraints *due* in the period (required clearance date in it) cleared on or before that date ÷ constraints due. **Target** in System settings (80% by default, the usual Last Planner® aim). | Higher |
| **Constraints closed** | Closed in the period — at once, or with their last activity; the number closed late is shown under it | Higher |
| **Overdue at period end** | Open with the required clearance date passed (out of all still open) | Lower |
| **Released amount** | Revenue amount of the activities closed in the period | Higher |
| **Average days to close** | Identification → closing, for those closed in the period | Lower |

3. **Two charts** — the CRR of each period against the target, and the backlog (open and overdue) at each period end; the selected and compared periods are marked.
4. **Ranking** — *By responsible party* or *By constraint*: CRR (with its change), closed, open · overdue at the end, released amount out of the revenue amount, and the overdue trend. Open a row for its constraints still open and click one for its details.

**Excel:** the full set of measures — *Summary* (the two periods side by side), *By week* / *By month*, *By responsible party* and *By constraint*.

> [!NOTE]
> Periods are rebuilt from each constraint's identification, required clearance and clearance dates, so the history is available from the start. A constraint that was closed and later reopened counts as open since it was identified. Amounts are the current look-ahead values.

### Constraints Management page

> **Where:** Constraint management → **Constraints Management** · everyone who sees the project; closing: PD, PCM · also in *All projects* (read-only)

Two levels, read from the constraint columns of the look-ahead:

| Level | What it is | Shows |
|---|---|---|
| **Constraint** | One of the look-ahead constraints — *Subcontractor (Procurement)*, *Site, Space & Access (PM)* … — plus *No constraint selected* and each constraint *raised by the team*, with its C-number | C-number, constraint, responsible party, open and closed activities with how many are **Controlled**, **Uncontrolled** and **critical**, action dates (earliest → latest, and how many activities have none), status, overdue, **revenue amount**, **released amount**, **Close constraint** |
| **Activities** | The activities the constraint holds | Activity, readiness, the constraint's own **Remarks for …** and **Action date for …** for that activity (columns *Remarks* and *Action Date* — the constraint is named in the row above; the general *Remarks* column of the sheet is never shown), start, status (open, overdue, closed — when, how, by whom, and how many days before or after its action date), **revenue amount**, **released amount**, **Close** / **Reopen** |

- **Expand all** opens every constraint with its activities; **Collapse all** closes them all. ▸ still opens or closes one constraint. The same buttons work in the *By responsible party* tab (they open the party sections too).
- **Revenue amount** = the budgeted total cost of the activities (4-month or 4-week, switch above the tiles); **released amount** = that of the activities closed. In the totals each activity counts once even when it sits under several constraints.
- **Close constraint** closes the constraint and **all its activities together**. **Close** in front of an activity closes that activity only; the constraint closes by itself when its last activity is closed. Several activities can also be ticked and closed at once. Evidence and the clearance date are asked each time.
- The status switch shows **Open constraints** (default — their closed activities stay listed with their released amount), **Closed constraints** or **All**.
- **Tiles:** constraints (open · closed), activities (open · closed), revenue amount, released amount (with the share released), **critical activities** (total and still held — click to show only them), **Controlled · Uncontrolled** activities (click to show the Uncontrolled only), overdue activities with the constraints concerned and the activities without action date (click to filter).
- **Charts:** the constraints by amount held (Controlled / Uncontrolled — click a bar to open that constraint) and the amount held by responsible party.
- **Search** over the constraint, the C-number, the remarks of each activity, the activity ID and name. **Filters:** Controlled / Uncontrolled, constraint, responsible party, overdue activities only, critical activities only, Internal / External. Sort by amount, activities, action date or name.
- The panel icon opens the constraint's details on the same page (history, ownership, escalation, all its activities).
- **Raise constraint** and **Synchronise** are at the top (by role).
- **Excel:** *Constraints*, *By responsible party*, *Activities* (with the *Remarks for …* and *Action date for …* of the constraint for each activity) — with revenue and released amounts and, for closed activities, the days against the action date.

**Tab — By responsible party.** The same list, first sorted by the **responsible party of each constraint**. *Not assigned* is listed last. Each party currently shows *Recipients: not mapped to users yet*.

### Fields

| Field | Meaning |
|---|---|
| ID | C-0001… per project |
| Constraint · description · impact | What blocks the work and the consequence if not cleared |
| Constraint | The look-ahead constraint (each activity shows its own remarks); the title entered for one raised by the team |
| Activities | Every activity it holds, each open or released (date, how, by whom, evidence, amount released) |
| Responsible party · accountable owner | Department (shared *Responsible party* list) and a person on the team (notified) |
| Identified · needed from · required clearance · forecast · actual | Dates; *needed from* = earliest start of the linked work |
| Priority · critical · escalation | Low → Critical; threatens critical-path work or a milestone; project team → PD → VP of PM → CEO |
| Held · released | Value of the activities still held · of those released |
| Required date from | Earliest action date (*Action date for …*) of its open activities · set by hand |
| Status | **Open** or **Closed** |
| Evidence · closed by | Proof of clearance and who closed it (*automatically* when its last activity was cleared) |

> [!TIP]
> Raise a constraint straight from an activity: open the activity → **Constraints** tab → *Raise a constraint for this activity* (it opens Constraints Management with the activity chosen).

## 6. Critical path

> **Who:** everyone · **Where:** Planning → **Master schedule** → tab **Critical path**

The critical path comes from the **Critical** (total float) value of the plan you look at. An activity is **critical** when that value is at or below the critical limit (System settings, 2 days by default). For an activity that no master schedule lists, the flag shown on constraints comes from the look-ahead's own *Critical* column.

**Scope** — the three cards at the top switch the whole page (tiles, charts and list):

| Scope | Activities | Critical, dates and activity status from |
|---|---|---|
| **Whole schedule** | Every activity of the master schedule | The master schedule |
| **4-month look-ahead** | The activities of the current 4-month version | That 4-month file |
| **4-week look-ahead** | The activities of the current 4-week version | That 4-week file |

Readiness and constraints always come from the look-ahead pages (approved values).

| Rule | Standard |
|---|---|
| Critical | *Critical* (total float) **equal to or less than 2 days** — the *critical float limit* in System settings |
| Near-critical | Above the limit by up to the *near-critical range* (default 10 days) |
| Work category · work package | The **Major Wbs** and **Sub-Wbs** columns of the files. Names that differ only in capitals (*ENGINEERING* / *Engineering*) are one category. |
| Finish | Whole schedule: the project finish with its variance to the baseline; a look-ahead: the last finish in that plan |

The page shows:

- **Tiles:** critical to complete, near-critical, not ready (Uncontrolled / Controlled), ready (No Issue) and the finish. Click *not ready* or *ready* to filter the list.
- **Critical activities by work category:** one card per category with the critical count, a readiness bar, near-critical, activities, budget and not ready. Click a card to focus the page on that category.
- **Work packages:** critical (and near-critical) per work package, for all categories or the one chosen. Click a package to filter.
- **Critical activities to complete by start month,** split by readiness, for the current selection.
- **Critical activities** in start-date order with work category and package, status, start → finish (A = actual), variance to the baseline (whole schedule), Critical, readiness, constraints and a timeline bar. Filters: search and readiness; the chosen category and package show as chips. The scope and filters stay in the page address, so a link opens the same view.

> [!NOTE]
> An administrator can change the critical float limit (System settings); every project is re-flagged at once.

A constraint linked to a critical activity is marked **holding critical activities** automatically.

## 7. Key indicators

| Indicator | How IPCM calculates it |
|---|---|
| Look-ahead compliance | 4-month activities with a readiness status ÷ all 4-month activities |
| Work readiness | Budget of the 4-week activities with readiness *No Issue* and no open constraint ÷ 4-week budget |
| Overdue constraints | Open and past the required clearance date, by type |
| Days overdue | Today − required clearance date: average, maximum and buckets |
| Constraint clearance rate | Of constraints whose required date has come, share closed on or before it |
| Constraint ageing | Average days open; average days from identified to cleared |
| Critical activities | Not completed, master schedule *Critical* ≤ the critical limit |
| Later than baseline | Activities not completed whose finish is after the baseline finish |
| Critical constraint exposure | Open constraints holding critical activities and the 4-week budget they hold |

They appear on **Constraints Management**, the **Critical path** page, the **portfolio overview** and in the Excel reports.

---

# Part C · Look-ahead & approvals

## 8. Master schedule & activity form

> **Who:** everyone · **Where:** Planning → **Master schedule** → tab **Master schedule**

The master schedule is the **reference list of every activity** of the project. It shows the columns of the master schedule only. **Work Category** and **Work Package** are the file's *Major Wbs* and *Sub-Wbs* columns:

| Work Category | Work Package | Activity ID | Activity Name | Budgeted Total Cost | Start | Finish | Critical | Activity Status |
|---|---|---|---|---|---|---|---|---|

- Dates marked **A** are actual dates. The *Critical* value is red when critical (≤ 2 days) and amber when near-critical.
- Tiles: activities and budget, Completed, In Progress, Not Started, critical. Two views — **List** and **Gantt** (below). Filters: search, work category, work package (follows the category), activity status, critical / near-critical / below 0. The **Excel** button exports the same nine columns.
- Click a row to open the activity (schedule data, baseline, look-ahead status and its plan versions).

### List or Gantt

The **List / Gantt** switch on the right of the filters changes how the activities are shown (the same switch is on every list of dated work — see [section 2](#2-finding-your-way)). The filters (search, schedule, work category, work package, activity status, critical) apply to both; the choice stays in the page address.

| View | What it shows |
|---|---|
| **List** | The table above — sortable columns, 25–200 rows per page, Excel. |
| **Gantt** | A time chart grouped by **work category → work package → activity**. |

In the Gantt:
- **Category and package bars** run from the earliest start to the latest finish of their activities; the green part is the share of activities completed. The row shows the number of activities and how many are critical. Click a row (or its bar) to open it.
- **Activity bars**: light blue *Not Started*, blue *In Progress*, green *Completed*, red *critical*. An activity with the same start and finish is a diamond. Activities load when you open their package, 200 at a time (*Show more*).
- **Zoom**: *Month*, *Quarter* or *Year*. **Today** scrolls to the red dashed today line. **Show baseline** adds a grey bar under each bar with the baseline dates.
- **Hover** a bar for its dates (A = actual), status, Critical, budget and baseline; **click** an activity to open its form.

Readiness, constraints and action dates are worked on the **4-month and 4-week look-ahead pages** ([section 10](#10-4-week-and-4-month-look-ahead-pages)), which list their own activities.

### Activity form — readiness and constraints

| Field group | Fields | Changed by |
|---|---|---|
| **Master schedule** 🔒 | Budget, start, finish, activity status, Critical; baseline and finish variance | Master schedule import — or the PD, with a reason |
| **Readiness** | Readiness status, responsible party | Look-ahead import · PCM (draft) · PD (direct) |
| **Constraints, remarks & action dates** | The eleven constraints, each with its own **remarks** and **action date** (the general Remarks / Action Date of the file are not used) | Look-ahead import (ticks) · PCM (draft) · PD (direct) |

The eleven constraints: Subcontractor (Procurement), Material (Procurement), Design & Information (Engineering), **Financial** (party: Finance), Permits & Regulatory (Interface), Site, Space & Access (PM), Manpower (PM), Plant & Equipment (PM), HSE, Quality, Contractual & Commercial.

1. Open an activity from a look-ahead page → **Constraints, remarks and action dates**. The constraints of the latest look-ahead are already selected, with their remarks and action dates from the file.
2. Select a constraint — its **Action date** and **Remarks** fields open next to it. Selecting *Contractual & Commercial* and *Subcontractor (Procurement)* gives two action dates and two remarks.
3. Clearing a constraint removes its remarks and action date. The **earliest** action date becomes the constraint's required clearance date.
4. A new import replaces the remarks and action date of a constraint with those in the file when the file has these columns; otherwise they are kept as long as the constraint stays selected.

| Readiness status | Meaning |
|---|---|
| 🟢 **No Issue** | Ready to proceed — **no constraint may be selected**. |
| 🟠 **Controlled** | A constraint the site team removes itself. |
| 🔴 **Uncontrolled** | Held by an outside party. Must go through [acceptance](#11-uncontrolled-works-acceptance). |

### Data validation issue — No Issue with selected constraints

An activity whose readiness is **No Issue** must have **no** constraint selected.
- **Imports:** the file check counts such rows; they are imported and marked **data issue** (red badge in the activity list, filter *Data validation issue*, tile on the look-ahead page, alert in the bells).
- **Forms:** saving or submitting No Issue with a selected constraint is refused, with the message *Data validation issue: readiness is No Issue but constraints are selected*. The form shows a red banner and, for the PCM, an **Clear all constraints** button.
- An administrator can relax the form rule (Import & data rules → Checks → *Refuse No Issue while a constraint is ticked*); files are always flagged.

### No Issue confirmation

> **Where:** Planning → **Look-ahead** → tab **No Issue confirmation** (open to everyone on the project; only the PD and the PCM confirm). The tab shows *confirmed / No Issue activities* at a glance.

Every activity whose readiness is **No Issue** has a confirmation status:

| Status | Meaning |
|---|---|
| **Not Confirmed** | The default — the readiness says No Issue, and the PD or PCM has not confirmed it yet |
| **Confirmed** | The Project Director or a PCM of the project confirmed it; the name and date are kept, and the audit trail records *No Issue confirmed* |

**How to confirm**
- **One activity:** open it — the *No Issue confirmation* section of the activity form has a **Confirm No Issue** button.
- **Several:** tick the rows on the *No Issue confirmation* page and press **Confirm selected**. On the 4-week / 4-month look-ahead pages, select rows and press **Confirm No Issue** in the selection bar (other readiness values in the selection are skipped).
- **All at once:** with no row selected, **Confirm all Not Confirmed matching the filters** confirms every Not Confirmed activity that matches the page filters (for example the current 4-week look-ahead, or one work category), after a confirmation question.

**When it goes back to Not Confirmed.** Confirmation belongs to the No Issue readiness. If the readiness changes — by a new look-ahead file, a PCM change approved by the PD or a PD update — the confirmation is cleared; if the activity becomes No Issue again later, it starts **Not Confirmed**. A new look-ahead that keeps the activity at No Issue keeps its confirmation.

**Where the figures appear**

| Page | What it shows |
|---|---|
| **Look-ahead → No Issue confirmation** | No Issue activities · Confirmed · Not Confirmed · % confirmed (click a tile to filter); filters *Confirmed or not*, look-ahead, schedule, critical, work category |
| **4-week / 4-month look-ahead** | Tile *No Issue confirmed — X / Y*, with the value not yet confirmed; column and filter *No Issue confirmation* in the activity list |
| **Overview** | Tile *No Issue activities confirmed* for the projects in scope, and a *No Issue confirmed* column per project |
| **My approvals** | For the PD and PCM: the number of No Issue activities Not Confirmed in each project, with a link to confirm them |

## 9. PCM → PD approval

```
Imported (master · look-ahead) ──► PCM drafts ──► PD approval ──► In summaries
                          ▲               │
                          └── returned ───┘
```

**PCM**

1. Open an activity (or tick several rows and use the bulk bar) and change the readiness status, the selected constraints with their remarks and action dates, or the responsible party. **Save draft** keeps your proposal; approved values stay unchanged.
2. **Save & submit to PD.** Required readiness fields are checked first — if one is missing, your draft is kept and the message lists what to complete. The PD is notified.
3. If the PD **returns** it, the reason appears on the activity and in My approvals. Correct and resubmit. **Discard draft** removes your pending changes.

**Project Director**

1. Open **My approvals**, or filter the register by *Awaiting PD*.
2. The activity shows **Approved** and **Proposed by PCM** side by side.
3. **Approve** — values move into the summaries immediately — or **Return to PCM** with a reason.
4. **Director update** (tab) changes any field, including locked master schedule values. A reason is required and the change applies at once.

> [!NOTE]
> Every draft, submission, approval, return and direct update is kept in the activity **History** with user, role, time, old and new values.

## 10. 4-week and 4-month look-ahead pages

> **Who:** everyone (edit: PCM, PD) · **Where:** Planning → **Look-ahead** → tab **4-week** or **4-month look-ahead**

Each page shows **one look-ahead version** — the current week / month, or an earlier one chosen in the version list — and then **its own activities**.

| Block | What it shows |
|---|---|
| **Header** | Period, activities, budget and data date; version list, *Compare versions*, Excel. |
| **Tiles** | No Issue, Controlled, Uncontrolled (activities, budget and share) and critical with how many are not ready — click a tile to filter the activity list. A **data validation issues** tile appears when there are any. |
| **Readiness** | Donut by activities, bar by budget. |
| **Actual vs planned** | From the second file of this kind: the previous file's planned starts and finishes up to this file's data date against what this file reports — see [Actual vs planned](#actual-vs-planned). |
| **Budget by start week / month** | Budget by the week or month the activities start, split by readiness. |
| **Constraints** | Per constraint: activities, Controlled, Uncontrolled, critical, no action date, action date passed and next action date. Click a constraint to list its activities. |
| **Critical activities not ready** | Critical (≤ 2 days) with readiness Controlled, Uncontrolled or not set, with their constraints and earliest action date. |
| **Activities** | **Current version:** the working list — Activity ID, name, readiness, constraints with action dates, activity status, start, finish, Critical, budget, responsible party, approval (and acceptance on the 4-month page). Tiles: need readiness input, constraints without an action date, drafts / awaiting PD. Main filters: readiness, constraint, critical, *Needs action*; **More filters**: activity status, responsible party, approval. Bulk approve / return / submit. **Earlier version:** the activities of that version with readiness and constraint filters. |

The Excel report holds the summary sheet and an **Activities** sheet with every activity, its readiness, each constraint with its action date, remarks and a *data issue* column.

## 11. Uncontrolled works acceptance

> **Where:** Planning → **Look-ahead** → tab **Uncontrolled acceptance**

```
PD submits ──► VP of PM ──► CEO Infra BU ──► Board ──► Accepted
                  │              │             │
                  └──── cost reduction ────────┘   (PD answers; the case returns to the same approver)
```

1. **PD submits.** Choose the horizon (4W / 4M). IPCM lists the uncontrolled activities of the current plan not yet in a case, grouped by responsible party (as defined in section 5). **Submit to VP** creates one case per party with a suggested risk level.
2. **VP of Project Management** sets the risk and either **accepts as is** (forward to the CEO) or marks it **not acceptable — require cost reduction** (comment required, target optional).
3. **PD responds** with the measures — value engineering, resequencing, scope, recovery from the responsible party — and the saving achieved.
4. **CEO — Infrastructure BU** decides the same way; the **Board** gives the final confirmation.

**Value to accept = submitted value − agreed savings.** Savings and targets cannot be negative or exceed the case value. Cases idle longer than the *stale case* setting raise an amber bell.

# Part D · Data

## 12. Importing Excel files

> **Who:** PD, PCM · **Where:** Data → Data import & quality

**4-week look-ahead (every week) and 4-month look-ahead (every month)**
1. Choose **4-week look-ahead** or **4-month look-ahead**, the .xlsx file (up to 20 MB) and the **Schedule**: *Internal (Al-Ayuni)* or *External (Client)* ([section 4](#internal-and-external-schedules)). Columns are matched by **header name**.
2. **4-week:** leave *Week starting* empty to use the file's data date, or choose the week. **4-month:** enter the **Data date** (required while the check below is on — it becomes the version's data date) and, if needed, the *Month* (otherwise the month of the data date). Add a note if useful.
3. Press **Check file**. Nothing is saved yet. You see the version that will be created (or the revision number, if that week / month was already imported), the data date, activities, budget, readiness split, selected constraints, activities not in the master schedule and the **file check**.
4. Press **Import as …**. The version appears in *Plan versions*; readiness, the current-plan pages and the constraint register update at once.

> [!IMPORTANT]
> **Look-ahead checks that stop the import (Import & data rules → Checks).** If any row fails, **nothing is imported**; the file check names each row and field to correct. Both read each constraint's **own** columns — the general Remarks / Action Date are not read.
>
> | Check | Applies to | Rule | Default |
> |---|---|---|---|
> | Remarks and action date of each constraint | 4-week and 4-month look-ahead | Every constraint ticked on a **Controlled** or **Uncontrolled** activity has its own **Remarks for …** and **Action date for …**. When off, the gaps are listed as warnings. | Off |
> | Data date | 4-month look-ahead | The **data date** is entered on the import screen, and **every *Action date for …* is on or after it** (equal is allowed). | On |
>
> An administrator switches each check on or off. The initial load of a project from its own files on the server (`seed_demo`) takes the files as they are.

**Master schedule**
1. Choose **Master schedule**, the file and the **Schedule** (Internal or External). Tick **Set as the baseline** if this programme replaces the baseline (the first master schedule is always the baseline).
2. **Check file**, then import. Every activity's name, budget, dates, activity status and Critical are updated; activities no longer listed are flagged *not in the latest master*. Readiness is not changed.

> [!NOTE]
> The **master schedule** import locks for the PCM afterwards (per schedule — a first External master is always allowed); the PD can re-import or **unlock** it. The weekly and monthly look-aheads are always open to the PD and PCM. Every import is listed under **History** with its report.

> [!IMPORTANT]
> **First start.** A new installation has three projects with their teams and their **4-month look-ahead** already imported: **Diriyah Gate Phase II Infrastructure Package 1 (DGI)** (P6 update of 3 December 2026), **SSRR** and **GTE** (named after their files — rename them in *Projects*). An existing installation gets SSRR and GTE added on its next start, unless an administrator deleted them. Further files are imported in this order:
>
> 1. **Master schedule** — as PD (becomes the baseline; choose *Internal* or *External* schedule).
> 2. **4-month look-ahead** — enter the data date; pick the month.
> 3. **4-week look-ahead** — pick the week.
>
> Constraints Management, the critical path, dashboards and alerts fill in from these imports.

## 13. Import rules, duplicates & data quality

### Rules — *Administration → Import & data rules*

One tab per file type: master schedule and 4-week / 4-month look-ahead.

| Setting | Options |
|---|---|
| **Duplicates** — the same Activity ID / Tracker Code / Material Code more than once in a file | **Not allowed** — the import stops and lists them · **Allowed — keep the first** · **Allowed — keep the last** (latest wins) |
| **Possible duplicates** | Different codes with the same content — same activity name and dates — in the file and against stored records. Always warnings. |
| **Rows with errors** | **Import & flag** — imported as in the file (listed in the report and under Data quality) · **Stop the import** until corrected · **Skip those rows** and import the valid ones |
| **Required fields** | A switch per field. Key fields and the activity name are always required. A required field must exist as a column and be filled on every row. |
| **Enforce in forms** | Apply the same required fields in add / edit screens (look-ahead: when the PCM submits) |
| **Checks** | A switch per check — see the table below. **All on** switches every check on; **Recommended** restores the defaults. |

**Defaults:** duplicates not allowed · rows with errors imported and flagged · every check on except the two marked *off*.

#### Checks

Each check can be switched on or off. It applies to the file import, to the add / edit forms, or both (shown next to the check).

| Check | Effect | Applies to | Default |
|---|---|---|---|
| Remarks and action date for every constraint ticked on a Controlled or Uncontrolled activity (look-ahead) | Stops the import | Import | Off |
| 4-month look-ahead: data date, and every constraint action date on or after it | Stops the import | Import | On |
| Readable dates and numbers — when off, an unreadable cell is read as empty | Error | Import | On |
| Dates between 2000 and 2100 | Error | Import & forms | On |
| Finish not before Start | Error | Import & forms | On |
| No negative amounts | Error | Import & forms | On |
| Refuse No Issue while a constraint is ticked (look-ahead form) | Error | Forms | On |
| Action date for every ticked constraint (look-ahead form) | Error | Forms | Off |
| Known activity status | Warning | Import & forms | On |
| Actual dates consistent with the activity status (master schedule) | Warning | Import & forms | On |
| Same activity under two codes (possible duplicates) | Warning | Import | On |
| Known readiness status (look-ahead) | Warning | Import & forms | On |
| No constraint ticked on a No Issue activity (look-ahead file) | Warning | Import | On |
| Each ticked constraint has its own remarks and action date (when the check above is off) | Warning | Import | On |
| Constraint action date not after the activity Start (activities not started) | Warning | Import & forms | Off |

*Errors* follow the **Rows with errors** choice at import and refuse the save in forms; *warnings* are listed in the file check and under Data quality but never stop anything. The file check shows how many checks are on. Required — master schedule: Activity ID, name, budgeted total cost, critical, activity status · look-ahead: Activity ID, name, start, finish, readiness status.

### File check

After **Check file**, IPCM shows, before anything is saved:

| Part | What it tells you |
|---|---|
| **Sheet and columns** | The sheet read, **All N columns found** or each expected column not found (by its exact name), **columns not used by IPCM** with a *did you mean …?* suggestion for misspelt headers (e.g. *Readines Status → Readiness Status*), and sheets / columns ignored because hidden. |
| **Quality score** | 0–100: the share of rows with no error and no duplicate (at most 40 when a required column is missing). *Excellent* ≥ 95 · *Good* ≥ 85 · *Needs attention* ≥ 70 · *Poor* below. |
| **Tiles** | rows checked · rows to import · duplicate codes · possible duplicates · rows with errors · rows with warnings. Click a tile or tab to list them with the **Excel row**, code, field and what to fix; search or **Download report (CSV)**. |
| **Column completeness and agreed values** (fold-out) | The share of rows with a value in every column (required ones in bold); values **not in the agreed lists** (*Administration → Lookups*) — check the spelling, they are added on import; and the **same value written in different ways** (e.g. *Roads* / *ROADS*) — use one spelling. |

When the rules block a file, a red panel explains why and the import button is disabled. The **import history** keeps each import's report and shows its quality score.

### Data quality

**Data import & quality → Data quality** runs the same checks — including the score, completeness and agreed-value checks — on the records already stored, for the project in scope or for all projects. Click a code to open it in its list.

**Keeping data quality high — the agreed formats**

1. Download the **Template** from the import page and keep its column names; order does not matter, names do.
2. Fix everything the *File check* lists as an **error** in the source file and re-check before importing; review **warnings**.
3. Keep list values (systems, disciplines, categories, codes) to the agreed spellings in *Lookups*; the variants panel shows where they drift.
4. Watch the **quality score** in the import history week by week — it should stay *Excellent*.

## 14. Validation & messages

| You see | Meaning | What to do |
|---|---|---|
| Red **\*** next to a label | Required field | Fill it in |
| Red border and message under a field | The value cannot be saved | Correct it — the message disappears as you type |
| Red summary at the top of a form | All problems in the form | Click an item to jump to the field |
| Amber dialog *Save with these warnings?* | Unusual but allowed values | **Review** to go back, or **Save anyway** |
| Message at the bottom of the screen | Result of an action | Errors stay longer; dismiss with × |

### Confirmations and notifications

Every action tells you what happened.

**Before** an action that changes approved data or sends work to someone else, IPCM asks you to confirm and says what will happen and who will be told:

| Action | Confirmation asks |
|---|---|
| Approve (one activity or a selection) | *Approve the changes…?* — the proposed values become approved and the PCM is notified |
| Return to PCM | A **reason is required**; *Return to PCM* without one shows *Please give a reason…* |
| Submit a selection to the PD | *Submit N activities to the PD?* |
| Discard a draft | *Discard your draft?* — the approved values stay as they are |
| Confirm No Issue (one, selected, or all matching) | *Confirm … as No Issue?* |
| Acceptance decisions — accept and forward, final acceptance, require cost reduction, send a cost-reduction plan | The decision, the next step and who is notified |
| Delete a project, a lookup value; remove a team member; set a baseline; unlock imports; submit acceptance cases | What is removed or replaced |

**After** the action, a notification appears at the bottom of the screen with a title and a plain explanation:

| Colour | Title examples | Meaning |
|---|---|---|
| Green ✓ | *Approved*, *Sent for approval*, *Returned to the PCM*, *No Issue confirmed*, *Constraint closed*, *Excel file ready* | Done — the message says what changed and who was notified |
| Amber ⚠ | *Nothing changed*, *Import complete* (with rows skipped) | Done in part — some records were left as they were, and why |
| Red ! | *Not completed*, *Decision not sent*, *Could not load this information*, *Excel file not downloaded* | Nothing was changed — the message gives the reason and what to do |

Error messages are written for people, not systems: for example *Your role does not allow this action*, *This record no longer exists — it may have been removed by someone else. Refresh the page*, *We couldn't reach the server. Check your connection and try again*, or *Something went wrong on the server — nothing was changed*. A thin bar along the bottom of each notification shows how long it stays (5 s for success, 8 s for warnings, 10 s for errors); close it any time with ×. Signing out shows *You have signed out securely* on the sign-in page.

**Checks applied everywhere:** dates must be real calendar dates between 2000 and 2100 · actual dates cannot be in the future · finish cannot precede start · actual approval cannot precede actual submission · delivery complete cannot precede delivery start · amounts and quantities cannot be negative · acceptance savings cannot exceed the case value.

## 15. Excel downloads

> **Where:** the **Excel** button on each page (the *Standard reports* page was removed in 3.4)

| Download | Where | Content |
|---|---|---|
| Portfolio summary | Portfolio overview → *Portfolio Excel* | All your projects: values, uncontrolled share, approvals, cases, constraints |
| Master schedule | Master schedule | Every activity with the nine master columns: Work Category, Work Package, Activity ID, Activity Name, Budgeted Total Cost, Start, Finish, Critical, Activity Status |
| 4W / 4M look-ahead | Each look-ahead page (current or chosen version) | Summary (readiness, constraints, critical not ready) and an Activities sheet with readiness, each constraint's action date and data issues |
| Acceptance cases | Uncontrolled acceptance | Cases, decisions, savings and activities |
| Constraints Management | Constraints Management (Excel) | *Constraints*, *By responsible party* and *Activities* — remarks, activities open / closed, owner, dates, days overdue, closing against the action date, status, held and released amounts |

Reports use approved values at the moment of download, in the **display currency** — amount column headers state SAR or USD.

---

# Part E · Administration

## 16. Users, projects & lookups

| Page | What you can do |
|---|---|
| **Projects** | One colour-coded card per project: the project’s colour (also used in the scope banner and sidebar), code, name, latest look-ahead, a readiness bar of the 4-month value and three figures — open constraints, overdue, 4-month value. **Click a card** to open its Constraints Management; hover for **4-month**, **Import** and **Constraints**; **ⓘ** shows the details (business unit, ERP, client, location, PD, PCM, team, schedules, activities). Administrators also: create a project (code and name required; ERP number, business unit, client, location; the **PD and PCM are optional** — a card without them shows *not assigned yet* with **Assign**, which opens the team panel) · set **Schedules shown** (Internal and External · Internal only · External only) · edit · archive · delete · manage the team. Assigning a new PD moves the previous PD to viewer. |
| **Users & access → Users** | Search and filter users; create users (initial password of 10+ characters); set the global role and project memberships; reset passwords; **unlock** accounts locked after failed sign-ins; deactivate. Resetting or deactivating signs the person out everywhere. |
| **Users & access → Project teams** | Each project’s team by role, highlighting projects without a PD or PCM. |
| **Users & access → Roles & permissions** | The permission matrix. |
| **Lookups & reference data** | One shared catalogue for all projects: find a value in any list · add many values at once · describe · reorder · deactivate · rename (updates every record) or rename onto an existing value to **merge** duplicates · delete unused values. Lists that drive calculations are fixed. |
| **Import & data rules** | See [section 13](#13-import-rules-duplicates--data-quality). |

## 17. System settings & currency

> **Where:** Administration → System settings

### E-mail notifications (SMTP)

> **Where:** Administration → System settings → **E-mail notifications** (bottom of the page; administrators only)

IPCM can send an **e-mail copy of its notifications** (submissions, approvals, returns, acceptance decisions, escalations, assignments) to the roles you choose. Prepare and test the mail server first; nothing is sent until **Send e-mails** is ticked and saved.

| Setting | What to enter |
|---|---|
| **SMTP server** | The mail server name only, e.g. `smtp.office365.com` — the **Microsoft 365** and **Google Workspace** buttons fill server, port and security |
| **Port** · **Security** | **587 + STARTTLS** (most servers, Microsoft 365), **465 + SSL/TLS**, or **25 + None** for an internal relay only |
| **User name** · **Password** | The account IPCM signs in with — usually the full mailbox address. Leave the user name empty for an anonymous internal relay. The password is **stored encrypted**, never shown again, and only replaced when you type a new one (*Remove the saved password* clears it) |
| **From address** · **From name** · **Reply-to** | The sender of the e-mails; the signed-in account must be allowed to send as the From address |
| **Timeout** | Seconds to wait for the server (5–120) |
| **IPCM address (for links)** | The address people open IPCM with, e.g. `https://ayn-ipcm.onrender.com` — each e-mail links to its page. *Use this address* fills the one in your browser |
| **Who receives e-mails — by role** | A person receives one when one of their roles **on the notification's project**, or their global role, is ticked. *Approvers only* ticks PD, PCM, VP, CEO and Board. The same switch is on each role in *Roles & permissions* |
| **Who receives e-mails — by person** | Overrides the role for specific people: **Always** (every notification they get, whatever their role) or **Never**; *Follow the role* is the default. Search by name, filter by switch; saved immediately |
| **Which notifications** | All · Warnings and urgent only · Urgent only |

**Test the connection.** Enter a recipient (your own address by default) and press **Send test e-mail**. The test uses the values **on screen, saved or not** (and the saved password when the field is empty), checks every step and shows where it stops, with the server's own reply and what to do:

| Step | Typical problem shown |
|---|---|
| Settings | A required value is missing, or the saved password can no longer be read (the server key changed — enter it again) |
| Find the server (DNS) | *The name “…” could not be found* — spelling of the server |
| Connect | *Connection refused on port …* (wrong port) · *No answer within … seconds* (firewall or hosting provider blocks the port) · *SSL/TLS handshake failed* (port expects STARTTLS) |
| Greet the server · Secure the connection | *The server does not offer STARTTLS on this port* · *certificate is not trusted* |
| Sign in | *The server refused the user name or password — 535 …*, with the Microsoft 365 checks (SMTP AUTH enabled for the mailbox, app password with multi-factor sign-in) |
| Send the test e-mail | *From address refused* (Send As permission) · recipient refused (e.g. *550 Relaying denied*) |

The top of the section shows whether sending is on, the last test (passed or the problem), the last e-mail sent, and the **last sending problem** if a later notification e-mail failed. E-mails are sent in the background after the change is saved, so approvals never wait for the mail server. Changes and tests are recorded in the audit trail (the password never is).

### Excel imports — hidden sheets and columns

Two options, both on by default, applied to **every** Excel import (master schedule, 4-week and 4-month look-ahead):

| Option | Effect |
|---|---|
| **Read only visible sheets** | Hidden and very hidden sheets are skipped when IPCM looks for the sheet to import. |
| **Read only visible columns** | Hidden columns (or columns with zero width) are skipped, even when their header matches; a needed column that is hidden is reported as not found. |

Clear an option to read hidden sheets or columns as well. The *File check* before each import lists the sheets and columns ignored.

### Schedules shown — Internal / External

One row per project with its imported schedules (INT / EXT tags) and three choices: **Internal and External** · **Internal only** · **External only**. *Set every project to* applies one choice to all projects at once. Changes take effect when you press **Save settings** and are recorded in the audit log. The same choice is also in *Projects → Edit*. See [Internal and External schedules](#4-internal-and-external-schedules).

### Currency

| Option | Effect |
|---|---|
| **Saudi Riyal (SAR)** — default | Amounts in Saudi Riyal, no conversion. |
| **US Dollar (USD)** | Amounts converted from SAR with the **exchange rate** (SAR per 1 USD — default **3.75**, the riyal peg). |

> [!IMPORTANT]
> Data is always **stored in SAR**. The currency setting changes how amounts are **displayed** on every screen, chart, headline, notification and Excel report, and amounts typed into forms (PD direct updates, acceptance targets and savings, risk thresholds) are converted back to SAR when saved. The chip in the top bar shows the current currency.

### Amounts shown as

So that no riyal is hidden behind a rounded “0.00 M”, the administrator chooses how amounts are written:

| Option | Rule | 19,940,312 SAR | 850,512 SAR | 820 SAR |
|---|---|---|---|---|
| **Automatic** — default | M from one million, K from one thousand, otherwise the amount itself | 19.94 M SAR | 850.51 K SAR | 820 SAR |
| **Thousands (K)** | Every amount in thousands, two decimals | 19,940.31 K SAR | 850.51 K SAR | 0.82 K SAR |
| **Millions (M)** | Every amount in millions, two decimals | 19.94 M SAR | 0.85 M SAR | 0.00 M SAR |
| **Full amount** | Every riyal, with thousands separators | 19,940,312 SAR | 850,512 SAR | 820 SAR |

It applies to every screen — KPI tiles, headlines, tables, Gantt tooltips, acceptance cases, approvals — and to charts, notifications and alerts. Table column headers show the unit (e.g. *Value to accept (SAR)*, or *(K SAR)* / *(M SAR)* with the K or M option). Chart axes use short labels (850K, 19.9M). **Excel downloads always carry the full amount.** The choice is recorded in the audit trail.

### Other settings

| Setting | Default | Used for |
|---|---|---|
| Acceptance risk thresholds | Medium 0.5 M · High 2 M · Critical 5 M (SAR) | Suggested risk of a new case |
| Stale acceptance case | 7 days | Amber bell for cases waiting too long |
| Team may add dropdown values | On | Lets PDs and PCMs add values from forms |
| Clearance buffer | 7 days | Required clearance date = earliest start of the linked work − buffer (when no action date is recorded) |
| Critical float limit | 2 days | Critical = master schedule *Critical* (total float) ≤ this; re-flags every project |
| Near-critical range | 10 days | Float above the limit by up to this many days = near-critical |
| Look-ahead week starts on | Saturday | The week a 4-week import is filed under |
| Same data date — readiness taken from | 4-week look-ahead | Which plan governs when a week and a month share a data date (or the latest import) |
| Constraints take activities from | 4-week and 4-month plans | Which current plans feed Controlled / Uncontrolled activities into the constraints |
| Constraint removal rate target | **80%** | Target line and colours on the Constraint Clearance Performance page |
| Lock master schedule import after import | On | The PCM needs the PD to unlock before re-importing the master |

The look-ahead checks (remarks and action date of each constraint, 4-month data date, No Issue with constraints, action date per constraint) are switched in *Import & data rules → Checks* ([section 13](#checks)).

## 18. Security & sessions

- **Passwords:** at least 10 characters; common, numeric-only or name-like passwords are refused. A strength meter on *My profile* helps. Changing your password signs out your other sessions.
- **Lockout:** 5 failed sign-ins lock the account for 15 minutes; an administrator can unlock it.
- **Sessions:** signed out after 30 minutes without activity. *Keep me signed in* keeps the session across browser restarts — use it only on your own computer.
- **Temporary passwords:** a password set by an administrator (new user or reset) must be changed at the first sign-in — IPCM opens *My profile* and nothing else until you choose your own.
- **Audit trail:** see the next section.

### Audit trail

> **Where:** Administration → **Audit trail** (administrators: everything) · Governance → **Audit trail** (PDs and PCMs: their projects)

Every change, approval, return, decision, import, setting change, user and team change, project deletion and sign-in (success, failure, lockout, sign-out, password change) is recorded with **date & time, user and role, project, area, record, action, the fields changed (before → after), note and IP address**. Click an entry to see the details.

- Filter by **area**, **dates**, **user** or free text; the project scope in the menu applies. **Export Excel** downloads the filtered entries (up to 50,000).
- Entries **cannot be edited or deleted**, and they stay when a project or user is removed.
- Each entry is **sealed** with a SHA-256 hash linked to the previous one. **Verify integrity** (administrators) recomputes the chain and reports *Intact*, or the first entry that was changed or removed outside IPCM.

Technical details and the OWASP Top 10:2025 mapping are in [`SECURITY.md`](../SECURITY.md).

---

# Part F · Reference

## 19. Calculation standards

| Item | Standard |
|---|---|
| **Data date** | Earliest start of the *Not Started* activities in the file. |
| **Version period** | 4W: Saturday on or before the data date (or chosen) · 4M: month of the data date (or chosen) · same period again = new revision, the latest is used. |
| **Activities in a summary** | The activities listed in the current (or chosen) 4-week / 4-month version. |
| **Value** | Budgeted Total Cost of those activities, from the file. |
| **Readiness of an activity** | From the governing version: later data date first; same date → 4-week over 4-month; then the later import. |
| **Readiness split** | Activities and budget by **approved** readiness status; *Not set* = not assessed. Pending changes only in preview. |
| **Responsible party** | Entered on the activity; otherwise the party named by the selected constraints; *Multiple parties* / *Not assigned*. |
| **Action due** | Earliest action date (*Action date for …*) of the selected constraints. |
| **Work start** | Later of the earliest activity start and action due + 1 day. |
| **Week 1** | The week of the version (4W) or the Saturday on or before its data date (4M); can be changed. |
| **Critical** | Master schedule *Critical* (total float) ≤ the critical float limit (2 days); near-critical up to the limit + near-critical range. |
| **Baseline variance** | Finish − baseline finish (days); positive = later than baseline. |
| **Case risk (suggested)** | From value against the medium / high / critical thresholds; approvers can change it. |
| **Value to accept** | Submitted value − agreed cost-reduction savings. |
| **Currency** | Display amount = SAR amount ÷ exchange rate when USD is selected. |
| **Required clearance** | Earliest action date of the constraint's open activities (*Action date for …*); none when the file gives none. A constraint raised by hand: the date entered, or the earliest start of the linked work − clearance buffer. |
| **Ready** | Readiness *No Issue* and every linked constraint closed. |

## 20. Status rules

**Readiness (look-ahead)**

| Status | Rule |
|---|---|
| 🟢 No Issue | Ready to proceed — no constraint may be selected |
| 🟠 Controlled | A constraint the site team removes itself — each ticked constraint with its remarks and action date |
| 🔴 Uncontrolled | A constraint held by a party outside the site team — each ticked constraint with its remarks and action date |

**Constraint**

| Status | Rule |
|---|---|
| Open | Default; the work is held |
| Closed | Cleared with evidence by the PD or PCM, or automatically when the activity is set to *No Issue*, completed or no longer in the current plans; reopened if it comes back |

## 21. Keyboard & tips

| Shortcut / tip | Effect |
|---|---|
| **Ctrl + B** | Show or hide the menu |
| **Esc** | Close the open drawer or dialog |
| **Tab / Shift + Tab** | Move through fields (focus stays inside an open dialog) |
| Click a KPI tile | Open the matching filtered list |
| Click a chart bar | Drill into that project, constraint or group |
| Click a legend item | Hide or show a series |
| Bookmark a filtered list | The filters are part of the address |
| Drag a column header's right edge | Widen or narrow that column (← / → on the focused edge; double-click to reset) |

## 22. Questions & answers

<details><summary><b>How do I show only Al-Ayuni's work, or only the client's?</b></summary>

Ask the administrator to set *System settings → Schedules shown* (or *Projects → Edit*) to **Internal only** or **External only**. Every page, chart and Excel download of the project then shows that schedule only. **Internal and External** shows both, tagged INT / EXT.
</details>

<details><summary><b>I imported a client file as Internal by mistake. What now?</b></summary>

Import the correct Internal file again for the same week / month (it becomes the next revision and is used), and import the client file with *Schedule: External (Client)*.
</details>

<details><summary><b>Why doesn’t my change show in the summary?</b></summary>

It is still a draft or awaiting the PD. Use the *preview* switch on the summary to include it.
</details>

<details><summary><b>I can’t import the master schedule.</b></summary>

It locks for the PCM after the last import. Ask your Project Director to unlock it. The weekly and monthly look-aheads are always open to the PD and PCM.
</details>

<details><summary><b>I imported the same week twice.</b></summary>

The second file becomes revision 2 of that week and is the one used. Revision 1 stays in *Plan versions* for reference.
</details>

<details><summary><b>Where do I enter an action date?</b></summary>

On the 4-week or 4-month look-ahead page, open the activity → *Constraints and action dates*. Select the constraint; its **Action date** field opens next to it. Each selected constraint has its own date.
</details>

<details><summary><b>What does “data issue” mean?</b></summary>

The activity's readiness is *No Issue* but a constraint is selected. Open it on the look-ahead page and clear the constraints, or change the readiness to Controlled / Uncontrolled.
</details>

<details><summary><b>Where are the readiness fields on the master schedule?</b></summary>

The master schedule shows only the columns of the master file. Readiness, constraints and action dates are on the 4-week and 4-month look-ahead pages.
</details>

<details><summary><b>Why is an activity critical?</b></summary>

Its *Critical* (total float) in the master schedule is 2 days or less — the critical float limit in System settings.
</details>

<details><summary><b>Why are so many constraints overdue?</b></summary>

Days overdue are counted from today. When a look-ahead's data date is in the past (for example a file issued some weeks ago), its action and clearance dates are past too. Importing the current week and entering the action dates brings the figures up to date.
</details>

<details><summary><b>The import is blocked.</b></summary>

Open the file check: it lists every row to fix with its Excel row number. Download the CSV, correct the file and check again — or ask an administrator to review the import rules.
</details>

<details><summary><b>A dropdown value is missing.</b></summary>

Use **+ Add new value…** in the dropdown if allowed, or ask an administrator to add it in *Lookups & reference data*.
</details>

<details><summary><b>Two values mean the same thing.</b></summary>

An administrator renames one onto the other in *Lookups*; records are merged across all projects.
</details>

<details><summary><b>Why can’t I edit in “All projects”?</b></summary>

The combined view is read-only by design. Open the record — it opens in its own project with your role there.
</details>

<details><summary><b>Amounts look different from the P6 file.</b></summary>

Check the currency chip in the top bar. In USD, amounts are converted from SAR with the configured exchange rate.
</details>

<details><summary><b>I was signed out.</b></summary>

Sessions end after 30 minutes without activity, or when your password was changed or reset. Sign in again.
</details>

---

<div align="center"><sub>IPCM · Al-Ayuni Investment & Contracting · Business Applications</sub></div>
