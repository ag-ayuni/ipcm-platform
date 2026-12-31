import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldAlert, AlertTriangle, ArrowRight, BadgeCheck, CalendarClock, CalendarRange, ChevronLeft, ChevronRight, ClipboardEdit, Gauge, History as HistoryIcon, Layers, ListChecks, Lock, ShieldCheck, Table2 } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../../api";
import { useToast } from "../../auth";
import LookupSelect from "../../components/LookupSelect";
import { ApprovalPill, Confirm, ErrorSummary, Field, FormSection, History, InfoGrid, Journey, Loading, NiPill, OHead, Overlay, Pill, StatusDot, StepPill } from "../../components/ui";
import { focusFirst, serverFieldErrors, validateRecord } from "../../validation";
import { useMeta } from "../../hooks";
import { cur, fd, fdt, fromSar, money, toSar } from "../../utils";
import { CStatus, Due, Priority } from "../../components/Controls";
import { ActStatus, CritPill, ReturnModal, Variance } from "./Register";

const STAGE = { approved: "sum", draft: "pcm", returned: "pcm", submitted: "pd" };

/** Readiness fields grouped the way planners think about them. The constraints have their own editor. */
export const ACTIVITY_GROUPS = [
  { key: "ready", title: "Readiness", desc: "Readiness status from the look-ahead and who acts", icon: Gauge, fields: ["status", "action_by"] },
];
const isCol = (k) => /^[cdr]_/.test(k);

/** The constraints of the look-ahead: select a constraint and its own remarks and action date fields appear next to it. */
export function ColumnEditor({ cols, values, onChange, approved, pending = {}, errs = {}, idp = "f_", disabled }) {
  return <div className="colgrid">{cols.map((c) => {
    const ck = `c_${c.key}`, dk = `d_${c.key}`, rk = `r_${c.key}`, on = values[ck] === true || values[ck] === "true";
    const changed = String(values[ck] ?? false) !== String(approved[ck] ?? false) || (on && (String(values[dk] ?? "") !== String(approved[dk] ?? "") || String(values[rk] ?? "") !== String(approved[rk] ?? "")));
    return <div key={c.key} className={`colrow${on ? " on" : ""}${changed ? " changed" : ""}${ck in pending || dk in pending || rk in pending ? " pend" : ""}`}>
      <label className="colck"><input id={`${idp}${ck}`} type="checkbox" disabled={disabled} checked={on} onChange={(e) => onChange({ [ck]: e.target.checked, ...(e.target.checked ? {} : { [dk]: "", [rk]: "" }) })} />
        <span><b>{c.label}</b><span className="small muted"> · {c.party}</span></span></label>
      {on && <span className="coldate"><label className="small muted" htmlFor={`${idp}${dk}`}>Action date</label>
        <input id={`${idp}${dk}`} type="date" className="input" min="2000-01-01" max="2100-12-31" disabled={disabled} aria-invalid={!!errs[dk] || undefined} value={values[dk] || ""} onChange={(e) => onChange({ [dk]: e.target.value })} />
        {errs[dk] && <span className="small t-bad">{errs[dk]}</span>}</span>}
      {on && <span className="colrem"><label className="small muted" htmlFor={`${idp}${rk}`}>Remarks</label>
        <input id={`${idp}${rk}`} className="input" maxLength={2000} disabled={disabled} value={values[rk] || ""} onChange={(e) => onChange({ [rk]: e.target.value })} placeholder={`What clears the ${c.label.toLowerCase()} constraint`} /></span>}
    </div>;
  })}</div>;
}

function Input({ f, k, value, onChange, perms, disabled, invalid }) {
  const id = `f_${k}`;
  const aria = { "aria-invalid": invalid || undefined, "aria-describedby": invalid ? `${id}-msg` : undefined };
  if (f.type === "date") return <input id={id} type="date" className="input" min="2000-01-01" max="2100-12-31" {...aria} disabled={disabled} value={value || ""} onChange={(e) => onChange(e.target.value)} />;
  if (f.type === "money") return <input id={id} type="number" step="0.01" min="0" inputMode="decimal" className="input" {...aria} disabled={disabled} value={value ?? ""} onChange={(e) => onChange(e.target.value)} />;
  if (f.type === "text") return <textarea id={id} className="input" {...aria} disabled={disabled} maxLength={2000} value={value || ""} onChange={(e) => onChange(e.target.value)} placeholder="Add a short note…" />;
  return <LookupSelect id={id} list={f.lookup} value={value} onChange={onChange} perms={perms} disabled={disabled} />;
}

export default function ActivityDrawer({ project, id, ids, onNav, onClose }) {
  const { data: meta } = useMeta();
  const toast = useToast();
  const qc = useQueryClient();
  const url = `/projects/${project.id}/activities/${id}/`;
  const { data: a, refetch } = useQuery({ queryKey: ["activity", project.id, id], queryFn: () => api.get(url).then((r) => r.data) });
  const [form, setForm] = useState({});
  const [pdForm, setPdForm] = useState({});
  const [reason, setReason] = useState("");
  const [ret, setRet] = useState(false);
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState("details");
  const [errs, setErrs] = useState({});
  const [warns, setWarns] = useState(null);
  const [ask, setAsk] = useState(null);     // { title, text, label, tone, run } — confirmation before an approval-type action
  useEffect(() => {
    if (!a || !meta) return;
    setForm(Object.fromEntries(Object.keys(meta.fields.manual).map((k) => [k, a.pending?.[k] ?? a[k] ?? ""])));
    // money is edited in the display currency and converted back to SAR on save
    setPdForm(Object.fromEntries([...Object.keys(meta.fields.imported), ...Object.keys(meta.fields.manual)].map((k) => [k, meta.fields.imported[k]?.type === "money" ? fromSar(a[k] ?? "") : a[k] ?? ""])));
    setReason("");
  }, [a?.id, a?.approval, a?.history?.length, meta]);
  useEffect(() => { setTab("details"); setErrs({}); setWarns(null); }, [id]);
  if (!a || !meta) return <Overlay onClose={onClose} label="Activity"><Loading /></Overlay>;
  const perms = a.perms || [], can = (p) => perms.includes(p), M = meta.fields.manual, I = meta.fields.imported;
  const drafter = can("draft_readiness"), approver = can("approve_readiness") || can("update_readiness");
  const pos = ids.indexOf(id);
  const act = async (fn, msg) => {
    setBusy(true);
    try { const r = await fn(); toast(typeof msg === "object" ? { ...msg, tone: "ok" } : msg, "ok"); r?.data?.warnings?.length && toast(`Please check: ${r.data.warnings[0]}`, "warn"); await refetch(); qc.invalidateQueries({ queryKey: ["activities"] }); qc.invalidateQueries({ queryKey: ["actstats"] }); qc.invalidateQueries({ queryKey: ["inbox"] }); return true; }
    catch (e) {
      const fe = serverFieldErrors(e);
      if (Object.keys(fe).length) { setErrs(fe); toast("Some values need attention — see the highlighted fields", "bad"); }
      else toast(errorText(e), e.response?.data?.draft_saved ? "warn" : "bad");
      if (e.response?.data?.draft_saved) await refetch();
      return false;
    } finally { setBusy(false); }
  };
  const changes = () => Object.fromEntries(Object.entries(form).filter(([k, v]) => String(v ?? "") !== String(a.pending?.[k] ?? a[k] ?? "")).map(([k, v]) => [k, k.startsWith("d_") && !v ? null : v]));
  const isMoney = (k) => meta.fields.imported[k]?.type === "money";
  const pdOrig = (k) => (isMoney(k) ? fromSar(a[k] ?? "") : a[k] ?? "");
  const pdChanges = () => Object.fromEntries(Object.entries(pdForm).filter(([k, v]) => String(v ?? "") !== String(pdOrig(k))).map(([k, v]) => [k, isMoney(k) ? toSar(v) : k.startsWith("d_") && !v ? null : v]));
  const show = (k, v) => (M[k]?.type === "bool" ? (v === true || v === "true" ? "✓ selected" : "") : M[k]?.type === "date" || I[k]?.type === "date" ? fd(v) : I[k]?.type === "money" ? `${money(v)} ${cur()}` : v) || "—";
  const groups = ACTIVITY_GROUPS.map((g) => ({ ...g, fields: g.fields.filter((k) => M[k]) }));
  const COLS = meta.constraint_columns;
  const lim = meta.settings.critical_limit ?? 2, near = meta.settings.near_critical_days ?? 10;
  const dirty = Object.keys(changes()).length;
  const rules = meta.data_rules?.la;
  const ALLF = { ...I, ...M, activity_id: { label: "Activity ID", type: "text" }, name: { label: "Activity name", type: "text" } };
  const approvedVals = Object.fromEntries(Object.keys(M).map((k) => [k, a.pending?.[k] ?? a[k] ?? ""]));
  const labels = Object.fromEntries(Object.entries(ALLF).map(([k, f]) => [k, f.label]));
  const reqManual = rules?.enforce_in_forms ? (rules.required || []).filter((k) => M[k]) : [];
  // PCM: types / ranges always; required readiness fields only when submitting to the PD
  const pcmCheck = (submit) => validateRecord("la", { ...form }, M, rules, { required: submit ? reqManual : [], settings: meta.settings });
  const pcmSave = async (submit, force = false) => {
    const { errors, warnings } = pcmCheck(submit);
    setErrs(errors);
    if (Object.keys(errors).length) { focusFirst(errors, (k) => `f_${k}`); return; }
    if (submit && warnings.length && !force) { setWarns({ list: warnings, go: () => pcmSave(true, true) }); return; }
    setWarns(null);
    const ok = await act(() => api.patch(url, { changes: changes(), submit }), submit
      ? { title: "Sent for approval", text: `${a.activity_id} was submitted to the Project Director, who has been notified. The new values appear in the summaries once approved.` }
      : { title: "Draft saved", text: `Your changes to ${a.activity_id} are kept as a draft. Submit them to the PD when you are ready.` });
    if (ok) setErrs({});
  };
  const pdCheck = () => validateRecord("la", pdForm, { ...I, ...M }, rules, { required: [], settings: meta.settings });
  const pdSave = async (force = false) => {
    const { errors, warnings } = pdCheck();
    setErrs(errors);
    if (Object.keys(errors).length) { focusFirst(errors, (k) => `f_pd_${k}`); return; }
    if (!reason.trim()) { setErrs({ reason: "Give a reason — it is kept in the activity history." }); focusFirst({ x: 1 }, () => "pdreason"); return; }
    if (warnings.length && !force) { setWarns({ list: warnings, go: () => pdSave(true) }); return; }
    setWarns(null);
    const ok = await act(() => api.post(url + "pd-update/", { changes: pdChanges(), note: reason }), { title: "Activity updated", text: `${a.activity_id} was updated directly. The change and your reason are recorded in the audit trail.` });
    if (ok) { setErrs({}); setTab("details"); }
  };
  const pendCount = Object.keys(a.pending || {}).length;
  const readOnly = !drafter && !approver;

  return (
    <Overlay onClose={onClose} label={`Activity ${a.activity_id}`}>
      <OHead onClose={onClose} icon={ClipboardEdit} eyebrow={<>{project.code} · <b>{a.activity_id}</b> · {a.schedule === "ext" ? "External (Client)" : "Internal (Al-Ayuni)"} schedule{a.in_4w ? " · 4-week plan" : a.in_4m ? " · 4-month plan" : ""}</>} title={a.name}
        meta={<>
          <ApprovalPill state={a.approval} />
          <ActStatus s={a.activity_status} />
          {a.critical && <Pill tone="bad">Critical ({a.critical_value})</Pill>}
          {!a.in_master && <Pill tone="warn">not in the master schedule</Pill>}
          {a.case && <Link to={`/p/${project.code}/lookahead/acceptance/${a.case.id}`}><StepPill step={a.case.step} /></Link>}
          {pendCount > 0 && <Pill tone="warn">{pendCount} pending change{pendCount > 1 ? "s" : ""}</Pill>}
          <span className="grow" />
          <button className="btn sm" disabled={pos <= 0} onClick={() => onNav(ids[pos - 1])} aria-label="Previous activity"><ChevronLeft /><span className="hide-sm">Previous</span></button>
          <button className="btn sm" disabled={pos < 0 || pos >= ids.length - 1} onClick={() => onNav(ids[pos + 1])} aria-label="Next activity"><span className="hide-sm">Next</span><ChevronRight /></button>
        </>} />
      <div className="ov-body">
        {a.data_issue && <div className="banner bad mb-2"><span><b>Data validation issue:</b> readiness is <b>No Issue</b> but {a.checked.length} constraint{a.checked.length > 1 ? "s are" : " is"} ticked ({a.checked.map((x) => x.label).join(", ")}). Clear the constraints or change the readiness to Controlled / Uncontrolled.
          {drafter && <> <button className="btn sm" onClick={() => { setTab("details"); setForm((x) => ({ ...x, ...Object.fromEntries(COLS.flatMap((c) => [[`c_${c.key}`, false], [`d_${c.key}`, ""], [`r_${c.key}`, ""]])) })); }}>Clear all constraints</button></>}</span></div>}
        <Journey current={STAGE[a.approval]} loop={a.approval === "returned" ? "returned by PD" : null} steps={[{ key: "imp", label: "Imported", sub: "master · look-ahead" }, { key: "pcm", label: "PCM drafts", sub: "readiness · action dates" }, { key: "pd", label: "PD approval", sub: "approve / return" }, { key: "sum", label: "In summaries", sub: "approved values" }]} />
        {a.approval === "returned" && a.return_note && <div className="banner bad"><span><b>Returned by the PD:</b> {a.return_note}</span></div>}
        {a.warnings?.length > 0 && <div className="banner warn"><span><b>Please check:</b> {a.warnings.join(" ")}</span></div>}
        <ErrorSummary errors={errs} labels={{ ...labels, reason: "Reason" }} idOf={(k) => (k === "reason" ? "pdreason" : tab === "pd" ? `f_pd_${k}` : `f_${k}`)} />
        <div className="seg mb-3" role="tablist">
          <button role="tab" aria-selected={tab === "details"} className={tab === "details" ? "on" : ""} onClick={() => setTab("details")}><Table2 />Details</button>
          {can("update_readiness") && <button role="tab" aria-selected={tab === "pd"} className={tab === "pd" ? "on" : ""} onClick={() => { setTab("pd"); setErrs({}); }}><ShieldCheck />Director update</button>}
          <button role="tab" aria-selected={tab === "plans"} className={tab === "plans" ? "on" : ""} onClick={() => setTab("plans")}><Layers />Plan versions ({a.plans?.length || 0})</button>
          <button role="tab" aria-selected={tab === "constraints"} className={tab === "constraints" ? "on" : ""} onClick={() => setTab("constraints")}><ShieldAlert />Constraints</button>
          <button role="tab" aria-selected={tab === "history"} className={tab === "history" ? "on" : ""} onClick={() => setTab("history")}><HistoryIcon />History ({a.history?.length || 0})</button>
        </div>

        {tab === "details" && <>
          <FormSection icon={Lock} tone="mut" title="Master schedule" desc="Imported — changed only by a new master schedule or by the Project Director" i={0}>
            <InfoGrid items={[{ label: "Budgeted total cost", value: show("budget", a.budget), hl: true },
              { label: "Start", value: <>{fd(a.start)}{a.start_actual && <span className="act">A</span>}</> }, { label: "Finish", value: <>{fd(a.finish)}{a.finish_actual && <span className="act">A</span>}</> },
              { label: "Activity status", value: <ActStatus s={a.activity_status} /> },
              { label: `Critical (critical ≤ ${lim})`, value: <CritPill v={a.critical_value} critical={a.critical} near={a.critical_value > lim && a.critical_value <= lim + near} /> },
              { label: "Baseline start / finish", value: a.bl_start || a.bl_finish ? `${fd(a.bl_start) || "—"} → ${fd(a.bl_finish) || "—"}` : "Not in the baseline" },
              { label: "Finish vs baseline", value: <Variance d={a.finish_var} /> }, { label: "Baseline critical", value: a.bl_critical_value ?? "–" }]} />
          </FormSection>
          <FormSection icon={CalendarRange} tone="mut" title="Look-ahead" desc={a.readiness_source ? `Readiness taken from ${a.readiness_source}` : "Not listed in a look-ahead yet"} i={1}>
            <InfoGrid items={[{ label: "Current 4-week plan", value: a.in_4w ? "Yes" : "No" }, { label: "Current 4-month plan", value: a.in_4m ? "Yes" : "No" },
              { label: "Responsible department", value: a.party }, { label: "Earliest action date", value: fd(a.due) || "—" }]} />
          </FormSection>
          {a.no_issue_confirmation && <FormSection icon={BadgeCheck} tone="mut" title="No Issue classification" i={1}
            desc={{ confirmed: a.ni_auto ? `Confirmed automatically on ${fdt(a.ni_confirmed_at)} — not classified within 24 hours` : `Confirmed by ${a.ni_confirmed_by || "—"} · ${fdt(a.ni_confirmed_at)}`,
              pending: `Waiting for the Project Manager — due ${fdt(a.ni_due)}; afterwards it is Confirmed automatically`,
              not_confirmed: `Not Confirmed by ${a.ni_confirmed_by || "the PM"} · ${fdt(a.ni_confirmed_at)} — the PCM or PD returns it or classifies it as a constraint on the No Issue page`,
            }[a.ni_state] || "Not sent to the Project Manager yet — the PCM sends the look-ahead for confirmation"}>
            <div className="row" style={{ gap: 12, flexWrap: "wrap" }}>
              <NiPill value={a.no_issue_confirmation} by={a.ni_confirmed_by} at={a.ni_confirmed_at} auto={a.ni_auto} />
              {["", "pending"].includes(a.ni_state) && can("confirm_no_issue") &&
                <button className="btn ok sm" disabled={busy} onClick={() => setAsk({ title: `Confirm ${a.activity_id} as No Issue?`, text: "The activity is marked Confirmed in your name. To mark it Not Confirmed with your notes, use the No Issue page.", label: "Confirm", tone: "ok",
                  run: () => act(() => api.post(`${url}classify/`, { decision: "confirmed" }), { title: "No Issue confirmed", text: `${a.activity_id} is now Confirmed in your name.` }) })}><BadgeCheck size={15} /> Confirm</button>}
            </div>
            {a.ni_note && <p className="small m-0 mt-2"><b>PM notes:</b> {a.ni_note}</p>}
            {a.ni_review_note && <p className="small m-0 mt-2"><b>Returned for confirmation:</b> {a.ni_review_note}</p>}
          </FormSection>}
          {drafter ? <>
            {groups.map((g, gi) => (
              <FormSection key={g.key} icon={g.icon} title={g.title} desc={g.desc} cols={2} i={gi + 2}>
                {g.fields.map((k) => {
                  const f = M[k]; const changed = a.pending && k in a.pending;
                  return <Field key={k} htmlFor={`f_${k}`} label={f.label} full={f.type === "text"} required={reqManual.includes(k)} error={errs[k]}
                    changed={changed || String(form[k] ?? "") !== String(a.pending?.[k] ?? a[k] ?? "")}
                    hint={changed ? `Approved value: ${show(k, a[k])}` : k === "action_by" ? `Empty = the party of the selected constraints (${a.party})` : null}>
                    <Input f={f} k={k} value={form[k]} invalid={!!errs[k]} onChange={(x) => { setForm({ ...form, [k]: x }); if (errs[k]) setErrs(({ [k]: _, ...rest }) => rest); }} perms={perms} /></Field>;
                })}
              </FormSection>
            ))}
            <FormSection icon={ListChecks} title="Constraints, remarks and action dates" desc="Select each constraint that applies and give it its remarks and action date" i={4}>
              {form.status === "No Issue" && COLS.some((c) => form[`c_${c.key}`] === true || form[`c_${c.key}`] === "true") && <p className="small t-bad mb-2">Readiness is No Issue — no constraint may be selected.</p>}
              <ColumnEditor cols={COLS} values={form} approved={approvedVals} pending={a.pending || {}} errs={errs} onChange={(x) => setForm({ ...form, ...x })} />
            </FormSection>
          </> : <>
            {groups.map((g, gi) => (
              <FormSection key={g.key} icon={g.icon} title={g.title} desc={pendCount ? "Approved values and the PCM’s proposal" : g.desc} i={gi + 2}>
                <table className="cmp"><thead><tr><th>Field</th><th>Approved</th>{pendCount > 0 && <th>Proposed by PCM</th>}</tr></thead>
                  <tbody>{g.fields.map((k) => { const p = a.pending && k in a.pending; return (
                    <tr key={k}><td>{M[k].label}</td><td>{show(k, a[k])}</td>{pendCount > 0 && <td className={p ? "pend" : ""}>{p ? <><ArrowRight size={13} className="arrow" /> {show(k, a.pending[k]) === "—" ? "(cleared)" : show(k, a.pending[k])}</> : ""}</td>}</tr>); })}</tbody></table>
              </FormSection>
            ))}
            <FormSection icon={ListChecks} title="Constraints, remarks and action dates" desc={pendCount ? "Approved values and the PCM’s proposal" : undefined} i={4}>
              <table className="cmp"><thead><tr><th>Constraint</th><th>Party</th><th>Approved</th>{pendCount > 0 && <th>Proposed by PCM</th>}</tr></thead>
                <tbody>{COLS.map((c) => {
                  const ck = `c_${c.key}`, dk = `d_${c.key}`, rk = `r_${c.key}`, on = a[ck], pc = a.pending && (ck in a.pending || dk in a.pending || rk in a.pending);
                  const pOn = a.pending?.[ck] ?? on, pD = a.pending?.[dk] !== undefined ? a.pending[dk] : a[dk], pR = a.pending?.[rk] !== undefined ? a.pending[rk] : a[rk];
                  if (!on && !pc) return null;
                  return <tr key={c.key}><td>{c.label}</td><td className="small muted">{c.party}</td><td>{on ? <>✓ {a[dk] ? fd(a[dk]) : <span className="t-warn">no action date</span>}{a[rk] && <><br /><span className="small">{a[rk]}</span></>}</> : "—"}</td>
                    {pendCount > 0 && <td className={pc ? "pend" : ""}>{pc ? <><ArrowRight size={13} className="arrow" /> {pOn ? `✓ ${pD ? fd(pD) : "no action date"}${pR ? ` · ${pR}` : ""}` : "(cleared)"}</> : ""}</td>}</tr>;
                })}</tbody></table>
              {!a.checked.length && !Object.keys(a.pending || {}).some(isCol) && <p className="small muted">No constraint is selected.</p>}
            </FormSection>
          </>}
        </>}

        {tab === "pd" && can("update_readiness") && <>
          <div className="banner warn"><span>Changes here take effect immediately, without a second approval, and are logged with your reason. Imported values are locked for everyone else.</span></div>
          <FormSection icon={Lock} title="Master schedule values" desc="Budgeted total cost and dates" i={0} cols={2}>
            {Object.entries(I).map(([k, f]) => <Field key={k} htmlFor={`f_pd_${k}`} label={f.type === "money" ? `${f.label} (${cur()})` : f.label} locked error={errs[k]} changed={String(pdForm[k] ?? "") !== String(pdOrig(k))}><Input f={f} k={`pd_${k}`} value={pdForm[k]} invalid={!!errs[k]} onChange={(x) => { setPdForm({ ...pdForm, [k]: x }); if (errs[k]) setErrs(({ [k]: _, ...rest }) => rest); }} perms={perms} /></Field>)}
          </FormSection>
          {groups.map((g, gi) => (
            <FormSection key={g.key} icon={g.icon} title={g.title} cols={2} i={gi + 1}>
              {g.fields.map((k) => <Field key={k} htmlFor={`f_pd_${k}`} label={M[k].label} full={M[k].type === "text"} error={errs[k]} changed={String(pdForm[k] ?? "") !== String(a[k] ?? "")}><Input f={M[k]} k={`pd_${k}`} value={pdForm[k]} invalid={!!errs[k]} onChange={(x) => { setPdForm({ ...pdForm, [k]: x }); if (errs[k]) setErrs(({ [k]: _, ...rest }) => rest); }} perms={perms} /></Field>)}
            </FormSection>
          ))}
          <FormSection icon={ListChecks} title="Constraints, remarks and action dates" i={4}>
            <ColumnEditor cols={COLS} values={pdForm} approved={a} errs={errs} idp="f_pd_" onChange={(x) => setPdForm({ ...pdForm, ...x })} />
          </FormSection>
          <FormSection icon={CalendarClock} tone="warn" title="Reason for the change" desc="Required — kept in the activity history" i={6}>
            <Field label="Reason" required htmlFor="pdreason" full error={errs.reason}><textarea id="pdreason" className="input" maxLength={500} value={reason} onChange={(e) => { setReason(e.target.value); if (errs.reason) setErrs(({ reason: _, ...rest }) => rest); }} placeholder="e.g. corrected after site walk with the client" /></Field>
          </FormSection>
        </>}

        {tab === "plans" && <FormSection icon={Layers} title="This activity in the plan versions" desc="The latest revision of every master schedule, week and month that lists it" i={0}>
          {a.plans?.length ? <div className="tablewrap mh-none"><table className="dt"><thead><tr><th>Version</th><th>Readiness</th><th>Constraints</th><th>Start → finish</th><th className="num">Critical</th></tr></thead>
            <tbody>{a.plans.map((l, i) => <tr key={i}><td className="nowrap"><Link to={`/p/${project.code}/schedule/versions?kind=${l.version.kind}&v=${l.version.id}`}><b>{l.version.kind_label}</b></Link><br /><span className="small muted">{l.version.period_label}{l.version.revision > 1 ? ` · rev ${l.version.revision}` : ""}</span></td>
              <td>{l.version.kind === "ms" ? <span className="muted">—</span> : <StatusDot status={l.status} />}</td><td className="wrapcell small">{l.flags.join(", ") || "—"}</td>
              <td className="nowrap small">{fd(l.start)} → {fd(l.finish)}</td><td className="num">{l.critical_value ?? "–"}</td></tr>)}</tbody></table></div>
            : <p className="small muted">Not listed in any version.</p>}
        </FormSection>}
        {tab === "constraints" && <ActivityConstraints project={project} activity={a} perms={perms} />}
        {tab === "history" && <FormSection icon={HistoryIcon} title="Change history" desc="Every draft, submission, approval and direct update" i={0}><History items={a.history} /></FormSection>}
      </div>
      <div className="ov-foot">
        {tab === "pd" ? <>
          <span className="small muted">{Object.keys(pdChanges()).length} field(s) changed</span>
          <span className="row"><button className="btn ghost" onClick={() => setTab("details")}>Cancel</button>
            <button className="btn primary" disabled={busy || !Object.keys(pdChanges()).length} onClick={() => pdSave()}>Apply PD update</button></span>
        </> : drafter ? <>
          <span>{pendCount > 0 ? <button className="btn danger" disabled={busy} onClick={() => setAsk({ title: "Discard your draft?", text: `Your ${pendCount} proposed change(s) to ${a.activity_id} will be removed. The approved values stay as they are.`, label: "Discard draft", tone: "danger",
            run: () => act(() => api.post(url + "discard/"), { title: "Draft discarded", text: `Your proposed changes to ${a.activity_id} were removed; the approved values are unchanged.` }) })}>Discard draft</button> : <span className="small muted">{dirty ? `${dirty} unsaved change(s)` : "Edits are saved as a draft until the PD approves"}</span>}</span>
          <span className="row"><button className="btn" disabled={busy || !dirty} onClick={() => pcmSave(false)}>Save draft</button>
            <button className="btn primary" disabled={busy || (!dirty && !pendCount)} onClick={() => pcmSave(true)}>Save & submit to PD</button></span>
        </> : can("approve_readiness") ? <>
          <span className="small muted">{a.approval === "submitted" ? "Approving moves the proposed values into the approved record and the summaries." : "Nothing awaiting your approval here."}</span>
          <span className="row"><button className="btn danger" disabled={busy || a.approval !== "submitted"} onClick={() => setRet(true)}>Return to PCM</button>
            <button className="btn ok" disabled={busy || a.approval !== "submitted"} onClick={() => setAsk({ title: `Approve the changes to ${a.activity_id}?`, text: "The PCM's proposed values become the approved values and appear in the summaries and reports. The PCM is notified.", label: "Approve", tone: "ok",
              run: () => act(() => api.post(url + "approve/"), { title: "Approved", text: `${a.activity_id}: the proposed values are now approved and shown in the summaries. The PCM has been notified.` }) })}>Approve</button></span>
        </> : <span className="small muted">{readOnly ? "Read-only for your role on this project." : ""}</span>}
      </div>
      {warns && <Confirm icon={AlertTriangle} tone="primary" title="Continue with these warnings?" confirmLabel="Continue anyway" cancelLabel="Review"
        text="These values look unusual. You can continue — or go back and correct them." onClose={() => setWarns(null)} onConfirm={warns.go}>
        <ul style={{ margin: "8px 0 0", paddingLeft: 18 }}>{warns.list.map((w, i) => <li key={i}>{w.message}</li>)}</ul></Confirm>}
      {ret && <ReturnModal count={1} onClose={() => setRet(false)} onReturn={(note) => { setRet(false); act(() => api.post(url + "return/", { note }), { title: "Returned to the PCM", text: `${a.activity_id} was sent back with your reason. The PCM has been notified and can correct and resubmit it.` }); }} />}
      {ask && <Confirm icon={ask.tone === "danger" ? AlertTriangle : BadgeCheck} tone={ask.tone} title={ask.title} text={ask.text} confirmLabel={ask.label} onClose={() => setAsk(null)} onConfirm={() => { const r = ask.run; setAsk(null); r(); }} />}
    </Overlay>
  );
}


function ActivityConstraints({ project, activity, perms }) {
  const { data } = useQuery({ queryKey: ["actcons", project.id, activity.id], queryFn: () => api.get(`/projects/${project.id}/controls/constraints/`, { params: { activity: activity.id, status: "", page_size: 50 } }).then((r) => r.data) });
  if (!data) return <Loading rows={3} />;
  const open = data.results.filter((c) => c.status === "open");
  const ready = activity.status === "No Issue" && !open.length;
  return (
    <FormSection icon={ShieldAlert} title="Constraint register" desc="Constraints linked to this activity — it is ready only when all are verified and closed" i={0}>
      <div className={`banner ${ready ? "ok" : "warn"}`}><span><b>{ready ? "Ready" : "Not ready"}</b> — readiness {activity.status || "not assessed"}{open.length ? `, ${open.length} open constraint${open.length > 1 ? "s" : ""}` : ""}.</span></div>
      {data.results.length ? <table className="dt"><tbody>{data.results.map((c) => (
        <tr key={c.id}><td><Link to={`/p/${project.code}/constraints-management?c=${c.id}`}><b>{c.number}</b></Link><br /><span className="small muted">{c.category}</span></td><td className="wrapcell">{c.title}<br /><span className="small muted">{c.owner_party}</span></td>
          <td><Due c={c} /></td><td><Priority p={c.priority} critical={c.critical} /></td><td><CStatus s={c.status} /></td></tr>))}</tbody></table>
        : <p className="small muted">No constraint is linked to this activity.</p>}
      {!project.portfolio && (perms || []).includes("edit_constraints") && <Link className="btn mt-3" to={`/p/${project.code}/constraints-management?new=1&activity=${activity.id}`}><ShieldAlert />Raise a constraint for this activity</Link>}
    </FormSection>
  );
}
