import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDown, ArrowDownAZ, ArrowUp, Boxes, Building2, CheckCircle2, CircleSlash, Copy, Database, FileText, Layers, ListTree, Lock, Pencil, Plus, Search, Table2, Trash2, X,
} from "lucide-react";
import { useMemo, useState } from "react";
import { api, errorText } from "../../api";
import { useToast } from "../../auth";
import { Card, Confirm, Empty, Field, FormSection, Loading, OHead, Overlay, Pill, Stat } from "../../components/ui";
import { useDebounce, useUrlFilters } from "../../hooks";

const CLASSES = [["", "—"], ["ok", "Approved"], ["resub", "Resubmission required"], ["ur", "Under review"], ["cancel", "Cancelled — excluded"]];
const GROUP_ICON = { la: Table2, eng: FileText, proc: Boxes, gen: Building2 };
const GROUP_DESC = { la: "Readiness fields of the activity register", eng: "Drawing & document register fields", proc: "Material & purchasing fields", gen: "Shared organisation values" };

function Hit({ text, q }) {
  if (!q) return <>{text}</>;
  const i = text.toLowerCase().indexOf(q.toLowerCase());
  if (i < 0) return <>{text}</>;
  return <>{text.slice(0, i)}<mark className="hit">{text.slice(i, i + q.length)}</mark>{text.slice(i + q.length)}</>;
}

export default function Lookups({ onDepartments }) {
  const f = useUrlFilters(["group", "list", "q", "show", "find"]);
  const { data, refetch } = useQuery({ queryKey: ["lookups"], queryFn: () => api.get("/lookups/").then((r) => r.data) });
  const qc = useQueryClient();
  const toast = useToast();
  const [adding, setAdding] = useState(false);
  const [rename, setRename] = useState(null);
  const [del, setDel] = useState(null);
  const [find, setFind] = useState(f.values.find);
  const dfind = useDebounce(find, 200).trim();
  const lists = data?.lists || [];
  const group = f.values.group || (lists.find((l) => l.key === f.values.list)?.group) || "la";
  const inGroup = lists.filter((l) => l.group === group);
  const cur = lists.find((l) => l.key === f.values.list && l.group === group) || inGroup[0];
  const q = (f.values.q || "").toLowerCase();
  const vals = useMemo(() => (cur?.values || []).filter((v) => (!q || `${v.value} ${v.description}`.toLowerCase().includes(q))
    && (f.values.show === "inactive" ? !v.is_active : f.values.show === "unused" ? !v.usage : f.values.show === "active" ? v.is_active : true)), [cur, q, f.values.show]);
  const found = useMemo(() => !dfind ? [] : lists.flatMap((l) => l.values.filter((v) => `${v.value} ${v.description}`.toLowerCase().includes(dfind.toLowerCase())).map((v) => ({ ...v, list: l }))).slice(0, 60), [lists, dfind]);
  if (!data) return <Loading />;

  const totals = lists.reduce((a, l) => ({ values: a.values + l.values.length, active: a.active + l.values.filter((v) => v.is_active).length,
    used: a.used + l.values.filter((v) => v.usage).length, dup: a.dup + l.duplicates.length }), { values: 0, active: 0, used: 0, dup: 0 });
  const done = async (p, msg, title) => { try { const r = await p; toast(typeof msg === "function" ? msg(r.data) : msg, "ok", { title: typeof title === "function" ? title(r.data) : title }); await refetch(); qc.invalidateQueries({ queryKey: ["meta"] }); } catch (e) { toast(errorText(e), "bad"); } };
  const patch = (v, body) => done(api.patch(`/lookup-values/${v.id}/`, body), "is_active" in body ? `“${v.value}” is now ${body.is_active ? "active and offered in forms" : "inactive — kept on existing records but no longer offered"}.` : `“${v.value}” is updated.`, "Value saved");
  const move = (i, d) => { const ids = cur.values.map((v) => v.id); [ids[i], ids[i + d]] = [ids[i + d], ids[i]]; done(api.post(`/lookups/${cur.key}/reorder/`, { ids }), `The new order of ${cur.label || "the list"} is saved and used in every form.`, "Order saved"); };
  const filtered = f.values.q || f.values.show;
  const maxUse = Math.max(1, ...(cur?.values || []).map((v) => v.usage || 0));
  const pick = (g, l, q = "") => f.setMany({ group: g, list: l || "", q, show: "" });
  const curStats = cur && { n: cur.values.length, active: cur.values.filter((v) => v.is_active).length, used: cur.values.filter((v) => v.usage).length };

  return (
    <>
      <p className="muted small mt-0">One governed catalogue of dropdown values for <b>every project</b>. Values added here appear in all forms; renaming a value updates every record that uses it, and renaming onto an existing value merges the two.</p>
      <div className="stats">
        <Stat value={lists.length} label="lookup lists" icon={ListTree} />
        <Stat value={totals.values} label="values in total" tone="brand" icon={Database} />
        <Stat value={totals.active} label="active — offered in forms" tone="ok" icon={CheckCircle2} meter={totals.values ? totals.active / totals.values : 0} />
        <Stat value={totals.used} label="in use by records" tone="brand" icon={Layers} meter={totals.values ? totals.used / totals.values : 0} />
        <Stat value={totals.values - totals.used} label="unused values" icon={CircleSlash} />
        <Stat value={totals.dup} label="possible duplicate groups" tone={totals.dup ? "warn" : "ok"} icon={Copy} />
      </div>

      <Card flush>
        <div className="filters">
          <div className="search"><Search /><input className="input" placeholder="Find a value in any list…" value={find} onChange={(e) => { setFind(e.target.value); }} aria-label="Find a value in any list" /></div>
          {find && <button className="btn ghost" onClick={() => setFind("")}><X />Clear search</button>}
        </div>
        {dfind && <div className="tablewrap" style={{ maxHeight: 320, minHeight: 0 }}>
          {found.length ? <table className="dt"><thead><tr><th>Value</th><th>List</th><th>Area</th><th className="num">In use</th><th>State</th></tr></thead>
            <tbody>{found.map((v) => <tr key={v.id} className="click" onClick={() => { pick(v.list.group, v.list.key, v.value); setFind(""); }}>
              <td><b><Hit text={v.value} q={dfind} /></b>{v.description && <div className="small muted"><Hit text={v.description} q={dfind} /></div>}</td><td>{v.list.label}</td><td>{data.groups[v.list.group]}</td>
              <td className="num">{(v.usage || 0).toLocaleString()}</td><td>{v.is_active ? <Pill tone="ok">Active</Pill> : <Pill>Inactive</Pill>}</td></tr>)}</tbody></table>
            : <Empty title={`No value matches “${dfind}”`} />}
        </div>}
      </Card>

      <div className="lk-groups" role="tablist" aria-label="Areas">
        {Object.entries(data.groups).map(([g, label], i) => {
          const GI = GROUP_ICON[g] || Database; const ls = lists.filter((l) => l.group === g);
          return <button key={g} role="tab" aria-selected={group === g} className={`lk-group ${group === g ? "on" : ""}`} style={{ "--i": i }} onClick={() => pick(g)}>
            <span className="gi"><GI size={20} /></span><span><b>{label}</b><small>{ls.length} lists · {ls.reduce((a, l) => a + l.values.length, 0)} values</small><br /><small>{GROUP_DESC[g]}</small></span></button>;
        })}
      </div>

      <div className="cfg">
        <nav className="card flush lk-nav" aria-label="Lookup lists">
          <div className="lk-list">
            {inGroup.map((l) => {
              const used = l.values.filter((v) => v.usage).length;
              return <button key={l.key} className={`lk-item ${cur?.key === l.key ? "on" : ""}`} onClick={() => f.set("list", l.key)} aria-current={cur?.key === l.key}>
                <b>{l.label} {l.locked && <Lock size={12} />}</b><span className="cnt">{l.values.length}</span>
                <small>{l.used_in || "—"}</small>
                <div className="bar" title={`${used} of ${l.values.length} values in use`}><i className="s-c1" style={{ width: `${l.values.length ? (used / l.values.length) * 100 : 0}%` }} /></div>
                {l.duplicates.length > 0 && <small><Pill tone="warn">{l.duplicates.length} possible duplicate{l.duplicates.length > 1 ? "s" : ""}</Pill></small>}
              </button>;
            })}
          </div>
        </nav>

        {cur && <section className="card flush" key={cur.key}>
          <div className="lk-head">
            <div className="min-w-0">
              <h3>{cur.label} {cur.locked && <Pill tone="warn"><Lock size={12} /> fixed list</Pill>}{cur.classified && <Pill tone="brand">classified</Pill>}</h3>
              <div className="small muted">Used in: {cur.used_in || "—"}</div>
              {cur.locked && <div className="small muted">These values drive calculations, so they cannot be added, renamed or removed — descriptions can still be edited.</div>}
              {cur.key === "action_by" && onDepartments && <div className="small mt-2">These are the <b>departments</b> — manage their other names, people and constraint columns in the <button className="btn sm" onClick={onDepartments}>Departments</button> tab.</div>}
            </div>
            <div className="lk-kpis">
              <div><b>{curStats.n}</b><span>values</span></div><div><b>{curStats.active}</b><span>active</span></div>
              <div><b>{curStats.used}</b><span>in use</span></div><div><b>{curStats.n - curStats.used}</b><span>unused</span></div>
            </div>
          </div>
          {cur.duplicates.length > 0 && <div className="banner warn" style={{ margin: "12px 16px 0" }}><span><b>Possible duplicates:</b> {cur.duplicates.map((g) => g.join(" / ")).join("; ")}. Rename one onto the other to merge them.</span></div>}
          <div className="filters">
            <div className="search"><Search /><input className="input" placeholder={`Search ${cur.label.toLowerCase()}`} value={f.values.q} onChange={(e) => f.set("q", e.target.value)} aria-label="Search values" /></div>
            <div className="seg" role="group" aria-label="Show">
              {[["", "All"], ["active", "Active"], ["inactive", "Inactive"], ["unused", "Unused"]].map(([k, l]) => <button key={k} className={(f.values.show || "") === k ? "on" : ""} onClick={() => f.set("show", k)}>{l}</button>)}
            </div>
            {filtered && <button className="btn ghost" onClick={() => f.setMany({ q: "", show: "" })}><X />Clear filters</button>}
            {data.can_edit && !cur.locked && <span className="row" style={{ marginLeft: "auto" }}>
              <button className="btn sm" onClick={() => done(api.post(`/lookups/${cur.key}/reorder/`, { alphabetical: true }), `${cur.label || "The list"} is now sorted A–Z.`, "List sorted")}><ArrowDownAZ />Sort A–Z</button>
              <button className="btn sm primary" onClick={() => setAdding(true)}><Plus />Add values</button></span>}
          </div>
          {vals.length ? <div className="tablewrap"><table className="dt"><thead><tr>{data.can_edit && !filtered && <th style={{ width: 76 }}>Order</th>}<th>Value</th><th>Description</th>{cur.classified && <th>Means</th>}<th className="num">In use</th><th>Added</th><th className="num">Active</th><th /></tr></thead>
            <tbody>{vals.map((v, ri) => { const i = cur.values.indexOf(v); return (
              <tr key={v.id} className={v.is_active ? "" : "muted"} style={{ "--r": Math.min(ri, 30) }}>
                {data.can_edit && !filtered && <td className="nowrap"><button className="iconbtn sm" aria-label={`Move ${v.value} up`} disabled={i === 0} onClick={() => move(i, -1)}><ArrowUp /></button> <button className="iconbtn sm" aria-label={`Move ${v.value} down`} disabled={i === cur.values.length - 1} onClick={() => move(i, 1)}><ArrowDown /></button></td>}
                <td><b><Hit text={v.value} q={f.values.q} /></b></td>
                <td style={{ minWidth: 200 }}>{data.can_edit ? <input className="input" defaultValue={v.description} maxLength={300} placeholder="Add a description" onBlur={(e) => e.target.value !== v.description && patch(v, { description: e.target.value })} aria-label={`Description of ${v.value}`} /> : v.description || <span className="muted">—</span>}</td>
                {cur.classified && <td><select className="select" value={v.classification} disabled={!data.can_edit} onChange={(e) => patch(v, { classification: e.target.value })} aria-label={`Meaning of ${v.value}`}>{CLASSES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></td>}
                <td className="num"><span className="usage"><span className="u" aria-hidden="true"><i style={{ width: `${((v.usage || 0) / maxUse) * 100}%` }} /></span><b>{(v.usage || 0).toLocaleString()}</b></span></td>
                <td className="small muted">{v.added_by ? `${v.added_by}${v.added_on ? ` · ${v.added_on}` : ""}` : "standard"}</td>
                <td className="num"><label className="switch"><input type="checkbox" checked={v.is_active} disabled={!data.can_edit || cur.locked} onChange={(e) => patch(v, { is_active: e.target.checked })} aria-label={`${v.value} active`} /><span /></label></td>
                <td className="nowrap">{data.can_edit && !cur.locked && <><button className="iconbtn sm" aria-label={`Rename ${v.value}`} title="Rename or merge" onClick={() => setRename(v)}><Pencil /></button> <button className="iconbtn sm" aria-label={`Delete ${v.value}`} disabled={v.usage > 0} title={v.usage ? "In use — deactivate instead" : "Delete"} onClick={() => setDel(v)}><Trash2 /></button></>}</td>
              </tr>); })}</tbody></table></div>
            : <Empty title="No values match">{filtered && <button className="btn" onClick={() => f.setMany({ q: "", show: "" })}>Clear filters</button>}</Empty>}
          <p className="small muted m-0" style={{ padding: "8px 16px 14px" }}>Inactive values stay on existing records but are no longer offered in forms. Values in use cannot be deleted — deactivate or merge them instead.</p>
        </section>}
      </div>
      {adding && <AddValues list={cur} onClose={() => setAdding(false)} onAdd={(values) => { setAdding(false); done(api.post(`/lookups/${cur.key}/values/`, { values }), (d) => `${d.added} value${d.added === 1 ? "" : "s"} added to ${cur.label || "the list"} — available in forms now.`, "Values added"); }} />}
      {rename && <RenameModal v={rename} list={cur} onClose={() => setRename(null)} onSave={(value) => { const v = rename; setRename(null); done(api.post(`/lookup-values/${v.id}/rename/`, { value }), (d) => `${d.merged ? `“${v.value}” was merged into “${value}”` : `“${v.value}” is now “${value}”`} — ${d.updated} record${d.updated === 1 ? "" : "s"} updated.`, (d) => (d.merged ? "Values merged" : "Value renamed")); }} />}
      {del && <Confirm icon={Trash2} title={`Delete “${del.value}”?`} confirmLabel="Delete" text="It is not used by any record." onClose={() => setDel(null)} onConfirm={() => { const v = del; setDel(null); done(api.delete(`/lookup-values/${v.id}/`), `“${v.value}” was removed from ${cur.label || "the list"}.`, "Value deleted"); }} />}
    </>
  );
}

function AddValues({ list, onClose, onAdd }) {
  const [text, setText] = useState("");
  const vals = [...new Set(text.split(/\n/).map((s) => s.trim().slice(0, 200)).filter(Boolean))];
  const exists = vals.filter((v) => list.values.some((x) => x.value.toLowerCase() === v.toLowerCase()));
  const fresh = vals.filter((v) => !exists.includes(v));
  return (
    <Overlay kind="modal" onClose={onClose} label="Add values">
      <OHead onClose={onClose} icon={Plus} eyebrow="Reference data" title={`Add values to ${list.label}`} />
      <div className="ov-body">
        <FormSection icon={ListTree} title="New values" desc="One value per line — you can paste a column straight from Excel" i={0}>
          <Field label="Values" htmlFor="addv" full required><textarea id="addv" className="input" rows={8} value={text} onChange={(e) => setText(e.target.value)} /></Field>
        </FormSection>
        {vals.length > 0 && <FormSection icon={CheckCircle2} tone={exists.length ? "warn" : "ok"} title="Preview" desc={`${fresh.length} new · ${exists.length} already in the list (skipped)`} i={1}>
          <div className="row">{fresh.map((v) => <Pill key={v} tone="ok">{v}</Pill>)}{exists.map((v) => <Pill key={v}><s>{v}</s></Pill>)}</div>
        </FormSection>}
      </div>
      <div className="ov-foot"><span className="small muted">Added values are shared with all projects.</span><span className="row"><button className="btn ghost" onClick={onClose}>Cancel</button><button className="btn primary" disabled={!fresh.length} onClick={() => onAdd(fresh)}>Add {fresh.length}</button></span></div>
    </Overlay>
  );
}

function RenameModal({ v, list, onClose, onSave }) {
  const [value, setValue] = useState(v.value);
  const target = list.values.find((x) => x.id !== v.id && x.value === value.trim());
  return (
    <Overlay kind="modal" onClose={onClose} label="Rename value">
      <OHead onClose={onClose} icon={Pencil} eyebrow={list.label} title={`Rename “${v.value}”`} />
      <div className="ov-body">
        <FormSection icon={Pencil} title="New name" desc={`${v.usage || 0} record(s) across all projects use this value`} i={0}>
          <Field label="New value" htmlFor="rnv" full required><input id="rnv" className="input" maxLength={200} value={value} onChange={(e) => setValue(e.target.value)} /></Field>
        </FormSection>
        {target ? <div className="banner warn"><span>“{target.value}” already exists — the two values will be <b>merged</b> and {v.usage} record(s) moved to it.</span></div>
          : <p className="small muted">Every record using “{v.value}” is updated to the new name.</p>}
      </div>
      <div className="ov-foot"><span /><span className="row"><button className="btn ghost" onClick={onClose}>Cancel</button><button className="btn primary" disabled={!value.trim() || value.trim() === v.value} onClick={() => onSave(value.trim())}>{target ? "Merge values" : "Rename"}</button></span></div>
    </Overlay>
  );
}
