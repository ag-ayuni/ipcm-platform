import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlarmClock, CalendarClock, CheckCircle2, CircleDashed, ClipboardCheck, Gavel, GitFork, ListTodo, Plus, Timer, UserX, Wand2 } from "lucide-react";
import { useState } from "react";
import { api, errorText } from "../../api";
import { useAuth, useToast } from "../../auth";
import { Card, Confirm, DataTable, Empty, FilterBar, Loading, Pagination, Pill, Stat } from "../../components/ui";
import { useMeta, useProject, useUrlFilters } from "../../hooks";
import { amt, clean, fd } from "../../utils";
import TaskDrawer, { NewTask, ProgressBar, TaskStatus } from "./TaskDrawer";

const KEYS = ["q", "status", "department", "assignee", "overdue", "priority", "ordering", "page", "page_size", "t"];

/** Clearance Task Register: the work that clears the constraints — created by the responsible department, divided into subtasks; the
 * constraint's last completed task sends the closure request to the PCM. */
export default function Tasks() {
  const { project, all, byId } = useProject();
  const { data: meta } = useMeta();
  const { user } = useAuth();
  const f = useUrlFilters(KEYS);
  const qc = useQueryClient();
  const toast = useToast();
  const [creating, setCreating] = useState(false);
  const [bulk, setBulk] = useState(null);
  const pid = project?.id;
  const { t: openId, ...rest } = f.values;
  const params = clean({ status: "active", ...rest });
  if (f.values.status === "all") delete params.status;
  const list = useQuery({ queryKey: ["tasks", pid, params], enabled: pid != null, placeholderData: keepPreviousData,
    queryFn: () => api.get(`/projects/${pid}/controls/tasks/`, { params }).then((r) => r.data) });
  if (!project || !meta || !list.data) return <Loading />;
  const d = list.data, s = d.stats || {};
  const refresh = () => ["tasks", "task", "cmgmt", "constraint", "inbox", "notifications", "portfolio"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
  const depts = meta.departments || [];
  const cols = [
    ...(all ? [{ key: "project", label: "Project", render: (r) => <Pill tone="brand">{r.project}</Pill> }] : []),
    { key: "number", label: "Task", sort: "number", className: "nowrap", render: (r) => <><b>{r.number}</b><br /><span className="small muted">{r.constraint.number}</span></> },
    { key: "title", label: "Task · constraint", className: "wrapcell", render: (r) => <><b>{r.title}</b><br /><span className="small muted">{r.constraint.title}{r.constraint.required_by ? ` · action date ${fd(r.constraint.required_by)}` : ""}{r.constraint.held_v4m ? ` · ${amt(r.constraint.held_v4m)} held (4M)` : ""}{r.n_subtasks ? <> · <GitFork size={11} /> {r.n_subtasks} subtask{r.n_subtasks > 1 ? "s" : ""}</> : ""}</span></> },
    { key: "department", label: "Department", render: (r) => r.department || <span className="muted">—</span> },
    { key: "assignee", label: "Assignee", sort: "assignee", render: (r) => r.assignee_name || <Pill tone="warn">Not assigned</Pill> },
    { key: "priority", label: "Priority", render: (r) => <Pill tone={{ Critical: "bad", High: "warn" }[r.priority] || ""}>{r.priority}</Pill> },
    { key: "dates", label: "Start → end", sort: "due_date", className: "nowrap small", render: (r) => <>{fd(r.start_date)} → <b className={r.overdue ? "t-bad" : ""}>{fd(r.due_date)}</b>
      {r.overdue ? <><br /><span className="t-bad">{-r.days_left} day{r.days_left === -1 ? "" : "s"} late</span></> : r.days_left != null ? <><br /><span className="muted">{r.days_left} day{r.days_left === 1 ? "" : "s"} left</span></> : null}</> },
    { key: "progress", label: "Progress", sort: "progress", render: (r) => <ProgressBar v={r.progress} done={r.status === "completed"} /> },
    { key: "status", label: "Status", render: (r) => <TaskStatus t={r} /> },
    { key: "c", label: "Constraint", className: "nowrap small", render: (r) => r.constraint.status === "closed" ? <Pill tone="ok">Closed {fd(r.constraint.actual_date)}</Pill> : r.constraint.closure_pending ? <Pill tone="warn">Closure requested</Pill> : <Pill>Open</Pill> },
  ];
  const doBulk = async () => {
    try {
      const r = await api.post(`/projects/${pid}/controls/tasks/`, { all_open: true, filters: { owner_party: d.my_department } });
      toast(r.data.created ? `${r.data.created} task${r.data.created > 1 ? "s" : ""} created — assign ${r.data.created > 1 ? "them" : "it"} to a person of ${d.my_department}${r.data.skipped ? `; ${r.data.skipped} skipped (an open task already, or no future action date)` : ""}.` : "No constraint to add: each one already has an open task, or has no future action date.", r.data.created ? "ok" : "warn", { title: "Tasks from open constraints" });
      setBulk(null); refresh();
    } catch (e) { toast(errorText(e), "bad"); }
  };
  return (
    <>
      <div className="pagehead">
        <div><h2>Clearance Task Register</h2>
          <p className="muted small m-0">The actions that clear the constraints, as tasks. The <b>responsible department</b> creates the tasks of its constraints, assigns them to its people and can divide them into <b>subtasks</b>; each task ends on or before the constraint's action date. When the last task of a constraint reaches <b>100 %</b>, a <b>closure request</b> goes to the PCM, who confirms it — the constraint closes on the completion date — or returns it.</p></div>
        {d.can_create && <span className="row">
          <button className="btn" onClick={() => setBulk({ department: "" })}><Wand2 size={16} />Tasks from open constraints</button>
          <button className="btn primary" onClick={() => setCreating(true)}><Plus size={16} />New task</button></span>}
      </div>
      <div className="stats">
        <Stat value={(s.open || 0) + (s.in_progress || 0)} label="active tasks" icon={ListTodo} onClick={() => f.setMany({ status: "", overdue: "", assignee: "" })} />
        <Stat value={s.open || 0} label="not started" icon={CircleDashed} onClick={() => f.setMany({ status: "open", overdue: "" })} />
        <Stat value={s.in_progress || 0} label="in progress" tone="brand" icon={Timer} onClick={() => f.setMany({ status: "in_progress", overdue: "" })} />
        <Stat value={s.overdue || 0} label="overdue" tone={s.overdue ? "bad" : ""} icon={AlarmClock} onClick={() => f.setMany({ status: "", overdue: "1" })} />
        <Stat value={s.unassigned || 0} label="not assigned" tone={s.unassigned ? "warn" : ""} icon={UserX} onClick={() => f.setMany({ status: "", assignee: "none" })} />
        <Stat value={s.awaiting || 0} label="awaiting PCM confirmation" tone={s.awaiting ? "warn" : ""} icon={Gavel} onClick={() => f.setMany({ status: "completed", overdue: "" })} />
        <Stat value={s.completed || 0} label="completed" tone="ok" icon={CheckCircle2} meter={s.total ? (s.completed || 0) / Math.max(1, s.total - (s.cancelled || 0)) : 0} onClick={() => f.setMany({ status: "completed", overdue: "" })} />
      </div>
      <Card flush>
        <FilterBar f={f} search="Search task, constraint or person" filters={[
          { key: "status", label: "Active tasks", options: [["open", "Not started"], ["in_progress", "In progress"], ["completed", "Completed"], ["cancelled", "Cancelled"], ["all", "All tasks"]] },
          { key: "assignee", label: "Anyone", options: [["me", "Assigned to me"], ["none", "Not assigned"]] },
          { key: "department", label: "Any department", options: depts.map((x) => [x, x]) },
          { key: "priority", label: "Any priority", options: d.priorities.map((x) => [x, x]) },
          { key: "overdue", label: "Overdue or not", options: [["1", "Overdue only"]] },
        ]} />
        <DataTable loading={list.isFetching} columns={cols} rows={d.results} ordering={f.values.ordering} onSort={(o) => f.set("ordering", o)} onRow={(r) => f.set("t", r.id)}
          empty={<Empty title="No task matches">{d.can_create ? "Create tasks for your department's open constraints, or clear a filter." : "Try clearing a filter."}</Empty>} />
        <Pagination data={d} pageSize={f.values.page_size || 25} onPage={(p) => f.set("page", p)} onSize={(z) => f.set("page_size", z)} />
      </Card>
      {openId && <TaskDrawer project={all ? byId(d.results.find((x) => String(x.id) === openId)?.project_id) || project : project} id={openId} user={user}
        onClose={() => { f.set("t", ""); refresh(); }} onChanged={refresh} />}
      {creating && <NewTask project={project} department={d.my_department} onClose={() => setCreating(false)} onDone={(t) => { setCreating(false); refresh(); f.set("t", t.id); }} />}
      {bulk && <Confirm tone="primary" icon={ClipboardCheck} title={`Create a task for every open constraint of ${d.my_department}?`} confirmLabel="Create tasks"
        text="One task each for your department's open constraints that have no open task yet and a future action date — ending on the action date and starting today. Then assign each to a person of the department."
        onClose={() => setBulk(null)} onConfirm={doBulk} />}
      <p className="small muted"><CalendarClock size={13} /> Reminders: the assignee of a task or subtask is notified the day before its end date and when it is overdue (the PCM in CC for tasks).</p>
    </>
  );
}
