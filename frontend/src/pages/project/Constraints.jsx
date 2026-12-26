import { useQuery } from "@tanstack/react-query";
import {
  AlertOctagon, CalendarClock, ClipboardList, FileText, History as HistoryIcon, Link2, ListChecks, MessageSquare,
  RefreshCw, Search, ShieldAlert, ShieldCheck, Siren, UserCheck, 
} from "lucide-react";
import { useEffect, useState } from "react";
import { Navigate, useParams, useSearchParams } from "react-router-dom";
import { api, errorText } from "../../api";
import { useToast } from "../../auth";
import { CStatus, Lifecycle, Priority } from "../../components/Controls";
import LookupSelect from "../../components/LookupSelect";
import { ErrorSummary, Field, FormSection, History, InfoGrid, Loading, OHead, Overlay, Pill, StatusDot } from "../../components/ui";
import { useMeta, useProject } from "../../hooks";
import { LinesTable } from "./ConstraintLines";
import { fd, fdt, fmM, mu } from "../../utils";
import { focusFirst, serverFieldErrors } from "../../validation";

/** Older addresses (the register page, the actions page) open Constraints Management with the same meaning. */
export default function ToManagement() {
  const { code, id } = useParams();
  const [sp] = useSearchParams();
  const n = new URLSearchParams();
  const st = sp.get("status");
  if (st === "closed") n.set("status", "closed");
  else if (st === "") n.set("status", "all");
  if (st === "overdue") n.set("overdue", "1");
  ["q", "horizon", "critical", "unassigned", "escalated", "schedule", "owner_party", "control"].forEach((k) => sp.get(k) && n.set(k, sp.get(k)));
  if (["Controlled", "Uncontrolled"].includes(sp.get("type"))) n.set("control", sp.get("type"));
  if (sp.get("new")) { n.set("new", "1"); if (sp.get("activity")) n.set("activity", sp.get("activity")); }
  if (id && /^\d+$/.test(id)) n.set("c", id);
  ["c", "sort", "view", "amount", "column", "overdue"].forEach((k) => sp.get(k) && !n.get(k) && n.set(k, sp.get(k)));
  return <Navigate to={`/p/${code}/constraints-management${n.toString() ? `?${n}` : ""}`} replace />;
}

const TYPE_TONE = { Controlled: "warn", Uncontrolled: "bad", Manual: "brand" };
export function TypePill({ t }) { return <Pill tone={TYPE_TONE[t]}>{t}</Pill>; }


/* ------------------------------------------------------------------ raise a constraint */
function ActivityPicker({ project, value, onChange }) {
  const [q, setQ] = useState("");
  const { data } = useQuery({ queryKey: ["actpick", project.id, q], enabled: q.length >= 2, queryFn: () => api.get(`/projects/${project.id}/activities/`, { params: { q, page_size: 8 } }).then((r) => r.data) });
  return (
    <div>
      <div className="search"><Search /><input className="input" placeholder="Find activities by ID or name (2+ characters)" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Find activities" /></div>
      {q.length >= 2 && <div className="picklist">{(data?.results || []).map((a) => {
        const on = value.some((x) => x.id === a.id);
        return <button type="button" key={a.id} className={on ? "on" : ""} onClick={() => onChange(on ? value.filter((x) => x.id !== a.id) : [...value, a])}>
          <input type="checkbox" readOnly checked={on} tabIndex={-1} /><span><b>{a.activity_id}</b> {a.name}<br /><span className="small muted">{fd(a.start)} → {fd(a.finish)} · <StatusDot status={a.status} /></span></span></button>;
      })}{data && !data.results.length && <p className="small muted p-2">No activity matches.</p>}</div>}
      {value.length > 0 && <div className="chips mt-2">{value.map((a) => <span key={a.id} className="chip">{a.activity_id}<button type="button" onClick={() => onChange(value.filter((x) => x.id !== a.id))} aria-label={`Remove ${a.activity_id}`}>×</button></span>)}</div>}
    </div>
  );
}

function useTeam(project) {
  return useQuery({ queryKey: ["team", project?.id], enabled: !!project && !project.portfolio, queryFn: () => api.get(`/projects/${project.id}/team/`).then((r) => r.data), staleTime: 60_000 });
}

export function NewConstraint({ project, role, preset, onClose }) {
  const { perms } = useProject();
  const toast = useToast();
  const { data: meta } = useMeta();
  const team = useTeam(project);
  const [d, setD] = useState({ title: "", category: "", control: "Controlled", owner_party: "", owner_user: "", required_by: "", forecast_date: "", priority: "Medium", critical: false, description: "", impact: "" });
  const [acts, setActs] = useState([]);
  const [errs, setErrs] = useState({});
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (preset) api.get(`/projects/${project.id}/activities/${preset}/`).then((r) => setActs([r.data])).catch(() => {}); }, [preset, project.id]);
  const up = (k, v) => { setD((x) => ({ ...x, [k]: v })); setErrs((e) => ({ ...e, [k]: undefined })); };
  const labels = { title: "Constraint", activities: "Activities", category: "Category", owner_party: "Responsible party", required_by: "Required clearance", forecast_date: "Forecast", date_identified: "Identified" };
  const save = async () => {
    const e = {};
    if (!d.title.trim()) e.title = "Describe what prevents the work from being ready.";
    if (!d.category) e.category = "Choose a category.";
    if (!d.owner_party && !d.owner_user) e.owner_party = "Assign a responsible party or an accountable owner.";
    if (!acts.length) e.activities = "Link the constraint to at least one activity — it can hold several.";
    if (d.forecast_date && d.required_by && d.forecast_date > d.required_by && !window.__fcok) { /* allowed: shown as forecast late */ }
    if (Object.keys(e).length) { setErrs(e); focusFirst(e, (k) => `nc_${k}`); return; }
    setBusy(true);
    try {
      const r = await api.post(`/projects/${project.id}/controls/constraints/`, { ...d, owner_user: d.owner_user || null, activities: acts.map((a) => a.id) });
      toast(`${r.data.number} is registered${acts.length ? ` with ${acts.length} linked activit${acts.length === 1 ? "y" : "ies"}` : ""}. The responsible team can now follow it in Constraints Management.`, "ok", { title: "Constraint registered" });
      onClose(r.data);
    } catch (er) { const fe = serverFieldErrors(er); if (Object.keys(fe).length) setErrs(fe); toast(errorText(er), "bad"); } finally { setBusy(false); }
  };
  return (
    <Overlay kind="modal" wide onClose={() => onClose()} label="Raise a constraint">
      <OHead onClose={() => onClose()} icon={ShieldAlert} eyebrow={`${project.code} · Identify → Register`} title="Raise a constraint" />
      <div className="ov-body">
        <ErrorSummary errors={errs} labels={labels} idOf={(k) => `nc_${k}`} />
        <FormSection icon={AlertOctagon} title="What prevents the work from being ready?" desc="A constraint, not a risk (might happen) or an issue (already happened)." cols={2} i={0}>
          <Field label="Constraint" required full htmlFor="nc_title" error={errs.title}><input id="nc_title" className="input" maxLength={300} value={d.title} onChange={(e) => up("title", e.target.value)} placeholder="e.g. IFC drawings for HVAC ducts not approved" /></Field>
          <Field label="Category" required htmlFor="nc_category" error={errs.category}><LookupSelect id="nc_category" list="c_category" value={d.category} onChange={(v) => up("category", v)} perms={perms} placeholder="— choose —" /></Field>
          <Field label="Controllability" htmlFor="nc_control" hint="Uncontrolled = held by a party outside the site team"><select id="nc_control" className="select" value={d.control} onChange={(e) => up("control", e.target.value)}><option>Controlled</option><option>Uncontrolled</option></select></Field>
          <Field label="Description" full htmlFor="nc_description"><textarea id="nc_description" className="input" value={d.description} onChange={(e) => up("description", e.target.value)} /></Field>
        </FormSection>
        <FormSection icon={Link2} title="Which work does it hold?" desc="At least one activity is required; link every activity it holds." i={1}>
          <Field label="Activities" required full htmlFor="nc_activities" error={errs.activities} hint={acts.length ? `${acts.length} linked` : "Search and tick one or more activities"}>
            <div id="nc_activities" tabIndex={-1}><ActivityPicker project={project} value={acts} onChange={(v) => { setActs(v); setErrs((x) => ({ ...x, activities: undefined })); }} /></div></Field>
        </FormSection>
        <FormSection icon={UserCheck} title="Who resolves it, by when?" desc="One accountable owner and a clearance date before the planned start." cols={2} i={2}>
          <Field label="Responsible party" required htmlFor="nc_owner_party" error={errs.owner_party}><LookupSelect id="nc_owner_party" list="action_by" value={d.owner_party} onChange={(v) => up("owner_party", v)} perms={perms} placeholder="— choose —" /></Field>
          <Field label="Accountable owner" htmlFor="nc_owner_user" hint="A person on the project team (notified)"><select id="nc_owner_user" className="select" value={d.owner_user} onChange={(e) => up("owner_user", e.target.value)}><option value="">— none —</option>{(team.data || []).filter((m) => m.active).map((m) => <option key={m.user_id} value={m.user_id}>{m.name} · {m.role}</option>)}</select></Field>
          <Field label="Required clearance" htmlFor="nc_required_by" error={errs.required_by} hint={`Leave empty to use the earliest start of the linked activities − ${meta.settings.clearance_buffer_days} days`}><input id="nc_required_by" type="date" className="input" min="2000-01-01" max="2100-12-31" value={d.required_by} onChange={(e) => up("required_by", e.target.value)} /></Field>
          <Field label="Forecast resolution" htmlFor="nc_forecast_date" error={errs.forecast_date} warn={d.forecast_date && d.required_by && d.forecast_date > d.required_by ? "Later than the required date — the work start is at risk" : undefined}><input id="nc_forecast_date" type="date" className="input" min="2000-01-01" max="2100-12-31" value={d.forecast_date} onChange={(e) => up("forecast_date", e.target.value)} /></Field>
          <Field label="Priority" htmlFor="nc_priority"><select id="nc_priority" className="select" value={d.priority} onChange={(e) => up("priority", e.target.value)}>{meta.controls.priorities.map((p) => <option key={p}>{p}</option>)}</select></Field>
          <Field label="Critical path / milestone" htmlFor="nc_critical"><label className="check"><input id="nc_critical" type="checkbox" checked={d.critical} onChange={(e) => up("critical", e.target.checked)} /> Threatens critical activities or a milestone</label></Field>
          <Field label="Impact" full htmlFor="nc_impact"><textarea id="nc_impact" className="input" value={d.impact} onChange={(e) => up("impact", e.target.value)} placeholder="Effect on the schedule, milestones or cost if not cleared in time" /></Field>
        </FormSection>
      </div>
      <div className="ov-foot"><span className="small muted">The owner is notified. The constraint stays Open until the PD or PCM closes it with evidence.</span>
        <span className="row"><button className="btn" onClick={() => onClose()}>Cancel</button><button className="btn primary" disabled={busy} onClick={save}><ShieldAlert />Register constraint</button></span></div>
    </Overlay>
  );
}

/* ------------------------------------------------------------------ detail drawer */
const ACTIONS = {
  close: { label: "Close constraint", icon: ShieldCheck, tone: "ok" },
  escalate: { label: "Escalate", icon: Siren, tone: "danger" },
  reopen: { label: "Reopen", icon: RefreshCw, tone: "" },
};

export function ConstraintDrawer({ project, id, onClose }) {
  const { perms } = useProject();
  const toast = useToast();
  const { data: meta } = useMeta();
  const url = `/projects/${project.id}/controls/constraints/${id}/`;
  const { data: c, refetch } = useQuery({ queryKey: ["constraint", id], queryFn: () => api.get(url).then((r) => r.data) });
  const team = useTeam(project);
  const [tab, setTab] = useState("details");
  const [form, setForm] = useState(null);
  const [act, setAct] = useState(null);
  const [ad, setAd] = useState({});
  const [errs, setErrs] = useState({});
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (c) setForm({ title: c.title, category: c.category, control: c.control, owner_party: c.owner_party, owner_user: c.owner_user?.id || "", conclusion: c.conclusion,
    required_by: c.required_by || "", forecast_date: c.forecast_date || "", priority: c.priority, critical: c.critical, impact: c.impact, description: c.description }); }, [c]);
  if (!c || !form || !meta) return <Overlay onClose={onClose}><Loading /></Overlay>;
  const closed = c.status === "closed";
  const canEdit = c.can_edit && !closed, mg = c.can_manage;
  const dirty = Object.entries(form).filter(([k, v]) => String(v ?? "") !== String((k === "owner_user" ? c.owner_user?.id : c[k]) ?? ""));
  const save = async () => {
    setBusy(true);
    try { await api.patch(url, Object.fromEntries(dirty)); toast(`Your changes to ${c.number} are saved and recorded in its history.`, "ok", { title: "Constraint updated" }); setErrs({}); refetch(); }
    catch (e) { setErrs(serverFieldErrors(e)); toast(errorText(e), "bad"); } finally { setBusy(false); }
  };
  const run = async () => {
    setBusy(true);
    try {
      await api.post(`${url}${act}/`, ad);
      toast({ tone: "ok", ...({
        close: { title: "Constraint closed", text: `${c.number} is closed and its activities are released. The closure is recorded in its history.` },
        escalate: { title: "Constraint escalated", text: `${c.number} was escalated to the next management level, who has been notified.` },
        reopen: { title: "Constraint reopened", text: `${c.number} is open again and back in the team's list.` },
      }[act] || { title: "Done", text: `${c.number} updated.` }) });
      setAct(null); setAd({}); setErrs({}); refetch();
    }
    catch (e) { setErrs(serverFieldErrors(e)); toast(errorText(e), "bad"); } finally { setBusy(false); }
  };
  const avail = [!closed && mg && "close", !closed && mg && c.escalation < 3 && "escalate", closed && mg && "reopen"].filter(Boolean);
  const up = (k, v) => setForm((x) => ({ ...x, [k]: v }));
  const dis = (k) => !canEdit || (["category", "owner_party", "owner_user", "required_by", "priority", "critical"].includes(k) && !mg);
  return (
    <Overlay onClose={onClose} label={`Constraint ${c.number}`}>
      <OHead onClose={onClose} icon={ShieldAlert} eyebrow={`${c.project.code} · ${c.number} · ${c.source_label} · ${c.schedule === "ext" ? "External (Client) schedule" : c.schedule === "int" ? "Internal (Al-Ayuni) schedule" : "not tied to a schedule"}`} title={c.title}
        meta={<><CStatus s={c.status} /><Priority p={c.priority} critical={c.critical} />{c.category && <Pill>{c.category}</Pill>}{c.control && <Pill tone={c.control === "Uncontrolled" ? "bad" : ""}>{c.control}</Pill>}
          {c.overdue && <Pill tone="bad">{c.days_overdue} days overdue — now an issue</Pill>}{c.escalation > 0 && <Pill tone="bad">↑ {c.escalation_label}</Pill>}</>} />
      <div className="ov-body">
        <Lifecycle stage={c.stage} />
        <InfoGrid items={[
          { label: "Responsible party", value: c.owner_party || "—", icon: <UserCheck size={14} /> }, { label: "Accountable owner", value: c.owner_user?.name || "—" },
          { label: "Identified", value: fd(c.date_identified) }, { label: "Work needed from", value: fd(c.need_date) || "—", icon: <CalendarClock size={14} /> },
          { label: "Required clearance", value: fd(c.required_by) || "—", hl: c.overdue }, { label: "Forecast", value: fd(c.forecast_date) || "—", hl: c.forecast_late },
          { label: "Cleared", value: fd(c.actual_date) || "—" }, { label: "Age", value: `${c.age} days` },
          { label: `Holds 4W / 4M (${mu()})`, value: `${fmM(c.v4w)} / ${fmM(c.v4m)}` }, { label: "WBS / package", value: c.package || "—" },
          { label: "Required date from", value: { action: "Earliest action date of its open activities", calculated: "Calculated (start − clearance buffer)", manual: "Set by hand" }[c.required_source] || "—" },
          { label: "Constraint", value: c.column_label },
          { label: "Activities open / released", value: `${c.lines_open} / ${c.lines_closed}` },
          { label: `Released 4W / 4M (${mu()})`, value: `${fmM(c.released.v4w)} / ${fmM(c.released.v4m)}` },
        ]} />
        <div className="tabs" role="tablist">
          {[["details", "Details", FileText], ["links", `Activities (${c.lines_open} open · ${c.lines_closed} released)`, Link2], ["history", `History (${c.events.length})`, HistoryIcon]].map(([k, l, I]) =>
            <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}><I />{l}</button>)}
        </div>
        {tab === "details" && <>
          {avail.length > 0 && <div className="actionbar">{avail.map((k) => { const A = ACTIONS[k]; return <button key={k} className={`btn ${act === k ? A.tone || "primary" : ""}`} onClick={() => { setAct(act === k ? null : k); setAd(k === "escalate" ? { level: Math.min(3, c.escalation + 1) } : {}); setErrs({}); }}><A.icon />{A.label}</button>; })}</div>}
          {act && <ActionForm act={act} c={c} ad={ad} setAd={setAd} errs={errs} meta={meta} busy={busy} run={run} cancel={() => setAct(null)} />}
          {!closed && !mg && <p className="small muted mt-0">The PD or PCM closes this constraint with evidence once it is cleared. Add what you know as a comment in History.</p>}
          {closed && <div className="banner ok"><ShieldCheck /><div><b>Closed {fd(c.actual_date)}{c.verified_by ? ` by ${c.verified_by}` : " automatically — its last activity was cleared"}{c.verified_at ? ` · ${fdt(c.verified_at)}` : ""}</b>{c.evidence && <p className="m-0">{c.evidence}</p>}</div></div>}
          <FormSection icon={ClipboardList} title="Constraint" cols={2} i={0}>
            <Field label="Constraint" full htmlFor="cd_title" error={errs.title}><input id="cd_title" className="input" disabled={!canEdit || c.source === "register"} title={c.source === "register" ? "The constraint of the look-ahead" : undefined} value={form.title} onChange={(e) => up("title", e.target.value)} /></Field>
            <Field label="Category" htmlFor="cd_cat"><LookupSelect id="cd_cat" list="c_category" value={form.category} onChange={(v) => up("category", v)} perms={perms} disabled={dis("category")} /></Field>
            <Field label="Controllability" htmlFor="cd_ctl"><select id="cd_ctl" className="select" disabled={!canEdit} value={form.control} onChange={(e) => up("control", e.target.value)}><option value="">—</option><option>Controlled</option><option>Uncontrolled</option></select></Field>
            <Field label="Conclusion" full htmlFor="cd_concl"><input id="cd_concl" className="input" disabled={!canEdit} value={form.conclusion} onChange={(e) => up("conclusion", e.target.value)} /></Field>
            <Field label="Description" full htmlFor="cd_desc"><textarea id="cd_desc" className="input" disabled={!canEdit} value={form.description} onChange={(e) => up("description", e.target.value)} /></Field>
          </FormSection>
          <FormSection icon={UserCheck} title="Ownership & dates" desc={mg ? undefined : "Owner, required date and priority are set by the PD or PCM."} cols={2} i={1}>
            <Field label="Responsible party" htmlFor="cd_party"><LookupSelect id="cd_party" list="action_by" value={form.owner_party} onChange={(v) => up("owner_party", v)} perms={perms} disabled={dis("owner_party")} /></Field>
            <Field label="Accountable owner" htmlFor="cd_owner"><select id="cd_owner" className="select" disabled={dis("owner_user")} value={form.owner_user} onChange={(e) => up("owner_user", e.target.value)}><option value="">— none —</option>{(team.data || []).filter((m) => m.active).map((m) => <option key={m.user_id} value={m.user_id}>{m.name} · {m.role}</option>)}</select></Field>
            <Field label="Required clearance" htmlFor="cd_req" error={errs.required_by} hint={c.need_date ? `Work needed from ${fd(c.need_date)}` : undefined}><input id="cd_req" type="date" className="input" min="2000-01-01" max="2100-12-31" disabled={dis("required_by")} value={form.required_by} onChange={(e) => up("required_by", e.target.value)} /></Field>
            <Field label="Forecast resolution" htmlFor="cd_fc" error={errs.forecast_date} warn={form.forecast_date && form.required_by && form.forecast_date > form.required_by ? "Later than the required date" : undefined}><input id="cd_fc" type="date" className="input" min="2000-01-01" max="2100-12-31" disabled={!canEdit} value={form.forecast_date} onChange={(e) => up("forecast_date", e.target.value)} /></Field>
            <Field label="Priority" htmlFor="cd_pri"><select id="cd_pri" className="select" disabled={dis("priority")} value={form.priority} onChange={(e) => up("priority", e.target.value)}>{meta.controls.priorities.map((p) => <option key={p}>{p}</option>)}</select></Field>
            <Field label="Critical path / milestone" htmlFor="cd_crit"><label className="check"><input id="cd_crit" type="checkbox" disabled={dis("critical")} checked={form.critical} onChange={(e) => up("critical", e.target.checked)} /> Threatens critical work</label></Field>
            <Field label="Impact" full htmlFor="cd_imp"><textarea id="cd_imp" className="input" disabled={!canEdit} value={form.impact} onChange={(e) => up("impact", e.target.value)} /></Field>
          </FormSection>
        </>}
        {tab === "links" && <LinkedWork c={c} url={url} onDone={refetch} />}
        {tab === "history" && <>
          {!c.can_edit ? null : <CommentBox url={url} onDone={refetch} />}
          <History items={c.events} />
        </>}
      </div>
      <div className="ov-foot"><span className="small muted">Created by {c.created_by} · {fdt(c.created_at)}</span>
        <span className="row"><button className="btn" onClick={onClose}>Close</button>{canEdit && tab === "details" && <button className="btn primary" disabled={!dirty.length || busy} onClick={save}>Save {dirty.length ? `${dirty.length} change${dirty.length > 1 ? "s" : ""}` : ""}</button>}</span></div>
    </Overlay>
  );
}

function ActionForm({ act, c, ad, setAd, errs, meta, busy, run, cancel }) {
  const u = (k, v) => setAd((x) => ({ ...x, [k]: v }));
  const A = ACTIONS[act];
  const help = {
    close: "Close it once the constraint is really cleared — record the evidence. Every activity it still holds is released with its amount. To release some activities only, use the Activities tab. A closed constraint can be reopened; constraints cannot be cancelled.",
    escalate: "Ask for support one level up. The person at that level is notified.",
    reopen: "The constraint has come back. It becomes Open again with the activities that were released by a person or with the constraint and that the look-ahead still shows under it.",
  }[act];
  return (
    <div className="actionform">
      <p className="small muted mt-0">{help}</p>
      <div className="formgrid">
        {act === "close" && <>
          <Field label="Evidence of clearance" required full htmlFor="a_ev" error={errs.evidence}><textarea id="a_ev" className="input" value={ad.evidence || ""} onChange={(e) => u("evidence", e.target.value)} placeholder="e.g. RCRC approval letter 4521, inspection request IR-118 passed, delivery note DN-77" /></Field>
          <Field label="Cleared on" htmlFor="a_ad" error={errs.actual_date} hint="Today if empty"><input id="a_ad" type="date" className="input" max={meta.today} value={ad.actual_date || ""} onChange={(e) => u("actual_date", e.target.value)} /></Field>
        </>}
        {act === "escalate" && <Field label="Escalate to" htmlFor="a_lvl"><select id="a_lvl" className="select" value={ad.level} onChange={(e) => u("level", Number(e.target.value))}>{Object.entries(meta.controls.escalation).filter(([k]) => Number(k) > c.escalation).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></Field>}
        {["escalate", "reopen"].includes(act) && <Field label={act === "escalate" ? "Support needed" : "Why is it reopened?"} required full htmlFor="a_note" error={errs.note}>
          <textarea id="a_note" className="input" value={ad.note || ""} onChange={(e) => u("note", e.target.value)} /></Field>}
      </div>
      <div className="row"><button className="btn" onClick={cancel}>Cancel</button><button className={`btn ${A.tone || "primary"}`} disabled={busy} onClick={run}><A.icon />{A.label}</button></div>
    </div>
  );
}

function CommentBox({ url, onDone }) {
  const [t, setT] = useState("");
  const toast = useToast();
  const send = async () => { try { await api.post(`${url}comment/`, { note: t }); setT(""); toast("Your comment is added to the constraint's history for the team to see.", "ok", { title: "Comment added" }); onDone(); } catch (e) { toast(errorText(e), "bad", { title: "Comment not added" }); } };
  return <div className="row mb-3 nowrap-row"><input className="input grow" placeholder="Add a comment for the team…" value={t} onChange={(e) => setT(e.target.value)} onKeyDown={(e) => e.key === "Enter" && t.trim() && send()} aria-label="Comment" /><button className="btn" disabled={!t.trim()} onClick={send}><MessageSquare />Comment</button></div>;
}

function LinkedWork({ c, url, onDone }) {
  const toast = useToast();
  const [pick, setPick] = useState([]);
  const [busy, setBusy] = useState(false);
  const manual = c.source === "manual";
  const canLink = manual && c.can_edit && c.status !== "closed" && ["PD", "PCM", "ENG", "PROC"].includes(c.role);
  const link = async (body) => {
    setBusy(true);
    try { await api.post(`${url}link/`, body); toast(body.add ? `${body.add.length || ""} activit${body.add.length === 1 ? "y" : "ies"} linked to ${c.number}.`.trim() : `The activity is no longer linked to ${c.number}.`, "ok", { title: body.add ? "Activities linked" : "Activity unlinked" }); setPick([]); onDone(); }
    catch (e) { toast(errorText(e), "bad"); } finally { setBusy(false); }
  };
  const lines = c.activities.map((a) => ({ ...a, project: c.project.code }));
  return <>
    <FormSection icon={ListChecks} title={`Activities (${c.n_activities})`} i={0}
      desc={manual ? "The work this constraint holds — at least one activity stays linked. Release activities one by one, or close the constraint to release all of them."
        : "Every activity the look-ahead shows with this constraint, with its remarks and action date. Release activities one by one, or close the constraint to release all of them; it closes by itself when its last activity is released."}>
      {lines.length ? <LinesTable project={c.project} cid={c.id} lines={lines} canManage={c.can_manage} onDone={onDone} remarksFor={c.source === "register" && c.column !== "none" ? c.column_label : null} />
        : <p className="small muted">No activity linked.</p>}
      {canLink && c.n_activities > 1 && <div className="row mt-2 small" style={{ gap: 6, flexWrap: "wrap" }}><span className="muted">Unlink:</span>{lines.map((a) => <button key={a.id} className="btn sm ghost" disabled={busy} onClick={() => link({ remove: [a.id] })}>{a.activity_id}</button>)}</div>}
      {canLink && <div className="mt-2"><b className="small">Link activities</b><ActivityPicker project={c.project} value={pick} onChange={setPick} />
        {pick.length > 0 && <button className="btn primary sm mt-2" disabled={busy} onClick={() => link({ add: pick.map((a) => a.id) })}><Link2 />Link {pick.length} activit{pick.length === 1 ? "y" : "ies"}</button>}</div>}
      {c.n_activities > c.activities.length && <p className="small muted">Showing the first {c.activities.length}.</p>}
    </FormSection>
  </>;
}
