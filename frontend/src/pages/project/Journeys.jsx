/**
 * Guided journeys (6.19) — two end-to-end cycles of IPCM followed step by step on the project's own live data:
 *   A. 4-month look-ahead import → constraints → the responsible department's constraint → task → progress → 100 % →
 *      closure request → the PCM confirms → amount released and reflected in the dashboards, statistics and reports;
 *   B. No Issue activities confirmation → the PCM's request → the PD confirms → the PM classifies → the PCM / PD review →
 *      ready to work, or a constraint that continues in journey A.
 * Read only: every figure comes from the project; each step links to the screen where it is done.
 */
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, BarChart3, PlayCircle, CheckCircle2, CircleDot, ClipboardCheck, ExternalLink, FileSpreadsheet, GitFork, Inbox, ListTodo, Route, Send, ShieldAlert, ShieldCheck, Upload, UserCheck, Users } from "lucide-react";
import { lazy, Suspense, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api";
import { useAuth } from "../../auth";
import { Loading } from "../../components/Loading";
import { Card, Empty, Journey, Pill, ViewSwitch } from "../../components/ui";
import { useProject, useUrlFilters } from "../../hooks";
import { fd, fdt, fmM, fmt, mu } from "../../utils";
import { ConstraintFacts } from "./TaskDrawer";
import { CHAPTER_STEP, stepToChapter } from "./journeyVideos";

const KEYS = ["j", "c", "department", "a"];
const JourneyPlayer = lazy(() => import("./JourneyPlayer"));       // the in-page video player and its styles: a small chunk; the video streams only when played
const money = (v) => `${fmM(v)} ${mu()}`;

/** One step of a journey: who, where, what happens — and what the project shows now. */
function Step({ n, state, title, who, where, children, rule, icon: I, onPlay }) {
  const label = { done: "Done", cur: "Now", next: "Next" }[state];
  return (
    <section id={`jstep-${n}`} className={`jrn-step ${state}`} aria-label={`Step ${n}: ${title}`}>
      <div className="jrn-rail"><span className="jrn-n">{state === "done" ? <CheckCircle2 size={18} /> : n}</span></div>
      <div className="jrn-body">
        <header className="jrn-head">
          <div className="min-w-0"><span className="jrn-kicker">Step {n} · <Pill tone={state === "done" ? "ok" : state === "cur" ? "brand" : ""}>{label}</Pill></span>
            <h3><I size={18} /> {title}</h3></div>
          <span className="row" style={{ gap: 6 }}>
            {onPlay && <button className="btn sm ghost" onClick={() => onPlay(n - 1)} title="Play the recorded video from this step"><PlayCircle size={14} />Play from here</button>}
            {where && <Link className="btn sm" to={where.to}><ExternalLink size={14} />{where.label}</Link>}</span>
        </header>
        <div className="jrn-who">{who.map((w) => <span key={w} className="jrn-role"><Users size={12} /> {w}</span>)}</div>
        <div className="jrn-content">{children}</div>
        {rule && <p className="jrn-rule small"><ShieldCheck size={13} /> {rule}</p>}
      </div>
    </section>
  );
}

const st = (i, cur) => (i < cur ? "done" : i === cur ? "cur" : "next");
const Kv = ({ items }) => <div className="jrn-kv">{items.filter(Boolean).map(([k, v, tone]) => <div key={k} className={typeof v === "string" && v.length > 60 ? "wide" : ""}><span>{k}</span><b className={tone || ""}>{v || "—"}</b></div>)}</div>;

function ConstraintJourney({ d, project, f, play }) {
  const pc = project.code;
  const c = d.constraint;
  const tasks = d.tasks || [];
  const cl = d.closure;
  const imp = d.import_4m || d.import_4w;
  const cur = d.current;
  const labels = ["Import", "Constraints updated", "Constraint", "Task", "Progress", "Closure request", "PCM decision", "Reflected"];
  const bs = imp?.by_status || {};
  return <>
    <Journey steps={labels.map((l, i) => ({ key: String(i), label: l }))} current={cur >= labels.length ? "done" : String(cur)} loop={d.returned ? "Returned to the department" : undefined} />
    <div className="jrn-pick card">
      <label className="small muted" htmlFor="jdep">Responsible department</label>
      <select id="jdep" className="select w-auto" value={d.department} onChange={(e) => f.setMany({ department: e.target.value, c: "" })}>
        {d.departments.map((x) => <option key={x.owner_party} value={x.owner_party}>{x.owner_party} · {x.n} constraint{x.n === 1 ? "" : "s"}</option>)}</select>
      <label className="small muted" htmlFor="jcon">Example constraint</label>
      <select id="jcon" className="select w-auto" value={c?.id || ""} onChange={(e) => f.set("c", e.target.value)}>
        {d.choices.map((x) => <option key={x.id} value={x.id}>{x.number} {x.title} · {x.status === "closed" ? "closed" : `open · ${fmM(x.v4m)} ${mu()} held`}</option>)}</select>
      <span className="small muted">The steps read the selected constraint's own records.</span>
    </div>

    <Step onPlay={play} n={1} state={st(0, cur)} icon={Upload} title="Import the 4-month look-ahead" who={["Project Director", "Project Controls Manager"]}
      where={{ to: `/p/${pc}/imports`, label: "Data import & quality" }}
      rule="The file is checked against the Import & data rules before it is applied; each activity's readiness comes from the file.">
      {imp ? <>
        <p className="m-0"><FileSpreadsheet size={14} /> <b>{imp.file_name}</b> — {imp.kind_label}, revision {imp.revision ?? "—"}, imported {fdt(imp.at)} by {imp.by}.</p>
        <Kv items={[["Activities", fmt(imp.rows)], ["Data date", fd(imp.data_date)], ["Data quality", imp.quality ? `${imp.quality} · ${imp.score}/100` : "—"], ["Critical activities", fmt(imp.critical)],
          ["No Issue", `${fmt(bs["No Issue"]?.count)} · ${money(bs["No Issue"]?.value)}`, "t-ok"], ["Controlled", `${fmt(bs.Controlled?.count)} · ${money(bs.Controlled?.value)}`, "t-warn"],
          ["Uncontrolled", `${fmt(bs.Uncontrolled?.count)} · ${money(bs.Uncontrolled?.value)}`, "t-bad"]]} />
      </> : <p className="muted m-0">No look-ahead imported yet — import the 4-month look-ahead to start.</p>}
    </Step>

    <Step onPlay={play} n={2} state={st(1, cur)} icon={ShieldAlert} title="Constraints updated from the imported data" who={["IPCM (automatic synchronisation)"]}
      where={{ to: `/p/${pc}/constraints-management?status=all`, label: "Constraints Management" }}
      rule="One constraint per constraint column ticked in the file; each holds its Controlled / Uncontrolled activities. Activities no longer shown by a new look-ahead close at source.">
      <div className="tablewrap fit jrn-tw"><table className="dt jrn-table">
        <thead><tr><th>Constraint</th><th>Responsible department</th><th className="num">Ticked in file</th><th className="num">Activities held</th><th className="num">4M held ({mu()})</th><th>Status</th></tr></thead>
        <tbody>{d.register.map((r) => <tr key={r.id} className={c && r.id === c.id ? "hl-row" : ""}>
          <td><Link to={`/p/${pc}/constraints-management?status=all&c=${r.id}`}><b>{r.number}</b></Link> {r.label}</td><td>{r.owner_party || "—"}</td>
          <td className="num">{r.in_file ?? "—"}</td><td className="num">{r.open} / {r.lines}</td><td className="num">{fmM(r.v4m)}</td>
          <td><Pill tone={r.status === "closed" ? "ok" : "brand"}>{r.status === "closed" ? "Closed" : "Open"}</Pill></td></tr>)}</tbody>
      </table></div>
    </Step>

    <Step onPlay={play} n={3} state={st(2, cur)} icon={ClipboardCheck} title={c ? `${c.owner_party} reviews its constraint ${c.number}` : "The department reviews its constraint"}
      who={["Project Controls Manager — sets the action date", c ? `${c.owner_party} department` : "Responsible department"]}
      where={c && { to: `/p/${pc}/constraints-management?status=all&c=${c.id}`, label: "Open the constraint" }}
      rule="The department sees only its own constraints; the action date (required clearance date) bounds every task created for it.">
      {c ? <><p className="m-0"><b>{c.number}</b> {c.title} · {c.column_label}</p><ConstraintFacts f={c} />
        {!c.owner_people && <p className="small t-warn m-0">No active account of {c.owner_party} on this project yet — add one in Users & access.</p>}</>
        : <p className="muted m-0">No constraint for this department.</p>}
    </Step>

    <Step onPlay={play} n={4} state={st(3, cur)} icon={ListTodo} title="The department creates the clearance task" who={[c ? `${c.owner_party} — Site / department engineer` : "Responsible department"]}
      where={{ to: `/p/${pc}/task-register${c ? `?department=${encodeURIComponent(c.owner_party)}` : ""}`, label: "Clearance Task Register" }}
      rule="The task's end date is on or before the constraint's action date; the assignee is a member of the department.">
      {tasks.length ? <div className="tablewrap fit jrn-tw"><table className="dt jrn-table">
        <thead><tr><th>Task</th><th>Assignee</th><th>Created</th><th>Ends</th></tr></thead>
        <tbody>{tasks.map((t) => <tr key={t.id}><td className="wrapcell"><Link to={`/p/${pc}/task-register?t=${t.id}`}><b>{t.number}</b></Link> {t.title}</td>
          <td>{t.assignee || "—"}</td><td>{fd(t.created_at)} · {t.created_by}</td><td>{fd(t.due_date)}</td></tr>)}</tbody></table></div>
        : <p className="muted m-0">No task yet — the department adds it from the constraint (Add task) or from the Clearance Task Register.</p>}
    </Step>

    <Step onPlay={play} n={5} state={st(4, cur)} icon={GitFork} title="Divide into subtasks and update the progress" who={["Task assignee", "Subtask assignees"]}
      where={{ to: "/inbox", label: "My approvals · My tasks" }}
      rule="With subtasks, the task's progress is the weighted average of its subtasks; the task is completed once every subtask is completed.">
      {tasks.length ? tasks.map((t) => <div key={t.id} className="jrn-prog">
        <span><b>{t.number}</b> · {t.n_subtasks} subtask{t.n_subtasks === 1 ? "" : "s"} · {t.updates} update{t.updates === 1 ? "" : "s"}</span>
        <div className="jrn-meter" role="img" aria-label={`${t.progress}%`}><i style={{ width: `${t.progress}%` }} /></div><b>{t.progress}%</b>
        <Pill tone={t.status === "completed" ? "ok" : t.status === "in_progress" ? "brand" : ""}>{t.status_label}</Pill></div>)
        : <p className="muted m-0">Progress appears once the task exists.</p>}
    </Step>

    <Step onPlay={play} n={6} state={st(5, cur)} icon={Send} title="Completed at 100 % — closure request to the PCM" who={["Task assignee"]}
      rule="Completing the constraint's last open task sends the closure request with the completion evidence. Constraints are never closed directly.">
      {cl ? <Kv items={[["Requested by", cl.requested_by], ["Requested", fdt(cl.requested_at)], ["Evidence", cl.note]]} />
        : <p className="muted m-0">Sent automatically when the last open task reaches 100 %.</p>}
    </Step>

    <Step onPlay={play} n={7} state={st(6, cur)} icon={UserCheck} title="The PCM decides — constraint closed and its amount released" who={["Project Controls Manager"]}
      where={{ to: "/inbox", label: "My approvals" }}
      rule="Confirm: the constraint closes on the last task's completion date and its activities are released. Return: a note is required and the task reopens.">
      {cl?.decision ? <Kv items={[["Decision", cl.decision_label, cl.decision === "confirmed" ? "t-ok" : "t-bad"], ["Decided by", cl.decided_by], ["Decided", fdt(cl.decided_at)], ["Note", cl.decision_note],
        c && ["Constraint", c.status === "closed" ? `Closed ${fd(c.actual_date)}` : "Open", c.status === "closed" ? "t-ok" : ""],
        c && ["Released 4W / 4M", `${money(c.released_v4w)} / ${money(c.released_v4m)}`, "t-ok"], c && ["Activities released", `${c.lines_closed} of ${c.n_activities}`]]} />
        : <p className="muted m-0">{cl ? "Waiting for the PCM's decision." : "The PCM decides once the closure request arrives."}</p>}
    </Step>

    <Step onPlay={play} n={8} state={st(7, cur)} icon={BarChart3} title="Reflected in the dashboards, statistics and reports" who={["Everyone with access to the project"]}
      rule="All figures are recalculated from the same records — nothing is entered twice.">
      <Kv items={[["Open constraints", fmt(d.now.open)], ["Closed constraints", fmt(d.now.closed)], ["4M amount still held", money(d.now.held_v4m)],
        ["Released to date (4M)", `${money(d.now.released_v4m)} · ${fmt(d.now.released_lines)} activities`, "t-ok"],
        [`Released in ${d.now.month_label} (4M)`, `${money(d.now.released_month_v4m)} · ${fmt(d.now.released_month_lines)} activities`, "t-ok"]]} />
      <div className="row mt-2" style={{ gap: 8, flexWrap: "wrap" }}>
        <Link className="btn sm" to={`/p/${pc}`}>Project overview</Link>
        <Link className="btn sm" to={`/p/${pc}/constraints-management?status=all`}>Constraints Management</Link>
        <Link className="btn sm" to={`/p/${pc}/performance?period=month`}>Clearance performance</Link>
        <Link className="btn sm" to={`/p/${pc}/task-register`}>Clearance Task Register</Link>
      </div>
      <p className="small muted mb-0">The Constraints Management Excel report and the Clearance performance export carry the same released amounts.</p>
    </Step>
  </>;
}

const OUTCOME_TONE = { classified: "warn", returned: "bad", not_confirmed: "bad", confirmed: "ok", auto: "ok", pending: "brand", not_sent: "" };

function NoIssueJourney({ d, project, f, play }) {
  const pc = project.code;
  const s = d.summary, req = s.request, ex = d.example, imp = d.import;
  const cur = d.current;
  const labels = ["Import", "PCM request", "PD confirms", "PM classifies", "PCM / PD review", "Outcome"];
  const st = (i) => (d.done[i] ? "done" : i === cur ? "cur" : "next");    // each step's own state: later steps can already be done
  const ni = imp?.by_status?.["No Issue"];
  return <>
    <Journey steps={labels.map((l, i) => ({ key: String(i), label: l }))} current={cur >= labels.length ? "done" : String(cur)} />

    <Step onPlay={play} n={1} state={st(0)} icon={Upload} title="The look-ahead is imported with its No Issue activities" who={["Project Director", "Project Controls Manager"]}
      where={{ to: `/p/${pc}/imports`, label: "Data import & quality" }}>
      {imp ? <Kv items={[["File", imp.file_name], ["Imported", `${fdt(imp.at)} · ${imp.by}`], ["No Issue activities in the file", ni ? `${fmt(ni.count)} · ${money(ni.value)}` : "—", "t-ok"],
        ["No Issue now (shown)", fmt(s.total)]]} /> : <p className="muted m-0">No look-ahead imported yet.</p>}
    </Step>

    <Step onPlay={play} n={2} state={st(1)} icon={Send} title="The PCM sends the look-ahead confirmation request" who={["Project Controls Manager"]}
      where={{ to: `/p/${pc}/lookahead/no-issue`, label: "No Issue confirmation" }}
      rule={`Every No Issue activity of the current 4-week / 4-month look-ahead goes to the Project Manager, due in ${s.hours} hours; the PD confirms the look-ahead within ${s.pd_hours} hours.`}>
      {req ? <Kv items={[["Requested by", req.requested_by], ["Requested", fdt(req.requested_at)], ["Activities sent", fmt(req.no_issue_sent)], ["Note", req.note]]} />
        : <p className="muted m-0">Not sent yet — {fmt(s.to_send)} No Issue activities are ready to send.</p>}
    </Step>

    <Step onPlay={play} n={3} state={st(2)} icon={ClipboardCheck} title="The PD confirms the look-ahead" who={["Project Director"]}
      where={{ to: `/p/${pc}/lookahead/no-issue`, label: "No Issue confirmation" }}
      rule="An overdue confirmation sends one notice to the PD, with the PCM in copy.">
      {req?.status === "confirmed" ? <Kv items={[["Confirmed by", req.confirmed_by, "t-ok"], ["Confirmed", fdt(req.confirmed_at)], ["Note", req.confirm_note]]} />
        : <p className="muted m-0">{req ? `Waiting for the PD — due ${fdt(req.due_at)}${req.overdue ? " (overdue)" : ""}.` : "Follows the PCM's request."}</p>}
    </Step>

    <Step onPlay={play} n={4} state={st(3)} icon={UserCheck} title="The PM classifies each No Issue activity" who={["Project Manager"]}
      where={{ to: `/p/${pc}/lookahead/no-issue?confirmation=pending`, label: "Activities awaiting the PM" }}
      rule={`Confirmed or Not Confirmed (with notes). ${s.auto_confirm ? `Anything not classified within ${s.hours} hours is Confirmed automatically.` : "Automatic confirmation is off."}`}>
      <Kv items={[["Awaiting the PM", fmt(s.pending), "t-brand"], ["Confirmed by the PM", fmt(s.confirmed - s.auto), "t-ok"], ["Confirmed automatically", fmt(s.auto), "t-ok"],
        ["Not Confirmed", fmt(s.not_confirmed), s.not_confirmed ? "t-bad" : ""], ["Next deadline", s.next_due ? fdt(s.next_due) : "—"]]} />
    </Step>

    <Step onPlay={play} n={5} state={st(4)} icon={ShieldAlert} title="The PCM or PD reviews the Not Confirmed activities" who={["Project Controls Manager", "Project Director"]}
      where={{ to: `/p/${pc}/lookahead/no-issue?confirmation=not_confirmed`, label: "Not Confirmed activities" }}
      rule="Return to the PM for confirmation (another 24 hours, with a note), or classify as a Controllable / Uncontrollable constraint with the constraint, its action date and details.">
      <Kv items={[["Returned to the PM", fmt(d.returned_n)], ["Classified as a constraint", fmt(d.classified_n), d.classified_n ? "t-warn" : ""], ["Still to review", fmt(s.not_confirmed), s.not_confirmed ? "t-bad" : ""]]} />
    </Step>

    <Step onPlay={play} n={6} state={st(5)} icon={CircleDot} title="Outcome — ready to work, or a constraint to clear" who={["IPCM (automatic)"]}
      where={{ to: `/p/${pc}/constraints-management`, label: "Constraints Management" }}
      rule="A classified activity changes readiness at once; its constraint appears in Constraints Management at the synchronisation that runs straight away — and its clearance follows the first journey.">
      {d.examples.length > 0 && <div className="row mb-2" style={{ gap: 6, flexWrap: "wrap" }} role="tablist" aria-label="Example activity">
        {d.examples.map((x) => <button key={x.key} role="tab" aria-selected={ex?.id === x.id} className={`jrn-chip ${ex?.id === x.id ? "on" : ""}`} onClick={() => f.set("a", String(x.id))}>
          <Pill tone={OUTCOME_TONE[x.key]}>{x.label}</Pill> {x.activity_id}</button>)}</div>}
      {ex ? <div className="jrn-example">
        <p className="m-0"><b>{ex.activity_id}</b> {ex.name}</p>
        <Kv items={[["Readiness now", ex.status, ex.status === "No Issue" ? "t-ok" : ex.status === "Controlled" ? "t-warn" : "t-bad"], ["Classification", ex.state_label],
          ["Planned", `${fd(ex.start)} → ${fd(ex.finish)}`], ["4W / 4M amount", `${money(ex.v4w)} / ${money(ex.v4m)}`], ["WBS", ex.wbs]]} />
        {ex.trail.length > 0 && <ol className="jrn-trail">{ex.trail.map((h, i) => <li key={i}><b>{h.action}</b>{h.user ? ` · ${h.user}${h.role ? ` (${h.role})` : ""}` : ""} · <span className="muted">{fdt(h.at)}</span>
          {h.note && <div className="small">{h.note}</div>}</li>)}</ol>}
        {ex.constraint && <div className="banner mt-2 jrn-next"><ArrowRight /><span>Now held by <b>{ex.constraint.number}</b> {ex.constraint.title} — {ex.constraint.owner_party}, action date {fd(ex.constraint.required_by)}.</span>
          <Link className="btn sm" to={`/p/${pc}/journeys?c=${ex.constraint.id}`}>Follow it in journey 1</Link></div>}
      </div> : <p className="muted m-0">No No Issue activity in the look-ahead.</p>}
    </Step>
  </>;
}

const ROLE_WORK = [
  ["PD", "Project Director", "Imports the 4-month look-ahead · confirms the look-ahead", "Confirms the look-ahead the PCM sends"],
  ["PCM", "Project Controls Manager", "Sets the action date · confirms or returns the closure request — releases the amount", "Sends the confirmation request · classifies Not Confirmed activities"],
  ["PM", "Project Manager", "—", "Classifies each No Issue activity: Confirmed or Not Confirmed"],
  ["SITE", "Site Department (e.g. Procurement)", "Creates the tasks of its constraints · divides them into subtasks · updates progress to 100 %", "—"],
];

/** Journey 0: the people — created by the administrator, given a project role (and a department), signing in with their own password. */
function PeopleJourney({ project, departments, play }) {
  const { user } = useAuth();
  const { data: team } = useQuery({ queryKey: ["team", project.id], queryFn: () => api.get(`/projects/${project.id}/team/`).then((r) => r.data) });
  if (!team) return <Loading />;
  const act = team.filter((m) => m.active);
  const of = (r) => act.filter((m) => m.role === r);
  const site = act.filter((m) => m.role === "SITE");
  const byDept = {};
  site.forEach((m) => { (byDept[m.department || "—"] = byDept[m.department || "—"] || []).push(m); });
  const needed = (departments || []).map((x) => x.owner_party).filter((x) => x && !["Not assigned", "Multiple parties"].includes(x));
  const missing = needed.filter((x) => !byDept[x]);
  const keyOk = of("PD").length > 0 && of("PCM").length > 0;
  const state = (ok, i, cur) => (ok ? "done" : i === cur ? "cur" : "next");
  const cur = !act.length ? 0 : !keyOk ? 1 : missing.length ? 2 : 4;
  const names = (ms) => ms.length ? ms.map((m) => <div key={m.user_id}><b>{m.name}</b>{m.job_title ? <span className="muted"> · {m.job_title}</span> : null}<span className="muted small"> · {m.email}</span></div>) : <Pill tone="bad">Not assigned</Pill>;
  return <>
    <Journey steps={["Create the people", "Project roles", "Department members", "Own password", "Who does what"].map((l, i) => ({ key: String(i), label: l }))} current={cur >= 4 ? "done" : String(cur)} />
    <Step onPlay={play} n={1} state={state(act.length > 0, 0, cur)} icon={Users} title="The administrator creates each person" who={["System administrator"]}
      where={user?.is_admin ? { to: "/admin/users", label: "Users & access" } : null}
      rule="One account per person: full name, company e-mail (the sign-in), job title and a temporary password that follows the company policy.">
      <p className="m-0">{project.code} has <b>{act.length}</b> active member{act.length === 1 ? "" : "s"}. Each one sees only the projects they belong to, and does only what their project role allows.</p>
    </Step>
    <Step onPlay={play} n={2} state={state(keyOk, 1, cur)} icon={ShieldCheck} title="Each person gets a project role" who={["System administrator"]}
      where={user?.is_admin ? { to: "/admin/users?tab=teams", label: "Project teams" } : null}
      rule="One Project Director and one Project Controls Manager per project; making someone Project Director moves the previous one to Planner.">
      <div className="tablewrap fit jrn-tw"><table className="dt jrn-table"><thead><tr><th>Project role</th><th>People on {project.code}</th></tr></thead><tbody>
        {[["PD", "Project Director"], ["PCM", "Project Controls Manager"], ["PM", "Project Manager"], ["PLAN", "Planner"]].map(([r, l]) => <tr key={r}><td><b>{l}</b></td><td>{names(of(r))}</td></tr>)}
      </tbody></table></div>
    </Step>
    <Step onPlay={play} n={3} state={state(site.length > 0 && !missing.length, 2, cur)} icon={Users} title="Department members create and run the tasks" who={["System administrator"]}
      rule="A Site Department member works for one department on the project. Only that department creates the tasks of its own constraints.">
      <div className="tablewrap fit jrn-tw"><table className="dt jrn-table"><thead><tr><th>Department</th><th>Site Department members</th></tr></thead><tbody>
        {Object.keys(byDept).sort().map((dpt) => <tr key={dpt}><td><b>{dpt}</b></td><td>{names(byDept[dpt])}</td></tr>)}
        {missing.map((dpt) => <tr key={dpt}><td><b>{dpt}</b></td><td><Pill tone="bad">Nobody yet — its constraints cannot get tasks</Pill></td></tr>)}
      </tbody></table></div>
    </Step>
    <Step onPlay={play} n={4} state={state(act.length > 0, 3, cur)} icon={UserCheck} title="First sign-in: each person sets their own password" who={["Each person"]}
      rule="The password set by the administrator is temporary: IPCM asks for a new one at the first sign-in, before anything else.">
      <p className="m-0">Every person signs in with their company e-mail and chooses their own password (at least 10 characters, not a common or numeric-only one).</p>
    </Step>
    <Step onPlay={play} n={5} state={state(keyOk && !missing.length, 4, cur)} icon={Route} title="Who does what in the two journeys" who={["Everyone"]}>
      <div className="tablewrap fit jrn-tw"><table className="dt jrn-table"><thead><tr><th>Role</th><th>Journey 1 — constraint cleared & released</th><th>Journey 2 — No Issue confirmation</th></tr></thead><tbody>
        {ROLE_WORK.map(([k, l, j1, j2]) => <tr key={k}><td><b>{l}</b></td><td>{j1}</td><td>{j2}</td></tr>)}
      </tbody></table></div>
    </Step>
  </>;
}

export default function Journeys() {
  const { project, all } = useProject();
  const f = useUrlFilters(KEYS);
  const j = ["no-issue", "people"].includes(f.values.j) ? f.values.j : "constraint";
  const params = { c: f.values.c || undefined, department: f.values.department || undefined, a: f.values.a || undefined };
  const { data: d, isLoading } = useQuery({ queryKey: ["journeys", project?.id, params], enabled: project != null && !all,
    queryFn: () => api.get(`/projects/${project.id}/controls/journeys/`, { params }).then((r) => r.data) });
  const [cmd, setCmd] = useState(null);                 // a request to the player: { chapter, play, n }
  const [playStep, setPlayStep] = useState(null);       // the page step shown in the video right now
  const playerRef = useRef(null);
  const play = (k = 0, kind = j) => {
    if (kind !== j) f.setMany({ j: kind === "constraint" ? "" : kind, c: "", department: "", a: "" });
    setCmd({ chapter: stepToChapter(kind, k), play: true, n: Date.now() });
    setTimeout(() => playerRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 60);
  };
  const onChapter = (k) => setPlayStep(k == null ? null : CHAPTER_STEP[j]?.[k] ?? null);
  if (all) return <Empty title="Choose a project" icon={Route}>Guided journeys follow one project — choose it in the Project scope box.</Empty>;
  if (!project || isLoading || !d) return <Loading />;
  return <>
    <div className="pagehead">
      <div><h2>Guided journeys</h2><p className="muted small m-0">The project team and the two end-to-end cycles of IPCM, step by step on <b>{project.code} · {project.name}</b>'s live data — who acts, where, what happens, and what the project shows now.</p></div>
    </div>
    <ViewSwitch label="Journey" ariaLabel="Journeys" value={j} onChange={(k) => { setCmd(null); f.setMany({ j: k === "constraint" ? "" : k, c: "", department: "", a: "" }); }} options={[
      { key: "people", label: "0 · Project team — users and roles", desc: "Who does the work: users, project roles, departments", icon: Users },
      { key: "constraint", label: "1 · Look-ahead → constraint cleared & released", desc: "Import · task · progress · closure request · PCM release", icon: Route },
      { key: "no-issue", label: "2 · No Issue activities confirmation", desc: "PCM request · PD · PM classification · review", icon: Inbox },
    ]} />
    <div ref={playerRef} className="jrn-player">
      <Suspense fallback={<div className="jvp-ph" />}><JourneyPlayer key={j} kind={j} cmd={cmd} onChapter={onChapter} /></Suspense>
    </div>
    {playStep != null && <style>{`#jstep-${playStep + 1} .jrn-body{border-color:var(--brand);box-shadow:0 0 0 3px color-mix(in srgb,var(--brand) 18%,transparent)}#jstep-${playStep + 1} .jrn-kicker::after{content:"▶ Playing in the video";margin-left:6px;padding:1px 8px;border-radius:999px;background:var(--brand);color:#fff;font-weight:700;letter-spacing:0;text-transform:none}`}</style>}
    <Card className="jrn">
      {j === "people" ? <PeopleJourney project={project} departments={d.constraint.departments} play={play} />
        : j === "constraint" ? <ConstraintJourney d={d.constraint} project={project} f={f} play={play} /> : <NoIssueJourney d={d.no_issue} project={project} f={f} play={play} />}
    </Card>

  </>;
}
