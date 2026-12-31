import { useQuery } from "@tanstack/react-query";
import { CalendarDays, CheckCircle2, Coins, ClipboardCheck, Flag, Gavel, GitFork, ListTodo, Plus, ShieldCheck, TrendingUp, Undo2, User, XCircle } from "lucide-react";
import { useState } from "react";
import { api, errorText } from "../../api";
import { useToast } from "../../auth";
import { Confirm, Field, FormSection, History, InfoGrid, Loading, OHead, Overlay, Pill } from "../../components/ui";
import { fd, fdt, fmM, mu, todayIso } from "../../utils";
import { serverFieldErrors } from "../../validation";

export const ProgressBar = ({ v, done }) => (
  <span className="tprog" title={`${v}%`}><span className="tprog-bar"><i style={{ width: `${v}%` }} className={done ? "ok" : v >= 50 ? "mid" : ""} /></span><b>{v}%</b></span>
);

export const TaskStatus = ({ t }) => t.status === "completed" ? (t.awaiting_pcm ? <Pill tone="warn"><Gavel size={12} /> Completed · awaiting PCM</Pill> : <Pill tone="ok"><CheckCircle2 size={12} /> Completed {fd(t.completed_date)}</Pill>)
  : t.status === "cancelled" ? <Pill>Cancelled</Pill> : t.overdue ? <Pill tone="bad">Overdue</Pill> : t.status === "in_progress" ? <Pill tone="brand">In progress</Pill> : <Pill tone="warn">Not started</Pill>;

const today = todayIso;

/** The constraint's key figures — activities, amounts, action date — shown where its tasks are created and worked on. */
export function ConstraintFacts({ f }) {
  if (!f) return null;
  const due = f.days_to_action;
  return <InfoGrid items={[
    { label: "Action date", value: f.required_by ? `${fd(f.required_by)}${due == null ? "" : due < 0 ? ` · ${-due} days overdue` : due === 0 ? " · today" : ` · in ${due} day${due === 1 ? "" : "s"}`}` : "Not set", icon: <CalendarDays size={13} />, hl: true },
    { label: "Activities", value: `${f.lines_open} open / ${f.n_activities} total`, icon: <ListTodo size={13} /> },
    { label: `Amount held 4W / 4M (${mu()})`, value: `${fmM(f.held_v4w)} / ${fmM(f.held_v4m)}`, icon: <Coins size={13} /> },
    { label: `Released 4W / 4M (${mu()})`, value: `${fmM(f.released_v4w)} / ${fmM(f.released_v4m)}` },
    { label: "Work needed from", value: fd(f.need_date) || "—" },
    { label: "Critical activities (open)", value: String(f.critical_open ?? 0) },
    { label: "Category · control", value: `${f.category || "—"} · ${f.control || "—"}` },
    { label: "Priority · identified", value: `${f.priority}${f.critical ? " · critical" : ""} · ${fd(f.date_identified)}` },
  ]} />;
}
const left = (r) => r.overdue ? ` · ${-r.days_left} day${r.days_left === -1 ? "" : "s"} late` : r.days_left != null ? ` · ${r.days_left} day${r.days_left === 1 ? "" : "s"} left` : "";

/** One task: details, subtasks, progress updates (100 % completes it; the constraint's last task sends the closure request to
 * the PCM), the PCM's decision, history. */
export default function TaskDrawer({ project, id, onClose, onChanged }) {
  const toast = useToast();
  const url = `/projects/${project.id}/controls/tasks/${id}/`;
  const { data: t, refetch } = useQuery({ queryKey: ["task", id], queryFn: () => api.get(url).then((r) => r.data) });
  const [upd, setUpd] = useState(null);
  const [edit, setEdit] = useState(null);
  const [ask, setAsk] = useState(null);
  const [sub, setSub] = useState(null);          // {mode: "add"} | {mode: "progress", s}
  const [errs, setErrs] = useState({});
  const [busy, setBusy] = useState(false);
  if (!t) return <Overlay onClose={onClose} label="Task"><Loading /></Overlay>;
  const reset = () => { setUpd(null); setEdit(null); setAsk(null); setSub(null); };
  const run = async (fn, ok) => {
    setBusy(true); setErrs({});
    try { const r = await fn(); toast({ tone: "ok", ...ok(r.data) }); reset(); refetch(); onChanged?.(r.data); }
    catch (e) { setErrs(serverFieldErrors(e)); toast(errorText(e), "bad", { title: "Not saved" }); setAsk(null); } finally { setBusy(false); }
  };
  const c = t.constraint;
  const others = t.siblings?.filter((x) => !["completed", "cancelled"].includes(x.status)) || [];
  const saveProgress = () => {
    const pct = Number(upd.progress);
    if (pct === 100 && ask !== "complete") { setAsk("complete"); return; }
    run(() => api.post(`${url}progress/`, { progress: pct, note: upd.note, completed_date: upd.completed_date }),
      (d) => d.status === "completed" ? (d.closure_requested
        ? { title: "Closure request sent", text: `${t.number} is completed. ${c.number} closes when the PCM confirms the closure; you are notified of the decision.` }
        : { title: "Task completed", text: `${t.number} is 100 %. ${c.number} stays open until its other tasks are completed.` })
        : { title: "Progress saved", text: `${t.number} is ${d.progress} % done.` });
  };
  const saveSub = () => {
    if (sub.mode === "add") {
      run(() => api.post(`${url}subtasks/`, { ...sub.v, assignee: sub.v.assignee || null }), (d) => ({ title: "Subtask added", text: `${d.subtasks.at(-1)?.number} is assigned to ${d.subtasks.at(-1)?.assignee_name}, who has been notified.` }));
      return;
    }
    const s = sub.s, pct = Number(sub.v.progress);
    run(() => api.post(`${url}subtasks/${s.id}/`, { progress: pct, note: sub.v.note, completed_date: sub.v.completed_date }),
      (d) => ({ title: pct === 100 ? "Subtask completed" : "Subtask progress saved", text: `${s.number} is ${pct} % — ${t.number} is now ${d.progress} % done.` }));
  };
  const closure = t.closure;
  return (
    <Overlay onClose={onClose} label={`Task ${t.number}`}>
      <OHead onClose={onClose} icon={ListTodo} eyebrow={`Clearance Task Register · ${t.project} · ${t.department}`} title={`${t.number} · ${t.title}`}
        meta={<span className="row" style={{ gap: 6 }}><TaskStatus t={t} /><Pill tone={{ Critical: "bad", High: "warn" }[t.priority] || ""}><Flag size={12} /> {t.priority}</Pill>{t.has_subtasks && <Pill><GitFork size={12} /> {t.subtasks.filter((s) => s.status !== "cancelled").length} subtasks</Pill>}</span>} />
      <div className="ov-body">
        {closure?.status === "pending" && <div className="banner warn"><span className="row"><Gavel size={18} /><span><b>Closure request sent to the PCM</b> · {closure.requested_by} · {fdt(closure.requested_at)}<br /><span className="small">{c.number} closes when the PCM confirms it — on {fd(t.completed_date)}, the completion date. You are notified of the decision.</span></span></span></div>}
        {closure?.decision === "confirmed" && <div className="banner ok"><span className="row"><ShieldCheck size={18} /><span><b>Closure confirmed by {closure.decided_by}</b> · {fdt(closure.decided_at)}<br /><span className="small">{c.number} closed on {fd(c.actual_date)} and its work released.{closure.decision_note ? ` PCM: ${closure.decision_note}` : ""}</span></span></span></div>}
        {closure?.decision === "returned" && t.status !== "completed" && <div className="banner bad"><span className="row"><Undo2 size={18} /><span><b>Closure returned by {closure.decided_by}</b> · {fdt(closure.decided_at)}<br /><span className="small">{closure.decision_note}</span></span></span></div>}
        <div className="tprog-big"><ProgressBar v={t.progress} done={t.status === "completed"} /></div>
        <InfoGrid items={[
          { label: "Assignee", value: t.assignee_name || "Not assigned", icon: <User size={13} />, hl: !t.assignee_name },
          { label: "Responsible department", value: t.department || "—" },
          { label: "Start", value: fd(t.start_date), icon: <CalendarDays size={13} /> },
          { label: "End date", value: `${fd(t.due_date)}${left(t)}`, icon: <CalendarDays size={13} />, hl: t.overdue },
          t.status === "completed" && { label: "Completed", value: `${fd(t.completed_date)} · ${t.completed_by}`, hl: true },
          { label: "Created by", value: t.created_by || "—" },
        ]} />
        {t.description && <p className="small">{t.description}</p>}
        <FormSection icon={ShieldCheck} title={`Constraint ${c.number}`} i={0} tone={c.status === "closed" ? "ok" : "mut"}
          desc={c.status === "closed" ? `Closed on ${fd(c.actual_date)} — work released` : `${c.closure_pending ? "Closure requested — awaiting the PCM" : "Open"} · ${c.owner_party || "no department"}${c.required_by ? ` · action date ${fd(c.required_by)}` : ""} · ${c.control || ""}`}>
          <p className="mt-0"><b>{c.title}</b></p>
          <ConstraintFacts f={t.facts} />
          {t.siblings?.length > 0 && <p className="small muted mb-0">Other tasks of this constraint: {t.siblings.map((x) => `${x.number} (${x.status === "completed" ? "completed" : `${x.progress}%`})`).join(" · ")} — the closure request goes to the PCM when all are completed.</p>}
          <a className="btn sm mt-2" href={`/p/${t.project}/constraints-management?c=${c.id}`}>Open the constraint</a>
        </FormSection>

        <FormSection icon={GitFork} title={`Subtasks${t.has_subtasks ? ` (${t.subtasks.filter((s) => s.status !== "cancelled").length})` : ""}`} i={1}
          desc={t.has_subtasks ? "The task's progress is the weighted average of its subtasks. The task is completed once every subtask is completed." : "Divide the task to share the work: each subtask has one person, its own dates inside the task's dates and a weight."}
          aside={t.can_split && !sub && <button className="btn sm primary" onClick={() => setSub({ mode: "add", v: { title: "", assignee: "", start_date: t.start_date > today() ? t.start_date : today(), due_date: t.due_date, weight: 1, description: "" } })}><Plus size={14} />Add subtask</button>}>
          {t.subtasks.length > 0 ? <table className="dt subtbl">
            <thead><tr><th>Subtask · assignee · dates</th><th>Progress</th><th>Status</th><th /></tr></thead>
            <tbody>{t.subtasks.map((s) => <tr key={s.id} className={s.status === "cancelled" ? "muted" : ""}>
              <td className="wrapcell"><b>{s.number}</b> {s.title}
                <br /><span className="small muted"><User size={11} /> {s.assignee_name} · {fd(s.start_date)} → <b className={s.overdue ? "t-bad" : ""}>{fd(s.due_date)}</b>{s.days_left != null ? left(s) : ""} · weight {s.weight}</span>
                {s.status === "completed" && s.completion_note && <><br /><span className="small">{s.completion_note}</span></>}</td>
              <td className="nowrap"><ProgressBar v={s.progress} done={s.status === "completed"} /></td>
              <td className="nowrap"><TaskStatus t={s} /></td>
              <td className="nowrap">{s.can_update && !sub && <button className="btn sm" onClick={() => setSub({ mode: "progress", s, v: { progress: s.progress, note: "", completed_date: today() } })}>Update</button>}</td>
            </tr>)}</tbody></table>
            : !sub && <p className="small muted m-0">No subtasks — the assignee updates the task's progress directly.</p>}
          {sub?.mode === "add" && <div className="actionform form mt-2">
            <SubFields project={project} t={t} v={sub.v} setV={(v) => setSub({ ...sub, v })} errs={errs} />
            <span className="row"><button className="btn ghost" onClick={() => setSub(null)}>Cancel</button><button className="btn primary" disabled={busy} onClick={saveSub}><Plus size={14} />Add subtask</button></span>
          </div>}
          {sub?.mode === "progress" && <div className="actionform form mt-2">
            <p className="small m-0"><b>{sub.s.number}</b> · {sub.s.title} — {sub.s.assignee_name}</p>
            <Field label={`Progress — ${sub.v.progress} %`} full htmlFor="sp_pct" error={errs.progress}>
              <input id="sp_pct" type="range" min={0} max={100} step={5} value={sub.v.progress} onChange={(e) => setSub({ ...sub, v: { ...sub.v, progress: Number(e.target.value) } })} className="trange" /></Field>
            {Number(sub.v.progress) === 100 && <Field label="Completion date" required htmlFor="sp_cd" error={errs.completed_date}><input id="sp_cd" type="date" className="input" max={today()} value={sub.v.completed_date} onChange={(e) => setSub({ ...sub, v: { ...sub.v, completed_date: e.target.value } })} /></Field>}
            <Field label={Number(sub.v.progress) === 100 ? "What was done" : "Note"} required={Number(sub.v.progress) === 100} full htmlFor="sp_note" error={errs.note}>
              <textarea id="sp_note" className="input" value={sub.v.note} onChange={(e) => setSub({ ...sub, v: { ...sub.v, note: e.target.value } })} /></Field>
            <span className="row"><button className="btn ghost" onClick={() => setSub(null)}>Cancel</button><button className={`btn ${Number(sub.v.progress) === 100 ? "ok" : "primary"}`} disabled={busy} onClick={saveSub}>{Number(sub.v.progress) === 100 ? "Complete subtask" : "Save progress"}</button></span>
          </div>}
        </FormSection>

        {t.can_update && !upd && !sub && <div className="actionbar">
          {!t.has_subtasks && <button className="btn primary" onClick={() => setUpd({ progress: t.progress, note: "", completed_date: today() })}><TrendingUp size={15} />Update progress</button>}
          <button className="btn ok" disabled={t.has_subtasks && t.subtasks_open > 0} title={t.has_subtasks && t.subtasks_open > 0 ? `${t.subtasks_open} subtask(s) still open` : ""}
            onClick={() => setUpd({ progress: 100, note: "", completed_date: today() })}><CheckCircle2 size={15} />Complete (100 %){t.is_last_open ? " · request closure" : ""}</button>
          {t.can_manage && <button className="btn" onClick={() => setEdit({ assignee: t.assignee || "", due_date: t.due_date || "", start_date: t.start_date || "", priority: t.priority })}><User size={15} />Assign · dates</button>}
          {t.can_manage && <button className="btn danger ghost" onClick={() => setAsk({ cancel: true, note: "" })}><XCircle size={15} />Cancel task</button>}
        </div>}
        {t.can_update && t.has_subtasks && t.subtasks_open > 0 && !upd && !sub && <p className="small muted mt-0">Complete is available when every subtask is completed ({t.subtasks_open} still open).</p>}
        {upd && <FormSection icon={TrendingUp} title={Number(upd.progress) === 100 ? "Complete the task" : "Update progress"} i={2}
          desc={Number(upd.progress) === 100 ? (t.is_last_open ? `This is the last open task of ${c.number}: completing it sends the closure request to the PCM, with your note as the evidence. The constraint closes when the PCM confirms it.` : "The task is completed on the completion date with your note as evidence.") : "Move the slider and say what was done."}>
          <div className="actionform form">
            {!t.has_subtasks && <Field label={`Progress — ${upd.progress} %`} full htmlFor="tk_pct" error={errs.progress}>
              <input id="tk_pct" type="range" min={0} max={100} step={5} value={upd.progress} onChange={(e) => setUpd({ ...upd, progress: Number(e.target.value) })} className="trange" /></Field>}
            {Number(upd.progress) === 100 && <Field label="Completion date" required htmlFor="tk_cd" error={errs.completed_date} hint={t.subtasks_done_on ? `Not before ${fd(t.subtasks_done_on)} — the last subtask` : ""}><input id="tk_cd" type="date" className="input" min={t.subtasks_done_on || undefined} max={today()} value={upd.completed_date} onChange={(e) => setUpd({ ...upd, completed_date: e.target.value })} /></Field>}
            <Field label={Number(upd.progress) === 100 ? "Evidence of completion" : "Note"} required={Number(upd.progress) === 100} full htmlFor="tk_note" error={errs.note}>
              <textarea id="tk_note" className="input" value={upd.note} onChange={(e) => setUpd({ ...upd, note: e.target.value })} placeholder={Number(upd.progress) === 100 ? "e.g. Delivery note, inspection request, approval letter — the references the PCM checks" : "What was done since the last update"} /></Field>
            <span className="row"><button className="btn ghost" onClick={() => setUpd(null)}>Cancel</button><button className={`btn ${Number(upd.progress) === 100 ? "ok" : "primary"}`} disabled={busy} onClick={saveProgress}>{Number(upd.progress) === 100 ? (t.is_last_open ? "Complete & request closure" : "Complete task") : "Save progress"}</button></span>
          </div>
        </FormSection>}
        {edit && <FormSection icon={User} title="Assign · dates" i={2}>
          <TaskFields project={project} constraint={c} department={t.department} v={edit} setV={setEdit} errs={errs} />
          <span className="row end"><button className="btn ghost" onClick={() => setEdit(null)}>Cancel</button>
            <button className="btn primary" disabled={busy} onClick={() => run(() => api.patch(url, { ...edit, assignee: edit.assignee || null, start_date: edit.start_date || null, due_date: edit.due_date || null }), () => ({ title: "Task updated", text: `${t.number} is saved; a new assignee is notified.` }))}>Save</button></span>
        </FormSection>}
        <FormSection icon={ClipboardCheck} title="History" i={3}><History items={t.updates.map((u) => ({ ...u, changes: u.changes }))} /></FormSection>
      </div>
      {ask === "complete" && <Confirm tone="ok" icon={CheckCircle2} title={t.is_last_open ? `Complete ${t.number} and request closure?` : `Complete ${t.number}?`} confirmLabel={t.is_last_open ? "Complete & request closure" : "Complete task"}
        text={others.length ? `The task is completed on ${fd(upd.completed_date)}. ${c.number} stays open until its other tasks are completed.`
          : `This is the last open task of ${c.number}: the closure request goes to the PCM with your evidence. When the PCM confirms it, ${c.number} closes on ${fd(upd.completed_date)} and its work is released; the PCM can also return it to your department.`}
        onClose={() => setAsk(null)} onConfirm={saveProgress} />}
      {ask?.cancel && <Confirm tone="danger" title={`Cancel ${t.number}?`} confirmLabel="Cancel task" text="The task and its open subtasks are closed without completing; the constraint stays open." onClose={() => setAsk(null)}
        onConfirm={() => run(() => api.post(`${url}cancel/`, { note: ask.note }), () => ({ title: "Task cancelled", text: `${t.number} is cancelled.` }))}>
        <Field label="Why?" required full htmlFor="tk_cn" error={errs.note}><textarea id="tk_cn" className="input" value={ask.note} onChange={(e) => setAsk({ ...ask, note: e.target.value })} /></Field>
      </Confirm>}
    </Overlay>
  );
}

function useCandidates(project, department) {
  return useQuery({ queryKey: ["task-cand", project.id, department], queryFn: () => api.get(`/projects/${project.id}/controls/tasks/candidates/`, { params: { department: department || undefined } }).then((r) => r.data) });
}

const person = (u) => <option key={u.id} value={u.id}>{u.name}{u.job_title ? ` · ${u.job_title}` : ""}</option>;

/** Task fields: the assignee is a person of the responsible department; the end date is on or before the constraint's action date. */
function TaskFields({ project, constraint, department, v, setV, errs, withText }) {
  const cand = useCandidates(project, department);
  const set = (k, x) => setV({ ...v, [k]: x });
  const ad = constraint?.required_by;
  return (
    <div className="form">
      {withText && <Field label="Task" required full htmlFor="tf_title" error={errs.title}><input id="tf_title" className="input" maxLength={300} value={v.title} onChange={(e) => set("title", e.target.value)} /></Field>}
      <Field label="Assignee" required htmlFor="tf_ass" error={errs.assignee} hint={`A person of ${department}`}><select id="tf_ass" className="select" value={v.assignee || ""} onChange={(e) => set("assignee", e.target.value)}>
        <option value="">— choose —</option>{(cand.data?.department || []).map(person)}</select></Field>
      <Field label="Priority" htmlFor="tf_pr" error={errs.priority}><select id="tf_pr" className="select" value={v.priority} onChange={(e) => set("priority", e.target.value)}>{["Low", "Medium", "High", "Critical"].map((x) => <option key={x}>{x}</option>)}</select></Field>
      <Field label="Start" htmlFor="tf_st" error={errs.start_date}><input id="tf_st" type="date" className="input" max={ad || "2100-12-31"} value={v.start_date || ""} onChange={(e) => set("start_date", e.target.value)} /></Field>
      <Field label="End date" required htmlFor="tf_due" error={errs.due_date} hint={ad ? `On or before the action date ${fd(ad)}` : "The constraint has no action date yet"}><input id="tf_due" type="date" className="input" min={today()} max={ad || "2100-12-31"} value={v.due_date || ""} onChange={(e) => set("due_date", e.target.value)} /></Field>
      {withText && <Field label="Description" full htmlFor="tf_desc"><textarea id="tf_desc" className="input" value={v.description || ""} onChange={(e) => set("description", e.target.value)} placeholder="What has to be done to clear the constraint" /></Field>}
    </div>
  );
}

/** Subtask fields: any member of the project team (the department first); dates inside the task's dates. */
function SubFields({ project, t, v, setV, errs }) {
  const cand = useCandidates(project, t.department);
  const set = (k, x) => setV({ ...v, [k]: x });
  return <>
    <Field label="Subtask" required full htmlFor="st_title" error={errs.title}><input id="st_title" className="input" maxLength={300} value={v.title} onChange={(e) => set("title", e.target.value)} placeholder="The part of the work this person does" /></Field>
    <Field label="Assignee" required htmlFor="st_ass" error={errs.assignee}><select id="st_ass" className="select" value={v.assignee || ""} onChange={(e) => set("assignee", e.target.value)}>
      <option value="">— choose —</option>
      {cand.data?.department?.length > 0 && <optgroup label={t.department}>{cand.data.department.map(person)}</optgroup>}
      {cand.data?.others?.length > 0 && <optgroup label="Project team">{cand.data.others.map(person)}</optgroup>}
    </select></Field>
    <Field label="Weight" htmlFor="st_w" error={errs.weight} hint="Share of the task's work (1–100)"><input id="st_w" type="number" min={1} max={100} className="input" value={v.weight} onChange={(e) => set("weight", e.target.value)} /></Field>
    <Field label="Start" htmlFor="st_st" error={errs.start_date}><input id="st_st" type="date" className="input" min={t.start_date || undefined} max={t.due_date || undefined} value={v.start_date || ""} onChange={(e) => set("start_date", e.target.value)} /></Field>
    <Field label="End date" required htmlFor="st_due" error={errs.due_date} hint={`On or before the task's end date ${fd(t.due_date)}`}><input id="st_due" type="date" className="input" min={v.start_date || undefined} max={t.due_date || undefined} value={v.due_date || ""} onChange={(e) => set("due_date", e.target.value)} /></Field>
  </>;
}

/** New task for an open constraint of the person's department — picked here, or given (from the constraint panel). */
export function NewTask({ project, constraint, department, onClose, onDone }) {
  const toast = useToast();
  const [cid, setCid] = useState(constraint?.id || "");
  const [q, setQ] = useState("");
  const dept = constraint?.owner_party || department;
  const list = useQuery({ queryKey: ["open-constraints", project.id, q, dept], enabled: !constraint,
    queryFn: () => api.get(`/projects/${project.id}/controls/constraints/`, { params: { status: "open", owner_party: dept || undefined, q: q || undefined, page_size: 50 } }).then((r) => r.data.results) });
  const picked = constraint || list.data?.find((x) => String(x.id) === String(cid));
  const det = useQuery({ queryKey: ["constraint-facts", project.id, picked?.id], enabled: !!picked && !picked.facts,
    queryFn: () => api.get(`/projects/${project.id}/controls/constraints/${picked.id}/`).then((r) => r.data) });
  const facts = picked?.facts || det.data?.facts;
  const [v, setV] = useState(() => init(constraint));
  const [errs, setErrs] = useState({});
  const [busy, setBusy] = useState(false);
  function init(c) {
    const ad = c?.required_by || "";
    return { title: c ? `Clear ${c.number}: ${c.title}`.slice(0, 300) : "", assignee: "", start_date: today(), due_date: ad && ad >= today() ? ad : "",
      priority: ["Low", "Medium", "High", "Critical"].includes(c?.priority) ? c.priority : "Medium", description: "" };
  }
  const pick = (id) => { setCid(id); const c = list.data?.find((x) => String(x.id) === String(id)); setV(init(c)); };
  const save = async () => {
    if (!picked) { setErrs({ constraint: "Choose the open constraint." }); return; }
    setBusy(true);
    try {
      const r = await api.post(`/projects/${project.id}/controls/tasks/`, { ...v, constraint: picked.id, assignee: v.assignee || null, due_date: v.due_date || null });
      toast(`${r.data.number} created and assigned to ${r.data.assignee_name}, who has been notified.`, "ok", { title: "Task created" });
      onDone(r.data);
    } catch (e) { setErrs(serverFieldErrors(e)); toast(errorText(e), "bad", { title: "Not created" }); } finally { setBusy(false); }
  };
  const noDate = picked && !picked.required_by;
  return (
    <Overlay kind="modal" wide onClose={onClose} label="New task">
      <OHead onClose={onClose} icon={ListTodo} eyebrow={`Clearance Task Register · ${dept || ""}`} title={picked ? `New task for ${picked.number}` : "New task"} />
      <div className="ov-body">
        {!constraint && <FormSection icon={ShieldCheck} title="Constraint" i={0} desc={`Open constraints of ${dept} — your department creates the tasks of its own constraints.`}>
          <div className="form">
            <Field label="Search open constraints" htmlFor="nt_q"><input id="nt_q" className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Number or title" /></Field>
            <Field label="Constraint" required htmlFor="nt_c" error={errs.constraint}><select id="nt_c" className="select" value={cid} onChange={(e) => pick(e.target.value)}>
              <option value="">— choose —</option>{(list.data || []).map((x) => <option key={x.id} value={x.id}>{x.number} · {x.title.slice(0, 70)}{x.required_by ? ` · action date ${fd(x.required_by)}` : ""}</option>)}</select></Field>
          </div></FormSection>}
        {picked && <FormSection icon={ShieldCheck} title={`Constraint ${picked.number} — ${picked.title}`} i={0} tone="mut" desc="The task must end on or before the action date and clear the open activities below.">
          {facts ? <ConstraintFacts f={facts} /> : <Loading />}</FormSection>}
        {noDate && <div className="banner warn"><span className="row"><CalendarDays size={18} /><span>{picked.number} has no action date yet. A task must end on or before it — ask the PCM to set the constraint's required clearance date.</span></span></div>}
        <FormSection icon={ListTodo} title="Task" i={1}><TaskFields project={project} constraint={picked} department={dept} v={v} setV={setV} errs={errs} withText /></FormSection>
      </div>
      <div className="ov-foot"><span /><span className="row"><button className="btn ghost" onClick={onClose}>Cancel</button><button className="btn primary" disabled={busy || !picked || noDate} onClick={save}>{busy ? "Creating…" : "Create task"}</button></span></div>
    </Overlay>
  );
}
