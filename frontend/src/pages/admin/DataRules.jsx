import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Asterisk, CalendarCheck, Copy, FileCheck2, FileWarning, ListChecks, Lock, OctagonX, RotateCcw, Search, TriangleAlert } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, errorText } from "../../api";
import { useToast } from "../../auth";
import { FormSection, Loading, Pill, Stat } from "../../components/ui";

const DUP_TITLE = { block: "Not allowed", first: "Allowed — keep the first", last: "Allowed — keep the last", sum: "Allowed — merge into one" };
const TYPE = { text: "Text", list: "Dropdown", date: "Date", money: "Amount", num: "Number" };

export default function DataRules() {
  const { data, refetch } = useQuery({ queryKey: ["data-rules"], queryFn: () => api.get("/data-rules/").then((r) => r.data) });
  const [sp, setSp] = useSearchParams();
  const kind = sp.get("kind") || "la";
  const [draft, setDraft] = useState(null);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const qc = useQueryClient();
  useEffect(() => { if (data) setDraft(Object.fromEntries(Object.entries(data).map(([k, v]) => [k, { ...v.rules, required: [...v.rules.required], checks: { ...v.rules.checks } }]))); }, [data]);
  const cat = data?.[kind];
  const r = draft?.[kind];
  const dirtyKinds = useMemo(() => !data || !draft ? [] : Object.keys(data).filter((k) => JSON.stringify({ ...data[k].rules, required: [...data[k].rules.required].sort() }) !== JSON.stringify({ ...draft[k], required: [...draft[k].required].sort() })), [data, draft]);
  if (!cat || !r) return <Loading />;
  const set = (patch) => setDraft({ ...draft, [kind]: { ...r, ...patch } });
  const toggleReq = (k, on) => set({ required: on ? [...new Set([...r.required, k])] : r.required.filter((x) => x !== k) });
  const fields = cat.fields.filter((f) => !q || f.label.toLowerCase().includes(q.toLowerCase()));
  const save = async () => {
    setBusy(true);
    try { await api.put("/data-rules/", Object.fromEntries(dirtyKinds.map((k) => [k, draft[k]]))); toast("Import & data rules saved — they apply to the next import and to every form", "ok", { title: "Rules saved" }); await refetch(); qc.invalidateQueries({ queryKey: ["meta"] }); }
    catch (e) { toast(errorText(e), "bad"); } finally { setBusy(false); }
  };
  const setCheck = (id, on) => set({ checks: { ...r.checks, [id]: on } });
  const nOn = Object.values(r.checks).filter(Boolean).length, nAll = Object.keys(r.checks).length;
  const setAll = (on) => set({ required: on ? cat.fields.map((f) => f.key) : cat.fields.filter((f) => f.locked).map((f) => f.key) });

  return (
    <>
      <p className="lead">Decide how each Excel import treats duplicates and rows with errors, which fields are mandatory, and switch each check on or off — at import and in the activity forms. Rules are shared by all projects.</p>
      <div className="tabs" role="tablist">{Object.entries(data).map(([k, v]) => <button key={k} role="tab" aria-selected={kind === k} className={kind === k ? "on" : ""} onClick={() => setSp({ kind: k })}>{v.label}{dirtyKinds.includes(k) && <span className="pill warn" style={{ marginLeft: 6 }}>unsaved</span>}</button>)}</div>
      <div className="stats">
        <Stat value={r.required.length} label={`required of ${cat.fields.length} fields`} tone="brand" icon={Asterisk} meter={r.required.length / cat.fields.length} />
        <Stat value={r.duplicates === "block" ? "Blocked" : "Allowed"} label={`duplicate ${cat.fields.find((f) => f.key === cat.key)?.label.toLowerCase()}s`} tone={r.duplicates === "block" ? "ok" : "warn"} icon={Copy} />
        <Stat value={r.errors === "block" ? "Stop" : r.errors === "skip" ? "Skip rows" : "Import & flag"} label="when rows have errors" tone={r.errors === "skip" ? "warn" : "ok"} icon={FileWarning} />
        <Stat value={`${nOn} / ${nAll}`} label="checks switched on" tone={nOn === nAll ? "ok" : "warn"} icon={CalendarCheck} meter={nAll ? nOn / nAll : 0} />
      </div>

      <div className="grid2">
        <FormSection icon={Copy} title="Duplicates" desc={`When the same ${cat.fields.find((f) => f.key === cat.key)?.label} appears more than once in a file`} i={0}>
          <div className="rcard" style={{ gridTemplateColumns: "1fr" }}>
            {Object.entries(cat.duplicate_options).map(([k, l]) => (
              <label key={k} className={`ropt ${r.duplicates === k ? "on" : ""}`}><input type="radio" name="dup" checked={r.duplicates === k} onChange={() => set({ duplicates: k })} />
                <span><b>{DUP_TITLE[k]}</b><small>{l.split(" — ")[1]}</small></span></label>))}
          </div>
          <p className="small muted mt-3 mb-0">Possible duplicates under another code are a check of their own — see <b>Checks</b> below.</p>
        </FormSection>
        <FormSection icon={FileWarning} title="Rows with errors" desc="Missing required values, invalid dates or numbers, or inconsistent dates" i={1}>
          <div className="rcard" style={{ gridTemplateColumns: "1fr" }}>
            {Object.entries(cat.error_options).map(([k, l]) => (
              <label key={k} className={`ropt ${r.errors === k ? "on" : ""}`}><input type="radio" name="err" checked={r.errors === k} onChange={() => set({ errors: k })} />
                <span><b>{{ block: "Stop the import", flag: "Import & flag", skip: "Skip those rows" }[k] || k}</b><small>{l}</small></span></label>))}
          </div>
          <label className="check mt-3"><input type="checkbox" checked={r.enforce_in_forms} onChange={(e) => set({ enforce_in_forms: e.target.checked })} />
            <span>Enforce the required fields in the add / edit forms too{kind === "la" ? " (readiness fields are checked when the PCM submits to the PD)" : ""}.</span></label>
        </FormSection>
      </div>

      <FormSection icon={ListChecks} title="Required and optional fields" desc="Required fields must be present as a column in the file and filled on every row" i={2}
        aside={<span className="row"><button className="btn sm" onClick={() => setAll(true)}>All required</button><button className="btn sm" onClick={() => setAll(false)}>Only key fields</button></span>}>
        <div className="filters" style={{ padding: "0 0 10px", border: 0 }}><div className="search"><Search /><input className="input" placeholder="Find a field" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Find a field" /></div></div>
        <div className="tablewrap" style={{ maxHeight: 520, minHeight: 0 }}>
          <table className="dt"><thead><tr><th>Field</th><th>Type</th><th className="num">Required</th><th>Meaning</th></tr></thead>
            <tbody>{fields.map((f) => { const on = r.required.includes(f.key); return (
              <tr key={f.key}><td><b>{f.label}</b>{f.locked && <> <Pill><Lock size={11} /> key</Pill></>}</td><td className="small muted">{TYPE[f.type] || f.type}</td>
                <td className="num"><label className="switch"><input type="checkbox" checked={on} disabled={f.locked} onChange={(e) => toggleReq(f.key, e.target.checked)} aria-label={`${f.label} required`} /><span /></label></td>
                <td className="small">{f.locked ? "Always required — identifies the record" : on ? <span className="t-bad">Required — an empty value is an error</span> : <span className="muted">Optional</span>}</td></tr>); })}</tbody></table>
        </div>
      </FormSection>

      <FormSection icon={CalendarCheck} title="Checks" desc="Switch each check on or off. Errors follow the “rows with errors” rule at import and refuse a save in forms; warnings are shown but never stop anything." i={3}
        aside={<span className="row"><button className="btn sm" onClick={() => set({ checks: Object.fromEntries(cat.check_rules.map((x) => [x.id, true])) })}>All on</button>
          <button className="btn sm" title="Back to the recommended settings" onClick={() => set({ checks: Object.fromEntries(cat.check_rules.map((x) => [x.id, x.default])) })}><RotateCcw size={14} />Recommended</button></span>}>
        {[["stop", OctagonX, "bad"], ["error", FileWarning, "bad"], ["warning", TriangleAlert, "warn"]].map(([lvl, Icon, tone]) => {
          const xs = cat.check_rules.filter((x) => x.level === lvl);
          if (!xs.length) return null;
          return (
            <div key={lvl} className="rules-group">
              <div className="rules-head"><Icon size={16} className={`t-${tone}`} /> <b>{cat.levels[lvl]}</b>
                <span className="small muted">{lvl === "stop" ? "nothing is imported until the file is corrected" : lvl === "error" ? "per the “rows with errors” rule; refuses the save in forms" : "listed in the file report and Data quality"}</span></div>
              {xs.map((x) => { const on = !!r.checks[x.id]; return (
                <label key={x.id} className={`rule-row ${on ? "on" : ""}`}>
                  <span className="switch"><input type="checkbox" checked={on} onChange={(e) => setCheck(x.id, e.target.checked)} aria-label={x.label} /><span /></span>
                  <span className="rule-text"><b>{x.label}</b><small>{x.help}</small></span>
                  <span className="rule-tags"><Pill>{x.where === "both" ? "Import & forms" : x.where === "form" ? "Forms" : "Import"}</Pill>
                    {on !== x.default && <Pill tone="warn">{x.default ? "off — recommended on" : "on — optional"}</Pill>}</span>
                </label>); })}
            </div>);
        })}
      </FormSection>

      <div className="row end" style={{ position: "sticky", bottom: 0, background: "var(--bg)", padding: "10px 0" }}>
        <span className="small muted" style={{ marginRight: "auto" }}>{dirtyKinds.length ? `Unsaved changes: ${dirtyKinds.map((k) => data[k].label).join(", ")}` : "All rules saved"}</span>
        <button className="btn ghost" disabled={!dirtyKinds.length} onClick={() => setDraft(Object.fromEntries(Object.entries(data).map(([k, v]) => [k, { ...v.rules, required: [...v.rules.required], checks: { ...v.rules.checks } }])))}>Discard changes</button>
        <button className="btn primary" disabled={busy || !dirtyKinds.length} onClick={save}><FileCheck2 />Save rules</button>
      </div>
    </>
  );
}
