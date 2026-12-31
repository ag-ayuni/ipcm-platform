import { keepPreviousData, useQuery } from "@tanstack/react-query";
import PlanVsActual from "../../components/PlanVsActual";
import { AlertTriangle, BadgeCheck, CheckCircle2, CircleSlash, Flag, Download, ShieldAlert, Wrench } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, download } from "../../api";
import { Donut, GroupedBars, ReadinessBars } from "../../components/Charts";
import { Card, Empty, Loading, Pill, ReadinessBar, ReadinessLegend, SchedTag, Stat, StatusDot } from "../../components/ui";
import { useMeta, useProject, useUrlFilters } from "../../hooks";
import PlanActivities from "./PlanActivities";
import { VersionLinesTable } from "./Versions";
import { STATUS_COLORS, mu } from "../../utils";
import { clean, fd, fmM, ORDER, pct } from "../../utils";

const HZ = { "4w": "v4w", "4m": "v4m" };
const TONE = { "No Issue": "ok", Controlled: "warn", Uncontrolled: "bad", "Not set": "" };
const ICON = { "No Issue": CheckCircle2, Controlled: Wrench, Uncontrolled: ShieldAlert, "Not set": CircleSlash };

export default function Summary() {
  const { hz } = useParams();
  const horizon = HZ[hz] || "v4m";
  const { project, all, projects, both } = useProject();
  const { data: meta } = useMeta();
  const f = useUrlFilters(["version", "preview", "week1", "column", "flag", "status", "critical", "approval", "page"]);
  const nav = useNavigate();
  const { data: s, isLoading } = useQuery({
    queryKey: ["summary", project?.id, horizon, f.values.version, f.values.preview, f.values.week1], enabled: !!project, placeholderData: keepPreviousData,
    queryFn: () => api.get(`/projects/${project.id}/summary/`, { params: { horizon, ...clean({ version: f.values.version, preview: f.values.preview, week1: f.values.week1 }) } }).then((r) => r.data),
  });
  if (!project || isLoading || !s || !meta) return <Loading />;
  const kindLabel = hz === "4w" ? "4-week" : "4-month";
  if (!s.activities && !s.versions?.length && !all) return <Card><Empty title={`No ${kindLabel} look-ahead imported yet`}><Link to={`/p/${project.code}/imports?kind=${hz}`}>Import the {kindLabel} look-ahead</Link></Empty></Card>;
  const src = s.version || s.current;
  const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const plabel = (p) => (hz === "4w" ? `Week of ${fd(p).slice(0, 6)}` : `${MON[+p.slice(5, 7) - 1]} ${p.slice(0, 4)}`);
  const old = !!s.version && s.version.id !== s.current?.id;
  const go = (x) => { f.setMany({ ...x, page: "" }); document.getElementById("activities")?.scrollIntoView({ behavior: "smooth" }); };
  return (
    <>
      <div className="pagehead"><h2>{src ? src.period_label : kindLabel}{s.version ? <SchedTag s={s.version.schedule} /> : s.currents?.length > 1 ? <span className="schedtag both">INT + EXT</span> : s.currents?.[0] ? <SchedTag s={s.currents[0].schedule} /> : null} <span className="muted small">· {s.activities.toLocaleString()} activities · {fmM(s.total)} {mu()}{s.window ? ` · data date ${fd(s.window.from)}` : ""}</span></h2>
        <span className="row">
          {!all && s.versions.length > 0 && <select className="select w-auto" value={f.values.version || ""} onChange={(e) => f.set("version", e.target.value)} aria-label="Version">
            <option value="">Current — {s.current?.period_label} ({s.currents?.length > 1 ? "Internal + External" : s.current?.schedule === "ext" ? "External" : "Internal"})</option>
            {s.versions.filter((v) => v.id !== s.current?.id || (both && s.currents?.length > 1)).map((v) => <option key={v.id} value={v.id}>{`${v.schedule === "ext" ? "External" : "Internal"} · `}{v.period_label}{v.revision > 1 ? ` · rev ${v.revision}` : ""}{v.superseded ? " (superseded)" : ""}</option>)}
          </select>}
          {!all && <Link className="btn" to={`/p/${project.code}/schedule/versions?kind=${hz}`}>Compare versions</Link>}
          <button className="btn" onClick={() => download(`/reports/${project.id}/summary.xlsx`, clean({ horizon, version: f.values.version }))}><Download />Excel</button></span></div>
      {old && <div className="banner warn"><span><b>Earlier version:</b> {s.version.label}. <button className="btn sm" onClick={() => f.set("version", "")}>Back to the current {hz === "4w" ? "week" : "month"}</button></span></div>}
      {!s.version && s.pending_changes > 0 && <div className="row" style={{ margin: "0 0 14px" }}><label className="check"><input type="checkbox" checked={f.values.preview === "1"} onChange={(e) => f.set("preview", e.target.checked ? "1" : "")} />Include {s.pending_changes} change{s.pending_changes > 1 ? "s" : ""} awaiting approval</label></div>}
      <div className="stats">
        {ORDER.filter((k) => k !== "Not set" || s.by_status[k]?.count).map((k) => <Stat key={k} value={(s.by_status[k]?.count || 0).toLocaleString()} label={`${k} · ${fmM(s.by_status[k]?.value)} ${mu()} (${pct(s.by_status[k]?.value || 0, s.total)})`} tone={TONE[k]}
          icon={ICON[k]} meter={s.activities ? (s.by_status[k]?.count || 0) / s.activities : 0} onClick={s.version || all ? undefined : () => go({ status: k === "Not set" ? "(blank)" : k })} />)}
        {s.no_issue_confirmation && s.no_issue_confirmation.total > 0 && <Stat value={`${s.no_issue_confirmation.confirmed.toLocaleString()} / ${s.no_issue_confirmation.total.toLocaleString()}`}
          label={`No Issue confirmed · ${s.no_issue_confirmation.not_confirmed.toLocaleString()} not confirmed yet (${fmM(s.no_issue_confirmation.value_not_confirmed)} ${mu()})`}
          tone={s.no_issue_confirmation.not_confirmed ? "warn" : "ok"} icon={BadgeCheck} meter={s.no_issue_confirmation.share}
          title="No Issue activities Confirmed by the Project Manager (or automatically after 24 hours) — click to list the ones not Confirmed yet" onClick={all ? undefined : () => go({ confirmation: "open" })} />}
        <Stat value={s.critical.count} label={`critical · ${s.critical_at_risk_count} not ready`} tone="bad" icon={Flag} onClick={s.version || all ? undefined : () => go({ critical: "1" })} />
        {s.data_issues > 0 && <Stat value={s.data_issues} label="data validation issues — No Issue with constraints selected" tone="bad" icon={AlertTriangle} onClick={s.version ? undefined : () => go({ flag: "issue" })} />}
      </div>
      {!s.version && !all && s.plan_vs_actual && <PlanVsActual d={s.plan_vs_actual} project={project} compact />}
      <div className="grid2">
        <Card title="Readiness"><Donut data={ORDER.map((k) => ({ name: k, value: s.by_status[k]?.count || 0, color: STATUS_COLORS[k] })).filter((x) => x.value > 0)} centerLabel="activities" />
          <div className="mt-2"><span className="small muted">Budget</span><ReadinessBar status={Object.fromEntries(Object.entries(s.by_status).map(([k, v]) => [k, v.value]))} total={s.total} /></div><div className="mt-2"><ReadinessLegend /></div></Card>
        {s.portfolio && s.by_project?.length ? <Card title="Readiness by project">
          <GroupedBars horizontal money total data={s.by_project.map((p) => ({ name: p.code, "No Issue": p.ok, Controlled: p.controlled, Uncontrolled: p.uncontrolled, "Not set": Math.max(0, p.total - p.ok - p.controlled - p.uncontrolled) }))} x="name"
            series={[{ key: "No Issue", name: "No Issue", color: "var(--ok)", stack: "a" }, { key: "Controlled", name: "Controlled", color: "var(--warn)", stack: "a" }, { key: "Uncontrolled", name: "Uncontrolled", color: "var(--bad)", stack: "a" }, { key: "Not set", name: "Not set", color: "var(--none)", stack: "a" }]}
            height={Math.max(220, s.by_project.length * 44 + 70)} onPick={(code) => projects.some((p) => p.code === code) && nav(`/p/${code}/lookahead/${hz}`)} /></Card>
        : <Card title={hz === "4w" ? "Budget by start week" : "Budget by start month"}>{s.periods.length ? <ReadinessBars rows={s.periods.map((p) => ({ name: plabel(p.period), ...p.status }))} /> : <Empty title="No dates" />}</Card>}
      </div>
      <Card title="Constraints" flush actions={<Link className="btn sm" to={`/p/${project.code}/constraints-management?horizon=${horizon}`}>Constraints Management</Link>}>
        {s.column_actions.length ? <div className="tablewrap mh-none"><table className="dt"><thead><tr><th>Constraint</th><th className="num">Activities</th><th className="num">Controlled</th><th className="num">Uncontrolled</th><th className="num">Critical</th>
          <th className="num">No action date</th><th className="num">Action date passed</th><th>Next action date</th></tr></thead>
          <tbody>{s.column_actions.map((c) => <tr key={c.key} className={s.version ? "" : "click"} onClick={() => { if (!s.version) go({ column: c.key, flag: "" }); }}>
            <td><b>{c.name}</b></td><td className="num">{c.activities}</td><td className="num">{c.controlled}</td><td className="num">{c.uncontrolled}</td>
            <td className="num">{c.critical ? <Pill tone="bad">{c.critical}</Pill> : 0}</td>
            <td className="num">{c.without_date ? <Pill tone="warn">{c.without_date}</Pill> : 0}</td><td className="num">{c.overdue ? <Pill tone="bad">{c.overdue}</Pill> : 0}</td>
            <td className="nowrap">{fd(c.next_due) || "—"}</td></tr>)}</tbody></table></div>
          : <Empty title="No constraints in this plan" />}
        {s.no_column.Controlled + s.no_column.Uncontrolled > 0 && <p className="small muted px-3">{s.no_column.Controlled + s.no_column.Uncontrolled} Controlled / Uncontrolled activities have no constraint selected{s.version ? "" : " — "}{!s.version && <a href="#activities" onClick={() => f.setMany({ flag: "need", page: "" })}>show them</a>}.</p>}
      </Card>
      {s.critical_at_risk_count > 0 && <Card title={`Critical activities not ready (${s.critical_at_risk_count})`} flush>
        <div className="tablewrap" style={{ maxHeight: 380 }}><table className="dt"><thead><tr><th>Activity</th><th>Readiness</th><th className="num">Critical</th><th>Start</th><th>Constraints</th><th>Earliest action date</th></tr></thead>
          <tbody>{s.critical_at_risk.map((x) => <tr key={`${x.schedule}-${x.activity_id}`}><td className="wrapcell"><b>{x.activity_id}</b><SchedTag s={x.schedule} /><br /><span className="small muted">{x.name}</span></td><td><StatusDot status={x.status} /></td>
            <td className="num"><Pill tone="bad">{x.critical_value}</Pill></td><td className="nowrap">{fd(x.start)}</td><td className="wrapcell small">{x.columns.join(", ") || <span className="t-warn">none selected</span>}</td><td className="nowrap">{fd(x.due) || "—"}</td></tr>)}</tbody></table></div>
      </Card>}
      <div id="activities" />
      <h3 className="mt-3">Activities{s.version ? ` — ${s.version.period_label}` : ""}</h3>
      {old || all ? <VersionLinesTable project={project} id={s.version?.id} kindLabel={kindLabel} all={all} /> : <PlanActivities horizon={horizon} />}
    </>
  );
}
