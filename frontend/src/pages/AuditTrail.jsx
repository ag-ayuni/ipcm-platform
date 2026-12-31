import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Download, History, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { api, download, errorText } from "../api";
import { useToast } from "../auth";
import { Card, Empty, FilterBar, Loading, OHead, Overlay, Pagination, Pill, Refreshing, ScopeNote, Spinner } from "../components/ui";
import { useScope, useUrlFilters } from "../hooks";
import { clean, fdt } from "../utils";

const TONE = { auth: "info", settings: "warn", user: "warn", lookup: "warn", team: "warn", project: "brand" };
const val = (v) => (v === null || v === undefined || v === "" ? "—" : typeof v === "boolean" ? (v ? "Yes" : "No") : typeof v === "object" ? JSON.stringify(v) : String(v));

/** Audit trail: who did what, when, from where — every change, decision, import, setting and sign-in. Read-only. */
export default function AuditTrail() {
  const f = useUrlFilters(["q", "entity", "user", "date_from", "date_to", "page", "page_size"]);
  const sc = useScope();
  const toast = useToast();
  const [open, setOpen] = useState(null);
  const [check, setCheck] = useState(null);
  const [verifying, setVerifying] = useState(false);
  const params = clean({ ...f.values, project: sc.param });
  const list = useQuery({ queryKey: ["audit", params], enabled: sc.ready, placeholderData: keepPreviousData, queryFn: () => api.get("/audit/", { params }).then((r) => r.data) });
  const d = list.data;
  if (list.isError) return <Card><Empty title="Not available">{errorText(list.error)}</Empty></Card>;
  if (!d) return <Loading label="Loading the audit trail…" />;
  const verify = async () => {
    setVerifying(true);
    try { const r = await api.post("/audit/verify/"); setCheck(r.data); toast(r.data.ok ? `Audit trail intact — ${r.data.checked.toLocaleString()} entr${r.data.checked === 1 ? "y" : "ies"} checked` : "The audit trail has been changed — see the result", r.data.ok ? "ok" : "bad"); list.refetch(); }
    catch (e) { toast(errorText(e), "bad"); }
    finally { setVerifying(false); }
  };
  const dateInput = (k, label) => <label className="row small" style={{ gap: 6 }}>{label}<input type="date" className="input" style={{ width: 150 }} value={f.values[k]} onChange={(e) => f.set(k, e.target.value)} aria-label={label} /></label>;
  return (
    <>
      <div className="pagehead"><h2>{d.count.toLocaleString()} entr{d.count === 1 ? "y" : "ies"} <ScopeNote sc={sc} /></h2>
        <span className="row">
          {d.can_verify && <button className="btn" onClick={verify} disabled={verifying}>{verifying ? <Spinner size={15} /> : <ShieldCheck />}{verifying ? "Verifying…" : "Verify integrity"}</button>}
          <button className="btn" onClick={() => download("/reports/audit.xlsx", params)}><Download />Export Excel</button>
        </span></div>
      <p className="lead">Every change, approval, decision, import, setting and sign-in is recorded here with the person, time and IP address. Entries cannot be edited or deleted; each one is sealed with a hash linked to the one before, so any tampering shows up in <b>Verify integrity</b>.</p>
      {check && <div className={`banner ${check.ok ? "ok" : "bad"}`}><span>{check.ok ? <><b>Intact.</b> {check.checked.toLocaleString()} sealed entr{check.checked === 1 ? "y" : "ies"} checked — none was changed or removed.</> : <><b>Changed.</b> Entry #{check.first_bad?.id} ({fdt(check.first_bad?.at)}): {check.first_bad?.reason}. Report this to the security team.</>}</span></div>}
      <Refreshing on={list.isFetching}><Card flush>
        <FilterBar f={f} search="Search action, record, note or project" filters={[
          { key: "entity", label: "All areas", options: Object.entries(d.entities || {}) },
        ]} extra={<>{dateInput("date_from", "From")}{dateInput("date_to", "To")}<input className="input" style={{ width: 170 }} placeholder="User name" defaultValue={f.values.user} onBlur={(e) => f.set("user", e.target.value.trim())} onKeyDown={(e) => e.key === "Enter" && f.set("user", e.target.value.trim())} aria-label="User name" /></>} />
        {!d.results.length ? <Empty title="No entries match" icon={History}>Change the filters or the project scope.</Empty> : (
          <div className="tablewrap"><table className="dt">
            <thead><tr><th>Date & time</th><th>User</th><th>Project</th><th>Area</th><th>Record</th><th>Action</th><th>Changes</th><th>IP address</th></tr></thead>
            <tbody>{d.results.map((a) => (
              <tr key={a.id} className="clickable" onClick={() => setOpen(a)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && setOpen(a)}>
                <td className="nowrap">{fdt(a.at)}</td>
                <td>{a.user}{a.role && <span className="muted small"> · {a.role}</span>}</td>
                <td>{a.project || <span className="muted">—</span>}</td>
                <td><Pill tone={TONE[a.entity] || ""}>{a.entity_label}</Pill></td>
                <td className="nowrap">{a.entity_id}</td>
                <td>{a.action}</td>
                <td className="small">{a.changes?.length ? `${a.changes.length} field${a.changes.length > 1 ? "s" : ""}` : a.note ? <span className="muted">{a.note.slice(0, 60)}{a.note.length > 60 ? "…" : ""}</span> : <span className="muted">—</span>}</td>
                <td className="small muted nowrap">{a.ip || "—"}</td>
              </tr>))}</tbody></table></div>)}
        <Pagination data={d} pageSize={f.values.page_size || 25} onPage={(p) => f.set("page", p)} onSize={(z) => f.set("page_size", z)} />
      </Card></Refreshing>
      {open && (
        <Overlay onClose={() => setOpen(null)} label="Audit entry">
          <OHead icon={History} eyebrow={`${open.entity_label} · ${open.entity_id}`} title={open.action} meta={`${fdt(open.at)} · ${open.user}${open.role ? ` (${open.role})` : ""}${open.project ? ` · ${open.project}` : ""}`} onClose={() => setOpen(null)} />
          <div className="ov-body">
            {open.changes?.length > 0 && <table className="dt mb-3"><thead><tr><th>Field</th><th>Before</th><th>After</th></tr></thead>
              <tbody>{open.changes.map((c, i) => <tr key={i}><td>{c.label || c.field}</td><td className="muted">{val(c.from)}</td><td><b>{val(c.to)}</b></td></tr>)}</tbody></table>}
            {open.note && <p><b>Note:</b> {open.note}</p>}
            <p className="small muted">IP address: {open.ip || "—"} · {open.sealed ? "sealed with a hash" : "recorded before sealing was introduced"} · entry #{open.id}</p>
          </div>
        </Overlay>)}
    </>
  );
}
