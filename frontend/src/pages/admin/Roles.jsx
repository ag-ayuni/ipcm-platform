import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, KeyRound, Lock, Minus, Plus, RotateCcw, ShieldAlert, ShieldCheck, Trash2 } from "lucide-react";
import { useState } from "react";
import { api, errorText } from "../../api";
import { useToast } from "../../auth";
import { Card, Confirm, Field, FormSection, Loading, OHead, Overlay, Pill } from "../../components/ui";
import { focusFirst, serverFieldErrors } from "../../validation";

/** Administration → Users & access → Roles & permissions: built-in roles (editable, with their defaults to restore) and custom roles. */
export default function Roles() {
  const { data, refetch } = useQuery({ queryKey: ["roles"], queryFn: () => api.get("/roles/").then((r) => r.data) });
  const [open, setOpen] = useState(null);
  if (!data) return <Loading />;
  const groups = [...new Set(data.permissions.map((p) => p.group))];
  const active = data.roles.filter((r) => r.is_active);
  return (
    <>
      <div className="banner"><span className="row"><ShieldCheck size={18} /><span>
        <b>Role-based access.</b> Each role is a set of permissions; IPCM checks the permission, never the role name. Built-in roles start from the
        Roles &amp; Responsibilities matrix — you can change their permissions and whether they work for a department, and restore the defaults at any time.
        Add a <b>custom role</b> when a job needs a different mix — then give it to people in <i>Users</i>, <i>Project teams</i> or <i>Departments</i>.
      </span></span><button className="btn primary" onClick={() => setOpen("new")}><Plus size={16} />New role</button></div>

      {data.uncovered?.length > 0 && <div className="banner warn"><span className="row"><ShieldAlert size={18} /><span><b>No active role has these permissions</b> — the step they allow cannot happen: {data.uncovered.map((p) => p.label).join(" · ")}.</span></span></div>}
      <Card title="Roles" flush>
        <div className="tablewrap mh-none"><table className="dt">
          <thead><tr><th>Role</th><th>Scope</th><th>Department</th><th>Type</th><th className="num">People</th><th className="num">Permissions</th><th>E-mails</th><th>Status</th></tr></thead>
          <tbody>{data.roles.map((r) => <tr key={r.code} className="click" tabIndex={0} onClick={() => setOpen(r)} onKeyDown={(e) => e.key === "Enter" && setOpen(r)}>
            <td><b>{r.name}</b> <span className="muted small">{r.code}</span>{r.description && <><br /><span className="small muted">{r.description}</span></>}{r.notifications && <><br /><span className="small"><b>Notifications:</b> {r.notifications}</span></>}</td>
            <td>{r.scope === "project" ? "Project" : "Global"}</td>
            <td className="small">{r.department_scope === "member" ? "One per project" : r.department_scope === "head_office" ? "Follows one across projects" : <span className="muted">—</span>}</td>
            <td>{r.is_system ? <Pill tone="brand"><Lock size={12} /> Built-in</Pill> : <Pill tone="ok">Custom</Pill>}{r.customised && <> <Pill tone="warn" title="Changed from the defaults of the matrix">changed</Pill></>}</td>
            <td className="num">{r.people}</td><td className="num">{r.permissions.length}</td>
            <td>{r.email_notify ? <Pill tone="ok">On</Pill> : <Pill>Off</Pill>}</td>
            <td>{r.is_active ? <Pill tone="ok">Active</Pill> : <Pill>Switched off</Pill>}</td>
          </tr>)}</tbody>
        </table></div>
      </Card>

      <Card title="What each role can do" flush>
        <div className="tablewrap mh-none"><table className="dt matrix">
          <thead><tr><th>Permission</th>{active.map((r) => <th className="ta-c" key={r.code} title={r.name}>{r.code}</th>)}</tr></thead>
          <tbody>{groups.map((g) => [
            <tr key={g} className="grp"><td colSpan={active.length + 1}><b>{g}</b></td></tr>,
            ...data.permissions.filter((p) => p.group === g).map((p) => <tr key={p.code}><td>{p.label}</td>
              {active.map((r) => <td className="ta-c" key={r.code}>{r.permissions.includes(p.code) ? <Check size={16} className="t-ok" aria-label="yes" /> : <Minus size={14} className="muted" aria-label="no" />}</td>)}</tr>),
          ])}</tbody>
        </table></div>
        <div className="small muted" style={{ padding: "8px 16px 14px" }}>{active.map((r) => `${r.code} = ${r.name}`).join(" · ")}. Every role can see the data of its projects and download the standard reports. Project roles apply on the projects a person belongs to; global roles on every project they see.</div>
      </Card>
      {open && <RoleEditor role={open === "new" ? null : open} all={data} onClose={() => setOpen(null)} onSaved={refetch} />}
    </>
  );
}

function RoleEditor({ role, all, onClose, onSaved }) {
  const isNew = !role;
  const toast = useToast();
  const qc = useQueryClient();
  const [v, setV] = useState(role ? { ...role } : { code: "", name: "", scope: "project", description: "", permissions: [], email_notify: true, is_active: true, department_scope: "" });
  const [errs, setErrs] = useState({});
  const [busy, setBusy] = useState(false);
  const [del, setDel] = useState(false);
  const locked = (p) => !isNew && role.code === "ADMIN" && p.code === "administer";
  const set = (k, x) => { setV({ ...v, [k]: x }); if (errs[k]) setErrs(({ [k]: _, ...r }) => r); };
  const allowed = (p) => v.scope === "global" || p.scope !== "global";
  const toggle = (code, on) => set("permissions", on ? [...v.permissions, code] : v.permissions.filter((x) => x !== code));
  const groups = [...new Set(all.permissions.map((p) => p.group))];
  const after = () => { qc.invalidateQueries({ queryKey: ["meta"] }); qc.invalidateQueries({ queryKey: ["projects"] }); onSaved(); };

  const save = async () => {
    const e = {};
    if (isNew && !/^[A-Z][A-Z0-9_]{1,19}$/.test(v.code)) e.code = "Use 2–20 capital letters, digits or _, starting with a letter (e.g. QS, HSE_LEAD).";
    if (!v.name.trim()) e.name = "Enter the role name.";
    setErrs(e);
    if (Object.keys(e).length) { focusFirst(e, (k) => `rl_${k}`); return; }
    setBusy(true);
    try {
      const body = { name: v.name, description: v.description, email_notify: v.email_notify, is_active: v.is_active, department_scope: v.department_scope || "",
        permissions: v.permissions.filter((p) => allowed(all.permissions.find((x) => x.code === p))) };
      if (isNew) await api.post("/roles/", { ...body, code: v.code, scope: v.scope });
      else await api.patch(`/roles/${role.code}/`, body);
      toast(isNew ? `${v.name} (${v.code}) is ready — give it to people in Users or Project teams.` : `Changes to ${v.name} apply from the next page load (within 30 seconds on every server).`, "ok", { title: isNew ? "Role created" : "Role saved" });
      after(); onClose();
    } catch (x) { setErrs(serverFieldErrors(x)); toast(errorText(x), "bad", { title: "Role not saved" }); }
    finally { setBusy(false); }
  };
  const reset = async () => {
    setBusy(true);
    try { await api.patch(`/roles/${role.code}/`, { reset: true }); toast(`${role.name} has the permissions of the Roles & Responsibilities matrix again.`, "ok", { title: "Defaults restored" }); after(); onClose(); }
    catch (x) { toast(errorText(x), "bad", { title: "Not restored" }); } finally { setBusy(false); }
  };
  const remove = async () => {
    setDel(false);
    try { await api.delete(`/roles/${role.code}/`); toast(`${role.name} was deleted.`, "ok", { title: "Role deleted" }); after(); onClose(); }
    catch (x) { toast(errorText(x), "bad", { title: "Role not deleted" }); }
  };

  return (
    <Overlay kind="modal" wide onClose={onClose} label="Role">
      <OHead onClose={onClose} icon={KeyRound} eyebrow="Roles & permissions" title={isNew ? "New role" : `${role.name} (${role.code})`}
        meta={!isNew && <>{role.is_system ? <Pill tone="brand">Built-in</Pill> : <Pill tone="ok">Custom</Pill>}<span className="small muted">{role.people} active {role.people === 1 ? "person" : "people"}</span></>} />
      <div className="ov-body">
        <FormSection icon={KeyRound} title="Role" cols={2} i={0}>
          <Field label="Code" required={isNew} htmlFor="rl_code" error={errs.code} hint={isNew ? "Short, capitals — shown in the matrix" : "Cannot be changed"}>
            <input id="rl_code" className="input" maxLength={20} value={v.code} disabled={!isNew} onChange={(e) => set("code", e.target.value.toUpperCase().replace(/[^A-Z0-9_]/g, ""))} /></Field>
          <Field label="Name" required htmlFor="rl_name" error={errs.name}><input id="rl_name" className="input" maxLength={80} value={v.name} onChange={(e) => set("name", e.target.value)} /></Field>
          <Field label="Scope" htmlFor="rl_scope" hint={isNew ? "Project roles are given per project; global roles apply to every project the person sees" : "Cannot be changed"}>
            <select id="rl_scope" className="select" value={v.scope} disabled={!isNew} onChange={(e) => set("scope", e.target.value)}>
              <option value="project">Project role — given per project</option><option value="global">Global role — every project</option></select></Field>
          {isNew && <Field label="Start from" htmlFor="rl_copy" hint="Copy the permissions of an existing role, then adjust">
            <select id="rl_copy" className="select" value="" onChange={(e) => { const r = all.roles.find((x) => x.code === e.target.value); if (r) setV({ ...v, permissions: [...r.permissions] }); }}>
              <option value="">— choose a role —</option>{all.roles.map((r) => <option key={r.code} value={r.code}>{r.name}</option>)}</select></Field>}
          <Field label="Department" htmlFor="rl_dept" error={errs.department_scope} hint="People with a department receive its constraints, reminders and requests (Reference data → Departments)">
            <select id="rl_dept" className="select" value={v.department_scope || ""} onChange={(e) => set("department_scope", e.target.value)}>
              <option value="">Not tied to a department</option>
              <option value="member" disabled={v.scope !== "project"}>Works for one department on each project (project role)</option>
              <option value="head_office" disabled={v.scope !== "global"}>Follows one department across projects (global role)</option></select></Field>
          <Field label="Description" full htmlFor="rl_desc"><input id="rl_desc" className="input" maxLength={300} value={v.description} onChange={(e) => set("description", e.target.value)} /></Field>
          <Field label="Status" htmlFor="rl_active" hint={["ADMIN", "PD", "PCM"].includes(v.code) && !isNew ? "Needed by the workflow — always on" : "People keep the role but lose its permissions while it is off"}>
            <label className="check"><input id="rl_active" type="checkbox" checked={v.is_active} disabled={["ADMIN", "PD", "PCM"].includes(v.code) && !isNew} onChange={(e) => set("is_active", e.target.checked)} />Active</label></Field>
          <Field label="E-mail notifications" htmlFor="rl_mail" hint="Also in System settings → E-mail notifications">
            <label className="check"><input id="rl_mail" type="checkbox" checked={v.email_notify} onChange={(e) => set("email_notify", e.target.checked)} />Send e-mail copies of notifications to people with this role</label></Field>
        </FormSection>
        <FormSection icon={ShieldCheck} title="Permissions" desc={!isNew && role.is_system ? `${v.permissions.length} selected · built-in role — changes apply to everyone who has it; Restore defaults brings back the matrix` : `${v.permissions.length} selected`} i={1}>
          {errs.permissions && <div className="banner bad">{errs.permissions}</div>}
          {groups.map((g) => <div key={g} className="mb-2"><b className="small">{g}</b>
            <div className="permgrid">{all.permissions.filter((p) => p.group === g).map((p) => {
              const off = !allowed(p) || locked(p);
              return <label key={p.code} className={`check${off && !v.permissions.includes(p.code) ? " muted" : ""}`} title={!allowed(p) ? "Organisation-wide — needs a global role" : ""}>
                <input type="checkbox" checked={v.permissions.includes(p.code)} disabled={off} onChange={(e) => toggle(p.code, e.target.checked)} />{p.label}</label>;
            })}</div></div>)}
        </FormSection>
      </div>
      <div className="ov-foot">
        {!isNew && !role.is_system ? <button className="btn danger ghost" disabled={busy} onClick={() => setDel(true)}><Trash2 size={15} />Delete role</button>
          : !isNew && role.is_system ? <button className="btn ghost" disabled={busy || !role.customised} title={role.customised ? "" : "Already the defaults"} onClick={reset}><RotateCcw size={15} />Restore defaults</button> : <span />}
        <span className="row"><button className="btn ghost" onClick={onClose}>Cancel</button><button className="btn primary" disabled={busy} onClick={save}>{busy ? "Saving…" : isNew ? "Create role" : "Save role"}</button></span>
      </div>
      {del && <Confirm tone="danger" title={`Delete ${role.name}?`} confirmLabel="Delete role" text={role.people ? `${role.people} people still have this role — change their role first, or switch the role off.` : "The role is removed. This cannot be undone."} onClose={() => setDel(false)} onConfirm={remove} />}
    </Overlay>
  );
}
