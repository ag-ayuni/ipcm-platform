import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { BadgeCheck, CircleDashed, ListChecks, Percent } from "lucide-react";
import { useState } from "react";
import { api, errorText } from "../../api";
import { useToast } from "../../auth";
import { Card, Confirm, DataTable, Empty, FilterBar, Loading, NiPill, Pagination, Pill, SchedTag, Stat, schedFilter } from "../../components/ui";
import { useMeta, useProject, useUrlFilters } from "../../hooks";
import { clean, fd, fmM, money, cur, mu } from "../../utils";
import ActivityDrawer from "./ActivityDrawer";
import { ActStatus, CritPill, wbsFilters } from "./Register";

const KEYS = ["q", "schedule", "window", "confirmation", "wbs_major", "wbs_sub", "critical", "activity_status", "ordering", "page", "page_size"];
const pct = (x) => `${Math.round((x || 0) * 100)}%`;

/** Activities whose readiness is No Issue: each starts Not Confirmed until the Project Director or the PCM confirms it. */
export default function NoIssue() {
  const { project, can, all, byId, both } = useProject();
  const { data: meta } = useMeta();
  const f = useUrlFilters(KEYS);
  const qc = useQueryClient();
  const toast = useToast();
  const [sel, setSel] = useState(new Set());
  const [open, setOpen] = useState(null);
  const [ask, setAsk] = useState(false);
  const [busy, setBusy] = useState(false);
  const pid = project?.id;
  const canConfirm = !all && can("confirm_no_issue");
  const params = { ...clean(f.values), status: "No Issue" };
  const stats = useQuery({ queryKey: ["actstats", pid, "ni", f.values.window || "", f.values.schedule || ""], enabled: pid != null, placeholderData: keepPreviousData,
    queryFn: () => api.get(`/projects/${pid}/activities/stats/`, { params: clean({ window: f.values.window, schedule: f.values.schedule }) }).then((r) => r.data) });
  const list = useQuery({ queryKey: ["activities", pid, "ni", params], enabled: pid != null, placeholderData: keepPreviousData,
    queryFn: () => api.get(`/projects/${pid}/activities/`, { params }).then((r) => r.data) });
  if (!project || !meta) return <Loading />;
  const n = stats.data?.no_issue, d = list.data;
  const lim = meta.settings.critical_limit ?? 2, near = meta.settings.near_critical_days ?? 10;
  const refresh = () => { qc.invalidateQueries({ queryKey: ["activities", pid] }); qc.invalidateQueries({ queryKey: ["actstats", pid] }); qc.invalidateQueries({ queryKey: ["inbox"] }); qc.invalidateQueries({ queryKey: ["portfolio"] }); };
  const confirm = async (body) => {
    setBusy(true);
    try {
      const r = await api.post(`/projects/${pid}/activities/bulk/`, { action: "confirm", ...body });
      const n = r.data.affected, k = r.data.skipped, w = (x) => `${x.toLocaleString()} activit${x === 1 ? "y" : "ies"}`;
      if (!n) toast({ tone: "warn", title: "Nothing to confirm", text: "Every activity in your selection is already confirmed." });
      else toast({ tone: "ok", title: "No Issue confirmed", text: `${w(n)} now Confirmed in your name.${k ? ` ${w(k)} were already confirmed.` : ""}` });
      setSel(new Set()); refresh();
    } catch (e) { toast(errorText(e), "bad"); } finally { setBusy(false); setAsk(false); }
  };
  const matchingOpen = f.values.confirmation === "confirmed" ? 0 : (f.values.confirmation === "not_confirmed" ? d?.count : null);
  const cols = [
    ...(all ? [{ key: "project", label: "Project", render: (r) => <Pill tone="brand">{byId(r.project_id)?.code || "—"}</Pill> }] : []),
    { key: "activity_id", label: "Activity ID", sort: "activity_id", className: "nowrap", render: (r) => <><b>{r.activity_id}</b><SchedTag s={r.schedule} />{r.data_issue && <><br /><Pill tone="bad" title="Readiness No Issue while constraints are selected">data issue</Pill></>}</> },
    { key: "name", label: "Activity name", sort: "name", className: "trunc", render: (r) => <span title={r.name}>{r.name}</span> },
    { key: "wbs_sub", label: "Work category · package", sort: "wbs_major", className: "nowrap small", render: (r) => r.wbs_major ? <>{r.wbs_major}<br /><span className="muted">{r.wbs_sub}</span></> : <span className="muted">—</span> },
    { key: "confirmation", label: "No Issue confirmation", className: "nowrap", render: (r) => <NiPill value={r.no_issue_confirmation} by={r.ni_confirmed_by} at={r.ni_confirmed_at} /> },
    { key: "confirmed_by", label: "Confirmed by", className: "nowrap small", render: (r) => r.ni_confirmed_by ? <>{r.ni_confirmed_by}<br /><span className="muted">{fd(r.ni_confirmed_at && new Date(r.ni_confirmed_at).toLocaleDateString("en-CA"))}</span></> : <span className="muted">—</span> },
    { key: "window", label: "Look-ahead", className: "nowrap small", render: (r) => [r.in_4w && "4-week", r.in_4m && "4-month"].filter(Boolean).join(" · ") || <span className="muted">—</span> },
    { key: "activity_status", label: "Activity status", sort: "activity_status", render: (r) => <ActStatus s={r.activity_status} /> },
    { key: "start", label: "Start", sort: "start", className: "nowrap", render: (r) => <>{fd(r.start)}{r.start_actual && <span className="act" title="Actual date">A</span>}</> },
    { key: "finish", label: "Finish", sort: "finish", className: "nowrap", render: (r) => <>{fd(r.finish)}{r.finish_actual && <span className="act" title="Actual date">A</span>}</> },
    { key: "critical_value", label: "Critical", sort: "critical_value", num: true, render: (r) => <CritPill v={r.critical_value} critical={r.critical} near={r.critical_value > lim && r.critical_value <= lim + near} /> },
    { key: "budget", label: `Budget (${cur()})`, sort: "budget", num: true, render: (r) => money(r.budget) },
  ];
  return (
    <>
      <div className="pagehead">
        <div><h2>No Issue confirmation</h2>
          <p className="muted small m-0">Every activity whose readiness is <b>No Issue</b> starts <b>Not Confirmed</b>. The Project Director or the PCM confirms it — one, several or all at once.</p></div>
      </div>
      <div className="stats">
        <Stat value={n?.total ?? 0} label="No Issue activities" icon={ListChecks} onClick={() => f.setMany({ confirmation: "", page: "" })} />
        <Stat value={n?.confirmed ?? 0} label="Confirmed" tone="ok" icon={BadgeCheck} onClick={() => f.setMany({ confirmation: "confirmed", page: "" })} />
        <Stat value={n?.not_confirmed ?? 0} label="Not Confirmed" tone={n?.not_confirmed ? "warn" : ""} icon={CircleDashed} onClick={() => f.setMany({ confirmation: "not_confirmed", page: "" })} />
        <Stat value={pct(n?.share)} label="confirmed" icon={Percent} meter={n?.share} title="Confirmed ÷ No Issue activities" />
      </div>
      {canConfirm ? <p className="small muted">Select activities and press <b>Confirm</b>, or confirm every Not Confirmed activity that matches the filters. Confirmation is recorded in the audit trail; if the readiness later changes from No Issue, the activity goes back to Not Confirmed.</p>
        : !all && <p className="small muted">Your role on this project does not confirm No Issue activities (the Project Director and PCM do).</p>}
      <Card flush>
        <FilterBar f={f} search="Search ID or name" filters={[
          { key: "confirmation", label: "Confirmed or not", options: [["not_confirmed", "Not Confirmed"], ["confirmed", "Confirmed"]] },
          { key: "window", label: "Any look-ahead", options: [["v4w", "Current 4-week look-ahead"], ["v4m", "Current 4-month look-ahead"]] },
          ...schedFilter(both),
          { key: "critical", label: "Critical or not", options: [["1", `Critical (≤ ${lim} days)`], ["near", `Near-critical (${lim + 1}–${lim + near} days)`], ["neg", "Below 0"]] },
          ...wbsFilters(meta, f.values.wbs_major, true),
          { key: "activity_status", label: "Any activity status", options: meta.activity_statuses.map((x) => [x, x]), more: true },
        ]} />
        {canConfirm && (sel.size > 0 || (n?.not_confirmed ?? 0) > 0) && (
          <div className="bulkbar">
            {sel.size > 0 ? <>
              <b>{sel.size} selected</b>
              <button className="btn ok" disabled={busy} onClick={() => setAsk({ ids: [...sel] })}><BadgeCheck size={15} /> Confirm selected</button>
              <button className="btn ghost" onClick={() => setSel(new Set())}>Clear selection</button>
            </> : <>
              <span className="muted">Select rows to confirm them, or</span>
              <button className="btn" disabled={busy || matchingOpen === 0} onClick={() => setAsk(true)}><BadgeCheck size={15} /> Confirm all Not Confirmed matching the filters</button>
            </>}
          </div>
        )}
        {!d ? <Loading /> : <DataTable loading={list.isFetching} columns={cols} rows={d.results} ordering={f.values.ordering} onSort={(o) => f.set("ordering", o)} onRow={(r) => setOpen(r.id)}
          empty={<Empty title={f.values.confirmation === "not_confirmed" ? "Nothing left to confirm" : "No activity with readiness No Issue matches"}>{f.values.confirmation === "not_confirmed" ? "Every No Issue activity matching these filters is confirmed." : "Try clearing a filter."}</Empty>}
          selectable={canConfirm} selected={sel} onSelect={(ids, on) => setSel((x) => { const s = new Set(x); ids.forEach((i) => (on ? s.add(i) : s.delete(i))); return s; })} />}
        {d && <div className="pager" style={{ borderBottom: "1px solid var(--line)" }}><span>{d.count.toLocaleString()} activities · budget {fmM(d.totals.budget)} {mu()}</span></div>}
        <Pagination data={d} pageSize={f.values.page_size || 25} onPage={(p) => f.set("page", p)} onSize={(z) => f.set("page_size", z)} />
      </Card>
      {open && <ActivityDrawer project={all ? byId(d?.results?.find((r) => r.id === open)?.project_id) || project : project} id={open} ids={d?.results?.map((r) => r.id) || []} onNav={setOpen} onClose={() => { setOpen(null); refresh(); }} />}
      {ask && (ask.ids
        ? <Confirm tone="ok" icon={BadgeCheck} title={`Confirm ${ask.ids.length.toLocaleString()} activit${ask.ids.length === 1 ? "y" : "ies"} as No Issue?`} confirmLabel="Confirm"
            text="They are marked Confirmed in your name, with today's date. An activity goes back to Not Confirmed if its readiness changes later."
            onClose={() => setAsk(false)} onConfirm={() => confirm({ ids: ask.ids })} />
        : <Confirm tone="ok" icon={BadgeCheck} title="Confirm all Not Confirmed activities?" confirmLabel="Confirm all"
            text="Every activity with readiness No Issue that matches the current filters and is not confirmed yet will be marked Confirmed, in your name."
            onClose={() => setAsk(false)} onConfirm={() => confirm({ all_matching: true, filters: { ...clean({ ...f.values, page: "", page_size: "", ordering: "" }), status: "No Issue", confirmation: "not_confirmed" } })} />)}
    </>
  );
}
