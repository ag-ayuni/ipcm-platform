import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CalendarClock, CalendarDays, CalendarX2, CheckCircle2, Download, Flag, Hourglass, Layers, Lock, ShieldAlert, Table2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, download, errorText } from "../../api";
import { useToast } from "../../auth";
import LookupSelect from "../../components/LookupSelect";
import { ApprovalPill, Card, Confirm, DataTable, Field, FilterBar, Loading, Pagination, Pill, ReadinessBar, ReadinessLegend, SchedTag, Stat, StatusDot, StepPill, schedFilter } from "../../components/ui";
import { useMeta, useProject, useUrlFilters } from "../../hooks";
import { clean, fd, fmM, fmt, mu, money, cur } from "../../utils";
import Gantt from "../../components/Gantt";
import { ViewSwitch } from "../../components/TimeChart";
import ActivityDrawer from "./ActivityDrawer";

const KEYS = ["view", "q", "schedule", "wbs_major", "wbs_sub", "activity_status", "critical", "ordering", "page", "page_size"];

export function CritPill({ v, critical, near }) {
  if (v == null) return <span className="muted">–</span>;
  return <Pill tone={critical ? "bad" : near ? "warn" : ""} title={critical ? "Critical" : near ? "Near-critical" : ""}>{v}</Pill>;
}

export function ColumnChips({ items, max = 3 }) {
  if (!items?.length) return <span className="muted">—</span>;
  return <span className="catlist">{items.slice(0, max).map((x) => <span key={x.key} className="cat" title={x.date ? `Action date ${fd(x.date)}` : "No action date yet"}>{x.label}{x.date ? <span className="muted"> · {fd(x.date)}</span> : <span className="t-warn"> · no date</span>}</span>)}{items.length > max && <span className="cat muted">+{items.length - max}</span>}</span>;
}

export function ActStatus({ s }) {
  return s ? <Pill tone={s === "Completed" ? "ok" : s === "In Progress" ? "brand" : ""}>{s}</Pill> : <span className="muted">—</span>;
}

export function Variance({ d }) {
  if (d == null) return <span className="muted">–</span>;
  return <span className={d > 0 ? "t-bad" : d < 0 ? "t-ok" : "muted"}>{d > 0 ? `+${d}` : d} d</span>;
}

/** Work Category (Major WBS) and Work Package (Sub-WBS) filters; packages follow the chosen category. */
export const wbsFilters = (meta, major, more = false) => [
  { key: "wbs_major", label: "Any work category", options: (meta.wbs || []).map((w) => [w.name, w.name]), more },
  { key: "wbs_sub", label: "Any work package", options: [...new Set((meta.wbs || []).filter((w) => !major || w.name.toLowerCase() === major.toLowerCase()).flatMap((w) => w.packages))].sort().map((p) => [p, p]), more },
];

/** Master schedule — the reference list of every activity of the project, with the columns of the master schedule file only. */
export default function Register() {
  const { project, all, byId, both } = useProject();
  const { data: meta } = useMeta();
  const f = useUrlFilters(KEYS);
  const qc = useQueryClient();
  const [open, setOpen] = useState(null);
  const [openPid, setOpenPid] = useState(null);
  const pid = project?.id;
  const gantt = f.values.view === "gantt";
  const params = { ...clean({ ...f.values, view: "" }), master: 1 };
  const gparams = clean({ q: f.values.q, schedule: f.values.schedule, wbs_major: f.values.wbs_major, wbs_sub: f.values.wbs_sub, activity_status: f.values.activity_status, critical: f.values.critical });
  const stats = useQuery({ queryKey: ["actstats", pid, "ms"], queryFn: () => api.get(`/projects/${pid}/activities/stats/`, { params: { master: 1 } }).then((r) => r.data), enabled: pid != null });
  const list = useQuery({ queryKey: ["activities", pid, params], queryFn: () => api.get(`/projects/${pid}/activities/`, { params }).then((r) => r.data), enabled: pid != null && !gantt, placeholderData: keepPreviousData });
  if (!project || !meta) return <Loading />;
  const s = stats.data, d = list.data;
  const lim = meta.settings.critical_limit ?? 2, near = meta.settings.near_critical_days ?? 10;
  const cols = [
    ...(all ? [{ key: "project", label: "Project", render: (r) => <Pill tone="brand">{byId(r.project_id)?.code || "—"}</Pill> }] : []),
    { key: "wbs_major", label: "Work Category", thClass: "thwrap", sort: "wbs_major", className: "wbscell", render: (r) => r.wbs_major || <span className="muted">—</span> },
    { key: "wbs_sub", label: "Work Package", thClass: "thwrap", sort: "wbs_sub", className: "wbscell", render: (r) => r.wbs_sub || <span className="muted">—</span> },
    { key: "activity_id", label: "Activity ID", sort: "activity_id", className: "nowrap", render: (r) => <><b>{r.activity_id}</b><SchedTag s={r.schedule} /></> },
    { key: "name", label: "Activity Name", sort: "name", className: "trunc tr-ms", render: (r) => <span title={r.name}>{r.name}</span> },
    { key: "budget", label: `Budgeted Total Cost (${cur()})`, thClass: "thwrap", sort: "budget", num: true, render: (r) => money(r.budget) },
    { key: "start", label: "Start", sort: "start", className: "nowrap", render: (r) => <>{fd(r.start)}{r.start_actual && <span className="act" title="Actual date">A</span>}</> },
    { key: "finish", label: "Finish", sort: "finish", className: "nowrap", render: (r) => <>{fd(r.finish)}{r.finish_actual && <span className="act" title="Actual date">A</span>}</> },
    { key: "critical_value", label: "Critical", sort: "critical_value", num: true, render: (r) => <CritPill v={r.critical_value} critical={r.critical} near={r.critical_value > lim && r.critical_value <= lim + near} /> },
    { key: "activity_status", label: "Activity Status", thClass: "thwrap", sort: "activity_status", render: (r) => <ActStatus s={r.activity_status} /> },
  ];
  const ms = (q) => `/p/${project.code}/schedule/activities${q ? "?" + q : ""}`;
  return (
    <>
      {all && <div className="banner"><span className="row"><Layers size={16} /><span><b>All projects</b> — combined, read-only view of every project you can access.</span></span></div>}
      <div className="stats">
        <Stat value={(s?.count ?? 0).toLocaleString()} label={`activities · ${fmM(s?.budget)} ${mu()} budgeted total cost`} icon={Table2} to={ms("")} />
        <Stat value={(s?.by_activity_status?.Completed ?? 0).toLocaleString()} label="Completed" tone="ok" icon={CheckCircle2} to={ms("activity_status=Completed")} />
        <Stat value={(s?.by_activity_status?.["In Progress"] ?? 0).toLocaleString()} label="In Progress" tone="brand" icon={Hourglass} to={ms("activity_status=In%20Progress")} />
        <Stat value={(s?.by_activity_status?.["Not Started"] ?? 0).toLocaleString()} label="Not Started" icon={CalendarDays} to={ms("activity_status=Not%20Started")} />
        <Stat value={(s?.critical ?? 0).toLocaleString()} label={`critical (≤ ${lim} days) · ${s?.critical_open ?? 0} to complete`} tone="bad" icon={Flag} to={ms("critical=1&ordering=start")} />
      </div>
      <Card flush>
        <FilterBar f={f} search="Search Activity ID or name" extra={<ViewSwitch value={f.values.view} onChange={(v) => f.set("view", v)} />} filters={[
          ...schedFilter(both),
          ...wbsFilters(meta, f.values.wbs_major),
          { key: "activity_status", label: "Any activity status", options: meta.activity_statuses.map((x) => [x, x]) },
          { key: "critical", label: "Critical or not", options: [["1", `Critical (≤ ${lim} days)`], ["near", `Near-critical (${lim + 1}–${lim + near} days)`], ["neg", "Below 0"]] },
        ]} />
        {gantt ? <Gantt project={project} params={gparams} onOpen={(id, p) => { setOpenPid(p); setOpen(id); }} both={both} /> : <>
        {!d ? <Loading /> : <DataTable loading={list.isFetching} columns={cols} rows={d.results} ordering={f.values.ordering} onSort={(o) => f.set("ordering", o)} onRow={(r) => setOpen(r.id)} />}
        {d && <div className="pager" style={{ borderBottom: "1px solid var(--line)" }}><span>{d.count.toLocaleString()} activities · budgeted total cost {fmM(d.totals.budget)} {mu()}</span>
          {!all && <button className="btn sm" onClick={() => download(`/reports/${project.id}/lookahead.xlsx`)}><Download />Excel</button>}</div>}
        <Pagination data={d} pageSize={f.values.page_size || 25} onPage={(p) => f.set("page", p)} onSize={(z) => f.set("page_size", z)} /></>}
      </Card>
      {open && <ActivityDrawer project={all ? byId((gantt ? openPid : null) ?? d?.results.find((r) => r.id === open)?.project_id) || project : project} id={open} ids={d?.results.map((r) => r.id) || []} onNav={setOpen} onClose={() => { setOpen(null); qc.invalidateQueries({ queryKey: ["activities", pid] }); }} />}
    </>
  );
}

export function ReturnModal({ count, onClose, onReturn }) {
  const [note, setNote] = useState("");
  const [err, setErr] = useState("");
  return (
    <Confirm title={`Return ${count} change${count > 1 ? "s" : ""} to the PCM`} text="The PCM sees your reason and can correct and resubmit." confirmLabel="Return to PCM"
      onClose={onClose} onConfirm={() => (note.trim() ? onReturn(note.trim()) : setErr("Please give a reason — the PCM needs it to correct the values."))}>
      <Field label="Reason" required htmlFor="rn" error={err}><textarea id="rn" className="input" value={note} aria-invalid={!!err} aria-describedby={err ? "rn-msg" : undefined} onChange={(e) => { setNote(e.target.value); if (e.target.value.trim()) setErr(""); }} autoFocus /></Field>
    </Confirm>
  );
}
