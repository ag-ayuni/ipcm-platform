import { CircleAlert, Copy, Download, FileWarning, Layers, Search, ShieldCheck, TriangleAlert } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { Empty, Pill } from "./ui";

const DUP = { block: "not allowed — import stops", first: "allowed — first row kept", last: "allowed — last row kept", sum: "allowed — merged (values added)" };
const ERR = { block: "import stops", skip: "rows skipped, valid rows imported", flag: "imported and flagged" };
const PAGE = 50;

function csvCell(v) {
  let s = v == null ? "" : String(v);
  if (/^[=+\-@\t\r]/.test(s)) s = "'" + s; // neutralise spreadsheet formulas
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

function downloadCsv(name, head, rows) {
  const text = [head, ...rows].map((r) => r.map(csvCell).join(",")).join("\r\n");
  const url = URL.createObjectURL(new Blob(["﻿" + text], { type: "text/csv;charset=utf-8" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

/** Completeness per column, values new to the agreed lists and spelling variants (collapsed by default). */
function QualityDetails({ q }) {
  const low = (q.completeness || []).filter((c) => c.pct < 100);
  const n = (q.new_values?.length || 0) + (q.variants?.length || 0);
  if (!q.completeness?.length && !n) return null;
  return (
    <details className="qdetails mb-2">
      <summary><b>Column completeness and agreed values</b> — {low.length ? `${low.length} column${low.length > 1 ? "s" : ""} not fully filled` : "every column filled"}{n ? ` · ${n} value check${n > 1 ? "s" : ""} to review` : ""}</summary>
      <div className="grid2 mt-2">
        <div>
          <div className="small muted mb-1">Share of rows with a value, per column (required columns in bold)</div>
          <div className="complist">{(q.completeness || []).map((c) => (
            <div key={c.field} className="comprow" title={`${c.filled.toLocaleString()} of ${(q.records ?? q.rows).toLocaleString()} rows`}>
              <span className={c.required ? "b" : ""}>{c.label}</span>
              <span className="compbar"><i style={{ width: `${c.pct}%`, background: c.pct === 100 ? "var(--ok)" : c.pct >= 80 ? "var(--warn)" : "var(--bad)" }} /></span>
              <span className="num">{c.pct}%</span></div>))}</div>
        </div>
        <div>
          {q.new_values?.length > 0 && <><div className="small muted mb-1">Values not in the agreed lists (Administration → Lookups) — check the spelling; new values are added to the list on import</div>
            {q.new_values.map((v) => <p key={v.field} className="small"><b>{v.label}:</b> {v.values.map((x) => `“${x.value}” (${x.rows})`).join(", ")}{v.more ? ` and ${v.more} more` : ""}</p>)}</>}
          {q.variants?.length > 0 && <><div className="small muted mb-1 mt-2">Same value written in different ways — use one spelling</div>
            {q.variants.map((v, i) => <p key={i} className="small"><b>{v.label}:</b> {v.values.map((x) => `“${x.value}”${x.agreed ? " (agreed)" : ""}${x.rows ? ` ${x.rows} row${x.rows > 1 ? "s" : ""}` : ""}`).join(" · ")}</p>)}</>}
          {!n && <p className="small muted">All list values match the agreed lists, with one spelling each.</p>}
        </div>
      </div>
    </details>
  );
}

/**
 * Shows the result of the file / data checks: duplicates, possible duplicates, errors and warnings.
 * report: the `quality` object from the API. source: "file" (rows are Excel rows) or "data" (stored records).
 * openRecord(key): optional — link a code to its record.
 */
export default function ImportReport({ report: q, keyLabel = "Code", source = "file", openRecord, fileName = "report" }) {
  const { user } = useAuth();
  const errors = useMemo(() => (q?.issues || []).filter((i) => i.level === "error"), [q]);
  const warnings = useMemo(() => (q?.issues || []).filter((i) => i.level === "warning"), [q]);
  const first = q?.duplicates?.length ? "dup" : errors.length ? "err" : q?.similar?.length ? "sim" : warnings.length ? "warn" : "dup";
  const [tab, setTab] = useState(first);
  const [s, setS] = useState("");
  const [page, setPage] = useState(1);
  if (!q) return null;
  const clean = !q.duplicates.length && !q.similar.length && !q.issues.length && !q.missing_columns?.length;
  const rowRef = (r) => (source === "file" ? (r ? `Row ${r}` : "P6 sheet") : "");
  const like = (t) => !s || String(t).toLowerCase().includes(s.toLowerCase());
  const lists = {
    dup: q.duplicates.filter((d) => like(d.key)),
    sim: q.similar.filter((d) => like(d.keys.join(" ") + d.reason)),
    err: errors.filter((i) => like(`${i.key} ${i.label} ${i.message}`)),
    warn: warnings.filter((i) => like(`${i.key} ${i.label} ${i.message}`)),
  };
  const cur = lists[tab];
  const pages = Math.max(1, Math.ceil(cur.length / PAGE));
  const view = cur.slice((page - 1) * PAGE, page * PAGE);
  const pick = (t) => { setTab(t); setPage(1); };
  const code = (k) => (openRecord ? <button type="button" className="linkbtn" onClick={() => openRecord(k)}><b>{k}</b></button> : <b>{k}</b>);
  const exportCsv = () => {
    const rows = [
      ...q.duplicates.map((d) => ["Duplicate", d.key, d.rows.filter(Boolean).join(" "), "", `Appears ${d.count} times${d.differs?.length ? ` — differs in ${d.differs.join(", ")}` : ""}`]),
      ...q.similar.map((d) => ["Possible duplicate", d.keys.join(" | "), d.rows.join(" "), "", d.reason + (d.existing?.length ? ` (already stored: ${d.existing.join(", ")})` : "")]),
      ...q.issues.map((i) => [i.level === "error" ? "Error" : "Warning", i.key, i.row ?? "", i.label, i.message]),
    ];
    downloadCsv(`${fileName}-check.csv`, ["Type", keyLabel, source === "file" ? "Excel row(s)" : "", "Field", "Message"], rows);
  };

  return (
    <div className="ireport">
      {q.blocking?.length > 0 && (
        <div className="esum bad" role="alert">
          <div className="esum-h"><CircleAlert size={18} /><b>This file cannot be imported with the current rules</b></div>
          <ul>{q.blocking.map((b) => <li key={b}>{b}</li>)}</ul>
          <div className="small mt-2">Correct the rows listed below in Excel and check the file again{user?.is_admin ? <>, or change the rules in <Link to="/admin/data-rules">Import & data rules</Link></> : ", or ask an administrator to review the import rules"}.</div>
        </div>
      )}
      {!q.blocking?.length && clean && <div className="banner ok"><span className="row"><ShieldCheck size={16} /><span><b>No problems found.</b> No duplicates, possible duplicates, missing required values or invalid dates.</span></span></div>}
      {!q.blocking?.length && q.error_rows > 0 && q.rules?.errors === "flag" && source === "file" && <div className="banner"><span><b>{q.error_rows} row{q.error_rows > 1 ? "s have" : " has"} errors</b> — imported exactly as in the file and listed below and under Data quality, so they can be corrected at the source.</span></div>}
      {!q.blocking?.length && !clean && q.will_skip > 0 && source === "file" && <div className="banner warn"><span><b>{q.will_skip} row{q.will_skip > 1 ? "s" : ""} will be skipped</b> under the current rules ({q.duplicate_rows ? `${q.duplicate_rows} duplicate` : ""}{q.duplicate_rows && q.rules.errors === "skip" && q.error_rows ? ", " : ""}{q.rules.errors === "skip" && q.error_rows ? `${q.error_rows} with errors` : ""}). Everything else is imported.</span></div>}

      <div className="qgrid">
        {q.score != null && <div className={`qtile no-cursor ${q.score >= 95 ? "ok" : q.score >= 85 ? "" : q.score >= 70 ? "warn" : "bad"}`} title="Share of rows with no error and no duplicate (capped at 40 when a required column is missing)"><b>{q.score}<small style={{ fontSize: "var(--t-sm)" }}>/100</small></b><span>quality score · {q.grade}</span></div>}
        <div className="qtile no-cursor"><b>{(q.records ?? q.rows).toLocaleString()}</b><span>{source === "file" ? "rows checked" : "records checked"}</span></div>
        {source === "file" && <div className="qtile ok no-cursor"><b>{(q.will_import ?? 0).toLocaleString()}</b><span>rows will be imported</span></div>}
        <button type="button" className={`qtile ${q.duplicates.length ? "bad" : "ok"} ${tab === "dup" ? "on" : ""}`} onClick={() => pick("dup")}><b>{q.duplicates.length}</b><span>duplicate {keyLabel.toLowerCase()}s</span></button>
        <button type="button" className={`qtile ${q.similar.length ? "warn" : "ok"} ${tab === "sim" ? "on" : ""}`} onClick={() => pick("sim")}><b>{q.similar.length}</b><span>possible duplicates</span></button>
        <button type="button" className={`qtile ${q.error_rows ? "bad" : "ok"} ${tab === "err" ? "on" : ""}`} onClick={() => pick("err")}><b>{q.error_rows}</b><span>{source === "file" ? "rows" : "records"} with errors</span></button>
        <button type="button" className={`qtile ${q.warning_rows ? "warn" : "ok"} ${tab === "warn" ? "on" : ""}`} onClick={() => pick("warn")}><b>{q.warning_rows}</b><span>with warnings only</span></button>
      </div>
      {q.missing_columns?.length > 0 && <div className="banner bad"><span><b>Required columns missing from the file:</b> {q.missing_columns.join(", ")}.</span></div>}
      <QualityDetails q={q} />
      <div className="small muted mb-2">Rules applied · duplicates: {DUP[q.rules?.duplicates] || "—"} · rows with errors: {ERR[q.rules?.errors] || "—"} · checks on {q.rules?.checks_on ?? "—"} of {q.rules?.checks_total ?? "—"}{q.truncated ? " · showing the first 1,000 issues" : ""}</div>

      {!clean && <>
        <div className="filters" style={{ border: "1px solid var(--line)", borderRadius: "12px 12px 0 0" }}>
          <div className="seg" role="tablist">
            <button role="tab" aria-selected={tab === "dup"} className={tab === "dup" ? "on" : ""} onClick={() => pick("dup")}><Copy />Duplicates ({q.duplicates.length})</button>
            <button role="tab" aria-selected={tab === "sim"} className={tab === "sim" ? "on" : ""} onClick={() => pick("sim")}><Layers />Possible ({q.similar.length})</button>
            <button role="tab" aria-selected={tab === "err"} className={tab === "err" ? "on" : ""} onClick={() => pick("err")}><FileWarning />Errors ({errors.length})</button>
            <button role="tab" aria-selected={tab === "warn"} className={tab === "warn" ? "on" : ""} onClick={() => pick("warn")}><TriangleAlert />Warnings ({warnings.length})</button>
          </div>
          <div className="search"><Search /><input className="input" placeholder={`Search ${keyLabel.toLowerCase()}, field or message`} value={s} onChange={(e) => { setS(e.target.value); setPage(1); }} aria-label="Search the report" /></div>
          <button type="button" className="btn sm" onClick={exportCsv}><Download />Download report (CSV)</button>
        </div>
        <div className="tablewrap" style={{ maxHeight: 420, minHeight: 0, border: "1px solid var(--line)", borderTop: 0, borderRadius: "0 0 12px 12px" }}>
          {!cur.length ? <Empty title={s ? "Nothing matches your search" : tab === "dup" ? "No duplicate codes" : tab === "sim" ? "No possible duplicates" : tab === "err" ? "No errors" : "No warnings"} /> :
            <table className="dt">
              {tab === "dup" && <><thead><tr><th>{keyLabel}</th><th className="num">Times</th>{source === "file" && <th>Excel rows</th>}<th>Values that differ</th></tr></thead>
                <tbody>{view.map((d) => <tr key={d.key}><td>{code(d.key)}</td><td className="num"><Pill tone="bad">{d.count}×</Pill></td>{source === "file" && <td>{d.rows.filter(Boolean).join(", ") || "P6 sheet"}</td>}<td>{d.differs?.length ? d.differs.join(", ") : <span className="muted">identical rows</span>}</td></tr>)}</tbody></>}
              {tab === "sim" && <><thead><tr><th>{keyLabel}s</th><th>Why they look the same</th>{source === "file" && <th>Excel rows</th>}</tr></thead>
                <tbody>{view.map((d, i) => <tr key={i}><td>{d.keys.map((k) => <span key={k} style={{ marginRight: 8 }}>{code(k)}{d.existing?.includes(k) && <> <Pill>already stored</Pill></>}</span>)}</td><td>{d.reason}</td>{source === "file" && <td>{d.rows.join(", ")}</td>}</tr>)}</tbody></>}
              {(tab === "err" || tab === "warn") && <><thead><tr>{source === "file" && <th>Row</th>}<th>{keyLabel}</th><th>Field</th><th>What to fix</th></tr></thead>
                <tbody>{view.map((i, n) => <tr key={n}>{source === "file" && <td className="nowrap">{rowRef(i.row)}</td>}<td>{code(i.key)}</td><td className="nowrap">{i.label}</td><td>{tab === "err" ? <span className="t-bad">{i.message}</span> : i.message}</td></tr>)}</tbody></>}
            </table>}
        </div>
        {pages > 1 && <div className="pager"><span>{cur.length.toLocaleString()} items</span><span className="row"><button className="btn sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button><span>Page {page} of {pages}</span><button className="btn sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button></span></div>}
        <p className="small muted mt-2"><b>Duplicates</b> share the same {keyLabel.toLowerCase()}. <b>Possible duplicates</b> have different {keyLabel.toLowerCase()}s but the same content (for example the same drawing number or the same activity name and dates) — check whether one should be removed. <b>Errors</b> follow the rules for rows with errors; <b>warnings</b> never stop an import.</p>
      </>}
    </div>
  );
}
