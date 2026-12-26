/**
 * The activities a constraint holds (constraint lines), and the two ways to clear it:
 *  · release activities one by one (or several at once) — their amount is released, the constraint stays open
 *    until its last activity is released, then it closes by itself;
 *  · close the whole constraint at once — every open activity under it is released.
 * Closing and reopening: PD and PCM, with evidence. Lines cleared in the look-ahead close by themselves.
 */
import { CheckCircle2, ShieldCheck, Undo2 } from "lucide-react";
import { useState } from "react";
import { api, errorText } from "../../api";
import { useToast } from "../../auth";
import { Field, OHead, Overlay, Pill, SchedTag, StatusDot } from "../../components/ui";
import { useMeta } from "../../hooks";
import { exact, fd, fmM, mu } from "../../utils";
import { serverFieldErrors } from "../../validation";

const HOW = { source: "cleared in the look-ahead", person: "closed one by one", constraint: "closed with the constraint" };

function LineStatus({ x }) {
  if (x.line_status === "closed") {
    const d = x.closed_vs_plan;   // actual (closed on) vs planned (action date)
    return <><Pill tone="ok">Closed {fd(x.closed_on)}</Pill>
      {d != null && <div className={`small ${d > 0 ? "t-bad" : "t-ok"}`} title={`Planned ${fd(x.action_date)} · actual ${fd(x.closed_on)}`}>{d > 0 ? `${d} d after the action date` : d < 0 ? `${-d} d before the action date` : "on the action date"}</div>}
      <div className="small muted">{HOW[x.closed_how] || ""}{x.closed_by ? ` · ${x.closed_by}` : ""}</div></>;
  }
  return x.overdue ? <Pill tone="bad">{x.days_overdue} d overdue</Pill> : <Pill tone="brand">Open</Pill>;
}

/** Evidence + clearance date (release / close) or the reason (reopen). */
function ClearForm({ kind, count, label, busy, errs, onCancel, onRun }) {
  const { data: meta } = useMeta();
  const [ev, setEv] = useState("");
  const [ad, setAd] = useState("");
  const [note, setNote] = useState("");
  const reopen = kind === "reopen";
  return (
    <div className="actionform">
      <p className="small muted mt-0">{label}</p>
      <div className="formgrid">
        {!reopen && <>
          <Field label="Evidence of clearance" required full htmlFor={`cl_ev_${kind}`} error={errs.evidence}>
            <textarea id={`cl_ev_${kind}`} className="input" value={ev} onChange={(e) => setEv(e.target.value)} placeholder="e.g. delivery note DN-77, RCRC approval 4521, inspection IR-118 passed" /></Field>
          <Field label="Cleared on" htmlFor={`cl_ad_${kind}`} error={errs.actual_date} hint="Today if empty">
            <input id={`cl_ad_${kind}`} type="date" className="input" max={meta?.today} value={ad} onChange={(e) => setAd(e.target.value)} /></Field>
        </>}
        {reopen && <Field label="Why is it reopened?" required full htmlFor="cl_note" error={errs.note}>
          <textarea id="cl_note" className="input" value={note} onChange={(e) => setNote(e.target.value)} /></Field>}
      </div>
      <div className="row"><button className="btn" onClick={onCancel}>Cancel</button>
        <button className={`btn ${reopen ? "" : "primary"}`} disabled={busy} onClick={() => onRun(reopen ? { note } : { evidence: ev, actual_date: ad || undefined })}>
          {reopen ? <Undo2 /> : <CheckCircle2 />}{reopen ? `Reopen ${count}` : kind === "constraint" ? `Close the constraint and its ${count} open activit${count === 1 ? "y" : "ies"}` : `Close ${count} activit${count === 1 ? "y" : "ies"}`}</button></div>
    </div>
  );
}

/** The activities of one constraint. */
/** remarksFor: the look-ahead constraint whose own “Remarks for …” column is shown (none for “No constraint selected” or a constraint raised by hand). */
export function LinesTable({ project, cid, lines, canManage, hz = "v4m", all, onDone, max, remarksFor }) {
  const toast = useToast();
  const [sel, setSel] = useState(() => new Set());
  const [mode, setMode] = useState(null);
  const [busy, setBusy] = useState(false);
  const [errs, setErrs] = useState({});
  const shown = max ? lines.slice(0, max) : lines;
  const openSel = lines.filter((x) => sel.has(x.line) && x.line_status === "open");
  const closedSel = lines.filter((x) => sel.has(x.line) && x.line_status === "closed");
  const toggle = (id) => setSel((s) => { const n = new Set(s); n.has(id) ? n.delete(id) : n.add(id); return n; });
  const openIds = shown.filter((x) => x.line_status === "open").map((x) => x.line);
  const allOn = openIds.length > 0 && openIds.every((i) => sel.has(i));
  const run = async (body) => {
    const target = mode === "reopen" ? closedSel : openSel;
    setBusy(true);
    try {
      await api.post(`/projects/${project.id}/controls/constraints/${cid}/${mode === "reopen" ? "reopen_line" : "close_line"}/`, { ...body, lines: target.map((x) => x.line) });
      toast(mode === "reopen" ? `${target.length} reopened` : `${target.length} activit${target.length === 1 ? "y" : "ies"} closed — amount released`, "ok", { title: mode === "reopen" ? "Activities reopened" : "Activities closed" });
      setSel(new Set()); setMode(null); setErrs({}); onDone?.();
    } catch (e) { setErrs(serverFieldErrors(e)); toast(errorText(e), "bad"); } finally { setBusy(false); }
  };
  return (
    <div className="act-lines">
      {canManage && sel.size > 0 && !mode && <div className="row mb-2" style={{ gap: 8 }}>
        <span className="small"><b>{sel.size}</b> selected</span>
        {openSel.length > 0 && <button className="btn sm primary" onClick={() => setMode("close")}><CheckCircle2 />Close {openSel.length} activit{openSel.length === 1 ? "y" : "ies"}</button>}
        {closedSel.length > 0 && <button className="btn sm" onClick={() => setMode("reopen")}><Undo2 />Reopen {closedSel.length}</button>}
        <button className="btn sm ghost" onClick={() => setSel(new Set())}>Clear selection</button></div>}
      {mode && <ClearForm kind={mode} count={mode === "reopen" ? closedSel.length : openSel.length} busy={busy} errs={errs} onCancel={() => { setMode(null); setErrs({}); }} onRun={run}
        label={mode === "reopen" ? "The activities are held by the constraint again (only those the look-ahead still shows under it)."
          : "The selected activities are closed under this constraint and their amount is released. The constraint stays open until its last activity is closed, then it closes by itself."} />}
      <div className="tablewrap mh-none act-kids"><table className="dt lines-fixed">
        <colgroup>{canManage && <col style={{ width: 38 }} />}{all && <col style={{ width: 70 }} />}<col style={{ width: remarksFor ? "28%" : "48%" }} />{remarksFor && <col style={{ width: "24%" }} />}<col style={{ width: 112 }} /><col style={{ width: 130 }} /><col style={{ width: 96 }} /><col style={{ width: 96 }} />{canManage && <col style={{ width: 104 }} />}</colgroup>
        <thead><tr>{canManage && <th><input type="checkbox" aria-label="Select all open activities" checked={allOn} disabled={!openIds.length}
          onChange={() => setSel((s) => { const n = new Set(s); openIds.forEach((i) => (allOn ? n.delete(i) : n.add(i))); return n; })} /></th>}
          {all && <th>Project</th>}<th>Activities</th>{remarksFor && <th title={`The “Remarks for ${remarksFor}” column of the look-ahead`}>Remarks</th>}<th title={remarksFor ? `The “Action date for ${remarksFor}” column of the look-ahead` : undefined}>Action Date</th><th>Status</th><th className="num">Revenue ({mu()})</th><th className="num">Released ({mu()})</th>{canManage && <th />}</tr></thead>
        <tbody>{shown.map((x) => (
          <tr key={x.line} className={x.overdue ? "row-bad" : x.line_status === "closed" ? "row-done" : ""}>
            {canManage && <td><input type="checkbox" aria-label={`Select ${x.activity_id}`} checked={sel.has(x.line)} onChange={() => toggle(x.line)} /></td>}
            {all && <td><Pill tone="brand">{x.project}</Pill></td>}
            <td className="wrapcell"><span className="nowrap"><b>{x.activity_id}</b><SchedTag s={x.schedule} any /></span>{x.critical && <span className="small t-bad"> · critical</span>}
              <div className="small">{x.name}</div><div className="small"><StatusDot status={x.readiness} /></div></td>
            {remarksFor && <td className="wrapcell small">{x.remarks || <span className="muted">—</span>}</td>}
            <td className="nowrap">{fd(x.action_date) || <span className="t-warn small">none in the file</span>}
              <div className="small muted">start {fd(x.start)}</div></td>
            <td><LineStatus x={x} /></td>
            <td className="num" title={exact(x[`revenue_${hz}`])}>{fmM(x[`revenue_${hz}`])}</td>
            <td className="num" title={exact(x[`released_${hz}`])}>{x.line_status === "closed" ? <span className="t-ok">{fmM(x[`released_${hz}`])}</span> : <span className="muted">0</span>}</td>
            {canManage && <td className="nowrap">{x.line_status === "open"
              ? <button className="btn sm" title={`Close ${x.activity_id} only`} onClick={() => { setSel(new Set([x.line])); setMode("close"); setErrs({}); }}><CheckCircle2 size={14} />Close</button>
              : <button className="btn sm ghost" title={`Reopen ${x.activity_id}`} onClick={() => { setSel(new Set([x.line])); setMode("reopen"); setErrs({}); }}><Undo2 size={14} />Reopen</button>}</td>}
          </tr>))}</tbody>
      </table>{max && lines.length > max && <p className="small muted p-2 m-0">Showing {max} of {lines.length} — open the constraint for all of them.</p>}</div>
    </div>
  );
}

/** Close a whole constraint: every open activity under it is released at once. */
export function CloseConstraint({ project, k, onClose, onDone }) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const [errs, setErrs] = useState({});
  const run = async (body) => {
    setBusy(true);
    try { await api.post(`/projects/${project.id}/controls/constraints/${k.constraint}/close/`, body); toast(`${k.number} is closed and its activities are released. The closure is recorded in its history.`, "ok", { title: "Constraint closed" }); onDone?.(); onClose(); }
    catch (e) { setErrs(serverFieldErrors(e)); toast(errorText(e), "bad"); } finally { setBusy(false); }
  };
  return (
    <Overlay kind="modal" onClose={onClose} label={`Close ${k.number}`}>
      <OHead onClose={onClose} icon={ShieldCheck} eyebrow={`${k.number} · ${k.column_label}`} title={k.has_remarks === false ? "No remarks given" : k.title} />
      <div className="ov-body">
        <ClearForm kind="constraint" count={k.total_open ?? k.open} busy={busy} errs={errs} onCancel={onClose} onRun={run}
          label="Closing the constraint closes every activity under it all together and releases their amount. It can be reopened later by the PD or PCM." />
      </div>
    </Overlay>
  );
}
