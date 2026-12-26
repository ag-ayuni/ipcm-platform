import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Gavel, ListChecks, Scale, ShieldAlert, TrendingDown } from "lucide-react";
import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, download, errorText } from "../../api";
import { useToast } from "../../auth";
import { Card, Confirm, DataTable, Empty, Field, FormSection, Journey, Loading, OHead, Overlay, Pagination, Pill, RiskPill, SchedTag, Stat, StepPill } from "../../components/ui";
import { useMeta, useProject, useUrlFilters } from "../../hooks";
import { focusFirst, serverFieldErrors } from "../../validation";
import { ago, clean, fd, fdt, fmM, mu, money, toSar, fromSar, conv, cur as curCode } from "../../utils";

const STEPS = [{ key: "pd", label: "PD submits", sub: "per party" }, { key: "vp", label: "VP of PM", sub: "accept or reduce" }, { key: "ceo", label: "CEO Infra BU", sub: "accept or reduce" }, { key: "board", label: "Board", sub: "final confirmation" }, { key: "done", label: "Accepted", sub: "value confirmed" }];
const ROLE_OF = { vp: "VP of Project Management", ceo: "CEO — Infrastructure BU", board: "Board" };

export default function Cases() {
  const { project, can, all, both } = useProject();
  const { caseId } = useParams();
  const nav = useNavigate();
  const f = useUrlFilters(["step", "page", "page_size"]);
  const [hz, setHz] = useState("v4m");
  const [confirm, setConfirm] = useState(false);
  const qc = useQueryClient();
  const toast = useToast();
  const pid = project?.id;
  const ne = useQuery({ queryKey: ["notesc", pid, hz], queryFn: () => api.get(`/projects/${pid}/cases/not-escalated/`, { params: { horizon: hz } }).then((r) => r.data), enabled: pid != null });
  const list = useQuery({ queryKey: ["cases", pid, f.values], queryFn: () => api.get(`/projects/${pid}/cases/`, { params: clean(f.values) }).then((r) => r.data), enabled: pid != null, placeholderData: keepPreviousData });
  if (!project) return <Loading />;
  const n = ne.data, bs = n?.by_step || {};
  const submit = async () => {
    setConfirm(false);
    try { const r = await api.post(`/projects/${pid}/cases/`, { horizon: hz }); toast(`${r.data.created} case(s) sent to the VP of Project Management, who has been notified.`, "ok", { title: "Submitted for acceptance" }); qc.invalidateQueries({ queryKey: ["cases", pid] }); qc.invalidateQueries({ queryKey: ["notesc", pid] }); }
    catch (e) { toast(errorText(e), "bad"); }
  };
  const max = Math.max(1, ...(n?.parties || []).map((p) => p.value));
  return (
    <>
      <div className="pagehead"><h2>{Object.values(bs).reduce((a, b) => a + b, 0)} acceptance case(s): {bs.vp || 0} at VP, {bs.ceo || 0} at CEO, {bs.board || 0} at Board, {bs.cr || 0} in cost reduction, {bs.done || 0} accepted</h2>
        <button className="btn" onClick={() => download(`/reports/${pid}/acceptance.xlsx`)}><Download />Excel report</button></div>
      <Card><Journey current="vp" steps={STEPS} /></Card>
      <Card title="Approved uncontrolled works not yet submitted" actions={<>
        <select className="select w-auto" value={hz} onChange={(e) => setHz(e.target.value)} aria-label="Horizon"><option value="v4w">4 weeks</option><option value="v4m">4 months</option></select>
        <button className="btn primary" disabled={all || !can("submit_cases") || !n?.count} onClick={() => setConfirm(true)}>Submit {n?.parties.length || 0} case(s) to VP</button></>}>
        {all ? <p className="small muted">Combined view — open a single project to submit its cases.</p> : !can("submit_cases") && <p className="small muted">Only the Project Director submits cases.</p>}
        {n?.count ? <>
          <p className="small muted">{n.count} activities · {fmM(n.value)} {mu()} — one case per responsible party. Only PD-approved readiness counts.</p>
          {n.parties.map((p) => <div className="hbar" key={p.party}><span className="t">{p.party} <span className="muted">· {p.count}</span></span><div className="bar" style={{ background: "var(--soft)" }}><i className="s-unc" style={{ width: `${(p.value / max) * 100}%` }} /></div><span className="v">{fmM(p.value)} {mu()}</span></div>)}
        </> : <Empty title="Everything is submitted">Every approved uncontrolled activity in this horizon is already in a case.</Empty>}
      </Card>
      <Card title="Cases" flush>
        <div className="filters"><select className="select w-auto" value={f.values.step} onChange={(e) => f.set("step", e.target.value)} aria-label="Step"><option value="">All steps</option>{Object.entries({ vp: "At VP", ceo: "At CEO", board: "At Board", cr: "Cost reduction", done: "Accepted" }).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>{f.values.step && <button className="btn ghost" onClick={() => f.clear([])}>Clear filters</button>}</div>
        {!list.data ? <Loading /> : <DataTable loading={list.isFetching} rows={list.data.results} onRow={(c) => nav(`/p/${all ? c.project.code : project.code}/lookahead/acceptance/${c.id}`)} columns={[
          ...(all ? [{ key: "project", label: "Project", render: (c) => <Pill tone="brand">{c.project.code}</Pill> }] : []),
          { key: "number", label: "Case", render: (c) => <><b>{c.number}</b><SchedTag s={c.schedule} /><br /><span className="small muted">{fd(c.created_at)}</span></> },
          { key: "party", label: "Responsible party" }, { key: "horizon_label", label: "Horizon" }, { key: "activities_count", label: "Activities", num: true },
          { key: "value_to_accept", label: `Value to accept (${mu()})`, num: true, render: (c) => fmM(c.value_to_accept) },
          { key: "risk", label: "Risk", render: (c) => <RiskPill risk={c.risk} /> },
          { key: "step", label: "Status", render: (c) => <><StepPill step={c.step} /><br /><span className="small muted">{c.label} · {ago(c.step_since)}</span></> },
        ]} empty={<Empty title="No cases yet" />} />}
        <Pagination data={list.data} pageSize={f.values.page_size || 25} onPage={(p) => f.set("page", p)} onSize={(s) => f.set("page_size", s)} />
      </Card>
      {confirm && <Confirm title="Submit uncontrolled works for acceptance?" tone="primary" confirmLabel="Submit to VP" text={`${n.parties.length} case(s), ${fmM(n.value)} ${mu()} (${hz === "v4w" ? "4-weeks" : "4-months"} value). The VP of Project Management is notified.`} onClose={() => setConfirm(false)} onConfirm={submit} />}
      {caseId && <CaseDrawer project={project} id={caseId} onClose={() => { nav(`/p/${project.code}/lookahead/acceptance`); qc.invalidateQueries({ queryKey: ["cases", pid] }); }} />}
    </>
  );
}

function CaseDrawer({ project, id, onClose }) {
  const toast = useToast();
  const qc = useQueryClient();
  const { data: meta } = useMeta();
  const url = `/projects/${project.id}/cases/${id}/`;
  const { data: c, refetch } = useQuery({ queryKey: ["case", id], queryFn: () => api.get(url).then((r) => r.data) });
  const [d, setD] = useState({ note: "", target: "", risk: "", saving: "" });
  const [busy, setBusy] = useState(false);
  const [errs, setErrs] = useState({});
  const [ask, setAsk] = useState(null);     // decision waiting for "are you sure?"
  if (!c) return <Overlay onClose={onClose}><Loading /></Overlay>;
  const cur = c.step === "cr" ? c.cr_from : c.step;
  const lastReq = [...c.events].reverse().find((e) => e.action === "cost_reduction");
  const amount = (v, label) => {
    if (v === "" || v == null) return null;
    const n = Number(v);
    if (Number.isNaN(n)) return `${label} must be a number.`;
    if (n < 0) return `${label} cannot be negative.`;
    if (n > conv(c.value) + 0.005) return `${label} cannot exceed the case value (${fmM(c.value)} ${mu()}).`;
    return null;
  };
  const decide = async (action, sure = false) => {
    const e = {};
    if (action === "reduce" && !d.note.trim()) e.note = "Explain why the exposure is not acceptable — the PD sees this comment.";
    if (action === "respond" && !d.note.trim()) e.note = "Describe the cost-reduction measures.";
    if (action === "respond" && (d.saving === "" || d.saving == null)) e.saving = "Enter the saving achieved (0 if none).";
    const t = action === "reduce" && amount(d.target, "Target cost reduction"); if (t) e.target = t;
    const sv = action === "respond" && amount(d.saving, "Cost reduction achieved"); if (sv) e.saving = sv;
    setErrs(e);
    if (Object.keys(e).length) { focusFirst(e, (k) => `cd_${k}`); toast("Some values need attention — see the highlighted fields.", "bad", { title: "Decision not sent" }); return; }
    if (!sure) { setAsk(action); return; }
    setBusy(true);
    try { await api.post(url + "decide/", { action, ...d, target: toSar(d.target), saving: toSar(d.saving) }); setD({ note: "", target: "", risk: "", saving: "" }); setErrs({}); await refetch(); qc.invalidateQueries({ queryKey: ["inbox"] }); const nxt = c.step === "vp" ? "the CEO — Infrastructure BU" : "the Board";
      toast(action === "accept" ? (c.step === "board"
          ? { title: "Acceptance confirmed", text: `${c.number} has final acceptance from the Board. The Project Director and PCM have been notified.` }
          : { title: "Accepted and forwarded", text: `${c.number} was accepted as is and sent to ${nxt} for the next decision. They have been notified.` })
        : action === "reduce" ? { title: "Cost reduction requested", text: `${c.number} was sent back to the Project Director with your comment. They have been notified and must submit a cost-reduction plan.` }
        : { title: "Plan sent", text: `Your cost-reduction plan for ${c.number} was sent to the ${ROLE_OF[c.cr_from]} for review. They have been notified.` }, "ok"); }
    catch (x) { const fe = serverFieldErrors(x); if (Object.keys(fe).length) setErrs(fe); toast(errorText(x), "bad"); } finally { setBusy(false); }
  };
  const upd = (k, v) => { setD({ ...d, [k]: v }); if (errs[k]) setErrs(({ [k]: _, ...rest }) => rest); };
  const ACT = { submitted: "Submitted for acceptance", accepted: "Accepted as is — forwarded", confirmed: "Board confirmed acceptance", cost_reduction: "Not acceptable — cost reduction required", plan: "Cost-reduction plan submitted" };
  return (
    <Overlay onClose={onClose} label={c.number}>
      <OHead onClose={onClose} icon={ShieldAlert} eyebrow={`${project.code} · ${c.number} · ${c.schedule === "ext" ? "External (Client)" : "Internal (Al-Ayuni)"} schedule · submitted ${fdt(c.created_at)}`} title={`Uncontrolled works held by ${c.party}`}
        meta={<><StepPill step={c.step} /><RiskPill risk={c.risk} /><span className="small muted">{c.label}</span></>} />
      <div className="ov-body">
        <Journey current={c.step === "done" ? "done" : cur} loop={c.step === "cr" ? "cost reduction requested" : null} steps={STEPS} />
        <div className="stats">
          <Stat value={`${fmM(c.value)} ${mu()}`} label={`submitted · ${c.horizon_label}`} />
          <Stat value={`${fmM(c.savings)} ${mu()}`} label="cost reduction agreed" tone="ok" />
          <Stat value={`${fmM(c.value_to_accept)} ${mu()}`} label="value to accept" tone="brand" />
          <Stat value={fd(c.earliest_due) || "—"} label="earliest action date" tone={c.earliest_due && c.earliest_due < new Date().toISOString().slice(0, 10) ? "bad" : ""} />
        </div>
        {c.can_decide && (
          <FormSection icon={Gavel} title={`Your decision — ${ROLE_OF[c.step]}`} desc="Accept the exposure as is, or require a cost-reduction plan from the PD" i={1}>
            <div className="form c2">
              <Field label="Risk assessment"><select className="select" value={d.risk || c.risk} onChange={(e) => setD({ ...d, risk: e.target.value })}>{["Low", "Medium", "High", "Critical"].map((r) => <option key={r}>{r}</option>)}</select></Field>
              <Field label={`Target cost reduction (${curCode()}, optional)`} htmlFor="cd_target" error={errs.target} hint={`Up to ${fmM(c.value)} ${mu()}`}><input id="cd_target" className="input" type="number" min="0" max={Math.round(conv(c.value))} step="1000" inputMode="decimal" value={d.target} onChange={(e) => upd("target", e.target.value)} /></Field>
              <Field label="Comment" htmlFor="cd_note" full error={errs.note} hint="Required when asking for cost reduction"><textarea id="cd_note" className="input" maxLength={2000} value={d.note} onChange={(e) => upd("note", e.target.value)} /></Field>
            </div>
            <div className="row end mt-3">
              <button className="btn warn" disabled={busy} onClick={() => decide("reduce")}>Not acceptable — require cost reduction</button>
              <button className="btn ok" disabled={busy} onClick={() => decide("accept")}>{c.step === "board" ? "Confirm acceptance (final)" : `Accept as is — forward to ${c.step === "vp" ? "CEO" : "Board"}`}</button>
            </div>
            {(ask === "accept" || ask === "reduce") && <Confirm tone={ask === "accept" ? "ok" : "warn"} onClose={() => setAsk(null)} onConfirm={() => { const a = ask; setAsk(null); decide(a, true); }}
              title={ask === "reduce" ? `Require cost reduction for ${c.number}?` : c.step === "board" ? `Give final acceptance to ${c.number}?` : `Accept ${c.number} and forward it?`}
              confirmLabel={ask === "reduce" ? "Require cost reduction" : c.step === "board" ? "Confirm acceptance" : "Accept and forward"}
              text={ask === "reduce" ? `The case goes back to the Project Director with your comment, and they are notified.` : c.step === "board" ? `This is the final decision: ${fmM(c.value)} ${mu()} of uncontrolled works is accepted.` : `The case goes to ${c.step === "vp" ? "the CEO — Infrastructure BU" : "the Board"}, who is notified.`} />}
          </FormSection>
        )}
        {c.can_respond && (
          <FormSection icon={TrendingDown} tone="warn" title="Cost-reduction plan — your response" desc="Describe the measures and the saving achieved" i={1}>
            <p className="small"><b>{lastReq?.user}</b> asked: “{lastReq?.note}”{lastReq?.target ? ` · target ${fmM(lastReq.target)} ${mu()}` : ""}</p>
            <div className="form c2">
              <Field label={`Cost reduction achieved (${curCode()})`} required htmlFor="cd_saving" error={errs.saving} hint={`0 to ${fmM(c.value)} ${mu()}`}><input id="cd_saving" className="input" type="number" min="0" max={Math.round(conv(c.value))} step="1000" inputMode="decimal" value={d.saving} onChange={(e) => upd("saving", e.target.value)} /></Field>
              <Field label="Measures — value engineering, resequencing, scope, recovery from the responsible party" required htmlFor="cd_note" full error={errs.note}><textarea id="cd_note" className="input" maxLength={2000} value={d.note} onChange={(e) => upd("note", e.target.value)} /></Field>
            </div>
            <div className="row end mt-3"><button className="btn primary" disabled={busy} onClick={() => decide("respond")}>Send plan back to {ROLE_OF[c.cr_from]}</button></div>
            {ask === "respond" && <Confirm tone="primary" title={`Send the cost-reduction plan for ${c.number}?`} confirmLabel="Send plan" text={`The ${ROLE_OF[c.cr_from]} receives your measures and saving and decides again.`} onClose={() => setAsk(null)} onConfirm={() => { setAsk(null); decide("respond", true); }} />}
          </FormSection>
        )}
        <FormSection icon={Scale} title="Decision trail" desc="Every submission, decision and plan, newest first" i={2}>
        <ul className="hist">{[...c.events].reverse().map((e, i) => <li key={i}><b>{ACT[e.action] || e.action}</b> · {e.user}{(meta?.roles?.[e.role] || e.role) !== e.user ? ` (${meta?.roles?.[e.role] || e.role})` : ""} · <span className="muted">{fdt(e.at)}</span>
          {e.risk && <> · <Pill>risk {e.risk}</Pill></>}{e.target ? <> · target −{fmM(e.target)} {mu()}</> : null}{e.saving ? <> · saving {fmM(e.saving)} {mu()}</> : null}{e.note && <div>“{e.note}”</div>}</li>)}</ul></FormSection>
        <FormSection icon={ListChecks} title={`Activities in this case (${c.activities.length})`} i={3}>
        <div className="tablewrap" style={{ maxHeight: 360, minHeight: 0 }}><table className="dt"><thead><tr><th>Activity</th><th className="num">{c.horizon_label} value</th><th>Constraints</th><th>Action date</th><th>Constraint remarks</th><th>Now</th></tr></thead>
          <tbody>{c.activities.map((a) => <tr key={a.id}><td><b>{a.activity_id}</b><br /><span className="small muted">{a.name}</span></td><td className="num">{money(a.value)}</td><td>{a.conclusion}</td><td className="nowrap">{fd(a.action_date)}</td><td>{a.constraint}</td>
            <td>{a.status === "Uncontrolled" ? <Pill tone="bad">Uncontrolled</Pill> : <Pill tone="ok">{a.status || "not set"}</Pill>}</td></tr>)}</tbody></table></div></FormSection>
      </div>
    </Overlay>
  );
}
