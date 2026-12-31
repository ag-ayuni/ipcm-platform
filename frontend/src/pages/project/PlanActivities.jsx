import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, BadgeCheck, CalendarClock, CalendarDays, CalendarX2, CheckCircle2, Download, Flag, Hourglass, Layers, Lock, ShieldAlert, Table2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, download, errorText } from "../../api";
import { useToast } from "../../auth";
import LookupSelect from "../../components/LookupSelect";
import { ApprovalPill, Card, Confirm, DataTable, FilterBar, Loading, NiPill, Pagination, Pill, ReadinessBar, ReadinessLegend, SchedTag, Stat, StatusDot, StepPill, schedFilter } from "../../components/ui";
import { useMeta, useProject, useUrlFilters } from "../../hooks";
import { clean, fd, fmM, fmt, mu, money, cur, todayIso } from "../../utils";
import ActivityDrawer from "./ActivityDrawer";
import { ActStatus, ColumnChips, CritPill, ReturnModal, wbsFilters } from "./Register";
import TimeChart, { useAllRows, ViewSwitch } from "../../components/TimeChart";

const RD_CLS = { Uncontrolled: "bad", Controlled: "warn", "No Issue": "ok" };
const today = todayIso;
const laItem = (r) => ({
  key: r.id, id: r.activity_id, tag: <SchedTag s={r.schedule} />, name: r.name, start: r.start, finish: r.finish, cls: `${RD_CLS[r.status] || "none"}${r.critical ? " critline" : ""}`, bl: [r.bl_start, r.bl_finish],
  marks: r.checked.filter((c) => c.date).map((c) => ({ date: c.date, cls: c.date < today() ? "ok" : "", title: `${c.label} — action date${c.date < today() ? " (passed)" : ""}` })),
  tip: <><b>{r.activity_id}</b><div>{r.name}</div><div>{fd(r.start)}{r.start_actual ? " (A)" : ""} → {fd(r.finish)}</div><div>{r.status || "Readiness not set"} · {r.activity_status}{r.critical ? ` · critical (${r.critical_value})` : ""}</div>
    {r.checked.length > 0 && <div>{r.checked.map((c) => `${c.label}${c.date ? ` · ${fd(c.date)}` : " · no action date"}`).join(" | ")}</div>}</>,
});
const KEYS = ["view", "q", "schedule", "wbs_major", "wbs_sub", "status", "activity_status", "column", "action_by", "approval", "confirmation", "flag", "critical", "ordering", "page", "page_size"];

/** Activities of the current 4-week / 4-month look-ahead: readiness, constraints with action dates, approval. */
export default function PlanActivities({ horizon }) {
  const { project, can, perms, all, byId, both } = useProject();
  const drafter = can("draft_readiness"), approver = can("approve_readiness");
  const { data: meta } = useMeta();
  const f = useUrlFilters(KEYS);
  const gantt = f.values.view === "gantt";
  const params = { ...clean({ ...f.values, view: "" }), window: horizon };
  const gparams = { ...clean({ ...f.values, view: "", page: "", page_size: "" }), window: horizon, ordering: "start" };
  const qc = useQueryClient();
  const toast = useToast();
  const [open, setOpen] = useState(null);
  const [sel, setSel] = useState(new Set());
  const [bulk, setBulk] = useState({ field: "status", value: "" });
  const [ret, setRet] = useState(null);
  const [ask, setAsk] = useState(null);
  const pid = project?.id;
  const stats = useQuery({ queryKey: ["actstats", pid, horizon], queryFn: () => api.get(`/projects/${pid}/activities/stats/`, { params: { window: horizon } }).then((r) => r.data), enabled: pid != null });
  const list = useQuery({ queryKey: ["activities", pid, params], queryFn: () => api.get(`/projects/${pid}/activities/`, { params }).then((r) => r.data), enabled: pid != null && !gantt, placeholderData: keepPreviousData });
  const all_ = useAllRows(`acts-${horizon}`, `/projects/${pid}/activities/`, gparams, pid != null && gantt);
  if (!project || !meta) return <Loading />;
  const s = stats.data, d = list.data;
  const opts = (k) => (meta.lookups[k]?.values || []).map((v) => [v.value, v.value]);
  const refresh = () => { qc.invalidateQueries({ queryKey: ["activities", pid] }); qc.invalidateQueries({ queryKey: ["actstats", pid] }); qc.invalidateQueries({ queryKey: ["inbox"] }); };
  const acts = (n) => `${n.toLocaleString()} activit${n === 1 ? "y" : "ies"}`;
  // what each bulk action did, in plain words (n = done, k = left unchanged because they were not in the right state)
  const DONE = {
    set: (n) => ({ title: "Draft saved", text: `${acts(n)} updated as a draft. Submit them to the PD when ready.` }),
    submit: (n, k) => ({ title: "Sent for approval", text: `${acts(n)} submitted to the Project Director, who has been notified.${k ? ` ${acts(k)} had no draft to submit and stayed as they were.` : ""}` }),
    approve: (n, k) => ({ title: "Approved", text: `${acts(n)} approved — the new values now appear in the summaries. The PCM has been notified.${k ? ` ${acts(k)} were not awaiting approval and stayed as they were.` : ""}` }),
    return: (n, k) => ({ title: "Returned to the PCM", text: `${acts(n)} sent back with your reason. The PCM has been notified.${k ? ` ${acts(k)} were not awaiting approval.` : ""}` }),
    confirm: (n, k) => ({ title: "No Issue confirmed", text: `${acts(n)} now Confirmed in your name.${k ? ` ${acts(k)} skipped — not No Issue, or already confirmed.` : ""}` }),
  };
  const runBulk = async (action, extra = {}) => {
    try {
      const r = await api.post(`/projects/${pid}/activities/bulk/`, { ids: [...sel], action, ...extra });
      const n = r.data.affected, k = r.data.skipped ?? Math.max(0, sel.size - n);
      if (!n) toast({ tone: "warn", title: "Nothing changed", text: `None of the ${acts(sel.size)} selected could be updated — check their approval state or readiness.` });
      else toast({ ...DONE[action](n, k), tone: k ? "warn" : "ok" });
      setSel(new Set()); refresh();
    } catch (e) { toast(errorText(e), "bad"); }
  };
  const confirmBulk = (action, title, text, label, tone = "primary", extra) => setAsk({ title, text, label, tone, run: () => runBulk(action, extra) });
  const pend = (r, k) => r.pending && k in r.pending;
  const v = (r, k) => (pend(r, k) ? r.pending[k] : r[k]);
  const lim = meta.settings.critical_limit ?? 2, near = meta.settings.near_critical_days ?? 10;
  const cols = [
    ...(all ? [{ key: "project", label: "Project", render: (r) => <Pill tone="brand">{byId(r.project_id)?.code || "—"}</Pill> }] : []),
    { key: "activity_id", label: "Activity ID", sort: "activity_id", className: "nowrap", render: (r) => <><b>{r.activity_id}</b><SchedTag s={r.schedule} />{!r.in_master && <> <Pill tone="warn">not in master</Pill></>}{r.data_issue && <><br /><Pill tone="bad" title="Readiness No Issue while constraints are selected">data issue</Pill></>}</> },
    { key: "name", label: "Activity name", sort: "name", className: "trunc", render: (r) => <span title={r.name}>{r.name}</span> },
    { key: "wbs_sub", label: "Work category · package", sort: "wbs_major", className: "nowrap small", render: (r) => r.wbs_major ? <>{r.wbs_major}<br /><span className="muted">{r.wbs_sub}</span></> : <span className="muted">—</span> },
    { key: "status", label: "Readiness", sort: "status", className: (r) => (pend(r, "status") ? "pend" : "nowrap"), render: (r) => <StatusDot status={v(r, "status")} /> },
    { key: "confirmation", label: "No Issue confirmation", className: "nowrap", render: (r) => <NiPill value={r.no_issue_confirmation} by={r.ni_confirmed_by} at={r.ni_confirmed_at} auto={r.ni_auto} /> },
    { key: "checked", label: "Constraints · action date", className: (r) => (Object.keys(r.pending || {}).some((k) => /^[cdr]_/.test(k)) ? "pend wrapcell" : "wrapcell"), render: (r) => <ColumnChips items={r.checked} /> },
    { key: "activity_status", label: "Activity status", sort: "activity_status", render: (r) => <ActStatus s={r.activity_status} /> },
    { key: "start", label: "Start", sort: "start", className: "nowrap", render: (r) => <>{fd(r.start)}{r.start_actual && <span className="act" title="Actual date">A</span>}</> },
    { key: "finish", label: "Finish", sort: "finish", className: "nowrap", render: (r) => <>{fd(r.finish)}{r.finish_actual && <span className="act" title="Actual date">A</span>}</> },
    { key: "critical_value", label: "Critical", sort: "critical_value", num: true, render: (r) => <CritPill v={r.critical_value} critical={r.critical} near={r.critical_value > lim && r.critical_value <= lim + near} /> },
    { key: "budget", label: `Budget (${cur()})`, sort: "budget", num: true, render: (r) => money(r.budget) },
    { key: "party", label: "Responsible department", sort: "action_by", className: (r) => (pend(r, "action_by") ? "pend" : "nowrap"), render: (r) => v(r, "action_by") || (r.checked.length ? <span className="muted">{r.party}</span> : <span className="muted">—</span>) },
    { key: "approval", label: "Approval", sort: "approval", render: (r) => <ApprovalPill state={r.approval} /> },
    ...(horizon === "v4m" ? [{ key: "case", label: "Acceptance", render: (r) => r.case ? <StepPill step={r.case.step} /> : v(r, "status") === "Uncontrolled" ? <Pill tone="bad">Not submitted</Pill> : null }] : []),
  ];
  return (
    <>
      <div className="stats">
        <Stat value={s?.needs_input ?? 0} label="need readiness input" tone="warn" icon={AlertTriangle} onClick={() => f.setMany({ flag: "need", page: "" })} title="Controlled / Uncontrolled with no constraint selected, or no readiness" />
        <Stat value={s?.no_date ?? 0} label="constraints without an action date" tone="warn" icon={CalendarClock} onClick={() => f.setMany({ flag: "nodate", page: "" })} />
        <Stat value={`${s?.approval?.draft || 0} / ${s?.approval?.submitted || 0}`} label="drafts / awaiting PD approval" icon={Hourglass} onClick={() => f.setMany({ flag: "pending", page: "" })} />
      </div>
      {!all && (drafter || approver) && <p className="small muted">{drafter ? "Your edits stay as drafts (yellow) until you submit them and the PD approves." : "Yellow cells are PCM proposals — select rows to approve or return them."}</p>}
      <Card flush>
        <FilterBar f={f} search="Search ID, name or constraint remarks" extra={<ViewSwitch value={f.values.view} onChange={(v) => f.set("view", v)} />} filters={[
          ...schedFilter(both),
          { key: "status", label: "Any readiness", options: [...opts("status"), ["(blank)", "Not set"]] },
          { key: "confirmation", label: "No Issue confirmation", options: [["not_requested", "No Issue · Not requested"], ["pending", "No Issue · Awaiting PM"], ["not_confirmed", "No Issue · Not Confirmed (under review)"], ["confirmed", "No Issue · Confirmed"], ["auto", "No Issue · Confirmed automatically"]] },
          { key: "column", label: "Any constraint", options: [...meta.constraint_columns.map((c) => [c.key, c.label]), ["none", "No constraint selected"]] },
          { key: "critical", label: "Critical or not", options: [["1", `Critical (≤ ${lim} days)`], ["near", `Near-critical (${lim + 1}–${lim + near} days)`], ["neg", "Below 0"]] },
          { key: "flag", label: "Needs action", options: [["need", "Needs readiness input"], ["nodate", "Constraint without action date"], ["issue", "Data validation issue"], ...(horizon === "v4m" ? [["noesc", "Uncontrolled, not submitted for acceptance"]] : []), ["pending", "Awaiting approval"], ["notmaster", "Not in the master schedule"]] },
          ...wbsFilters(meta, f.values.wbs_major, true),
          { key: "activity_status", label: "Any activity status", options: meta.activity_statuses.map((x) => [x, x]), more: true },
          { key: "action_by", label: "Any responsible department", options: [...opts("action_by"), ["(blank)", "Not set"]], more: true },
          { key: "approval", label: "Any approval state", options: [["approved", "Approved"], ["draft", "Draft"], ["submitted", "Awaiting PD"], ["returned", "Returned"]], more: true },
        ]} />
        {sel.size > 0 && (
          <div className="bulkbar">
            <b>{sel.size} selected</b>
            {drafter && <>
              <select className="select w-auto" value={bulk.field} onChange={(e) => setBulk({ field: e.target.value, value: "" })} aria-label="Field">
                {Object.entries(meta.fields.manual).filter(([, x]) => x.lookup).map(([k, x]) => <option key={k} value={k}>{x.label}</option>)}
              </select>
              <div style={{ width: 220 }}><LookupSelect list={meta.fields.manual[bulk.field].lookup} value={bulk.value} onChange={(x) => setBulk({ ...bulk, value: x })} perms={perms} /></div>
              <button className="btn" onClick={() => runBulk("set", { field: bulk.field, value: bulk.value })}>Apply as draft</button>
              <button className="btn primary" onClick={() => confirmBulk("submit", `Submit ${acts(sel.size)} to the PD?`, "Their drafts are sent to the Project Director for approval, and the PD is notified. Selected activities without a draft are left as they are.", "Submit to PD")}>Submit to PD</button>
            </>}
            {approver && <><button className="btn ok" onClick={() => confirmBulk("approve", `Approve ${acts(sel.size)}?`, "The PCM's proposed values become the approved values and appear in the summaries and reports. The PCM is notified.", "Approve", "ok")}>Approve</button><button className="btn danger" onClick={() => setRet(true)}>Return to PCM</button></>}
            {can("confirm_no_issue") && <button className="btn ok" onClick={() => confirmBulk("confirm", `Confirm ${acts(sel.size)} as No Issue?`, "Selected activities whose readiness is No Issue are marked Confirmed in your name. Others are skipped.", "Confirm No Issue", "ok")} title="Confirm the selected activities whose readiness is No Issue"><BadgeCheck size={15} /> Confirm No Issue</button>}
            <button className="btn ghost" onClick={() => setSel(new Set())}>Clear selection</button>
          </div>
        )}
        {gantt ? <TimeChart rows={all_.data?.rows} count={all_.data?.count} loading={all_.isFetching} progress={all_.progress} item={laItem} groupBy={(r) => [r.wbs_major || "Not assigned", r.wbs_sub || "Not assigned"]}
          storeKey="lagantt" title="Work category · package · activity" onOpen={(r) => setOpen(r.id)} emptyTitle="No activity matches"
          legend={[["lg-bad", "Uncontrolled"], ["lg-warn", "Controlled"], ["lg-ok", "No Issue"], ["lg-none", "Readiness not set"], ["lg-critline", "Critical"], ["lg-mark", "Action date"], ["lg-markok", "Action date passed"]]} />
        : <>{!d ? <Loading /> : <DataTable loading={list.isFetching} columns={cols} rows={d.results} ordering={f.values.ordering} onSort={(o) => f.set("ordering", o)} onRow={(r) => setOpen(r.id)}
          selectable={!all && (drafter || approver || can("confirm_no_issue"))} selected={sel} onSelect={(ids, on) => setSel((x) => { const n = new Set(x); ids.forEach((i) => (on ? n.add(i) : n.delete(i))); return n; })} />}
        {d && <div className="pager" style={{ borderBottom: "1px solid var(--line)" }}><span>{d.count.toLocaleString()} activities · budget {fmM(d.totals.budget)} {mu()}</span><span className="legend"><span><i style={{ background: "var(--warn-soft)", border: "1px solid var(--warn)" }} />pending approval</span></span></div>}
        <Pagination data={d} pageSize={f.values.page_size || 25} onPage={(p) => f.set("page", p)} onSize={(z) => f.set("page_size", z)} /></>}
      </Card>
      {open && <ActivityDrawer project={all ? byId((gantt ? all_.data?.rows : d?.results)?.find((r) => r.id === open)?.project_id) || project : project} id={open} ids={(gantt ? all_.data?.rows : d?.results)?.map((r) => r.id) || []} onNav={setOpen} onClose={() => { setOpen(null); refresh(); }} />}
      {ask && <Confirm tone={ask.tone} title={ask.title} text={ask.text} confirmLabel={ask.label} onClose={() => setAsk(null)} onConfirm={() => { const r = ask.run; setAsk(null); r(); }} />}
      {ret && <ReturnModal count={sel.size} onClose={() => setRet(null)} onReturn={(note) => { setRet(null); runBulk("return", { note }); }} />}
    </>
  );
}
