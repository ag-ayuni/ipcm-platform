import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ClipboardCheck, Download, GitBranch, FileSpreadsheet, History as HistoryIcon, Lock, RefreshCcw, ScanSearch, Settings2, Unlock, Upload } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, download, errorText } from "../../api";
import { useAuth, useToast } from "../../auth";
import ImportReport from "../../components/ImportReport";
import { BusyPanel, Refreshing, Spinner, Card, Confirm, Empty, Field, FormSection, InfoGrid, Journey, Loading, OHead, Overlay, Pill, SchedTag } from "../../components/ui";
import { useMeta, useProject } from "../../hooks";
import { fd, fdt, fmM, mu } from "../../utils";

const KINDS = {
  "4w": ["4-week look-ahead", "Imported every week. Each week is kept as its own version; the newest week drives the 4-week pages and updates readiness.", "Activity ID", "lookahead/4w"],
  "4m": ["4-month look-ahead", "Imported every month. Each month is kept as its own version; the newest month drives the 4-month pages.", "Activity ID", "lookahead/4m"],
  ms: ["Master schedule", "Master schedule: dates, budget, activity status and Critical. The first one imported is the baseline.", "Activity ID", "schedule/activities"],
};
const MAX_MB = 20;

export default function Imports() {
  const { project, can, all } = useProject();
  const { user } = useAuth();
  const { data: meta } = useMeta();
  const [sp, setSp] = useSearchParams();
  const nav = useNavigate();
  const kind = KINDS[sp.get("kind")] ? sp.get("kind") : "4w";
  const plan = ["ms", "4w", "4m"].includes(kind);
  const view = sp.get("view") || "import";
  const [file, setFile] = useState(null);
  const [fileErr, setFileErr] = useState("");
  const [prev, setPrev] = useState(null);
  const [failed, setFailed] = useState(null);
  const [opt, setOpt] = useState({ mode: "update", check: true, period: "", baseline: false, note: "", schedule: "int", data_date: "", sheet: "" });
  const [ddErr, setDdErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [upload, setUpload] = useState(null);   // real upload %, while the file travels to the server
  const [unlock, setUnlock] = useState(false);
  const [report, setReport] = useState(null);
  const ref = useRef();
  const toast = useToast();
  const qc = useQueryClient();
  const hist = useQuery({ queryKey: ["imports", project?.id], enabled: !!project && !all, queryFn: () => api.get(`/projects/${project.id}/imports/`).then((r) => r.data) });
  const qkind = kind === "4w" || kind === "4m" ? "la" : kind;
  const quality = useQuery({ queryKey: ["quality", project?.id, qkind], enabled: !!project && view === "quality", queryFn: () => api.get(`/projects/${project.id}/quality/`, { params: { kind: qkind } }).then((r) => r.data) });
  const sendRef = useRef(null);   // re-check the file when another sheet is chosen
  useEffect(() => { if (opt.sheet && prev && opt.sheet !== prev.sheet) sendRef.current?.(true); }, [opt.sheet]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!project) return <Loading />;
  const rules = meta?.data_rules?.[qkind];
  const locked = kind === "ms" && project.import_locked && project.schedules?.[opt.schedule] !== false;
  const blocked = all || (kind === "ms" ? !(can("lock_imports") || (can("import_master") && !locked)) : !(can("import_lookahead") || can("lock_imports")));
  const reset = () => { setPrev(null); setFailed(null); setOpt((o) => ({ ...o, sheet: "" })); };
  const choose = (f) => {
    reset(); setFileErr("");
    if (!f) { setFile(null); return; }
    const ext = f.name.split(".").pop().toLowerCase();
    if (!["xlsx", "xlsm"].includes(ext)) { setFile(null); setFileErr(`“${f.name}” is not an Excel workbook. Choose an .xlsx or .xlsm file.`); if (ref.current) ref.current.value = ""; return; }
    if (f.size > MAX_MB * 1024 * 1024) { setFile(null); setFileErr(`“${f.name}” is ${(f.size / 1048576).toFixed(1)} MB — the limit is ${MAX_MB} MB. Remove unused sheets or save as .xlsx.`); if (ref.current) ref.current.value = ""; return; }
    if (f.size === 0) { setFile(null); setFileErr("That file is empty."); return; }
    setFile(f);
  };
  const needDD = kind === "4m" && !!meta?.settings?.la_4m_data_date_check;
  const needRA = (kind === "4w" || kind === "4m") && !!meta?.settings?.la_require_remarks_action_date;
  const send = async (preview) => {
    if (needDD && !opt.data_date) { setDdErr("Enter the data date of this 4-month look-ahead."); document.getElementById("ddate")?.focus(); return; }
    const body = new FormData();
    body.append("file", file); body.append("kind", kind); body.append("mode", opt.mode); body.append("preview", preview ? "1" : "0");
    if (plan) {
      const per = opt.period || prev?.period || "";
      if (per) body.append("period", kind === "4m" && per.length === 7 ? `${per}-01` : per);
      if (kind === "4m" && opt.data_date) body.append("data_date", opt.data_date);
      body.append("baseline", opt.baseline ? "1" : "0"); body.append("note", opt.note || ""); body.append("schedule", opt.schedule);
      if (opt.sheet || prev?.sheet) body.append("sheet", opt.sheet || prev.sheet);
    }
    setBusy(preview ? "check" : "import"); setFailed(null); setUpload(0);
    try {
      const r = await api.post(`/projects/${project.id}/imports/`, body, { onUploadProgress: (ev) => ev.total && setUpload(Math.round((100 * ev.loaded) / ev.total)) });
      if (preview) setPrev(r.data);
      else {
        const sk = r.data.quality?.will_skip;
        toast(plan ? `${r.data.version.label} imported — ${r.data.rows.toLocaleString()} activities${r.data.applied ? `, readiness updated on ${r.data.applied}` : ""}` : `Imported: ${r.data.added} added, ${r.data.updated} updated${sk ? `, ${sk} row(s) skipped` : ""}`, sk ? "warn" : "ok", { title: "Import complete" });
        setOpt((o) => ({ ...o, period: "", note: "", baseline: false, data_date: "" }));
        setPrev(null); setFile(null); if (ref.current) ref.current.value = "";
        qc.invalidateQueries();
      }
    } catch (e) {
      const rep = e.response?.data?.report;
      if (rep) { setFailed({ detail: e.response.data.detail, report: rep }); setPrev((p) => (p ? { ...p, quality: rep } : p)); }
      toast(errorText(e), "bad");
      if (!rep) { setPrev(null); setFileErr(`${errorText(e)} Check that you chose the right file and that it opens in Excel.`); }
    } finally { setBusy(false); setUpload(null); }
  };
  sendRef.current = send;

  const doUnlock = async () => {
    setUnlock(false);
    try { await api.post(`/projects/${project.id}/unlock/`); toast("The PCM can import the master schedule again until you lock it.", "ok", { title: "Import unlocked" }); qc.invalidateQueries({ queryKey: ["projects"] }); }
    catch (e) { toast(errorText(e), "bad"); }
  };
  const pick = (k) => { setSp({ kind: k, ...(view !== "import" ? { view } : {}) }); reset(); setFile(null); setFileErr(""); };
  const setView = (v) => setSp({ kind, ...(v !== "import" ? { view: v } : {}) });
  const q = prev?.quality;
  const blocking = q?.blocking?.length > 0;
  const open = (code) => nav(`/p/${project.code}/${KINDS[kind][3]}?q=${encodeURIComponent(String(code).split(" · ").pop())}`);

  return (
    <>
      {busy && <div className="busyoverlay"><BusyPanel
        title={busy === "check" ? `Checking “${file?.name || "the file"}”` : `Importing “${file?.name || "the file"}”`}
        upload={upload}
        steps={busy === "check"
          ? ["Uploading the file", "Finding the sheet and its columns", "Reading the rows", "Checking data quality and duplicates", "Preparing the report"]
          : ["Uploading the file", "Checking the data again", plan ? "Saving the activities and the new version" : "Saving the records", "Updating readiness, constraints and registers", "Finishing"]} /></div>}
      <div className="row spread mb-2">
        <div className="tabs m-0 grow" role="tablist">{Object.entries(KINDS).map(([k, [l]]) => <button key={k} role="tab" aria-selected={kind === k} className={kind === k ? "on" : ""} onClick={() => pick(k)}>{l}</button>)}</div>
        <div className="seg" role="tablist" aria-label="View">
          {!all && <button className={view === "import" ? "on" : ""} onClick={() => setView("import")}><Upload />Import</button>}
          <button className={view === "quality" || all ? "on" : ""} onClick={() => setView("quality")}><ScanSearch />Data quality</button>
          {!all && <button className={view === "history" ? "on" : ""} onClick={() => setView("history")}><HistoryIcon />History</button>}
        </div>
      </div>

      {(view === "quality" || all) && (
        <Card title={<><ScanSearch size={18} />Data quality — {KINDS[kind][0].toLowerCase()} {all ? "(all projects)" : `(${project.code})`}</>}
          actions={<button className="btn sm" onClick={() => quality.refetch()} disabled={quality.isFetching}>{quality.isFetching ? <Spinner size={15} /> : <RefreshCcw />}{quality.isFetching ? "Checking…" : "Check again"}</button>}>
          <p className="small muted mt-0">Runs the same checks used at import on the records already stored: duplicates, possible duplicates (same content under different codes), missing required values and inconsistent dates.</p>
          {quality.isLoading ? <Loading label="Checking the saved data…" rows={3} /> : quality.data && <Refreshing on={quality.isFetching} label="Checking again…"><ImportReport report={quality.data} source="data" keyLabel={KINDS[kind][2]} openRecord={all ? null : open} fileName={`${project.code}-${kind}-data`} /></Refreshing>}
        </Card>
      )}

      {view === "import" && !all && <>
        {kind === "ms" && (
          <Card>
            <Journey current={locked ? (can("lock_imports") ? "pd" : "lock") : "pcm"} steps={[{ key: "pcm", label: "PCM imports", sub: "once per cycle" }, { key: "lock", label: "Locked", sub: "for the PCM" }, { key: "pd", label: "PD controls", sub: "edit, re-import, unlock" }]} />
            {locked ? (
              <div className="banner"><span className="row"><Lock size={16} /><span><b>Locked</b> since {fd(project.locked_at)} by {project.locked_by} ({project.lookahead_file}). {can("lock_imports") ? "You may re-import yourself, or unlock so the PCM can import the next cycle." : can("import_master") ? "Ask the Project Director to unlock for the next cycle." : ""}</span></span>
                {can("lock_imports") && <button className="btn" onClick={() => setUnlock(true)}><Unlock />Unlock for PCM</button>}</div>
            ) : <div className="banner ok"><span className="row"><Unlock size={16} /><span>Open — the PCM or PD can import the master schedule. After import, it locks for the PCM.</span></span></div>}
          </Card>
        )}
        <FormSection icon={FileSpreadsheet} title={`Import ${KINDS[kind][0].toLowerCase()}`} desc={KINDS[kind][1]} i={0}
          aside={<button className="btn sm" onClick={() => download(`/templates/${kind}.xlsx`)}><Download />Template</button>}>
          {blocked ? <Empty title="You can’t import this file" icon={Lock}>{kind === "ms" && can("import_master") ? "The master schedule import is locked for you." : "Your project role cannot import this file."}</Empty> : <>
            <label className={`drop ${fileErr ? "bad" : ""}`} htmlFor="file">
              <FileSpreadsheet size={28} /><b>{file ? file.name : "Choose an Excel file (.xlsx)"}</b>
              <span className="small muted">{file ? `${(file.size / 1024).toFixed(0)} KB` : `Up to ${MAX_MB} MB`}</span>
              <input id="file" ref={ref} type="file" accept=".xlsx,.xlsm,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" hidden onChange={(e) => choose(e.target.files[0])} />
            </label>
            {fileErr && <div className="fmsg bad mt-2" role="alert">{fileErr}</div>}
            {plan && <div className="mt-3"><div className="label mb-2">Schedule</div>
              <div className="seg" role="radiogroup" aria-label="Schedule">
                {[["int", "Internal (Al-Ayuni)"], ["ext", "External (Client)"]].map(([k, l]) => <button key={k} type="button" role="radio" aria-checked={opt.schedule === k}
                  className={opt.schedule === k ? "on" : ""} onClick={() => { setOpt({ ...opt, schedule: k }); reset(); }}>{l}</button>)}
              </div>
              <p className="small muted mt-1">{opt.schedule === "int" ? "Al-Ayuni's own work activities." : "The client's / external work activities of the same project — kept apart from the internal ones."}</p></div>}
            <div className="form c2 mt-3">
              {<div><div className="label mb-2">{kind === "ms" ? "Version" : kind === "4w" ? "Week of this look-ahead" : "Data date and month of this look-ahead"}</div>
                {kind === "4w" && <Field label="Week starting (Saturday)" htmlFor="per" hint="Leave empty to use the Saturday on or before the file's data date (earliest start of the not-started activities).">
                  <input id="per" type="date" className="input" value={opt.period} onChange={(e) => { setOpt({ ...opt, period: e.target.value }); reset(); }} /></Field>}
                {kind === "4m" && <Field label="Data date" required={needDD} htmlFor="ddate" error={ddErr}
                  hint={needDD ? "Every constraint action date in the file (“Action date for …”) must be on or after this date. It becomes the data date of the version." : "Optional — replaces the data date read from the file (earliest start of the not-started activities)."}>
                  <input id="ddate" type="date" className="input" min="2000-01-01" max="2100-12-31" value={opt.data_date} onChange={(e) => { setOpt({ ...opt, data_date: e.target.value }); setDdErr(""); reset(); }} /></Field>}
                {kind === "4m" && <Field label="Month" htmlFor="per" hint="Leave empty to use the month of the data date.">
                  <input id="per" type="month" className="input" value={opt.period} onChange={(e) => { setOpt({ ...opt, period: e.target.value }); reset(); }} /></Field>}
                {needRA && <p className="small muted mt-0 mb-2">Required in the file: for every constraint ticked on a Controlled or Uncontrolled activity, its own <b>Remarks for …</b> and <b>Action date for …</b> — otherwise nothing is imported.</p>}
                {kind === "ms" && <label className="check mb-2"><input type="checkbox" checked={opt.baseline} onChange={(e) => { setOpt({ ...opt, baseline: e.target.checked }); reset(); }} />Set as the baseline (the first master schedule always becomes the baseline)</label>}
                <Field label="Note (optional)" htmlFor="vnote"><input id="vnote" className="input" maxLength={500} value={opt.note} onChange={(e) => setOpt({ ...opt, note: e.target.value })} placeholder={kind === "ms" ? "e.g. Revised programme after EOT 2" : "e.g. Issued at the weekly progress meeting"} /></Field>
              </div>}
              <div><div className="label mb-2">Options</div>
                <label className="check mb-2"><input type="checkbox" checked={opt.check} onChange={(e) => setOpt({ ...opt, check: e.target.checked })} />Show duplicates and data issues found in the file before importing</label>
                {plan && <p className="small muted">{kind === "ms" ? "Updates name, budget, dates, activity status and Critical for every activity. Readiness is not changed." : "Adds a new version and updates the readiness, constraints, action date and remarks of its activities."}</p>}
                {rules && <div className="small muted mt-2">Rules: duplicates {rules.duplicates === "block" ? "not allowed" : `allowed (${rules.duplicates} row kept)`} · rows with errors {rules.errors === "block" ? "stop the import" : rules.errors === "skip" ? "are skipped" : "are imported and flagged"} · {rules.required.length} required fields{user.is_admin && <> · <Link to={`/admin/data-rules?kind=${qkind}`}><Settings2 size={12} /> change</Link></>}</div>}
              </div>
            </div>
            <div className="row mt-3"><button className="btn primary" disabled={!file || busy} onClick={() => send(true)}><ClipboardCheck />{busy === "check" ? <><Spinner size={15} />Checking…</> : "Check file"}</button>
              {!file && <span className="small muted">Nothing is saved until you confirm the import.</span>}</div>
          </>}
        </FormSection>

        {prev && (
          <FormSection icon={ClipboardCheck} tone={blocking ? "bad" : q && (q.error_rows || q.duplicates.length) ? "warn" : "ok"} title={`File check — “${file?.name || "file"}”`} desc="Review what will happen before importing" i={1}>
            {plan && prev.sheets?.length > 1 && <div className="banner warn mb-3"><span><b>{prev.sheets.length} sheets in this file look like a look-ahead.</b> Choose the one with this project's activities:</span>
              <select className="select sm" style={{ width: "auto" }} aria-label="Sheet to import" value={opt.sheet || prev.sheet} disabled={!!busy}
                onChange={(e) => setOpt((o) => ({ ...o, sheet: e.target.value }))}>
                {prev.sheets.map((x) => <option key={x.sheet} value={x.sheet}>{x.sheet} — {x.rows.toLocaleString()} rows</option>)}</select></div>}
            {plan ? <InfoGrid items={[
              { label: "Version", value: `${prev.kind_label} · ${prev.period_label}${prev.revision > 1 ? ` · revision ${prev.revision}` : ""}`, hl: true },
              { label: "Sheet", value: prev.sheet },
              { label: "Schedule", value: prev.schedule === "ext" ? "External (Client)" : "Internal (Al-Ayuni)", hl: prev.schedule === "ext" },
              { label: "Data date", value: prev.data_date ? `${fd(prev.data_date)}${prev.data_date_entered ? " (entered)" : " (from the file)"}` : "—", hl: !!prev.data_date_entered },
              { label: "Activities", value: prev.rows.toLocaleString() }, { label: "Budgeted total cost", value: `${fmM(prev.budget)} ${mu()}` },
              { label: "New / already known", value: `${prev.new.toLocaleString()} / ${prev.matching.toLocaleString()}` },
              { label: "Critical (≤ limit)", value: prev.critical.toLocaleString() },
              kind === "ms" && { label: "Baseline", value: prev.baseline ? "Yes — this version becomes the baseline" : "No — the current baseline stays" },
              kind === "ms" && prev.will_be_missing > 0 && { label: "No longer in the master", value: prev.will_be_missing.toLocaleString() },
              kind !== "ms" && { label: "Readiness", value: Object.entries(prev.by_status).map(([k, v]) => `${k} ${v.count}`).join(" · ") },
              kind !== "ms" && { label: "Not in the master schedule", value: prev.not_in_master.length ? `${prev.not_in_master.length}${prev.not_in_master.length >= 50 ? "+" : ""} — added and flagged` : "0" },
            ]} />
            : <InfoGrid items={[
              { label: "Sheet", value: prev.sheet }, { label: "Rows", value: prev.rows.toLocaleString() },
              { label: "New", value: prev.new.toLocaleString(), hl: true }, { label: "Matching existing", value: prev.matching.toLocaleString() },
            ]} />}
            {plan && prev.replaces && <div className="banner warn mt-2"><span><b>{prev.period_label} was already imported.</b> This file becomes revision {prev.revision}; {prev.replaces} stays in Versions & comparison for reference.</span></div>}
            {plan && prev.data_issues > 0 && <div className="banner bad mt-2"><span><b>{prev.data_issues} data validation issue{prev.data_issues > 1 ? "s" : ""}:</b> readiness “No Issue” with constraints selected. They are imported and flagged on the look-ahead page for action.</span></div>}
            {kind !== "ms" && plan && <p className="small mt-2"><b>Constraints:</b> {Object.entries(prev.flags).map(([k, n]) => `${k} ${n}`).join(" · ")}</p>}
            {prev.unrecognised_columns?.length > 0 && <p className="small mt-2"><b>Columns not used by IPCM</b> (ignored): {prev.unrecognised_columns.map((c, i) => <span key={i}>{i ? ", " : ""}“{c.header}”{c.suggest && <b className="t-warn"> — did you mean “{c.suggest}”?</b>}</span>)}</p>}
            {(prev.ignored_sheets?.length > 0 || prev.ignored_columns?.length > 0) && <p className="small muted mt-2"><b>Ignored because hidden in the file</b> (System settings → Excel imports){prev.ignored_sheets?.length > 0 && <> · sheets: {prev.ignored_sheets.map((x) => `“${x}”`).join(", ")}</>}{prev.ignored_columns?.length > 0 && <> · columns: {prev.ignored_columns.map((x) => `“${x}”`).join(", ")}</>}</p>}
            {prev.missing.length > 0
              ? <div className="banner warn mt-2"><span><b>{prev.missing.length} column{prev.missing.length > 1 ? "s" : ""} not found in sheet “{prev.sheet}”:</b> {prev.missing.map((m) => `“${m}”`).join(", ")}. Their values will be left empty. If the column is in the file, check that its header has this name (column order, capital letters, extra spaces and line breaks do not matter).</span></div>
              : <p className="small mt-2" style={{ color: "var(--ok)" }}><b>All {prev.mapped.length} columns found</b> in sheet “{prev.sheet}” (matched by name, in any order).</p>}
            {opt.check || blocking ? <div className="mt-3"><ImportReport report={q} keyLabel={KINDS[kind][2]} fileName={file?.name?.replace(/\.\w+$/, "") || kind} /></div>
              : q && (q.duplicates.length + q.similar.length + q.issues.length) > 0 && <div className="banner warn mt-3"><span>{q.duplicates.length} duplicates, {q.similar.length} possible duplicates and {q.issues.length} data issues were found.</span><button className="btn sm" onClick={() => setOpt({ ...opt, check: true })}>Show them</button></div>}
            <div className="row end mt-3"><button className="btn ghost" onClick={reset}>Cancel</button>
              <button className="btn primary" disabled={busy || blocking} title={blocking ? "Fix the problems listed in the report first" : ""} onClick={() => send(false)}>
                {busy === "import" ? <><Spinner size={15} />Importing…</> : blocking ? "Import blocked — see the report" : `Import as ${prev.period_label}${prev.revision > 1 ? ` (revision ${prev.revision})` : ""}`}</button></div>
          </FormSection>
        )}
        {failed && !prev && <FormSection icon={ClipboardCheck} tone="bad" title="Import stopped" desc={failed.detail} i={1}><ImportReport report={failed.report} keyLabel={KINDS[kind][2]} /></FormSection>}
      </>}

      {view === "history" && !all && (
        <Card title="Import history" flush>
          {!hist.data ? <Loading /> : hist.data.length ? <div className="tablewrap"><table className="dt"><thead><tr><th>When</th><th>Type</th><th>Schedule</th><th>File</th><th>Version / mode</th><th className="num">Rows</th><th className="num">Added</th><th className="num">Updated</th><th className="num">Skipped</th><th className="num">Issues</th><th>By</th><th /></tr></thead>
            <tbody>{hist.data.map((b) => { const qq = b.details?.quality; return (
              <tr key={b.id}><td className="nowrap">{fdt(b.at)}</td><td><Pill tone={["ms", "4w", "4m"].includes(b.kind) ? "brand" : ""}>{KINDS[b.kind]?.[0] || (b.kind === "la" ? "Look-ahead (before 4.0)" : b.kind)}</Pill></td><td>{b.schedule ? <SchedTag s={b.schedule} /> : <span className="muted small">—</span>}</td><td>{b.file}</td><td>{b.details?.period_label ? `${b.details.period_label}${b.details.revision > 1 ? ` · rev ${b.details.revision}` : ""}` : b.mode}</td><td className="num">{b.rows}</td><td className="num">{b.added}</td><td className="num">{b.updated}</td>
                <td className="num">{qq?.will_skip || ""}</td>
                <td className="num">{qq ? <>{qq.duplicates.length + qq.similar.length > 0 && <Pill tone="warn">{qq.duplicates.length + qq.similar.length} dup.</Pill>} {qq.error_rows + qq.warning_rows > 0 && <Pill tone={qq.error_rows ? "bad" : "warn"}>{qq.error_rows + qq.warning_rows} rows</Pill>}{!qq.issues.length && !qq.duplicates.length && !qq.similar.length && <Pill tone="ok">clean</Pill>}{qq.score != null && <> <Pill tone={qq.score >= 95 ? "ok" : qq.score >= 85 ? "" : qq.score >= 70 ? "warn" : "bad"}>score {qq.score}</Pill></>}</> : <span className="muted">—</span>}</td>
                <td>{b.by}</td><td>{qq && <button className="btn sm" onClick={() => setReport(b)}>Report</button>}</td></tr>); })}</tbody></table></div>
            : <Empty title="No imports yet" />}
        </Card>
      )}

      {report && <Overlay onClose={() => setReport(null)} label="Import report">
        <OHead onClose={() => setReport(null)} icon={ClipboardCheck} eyebrow={`${project.code} · ${KINDS[report.kind]?.[0]} · ${fdt(report.at)} · ${report.by}`} title={report.file}
          meta={<><Pill>{report.mode}</Pill><span className="small muted">{report.added} added · {report.updated} updated</span></>} />
        <div className="ov-body"><ImportReport report={report.details.quality} keyLabel={KINDS[report.kind]?.[2]} fileName={report.file.replace(/\.\w+$/, "")} /></div>
      </Overlay>}
      {unlock && <Confirm title="Unlock the master schedule import?" tone="primary" confirmLabel="Unlock" text="The PCM will be able to import a new master schedule. It locks again automatically after their import." onClose={() => setUnlock(false)} onConfirm={doUnlock} />}
    </>
  );
}
