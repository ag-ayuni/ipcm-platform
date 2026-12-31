import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../../api";
import { setScope, useScope } from "../../hooks";
import { useToast } from "../../auth";
import { BellRing, CalendarRange, Coins, EyeOff, Gauge, Layers, ShieldAlert, ShieldCheck } from "lucide-react";
import { ErrorSummary, Field, FormSection, Loading, SchedTag } from "../../components/ui";
import { focusFirst, serverFieldErrors } from "../../validation";
import { CURRENCIES, amt, cur, fdt, fromSar, toSar } from "../../utils";
import EmailSettings from "./EmailSettings";

const RISK = ["risk_medium", "risk_high", "risk_critical"];
const SCHEDULE_VIEWS = [["both", "Internal and External"], ["int", "Internal only"], ["ext", "External only"]];

const SCALE_OPTS = [
  ["auto", "Automatic (recommended)", "M from one million, K from one thousand, otherwise the amount itself."],
  ["K", "Thousands (K)", "Every amount in thousands, two decimals."],
  ["M", "Millions (M)", "Every amount in millions, two decimals — small amounts show as 0.00."],
  ["full", "Full amount", "Every riyal, with thousands separators."],
];
const SCALE_EX = [19_940_312, 850_512, 820];
/** preview of an example SAR amount in the chosen scale and currency (independent of the saved setting) */
function scaled(sar, how, code, rate = 3.75) {
  const v = code === "USD" ? sar / rate : sar, a = Math.abs(v);
  const d2 = (x) => x.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const c = code || "SAR";
  if (how === "M") return `${d2(v / 1e6)} M ${c}`;
  if (how === "K") return `${d2(v / 1e3)} K ${c}`;
  if (how === "full" || a < 1e3) return `${Math.round(v).toLocaleString("en-US")} ${c}`;
  return a < 1e6 ? `${d2(v / 1e3)} K ${c}` : `${d2(v / 1e6)} M ${c}`;
}

export default function Settings() {
  const { data, refetch } = useQuery({ queryKey: ["settings"], queryFn: () => api.get("/settings/").then((r) => r.data) });
  const [f, setF] = useState(null);
  const [errs, setErrs] = useState({});
  const sc = useScope();
  const projects = useQuery({ queryKey: ["projects", "all-admin"], queryFn: () => api.get("/projects/", { params: { all: 1 } }).then((r) => r.data) });
  const [sv, setSv] = useState({});
  useEffect(() => { if (projects.data) setSv(Object.fromEntries(projects.data.map((p) => [p.id, p.schedule_view]))); }, [projects.data]);
  const toast = useToast();
  const qc = useQueryClient();
  // risk thresholds are stored in SAR and edited in the display currency
  // workflow deadlines are set in Reference data → Workflow & reminders — never sent from here
  const toForm = (d) => { const { ni_confirm_hours: _a, ni_auto_confirm: _b, la_confirm_hours: _c, not_ours_days: _d, reminder_days: _e, overdue_escalation_days: _f, ...rest } = d;
    return { ...rest, ...Object.fromEntries(RISK.map((k) => [k, fromSar(d[k])])) }; };
  useEffect(() => { if (data) setF(toForm(data)); }, [data]);
  if (!f) return <Loading />;
  const num = (k) => ({ id: `s_${k}`, type: "number", inputMode: "numeric", className: "input", value: f[k], "aria-invalid": !!errs[k] || undefined,
    onChange: (e) => { setF({ ...f, [k]: e.target.value }); if (errs[k]) setErrs(({ [k]: _, ...r }) => r); } });
  const base = toForm(data);
  const same = (x, y) => (typeof x === "object" && x !== null ? JSON.stringify(x) === JSON.stringify(y) : String(x) === String(y));
  const svChanged = (projects.data || []).filter((p) => sv[p.id] && sv[p.id] !== p.schedule_view);
  const fDirty = Object.keys(f).some((k) => !["updated_at", "currencies"].includes(k) && !same(f[k], base[k]));
  const dirty = fDirty || svChanged.length > 0;
  const save = async () => {
    const e = {};
    const whole = (k, label, lo, hi) => { const v = Number(f[k]); if (f[k] === "" || !Number.isInteger(v)) e[k] = `${label} must be a whole number.`; else if (v < lo || v > hi) e[k] = `${label} must be between ${lo} and ${hi}.`; };
    whole("due_soon_days", "“Due soon” window", 1, 365); whole("case_stale_days", "Stale case", 1, 365);
    whole("clearance_buffer_days", "Clearance buffer", 0, 90); whole("near_critical_days", "Near-critical range", 0, 365); whole("critical_limit", "Critical float limit", -365, 365);
    for (const [k, l] of [["risk_medium", "Medium"], ["risk_high", "High"], ["risk_critical", "Critical"]]) if (f[k] === "" || Number.isNaN(Number(f[k])) || +f[k] < 0) e[k] = `${l} threshold must be a positive amount.`;
    if (!e.risk_high && !e.risk_medium && +f.risk_medium >= +f.risk_high) e.risk_high = "High must be greater than Medium.";
    if (!e.risk_critical && !e.risk_high && +f.risk_high >= +f.risk_critical) e.risk_critical = "Critical must be greater than High.";
    const rate = Number(f.usd_rate);
    if (f.usd_rate === "" || Number.isNaN(rate) || rate < 0.01 || rate > 1000) e.usd_rate = "Enter the exchange rate as SAR per 1 USD, e.g. 3.75.";
    setErrs(e);
    if (Object.keys(e).length) { focusFirst(e, (k) => `s_${k}`); return; }
    const body = { ...f };
    // checks are switched on / off in Import & data rules — never sent from here
    for (const k of ["la_require_remarks_action_date", "la_4m_data_date_check", "block_no_issue_constraints", "require_action_dates"]) delete body[k];
    for (const k of RISK) { if (String(f[k]) === String(base[k])) delete body[k]; else body[k] = toSar(f[k]); }
    try {
      if (fDirty) await api.put("/settings/", body);
      for (const p of svChanged) await api.patch(`/projects/${p.id}/`, { schedule_view: sv[p.id] });
      toast(svChanged.length && !fDirty ? `Schedules shown updated for ${svChanged.length} project${svChanged.length > 1 ? "s" : ""}` : "Settings saved — all projects use them now", "ok", { title: "Settings saved" });
      await refetch(); await projects.refetch(); qc.invalidateQueries();
    }
    catch (x) { const fe = serverFieldErrors(x); setErrs(fe); toast(errorText(x), "bad"); }
  };
  return (
    <>
      <ErrorSummary errors={errs} idOf={(k) => `s_${k}`} labels={{ crr_target: "CRR target", usd_rate: "Exchange rate", money_scale: "Amounts shown as", weeks_4w: "4 weeks", weeks_4m: "4 months", risk_medium: "Medium", risk_high: "High", risk_critical: "Critical", due_soon_days: "Due soon", case_stale_days: "Stale case", clearance_buffer_days: "Clearance buffer", near_critical_days: "Near-critical range", critical_limit: "Critical float limit" }} />
      <p className="lead">These settings are shared by every project. Last changed {fdt(data.updated_at)}. <a href="#email">E-mail notifications (SMTP) ↓</a></p>
      <div className="banner"><span>Duplicate handling, required fields and date checks for imports and forms are in <Link to="/admin/data-rules">Import & data rules</Link>.</span></div>
      <FormSection icon={Coins} title="Currency" desc="How amounts are shown on every screen, chart and Excel report" i={0}>
        <div className="rcard">
          {Object.entries(CURRENCIES).map(([k, c]) => (
            <label key={k} className={`ropt ${f.currency === k ? "on" : ""}`}><input type="radio" name="currency" checked={f.currency === k} onChange={() => setF({ ...f, currency: k })} />
              <span><b>{c.name} ({k})</b><small>{k === "SAR" ? "Amounts in Saudi Riyal — no conversion." : "Amounts converted from SAR with the exchange rate below."}</small></span></label>))}
        </div>
        <div className="form c2 mt-3">
          <Field label="Exchange rate — SAR per 1 USD" htmlFor="s_usd_rate" error={errs.usd_rate} hint={Number(f.usd_rate) > 0 ? `1,000,000 SAR = ${Math.round(1e6 / Number(f.usd_rate)).toLocaleString("en-US")} USD · the riyal is pegged at 3.75` : "e.g. 3.75"}>
            <input {...num("usd_rate")} inputMode="decimal" step="0.0001" min="0.01" /></Field>
          <div className="banner m-0"><span>Data is always <b>stored in SAR</b>. Switching currency changes only how amounts are displayed and exported, and amounts typed into forms are converted back to SAR when saved.</span></div>
        </div>
        <h4 className="mt-3 mb-1">Amounts shown as</h4>
        <div className="rcard">
          {SCALE_OPTS.map(([k, name, desc]) => (
            <label key={k} className={`ropt ${(f.money_scale || "auto") === k ? "on" : ""}`}><input type="radio" name="money_scale" checked={(f.money_scale || "auto") === k} onChange={() => setF({ ...f, money_scale: k })} />
              <span><b>{name}</b><small>{desc}</small><small className="ex">{SCALE_EX.map((v) => scaled(v, k, f.currency, Number(f.usd_rate) || 3.75)).join(" · ")}</small></span></label>))}
        </div>
        <p className="small muted mt-2 mb-0">Applies to every screen, chart, notification and alert. Excel downloads always carry the full amount.</p>
      </FormSection>
      <FormSection icon={Layers} title="Schedules shown — Internal / External" desc="Which work activities each project shows on dashboards, look-ahead pages, the critical path, constraints and reports" i={0}>
        <p className="small muted">Internal = Al-Ayuni's own work activities; External = the client's work activities of the same project. Each is imported separately (Data import → Schedule). Every item keeps its INT / EXT tag whatever is chosen here.</p>
        {!sc.all && projects.data?.length > 1 && <p className="small"><span className="pill info">{sc.code} only</span> — the project chosen in the menu. <button type="button" className="linkbtn" onClick={() => setScope("ALL")}>Show all projects</button></p>}
        {projects.isLoading ? <Loading /> : !projects.data?.length ? <p className="muted">No projects yet.</p> : <>
          {sc.all && projects.data.length > 1 && <div className="row wrap mb-3" style={{ gap: 10 }}><span className="small"><b>Set every project to</b></span>
            <div className="seg" role="group" aria-label="Set every project">{SCHEDULE_VIEWS.map(([k, l]) => <button key={k} type="button" className={projects.data.every((p) => sv[p.id] === k) ? "on" : ""} onClick={() => setSv(Object.fromEntries(projects.data.map((p) => [p.id, k])))}>{l}</button>)}</div></div>}
          <div style={{ overflowX: "auto" }}><table className="dt schedviews">
            <thead><tr><th>Project</th><th>Imported</th><th>Schedules shown</th></tr></thead>
            <tbody>{projects.data.filter((p) => sc.all || p.code === sc.code).map((p) => (
              <tr key={p.id}>
                <td><b className="code">{p.code}</b> {p.name}{!p.is_active && <span className="muted small"> · archived</span>}</td>
                <td>{p.schedules?.int && <SchedTag s="int" />} {p.schedules?.ext && <SchedTag s="ext" />}{!p.schedules?.int && !p.schedules?.ext && <span className="muted small">none yet</span>}</td>
                <td><div className="seg" role="radiogroup" aria-label={`Schedules shown for ${p.code}`}>{SCHEDULE_VIEWS.map(([k, l]) => <button key={k} type="button" role="radio" aria-checked={sv[p.id] === k} className={sv[p.id] === k ? "on" : ""} onClick={() => setSv({ ...sv, [p.id]: k })}>{l}</button>)}</div>
                  {sv[p.id] !== p.schedule_view && <span className="pill warn" style={{ marginLeft: 8 }}>not saved</span>}</td>
              </tr>))}</tbody></table></div>
        </>}
      </FormSection>
      <FormSection icon={CalendarRange} title="Planning & look-ahead" desc="How weekly and monthly look-ahead files become versions and readiness" i={0}>
        <div className="form c2">
          <Field label="Look-ahead week starts on" hint="A 4-week import is filed under the week that starts on this day (on or before the file's data date)" htmlFor="s_week_start_day">
            <select id="s_week_start_day" className="select" value={f.week_start_day} onChange={(e) => setF({ ...f, week_start_day: Number(e.target.value) })}>
              {["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"].map((d, i) => <option key={d} value={i}>{d}</option>)}</select></Field>
          <Field label="Same data date — readiness taken from" hint="When a week and a month have the same data date. Changing it re-applies readiness for every project." htmlFor="s_same_date_precedence">
            <select id="s_same_date_precedence" className="select" value={f.same_date_precedence} onChange={(e) => setF({ ...f, same_date_precedence: e.target.value })}>
              <option value="4w">The 4-week look-ahead (more detailed)</option><option value="4m">The 4-month look-ahead</option><option value="latest">The latest import</option></select></Field>
          <Field label="Constraint register takes Controlled / Uncontrolled activities from" htmlFor="s_register_scope" hint="Changing it re-synchronises the constraint register of every project">
            <select id="s_register_scope" className="select" value={f.register_scope} onChange={(e) => setF({ ...f, register_scope: e.target.value })}>
              <option value="both">The current 4-week and 4-month plans</option><option value="4w">The current 4-week plan only</option><option value="4m">The current 4-month plan only</option></select></Field>
          <Field label="Master schedule import" full><label className="check"><input type="checkbox" checked={f.lock_master_after_import} onChange={(e) => setF({ ...f, lock_master_after_import: e.target.checked })} />Lock the master schedule import for the PCM after each import (the PD unlocks it)</label></Field>
          <Field label="Readiness and constraints" full>
            <p className="small m-0">The form checks (No Issue with a constraint ticked, action dates of ticked constraints) are switched on or off with all other checks in <Link to="/admin/data-rules?kind=la"><b>Import & data rules</b></Link>.</p></Field>
        </div>
      </FormSection>
      <FormSection icon={ShieldAlert} tone="warn" title="Constraint follow-up" desc="Target used on the Constraint Clearance Performance page" i={1}>
        <div className="form">
          <Field label="Look-ahead import checks" full><p className="small m-0">The remarks and action date of each ticked constraint, and the 4-month data date, are switched on or off in <Link to="/admin/data-rules?kind=la"><b>Import & data rules</b></Link>.</p></Field>
          <Field label="Constraint removal rate target" htmlFor="s_crr_target" hint="Target line on the Constraint Clearance Performance page (Last Planner® practice: 80% or more)." error={errs.crr_target}>
            <div className="row" style={{ gap: 6 }}><input id="s_crr_target" type="number" min="1" max="100" className="input" style={{ width: 100 }} value={f.crr_target ?? 80} onChange={(e) => setF({ ...f, crr_target: e.target.value })} /><span>%</span></div></Field>

        </div>
      </FormSection>
      <FormSection icon={EyeOff} title="Excel imports — hidden sheets and columns" desc="Applies to every Excel import: master schedule, 4-week and 4-month look-ahead" i={1}>
        <div className="form">
          <Field label="Hidden sheets" full><label className="check"><input type="checkbox" checked={f.import_skip_hidden_sheets} onChange={(e) => setF({ ...f, import_skip_hidden_sheets: e.target.checked })} />Read only visible sheets — hidden sheets in the workbook are ignored</label></Field>
          <Field label="Hidden columns" full><label className="check"><input type="checkbox" checked={f.import_skip_hidden_columns} onChange={(e) => setF({ ...f, import_skip_hidden_columns: e.target.checked })} />Read only visible columns — hidden columns are ignored, even when their header matches</label></Field>
          <p className="small muted" style={{ gridColumn: "1 / -1" }}>The file check before each import lists the sheets and columns that were ignored. A column that is needed but hidden is reported as not found — unhide it in Excel or clear this option.</p>
        </div>
      </FormSection>
      <FormSection icon={Gauge} tone="warn" title={`Acceptance risk thresholds (${cur()})`} i={1}>
        <p className="small muted">The suggested risk of an uncontrolled-works case from its value. Approvers can always change it.</p>
        <div className="form">
          <Field label="Medium from" hint={amt(toSar(f.risk_medium) || 0)} htmlFor="s_risk_medium" error={errs.risk_medium}><input {...num("risk_medium")} min={0} step={100000} /></Field>
          <Field label="High from" hint={amt(toSar(f.risk_high) || 0)} htmlFor="s_risk_high" error={errs.risk_high}><input {...num("risk_high")} min={0} step={100000} /></Field>
          <Field label="Critical from" hint={amt(toSar(f.risk_critical) || 0)} htmlFor="s_risk_critical" error={errs.risk_critical}><input {...num("risk_critical")} min={0} step={100000} /></Field>
        </div>
      </FormSection>
      <FormSection icon={ShieldCheck} title="Constraint management & critical path" desc="Used by every project" i={2}>
        <div className="form">
          <Field label="Clearance buffer (days)" hint="Required clearance date = earliest planned start of the linked work minus this many days (when no action date is recorded)" htmlFor="s_clearance_buffer_days" error={errs.clearance_buffer_days}><input {...num("clearance_buffer_days")} min={0} max={90} /></Field>
          <Field label="Critical float limit (days)" hint="An activity is critical when the master schedule “Critical” (total float) is equal to or less than this many days. Changing it re-flags every project." htmlFor="s_critical_limit" error={errs.critical_limit}><input {...num("critical_limit")} min={-365} max={365} /></Field>
          <Field label="Near-critical range (days)" hint="Activities whose float is above the critical limit by up to this many days are near-critical" htmlFor="s_near_critical_days" error={errs.near_critical_days}><input {...num("near_critical_days")} min={0} max={365} /></Field>
        </div>
      </FormSection>
      <FormSection icon={BellRing} title="Alerts and thresholds" i={2}>
        <div className="form">
          <Field label="“Due soon” window (days)" hint="Engineering and procurement milestones planned within this many days" htmlFor="s_due_soon_days" error={errs.due_soon_days}><input {...num("due_soon_days")} min={1} max={365} /></Field>
          <Field label="Stale acceptance case (days)" hint="Warn in the bells when a case waits longer than this at one step" htmlFor="s_case_stale_days" error={errs.case_stale_days}><input {...num("case_stale_days")} min={1} max={365} /></Field>
          <Field label="Dropdown values" full><label className="check"><input type="checkbox" checked={f.allow_team_add_values} onChange={(e) => setF({ ...f, allow_team_add_values: e.target.checked })} />Let Project Directors and PCMs add new dropdown values from forms (shared with all projects)</label></Field>
        </div>
      </FormSection>
      <div className="row end"><button className="btn ghost" disabled={!dirty} onClick={() => { setF(toForm(data)); setErrs({}); if (projects.data) setSv(Object.fromEntries(projects.data.map((p) => [p.id, p.schedule_view]))); }}>Discard changes</button><button className="btn primary" disabled={!dirty} onClick={save}>Save settings</button></div>
      <EmailSettings />
    </>
  );
}
