import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { BadgeCheck, CircleDashed, Clock, ListChecks, Send, ShieldAlert, Undo2, XCircle } from "lucide-react";
import { useState } from "react";
import { api, errorText } from "../../api";
import { useToast } from "../../auth";
import { Card, Confirm, DataTable, Empty, Field, FilterBar, Loading, NiPill, Overlay, OHead, Pagination, Pill, SchedTag, Stat, schedFilter } from "../../components/ui";
import { useMeta, useProject, useUrlFilters } from "../../hooks";
import { clean, fd, fdt, fmM, money, cur, mu } from "../../utils";
import { serverFieldErrors } from "../../validation";
import ActivityDrawer from "./ActivityDrawer";
import { ActStatus, CritPill, wbsFilters } from "./Register";

const KEYS = ["q", "schedule", "window", "confirmation", "wbs_major", "wbs_sub", "critical", "activity_status", "ordering", "page", "page_size"];
const pct = (x) => `${Math.round((x || 0) * 100)}%`;
const w = (x) => `${x.toLocaleString()} activit${x === 1 ? "y" : "ies"}`;

/** No Issue classification: the PCM sends the look-ahead for confirmation (PD confirms it, PM classifies its No Issue activities
 *  within 24 hours — then they are Confirmed automatically); Not Confirmed goes to the PCM and PD, who return it or classify it. */
export default function NoIssue() {
  const { project, all, byId, both } = useProject();
  const { data: meta } = useMeta();
  const f = useUrlFilters(KEYS);
  const qc = useQueryClient();
  const toast = useToast();
  const [sel, setSel] = useState(new Set());
  const [open, setOpen] = useState(null);
  const [ask, setAsk] = useState(null);
  const [busy, setBusy] = useState(false);
  const pid = project?.id;
  const params = { ...clean(f.values), status: "No Issue" };
  const sum = useQuery({ queryKey: ["noissue", pid], enabled: pid != null, queryFn: () => api.get(`/projects/${pid}/no-issue/`).then((r) => r.data) });
  const list = useQuery({ queryKey: ["activities", pid, "ni", params], enabled: pid != null, placeholderData: keepPreviousData,
    queryFn: () => api.get(`/projects/${pid}/activities/`, { params }).then((r) => r.data) });
  if (!project || !meta || !sum.data) return <Loading />;
  const s = sum.data, can = all ? {} : s.can, d = list.data, req = s.request;
  const lim = meta.settings.critical_limit ?? 2, near = meta.settings.near_critical_days ?? 10;
  const refresh = () => ["activities", "actstats", "noissue", "inbox", "portfolio", "notifications"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
  const post = async (fn, ok) => {
    setBusy(true);
    try { const r = await fn(); toast({ tone: "ok", ...ok(r.data) }); setSel(new Set()); setAsk(null); refresh(); return true; }
    catch (e) { toast(errorText(e), "bad"); if (ask) setAsk({ ...ask, errs: serverFieldErrors(e) }); return false; }
    finally { setBusy(false); }
  };
  const target = (onlyState) => (sel.size ? { ids: [...sel] } : { all_matching: true, filters: { ...clean({ ...f.values, page: "", page_size: "", ordering: "" }), status: "No Issue", confirmation: onlyState } });
  const classify = (decision, note) => post(() => api.post(`/projects/${pid}/activities/bulk/`, { action: "classify", decision, note, ...ask.target }),
    (r) => r.affected ? { title: decision === "confirmed" ? "No Issue confirmed" : "Sent to the PCM and PD", text: `${w(r.affected)} ${decision === "confirmed" ? "Confirmed in your name" : "Not Confirmed — the PCM and PD have been notified"}.${r.skipped ? ` ${w(r.skipped)} skipped (already classified).` : ""}` }
      : { tone: "warn", title: "Nothing classified", text: "Every activity in your selection is already classified." });
  const review = (body) => post(() => api.post(`/projects/${pid}/activities/bulk/`, { action: "review", ...body, ...ask.target }),
    (r) => ({ title: body.decision === "return" ? "Returned to the PM" : "Classified as a constraint", text: body.decision === "return" ? `${w(r.affected)} sent back to the Project Manager for confirmation (24 hours).` : `${w(r.affected)} now ${body.control === "Controlled" ? "Controllable" : "Uncontrollable"} — see Constraints Management.` }));
  const state = f.values.confirmation;
  const cols = [
    ...(all ? [{ key: "project", label: "Project", render: (r) => <Pill tone="brand">{byId(r.project_id)?.code || "—"}</Pill> }] : []),
    { key: "activity_id", label: "Activity ID", sort: "activity_id", className: "nowrap", render: (r) => <><b>{r.activity_id}</b><SchedTag s={r.schedule} />{r.data_issue && <><br /><Pill tone="bad" title="Readiness No Issue while constraints are selected">data issue</Pill></>}</> },
    { key: "name", label: "Activity name", sort: "name", className: "trunc", render: (r) => <span title={r.name}>{r.name}</span> },
    { key: "confirmation", label: "Classification", className: "nowrap", render: (r) => <NiPill value={r.no_issue_confirmation} by={r.ni_confirmed_by} at={r.ni_confirmed_at} auto={r.ni_auto} /> },
    { key: "by", label: "By · when", className: "nowrap small", render: (r) => r.ni_state === "pending" ? <span title="Confirmed automatically after this time">Due {fdt(r.ni_due)}</span>
      : r.ni_confirmed_at ? <>{r.ni_auto ? "Automatic" : r.ni_confirmed_by}<br /><span className="muted">{fdt(r.ni_confirmed_at)}</span></> : <span className="muted">—</span> },
    { key: "notes", label: "Notes", className: "trunc small", render: (r) => r.ni_note || r.ni_review_note ? <span title={[r.ni_note && `PM: ${r.ni_note}`, r.ni_review_note && `Returned: ${r.ni_review_note}`].filter(Boolean).join("\n")}>{r.ni_note || r.ni_review_note}</span> : <span className="muted">—</span> },
    { key: "wbs_sub", label: "Work category · package", sort: "wbs_major", className: "nowrap small", render: (r) => r.wbs_major ? <>{r.wbs_major}<br /><span className="muted">{r.wbs_sub}</span></> : <span className="muted">—</span> },
    { key: "window", label: "Look-ahead", className: "nowrap small", render: (r) => [r.in_4w && "4-week", r.in_4m && "4-month"].filter(Boolean).join(" · ") || <span className="muted">—</span> },
    { key: "activity_status", label: "Activity status", sort: "activity_status", render: (r) => <ActStatus s={r.activity_status} /> },
    { key: "start", label: "Start", sort: "start", className: "nowrap", render: (r) => <>{fd(r.start)}{r.start_actual && <span className="act" title="Actual date">A</span>}</> },
    { key: "critical_value", label: "Critical", sort: "critical_value", num: true, render: (r) => <CritPill v={r.critical_value} critical={r.critical} near={r.critical_value > lim && r.critical_value <= lim + near} /> },
    { key: "budget", label: `Budget (${cur()})`, sort: "budget", num: true, render: (r) => money(r.budget) },
  ];
  const pmBar = can.confirm_no_issue && ["", "pending", "not_requested"].includes(state || "") && (sel.size > 0 || s.pending > 0);
  const reviewBar = can.review_no_issue && state === "not_confirmed" && (sel.size > 0 || s.not_confirmed > 0);
  return (
    <>
      <div className="pagehead">
        <div><h2>No Issue confirmation</h2>
          <p className="muted small m-0">The PCM sends the look-ahead for confirmation: the <b>Project Director</b> confirms the look-ahead and the <b>Project Manager</b> classifies each No Issue activity as <b>Confirmed</b> or <b>Not Confirmed</b> within {s.hours} hours — anything left is Confirmed automatically. Not Confirmed goes to the PCM and PD, who return it for confirmation or classify it as a Controllable or Uncontrollable constraint.</p></div>
        {can.request_confirmation && <button className="btn primary" disabled={busy} onClick={() => setAsk({ kind: "request", note: "" })}><Send size={15} /> Send for confirmation</button>}
      </div>
      {!all && <LookaheadBanner req={req} can={can} busy={busy} onConfirm={() => setAsk({ kind: "lookahead", note: "" })} />}
      <div className="stats">
        <Stat value={s.total} label="No Issue activities" icon={ListChecks} onClick={() => f.setMany({ confirmation: "", page: "" })} />
        <Stat value={s.not_requested} label={`not sent yet${s.to_send ? ` · ${s.to_send.toLocaleString()} in the look-ahead` : ""}`} icon={CircleDashed} onClick={() => f.setMany({ confirmation: "not_requested", page: "" })} />
        <Stat value={s.pending} label={`awaiting the PM${s.next_due ? ` · next due ${fdt(s.next_due)}` : ""}`} tone={s.pending ? "warn" : ""} icon={Clock} onClick={() => f.setMany({ confirmation: "pending", page: "" })} />
        <Stat value={s.not_confirmed} label="Not Confirmed — under review" tone={s.not_confirmed ? "bad" : ""} icon={XCircle} onClick={() => f.setMany({ confirmation: "not_confirmed", page: "" })} />
        <Stat value={pct(s.share)} label={`Confirmed · ${s.confirmed.toLocaleString()} (${s.auto.toLocaleString()} automatically)`} tone="ok" icon={BadgeCheck} meter={s.share} onClick={() => f.setMany({ confirmation: "confirmed", page: "" })} />
      </div>
      <Card flush>
        <FilterBar f={f} search="Search ID or name" filters={[
          { key: "confirmation", label: "Any classification", options: [["not_requested", "Not requested"], ["pending", "Awaiting PM"], ["not_confirmed", "Not Confirmed — under review"], ["confirmed", "Confirmed"], ["auto", "Confirmed automatically"]] },
          { key: "window", label: "Any look-ahead", options: [["v4w", "Current 4-week look-ahead"], ["v4m", "Current 4-month look-ahead"]] },
          ...schedFilter(both),
          { key: "critical", label: "Critical or not", options: [["1", `Critical (≤ ${lim} days)`], ["near", `Near-critical (${lim + 1}–${lim + near} days)`], ["neg", "Below 0"]] },
          ...wbsFilters(meta, f.values.wbs_major, true),
          { key: "activity_status", label: "Any activity status", options: meta.activity_statuses.map((x) => [x, x]), more: true },
        ]} />
        {pmBar && (
          <div className="bulkbar">
            <b>{sel.size ? `${sel.size} selected` : "Classify"}</b>
            {!sel.size && <span className="muted">{state ? "every activity matching the filters" : "every activity awaiting you"} —</span>}
            <button className="btn ok" disabled={busy} onClick={() => setAsk({ kind: "confirmed", target: target(state || "pending") })}><BadgeCheck size={15} /> Confirmed</button>
            <button className="btn danger" disabled={busy} onClick={() => setAsk({ kind: "not_confirmed", note: "", target: target(state || "pending") })}><XCircle size={15} /> Not Confirmed</button>
            {sel.size > 0 && <button className="btn ghost" onClick={() => setSel(new Set())}>Clear selection</button>}
          </div>
        )}
        {reviewBar && (
          <div className="bulkbar">
            <b>{sel.size ? `${sel.size} selected` : "Every Not Confirmed activity matching the filters"}</b>
            <button className="btn" disabled={busy} onClick={() => setAsk({ kind: "return", note: "", target: target("not_confirmed") })}><Undo2 size={15} /> Return for confirmation</button>
            <button className="btn primary" disabled={busy} onClick={() => setAsk({ kind: "classify", note: "", control: "", column: "", action_date: "", target: target("not_confirmed") })}><ShieldAlert size={15} /> Classify as constraint</button>
            {sel.size > 0 && <button className="btn ghost" onClick={() => setSel(new Set())}>Clear selection</button>}
          </div>
        )}
        {can.review_no_issue && state !== "not_confirmed" && s.not_confirmed > 0 && <p className="small" style={{ padding: "8px 16px", margin: 0 }}><Pill tone="bad">{w(s.not_confirmed)} Not Confirmed</Pill> <button className="btn sm" onClick={() => f.setMany({ confirmation: "not_confirmed", page: "" })}>Review them</button></p>}
        {can.confirm_no_issue && !pmBar && s.pending > 0 && <p className="small" style={{ padding: "8px 16px", margin: 0 }}><Pill tone="warn">{w(s.pending)} awaiting you</Pill> <button className="btn sm" onClick={() => f.setMany({ confirmation: "pending", page: "" })}>Classify them</button></p>}
        {!d ? <Loading /> : <DataTable loading={list.isFetching} columns={cols} rows={d.results} ordering={f.values.ordering} onSort={(o) => f.set("ordering", o)} onRow={(r) => setOpen(r.id)}
          empty={<Empty title="No activity with readiness No Issue matches">Try clearing a filter.</Empty>}
          selectable={pmBar || reviewBar} selected={sel} onSelect={(ids, on) => setSel((x) => { const n = new Set(x); ids.forEach((i) => (on ? n.add(i) : n.delete(i))); return n; })} />}
        {d && <div className="pager" style={{ borderBottom: "1px solid var(--line)" }}><span>{d.count.toLocaleString()} activities · budget {fmM(d.totals.budget)} {mu()}</span></div>}
        <Pagination data={d} pageSize={f.values.page_size || 25} onPage={(p) => f.set("page", p)} onSize={(z) => f.set("page_size", z)} />
      </Card>
      {open && <ActivityDrawer project={all ? byId(d?.results?.find((r) => r.id === open)?.project_id) || project : project} id={open} ids={d?.results?.map((r) => r.id) || []} onNav={setOpen} onClose={() => { setOpen(null); refresh(); }} />}
      {ask?.kind === "request" && <Confirm tone="primary" icon={Send} title="Send the look-ahead for confirmation?" confirmLabel="Send"
        text={`The Project Director is asked to confirm the look-ahead within one day, and ${s.to_send ? `${w(s.to_send)} with readiness No Issue go` : "no new No Issue activity goes"} to the Project Manager to classify within ${s.hours} hours. Both are notified in the app.`}
        onClose={() => setAsk(null)} onConfirm={() => post(() => api.post(`/projects/${pid}/no-issue/request/`, { note: ask.note }), (r) => ({ title: "Confirmation requested", text: `Sent to the PD and PM — due ${fdt(r.request?.due_at)}.` }))}>
        <Field label="Note (optional)" full htmlFor="ni_req"><textarea id="ni_req" className="input" value={ask.note} onChange={(e) => setAsk({ ...ask, note: e.target.value })} /></Field>
      </Confirm>}
      {ask?.kind === "lookahead" && <Confirm tone="ok" icon={BadgeCheck} title="Confirm the look-ahead?" confirmLabel="Confirm look-ahead"
        text="You confirm the look-ahead the PCM sent you. The PCM is notified." onClose={() => setAsk(null)}
        onConfirm={() => post(() => api.post(`/projects/${pid}/no-issue/confirm-lookahead/`, { note: ask.note }), () => ({ title: "Look-ahead confirmed", text: "The PCM has been notified." }))}>
        <Field label="Comment (optional)" full htmlFor="ni_la"><textarea id="ni_la" className="input" value={ask.note} onChange={(e) => setAsk({ ...ask, note: e.target.value })} /></Field>
      </Confirm>}
      {ask?.kind === "confirmed" && <Confirm tone="ok" icon={BadgeCheck} title={ask.target.ids ? `Confirm ${w(ask.target.ids.length)}?` : "Confirm every activity matching the filters?"} confirmLabel="Confirm"
        text="They are marked Confirmed in your name. An activity goes back to Not requested if its readiness changes later." onClose={() => setAsk(null)} onConfirm={() => classify("confirmed", "")} />}
      {ask?.kind === "not_confirmed" && <Confirm tone="danger" icon={XCircle} title={ask.target.ids ? `Mark ${w(ask.target.ids.length)} Not Confirmed?` : "Mark every activity matching the filters Not Confirmed?"} confirmLabel="Submit to the PCM and PD"
        text="Explain why — your notes go to the PCM and the PD, who return it for confirmation or classify it as a constraint." onClose={() => setAsk(null)} onConfirm={() => classify("not_confirmed", ask.note)}>
        <Field label="Notes" required full htmlFor="ni_note" error={ask.errs?.note}><textarea id="ni_note" className="input" value={ask.note} onChange={(e) => setAsk({ ...ask, note: e.target.value })} placeholder="e.g. Shop drawings not approved yet; access permit expires on Thursday" /></Field>
      </Confirm>}
      {ask?.kind === "return" && <Confirm tone="primary" icon={Undo2} title="Return for confirmation?" confirmLabel="Return to the PM"
        text={`After discussing it with the Project Manager: they classify it again within ${s.hours} hours, then it is Confirmed automatically.`} onClose={() => setAsk(null)} onConfirm={() => review({ decision: "return", note: ask.note })}>
        <Field label="What should the PM check?" required full htmlFor="ni_ret" error={ask.errs?.note}><textarea id="ni_ret" className="input" value={ask.note} onChange={(e) => setAsk({ ...ask, note: e.target.value })} /></Field>
      </Confirm>}
      {ask?.kind === "classify" && <ClassifyForm ask={ask} setAsk={setAsk} cols={s.columns} today={meta.today} busy={busy} onRun={() => review({ decision: "classify", control: ask.control, column: ask.column, action_date: ask.action_date, note: ask.note })} />}
    </>
  );
}

function LookaheadBanner({ req, can, busy, onConfirm }) {
  if (!req) return can.request_confirmation ? <div className="banner"><Send /><div>No look-ahead confirmation has been requested yet. Press <b>Send for confirmation</b> when the look-ahead is ready.</div></div> : null;
  if (req.status === "confirmed") return <div className="banner ok"><BadgeCheck /><div><b>Look-ahead confirmed by {req.confirmed_by}</b> · {fdt(req.confirmed_at)}{req.confirm_note && <> — {req.confirm_note}</>}<span className="muted small"> · requested by {req.requested_by} {fdt(req.requested_at)}</span></div></div>;
  if (req.status !== "open") return null;
  return (
    <div className={`banner ${req.overdue ? "bad" : "warn"}`}><Clock /><div>
      <b>Look-ahead confirmation {req.overdue ? "overdue" : "requested"}</b> by {req.requested_by} · {fdt(req.requested_at)} — the Project Director confirms by <b>{fdt(req.due_at)}</b>. {req.no_issue_sent.toLocaleString()} No Issue activities sent to the PM.{req.note && <> “{req.note}”</>}
      {can.confirm_lookahead && <div className="mt-2"><button className="btn ok sm" disabled={busy} onClick={onConfirm}><BadgeCheck size={15} /> Confirm look-ahead</button></div>}
    </div></div>
  );
}

function ClassifyForm({ ask, setAsk, cols, today, busy, onRun }) {
  const e = ask.errs || {};
  const u = (k, v) => setAsk({ ...ask, [k]: v });
  const col = cols.find((c) => c.key === ask.column);
  return (
    <Overlay kind="modal" onClose={() => setAsk(null)} label="Classify as a constraint">
      <OHead onClose={() => setAsk(null)} icon={ShieldAlert} title={ask.target.ids ? `Classify ${w(ask.target.ids.length)} as a constraint` : "Classify every Not Confirmed activity matching the filters"} />
      <div className="ov-body">
        <p className="muted mt-0">The readiness changes to Controlled or Uncontrolled, the constraint is ticked with its action date and details, and it appears in Constraints Management for its department.</p>
        <div className="formgrid">
          <Field label="Classification" required htmlFor="cl_ctl" error={e.control}><select id="cl_ctl" className="select" value={ask.control} onChange={(x) => u("control", x.target.value)}><option value="">— choose —</option><option value="Controlled">Controllable</option><option value="Uncontrolled">Uncontrollable</option></select></Field>
          <Field label="Constraint" required htmlFor="cl_col" error={e.column} hint={col ? `Department: ${col.department}` : undefined}><select id="cl_col" className="select" value={ask.column} onChange={(x) => u("column", x.target.value)}><option value="">— choose —</option>{cols.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}</select></Field>
          <Field label="Required action date" required htmlFor="cl_ad" error={e.action_date}><input id="cl_ad" type="date" className="input" min={today} max="2100-12-31" value={ask.action_date} onChange={(x) => u("action_date", x.target.value)} /></Field>
          <Field label="Constraint details" required full htmlFor="cl_note" error={e.note}><textarea id="cl_note" className="input" value={ask.note} onChange={(x) => u("note", x.target.value)} placeholder="What is missing, who must act, references" /></Field>
        </div>
      </div>
      <div className="ov-foot"><span /><span className="row"><button className="btn" onClick={() => setAsk(null)}>Cancel</button><button className="btn primary" disabled={busy} onClick={onRun}><ShieldAlert size={15} /> Classify</button></span></div>
    </Overlay>
  );
}
