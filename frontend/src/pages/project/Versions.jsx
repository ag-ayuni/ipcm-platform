import { wbsFilters } from "./Register";
import TimeChart, { useAllRows, ViewSwitch } from "../../components/TimeChart";
import PlanVsActual from "../../components/PlanVsActual";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ArrowLeftRight, ArrowRight, Camera, Download, Flag, GitCompareArrows, Layers, ListChecks, Star, Upload } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, download, errorText } from "../../api";
import { useToast } from "../../auth";
import { Card, Confirm, DataTable, Field, Overlay, OHead, Empty, FilterBar, Loading, Pagination, Pill, ReadinessBar, ReadinessLegend, SchedTag, Stat, StatusDot } from "../../components/ui";
import { useMeta, useProject, useUrlFilters } from "../../hooks";
import { clean, fd, fdt, fmM, money, mu } from "../../utils";

const KINDS = [["4w", "4-week look-ahead", "weekly"], ["4m", "4-month look-ahead", "monthly"], ["ms", "Master schedule", "baseline reference"]];
const status = (v) => Object.fromEntries(Object.entries(v.stats?.by_status || {}).map(([k, x]) => [k, x.value]));

/** Every imported master schedule, weekly 4-week and monthly 4-month look-ahead, kept as a version for reference and comparison. */
export default function Versions() {
  const { project, can, both } = useProject();
  const [sp, setSp] = useSearchParams();
  const kind = sp.get("kind") || "4w";
  const view = sp.get("v"), a = sp.get("a"), b = sp.get("b");
  const set = (x) => setSp(clean({ kind, ...x }));
  const { data } = useQuery({ queryKey: ["versions", project?.id], enabled: project != null, queryFn: () => api.get(`/projects/${project.id}/versions/`).then((r) => r.data) });
  const [pick, setPick] = useState([]);
  const [base, setBase] = useState(null);
  const toast = useToast();
  const qc = useQueryClient();
  const [withOf, setWithOf] = useState(null);
  if (!project || !data) return <Loading label="Loading the versions…" />;
  const tabs = <div className="seg mb-3" role="tablist">{KINDS.map(([k, l]) => <button key={k} role="tab" aria-selected={kind === k} className={kind === k ? "on" : ""} onClick={() => { setPick([]); set({ kind: k }); }}>{l}{` (${data.by_kind[k] || 0})`}</button>)}</div>;
  if (view) return <VersionLines project={project} id={view} onBack={() => set({})} />;
  if (a && b) return <Compare project={project} a={a} b={b} list={data.results.filter((v) => v.kind === kind || (kind !== "ms" && v.kind !== "ms"))} onBack={() => set({})} onPick={(x, y) => set({ a: x, b: y })} />;
  const list = data.results.filter((v) => v.kind === kind);
  const cur = data.current[kind];
  const toggle = (id) => setPick((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p.slice(-1), id]));
  const doBaseline = async () => {
    try { await api.post(`/projects/${project.id}/versions/${base.id}/baseline/`); toast(`${base.label} is now the baseline; every variance was recalculated against it.`, "ok", { title: "Baseline set" }); setBase(null); qc.invalidateQueries(); }
    catch (e) { toast(errorText(e), "bad"); }
  };
  const ordered = pick.map((id) => list.find((v) => v.id === id)).filter(Boolean).sort((x, y) => (x.period + x.revision > y.period + y.revision ? 1 : -1));
  return (
    <>
      <div className="pagehead"><h2>Versions & comparison <span className="muted small">· compare any two versions</span></h2>
        {(can("import_lookahead") || can("import_master") || can("lock_imports")) && <Link className="btn primary" to={`/p/${project.code}/imports?kind=${kind}`}><Upload />Import a new {kind === "ms" ? "master schedule" : kind === "4w" ? "week" : "month"}</Link>}</div>
      {tabs}
      {pick.length > 0 && <div className="bulkbar"><b>{pick.length} selected</b>
        <button className="btn primary" disabled={pick.length !== 2} onClick={() => set({ a: ordered[0].id, b: ordered[1].id })}><GitCompareArrows />Compare {pick.length === 2 ? `${ordered[0].period_label} → ${ordered[1].period_label}` : "(select two)"}</button>
        <button className="btn ghost" onClick={() => setPick([])}>Clear</button></div>}
      <Card flush>
        {list.length ? <div className="tablewrap mh-none"><table className="dt"><thead><tr><th style={{ width: 36 }} /><th>Period</th><th>File</th><th className="num">Activities</th><th className="num">Budget ({mu()})</th>{kind !== "ms" && <th style={{ minWidth: 200 }}>Readiness (budget)</th>}<th className="num">Critical</th><th>Imported</th><th /></tr></thead>
          <tbody>{list.map((v) => <tr key={v.id} className={v.superseded ? "muted" : ""}>
            <td><input type="checkbox" aria-label={`Select ${v.label}`} checked={pick.includes(v.id)} onChange={() => toggle(v.id)} /></td>
            <td className="nowrap"><b>{v.period_label}</b>{v.revision > 1 && <span className="small muted"> · rev {v.revision}</span>}<SchedTag s={v.schedule} /><br />
              {cur?.id === v.id && <Pill tone="ok">current</Pill>} {v.is_baseline && <Pill tone="brand"><Star size={11} /> baseline</Pill>} {v.superseded && <Pill>superseded</Pill>}</td>
            <td className="wrapcell small">{v.file_name}<br /><span className="muted">data date {fd(v.data_date)}</span>{v.note && <><br /><span className="muted">{v.note}</span></>}</td>
            <td className="num">{(v.stats.rows || 0).toLocaleString()}</td><td className="num">{fmM(v.stats.budget)}</td>
            {kind !== "ms" && <td><ReadinessBar status={status(v)} total={v.stats.budget || 0} /></td>}
            <td className="num">{v.stats.critical ?? "–"}</td>
            <td className="small nowrap">{fdt(v.imported_at)}<br /><span className="muted">{v.imported_by}</span></td>
            <td className="nowrap"><button className="btn sm" onClick={() => set({ v: v.id })}>Open</button>
              {list.length > 1 && <button className="btn sm ghost" title="Compare this version with another one" onClick={() => setWithOf(v)}><GitCompareArrows />Compare</button>}
              {kind === "ms" && can("lock_imports") && !v.is_baseline && <button className="btn sm ghost" onClick={() => setBase(v)}>Set as baseline</button>}</td></tr>)}</tbody></table></div>
          : <Empty title="No version yet" icon={Layers}>Import a {kind === "ms" ? "master schedule" : kind === "4w" ? "4-week look-ahead every week" : "4-month look-ahead every month"} to start.</Empty>}
      </Card>
      {kind !== "ms" && <div className="mt-2"><ReadinessLegend /></div>}
      <p className="small muted">Select two versions to compare them (for example last week and this week). Importing the same {kind === "4w" ? "week" : kind === "4m" ? "month" : "period"} again adds a revision; the latest revision is used and the earlier one stays here.</p>
      {withOf && <CompareWith v={withOf} list={list} label={(x) => `${x.period_label}${x.revision > 1 ? ` · rev ${x.revision}` : ""} · ${x.schedule === "ext" ? "External" : "Internal"}${x.superseded ? " · superseded" : ""}`}
        older={(x, y) => (x.period + String(x.revision).padStart(3, "0") < y.period + String(y.revision).padStart(3, "0"))}
        onClose={() => setWithOf(null)} onGo={(x, y) => { setWithOf(null); set({ a: x.id, b: y.id }); }} />}
      {base && <Confirm title={`Set ${base.label} as the baseline?`} text="Baseline start, finish, budget and Critical values of every activity are replaced by this version's. Variances are recalculated." confirmLabel="Set as baseline" onClose={() => setBase(null)} onConfirm={doBaseline} />}
    </>
  );
}

function VersionLines({ project, id, onBack }) {
  const { data } = useQuery({ queryKey: ["vhead", id], queryFn: () => api.get(`/projects/${project.id}/versions/${id}/`, { params: { page_size: 1 } }).then((r) => r.data) });
  if (!data) return <Loading />;
  const v = data.version;
  return (
    <>
      <div className="pagehead"><h2><button className="btn sm ghost" onClick={onBack}><ArrowLeft />Versions</button> {v.label}</h2><span className="small muted">{v.file_name} · imported {fdt(v.imported_at)} by {v.imported_by}{v.is_baseline ? " · baseline" : ""}{v.superseded ? " · superseded" : ""}</span></div>
      <VersionLinesTable project={project} id={id} />
    </>
  );
}

/** The activities of one imported version, as they were in its file, with filters. */
export function VersionLinesTable({ project, id, all }) {
  const { data: meta } = useMeta();
  const f = useUrlFilters(["q", "wbs_major", "wbs_sub", "status", "column", "page", "page_size", "view"]);
  const gantt = f.values.view === "gantt";
  const params = clean({ q: f.values.q, wbs_major: f.values.wbs_major, wbs_sub: f.values.wbs_sub, status: f.values.status, column: f.values.column, page: f.values.page, page_size: f.values.page_size });
  const all_ = useAllRows(`vlines-${id}`, `/projects/${project.id}/versions/${id}/`, clean({ ...params, page: "", page_size: "" }), !!id && gantt && !all);
  const { data } = useQuery({ queryKey: ["vlines", id, params], enabled: !!id, queryFn: () => api.get(`/projects/${project.id}/versions/${id}/`, { params }).then((r) => r.data), placeholderData: keepPreviousData });
  if (all || !id) return <Card><Empty title="Open a single project to list its activities" /></Card>;
  if (!data || !meta) return <Loading />;
  const v = data.version, la = v.kind !== "ms";
  const cols = [
    { key: "activity_id", label: "Activity", render: (r) => <><b>{r.activity_id}</b><SchedTag s={v.schedule} /><br /><span className="small muted">{r.name}</span></>, className: "wrapcell" },
    { key: "wbs", label: "Work category · package", className: "nowrap small", render: (r) => r.wbs_major ? <>{r.wbs_major}<br /><span className="muted">{r.wbs_sub}</span></> : "—" },
    { key: "budget", label: `Budget (${mu()})`, num: true, render: (r) => money(r.budget) },
    { key: "start", label: "Start", className: "nowrap", render: (r) => <>{fd(r.start)}{r.start_actual && <span className="act">A</span>}</> },
    { key: "finish", label: "Finish", className: "nowrap", render: (r) => <>{fd(r.finish)}{r.finish_actual && <span className="act">A</span>}</> },
    { key: "critical_value", label: "Critical", num: true, render: (r) => r.critical_value ?? "–" },
    { key: "activity_status", label: "Activity status", render: (r) => r.activity_status || "—" },
    ...(la ? [{ key: "status", label: "Readiness", render: (r) => <>{<StatusDot status={r.status} />}{r.status === "No Issue" && r.flags.length > 0 && <><br /><Pill tone="bad">data issue</Pill></>}</> },
      { key: "flags", label: "Constraints · remarks · action date", className: "wrapcell small", render: (r) => (r.constraints || []).length
        ? r.constraints.map((c) => <div key={c.key}><b>{c.label}</b>{c.remarks ? ` — ${c.remarks}` : <span className="muted"> — no remarks</span>}{c.date ? <span className="muted"> · {fd(c.date)}</span> : ""}</div>) : "—" }] : []),
  ];
  return (
    <Card flush>
      <FilterBar f={f} search="Search ID or name" filters={[...wbsFilters(meta, f.values.wbs_major), ...(la ? [{ key: "status", label: "Any readiness", options: [["No Issue", "No Issue"], ["Controlled", "Controlled"], ["Uncontrolled", "Uncontrolled"], ["(blank)", "Not set"]] },
        { key: "column", label: "Any constraint", options: meta.constraint_columns.map((c) => [c.key, c.label]) }] : [])]} extra={<ViewSwitch value={f.values.view} onChange={(x) => f.set("view", x)} />} />
      {gantt ? <TimeChart rows={all_.data?.rows} count={all_.data?.count} loading={all_.isFetching} progress={all_.progress} groupBy={(r) => [r.wbs_major || "Not assigned", r.wbs_sub || "Not assigned"]} storeKey="vgantt"
        title="Work category · package · activity" emptyTitle="No activity matches"
        item={(r) => ({ key: r.activity_id, id: r.activity_id, tag: <SchedTag s={v.schedule} />, name: r.name, start: r.start, finish: r.finish,
          cls: la ? ({ Uncontrolled: "bad", Controlled: "warn", "No Issue": "ok" }[r.status] || "none") : r.activity_status === "Completed" ? "ok" : r.activity_status === "In Progress" ? "brand" : "sky",
          tip: <><b>{r.activity_id}</b><div>{r.name}</div><div>{fd(r.start)}{r.start_actual ? " (A)" : ""} → {fd(r.finish)}{r.finish_actual ? " (A)" : ""}</div><div>{r.activity_status}{la ? ` · ${r.status || "readiness not set"}` : ""} · Critical {r.critical_value ?? "–"}</div>{la && r.flags.length > 0 && <div>Constraints: {r.flags.join(", ")}</div>}</> })}
        legend={la ? [["lg-bad", "Uncontrolled"], ["lg-warn", "Controlled"], ["lg-ok", "No Issue"], ["lg-none", "Not set"]] : [["lg-sky", "Not Started"], ["lg-brand", "In Progress"], ["lg-ok", "Completed"]]} />
      : <><DataTable columns={cols} rows={data.results} />
      <Pagination data={data} pageSize={f.values.page_size || 25} onPage={(p) => f.set("page", p)} onSize={(z) => f.set("page_size", z)} /></>}
    </Card>
  );
}

const CHANGE = { added: ["ok", "added"], removed: ["bad", "removed"], changed: ["warn", "changed"] };

function Compare({ project, a, b, list, onBack, onPick }) {
  const { data: d } = useQuery({ queryKey: ["vcompare", a, b], queryFn: () => api.get(`/projects/${project.id}/versions/compare/`, { params: { a, b } }).then((r) => r.data) });
  const [type, setType] = useState("changed");
  const [field, setField] = useState("");
  const [n, setN] = useState(200);
  const rows = useMemo(() => (d?.rows || []).filter((r) => (!type || r.change === type) && (!field || r.diffs.some((x) => x.field === field))), [d, type, field]);
  if (!d) return <Loading />;
  const c = d.counts;
  const Side = ({ v, label }) => <Card title={<>{label}: {v.label}</>}>
    <div className="mini3 mb-2"><div><span>Activities</span><b>{v.activities.toLocaleString()}</b></div><div><span>Budget ({mu()})</span><b>{fmM(v.budget)}</b></div><div><span>Critical (this file)</span><b>{v.critical}</b></div></div>
    {v.kind !== "ms" && <ReadinessBar status={Object.fromEntries(Object.entries(v.by_status).map(([k, x]) => [k, x.value]))} total={v.budget} />}
    <p className="small muted mt-2">{v.file_name} · data date {fd(v.data_date)}</p>
  </Card>;
  return (
    <>
      <div className="pagehead"><h2><button className="btn sm ghost" onClick={onBack}><ArrowLeft />Versions</button> Compare {d.a.period_label} <ArrowRight size={16} /> {d.b.period_label}</h2>
        <button className="btn" onClick={() => download(`/reports/${project.id}/plan-compare.xlsx`, { a, b })}><Download />Excel</button></div>
      <Pickers list={list} a={a} b={b} onPick={onPick} label={(x) => `${x.kind_label} · ${x.period_label}${x.revision > 1 ? ` · rev ${x.revision}` : ""} · ${x.schedule === "ext" ? "EXT" : "INT"}`} />
      <div className="vcmp"><Side v={d.a} label="From" /><Side v={d.b} label="To" /></div>
      <Numbers rows={planNumbers(d)} money />
      {d.pva ? <PlanVsActual d={d.pva} project={project} />
        : d.a.kind !== "ms" && <p className="small muted">Actual vs planned is shown when the “To” file has a later data date than the “From” file.</p>}
      <div className="stats">
        <Stat value={d.common.toLocaleString()} label="activities in both" icon={Layers} />
        <Stat value={c.added || 0} label="added" tone="ok" icon={ListChecks} onClick={() => setType("added")} />
        <Stat value={c.removed || 0} label="no longer listed" tone="bad" icon={ListChecks} onClick={() => setType("removed")} />
        <Stat value={c.status || 0} label="readiness changed" tone="warn" icon={GitCompareArrows} onClick={() => { setType("changed"); setField("status"); }} />
        <Stat value={c.flags || 0} label="constraints changed" tone="warn" icon={GitCompareArrows} onClick={() => { setType("changed"); setField("flags"); }} />
        <Stat value={`${c.became_critical || 0} / ${c.left_critical || 0}`} label="became / no longer critical" tone="bad" icon={Flag} onClick={() => { setType("changed"); setField("critical_value"); }} />
        <Stat value={(c.start || 0) + (c.finish || 0)} label="start or finish changed" icon={GitCompareArrows} onClick={() => { setType("changed"); setField("finish"); }} />
      </div>
      {d.moves.length > 0 && <Card title="Readiness movements (activities in both versions)" flush>
        <div className="tablewrap mh-none"><table className="dt"><thead><tr><th>From</th><th /><th>To</th><th className="num">Activities</th></tr></thead>
          <tbody>{d.moves.map((m, i) => <tr key={i}><td><StatusDot status={m.from === "Not set" ? "" : m.from} /></td><td><ArrowRight size={14} /></td><td><StatusDot status={m.to === "Not set" ? "" : m.to} /></td><td className="num">{m.n}</td></tr>)}</tbody></table></div>
      </Card>}
      <Card title={`Differences (${rows.length.toLocaleString()})`} flush actions={<span className="row">
        <select className="select w-auto" value={type} onChange={(e) => setType(e.target.value)} aria-label="Change"><option value="">All</option><option value="changed">Changed</option><option value="added">Added</option><option value="removed">No longer listed</option></select>
        <select className="select w-auto" value={field} onChange={(e) => setField(e.target.value)} aria-label="Field"><option value="">Any field</option>
          {[["status", "Readiness"], ["flags", "Constraints"], ["start", "Start"], ["finish", "Finish"], ["budget", "Budget"], ["critical_value", "Critical"], ["activity_status", "Activity status"], ["action_date", "Action date"]].map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></span>}>
        {rows.length ? <div className="tablewrap mh-none"><table className="dt"><thead><tr><th>Activity</th><th>Change</th><th>What changed</th></tr></thead>
          <tbody>{rows.slice(0, n).map((r) => <tr key={r.activity_id}><td className="wrapcell"><Link to={`/p/${project.code}/schedule/activities?q=${encodeURIComponent(r.activity_id)}`}><b>{r.activity_id}</b></Link><br /><span className="small muted">{r.name}</span></td>
            <td><Pill tone={CHANGE[r.change][0]}>{CHANGE[r.change][1]}</Pill></td>
            <td className="wrapcell small">{r.diffs.length ? r.diffs.map((x, i) => <div key={i}><b>{x.label}:</b> {x.from || "—"} <ArrowRight size={12} /> {x.to || "—"}</div>) : r.change === "added" ? `Readiness ${r.b.status || "not set"}` : `Was ${r.a.status || "not set"}`}</td></tr>)}</tbody></table></div>
          : <Empty title="No difference of this kind" icon={GitCompareArrows} />}
        {rows.length > n && <div className="pager"><button className="btn sm" onClick={() => setN(n + 500)}>Show more ({rows.length - n} more)</button></div>}
        {d.truncated && <p className="small muted px-3">The first 3,000 differences are listed.</p>}
      </Card>
    </>
  );
}

/** Measure | From | To | Difference — the numbers of two versions side by side. */
function Numbers({ rows, title = "Key numbers", money }) {
  return (
    <Card title={title} flush>
      <div className="tablewrap mh-none"><table className="dt cmp-num"><thead><tr><th>Measure</th><th className="num">From</th><th className="num">To</th><th className="num">Difference</th><th className="num">Change</th></tr></thead>
        <tbody>{rows.map((r) => {
          if (r.head) return <tr key={r.head} className="cmp-head"><td colSpan={5}>{r.head}</td></tr>;
          const dlt = (r.to ?? 0) - (r.from ?? 0);
          const pct = r.from ? Math.round((100 * dlt) / Math.abs(r.from)) : null;
          const good = r.good === "down" ? dlt < 0 : r.good === "up" ? dlt > 0 : null;
          const tone = !dlt || good === null ? "" : good ? "t-ok" : "t-bad";
          const f = r.money ? fmM : (x) => (x ?? 0).toLocaleString(undefined, { maximumFractionDigits: 1 });
          return <tr key={r.label}><td>{r.label}</td><td className="num">{f(r.from)}</td><td className="num"><b>{f(r.to)}</b></td>
            <td className={`num ${tone}`}><b>{dlt > 0 ? "▲ +" : dlt < 0 ? "▼ " : ""}{dlt ? f(dlt) : "—"}</b></td><td className={`num small ${tone}`}>{pct !== null && dlt ? `${pct > 0 ? "+" : ""}${pct}%` : ""}</td></tr>;
        })}</tbody></table></div>
      <p className="small muted px-3">Green is an improvement, red a deterioration{money ? `; amounts in ${mu()}` : ""}.</p>
    </Card>
  );
}

function planNumbers(d) {
  const A = d.a, B = d.b, st = ["No Issue", "Controlled", "Uncontrolled", "Not set"].filter((x) => A.by_status[x] || B.by_status[x]);
  const good = { "No Issue": "up", Controlled: "down", Uncontrolled: "down" };
  const rows = [{ head: "Scope" }, { label: "Activities", from: A.activities, to: B.activities }, { label: `Budget (${mu()})`, from: A.budget, to: B.budget, money: true },
    { label: "Critical activities (in the file)", from: A.critical, to: B.critical, good: "down" }];
  if (A.completed != null) rows.push({ label: "Not started", from: A.not_started, to: B.not_started }, { label: "In progress", from: A.in_progress, to: B.in_progress }, { label: "Completed", from: A.completed, to: B.completed, good: "up" });
  if (A.kind !== "ms") {
    rows.push({ head: "Readiness — activities" }, ...st.map((x) => ({ label: x, from: A.by_status[x]?.count || 0, to: B.by_status[x]?.count || 0, good: good[x] })));
    rows.push({ head: `Readiness — value (${mu()})` }, ...st.map((x) => ({ label: x, from: A.by_status[x]?.value || 0, to: B.by_status[x]?.value || 0, money: true, good: good[x] })));
    rows.push({ head: "Constraints ticked" }, ...Object.keys(A.flags).map((k) => ({ label: k, from: A.flags[k] || 0, to: B.flags[k] || 0, good: "down" })));
    if (A.cu != null) rows.push({ head: "Controlled / Uncontrolled data" }, { label: "Controlled / Uncontrolled activities", from: A.cu, to: B.cu, good: "down" },
      { label: "Constraints ticked on them", from: A.cu_constraints, to: B.cu_constraints, good: "down" },
      { label: "… with their own remarks", from: A.cu_remarks, to: B.cu_remarks, good: "up" }, { label: "… with their own action date", from: A.cu_action_date, to: B.cu_action_date, good: "up" });
  }
  return rows;
}

function Pickers({ list, a, b, onPick, label }) {
  const opts = list.map((x) => <option key={x.id} value={x.id}>{label(x)}</option>);
  return (
    <div className="cmp-pick mb-3">
      <Field label="From (reference)" htmlFor="cmp_a"><select id="cmp_a" className="select" value={a} onChange={(e) => onPick(e.target.value, b)}>{opts}</select></Field>
      <button className="btn ghost" title="Swap the two versions" aria-label="Swap the two versions" onClick={() => onPick(b, a)}><ArrowLeftRight /></button>
      <Field label="To" htmlFor="cmp_b"><select id="cmp_b" className="select" value={b} onChange={(e) => onPick(a, e.target.value)}>{opts}</select></Field>
    </div>
  );
}

/** “Compare” on one version: pick the other one (the previous version by default). */
function CompareWith({ v, list, label, older, onClose, onGo }) {
  const others = list.filter((x) => x.id !== v.id);
  const prev = others.find((x) => older(x, v)) || others[0];
  const [o, setO] = useState(prev?.id);
  const other = others.find((x) => String(x.id) === String(o));
  const go = () => { if (!other) return; const [x, y] = older(other, v) ? [other, v] : [v, other]; onGo(x, y); };
  return (
    <Overlay kind="modal" onClose={onClose} label="Compare versions">
      <OHead onClose={onClose} icon={GitCompareArrows} eyebrow="Compare" title={label(v)} />
      <div className="ov-body">
        <Field label="Compare with" htmlFor="cw" hint="The older of the two is the reference (From).">
          <select id="cw" className="select" value={o || ""} onChange={(e) => setO(e.target.value)}>{others.map((x) => <option key={x.id} value={x.id}>{label(x)}{x.id === prev?.id ? " — previous" : ""}</option>)}</select></Field>
      </div>
      <div className="ov-foot"><button className="btn ghost" onClick={onClose}>Cancel</button><button className="btn primary" disabled={!other} onClick={go}><GitCompareArrows />Compare</button></div>
    </Overlay>
  );
}
