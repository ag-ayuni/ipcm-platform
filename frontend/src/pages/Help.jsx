import IpcmLogo, { IPCM_FULL } from "../components/IpcmLogo";
import {
  ArrowUp, BarChart3, BellRing, BookOpen, Boxes, Briefcase, CalendarRange, ClipboardCheck, ClipboardList, ListChecks, Coins, Compass, Database, FileCheck2, FileSpreadsheet,
  Gavel, HardHat, HelpCircle, KeyRound, Layers, LayoutGrid, Lightbulb, LineChart, Lock, Printer, ScanSearch, Search, Settings2, ShieldAlert, ShieldCheck,
  Table2, TriangleAlert, Upload, UserCog, Users, X, Network, Target, Workflow, GitBranch, GanttChartSquare, ListTodo, Route,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { Journey } from "../components/ui";
import { useMeta } from "../hooks";
import { BadgeCheck, Building2, Check, Minus, Siren } from "lucide-react";

/* ---------- building blocks ---------- */
const Callout = ({ tone = "tip", title, children }) => {
  const I = { tip: Lightbulb, note: HelpCircle, warn: TriangleAlert, rule: ShieldCheck }[tone];
  return <div className={`callout ${tone}`}><I /><div>{title && <b className="co-t">{title}</b>}{children}</div></div>;
};
const Steps = ({ items }) => <ol className="g-steps">{items.map((x, i) => <li key={i}><span className="n">{i + 1}</span><div>{x}</div></li>)}</ol>;
const Kbd = ({ children }) => <kbd className="kbd">{children}</kbd>;
const Go = ({ to, children }) => <Link className="g-link" to={to}>{children} →</Link>;

const ROLES = [
  { icon: Building2, name: "Super Admin (Head Office Management)", who: "global · all projects", does: ["Uploads and manages look-ahead data across all projects", "Has every PCM permission on every project", "Performance monitoring and dashboards", "Receives revenue release and escalation notifications (CC)"], to: "/", cta: "Portfolio overview" },
  { icon: ClipboardCheck, name: "Project Controls Manager (PCM) — Project Admin", who: "project", does: ["Sends look-ahead confirmation requests to the PD and PM", "Exclusive authority to approve, reject, close or reassign constraints", "Decides closure and Not Our Responsibility requests", "Manages escalations; exports project data to Excel", "Prepares readiness as drafts for the PD"], to: "/inbox", cta: "My approvals" },
  { icon: Briefcase, name: "Project Director (PD)", who: "project", does: ["Confirms the look-ahead within one day of the request", "Reviews Not Confirmed activities with the PCM", "Approves readiness; submits uncontrolled works for acceptance", "Receives revenue release notifications (To) and request decisions (CC)"], to: "/inbox", cta: "My approvals" },
  { icon: BadgeCheck, name: "Project Manager (PM)", who: "project", does: ["Classifies the reported No Issue activities as Confirmed or Not Confirmed within one day — then they are Confirmed automatically", "Not Confirmed needs notes for the PCM and PD", "Receives revenue release notifications (To)"], to: "/inbox", cta: "My approvals" },
  { icon: HardHat, name: "Site Department", who: "project · one department", does: ["Technical, Procurement, Construction Management, Project Management, Interface, Commercial, Quality, HSE or Finance", "Submits closure requests for its constraints", "Not Our Responsibility within three days of receiving a constraint, with a justification", "Reminders 7 days and 1 day before the required date"], to: "/inbox", cta: "My approvals" },
  { icon: Users, name: "Head Office Focal Point · Head of Department", who: "global · one department", does: ["See their department's constraints across projects", "Focal Point: follows up the site department; final 1-day reminders; overdue notices (CC)", "Head of Department: overdue escalation notices after one day (To); escalates overdue constraints by hand"], to: "/projects", cta: "Projects" },
  { icon: LayoutGrid, name: "Planner", who: "project", does: ["Read-only access to the project's information and records"], to: "/projects", cta: "Projects" },
  { icon: Gavel, name: "VP PM · CEO Infra BU · Board", who: "global", does: ["Decide acceptance cases at their step", "Accept as is, or require a cost-reduction plan", "Support constraints escalated to them", "See every project in the portfolio"], to: "/inbox", cta: "My approvals" },
  { icon: UserCog, name: "System administrator", who: "global", does: ["Projects, users and teams", "Lookups, import & data rules", "System settings, including currency"], to: "/admin/users", cta: "Users & access" },
];

/* ---------- sections: id, title, icon, keywords, body ---------- */
function useSections(meta) {
  const cols = meta ? [...meta.project_roles, ...meta.global_roles] : [];
  return [
    { id: "start", t: "Getting started", i: Compass, k: "sign in start overview inbox theme", b: <>
      <p className="g-intro">IPCM is Al-Ayuni’s <b>project controls application</b>. It works from Excel files — the master schedule (baseline), and the weekly 4-week and monthly 4-month look-aheads — plus manual entry, and links the master schedule and its critical path, every look-ahead version and one central <b>constraint register</b>.</p>
      <div className="g-cards">
        <div><span className="g-ic"><KeyRound /></span><b>1 · Sign in</b><p>Use your company e-mail. Tick “Keep me signed in” only on your own device.</p></div>
        <div><span className="g-ic"><Layers /></span><b>2 · Choose a scope</b><p>Pick one project — or <i>All projects</i> — at the top of the menu.</p></div>
        <div><span className="g-ic"><ClipboardCheck /></span><b>3 · Open My approvals</b><p>Everything waiting for you, with a direct link to each item.</p></div>
        <div><span className="g-ic"><BarChart3 /></span><b>4 · Read the summaries</b><p>4W and 4M views show approved readiness and the action plan.</p></div>
      </div>
      <Callout tone="tip" title="Filters you can share">Every list has search, filters, sorting and paging. Active filters appear as chips — remove one with ×, or press <b>Clear all filters</b>. Filters live in the page address, so a bookmarked link reopens the same view.</Callout>
      <Callout tone="tip" title="Confirmations and notifications">Before you approve, return, submit, discard, confirm or decide, IPCM asks you to confirm and says who will be notified. After every action a message appears at the bottom of the screen: <b>green</b> — done, <b>amber</b> — done in part, <b>red</b> — not done, with the reason and what to do.</Callout>
      <Callout tone="note" title="No Issue confirmation">On <b>Look-ahead → No Issue confirmation</b> the PCM presses <b>Send for confirmation</b>: the Project Director confirms the look-ahead within one day, and every No Issue activity of the current look-ahead goes to the <b>Project Manager</b>, who classifies it as <b>Confirmed</b> or <b>Not Confirmed</b> within 24 hours — anything left is Confirmed automatically. Not Confirmed needs notes and goes to the PCM and PD: <b>Return for confirmation</b> (another 24 hours) or <b>Classify as constraint</b> — Controllable or Uncontrollable, with the constraint, its action date and details. If the readiness later changes, the classification starts again.</Callout>
      <Callout tone="tip" title="Sorting">In every list table, click a column heading to sort by it — ▲ ascending, ▼ descending, a third click for the original order (↕ marks the sortable columns). Amounts and dates sort by value.</Callout>
      <Callout tone="tip" title="Column widths">In every table, drag the right edge of a column header to widen or narrow it — the table scrolls sideways when it gets wider than the page. With the keyboard, Tab to the edge and use ← / →. Double-click the edge to reset the table. Widths are remembered per page in your browser.</Callout>
      <Callout tone="note" title="Roles & permissions">Each role is a set of permissions. Administrators can add roles with exactly the permissions a job needs in <b>Users &amp; access → Roles &amp; permissions</b>; built-in roles keep fixed permissions so the approval workflow always works.</Callout>
      <Callout tone="note" title="Notifications in the app">Workflow notifications appear in the <b>bell</b> at the top: <b>To</b> — you are expected to act; <b>CC</b> — for information and follow-up. Reminders (7 days and 1 day before a required date), overdue escalations and automatic confirmations are checked every few minutes. Each notification also shows the e-mail it stands for — simulated until e-mail is switched on.</Callout>
      <Callout tone="note" title="E-mail notifications">Administrators can set up outgoing e-mail in <b>System settings → E-mail notifications</b>: server, port, security, account, sender and the roles that receive e-mails. <b>Send test e-mail</b> checks every step and shows exactly what fails. E-mails can be switched on or off per role and per person.</Callout>
      <Callout tone="tip" title="Two planning pages">Planning has two pages. <b>Look-ahead</b> holds the 4-week and 4-month look-ahead, No Issue confirmation and Uncontrolled acceptance; <b>Master schedule</b> holds the activities, the Critical path and Versions &amp; comparison. Each tab shows its key figure — tap it to switch view. Each page reopens on the tab you used last.</Callout>
    </> },
    { id: "roles", t: "Your role", i: Users, k: "roles access permissions pd pcm vp ceo board admin matrix", b: <>
      <p>Project roles apply only on the projects you are a member of; global roles apply across all projects (Focal Points and Heads of Department: their department only). A project has at most one Project Director; the Project Director and the PCM can be assigned when the project is created or later from its team panel. Site Department members, Focal Points and Heads of Department are given their department in Users &amp; access. Which department each look-ahead constraint goes to is set in Reference data → Constraint departments. A Site Department member changes only its own department's constraints; the Planner only reads.</p>
      <div className="g-roles">{ROLES.map((r) => <div key={r.name} className="g-role"><div className="g-role-h"><span className="g-ic"><r.icon /></span><div><b>{r.name}</b><small>{r.who} role</small></div></div>
        <ul>{r.does.map((d) => <li key={d}>{d}</li>)}</ul><Go to={r.to}>{r.cta}</Go></div>)}</div>
      {meta && <details className="g-details"><summary className="disclosure">Full permission matrix</summary>
        <div className="tablewrap mh-none mt-3"><table className="dt"><thead><tr><th>Capability</th>{cols.map((r) => <th key={r} title={meta.roles[r]} className="ta-c">{r}</th>)}</tr></thead>
          <tbody>{meta.permissions.map(([c, m]) => <tr key={c}><td>{c}</td>{cols.map((r) => <td key={r} className="ta-c">{m[r] === true ? <Check size={15} className="t-ok" /> : m[r] ? <span className="small">{m[r]}</span> : <Minus size={13} className="muted" />}</td>)}</tr>)}</tbody></table></div>
      </details>}
    </> },
    { id: "nav", t: "Finding your way", i: LayoutGrid, k: "scope all projects menu collapse sidebar bells notifications theme currency keyboard loading waiting progress updating", b: <>
      <div className="g-grid2">
        <div><h4><Layers />Project scope</h4><p>Choose one project or <b>All projects</b> — here or with <b>Change</b> on the coloured banner under the top bar, which always shows the selected project's name (or <i>All projects</i>). The choice applies to <b>every page</b> — overview, projects, approvals, notifications, the bells, the audit trail and all planning, constraint, engineering, procurement and data pages. The combined view adds a Project column and a by-project chart; it is read-only — opening a record takes you to its own project with your role there.</p></div>
        <div><h4><LayoutGrid />Show or hide the menu</h4><p>The panel button beside the logo, or <Kbd>Ctrl</Kbd> + <Kbd>B</Kbd>, folds the menu into an icon rail. On phones the menu opens from ☰.</p></div>
        <div><h4><BellRing />The three bells</h4><p><b className="t-bad">Red</b>: overdue uncontrolled works, cost-reduction requests. <b className="t-warn">Amber</b>: approvals waiting, stale cases. <b>Bell</b>: your notifications.</p></div>
        <div><h4><Coins />Currency</h4><p>The chip in the top bar shows the display currency (SAR or USD). Data is stored in SAR; USD is converted with the rate set by the administrator.</p></div>
      </div>
      <Callout tone="tip" title="Charts are interactive">Hover for exact values, click a legend item to hide or show a series, and click a bar to drill into that project, package or group. KPI tiles that look clickable open the matching filtered list.</Callout>
      <h4 className="mt-3">When IPCM is working</h4>
      <table className="g-table"><thead><tr><th>You see</th><th>It means</th></tr></thead><tbody>
        <tr><td>A thin moving line under the project banner</td><td>IPCM is talking to the server (loading, saving, filtering).</td></tr>
        <tr><td>Three schedule bars filling in, with “Loading…” and a moving bar</td><td>A page, list or Gantt chart is loading for the first time. For large Gantt charts it counts the rows, e.g. <i>1,500 of 5,163 · 29%</i>.</td></tr>
        <tr><td>The list or Gantt fades with an <b>Updating…</b> chip</td><td>You changed a filter, page or sort; the current rows stay visible until the new ones arrive.</td></tr>
        <tr><td>A window with steps and the elapsed time</td><td><b>Check file</b> or <b>Import</b> is running: the upload percentage, then the checks, then saving. Keep the page open until it closes by itself.</td></tr>
        <tr><td>A spinning ring in a button</td><td>That action (sign in, check again, verify integrity) is running; the button is disabled until it ends.</td></tr>
        <tr><td><b>Preparing your Excel file…</b> card at the bottom right</td><td>An Excel download is being built; it starts by itself.</td></tr>
      </tbody></table>
    </> },
    { id: "data", t: "Where the data comes from", i: FileSpreadsheet, k: "data source excel template import manual entry integration master schedule 4 weeks 4 months", b: <>
      <p>IPCM works only with data you give it. It does not connect to other systems.</p>
      <table className="g-table"><thead><tr><th>File</th><th>How often</th><th>What it provides</th></tr></thead><tbody>
        <tr><td>Master schedule (P6)</td><td>When the programme is issued or revised</td><td>Every activity: ID, name, budgeted total cost, start and finish (A = actual), <b>Critical</b>, activity status. The first one is the <b>baseline</b>.</td></tr>
        <tr><td>4-week look-ahead</td><td><b>Every week</b></td><td>The activities of the next 4 weeks with their readiness status, the ticked <b>constraints</b>, remarks and action date</td></tr>
        <tr><td>4-month look-ahead</td><td><b>Every month</b></td><td>The same columns for the next 4 months</td></tr>
        <tr><td>Manual entry</td><td>Any time</td><td>Readiness changes, the <b>action date of each selected constraint</b>, responsible party, constraints, approvals and acceptance decisions</td></tr>
      </tbody></table>
      <Callout tone="tip" title="Templates">Data import & quality → <b>Template</b> downloads each file with the agreed sheet and column names (header on row 2, first column empty — as in the project files).</Callout>
    </> },
    { id: "hierarchy", t: "Planning levels & versions", i: Network, k: "hierarchy master schedule 4 month 4 week lookahead planning version baseline week month compare revision", b: <>
      <table className="g-table"><thead><tr><th>Level</th><th>Source</th><th>In IPCM</th></tr></thead><tbody>
        <tr><td>1 Master schedule — baseline reference</td><td>Master schedule file</td><td>Master schedule · Critical path</td></tr>
        <tr><td>2 4-month look-ahead</td><td>Monthly 4-month file</td><td>4-month look-ahead · Uncontrolled acceptance</td></tr>
        <tr><td>3 4-week look-ahead</td><td>Weekly 4-week file</td><td>4-week look-ahead · Constraints Management</td></tr>
      </tbody></table>
      <h4>Versions</h4>
      <table className="g-table"><thead><tr><th>Rule</th><th>In IPCM</th></tr></thead><tbody>
        <tr><td>One version per period</td><td>Each week (4-week file) and each month (4-month file) is stored as its own version. The week starts on the Saturday on or before the file's data date; the month is the month of the data date. You can choose another week or month at import.</td></tr>
        <tr><td>Data date</td><td>The earliest start of the <i>Not Started</i> activities in the file.</td></tr>
        <tr><td>Same period again</td><td>Becomes revision 2, 3…; the latest revision is used and earlier ones stay for reference.</td></tr>
        <tr><td>Current version</td><td>The newest week / month. Its activities make up the 4-week / 4-month pages.</td></tr>
        <tr><td>Readiness of an activity</td><td>Taken from the newest version that lists it: the later data date wins; on the same data date the 4-week plan wins over the 4-month plan; then the later import. Importing an older week does not overwrite a newer one.</td></tr>
        <tr><td>Baseline</td><td>The first master schedule imported. The PD can set another master version as baseline (Versions &amp; comparison → <b>Set as baseline</b>). Baseline start, finish, budget and Critical are kept per activity; variances are shown in the master schedule.</td></tr>
      </tbody></table>
      <p><b>Versions &amp; comparison</b> lists every import by type. Open one to see its activities, or press <b>Compare</b> to compare it with another: key numbers side by side, added and removed activities, readiness movements, constraints, dates, budget and Critical changes.</p>
      <Go to="/projects">Open a project</Go>
    </> },
    { id: "gantt", t: "List or Gantt", i: GanttChartSquare, k: "gantt time chart timeline list view bars schedule zoom baseline today", b: <>
      <p>Every list of dated work has a <b>List / Gantt</b> switch on the right of its filters. The Gantt draws the same rows, with the same filters, on a time scale.</p>
      <table className="g-table"><thead><tr><th>Page</th><th>Gantt</th></tr></thead><tbody>
        <tr><td>Master schedule</td><td>Work category → package → activity; status colours, red = critical; packages load when opened</td></tr>
        <tr><td>Critical path</td><td>Work category → package → activity; readiness colours</td></tr>
        <tr><td>4-week / 4-month look-ahead</td><td>Readiness colours, red outline = critical, ◆ action dates of the selected constraints</td></tr>
        <tr><td>Versions &amp; comparison (opened version)</td><td>The version's activities by work category and package</td></tr>
      </tbody></table>
      <p>Zoom by month, quarter or year; <b>Today</b> scrolls to the red dashed line; <b>Show baseline</b> adds grey baseline bars where there is a baseline. Hover a bar for details, click to open the record.</p>
    </> },
    { id: "schedules", t: "Internal and External schedules", i: Layers, k: "internal external client al-ayuni schedule both show only setting int ext", b: <>
      <p>A project can hold two sets of work activities: <b>Internal (Al-Ayuni)</b> and <b>External (Client)</b>. They are imported separately — choose the <b>Schedule</b> on the import page — and kept apart: own activities, versions, baseline, readiness, constraints and acceptance cases. The same Activity ID can exist in both.</p>
      <table className="g-table"><thead><tr><th>Schedules shown (System settings, or Projects → Edit)</th><th>Every page of the project shows</th></tr></thead><tbody>
        <tr><td>Internal and External (default)</td><td>Both, tagged <span className="schedtag int">INT</span> / <span className="schedtag">EXT</span>, with a Schedule filter on the lists</td></tr>
        <tr><td>Internal only</td><td>Al-Ayuni's work activities only</td></tr>
        <tr><td>External only</td><td>The client's work activities only</td></tr>
      </tbody></table>
      <p><b>Always visible:</b> the header chip next to SAR / USD (<i>Internal (Al-Ayuni)</i>, <i>External (Client)</i> or <i>Internal + External</i>), an <span className="schedtag int">INT</span> / <span className="schedtag">EXT</span> tag on every activity, version, constraint and case (<span className="schedtag any">ANY</span> = log or manual constraint, not tied to a schedule), the form headers, the import history, the project cards and a Schedule column in the Excel downloads.</p>
      <Callout tone="note" title="Who sets it">The administrator, per project. It applies to everyone and to every page, chart and Excel download; the header shows the current setting.</Callout>
    </> },
    { id: "cpm", t: "Critical path", i: GitBranch, k: "critical path critical master schedule near critical float limit baseline work category work package wbs scope 4 week 4 month", b: <>
      <p>The three cards at the top switch the whole page: <b>Whole schedule</b> (the master schedule), <b>4-month look-ahead</b> or <b>4-week look-ahead</b> (the current version, with that file's own Critical, dates and activity status).</p>
      <table className="g-table"><thead><tr><th>Rule</th><th>Standard in IPCM</th></tr></thead><tbody>
        <tr><td>Critical</td><td>Critical (total float) <b>equal to or less than 2 days</b> — the critical float limit in System settings</td></tr>
        <tr><td>Near-critical</td><td>Above the limit by up to the near-critical range (default 10 days)</td></tr>
        <tr><td>Work category · work package</td><td>The <b>Major Wbs</b> and <b>Sub-Wbs</b> columns of the files (e.g. CONSTRUCTION · Infra)</td></tr>
      </tbody></table>
      <p>Click a <b>work category</b> card to focus the page on it, a <b>work package</b> to filter further, or the readiness tiles to filter the list. The view is kept in the page address, so you can share the link.</p>
      <Callout tone="note" title="Changing the limit">An administrator can change the critical float limit (System settings); every project is re-flagged, and the critical path, master schedule, look-ahead pages, KPIs and constraint register follow at once.</Callout>
    </> },
    { id: "constraints", t: "Constraint management", i: ShieldAlert, k: "constraint remarks release activities identify register assign close reopen open closed status owner required clearance escalate evidence risk issue activity link", b: <>
      <Journey current="a" steps={[{ key: "i", label: "Identify", sub: "in the look-ahead" }, { key: "r", label: "Register", sub: "category, activities" }, { key: "a", label: "Assign", sub: "one owner, date" }, { key: "c", label: "Close", sub: "PCM, with evidence" }]} />
      <p>Constraints are followed up and closed on one page, <b>Constraints Management</b> (the former register and dashboard pages are replaced by it). Constraints are read <b>directly from the constraint columns</b> of the look-ahead: each ticked constraint with its own <b>Remarks for …</b> and <b>Action date for …</b>. A constraint is one of the look-ahead constraints — e.g. <i>Subcontractor (Procurement)</i> — and it holds <b>every activity</b> that has it ticked, each with that constraint's own remarks and action date. An activity with two constraints ticked is held by two constraints. The general Remarks and Action Date columns at the end of the sheet are not used. A constraint is <b>Open</b> (default) or <b>Closed</b>; it cannot be cancelled.</p>
      <div className="g-grid2">
        <div><h4><Workflow />Registered automatically</h4><p>Re-synchronised after every import and approval, from the ticked constraints, their own remarks and action dates. Only what the files state is used.</p></div>
        <div><h4><Gavel />Department requests</h4><p>The department a constraint is assigned to submits a <b>closure request</b> with evidence, or — within three days of receiving it — <b>Not Our Responsibility</b> with a justification. The PCM decides: closure → <b>No Issue</b> (closed, work released), <b>Uncontrollable</b> (stays open) or <b>Controllable</b>, transferred to another department; Not Our Responsibility → <b>reassign</b> to another department or <b>reject</b>.</p></div>
        <div><h4><ShieldCheck />Close at once or activity by activity</h4><p>The PCM <b>closes</b> the constraint (all its activities are closed together and their amount released) or <b>closes activities one by one</b> — the constraint stays open until its last activity is closed, then closes by itself. Evidence and a clearance date are required. Activities cleared in the look-ahead are released by themselves. A closed constraint can be <b>reopened</b> with a reason.</p></div>
        <div><h4><Siren />Overdue = issue</h4><p>An open constraint past its required date has become an <b>issue</b>: red bell, escalate to the PD, the VP of Project Management or the CEO — each is notified, with the PCM and Super Admin in CC. One day overdue, the Head of Department is notified (Focal Point, PCM and Super Admin in CC) and can escalate it by hand.</p></div>
        <div><h4><HelpCircle />Risk, constraint, issue</h4><p><b>Risk</b> — might happen (supplier may delay). <b>Constraint</b> — prevents work being ready (material has not arrived). <b>Issue</b> — already happened (supplier missed the date).</p></div>
      </div>
      <h4>How constraints are formed</h4>
      <table className="g-table"><thead><tr><th>In the look-ahead</th><th>Constraint</th><th>Action date of each activity · required clearance</th></tr></thead><tbody>
        <tr><td>A ticked constraint (Subcontractor, Material, Design, Financial, Permits, Site, Manpower, Plant, HSE, Quality, Contractual & Commercial) with its <b>Remarks for …</b></td><td>One per constraint (and schedule), holding its activities with their remarks; party = the one the constraint names</td><td>The constraint's <b>Action date for …</b> (none when the file leaves it empty — nothing is assumed) · required clearance = the earliest of its open activities</td></tr>
        <tr><td>A ticked constraint with no remark</td><td>The activity is listed under that constraint with “no remarks in the look-ahead”</td><td>Same rule</td></tr>
        <tr><td>Controlled / Uncontrolled with no constraint ticked</td><td>“No constraint selected”</td><td>None</td></tr>
        <tr><td><span className="pill">Manual</span></td><td>Raised by the team (Constraints Management → Raise constraint, or from an activity) — at least one activity</td><td>Entered, or calculated from the linked activities</td></tr>
      </tbody></table>
    </> },
    { id: "kpis", t: "Management KPIs", i: Target, k: "kpi critical clearance rate overdue ageing work readiness critical exposure compliance", b: <>
      <table className="g-table"><thead><tr><th>KPI</th><th>Calculation in IPCM</th></tr></thead><tbody>
                        <tr><td>Overdue constraints</td><td>Open and past the required clearance date — split by type (Controlled, Uncontrolled, Manual)</td></tr>
        <tr><td>Days overdue</td><td>Today − required clearance date; average per type</td></tr>
        
                        <tr><td>Critical exposure</td><td>Open constraints holding critical activities and their 4-week budget</td></tr>
        <tr><td>Critical activities</td><td>Not completed, master schedule Critical ≤ the critical limit</td></tr>
              </tbody></table>
      <Go to="/">Portfolio overview</Go>
    </> },
    { id: "register", t: "Master schedule & activity form", i: Table2, k: "register master schedule activities readiness status constraints action date data issue", b: <>
      <p><b>Master schedule</b> is the reference list of every activity of the project, with the master schedule fields only: Work Category, Work Package, Activity ID, Activity Name, Budgeted Total Cost, Start, Finish (A = actual), Critical and Activity Status. Filter by work category, work package, activity status and critical / near-critical; click a row to see the activity. Switch between <b>List</b> and <b>Gantt</b> on the right of the filters: the Gantt groups the activities by work category and work package on a time scale (month, quarter or year zoom, today line, optional baseline); hover a bar for its details and click an activity to open it.</p>
      <p>Readiness is worked on the <b>4-month and 4-week look-ahead</b> pages, which list their own activities.</p>
      <table className="g-table"><thead><tr><th>Readiness status</th><th>Meaning</th></tr></thead><tbody>
        <tr><td><span className="pill ok">No Issue</span></td><td>Ready to proceed — <b>no constraint may be selected</b>.</td></tr>
        <tr><td><span className="pill warn">Controlled</span></td><td>A constraint the site team removes itself.</td></tr>
        <tr><td><span className="pill bad">Uncontrolled</span></td><td>Held by an outside party. Needs acceptance.</td></tr>
      </tbody></table>
      <h4>Constraints and their action dates</h4>
      <p>The eleven constraints of the look-ahead: Subcontractor (Procurement), Material (Procurement), Design & Information (Engineering), Financial, Permits & Regulatory (Interface), Site, Space & Access (PM), Manpower (PM), Plant & Equipment (PM), HSE, Quality, Contractual & Commercial.</p>
      <p>The 4-week and 4-month look-ahead files carry, for each constraint, its own <b>“Remarks for …”</b> and <b>“Action date for …”</b> columns. They are read on import; a general <b>Remarks</b> / <b>Action Date</b> column at the end of the sheet, if present, is not read. A ticked constraint without its own remarks or action date is shown as a warning in the file check (it stops the import only when that check is switched on).</p>
      <Steps items={[<>Open an activity from a look-ahead page → <b>Constraints and action dates</b>. The constraints of the latest look-ahead are already selected.</>,
        <>Select a constraint and its own <b>Remarks</b> and <b>Action date</b> fields open next to it. Select two constraints and you get two remarks and two action dates.</>,
        <>Clearing a constraint removes its remarks and action date. The earliest action date becomes the constraint's required clearance date.</>,
        <>PCM changes are drafts until the PD approves; the PD can update directly with a reason.</>]} />
      <Callout tone="rule" title="Data validation issue">An activity with readiness <b>No Issue</b> must have no selected constraint. If a file brings one, it is imported and marked <b>data issue</b> (badge, filter, alert); the form refuses to save No Issue with selected constraints and offers <b>Clear all constraints</b>. The rule can be relaxed in System settings.</Callout>
    </> },
    { id: "approval", t: "PCM → PD approval", i: ClipboardCheck, k: "approval draft submit approve return pcm pd update reason", b: <>
      <Journey current="pd" steps={[{ key: "imp", label: "Imported", sub: "master · look-ahead" }, { key: "pcm", label: "PCM drafts", sub: "readiness · action dates" }, { key: "pd", label: "PD approval", sub: "approve / return" }, { key: "sum", label: "In summaries", sub: "approved values" }]} />
      <Steps items={[<><b>PCM edits</b> an activity (or many with the bulk bar). Changes are saved as a yellow <b>draft</b>.</>, <><b>Save & submit to PD</b>. Required readiness fields are checked first; the PD is notified.</>,
        <><b>PD approves</b> (values move into the summaries) or <b>returns</b> with a reason the PCM sees.</>, <>The PD can also <b>update directly</b> — including locked master schedule values — with a mandatory reason.</>]} />
      <Callout tone="rule" title="Approved values only">Summaries use approved values. Use the summary’s <i>preview</i> switch to see the effect of pending changes before approval. Every change is kept in the activity history.</Callout>
    </> },
    { id: "summaries", t: "4-week and 4-month look-ahead pages", i: CalendarRange, k: "summary 4 weeks 4 months look-ahead activities versions filters constraints critical not ready", b: <>
      <p>Each page shows one look-ahead version — the current week / month, or an earlier one from the version list — and then <b>its own activities</b>.</p>
      <table className="g-table"><thead><tr><th>Block</th><th>What it shows</th></tr></thead><tbody>
        <tr><td>Tiles</td><td>No Issue, Controlled, Uncontrolled (activities and budget), critical and how many are not ready — click to filter the list below.</td></tr>
        <tr><td>Readiness · Budget by start week / month</td><td>Donut and budget bar; budget by the week or month the activities start.</td></tr>
        <tr><td>Constraints</td><td>Per constraint: activities, Controlled / Uncontrolled, critical, no action date, action date passed, next action date — click one to list its activities.</td></tr>
        <tr><td>Critical activities not ready</td><td>Critical (≤ the limit) and not No Issue, with their constraints and earliest action date.</td></tr>
        <tr><td>Activities</td><td>Current version: the working list with readiness, constraints and action dates, approval. Main filters: readiness, constraint, critical, needs action; <b>More filters</b>: activity status, responsible party, approval. Earlier version: the activities of that version.</td></tr>
      </tbody></table>
    </> },
    { id: "acceptance", t: "Uncontrolled works acceptance", i: ShieldAlert, k: "acceptance uncontrolled vp ceo board cost reduction case risk", b: <>
      <Journey current="ceo" steps={[{ key: "pd", label: "PD submits", sub: "per party" }, { key: "vp", label: "VP of PM", sub: "accept or reduce" }, { key: "ceo", label: "CEO Infra BU", sub: "accept or reduce" }, { key: "board", label: "Board", sub: "final confirmation" }, { key: "done", label: "Accepted", sub: "value confirmed" }]} />
      <Steps items={[<>The <b>PD</b> submits approved uncontrolled works for a horizon — one case per responsible party.</>, <>The <b>VP of Project Management</b> sets the risk and accepts, or requires a <b>cost-reduction plan</b> (comment required, target optional).</>,
        <>The <b>PD</b> answers with the measures and the saving achieved; the case returns to the same approver.</>, <>The <b>CEO — Infrastructure BU</b> decides the same way, then the <b>Board</b> confirms. Value to accept = submitted value − savings.</>]} />
      <Callout tone="warn" title="Stale cases">Cases waiting longer than the configured number of days raise an amber bell.</Callout>
    </> },
    { id: "performance", t: "Constraint Clearance Performance", i: LineChart, k: "clearance performance kpi crr constraint removal rate weekly monthly quarterly quarter compare period trend heat map responsible party action last planner target overdue age days to close", b: <>
      <p>Constraint management → <b>Clearance performance</b> measures how the constraints of Constraints Management are cleared — <b>per week, month or quarter</b> — and compares <b>any period with any other</b> (<i>Show</i> and <i>Compare with</i>; ⇄ swaps them).</p>
      <table className="g-table"><thead><tr><th>Part of the page</th><th>What it tells you</th></tr></thead><tbody>
        <tr><td>Headline</td><td>One sentence: constraints due and cleared on time (CRR) against the target, closed and new, open and overdue at the end.</td></tr>
        <tr><td>Five key figures</td><td>CRR, constraints closed, overdue at the end, released amount and average days to close — each with its change against the compared period (green better, red worse).</td></tr>
        <tr><td>Two charts</td><td>CRR per period against the target, and the open / overdue backlog at each period end.</td></tr>
        <tr><td>Ranking</td><td>By responsible party or by constraint: CRR with its change, closed, open · overdue, released of revenue, overdue trend; open a row and click a constraint for its details.</td></tr>
      </tbody></table>
      <Callout tone="tip" title="CRR — constraint removal rate">Constraints due in the period cleared on or before their required clearance date ÷ constraints due. The target is set in System settings (80% by default, the usual Last Planner® aim).</Callout>
    </> },
    { id: "management", t: "Constraints Management", i: ClipboardList, k: "constraints management tree expand collapse revenue released amount closure request close activity remarks drill down controlled uncontrolled responsible party category action date amount remarks for each constraint", b: <>
      <p>Constraint management → <b>Constraints Management</b> has two levels: <b>Constraint</b> — Subcontractor (Procurement), Site, Space &amp; Access (PM) … (or one raised by the team), with its C-number; <b>Activities</b> — the activities it holds, each with the constraint's own <b>remarks</b> and <b>action date</b> from the look-ahead. Each constraint shows the <b>revenue amount</b> (budgeted total cost) and the <b>released amount</b> (of the activities closed), and how many activities are <b>Controlled</b>, <b>Uncontrolled</b> and <b>critical</b>; the tiles give the totals.</p>
      <div className="g-grid2">
        <div><h4><ListChecks />Expand, collapse, search</h4><p><b>Expand all</b> opens every constraint with its activities, <b>Collapse all</b> closes them; ▸ opens one. Search a constraint, a C-number, an activity or the remarks of an activity.</p></div>
        <div><h4><ShieldCheck />Close</h4><p>A constraint is not closed directly: the responsible department completes its tasks in the <b>Clearance Task Register</b>, the closure request goes to the PCM, and the PCM’s confirmation closes it and releases its activities and amount. The PCM can still <b>Close</b> single activities that no longer belong to it; its last activities are released with the closure. Results show at once in the tiles and Clearance performance.</p></div>
        <div><h4><HelpCircle />Remarks for each constraint</h4><p>Under a constraint, each activity shows that constraint's own <i>Remarks for …</i> column of the look-ahead (shown as <i>Remarks</i> and <i>Action Date</i> under the constraint) — never the general <i>Remarks</i> column at the end of the sheet.</p></div>
      </div>
      <p><b>Action date — This month · This quarter</b> shows only the constraints whose action date (required clearance date) falls in the current calendar month or quarter; a banner gives their number, how many are open and the 4-month amount they hold.</p>
      <p>The tab <b>By responsible party</b> lists each party with the constraints it owns and their activities — the first sorting for notifications (users are not mapped to the parties yet); <i>Not assigned</i> comes last.</p>
          </> },
    { id: "journeys", t: "Guided journeys", i: Route, k: "guided journeys video videos animated animation play pause seek chapters captions fullscreen walkthrough next previous journey end to end cycle illustration walkthrough import 4-month look-ahead procurement task closure request release no issue confirmation demo", b: <>
      <p>Help → <b>Guided journeys</b> follows the two main cycles step by step on the selected project's live data — who acts, where (a button opens the screen), what happens, and what the project shows now. Each step is marked <b>Done</b>, <b>Now</b> or <b>Next</b> from the records.</p>
      <Journey current="done" steps={[{ key: "i", label: "Import 4M", sub: "Planner · PD" }, { key: "c", label: "Constraints", sub: "synchronised" }, { key: "t", label: "Task", sub: "department" }, { key: "p", label: "Progress", sub: "subtasks" }, { key: "r", label: "Closure request", sub: "at 100 %" }, { key: "d", label: "PCM confirms", sub: "released" }, { key: "s", label: "Dashboards", sub: "reports" }]} />
      <div className="g-grid2">
        <div><h4><Route />1 · Look-ahead → constraint released</h4><p>Import of the 4-month look-ahead → constraints updated → the responsible department's constraint (Procurement by default; choose any) → task → subtasks and progress → 100 % → closure request → the PCM confirms → amount released and reflected in the overview, Constraints Management, Clearance performance and the reports.</p></div>
        <div><h4><ClipboardCheck />2 · No Issue activities confirmation</h4><p>The PCM's request → the PD confirms the look-ahead → the PM classifies (Confirmed / Not Confirmed, or automatically after 24 hours) → the PCM or PD returns or classifies as a constraint → ready to work, or a constraint that continues in journey 1. One example of each outcome with its trail.</p></div>
      </div>
      <p>The three <b>journey videos</b> at the top of the page are <b>recordings of the real IPCM screens</b>: first the administrator creates the project team (users, project roles, department, first sign-in password), then each of those people signs in and does the work — the 4-month look-ahead import, the action date, the task and subtasks, progress to 100 %, the closure request, the PCM's confirmation and the release; and the No Issue confirmation cycle. They <b>play inside the page</b>, above the journey's steps, with <b>play / pause</b>, <b>speed 0.75× · 1× · 1.5× · 2×</b>, a seek bar with chapter marks, <b>10 s back / forward</b>, <b>previous / next chapter</b> (P / N), the <b>chapter list</b>, <b>captions</b> and <b>full screen</b>; the step being shown is highlighted, and <b>Play from here</b> starts at a step.</p>
      <Callout tone="tip" title="Training environments">The <code>demo_journeys</code> command runs both cycles once on a project through the normal rules, so the page can be shown end to end. Never on a live project.</Callout>
    </> },
    { id: "tasks", t: "Clearance Task Register", i: ListTodo, k: "clearance task register task register tasks subtasks assign assignee progress weight percent complete 100 end date action date overdue closure request pcm confirm return department my tasks reminders cancel", b: <>
      <p>Constraint management → <b>Clearance Task Register</b> turns open constraints into operational tasks. Tasks belong to the constraint's <b>responsible department</b>; the PCM confirms the closure.</p>
      <div className="g-grid2">
        <div><h4><ClipboardList />Create</h4><p>The responsible department (Site Department members of it) creates the task from the constraint panel (<b>Tasks → Create task</b>) or the register (<b>New task</b>), assigns it to one of its people and sets the dates — the <b>end date on or before the constraint's action date</b>. The assignee is notified (PCM in CC).</p></div>
        <div><h4><Workflow />Subtasks</h4><p>The department or the assignee uses <b>Add subtask</b> to share the work: one person each, dates inside the task's dates, a weight. The task's progress is the weighted average; each person updates their own subtask.</p></div>
        <div><h4><ShieldCheck />Complete → PCM</h4><p><b>Complete (100 %)</b> — once every subtask is completed — needs a completion date and the evidence. The constraint's last task sends a <b>closure request</b>: the PCM <b>confirms</b> it (closed on the completion date, work released) or <b>returns</b> it to the department.</p></div>
        <div><h4><BellRing />Reminders &amp; cancel</h4><p>Assignees are reminded the day before the end date and when overdue (PCM in CC for tasks). The department can reassign, re-date or cancel a task; closing a constraint another way cancels its open tasks.</p></div>
      </div>
          </> },
    { id: "versions", t: "Versions & comparison", i: GitBranch, k: "versions compare comparison difference week month snapshot version excel actual planned plan reliability achieved slip", b: <>
      <p>Planning → <b>Versions & comparison</b> keeps every 4-week, 4-month and master-schedule import. Press <b>Compare</b> on a version and choose the other one: the page shows the key numbers side by side with their difference, the movements (readiness or status) and every difference field by field. Change or swap the two versions on the page; <b>Excel</b> downloads the comparison.</p>
      <Callout tone="rule" title="Actual vs planned">Two look-ahead files of the same kind are needed: what the earlier file planned to <b>start</b> and <b>finish</b> between its data date and the later file's data date, against what the later file reports (<i>In Progress</i> / <i>Completed</i> or an actual “A” date). It shows the achieved share by activities and by value, activities started ahead of plan, planned starts by their readiness at planning, and every planned start or finish not achieved with its slip. Activities the later file no longer lists are counted apart and left out of the rates. It appears on every comparison of two look-aheads and on the 4-week and 4-month pages once a second file is imported. For constraints, each closed activity in Constraints Management shows its closing date against its action date.</Callout>
    </> },
    { id: "imports", t: "Importing Excel files", i: Upload, k: "import excel upload lock unlock replace update file check week month baseline data date constraint remarks action date mandatory", b: <>
      <Steps items={[<>Open <b>Data import & quality</b> and choose the file type: <b>4-week look-ahead</b> (every week), <b>4-month look-ahead</b> (every month), or <b>Master schedule</b>.</>,
        <>For a 4-week look-ahead, leave the week empty to use the file's data date, or choose it. For a <b>4-month look-ahead, enter the data date</b> (required while the check is on) — every <i>Action date for …</i> in the file must be on or after it; the month follows the data date unless you choose it. For a master schedule, tick <b>Set as the baseline</b> if this programme replaces the baseline.</>,
        <>Press <b>Check file</b>. Nothing is saved yet — you see the version that will be created (or the revision, if that week / month exists), the readiness split, the selected constraints and the file check.</>,
        <>Confirm. The new version appears in <b>Versions &amp; comparison</b>; the look-ahead pages, the register and the constraints update at once.</>]} />
      <Callout tone="rule" title="Look-ahead checks that stop the import">In a 4-month file every constraint action date (<i>Action date for …</i>) must be on or after the entered <b>data date</b> (on by default). When an administrator switches it on, every constraint ticked on a <b>Controlled</b> or <b>Uncontrolled</b> activity must also have its own <b>Remarks for …</b> and <b>Action date for …</b> (off by default — the gaps are listed as warnings). If a row fails, <b>nothing is imported</b> and the file check lists each row to correct. Import & data rules → Checks.</Callout>
      <Callout tone="note" title="Who imports">PD and PCM import the weekly and monthly look-aheads. The master schedule locks for the PCM after import; the PD can re-import or unlock it.</Callout>
    </> },
    { id: "rules", t: "Import rules & data quality", i: FileCheck2, k: "rules duplicates required optional data quality similar skip block", b: <>
      <div className="g-grid2">
        <div><h4><FileCheck2 />Rules (administrators)</h4><p>Per file type: duplicates <i>not allowed</i> or <i>allowed</i> (keep first / keep last), rows with errors <i>imported and flagged</i>, <i>stop</i> the import or are <i>skipped</i>, each field <i>required</i> or <i>optional</i>, and a <b>switch for every check</b> — grouped as <i>stops the import</i>, <i>error</i> and <i>warning</i>, each marked import, forms or both; <b>All on</b> and <b>Recommended</b> reset them.</p></div>
        <div><h4><ScanSearch />File check & data quality</h4><p>A <b>quality score</b> (0–100), duplicates, possible duplicates (same content, different codes), missing required values and inconsistent dates — each with its Excel row; <b>column completeness</b>, values <b>not in the agreed lists</b>, the <b>same value spelt differently</b>, and headers IPCM does not use, with a <i>did you mean…?</i> hint. Download as CSV; the report and score are kept with every import. <b>Data quality</b> runs the same checks on stored data.</p></div>
      </div>
      <Go to="/admin/data-rules">Import & data rules</Go>
    </> },
    { id: "validation", t: "Validation & messages", i: TriangleAlert, k: "validation error message warning required field date", b: <>
      <ul className="g-list">
        <li>Required fields carry a red <b className="t-bad">*</b>. Problems show in red under the field and in a summary at the top of the form — click an item to jump to it.</li>
        <li><b>Warnings</b> (unusual but allowed values) ask you to <b>Review</b> or <b>Save anyway</b>.</li>
        <li>Dates must be real calendar dates between 2000 and 2100; actual dates cannot be in the future; finish cannot precede start; approval cannot precede submission; amounts cannot be negative.</li>
        <li>Notifications at the bottom stay longer for errors and can be dismissed with ×.</li>
      </ul>
    </> },
    { id: "reports", t: "Excel downloads", i: FileSpreadsheet, k: "reports excel download export", b: <>
      <p>Each page has its own <b>Excel</b> button: look-ahead register, 4W / 4M summary, acceptance cases, Constraints Management and Clearance performance. Downloads use approved values at the moment of download and the display currency.</p>
    </> },
    { id: "admin", t: "Administration", i: Settings2, k: "admin users lookups settings projects teams currency exchange rate amounts thousands millions K M full riyal", b: <>
      <div className="g-grid2">
        <div><h4><Users />Users & projects</h4><p>Create projects with their PD and PCM, manage teams, create users, set global roles, reset passwords, unlock or deactivate accounts.</p></div>
        <div><h4><Database />Reference data</h4><p>One page, four tabs — lookup lists, departments, constraint departments, workflow &amp; reminders. One shared set of dropdown values: add many at once, describe, reorder, deactivate, rename or merge duplicates, delete unused values.</p></div>
        <div><h4><Coins />Currency</h4><p><b>System settings → Currency</b>: Saudi Riyal (SAR) or US Dollar (USD), with the exchange rate (SAR per 1 USD, default 3.75). Applies to every screen, chart and Excel report. <b>Amounts shown as</b>: <i>Automatic</i> (M from one million, K from one thousand, otherwise the amount — e.g. 850.51 K SAR, 820 SAR), <i>Thousands (K)</i>, <i>Millions (M)</i> or <i>Full amount</i> to the riyal. Excel downloads always carry the full amount.</p></div>
        <div><h4><Settings2 />Other settings</h4><p>Acceptance risk thresholds, “due soon” and stale-case days, and whether PDs/PCMs may add dropdown values.</p></div>
      </div>
      <h4>Planning, critical path & constraint settings</h4>
      <table className="g-table"><thead><tr><th>Setting</th><th>Default</th><th>Effect</th></tr></thead><tbody>
        <tr><td>Critical float limit</td><td>2 days</td><td>Critical = master schedule Critical (total float) ≤ this. Re-flags every project at once.</td></tr>
        <tr><td>Near-critical range</td><td>10 days</td><td>Float above the limit by up to this many days.</td></tr>
        <tr><td>Look-ahead week starts on</td><td>Saturday</td><td>The week a 4-week import is filed under.</td></tr>
        <tr><td>Same data date — readiness taken from</td><td>4-week look-ahead</td><td>Which plan governs when a week and a month share a data date (or the latest import).</td></tr>
        <tr><td>Constraints take activities from</td><td>4-week and 4-month plans</td><td>Which current plans feed Controlled / Uncontrolled activities into the register.</td></tr>
        <tr><td>Lock master schedule import after import</td><td>On</td><td>The PCM needs the PD to unlock before re-importing the master.</td></tr>
        <tr><td>Clearance buffer</td><td>7 days</td><td>Required clearance = start − buffer when no action date exists.</td></tr>
      </tbody></table>
    </> },
    { id: "security", t: "Security & sessions", i: Lock, k: "security password session sign out lock idle audit trail history log integrity", b: <>
      <ul className="g-list">
        <li>Passwords need at least 10 characters; common, numeric-only or name-like passwords are refused. Changing yours signs out your other sessions.</li>
        <li>After 5 failed sign-ins the account locks for 15 minutes; an administrator can unlock it.</li>
        <li>You are signed out after 30 minutes without activity.</li>
        <li>A password set by an administrator must be changed at the first sign-in.</li>
        <li><b>Audit trail</b> (administrators; PDs and PCMs for their projects): every change, decision, import, setting and sign-in with user, time, IP address and old → new values. Entries cannot be edited or deleted and are sealed with a hash chain — <b>Verify integrity</b> proves nothing was altered. Filter and export to Excel.</li>
      </ul>
    </> },
    { id: "faq", t: "Questions & answers", i: HelpCircle, k: "faq question problem help", b: <div className="g-faq">
      {[["Why doesn’t my change show in the summary?", "It is still a draft or awaiting the PD. Use the preview switch on the summary to include it."],
        ["I can’t import the master schedule.", "It is locked for the PCM after the last import — ask your PD to unlock it. The weekly and monthly look-aheads are always open to the PD and PCM."],
        ["I imported the same week twice.", "The second file becomes revision 2 of that week and is the one used. Revision 1 stays in Versions & comparison."],
        ["Where do I enter an action date?", "On the 4-week or 4-month look-ahead page, open the activity → Constraints and action dates. Select the constraint; its Action date field opens next to it."],
        ["The import is blocked.", "Open the file check: it lists each row to fix. Correct the file and check again, or ask an administrator to review the import rules."],
        ["A dropdown value is missing.", "Use “+ Add new value…” in the dropdown if allowed, or ask an administrator."],
        ["Why can’t I edit in “All projects”?", "The combined view is read-only by design. Open the record — it opens in its own project."],
        ["Why is an activity critical?", "Its Critical (total float) in the master schedule is 2 days or less — the critical float limit in System settings."],
        ["What is a “data issue”?", "Readiness No Issue while a constraint is selected. Clear the constraints or change the readiness."],
        ["A constraint I cleared in the register is still open.", "It closes at the next synchronisation of its source (the look-ahead approval or import). Otherwise submit a closure request; the PCM decides."],
        ["The 4-week or 4-month import says a constraint has no remarks or action date.", "With that check switched on, every constraint ticked on a Controlled or Uncontrolled activity needs its own “Remarks for …” and “Action date for …” in the file. The file check lists each row; complete them and check again. An administrator can switch the check off (Import & data rules → Checks)."],
        ["The 4-month import says an action date is before the data date.", "Enter the data date on the import screen; every “Action date for …” in the file must be on or after it. Correct those rows (or the data date) and check again."],
        ["Amounts look different from the P6 file.", "Check the currency chip in the top bar: in USD, amounts are converted from SAR with the configured rate."],
      ].map(([q, a]) => <details key={q}><summary className="disclosure">{q}</summary><p>{a}</p></details>)}
    </div> },
  ];
}

export default function Help() {
  const { data: meta } = useMeta();
  const { user } = useAuth();
  const sections = useSections(meta);
  const [q, setQ] = useState("");
  const [active, setActive] = useState("start");
  const box = useRef(null);
  const shown = useMemo(() => sections.filter((s) => !q || `${s.t} ${s.k}`.toLowerCase().includes(q.toLowerCase())), [sections, q]);
  useEffect(() => {
    const io = new IntersectionObserver((es) => { const v = es.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0]; if (v) setActive(v.target.id); }, { rootMargin: "-90px 0px -65% 0px" });
    box.current?.querySelectorAll("section.g-sec").forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, [shown.length]);
  const go = (id) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });

  return (
    <div className="guide" ref={box}>
      <header className="g-hero">
        <div className="help-brand"><IpcmLogo size={88} /><div><span className="g-badge"><BookOpen />User guide</span><h2>How to use IPCM</h2><p className="small" style={{ margin: "2px 0 6px", opacity: .9 }}>{IPCM_FULL}</p><p>Master schedule & critical path, weekly and monthly look-ahead versions, constraint management, approvals, engineering and procurement — in one place. Hi {user.full_name.split(" ")[0]}, start with <b>Your role</b> to see what you do.</p></div></div>
        <div className="g-hero-actions">
          <div className="search g-search"><Search /><input className="input" placeholder="Search the guide…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search the guide" />{q && <button className="iconbtn sm" aria-label="Clear search" onClick={() => setQ("")}><X /></button>}</div>
          <button className="btn" onClick={() => window.print()}><Printer />Print or save as PDF</button>
        </div>
      </header>
      <div className="g-body">
        <nav className="g-toc card" aria-label="Guide contents">
          <div className="g-toc-h">Contents{q && <span className="pill brand">{shown.length}</span>}</div>
          {shown.map((s) => <button key={s.id} className={active === s.id ? "on" : ""} onClick={() => go(s.id)}><s.i />{s.t}</button>)}
          {!shown.length && <p className="small muted">No section matches “{q}”.</p>}
        </nav>
        <div className="g-content">
          {shown.map((s, n) => (
            <section key={s.id} id={s.id} className="g-sec card">
              <div className="g-sec-h"><span className="g-num">{String(n + 1).padStart(2, "0")}</span><span className="g-ic lg"><s.i /></span><h3>{s.t}</h3></div>
              <div className="g-sec-b">{s.b}</div>
            </section>
          ))}
          {!shown.length && <div className="card empty"><Search /><h3>Nothing matches “{q}”</h3><button className="btn" onClick={() => setQ("")}>Clear search</button></div>}
          <div className="g-foot"><span className="small muted">IPCM user guide · version 6.25.1 · a detailed Markdown edition is in <code>docs/USER_GUIDE.md</code></span>
            <button className="btn sm" onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}><ArrowUp />Back to top</button></div>
        </div>
      </div>
    </div>
  );
}

