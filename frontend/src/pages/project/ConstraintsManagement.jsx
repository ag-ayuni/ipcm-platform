/**
 * Constraints Management — where constraints are followed up and closed, read from the look-ahead constraints directly:
 *   Level 1 — the constraint (Subcontractor (Procurement), Site, Space & Access (PM) …, No constraint selected, or one raised
 *             by the team), with its C-number;
 *   Level 2 — the activities it holds, each with that constraint's own remarks (“Remarks for …”) and action date
 *             (“Action date for …”).
 * A constraint is closed at once (all its activities) or activity by activity; it closes by itself when its last activity is
 * released. Closing: PD and PCM. The whole list can be expanded or collapsed at once.
 */
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlarmClock, CalendarRange, ChevronRight, ChevronsDownUp, ChevronsUpDown, Download, Flag, ListChecks, PanelRightOpen, Plus, RefreshCw, ShieldAlert, ShieldCheck, Users, Wallet } from "lucide-react";
import { Fragment, useEffect, useMemo, useState } from "react";
import { api, download, errorText } from "../../api";
import { useToast } from "../../auth";
import { Donut, GroupedBars } from "../../components/Charts";
import { CStatus } from "../../components/Controls";
import { Card, Empty, FilterBar, Loading, Pill, Refreshing, Stat, ViewSwitch, schedFilter } from "../../components/ui";
import { useMeta, useProject, useUrlFilters } from "../../hooks";
import { ConstraintDrawer, NewConstraint } from "./Constraints";
import { LinesTable } from "./ConstraintLines";
import { clean, exact, fd, fmM, mu } from "../../utils";

const KEYS = ["q", "status", "control", "owner_party", "area", "column", "schedule", "horizon", "overdue", "critical", "unassigned", "escalated", "amount", "sort", "view", "c", "new", "activity", "due"];
const PALETTE = ["var(--c1)", "var(--c2)", "var(--c3)", "var(--c4)", "var(--ok)", "var(--warn)", "var(--bad)", "var(--none)"];
const SORTS = [["amount", "Amount"], ["n", "Activities"], ["date", "Action date"], ["name", "Constraint A–Z"]];
const NOT_ASSIGNED = "Not assigned";

const span = (a, b) => (!a ? "—" : a === b || !b ? fd(a) : `${fd(a)} → ${fd(b)}`);
const cKey = (k, scope = "") => `c:${scope}${k.constraint}`;

export default function ConstraintsManagement() {
  const ctxProject = useProject();
  const { project, all, both } = ctxProject;
  const { data: meta } = useMeta();
  const qc = useQueryClient();
  const toast = useToast();
  const f = useUrlFilters(KEYS);
  const [cid, setCid] = useState(null);
  const [creating, setCreating] = useState(false);
  const [open, setOpen] = useState(() => new Set());
  const status = f.values.status ?? "";
  const hz = f.values.amount === "v4w" ? "v4w" : "v4m";
  const due = ["month", "quarter"].includes(f.values.due) ? f.values.due : "";
  const params = { ...clean({ ...f.values, amount: "", sort: "", status: "", view: "", new: "", activity: "" }), status: status === "" ? (f.values.c ? "" : "open") : status === "all" ? "" : status };
  const { data: d, isFetching } = useQuery({ queryKey: ["cmgmt", project?.id, params], enabled: project != null, placeholderData: keepPreviousData,
    queryFn: () => api.get(`/projects/${project.id}/controls/management/`, { params }).then((r) => r.data) });
  useEffect(() => { if (f.values.c) setCid(Number(f.values.c)); }, [f.values.c]);
  useEffect(() => { if (f.values.new === "1") setCreating(true); }, [f.values.new]);
  const sort = SORTS.some(([k]) => k === f.values.sort) ? f.values.sort : "amount";
  const items = useMemo(() => {
    const by = { amount: (a, b) => b[hz] - a[hz] || b.n - a.n, n: (a, b) => b.n - a.n || b[hz] - a[hz],
      date: (a, b) => (a.action_date || "9999").localeCompare(b.action_date || "9999"), name: (a, b) => a.title.localeCompare(b.title) }[sort];
    const tail = (k) => (k.column === "none" || k.column === "manual" ? 1 : 0);
    return [...(d?.constraints || [])].sort((a, b) => tail(a) - tail(b) || by(a, b));
  }, [d, sort, hz]);
  const view = f.values.view === "party" ? "party" : "list";
  const parties_ = useMemo(() => {
    const m = {};
    items.forEach((k) => { const n = k.owner_party || NOT_ASSIGNED; (m[n] = m[n] || []).push(k); });
    return Object.entries(m).map(([party, ks]) => {
      const lines = ks.flatMap((k) => k.lines);
      const held = {}; lines.filter((x) => x.line_status === "open").forEach((x) => { held[x.id] = x; });
      const dates = lines.filter((x) => x.line_status === "open").map((x) => x.action_date).filter(Boolean).sort();
      return { party, items: ks, n_items: ks.length, n_open: ks.filter((k) => k.status === "open").length, overdue: lines.filter((x) => x.overdue).length,
        open: lines.filter((x) => x.line_status === "open").length, action_date: dates[0] || null, projects: [...new Set(ks.map((k) => k.project))].sort(),
        v4w: Object.values(held).reduce((a, x) => a + x.v4w, 0), v4m: Object.values(held).reduce((a, x) => a + x.v4m, 0) };
    }).sort((a, b) => (a.party === NOT_ASSIGNED) - (b.party === NOT_ASSIGNED) || b.overdue - a.overdue || b[hz] - a[hz]);
  }, [items, hz]);
  if (!project || !meta || !d) return <Loading label="Loading Constraints Management…" />;
  const t = d.totals;
  const L = meta.lookups;
  const { can } = ctxProject;
  const canManage = !all && can("manage_constraints");
  const canRaise = !all && can("edit_constraints");
  const refresh = () => { qc.invalidateQueries({ queryKey: ["cmgmt"] }); qc.invalidateQueries({ queryKey: ["perf"] }); qc.invalidateQueries({ queryKey: ["cstats"] }); };
  const toggle = (k) => setOpen((s) => { const n = new Set(s); n.has(k) ? n.delete(k) : n.add(k); return n; });
  // expand / collapse everything — in the party view the party sections open too
  const expandAll = () => setOpen(new Set(view === "party"
    ? parties_.flatMap((r) => [`party:${r.party}`, ...r.items.map((k) => cKey(k, `${r.party}|`))])
    : items.map((k) => cKey(k))));
  const collapseAll = () => setOpen(new Set());
  const ctx = { project, hz, all, open, toggle, onConstraint: (k) => setCid(k.constraint), canManage, refresh };
  const sync = async () => {
    try { const r = await api.post(`/projects/${project.id}/controls/constraints/sync/`); const x = r.data.register || {}; toast(`Synchronised — ${x.constraints ?? 0} constraints over ${x.activities ?? 0} activities`, "ok", { title: "Constraints synchronised" }); refresh(); }
    catch (e) { toast(errorText(e), "bad"); }
  };
  const parties = {};
  items.forEach((k) => { const n = k.owner_party || NOT_ASSIGNED; parties[n] = (parties[n] || 0) + k[hz]; });
  const partyData = Object.entries(parties).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]);
  const donut = [...partyData.slice(0, 7), ...(partyData.length > 7 ? [["Other parties", partyData.slice(7).reduce((a, x) => a + x[1], 0)]] : [])]
    .map(([name, value], i) => ({ name, value, color: PALETTE[i % PALETTE.length] }));
  const top = [...items].sort((a, b) => b[hz] - a[hz]).slice(0, 8);
  const bars = top.map((k) => ({ name: `${k.number} ${k.title}`.length > 36 ? `${k.number} ${k.title}`.slice(0, 35) + "…" : `${k.number} ${k.title}`, id: k.constraint, Controlled: 0, Uncontrolled: 0,
    ...k.lines.filter((x) => x.line_status === "open").reduce((a, x) => ({ ...a, [x.readiness]: (a[x.readiness] || 0) + x[hz] }), {}) }));
  const seg = (key, opts, val) => (
    <div className="seg" role="tablist">{opts.map(([k, l]) => <button key={l} role="tab" aria-selected={val === k} className={val === k ? "on" : ""} onClick={() => f.set(key, k)}>{l}</button>)}</div>);
  const hzLabel = hz === "v4w" ? "4-week" : "4-month";
  const filters = [
    ...schedFilter(both),
    { key: "column", label: "Any constraint", options: d.columns.map((c) => [c.key, c.label]) },
    ...(d.department ? [] : [{ key: "owner_party", label: "Any responsible department", options: (L.action_by?.values || []).map((v) => [v.value, v.value]).concat([["Multiple parties", "Multiple parties"], ["Not assigned", "Not assigned"]]) }]),
    { key: "overdue", label: "Overdue or not", options: [["1", "Overdue activities only"]] },
    { key: "critical", label: "Critical or not", options: [["1", "Critical activities only"]] },
  ];
  const focused = f.values.c ? items.find((k) => String(k.constraint) === f.values.c) : null;
  const tools = (
    <span className="row small tree-tools" style={{ gap: 6 }}>
      <span className="seg" role="group" aria-label="Expand or collapse the list">
        <button onClick={expandAll} title="Open every constraint with its activities"><ChevronsUpDown size={14} /> Expand all</button>
        <button onClick={collapseAll} disabled={!open.size} title="Close every constraint"><ChevronsDownUp size={14} /> Collapse all</button>
      </span>
      {view === "list" && <><span className="muted">Sort</span>
        <select className="select sm" style={{ width: "auto" }} value={sort} onChange={(e) => f.set("sort", e.target.value)} aria-label="Sort constraints">{SORTS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></>}
    </span>);
  return (
    <>
      <div className="pagehead">
        <div><h2>Constraints Management</h2><p className="muted small m-0"><b>Constraint</b> → <b>activities</b>, each with the constraint's own remarks and action date from the look-ahead. Search, follow up and close constraints — all together or activity by activity.</p></div>
        <span className="row">
          {canManage && <button className="btn" onClick={sync} title="Re-read the look-ahead"><RefreshCw />Synchronise</button>}
          {canRaise && <button className="btn" onClick={() => setCreating(true)}><Plus />Raise constraint</button>}
          <button className="btn" onClick={() => download(`/reports/${project.id}/constraints-management.xlsx`, params)}><Download />Excel</button></span>
      </div>
      <ViewSwitch label="View" ariaLabel="Constraints Management views" value={view} onChange={(k) => f.set("view", k === "list" ? "" : k)} options={[
        { key: "list", label: "Constraint → Activities", desc: "Each constraint, with the activities it holds", icon: ListChecks },
        { key: "party", label: "By responsible department", desc: "The constraints grouped by the department that clears them", icon: Users },
      ]} />
      <div className="row mb-3" style={{ gap: 12, flexWrap: "wrap" }}>
        {seg("status", [["", "Open constraints"], ["closed", "Closed constraints"], ["all", "All"]], status)}
        {seg("control", [["", "Controlled & Uncontrolled"], ["Controlled", "Controlled"], ["Uncontrolled", "Uncontrolled"]], f.values.control || "")}
        {seg("amount", [["", "4-month amount"], ["v4w", "4-week amount"]], f.values.amount || "")}
        <span className="row" style={{ gap: 6 }} title="Filters by the constraint's action date (required clearance date)">
          <span className="small muted"><CalendarRange size={14} /> Action date</span>
          {seg("due", [["", "Any time"], ["month", `This month · ${t.due_month ?? 0}`], ["quarter", `This quarter · ${t.due_quarter ?? 0}`]], f.values.due || "")}
        </span>
      </div>
      {due && <div className="banner mb-3"><CalendarRange /><span>Constraints whose <b>action date</b> falls in <b>{t[`${due}_label`]}</b> ({fd(t[`due_${due}_from`])} – {fd(t[`due_${due}_to`])}):
        {" "}<b>{t[`due_${due}`]}</b> constraint{t[`due_${due}`] === 1 ? "" : "s"} · {t[`due_${due}_open`]} open · {fmM(t[`due_${due}_v4m`])} {mu()} 4-month amount held.
        {!t[`due_${due}`] && <> None has its action date in this {due}{t.no_action_date ? <> — {t.no_action_date} open activit{t.no_action_date === 1 ? "y has" : "ies have"} no action date yet (the PCM sets it on the constraint)</> : null}.</>}</span>
        <button className="btn sm" onClick={() => f.set("due", "")}>Any time</button></div>}
      {d.department && <div className="banner mb-3"><Users /><span>Showing the constraints of <b>{d.department}</b> — your department.</span></div>}
      {f.values.c && <div className="banner mb-3"><ShieldAlert /><span>Showing one constraint{focused ? <> — <b>{focused.number}</b> {focused.title}</> : ""}.</span>
        <button className="btn sm" onClick={() => { f.set("c", ""); setCid(null); }}>Show all constraints</button></div>}
      <div className="stats">
        <Stat value={t.constraints} label={`constraints · ${t.open_constraints} open · ${t.constraints_closed} closed`} icon={ShieldAlert} tone="brand" />
        <Stat value={t.activities} label={`activities · ${t.lines_open} open · ${t.lines_closed} closed lines`} icon={ListChecks} />
        <Stat value={`${fmM(t[`revenue_${hz}`])} ${mu()}`} label={`${hzLabel} revenue amount`} icon={Wallet} title={exact(t[`revenue_${hz}`])} />
        <Stat value={`${fmM(t[`released_${hz}`])} ${mu()}`} label={`${hzLabel} released amount`} icon={ShieldCheck} tone="ok" title={exact(t[`released_${hz}`])}
          meter={t[`revenue_${hz}`] ? t[`released_${hz}`] / t[`revenue_${hz}`] : 0} />
        <Stat value={t.critical} label={`critical activities · ${t.critical_open} still held`} icon={Flag} tone="bad"
          onClick={() => f.set("critical", f.values.critical === "1" ? "" : "1")} title="Activities on the critical path (total float within the critical limit) — click to show only them" />
        <Stat value={t.uncontrolled} label={`Uncontrolled · ${t.controlled} Controlled activities`} icon={ShieldAlert} tone="warn"
          onClick={() => f.set("control", f.values.control === "Uncontrolled" ? "" : "Uncontrolled")} title="Click to show the Uncontrolled activities only (again to show both)" />
        <Stat value={t.overdue_lines} label={`overdue activities · ${t.overdue_constraints} constraint${t.overdue_constraints === 1 ? "" : "s"}${t.no_action_date ? ` · ${t.no_action_date} without action date` : ""}`} icon={AlarmClock} tone="bad"
          onClick={() => f.set("overdue", f.values.overdue === "1" ? "" : "1")} />
      </div>

      {view === "party" ? <PartyView rows={parties_} hzLabel={hzLabel} ctx={ctx} f={f} filters={filters} isFetching={isFetching} tools={tools} /> : <>
        {items.length > 0 && status !== "closed" && <div className="grid2">
          <Card title={`Constraints by ${hzLabel} amount held`}>
            <GroupedBars horizontal money data={bars} x="name" height={Math.max(220, bars.length * 38 + 60)} total
              series={[{ key: "Controlled", name: "Controlled", color: "var(--warn)", stack: "a" }, { key: "Uncontrolled", name: "Uncontrolled", color: "var(--bad)", stack: "a" }]}
              onPick={(n) => { const b = bars.find((x) => x.name === n); if (b) { setOpen((s) => new Set([...s, `c:${b.id}`])); setTimeout(() => document.getElementById(`con-${b.id}`)?.scrollIntoView({ behavior: "smooth", block: "start" }), 60); } }} />
          </Card>
          <Card title={`${hzLabel[0].toUpperCase()}${hzLabel.slice(1)} amount held by responsible department`}>
            <Donut money data={donut} height={240} centerLabel="held" />
            <div className="legend mt-2">{donut.map((x) => <span key={x.name}><i style={{ background: x.color }} />{x.name}</span>)}</div>
          </Card>
        </div>}

        <Card flush title={<span className="row" style={{ gap: 8 }}><ShieldAlert size={18} />Constraints <Pill tone="brand">{items.length}</Pill></span>} actions={tools}>
          <FilterBar f={f} search="Search constraint, C-number, remarks, activity ID or name…" filters={filters} />
          <Refreshing on={isFetching}>
            {items.length ? <ConstraintTable items={items} ctx={ctx} />
              : <Empty title="No constraints match" icon={ShieldAlert}>Try clearing a filter or choosing All.</Empty>}
          </Refreshing>
        </Card>
      </>}

      {creating && <NewConstraint project={project} role={d.role} preset={f.values.activity} onClose={(c) => { setCreating(false); f.setMany({ new: "", activity: "" }); if (c) { refresh(); setCid(c.id); } }} />}
      {cid && <ConstraintDrawer project={project} id={cid} onClose={() => { setCid(null); if (f.values.c) f.set("c", ""); refresh(); }} />}
    </>
  );
}

/** Controlled / Uncontrolled / critical counts. */
function Mix({ c, u, crit }) {
  return <div className="mix small">
    {c > 0 && <span className="t-warn" title="Controlled activities">● {c} Controlled</span>}
    {u > 0 && <span className="t-bad" title="Uncontrolled activities">● {u} Uncontrolled</span>}
    {crit > 0 && <span className="crit" title="Critical activities (total float within the critical limit)"><Flag size={12} /> {crit} critical</span>}
  </div>;
}

/** Level 1: one row per constraint; ▸ opens its activities (level 2). */
function ConstraintTable({ items, ctx, scope = "" }) {
  const { project, hz, all, open, toggle, onConstraint, canManage, refresh } = ctx;
  return (
    <div className="tablewrap mh-none"><table className="dt act-table con-table">
      <colgroup><col className="c-caret" />{all && <col style={{ width: 70 }} />}<col /><col style={{ width: 130 }} /><col style={{ width: 170 }} /><col style={{ width: 128 }} />
        <col style={{ width: 104 }} /><col style={{ width: 100 }} /><col style={{ width: 196 }} /></colgroup>
      <thead><tr><th data-no-sort />{all && <th>Project</th>}<th>Constraint</th><th>Responsible department</th><th>Activities</th><th>Action date</th>
        <th className="num">Revenue ({mu()})</th><th className="num">Released ({mu()})</th><th /></tr></thead>
      <tbody>{items.map((k) => {
        const key = cKey(k, scope), on = open.has(key);
        return (
          <Fragment key={key}>
            <tr id={scope ? undefined : `con-${k.constraint}`} data-row-key={key} className={`click act-parent ${on ? "on" : ""} ${k.column === "none" ? "none" : ""} ${k.overdue ? "row-bad" : ""}`} onClick={() => toggle(key)} aria-expanded={on}>
              <td><ChevronRight size={16} className="act-caret" /></td>
              {all && <td><Pill tone="brand">{k.project}</Pill></td>}
              <td className="wrapcell"><span className="small muted">{k.number}{k.schedule === "ext" ? " · External" : ""}</span>{k.request && <> <Pill tone="warn" title="A department request is waiting for the PCM">{k.request === "closure" ? "Closure requested" : "Not ours?"}</Pill></>}<br /><b>{k.title}</b>
</td>
              <td>{k.owner_party || <span className="muted">{NOT_ASSIGNED}</span>}</td>
              <td><b>{k.open}</b> <span className="small muted">open</span>{k.closed > 0 && <span className="small t-ok"> · {k.closed} closed</span>}
                <Mix c={k.controlled} u={k.uncontrolled} crit={k.critical_n} />
                <div className="mt-1"><CStatus s={k.status} />{k.overdue > 0 && <> <Pill tone="bad">{k.overdue} overdue</Pill></>}</div></td>
              <td className="small" data-sort={k.action_date || ""}>{span(k.action_date, k.action_date_last)}{k.no_action_date > 0 && <div className="t-warn">{k.no_action_date} without date</div>}</td>
              <td className="num" data-sort={k[`revenue_${hz}`]} title={exact(k[`revenue_${hz}`])}><b>{fmM(k[`revenue_${hz}`])}</b></td>
              <td className="num" data-sort={k[`released_${hz}`]} title={exact(k[`released_${hz}`])}>{k[`released_${hz}`] > 0 ? <span className="t-ok">{fmM(k[`released_${hz}`])}</span> : <span className="muted">0</span>}</td>
              <td className="acts-btns" onClick={(e) => e.stopPropagation()}>
                <button className="btn sm ghost" title={`Open ${k.number}`} aria-label={`Open ${k.number}`} onClick={() => onConstraint(k)}><PanelRightOpen size={16} /></button></td>
            </tr>
            {on && <tr className="act-children" data-child-of={key}><td /><td colSpan={all ? 8 : 7}>
              <div className="act-fit"><LinesTable project={project} cid={k.constraint} lines={k.lines} canManage={canManage} hz={hz} all={all} onDone={refresh} max={60}
                remarksFor={k.column !== "none" && k.column !== "manual" ? k.title : null} /></div></td></tr>}
          </Fragment>);
      })}</tbody>
    </table></div>
  );
}

function PartyView({ rows, hzLabel, ctx, f, filters, isFetching, tools }) {
  const { hz, all, open, toggle } = ctx;
  const chart = rows.slice(0, 12).map((r) => ({ name: r.party, Overdue: r.overdue, "Not overdue": r.open - r.overdue }));
  return (
    <>
      <div className="banner mb-3"><Users /><span>Each responsible department with the constraints it owns and their activities. Share a party's list from here or from the Excel file (sheet <i>By responsible party</i>).</span></div>
      {chart.length > 0 && <Card title="Open activities per responsible party">
        <GroupedBars horizontal data={chart} x="name" height={Math.max(200, chart.length * 34 + 60)} total
          series={[{ key: "Overdue", name: "Overdue", color: "var(--bad)", stack: "a" }, { key: "Not overdue", name: "Not overdue", color: "var(--brand)", stack: "a" }]}
          onPick={(n) => { toggle(`party:${n}`); setTimeout(() => document.getElementById(`party-${n}`)?.scrollIntoView({ behavior: "smooth", block: "start" }), 50); }} />
      </Card>}
      <Card flush title={<span className="row" style={{ gap: 8 }}><Users size={18} />Responsible parties <Pill tone="brand">{rows.length}</Pill></span>} actions={tools}>
        <FilterBar f={f} search="Search constraint, C-number, remarks, activity ID or name…" filters={filters} />
        <Refreshing on={isFetching}>
          {rows.length ? <div className="party-list">{rows.map((r) => {
            const k = `party:${r.party}`, on = open.has(k);
            return (
              <section key={r.party} id={`party-${r.party}`} className={`party-card ${on ? "on" : ""} ${r.party === NOT_ASSIGNED ? "unassigned" : ""}`}>
                <button className="party-head" onClick={() => toggle(k)} aria-expanded={on}>
                  <ChevronRight size={18} className="act-caret" />
                  <span className="party-name"><b>{r.party}</b>
                    <span className="small muted">{r.party === NOT_ASSIGNED ? "No responsible party — assign one on the constraint so it reaches someone" : "Recipients: not mapped to users yet"}{all && r.projects.length ? ` · ${r.projects.join(", ")}` : ""}</span></span>
                  <span className="party-kpis">
                    <span><b>{r.n_items}</b><small>constraint{r.n_items === 1 ? "" : "s"}</small></span>
                    <span><b>{r.n_open}</b><small>open</small></span>
                    <span className={r.overdue ? "t-bad" : ""}><b>{r.overdue}</b><small>overdue</small></span>
                    <span><b>{fd(r.action_date) || "—"}</b><small>first action date</small></span>
                    <span title={exact(r[hz])}><b>{fmM(r[hz])}</b><small>{hzLabel} {mu()}</small></span>
                  </span>
                </button>
                {on && <div className="party-body"><ConstraintTable items={r.items} ctx={ctx} scope={`${r.party}|`} /></div>}
              </section>);
          })}</div> : <Empty title="No constraints match" icon={Users}>Try clearing a filter or choosing All.</Empty>}
        </Refreshing>
      </Card>
    </>
  );
}
