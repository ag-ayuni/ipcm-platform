/**
 * Constraint Clearance Performance — the few measures that tell whether constraints are cleared in time (Last Planner®
 * constraint removal rate), per week, month or quarter, the selected period against any other, by responsible party or constraint.
 */
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlarmClock, ArrowLeftRight, CheckCircle2, ChevronRight, Download, Gauge, Info, Timer, Wallet } from "lucide-react";
import { Fragment, useMemo, useState } from "react";
import { api, download } from "../../api";
import { Spark, TrendLines } from "../../components/Charts";
import { CStatus } from "../../components/Controls";
import { Card, Empty, FilterBar, Loading, Pill, Refreshing, SchedTag, schedFilter } from "../../components/ui";
import { useMeta, useProject, useUrlFilters } from "../../hooks";
import { clean, exact, fd, fmM, mu } from "../../utils";
import { ConstraintDrawer } from "./Constraints";

const KEYS = ["period", "at", "compare", "n", "control", "owner_party", "area", "schedule", "amount", "by", "q"];
const SEL = "var(--brand)", CMP = "var(--mut)";

/** The measures shown, how to read them, and which direction is better. */
const MEASURES = {
  crr: { label: "CRR — removal rate", pct: true, good: "up", help: "Constraints due in the period (required clearance date in it) that were cleared on or before that date ÷ constraints due. Last Planner® practice aims at 80% or more." },
  closed: { label: "Constraints closed", good: "up", help: "Closed during the period — at once, or when their last activity was closed." },
  open: { label: "Open at period end", good: "down", help: "Still open at the end of the period; overdue = required clearance date passed." },
  overdue: { label: "Overdue at period end", good: "down", help: "Open with the required clearance date passed." },
  v_released: { label: "Released amount", money: true, good: "up", help: "Revenue amount of the activities closed in the period." },
  avg_days_to_close: { label: "Average days to close", good: "down", help: "Identification → closing, for the constraints closed in the period." },
};

const num = (v, m) => (v == null ? "—" : m.money ? fmM(v) : m.pct ? `${v}%` : v.toLocaleString());
function diff(a, b, m) {
  if (a == null || b == null) return { txt: "—", cls: "muted" };
  const d = Math.round((a - b) * 10) / 10;
  if (!d) return { txt: "no change", cls: "muted" };
  const better = m.good === "up" ? d > 0 : d < 0;
  const v = m.money ? fmM(Math.abs(d)) : `${Math.abs(d).toLocaleString()}${m.pct ? " pts" : ""}`;
  return { txt: `${d > 0 ? "▲" : "▼"} ${v}`, cls: better ? "t-ok" : "t-bad", better };
}
const crrTone = (v, target) => (v == null ? "none" : v >= target ? "ok" : v >= target - 20 ? "warn" : "bad");

/** One key figure: the selected period, its change against the compared one, and a one-line note. */
function Kpi({ icon: I, m, value, cmp, note, tone, cmpLabel }) {
  const dd = diff(value, cmp, m);
  return (
    <div className={`cc-kpi ${tone || ""}`} title={m.help}>
      <span className="small muted"><I size={15} /> {m.label}</span>
      <b>{num(value, m)}{m.money ? <small> {mu()}</small> : null}</b>
      <span className={`small ${dd.cls}`}>{dd.txt}<span className="muted"> vs {cmpLabel}</span></span>
      {note && <span className="small muted">{note}</span>}
    </div>
  );
}

export default function ClearancePerformance() {
  const { project, all, both } = useProject();
  const { data: meta } = useMeta();
  const qc = useQueryClient();
  const f = useUrlFilters(KEYS);
  const [open, setOpen] = useState(() => new Set());
  const [cid, setCid] = useState(null);
  const [showHelp, setShowHelp] = useState(false);
  const params = clean({ ...f.values, by: "" });
  const { data: d, isFetching } = useQuery({ queryKey: ["perf", project?.id, params], enabled: project != null, placeholderData: keepPreviousData,
    queryFn: () => api.get(`/projects/${project.id}/controls/performance/`, { params }).then((r) => r.data) });
  const by = ["constraint", "action"].includes(f.values.by) ? "constraint" : "party";
  const rows = useMemo(() => (d ? (by === "party" ? d.parties : d.constraints).slice().sort((a, b) => b.sel.open - a.sel.open || b.sel.due - a.sel.due) : []), [d, by]);
  if (!project || !meta || !d) return <Loading label="Measuring constraint clearance…" />;
  const S = d.sel, C = d.cmp, monthly = d.period === "month", quarterly = d.period === "quarter", unit = quarterly ? "quarter" : monthly ? "month" : "week";
  const hzLabel = d.amount === "v4w" ? "4-week" : "4-month";
  const opts = [...d.periods].reverse();
  const optLabel = (x) => `${x.label}${x.current ? " (to date)" : ""}`;
  const chart = d.periods.map((x) => ({ p: quarterly ? x.label : monthly ? x.label.replace(/ \d{4}$/, "") : x.label.split(" – ")[0], New: x.new, Closed: x.closed, Open: x.open, Overdue: x.overdue, CRR: x.crr, _s: x.start }));
  const markOf = (start, label, color) => { const c = chart.find((x) => x._s === start); return c ? [{ x: c.p, label, color }] : []; };
  const marks = [...markOf(S.start, "selected", SEL), ...markOf(C.start, "compared", CMP).map((m) => ({ ...m, bottom: true }))];
  const setPeriod = (k) => f.setMany({ period: k === "week" ? "" : k, at: "", compare: "", n: "" });
  const toggle = (k) => setOpen((s) => { const n = new Set(s); n.has(k) ? n.delete(k) : n.add(k); return n; });
  const L = meta.lookups;
  const onTarget = S.crr != null && S.crr >= d.target;
  return (
    <>
      <div className="pagehead">
        <div><h2>Constraint Clearance Performance</h2>
          <p className="muted small m-0">Are constraints cleared by their required date? The selected {unit} against any other, by responsible party or by constraint.</p></div>
        <span className="row"><button className="btn ghost" onClick={() => setShowHelp((x) => !x)}><Info />How it is measured</button>
          <button className="btn" onClick={() => download(`/reports/${project.id}/performance.xlsx`, params)}><Download />Excel</button></span>
      </div>

      {showHelp && <Card className="mb-3"><div className="g-grid2 small">
        {Object.values(MEASURES).map((m) => <div key={m.label}><b>{m.label}</b> — {m.help} <span className="muted">{m.good === "up" ? "Higher is better." : "Lower is better."}</span></div>)}
        <div><b>Scope</b> — the constraints of Constraints Management, with its filters. Periods are rebuilt from each constraint's identification, required clearance and closing dates. Target CRR {d.target}% (System settings).</div>
      </div></Card>}

      <div className="cc-controls mb-3">
        <div className="seg" role="tablist" aria-label="Period type">{[["week", "Weekly"], ["month", "Monthly"], ["quarter", "Quarterly"]].map(([k, l]) => <button key={k} role="tab" aria-selected={d.period === k} className={d.period === k ? "on" : ""} onClick={() => setPeriod(k)}>{l}</button>)}</div>
        <label className="cc-pick sel"><span>Show</span><select className="select" value={S.start} onChange={(e) => f.setMany({ at: e.target.value, compare: "" })} aria-label={`Selected ${unit}`}>{opts.map((x) => <option key={x.start} value={x.start}>{optLabel(x)}</option>)}</select></label>
        <button className="btn ghost sm" title="Swap the two periods" aria-label="Swap the two periods" onClick={() => f.setMany({ at: C.start, compare: S.start })}><ArrowLeftRight /></button>
        <label className="cc-pick c2"><span>Compare with</span><select className="select" value={C.start} onChange={(e) => f.set("compare", e.target.value)} aria-label={`Compared ${unit}`}>{opts.map((x) => <option key={x.start} value={x.start}>{optLabel(x)}</option>)}</select></label>
        <select className="select w-auto" value={f.values.n || (quarterly ? "4" : monthly ? "6" : "12")} onChange={(e) => f.set("n", e.target.value)} aria-label="Trend length">
          {(quarterly ? ["4", "8", "12"] : monthly ? ["3", "6", "12", "24"] : ["8", "12", "26", "52"]).map((n) => <option key={n} value={n}>trend: last {n} {unit}s</option>)}</select>
        <div className="seg">{[["", "4-month amount"], ["v4w", "4-week amount"]].map(([k, l]) => <button key={l} className={(f.values.amount || "") === k ? "on" : ""} onClick={() => f.set("amount", k)}>{l}</button>)}</div>
      </div>

      <Refreshing on={isFetching}>
        {/* Headline */}
        <div className={`cc-headline ${crrTone(S.crr, d.target)}`}>
          <Gauge size={20} />
          <p className="m-0">
            <Pill tone="brand">{S.label}{S.to_date ? " · to date" : ""}</Pill>{" "}
            {S.due ? <><b>{S.removed_on_time}</b> of <b>{S.due}</b> constraints due were cleared on time — CRR <b>{S.crr}%</b>, {onTarget ? "on target" : <b className="t-bad">below the {d.target}% target</b>}. </> : <>No constraint was due. </>}
            <b>{S.closed}</b> closed, <b>{S.new}</b> new; <b>{S.open}</b> open at the end, <b className={S.overdue ? "t-bad" : ""}>{S.overdue} overdue</b>.
          </p>
        </div>

        {/* Key figures */}
        <div className="cc-kpis">
          <Kpi icon={Gauge} m={MEASURES.crr} value={S.crr} cmp={C.crr} cmpLabel={C.label} tone={crrTone(S.crr, d.target)} note={`target ${d.target}% · ${S.removed_on_time ?? 0} of ${S.due ?? 0} due`} />
          <Kpi icon={CheckCircle2} m={MEASURES.closed} value={S.closed} cmp={C.closed} cmpLabel={C.label} note={S.closed_late ? `${S.closed_late} closed late` : "none closed late"} />
          <Kpi icon={AlarmClock} m={MEASURES.overdue} value={S.overdue} cmp={C.overdue} cmpLabel={C.label} tone={S.overdue ? "bad" : ""} note={`of ${S.open} open at the end`} />
          <Kpi icon={Wallet} m={MEASURES.v_released} value={S.v_released} cmp={C.v_released} cmpLabel={C.label} tone="ok" note={`${S.lines_released ?? 0} activities closed · ${hzLabel}`} />
          <Kpi icon={Timer} m={MEASURES.avg_days_to_close} value={S.avg_days_to_close} cmp={C.avg_days_to_close} cmpLabel={C.label} note={`since the start: ${d.overall.avg_days_to_close ?? "—"} days`} />
        </div>

        {/* Two trends */}
        <div className="grid2">
          <Card title={`CRR per ${unit} against the ${d.target}% target`}><TrendLines data={chart} x="p" percent target={d.target} marks={marks} height={240} series={[{ key: "CRR", name: "CRR %", color: "var(--brand)" }]} /></Card>
          <Card title={`Backlog at each ${unit} end`}><TrendLines data={chart} x="p" height={240} marks={marks}
            series={[{ key: "Open", name: "Open", color: "var(--brand)" }, { key: "Overdue", name: "Overdue", color: "var(--bad)" }]} /></Card>
        </div>

        {/* Ranking */}
        <Card flush title={<div className="tabs m-0" role="tablist">
          <button role="tab" aria-selected={by === "party"} className={by === "party" ? "on" : ""} onClick={() => f.set("by", "")}>By responsible party ({d.parties.length})</button>
          <button role="tab" aria-selected={by === "constraint"} className={by === "constraint" ? "on" : ""} onClick={() => f.set("by", "constraint")}>By constraint ({d.constraints.length})</button></div>}>
          <FilterBar f={f} search="Search constraint, remarks, activity ID or name…" filters={[
            ...schedFilter(both),
            { key: "owner_party", label: "Any responsible party", options: (L.action_by?.values || []).map((v) => [v.value, v.value]).concat([["Multiple parties", "Multiple parties"], ["Not assigned", "Not assigned"]]) },
            { key: "area", label: "Any constraint category", options: meta.controls.areas.filter((a) => a !== "No constraint selected").map((a) => [a, a]) },
          ]} />
          {rows.length ? <div className="tablewrap mh-none"><table className="dt perf-table">
            <thead><tr><th style={{ width: 30 }} /><th>{by === "party" ? "Responsible department" : "Constraint"}</th>
              <th className="num sel-col">CRR</th><th className="num">Closed</th><th className="num">Open · overdue at end</th>
              <th className="num">Released amount ({mu()})</th><th>Overdue — trend</th></tr></thead>
            <tbody>{rows.map((r) => {
              const k = `${by}:${r.key}`, on = open.has(k);
              const crrD = diff(r.sel.crr, r.cmp.crr, MEASURES.crr), clD = diff(r.sel.closed, r.cmp.closed, MEASURES.closed), odD = diff(r.sel.overdue, r.cmp.overdue, MEASURES.overdue);
              const share = r.revenue ? Math.round((100 * r.released) / r.revenue) : null;
              return (
                <Fragment key={k}>
                  <tr data-row-key={k} className={`click act-parent ${on ? "on" : ""}`} onClick={() => toggle(k)} aria-expanded={on}>
                    <td><ChevronRight size={16} className="act-caret" /></td>
                    <td className="wrapcell"><b>{r.name}</b><div className="small muted">{r.total} constraint{r.total === 1 ? "" : "s"} · since the start CRR {r.overall_crr == null ? "—" : `${r.overall_crr}%`}</div></td>
                    <td className={`num sel-col t-${crrTone(r.sel.crr, d.target)}`}><b>{num(r.sel.crr, MEASURES.crr)}</b>{crrD.better != null && <div className={`small ${crrD.cls}`}>{crrD.txt}</div>}</td>
                    <td className="num"><b>{r.sel.closed}</b>{clD.better != null && <div className={`small ${clD.cls}`}>{clD.txt}</div>}</td>
                    <td className="num"><b>{r.sel.open}</b> · <b className={r.sel.overdue ? "t-bad" : ""}>{r.sel.overdue}</b>{odD.better != null && <div className={`small ${odD.cls}`}>{odD.txt} overdue</div>}</td>
                    <td className="num" data-sort={r.released} title={exact(r.released)}><b className="t-ok">{fmM(r.released)}</b><div className="small muted">of {fmM(r.revenue)}{share != null ? ` · ${share}%` : ""}</div></td>
                    <td style={{ width: 130 }}><Spark data={r.trend.map((t, i) => ({ i, v: t.overdue }))} k="v" height={32} color="var(--bad)" /></td>
                  </tr>
                  {on && <tr className="act-children" data-child-of={k}><td /><td colSpan={6}>
                    {r.open_items.length ? <div className="tablewrap mh-none act-kids"><table className="dt"><thead><tr>{all && <th>Project</th>}<th>Still open at the end of {S.label}</th><th>Responsible department</th><th>Activities open</th><th>Required · status</th><th className="num">Held ({mu()})</th></tr></thead>
                      <tbody>{r.open_items.map((x) => <tr key={x.constraint} className={`click ${x.overdue ? "row-bad" : ""}`} onClick={() => setCid(x.constraint)} title={`Open ${x.number}`}>
                        {all && <td><Pill tone="brand">{x.project}</Pill></td>}
                        <td className="wrapcell" style={{ minWidth: 240 }}><span className="small muted">{x.number} · {x.column_label}</span><SchedTag s={x.schedule} any /><br /><b>{x.title}</b></td>
                        <td>{x.owner_party || <span className="muted">Not assigned</span>}<div><Pill tone={x.control === "Uncontrolled" ? "bad" : "warn"}>{x.control}</Pill></div></td>
                        <td className="nowrap"><b>{x.open_lines}</b> <span className="small muted">of {x.n}</span></td>
                        <td className="nowrap">{fd(x.required_by) || "—"}<div>{x.overdue ? <Pill tone="bad">{x.days_overdue} d overdue</Pill> : <CStatus s={x.status} />}</div></td>
                        <td className="num" title={exact(x[d.amount])}>{fmM(x[d.amount])}</td></tr>)}</tbody></table></div>
                      : <p className="small muted m-0 p-2">Nothing open at the end of {S.label}.</p>}
                  </td></tr>}
                </Fragment>);
            })}</tbody></table></div>
            : <Empty title="No constraint in this scope" icon={Gauge}>Try clearing a filter.</Empty>}
        </Card>
        <p className="small muted">Since the start: CRR <b>{d.overall.crr == null ? "—" : `${d.overall.crr}%`}</b> · {d.overall.closed} of {d.overall.constraints} constraints closed · {fmM(d.overall.released)} of {fmM(d.overall.revenue)} {mu()} released.</p>
      </Refreshing>
      {cid && <ConstraintDrawer project={project} id={cid} onClose={() => { setCid(null); qc.invalidateQueries({ queryKey: ["perf"] }); qc.invalidateQueries({ queryKey: ["cmgmt"] }); }} />}
    </>
  );
}
