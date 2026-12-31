import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, Building, Pencil, Plus, Trash2, UserMinus, UserPlus, Users } from "lucide-react";
import { useState } from "react";
import { api, errorText } from "../../api";
import { useToast } from "../../auth";
import { Card, Confirm, Field, FormSection, Loading, OHead, Overlay, Pill } from "../../components/ui";
import { serverFieldErrors } from "../../validation";

const REFRESH = ["departments", "department", "department-map", "meta", "users", "team", "cmgmt", "inbox", "roles"];

/** Reference data → Departments: add, rename (everywhere), other names, switch off, order, people and constraint columns. */
export default function Departments({ onMapping }) {
  const qc = useQueryClient();
  const toast = useToast();
  const { data, refetch } = useQuery({ queryKey: ["departments"], queryFn: () => api.get("/departments/").then((r) => r.data) });
  const [open, setOpen] = useState(null);
  if (!data) return <Loading />;
  const refresh = () => { REFRESH.forEach((k) => qc.invalidateQueries({ queryKey: [k] })); refetch(); };
  const move = async (i, d) => {
    const ids = data.departments.map((x) => x.id);
    [ids[i], ids[i + d]] = [ids[i + d], ids[i]];
    try { await api.post("/departments/reorder/", { ids }); refresh(); } catch (e) { toast(errorText(e), "bad"); }
  };
  return (
    <>
      <div className="row" style={{ justifyContent: "space-between", alignItems: "flex-start", gap: 16, marginBottom: 12 }}>
        <div>
          <p className="muted small m-0">The departments that receive constraints: each look-ahead constraint column goes to one of them, Site Department members work for one on each project, and Head Office Focal Points and Heads of Department follow one across projects. Renaming a department changes it everywhere; its former name keeps working in files and forms.</p></div>
        {data.can_edit && <button className="btn primary" onClick={() => setOpen("new")}><Plus size={16} />Add department</button>}
      </div>
      {data.unknown_open?.length > 0 && <div className="banner warn"><span>Open constraints whose responsible party is not a department: {data.unknown_open.map((x) => `${x.name} (${x.open})`).join(" · ")} — assign a department on Constraints Management.</span></div>}
      <Card title={`${data.departments.length} departments`} flush>
        <div className="tablewrap mh-none"><table className="dt">
          <thead><tr><th>Department</th><th>Constraint columns</th><th className="num">Open constraints</th><th>People</th><th>Status</th>{data.can_edit && <th>Order</th>}</tr></thead>
          <tbody>{data.departments.map((d, i) => <tr key={d.id} className="click" tabIndex={0} onClick={() => setOpen(d)} onKeyDown={(e) => e.key === "Enter" && setOpen(d)}>
            <td><b>{d.name}</b>{d.aliases.length > 0 && <><br /><span className="small muted">Also: {d.aliases.join(", ")}</span></>}{d.description && <><br /><span className="small muted">{d.description}</span></>}</td>
            <td className="small">{d.columns.length ? d.columns.map((c) => c.label).join(" · ") : <span className="muted">—</span>}</td>
            <td className="num">{d.open_constraints}</td>
            <td className="small">{d.site_people} on site{d.head_office.map((h) => ` · ${h.people} ${h.role_label}`).join("")}
              {d.no_people_on?.length > 0 && <><br /><span className="t-bad">Nobody on {d.no_people_on.join(", ")} — its constraints there can’t get tasks. Add a Site Department member of {d.name} in Users.</span></>}</td>
            <td>{d.is_active ? <Pill tone="ok">Active</Pill> : <Pill>Switched off</Pill>}</td>
            {data.can_edit && <td className="nowrap" onClick={(e) => e.stopPropagation()}>
              <button className="btn ghost sm" aria-label={`Move ${d.name} up`} disabled={i === 0} onClick={() => move(i, -1)}><ArrowUp size={14} /></button>
              <button className="btn ghost sm" aria-label={`Move ${d.name} down`} disabled={i === data.departments.length - 1} onClick={() => move(i, 1)}><ArrowDown size={14} /></button></td>}
          </tr>)}</tbody></table></div>
      </Card>
      {onMapping && <p className="small muted">Which department each look-ahead constraint column goes to: <button className="btn sm" onClick={onMapping}>Constraint departments</button></p>}
      {open && <DepartmentEditor dep={open === "new" ? null : open} roles={data} canEdit={data.can_edit} onClose={() => setOpen(null)} onSaved={refresh} />}
    </>
  );
}

function DepartmentEditor({ dep, roles, canEdit, onClose, onSaved }) {
  const isNew = !dep;
  const toast = useToast();
  const [v, setV] = useState(dep ? { name: dep.name, description: dep.description, aliases: dep.aliases.join(", "), is_active: dep.is_active } : { name: "", description: "", aliases: "", is_active: true });
  const [errs, setErrs] = useState({});
  const [busy, setBusy] = useState(false);
  const [ask, setAsk] = useState(null);
  const detail = useQuery({ queryKey: ["department", dep?.id], enabled: !!dep, queryFn: () => api.get(`/departments/${dep.id}/`).then((r) => r.data) });
  const set = (k, x) => { setV({ ...v, [k]: x }); if (errs[k]) setErrs(({ [k]: _, ...r }) => r); };
  const aliases = v.aliases.split(",").map((x) => x.trim()).filter(Boolean);
  const renaming = !isNew && v.name.trim() && v.name.trim() !== dep.name;
  const save = async () => {
    if (!v.name.trim()) { setErrs({ name: "Enter the department name." }); return; }
    setBusy(true);
    try {
      const body = { name: v.name.trim(), description: v.description, aliases, is_active: v.is_active };
      const r = isNew ? await api.post("/departments/", body) : await api.patch(`/departments/${dep.id}/`, body);
      toast(isNew ? `${body.name} can now be given to people, constraint columns and constraints.` : r.data.merged ? `${dep.name} was merged into ${body.name} — ${r.data.updated} records moved.` : renaming ? `${dep.name} is now ${body.name} everywhere — ${r.data.updated} records updated; the former name still works in files and forms.` : `${body.name} is saved.`,
        "ok", { title: isNew ? "Department added" : "Department saved" });
      setAsk(null); onSaved(); onClose();
    } catch (x) { setErrs(serverFieldErrors(x)); toast(errorText(x), "bad", { title: "Not saved" }); } finally { setBusy(false); }
  };
  const remove = async () => {
    setBusy(true);
    try { await api.delete(`/departments/${dep.id}/`); toast(`${dep.name} was deleted.`, "ok", { title: "Department deleted" }); onSaved(); onClose(); }
    catch (x) { toast(errorText(x), "bad", { title: "Not deleted" }); setAsk(null); } finally { setBusy(false); }
  };
  const d = detail.data;
  return (
    <Overlay kind="modal" wide onClose={onClose} label="Department">
      <OHead onClose={onClose} icon={Building} eyebrow="Departments" title={isNew ? "Add department" : dep.name}
        meta={!isNew && <span className="small muted">{dep.open_constraints} open constraints · {dep.columns.length} constraint column{dep.columns.length === 1 ? "" : "s"}</span>} />
      <div className="ov-body">
        <FormSection icon={Building} title="Department" cols={2} i={0}>
          <Field label="Name" required htmlFor="dp_name" error={errs.name} hint={renaming ? `Saving renames it everywhere — constraints, activities, people, requests and the column mapping. A name that already exists merges ${dep.name} into it.` : undefined}>
            <input id="dp_name" className="input" maxLength={200} disabled={!canEdit} value={v.name} onChange={(e) => set("name", e.target.value)} /></Field>
          <Field label="Status" htmlFor="dp_active" hint="Switched off: kept on existing records, not offered for new ones">
            <label className="check"><input id="dp_active" type="checkbox" disabled={!canEdit} checked={v.is_active} onChange={(e) => set("is_active", e.target.checked)} />Active</label></Field>
          <Field label="Other names" full htmlFor="dp_alias" error={errs.aliases} hint="Comma-separated. Files and forms that use one of these names are read as this department (e.g. Engineering for Technical).">
            <input id="dp_alias" className="input" disabled={!canEdit} value={v.aliases} onChange={(e) => set("aliases", e.target.value)} /></Field>
          <Field label="Description" full htmlFor="dp_desc"><input id="dp_desc" className="input" maxLength={300} disabled={!canEdit} value={v.description} onChange={(e) => set("description", e.target.value)} /></Field>
        </FormSection>
        {!isNew && <People dep={dep} d={d} roles={roles} canEdit={canEdit} reload={() => { detail.refetch(); onSaved(); }} />}
        {!isNew && d && <FormSection icon={Pencil} title="Constraint columns" i={2} desc={d.columns.length ? d.columns.map((c) => c.label).join(" · ") : "No look-ahead constraint column goes to this department."}>
          <p className="small muted m-0">Change them in the <b>Constraint departments</b> tab of Reference data.</p></FormSection>}
      </div>
      <div className="ov-foot">
        {!isNew && canEdit ? <button className="btn danger ghost" disabled={busy} onClick={() => setAsk("delete")}><Trash2 size={15} />Delete</button> : <span />}
        <span className="row"><button className="btn ghost" onClick={onClose}>{canEdit ? "Cancel" : "Close"}</button>
          {canEdit && <button className="btn primary" disabled={busy} onClick={() => (renaming ? setAsk("rename") : save())}>{busy ? "Saving…" : isNew ? "Add department" : "Save"}</button>}</span>
      </div>
      {ask === "rename" && <Confirm tone="primary" icon={Pencil} title={`Rename ${dep.name} to ${v.name.trim()}?`} confirmLabel="Rename everywhere"
        text={`Every constraint, activity, person, request and constraint column with ${dep.name} changes to ${v.name.trim()}. ${dep.name} stays as another name, so files and forms that use it keep working.`} onClose={() => setAsk(null)} onConfirm={save} />}
      {ask === "delete" && <Confirm tone="danger" title={`Delete ${dep.name}?`} confirmLabel="Delete"
        text="Only a department nothing uses can be deleted. If it is in use, switch it off instead, or rename it to another department to merge them." onClose={() => setAsk(null)} onConfirm={remove} />}
    </Overlay>
  );
}

/** People of a department: Head Office (global role + department) and Site Department members (per project). */
function People({ dep, d, roles, canEdit, reload }) {
  const toast = useToast();
  const [add, setAdd] = useState(null);
  const users = useQuery({ queryKey: ["users", "pick"], enabled: !!add, queryFn: () => api.get("/users/", { params: { status: "active", page_size: 500 } }).then((r) => r.data.results) });
  const projects = useQuery({ queryKey: ["projects"], enabled: !!add, queryFn: () => api.get("/projects/").then((r) => r.data) });
  const save = async () => {
    try {
      if (add.kind === "head_office") await api.patch(`/users/${add.user_id}/`, { global_role: add.role, department: dep.name });
      else await api.post(`/projects/${add.project_id}/team/`, { user_id: add.user_id, role: add.role, department: dep.name });
      toast(`Added to ${dep.name}.`, "ok", { title: "Person added" }); setAdd(null); reload();
    } catch (x) { toast(errorText(x), "bad", { title: "Not added" }); }
  };
  const removeHo = async (p) => {
    try { await api.patch(`/users/${p.user_id}/`, { global_role: "", department: "" }); toast(`${p.name} no longer follows ${dep.name}.`, "ok", { title: "Removed" }); reload(); }
    catch (x) { toast(errorText(x), "bad"); }
  };
  const kinds = [["head_office", "Head Office — follows the department across projects", roles.head_office_roles], ["member", "Site — works for the department on one project", roles.member_roles]];
  const roleList = add ? (kinds.find((k) => k[0] === add.kind)?.[2] || []) : [];
  return (
    <FormSection icon={Users} title="People" i={1} aside={canEdit && !add && <button className="btn sm" onClick={() => setAdd({ kind: "head_office", role: roles.head_office_roles[0]?.code || "", user_id: "", project_id: "" })}><UserPlus size={14} />Add person</button>}>
      {add && <div className="form mb-2">
        <Field label="Where" htmlFor="pp_kind"><select id="pp_kind" className="select" value={add.kind} onChange={(e) => { const k = e.target.value; setAdd({ ...add, kind: k, role: (kinds.find((x) => x[0] === k)[2][0] || {}).code || "" }); }}>{kinds.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></Field>
        <Field label="Role" htmlFor="pp_role" hint="Roles that work for a department — set on the role in Roles & permissions"><select id="pp_role" className="select" value={add.role} onChange={(e) => setAdd({ ...add, role: e.target.value })}>{roleList.map((r) => <option key={r.code} value={r.code}>{r.name}</option>)}</select></Field>
        {add.kind === "member" && <Field label="Project" htmlFor="pp_proj"><select id="pp_proj" className="select" value={add.project_id} onChange={(e) => setAdd({ ...add, project_id: e.target.value })}><option value="">— choose —</option>{(projects.data || []).filter((p) => !p.portfolio).map((p) => <option key={p.id} value={p.id}>{p.code} — {p.name}</option>)}</select></Field>}
        <Field label="Person" htmlFor="pp_user" hint={add.kind === "head_office" ? "Their global role and department change to these" : "Added to the project team (or their role there changes)"}><select id="pp_user" className="select" value={add.user_id} onChange={(e) => setAdd({ ...add, user_id: e.target.value })}><option value="">— choose —</option>{(users.data || []).map((u) => <option key={u.id} value={u.id}>{u.full_name} · {u.email}</option>)}</select></Field>
        <Field label={"\u00a0"}><span className="row"><button className="btn primary" disabled={!add.user_id || !add.role || (add.kind === "member" && !add.project_id)} onClick={save}>Add</button><button className="btn ghost" onClick={() => setAdd(null)}>Cancel</button></span></Field>
      </div>}
      {!d ? <Loading /> : !d.people.length ? <p className="small muted m-0">Nobody works for or follows {dep.name} yet.</p> :
        <div className="tablewrap mh-none"><table className="dt"><thead><tr><th>Person</th><th>Role</th><th>Where</th>{canEdit && <th />}</tr></thead><tbody>
          {d.people.map((p) => <tr key={`${p.kind}-${p.user_id}-${p.project_id || ""}`}>
            <td><b>{p.name}</b><br /><span className="small muted">{p.email}</span></td><td>{p.role_label}</td>
            <td>{p.kind === "head_office" ? "Head Office — all projects" : <Pill tone="brand">{p.project}</Pill>}</td>
            {canEdit && <td>{p.kind === "head_office" && <button className="btn ghost sm" title="Remove the global role and department" onClick={() => removeHo(p)}><UserMinus size={14} /></button>}</td>}
          </tr>)}</tbody></table></div>}
      <p className="small muted">Site members are changed per project in <b>Projects → team</b> or <b>Users &amp; access</b>.</p>
    </FormSection>
  );
}
