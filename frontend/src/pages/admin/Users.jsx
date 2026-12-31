import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, FolderKanban, IdCard, KeyRound, Plus, Trash2, UserCog, UserPlus } from "lucide-react";
import { useEffect, useState } from "react";
import { api, errorText } from "../../api";
import { useToast } from "../../auth";
import { Avatar, Card, DataTable, Field, FilterBar, FormSection, Loading, OHead, Overlay, Pagination, Pill, Stat } from "../../components/ui";
import { useMeta, useScope, useUrlFilters } from "../../hooks";
import { focusFirst, serverFieldErrors } from "../../validation";
import Roles from "./Roles";
import { ago, clean } from "../../utils";

export default function Users() {
  const { data: meta } = useMeta();
  const { data: projects } = useQuery({ queryKey: ["projects", "all"], queryFn: () => api.get("/projects/", { params: { all: 1 } }).then((r) => r.data) });
  const f = useUrlFilters(["tab", "q", "project", "role", "status", "ordering", "page", "page_size"]);
  const tab = f.values.tab || "users";
  const sc = useScope();
  // follow the project scope chosen in the menu (the filter chip can be removed to see every user)
  useEffect(() => { if (sc.ready && !sc.all && sc.project && !f.values.project && !f.values.q) f.set("project", String(sc.project.id)); }, [sc.code, sc.ready]); // eslint-disable-line react-hooks/exhaustive-deps
  const [open, setOpen] = useState(null);
  const list = useQuery({ queryKey: ["users", f.values], enabled: tab === "users", placeholderData: keepPreviousData, queryFn: () => { const { tab: _t, ...p } = f.values; return api.get("/users/", { params: clean(p) }).then((r) => r.data); } });
  if (!meta || !projects) return <Loading />;
  const s = list.data?.summary;
  const roleOpts = [...meta.project_roles, ...meta.global_roles].map((r) => [r, meta.roles[r]]);
  return (
    <>
      <div className="tabs mb-3" role="tablist">{[["users", "Users"], ["teams", "Project teams"], ["matrix", "Roles & permissions"]].map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => f.set("tab", k === "users" ? "" : k)}>{l}</button>)}</div>
      {tab === "users" && <>
        {s && <div className="stats">
          <Stat value={s.total} label="user accounts" icon={UserCog} /><Stat value={s.active} label="active" tone="ok" icon={Check} meter={s.total ? s.active / s.total : 0} /><Stat value={s.pd} label="Project Directors" tone="brand" icon={KeyRound} /><Stat value={s.pcm} label="PCMs" tone="brand" icon={IdCard} />
          <Stat value={s.executives} label="executives & HQ" icon={FolderKanban} /><Stat value={s.projects_without_pd + s.projects_without_pcm} label={`projects missing PD (${s.projects_without_pd}) / PCM (${s.projects_without_pcm})`} tone={s.projects_without_pd + s.projects_without_pcm ? "bad" : "ok"} />
        </div>}
        <Card flush>
          <FilterBar f={f} search="Search name, e-mail or job title" filters={[
            { key: "project", label: "All projects", options: projects.map((p) => [String(p.id), p.code]) },
            { key: "role", label: "Any role", options: roleOpts },
            { key: "status", label: "Active & inactive", options: [["active", "Active"], ["inactive", "Inactive"]] },
          ]} extra={<button className="btn primary" onClick={() => setOpen("new")}><Plus />New user</button>} />
          {!list.data ? <Loading /> : <DataTable loading={list.isFetching} rows={list.data.results} ordering={f.values.ordering} onSort={(o) => f.set("ordering", o)} onRow={(u) => setOpen(u.id)} columns={[
            { key: "full_name", label: "Name", sort: "full_name", render: (u) => <span className="row nowrap-row"><Avatar name={u.full_name} id={u.id} /><span><b>{u.full_name}</b><br /><span className="small muted">{u.email}</span></span></span> },
            { key: "job_title", label: "Job title", sort: "job_title" },
            { key: "global_role", label: "Global role", render: (u) => u.global_role ? <Pill tone={u.global_role === "ADMIN" || u.is_admin ? "warn" : "brand"}>{meta.roles[u.global_role]}{u.department ? ` · ${u.department}` : ""}</Pill> : <span className="muted">—</span> },
            { key: "memberships", label: "Project roles", render: (u) => <span className="row" style={{ gap: 4 }}>{u.memberships.map((m) => <Pill key={m.project_id} tone={m.role === "PD" || m.role === "PCM" ? "brand" : ""}>{m.code} · {m.role}{m.department ? ` · ${m.department}` : ""}</Pill>)}</span> },
            { key: "last_login", label: "Last sign-in", sort: "last_login", render: (u) => u.last_login ? ago(u.last_login) : <span className="muted">never</span> },
            { key: "is_active", label: "State", render: (u) => <>{u.is_active ? <Pill tone="ok">Active</Pill> : <Pill>Inactive</Pill>}{u.locked && <> <Pill tone="bad">locked</Pill></>}</> },
          ]} />}
          <Pagination data={list.data} pageSize={f.values.page_size || 25} onPage={(p) => f.set("page", p)} onSize={(z) => f.set("page_size", z)} />
        </Card>
      </>}
      {tab === "teams" && <Teams projects={projects} meta={meta} onUser={setOpen} />}
      {tab === "matrix" && <Roles />}
      {open && <UserModal id={open} meta={meta} projects={projects} onClose={() => setOpen(null)} />}
    </>
  );
}

function Teams({ projects, meta, onUser }) {
  const [sel, setSel] = useState(projects[0]?.id);
  const { data: team } = useQuery({ queryKey: ["team", sel], enabled: !!sel, queryFn: () => api.get(`/projects/${sel}/team/`).then((r) => r.data) });
  return (
    <div className="cfg">
      <nav className="cfgnav card" aria-label="Projects">{projects.map((p) => <button key={p.id} className={sel === p.id ? "on" : ""} onClick={() => setSel(p.id)}><b>{p.code}</b> <span className="small muted">{p.team_size} members</span>{(!p.pd.length || !p.pcm.length) && <> <Pill tone="bad">gap</Pill></>}</button>)}</nav>
      <Card title={projects.find((p) => p.id === sel)?.name} flush>
        {!team ? <Loading /> : <div className="tablewrap"><table className="dt"><thead><tr><th>Member</th><th>Role</th><th>Job title</th></tr></thead><tbody>
          {meta.project_roles.map((r) => { const ms = team.filter((m) => m.role === r); return ms.length ? ms.map((m) => <tr key={m.user_id} className="click" onClick={() => onUser(m.user_id)}><td><b>{m.name}</b><br /><span className="small muted">{m.email}</span></td><td><Pill tone={r === "PD" || r === "PCM" ? "brand" : ""}>{meta.roles[r]}</Pill>{m.department && <span className="small muted"> · {m.department}</span>}</td><td>{m.job_title}</td></tr>)
            : (r === "PD" || r === "PCM") ? <tr key={r}><td colSpan={3}><Pill tone="bad">No {meta.roles[r]} assigned</Pill></td></tr> : null; })}
        </tbody></table></div>}
        <p className="small muted" style={{ padding: "0 16px" }}>Change memberships from a user’s record, or from Projects → team.</p>
      </Card>
    </div>
  );
}

function UserModal({ id, meta, projects, onClose }) {
  const isNew = id === "new";
  const toast = useToast();
  const qc = useQueryClient();
  const { data: u } = useQuery({ queryKey: ["user", id], enabled: !isNew, queryFn: () => api.get(`/users/${id}/`).then((r) => r.data) });
  const [f, setF] = useState(null);
  const [errs, setErrs] = useState({});
  const base = isNew ? { email: "", full_name: "", job_title: "", business_unit: "Infrastructure BU", global_role: "", is_active: true, memberships: [] } : u;
  if (!base) return <Overlay kind="modal" onClose={onClose}><Loading /></Overlay>;
  const v = f ?? { ...base, password: "" };
  const set = (k, x) => { setF({ ...v, [k]: x }); if (errs[k]) setErrs(({ [k]: _, ...r }) => r); };
  const save = async () => {
    const e = {};
    if (!v.full_name?.trim()) e.full_name = "Enter the person’s full name.";
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v.email?.trim() || "")) e.email = "Enter a valid e-mail address, e.g. name@aicc.com.sa.";
    if (isNew && !v.password) e.password = "Set an initial password.";
    if (v.password && v.password.length < 10) e.password = "Use at least 10 characters.";
    else if (v.password && /^\d+$/.test(v.password)) e.password = "A password cannot be only numbers.";
    setErrs(e);
    if (Object.keys(e).length) { focusFirst(e, (k) => ({ full_name: "ufn", email: "uem", password: "upw" })[k]); return; }
    try {
      const body = { ...v, memberships: v.memberships.map((m) => ({ project_id: m.project_id, role: m.role, department: deptRole(m.role) ? m.department || "" : "" })) };
      if (!body.password) delete body.password;
      if (isNew) await api.post("/users/", body); else await api.patch(`/users/${id}/`, body);
      toast(isNew ? `${v.full_name || v.email} can now sign in${body.password ? " with the password you set" : ""}.` : `Your changes to ${v.full_name || v.email} are saved.`, "ok", { title: isNew ? "User created" : "User saved" }); qc.invalidateQueries({ queryKey: ["users"] }); qc.invalidateQueries({ queryKey: ["team"] }); qc.invalidateQueries({ queryKey: ["projects"] }); onClose();
    } catch (e) { const fe = serverFieldErrors(e); if (Object.keys(fe).length) setErrs(fe); toast(errorText(e), "bad"); }
  };
  const free = projects.filter((p) => !v.memberships.some((m) => m.project_id === p.id));
  const deptRole = (r) => (meta.department_roles || []).includes(r);
  const depts = meta.departments || [];
  const deptSelect = (id, value, onChange, label) => <select id={id} className="select" aria-label={label} value={value || ""} onChange={(e) => onChange(e.target.value)}><option value="">— choose the department —</option>{[...new Set([...(value && !depts.includes(value) ? [value] : []), ...depts])].map((d) => <option key={d}>{d}</option>)}</select>;
  return (
    <Overlay kind="modal" wide onClose={onClose} label="User">
      <OHead onClose={onClose} icon={isNew ? UserPlus : UserCog} eyebrow="Users & access" title={isNew ? "New user" : base.full_name}
        meta={!isNew && <><span className="small muted">{base.email}</span>{base.is_active ? <Pill tone="ok">Active</Pill> : <Pill>Inactive</Pill>}{base.locked && <Pill tone="bad">Locked after failed sign-ins</Pill>}</>} />
      <div className="ov-body">
        <FormSection icon={IdCard} title="Person" desc="Name and organisation shown across IPCM" cols={2} i={0}>
          <Field label="Full name" required htmlFor="ufn" error={errs.full_name}><input id="ufn" className="input" maxLength={150} value={v.full_name} onChange={(e) => set("full_name", e.target.value)} /></Field>
          <Field label="E-mail (sign-in)" required htmlFor="uem" error={errs.email}><input id="uem" className="input" type="email" maxLength={254} autoComplete="off" value={v.email} onChange={(e) => set("email", e.target.value)} /></Field>
          <Field label="Job title" htmlFor="ujt"><input id="ujt" className="input" maxLength={150} value={v.job_title} onChange={(e) => set("job_title", e.target.value)} /></Field>
          <Field label="Business unit" htmlFor="ubu"><select id="ubu" className="select" value={v.business_unit} onChange={(e) => set("business_unit", e.target.value)}>{["Infrastructure BU", "HQ", "Equipment BU", "Production BU"].map((b) => <option key={b}>{b}</option>)}</select></Field>
        </FormSection>
        <FormSection icon={KeyRound} title="Access & security" desc="Global role applies to every project; passwords follow the company policy" cols={2} i={1}>
          <Field label="Global role" htmlFor="ugr" hint="Executives and Head Office see every project; Focal Points and Heads of Department see their department; Admin manages the system."><select id="ugr" className="select" value={v.global_role} onChange={(e) => set("global_role", e.target.value)}><option value="">None — project roles only</option>{meta.global_roles.map((r) => <option key={r} value={r}>{meta.roles[r]}</option>)}</select></Field>
          {deptRole(v.global_role) && <Field label="Department" required htmlFor="udep" error={errs.department} hint="The department this person follows up">{deptSelect("udep", v.department, (x) => set("department", x), "Department")}</Field>}
          <Field label={isNew ? "Initial password" : "Reset password"} required={isNew} htmlFor="upw" error={errs.password} hint={isNew ? "At least 10 characters, not a common or numeric-only password. Share it securely." : "Leave empty to keep the current password. Resetting signs the person out everywhere."}>
            <input id="upw" className="input" type="password" autoComplete="new-password" maxLength={256} value={v.password} onChange={(e) => set("password", e.target.value)} /></Field>
          {!isNew && <Field label="State"><label className="check"><input type="checkbox" checked={v.is_active} onChange={(e) => set("is_active", e.target.checked)} />Active — can sign in (deactivating signs out all sessions)</label></Field>}
          {!isNew && base.locked && <Field label="Sign-in lock"><label className="check"><input type="checkbox" checked={!!v.unlock} onChange={(e) => set("unlock", e.target.checked)} />Unlock now (locked after repeated failed sign-ins)</label></Field>}
        </FormSection>
        <FormSection icon={FolderKanban} title="Project memberships" desc="Making someone Project Director moves the current PD of that project to Planner. A Site Department member needs a department." i={2}
          aside={free.length > 0 && <select className="select" style={{ width: "auto" }} value="" aria-label="Add to project" onChange={(e) => { const p = projects.find((x) => x.id === +e.target.value); set("memberships", [...v.memberships, { project_id: p.id, code: p.code, role: "PLAN", department: "" }]); }}><option value="">+ Add to project…</option>{free.map((p) => <option key={p.id} value={p.id}>{p.code} — {p.name}</option>)}</select>}>
          {v.memberships.length ? <table className="cmp"><thead><tr><th>Project</th><th>Role</th><th>Department</th><th /></tr></thead><tbody>
            {v.memberships.map((m, i) => <tr key={m.project_id}><td><Pill tone="brand">{m.code}</Pill></td><td><select className="select" aria-label={`Role on ${m.code}`} value={m.role} onChange={(e) => set("memberships", v.memberships.map((x, j) => (j === i ? { ...x, role: e.target.value } : x)))}>{meta.project_roles.map((r) => <option key={r} value={r}>{meta.roles[r]}</option>)}</select></td>
              <td>{deptRole(m.role) ? deptSelect(`udm${i}`, m.department, (x) => set("memberships", v.memberships.map((y, j) => (j === i ? { ...y, department: x } : y))), `Department on ${m.code}`) : <span className="muted">—</span>}</td>
              <td style={{ width: 50 }}><button className="iconbtn sm" aria-label={`Remove ${m.code}`} onClick={() => set("memberships", v.memberships.filter((_, j) => j !== i))}><Trash2 /></button></td></tr>)}
          </tbody></table> : <p className="muted small m-0">No project memberships yet.</p>}
        </FormSection>
      </div>
      <div className="ov-foot"><span /><span className="row"><button className="btn ghost" onClick={onClose}>Cancel</button><button className="btn primary" onClick={save}>{isNew ? "Create user" : "Save"}</button></span></div>
    </Overlay>
  );
}
