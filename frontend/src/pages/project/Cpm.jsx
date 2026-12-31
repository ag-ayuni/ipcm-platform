import { useQuery } from "@tanstack/react-query";
import { CalendarClock, CalendarDays, CalendarRange, CheckCircle2, Flag, Layers, Search, ShieldAlert, TrendingDown, X } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../../api";
import { GroupedBars } from "../../components/Charts";
import TimeChart, { ViewSwitch } from "../../components/TimeChart";
import { Card, Empty, Loading, Pill, SchedTag, Stat, StatusDot } from "../../components/ui";
import { useProject, useUrlFilters } from "../../hooks";
import { fd, fmM, mu } from "../../utils";
import { ActStatus, Variance } from "./Register";

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const mlabel = (iso) => (iso && iso !== "none" ? `${MON[+iso.slice(5, 7) - 1]} ${iso.slice(2, 4)}` : "No date");
const SCOPES = [
  { key: "all", label: "Whole schedule", sub: "master schedule", icon: Layers },
  { key: "4m", label: "4-month look-ahead", sub: "current month", icon: CalendarRange },
  { key: "4w", label: "4-week look-ahead", sub: "current week", icon: CalendarDays },
];
const RD = [["Uncontrolled", "var(--bad)"], ["Controlled", "var(--warn)"], ["No Issue", "var(--ok)"], ["", "var(--none)"]];
const rdKey = (s) => s || "";
const RD_CLS = { Uncontrolled: "bad", Controlled: "warn", "No Issue": "ok" };
const cpItem = (a) => ({ key: `${a.project}-${a.schedule}-${a.activity_id}`, id: a.activity_id, tag: <SchedTag s={a.schedule} />, name: a.name, start: a.start, finish: a.finish, cls: RD_CLS[a.status] || "none",
  bl: [a.bl_start, a.bl_finish], tip: <><b>{a.activity_id}</b><div>{a.name}</div><div>{fd(a.start)}{a.start_actual ? " (A)" : ""} → {fd(a.finish)}</div>
    <div>Critical {a.critical_value} · {a.activity_status} · {a.status || "readiness not set"}</div>{a.checked.length > 0 && <div>Constraints: {a.checked.join(", ")}</div>}
    {a.finish_var ? <div className="muted">Finish {a.finish_var > 0 ? "+" : ""}{a.finish_var} d vs baseline</div> : null}</> });

/** Mini stacked bar of readiness for a set of critical activities. */
function RdBar({ rows }) {
  const n = rows.length || 1;
  return <div className="cp-rdbar" aria-hidden="true">{RD.map(([k, c]) => { const v = rows.filter((r) => rdKey(r.status) === k).length; return v ? <i key={k} style={{ width: `${(v / n) * 100}%`, background: c }} /> : null; })}</div>;
}

/** Critical path: activities not completed whose “Critical” (total float) is at or below the critical float limit —
 *  for the whole master schedule, or for the current 4-month / 4-week look-ahead with that plan's own values. */
export default function Cpm() {
  const { project, all, both } = useProject();
  const pid = project?.id;
  const nav = useNavigate();
  const f = useUrlFilters(["scope", "cat", "pkg", "rd", "q", "view"]);
  const sc = ["4w", "4m"].includes(f.values.scope) ? f.values.scope : "all";
  const { data: d, isFetching } = useQuery({ queryKey: ["critpath", pid, sc], enabled: pid != null, placeholderData: (p) => p,
    queryFn: () => api.get(`/projects/${pid}/critical-path/`, { params: { scope: sc } }).then((r) => r.data) });
  const [n, setN] = useState(100);
  const { cat, pkg, rd, q } = f.values;
  const path = d?.path || [];
  const inCat = useMemo(() => path.filter((a) => (!cat || a.category === cat) && (!pkg || a.package === pkg)), [path, cat, pkg]);
  const rows = useMemo(() => inCat.filter((a) => (!rd || (rd === "none" ? !a.status : a.status === rd)) && (!q || `${a.activity_id} ${a.name}`.toLowerCase().includes(q.toLowerCase()))), [inCat, rd, q]);
  const months = useMemo(() => {
    const m = {};
    inCat.forEach((a) => { const d0 = a.start || a.finish; const k = d0 ? d0.slice(0, 7) + "-01" : "none"; const x = (m[k] ||= { month: k, Uncontrolled: 0, Controlled: 0, "No Issue": 0, "Not set": 0 }); x[a.status || "Not set"] += 1; });
    const arr = Object.values(m).sort((a, b) => a.month.localeCompare(b.month));
    return arr.map((x, i) => ({ ...x, name: arr.length > 12 && x.month !== "none" ? (i === 0 || x.month.slice(5, 7) === "01" ? mlabel(x.month) : MON[+x.month.slice(5, 7) - 1]) : mlabel(x.month) }));
  }, [inCat]);
  if (!project || !d) return <Loading />;
  const c = d.counts;
  const cats = d.categories || [];
  const selCat = cats.find((x) => x.name === cat);
  const packages = selCat ? selCat.packages : cats.flatMap((x) => x.packages.map((p) => ({ ...p, cat: x.name })));
  const pkgMax = Math.max(1, ...packages.map((p) => p.critical));
  const setScope = (k) => { f.setMany({ scope: k === "all" ? "" : k, cat: "", pkg: "" }); setN(100); };
  const pickCat = (name) => { f.setMany({ cat: cat === name ? "" : name, pkg: "" }); setN(100); };
  const pickPkg = (p) => { f.setMany({ cat: p.cat || cat, pkg: pkg === p.name ? "" : p.name }); setN(100); };
  const scrollList = () => document.getElementById("cplist")?.scrollIntoView({ behavior: "smooth" });
  const notReady = c.uncontrolled + c.controlled;
  const t0 = rows.length ? Math.min(...rows.slice(0, n).map((a) => +new Date(a.start || a.finish))) : 0;
  const t1 = rows.length ? Math.max(...rows.slice(0, n).map((a) => +new Date(a.finish || a.start))) + 86400000 : 1;
  return (
    <>
      <div className="cp-scopes" role="tablist" aria-label="Critical path scope">
        {SCOPES.map((s) => { const x = d.scopes?.[s.key] || {}; const I = s.icon; return (
          <button key={s.key} role="tab" aria-selected={sc === s.key} className={`cp-scope ${sc === s.key ? "on" : ""}`} onClick={() => setScope(s.key)}>
            <span className="ic"><I size={18} /></span>
            <span className="tx"><b>{s.label}</b><small>{(x.activities || 0).toLocaleString()} activities</small></span>
            <span className="ct"><b>{(x.critical_open ?? 0).toLocaleString()}</b><small>critical</small></span>
          </button>); })}
      </div>
      <div className="pagehead"><h2>{c.critical_open.toLocaleString()} critical activities to complete
        <span className="muted small"> · total float ≤ {d.limit} days{d.version ? ` · ${d.version.period_label} · data date ${fd(d.version.data_date)}` : ""} · {fmM(c.budget)} {mu()}</span></h2>
        {isFetching && <span className="small muted">Updating…</span>}</div>
      {!c.activities ? <Card><Empty title={sc === "all" ? "No master schedule yet" : `No current ${sc === "4w" ? "4-week" : "4-month"} look-ahead`} icon={Flag}>
        {!all && <Link to={`/p/${project.code}/imports?kind=${sc === "all" ? "ms" : sc}`}>Import it</Link>}</Empty></Card> : <>
      <div className="stats">
        <Stat value={c.critical_open} label={`critical to complete · ${c.in_progress} in progress`} tone="bad" icon={Flag} onClick={() => { f.setMany({ cat: "", pkg: "", rd: "" }); scrollList(); }} />
        <Stat value={c.near} label={`near-critical (${d.limit + 1}–${d.limit + d.near_days} days)`} tone="warn" icon={TrendingDown} />
        <Stat value={notReady} label={`not ready · ${c.uncontrolled} Uncontrolled, ${c.controlled} Controlled`} tone="bad" icon={ShieldAlert} meter={c.critical_open ? notReady / c.critical_open : 0}
          onClick={() => { f.set("rd", "Uncontrolled"); scrollList(); }} />
        <Stat value={c.no_issue} label={`ready (No Issue) · ${c.not_set} without readiness`} tone="ok" icon={CheckCircle2} meter={c.critical_open ? c.no_issue / c.critical_open : 0} onClick={() => { f.set("rd", "No Issue"); scrollList(); }} />
        <Stat value={d.project_finish ? fd(d.project_finish.finish) : "–"} label={d.project_finish ? <>{sc === "all" ? "project finish" : "last finish in this plan"}{d.project_finish.variance != null && sc === "all" && <> · <Variance d={d.project_finish.variance} /> vs baseline</>}</> : "finish"}
          icon={CalendarClock} tone={d.project_finish?.variance > 0 && sc === "all" ? "bad" : "brand"} />
      </div>

      <Card title="Critical activities by work category" actions={cat && <button className="btn sm ghost" onClick={() => f.setMany({ cat: "", pkg: "" })}><X size={14} />All categories</button>}>
        <div className="cp-cats">
          {cats.map((x) => { const sel = path.filter((a) => a.category === x.name); return (
            <button key={x.name} className={`cp-cat ${cat === x.name ? "on" : ""} ${x.critical ? "" : "zero"}`} onClick={() => pickCat(x.name)} aria-pressed={cat === x.name}>
              <span className="nm">{x.name}</span>
              <span className="big">{x.critical.toLocaleString()}<small> critical</small></span>
              <RdBar rows={sel} />
              <span className="meta">{x.near} near-critical · {x.activities.toLocaleString()} activities</span>
              {x.critical > 0 && <span className="meta">{x.budget > 0 ? `${fmM(x.budget)} ${mu()} · ` : ""}{x.uncontrolled + x.controlled} not ready</span>}
            </button>); })}
        </div>
        <div className="legend mt-2">{RD.map(([k, col]) => <span key={k}><i style={{ background: col }} />{k || "Not set"}</span>)}</div>
      </Card>

      <div className="grid2">
        <Card title={selCat ? `Work packages — ${selCat.name}` : "Work packages"}>
          <div className="cp-pkgs">
            {packages.filter((p) => p.critical || p.near || selCat).map((p) => (
              <button key={`${p.cat || cat}-${p.name}`} className={`cp-pkg ${pkg === p.name && (p.cat || cat) === (cat || p.cat) ? "on" : ""}`} onClick={() => pickPkg(p)}>
                <span className="nm">{p.name}{!selCat && <small>{p.cat}</small>}</span>
                <span className="bar"><i style={{ width: `${(p.critical / pkgMax) * 100}%` }} /></span>
                <span className="v"><b>{p.critical}</b>{p.near ? <small> +{p.near} near</small> : null}</span>
              </button>))}
            {!packages.some((p) => p.critical || p.near) && !selCat && <Empty title="No critical or near-critical work" icon={CheckCircle2} />}
          </div>
        </Card>
        <Card title={`Critical activities to complete by start month${cat ? ` — ${pkg || cat}` : ""}`}>
          {months.length ? <GroupedBars data={months} x="name" height={300} total onPick={() => scrollList()}
            series={[{ key: "Uncontrolled", name: "Uncontrolled", color: "var(--bad)", stack: "a" }, { key: "Controlled", name: "Controlled", color: "var(--warn)", stack: "a" },
              { key: "No Issue", name: "No Issue", color: "var(--ok)", stack: "a" }, { key: "Not set", name: "Not set", color: "var(--none)", stack: "a" }]} />
            : <Empty title="No critical activity to complete" icon={CheckCircle2} />}
        </Card>
      </div>

      <div id="cplist" />
      <Card title={`Critical activities (${rows.length.toLocaleString()})`} flush
        actions={<span className="row">
          <span className="searchbox"><Search size={15} /><input className="input" placeholder="Search ID or name" defaultValue={q} key={q === "" ? "e" : "q"}
            onChange={(e) => { clearTimeout(window.__cpq); const v = e.target.value; window.__cpq = setTimeout(() => f.set("q", v), 300); }} aria-label="Search critical activities" /></span>
          <select className="select w-auto" value={rd} onChange={(e) => f.set("rd", e.target.value)} aria-label="Readiness"><option value="">Any readiness</option>{["Uncontrolled", "Controlled", "No Issue"].map((x) => <option key={x}>{x}</option>)}<option value="none">Not set</option></select>
          <ViewSwitch value={f.values.view} onChange={(v) => f.set("view", v)} />
        </span>}>
        {(cat || pkg || rd || q) && <div className="chips px-3">
          {cat && <span className="chip">Work category: <b>{cat}</b><button onClick={() => f.setMany({ cat: "", pkg: "" })} aria-label="Remove work category"><X size={14} /></button></span>}
          {pkg && <span className="chip">Work package: <b>{pkg}</b><button onClick={() => f.set("pkg", "")} aria-label="Remove work package"><X size={14} /></button></span>}
          {rd && <span className="chip">Readiness: <b>{rd === "none" ? "Not set" : rd}</b><button onClick={() => f.set("rd", "")} aria-label="Remove readiness"><X size={14} /></button></span>}
          {q && <span className="chip">“{q}”<button onClick={() => f.set("q", "")} aria-label="Remove search"><X size={14} /></button></span>}
          <button className="btn sm ghost" onClick={() => f.setMany({ cat: "", pkg: "", rd: "", q: "" })}>Clear all</button></div>}
        {f.values.view === "gantt" ? <TimeChart rows={rows} count={rows.length} item={cpItem} groupBy={(a) => [a.category, a.package]} storeKey="cpgantt" title="Work category · package · activity"
          legend={[["lg-bad", "Uncontrolled"], ["lg-warn", "Controlled"], ["lg-ok", "No Issue"], ["lg-none", "Readiness not set"]]}
          onOpen={(a) => nav(sc === "all" ? `/p/${a.project}/schedule/activities?q=${encodeURIComponent(a.activity_id)}` : `/p/${a.project}/lookahead/${sc}?q=${encodeURIComponent(a.activity_id)}#activities`)} emptyTitle="No critical activity matches" />
        : rows.length ? <div className="tablewrap cp-list" style={{ maxHeight: 640 }}><table className="dt"><thead><tr>{all && <th>Project</th>}<th>Activity</th><th className="thwrap">Work category</th><th>Status</th><th>Start → Finish</th>{sc === "all" && <th className="thwrap">vs baseline</th>}<th className="num">Critical</th><th>Readiness</th><th>Constraints</th><th style={{ width: 120 }}>Timeline</th></tr></thead>
          <tbody>{rows.slice(0, n).map((a) => {
            const s = +new Date(a.start || a.finish), fi = +new Date(a.finish || a.start) + 86400000;
            return <tr key={`${a.project}-${a.activity_id}`}>{all && <td><Pill tone="brand">{a.project}</Pill></td>}
              <td className="wrapcell" style={{ minWidth: 200, maxWidth: 260 }}><Link to={sc === "all" ? `/p/${a.project}/schedule/activities?q=${encodeURIComponent(a.activity_id)}` : `/p/${a.project}/lookahead/${sc}?q=${encodeURIComponent(a.activity_id)}#activities`}><b>{a.activity_id}</b></Link><SchedTag s={a.schedule} />
                {sc === "all" && (a.in_4w ? <> <Pill tone="brand">4W</Pill></> : a.in_4m ? <> <Pill>4M</Pill></> : null)}<br /><span className="small muted">{a.name}</span></td>
              <td className="wbscell">{a.category}<br /><span className="muted">{a.package}</span></td>
              <td><ActStatus s={a.activity_status} /></td>
              <td className="nowrap small">{fd(a.start)}{a.start_actual && <span className="act">A</span>}<br /><span className="muted">→ {fd(a.finish)}</span></td>
              {sc === "all" && <td><Variance d={a.finish_var} /></td>}
              <td className="num"><Pill tone="bad">{a.critical_value}</Pill></td><td>{a.status ? <StatusDot status={a.status} /> : <span className="muted">—</span>}</td>
              <td className="wrapcell cons small">{a.checked.join(", ") || "—"}</td>
              <td style={{ width: 120, minWidth: 120 }}><div className="gantt"><span style={{ left: `${((s - t0) / (t1 - t0)) * 100}%`, width: `${Math.max(1.5, ((fi - s) / (t1 - t0)) * 100)}%` }} className={a.activity_status === "In Progress" ? "on" : ""} /></div></td></tr>;
          })}</tbody></table></div> : <Empty title="No critical activity matches" icon={Flag} />}
        {f.values.view !== "gantt" && rows.length > n && <div className="pager"><button className="btn sm" onClick={() => setN(n + 200)}>Show more ({rows.length - n} more)</button></div>}
      </Card>
      </>}
    </>
  );
}
