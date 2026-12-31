import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AlarmClock, Archive, ArrowRight, Building2, CalendarRange, FolderKanban, Hash, Info, Layers, Pencil, Plus, ShieldAlert, Trash2, Upload, UserPlus, Users as UsersIcon, Wallet, X } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, errorText } from "../api";
import { useAuth, useToast } from "../auth";
import { Avatar, Card, Confirm, Empty, Field, FormSection, Loading, OHead, Overlay, Pill } from "../components/ui";
import { setScope, useDebounce, useMeta, useScope } from "../hooks";
import { projectColor } from "../components/Layout";
import { focusFirst } from "../validation";
import { exact, fd, fmM, mu } from "../utils";

const READY = [["No Issue", "var(--ok)"], ["Controlled", "var(--warn)"], ["Uncontrolled", "var(--bad)"]];

export default function Projects() {
  const { user } = useAuth();
  const admin = user.is_admin;
  const [q, setQ] = useState("");
  const [bu, setBu] = useState("");
  const [state, setState] = useState("active");
  const [edit, setEdit] = useState(null);
  const [team, setTeam] = useState(null);
  const { data } = useQuery({ queryKey: ["projects", "stats", admin], queryFn: () => api.get("/projects/", { params: { stats: 1, all: admin ? 1 : undefined } }).then((r) => r.data) });
  const sc = useScope();
  const dq = useDebounce(q, 200).toLowerCase();
  const rows = useMemo(() => (data || []).filter((p) => (sc.all || p.code === sc.code) && (!dq || `${p.code} ${p.name} ${p.erp_no} ${p.client} ${p.location}`.toLowerCase().includes(dq)) && (!bu || p.business_unit === bu) && (state === "" || (state === "active") === p.is_active)), [data, dq, bu, state, sc.all, sc.code]);
  if (!data) return <Loading />;
  const bus = [...new Set(data.map((p) => p.business_unit).filter(Boolean))];
  const filtered = q || bu || state !== "active";
  return (
    <>
      <div className="row spread"><p className="lead m-0">{!sc.all && data.length > 1 && <><span className="pill info">{sc.code} only</span> <button className="linkbtn" onClick={() => setScope("ALL")}>Show all projects</button> · </>}{rows.length} of {data.length} project{data.length === 1 ? "" : "s"}. {admin ? "The Project Director and the PCM can be chosen when a project is created or assigned later from its team panel." : "Projects you are a member of."}</p>
        {admin && <button className="btn primary" onClick={() => setEdit({})}><Plus />New project</button>}</div>
      <div className="filters card" style={{ padding: 10 }}>
        <input className="input" style={{ maxWidth: 280 }} placeholder="Search code, name, client, location" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search projects" />
        <select className="select w-auto" value={bu} onChange={(e) => setBu(e.target.value)} aria-label="Business unit"><option value="">All business units</option>{bus.map((b) => <option key={b}>{b}</option>)}</select>
        <select className="select w-auto" value={state} onChange={(e) => setState(e.target.value)} aria-label="State"><option value="active">Active</option><option value="inactive">Archived</option><option value="">All</option></select>
        {filtered && <button className="btn ghost" onClick={() => { setQ(""); setBu(""); setState("active"); }}>Clear all filters</button>}
      </div>
      {rows.length ? <div className="pgrid">{rows.map((p) => (
        <ProjectCard key={p.id} p={p} color={projectColor(data, p.code)} admin={admin} canOpen={!!(p.role || user.sees_all_projects)} onEdit={() => setEdit(p)} onTeam={() => setTeam(p)} />
      ))}</div> : <Card><Empty title="No projects match">{filtered && <button className="btn" onClick={() => { setQ(""); setBu(""); setState("active"); }}>Clear all filters</button>}</Empty></Card>}
      {edit && <ProjectModal p={edit} onClose={() => setEdit(null)} />}
      {team && <TeamDrawer p={team} onClose={() => setTeam(null)} />}
    </>
  );
}

/** A project at a glance: colour, code, name, readiness of its 4-month value, open / overdue constraints and the 4-month value.
 *  Click to open its Constraints Management; ⓘ turns the card over for its details. */
function ProjectCard({ p, color, admin, canOpen, onEdit, onTeam }) {
  const nav = useNavigate();
  const [flip, setFlip] = useState(false);
  const s = p.stats || {};
  const st = s.status_4m || {};
  const tot = READY.reduce((a, [k]) => a + (st[k] || 0), 0);
  const li = s.last_import;
  const open = (path) => { if (canOpen) { setScope(p.code); nav(`/p/${p.code}/${path}`); } };
  const stop = (e) => e.stopPropagation();
  return (
    <div className={`pcard2 ${canOpen ? "click" : ""} ${!p.is_active ? "archived" : ""}`} style={{ "--pc": color }} role={canOpen ? "link" : undefined} tabIndex={canOpen ? 0 : undefined}
      aria-label={`${p.code} — ${p.name}`} onClick={() => !flip && open("constraints-management")} onKeyDown={(e) => { if (e.key === "Enter" && !flip) open("constraints-management"); }}>
      <div className="pc-head">
        <span className="pc-code">{p.code}</span>
        {p.role && <Pill tone="brand">{p.role}</Pill>}{!p.is_active && <Pill>archived</Pill>}{p.import_locked && <Pill tone="warn" title="Look-ahead import locked for PCM">locked</Pill>}
        <span className="pc-tools" onClick={stop}>
          {admin && <><button className="iconbtn" aria-label={`Edit ${p.code}`} title="Edit" onClick={onEdit}><Pencil size={15} /></button>
            <button className="iconbtn" aria-label={`Team of ${p.code}`} title="Team" onClick={onTeam}><UserPlus size={15} /></button></>}
          <button className={`iconbtn ${flip ? "on" : ""}`} aria-label={flip ? "Back" : `Details of ${p.code}`} aria-pressed={flip} title={flip ? "Back" : "Details"} onClick={() => setFlip(!flip)}>{flip ? <X size={15} /> : <Info size={15} />}</button>
        </span>
      </div>
      <h3 className="pc-name" title={p.name}>{p.name}</h3>
      {flip ? (
        <dl className="pc-details" onClick={stop}>
          <dt>Business unit</dt><dd>{p.business_unit || "—"}</dd>
          <dt>ERP · client</dt><dd>{p.erp_no || "—"} · {p.client || "—"}</dd>
          <dt>Location</dt><dd>{p.location || "—"}</dd>
          <dt>Project Director</dt><dd>{p.pd.map((x) => x.name).join(", ") || <Pill tone="warn">not assigned yet</Pill>}</dd>
          <dt>PCM</dt><dd>{p.pcm.map((x) => x.name).join(", ") || <Pill tone="warn">not assigned yet</Pill>}</dd>
          <dt>Team</dt><dd>{p.team_size} member{p.team_size === 1 ? "" : "s"}</dd>
          <dt>Schedules</dt><dd>{[p.schedules?.int && "Internal", p.schedules?.ext && "External"].filter(Boolean).join(" · ") || "none imported"}{p.schedule_view !== "both" && <> — shown: {p.schedule_view === "int" ? "Internal only" : "External only"}</>}</dd>
          <dt>Activities</dt><dd>{(s.activities || 0).toLocaleString()} · {s.cu_4m || 0} Controlled / Uncontrolled (4M)</dd>
        </dl>
      ) : <>
        <div className="pc-sub"><CalendarRange size={13} />{li ? <>{li.kind_label} · {fd(li.data_date || li.period)}</> : "No look-ahead imported yet"}</div>
        {(!p.pd.length || !p.pcm.length) && <div className="pc-sub t-warn" onClick={stop}><UserPlus size={13} />
          {[!p.pd.length && "Project Director", !p.pcm.length && "PCM"].filter(Boolean).join(" and ")} not assigned yet
          {admin && <button className="linkbtn" onClick={onTeam}>Assign</button>}</div>}
        <div className="pc-bar" title={tot ? READY.map(([k]) => `${k}: ${fmM(st[k] || 0)} ${mu()}`).join(" · ") : "No 4-month value"}>
          {tot ? READY.map(([k, c]) => st[k] ? <i key={k} style={{ width: `${(100 * st[k]) / tot}%`, background: c }} /> : null) : <i style={{ width: "100%", background: "var(--line)" }} />}
        </div>
        <div className="pc-kpis">
          <div><ShieldAlert size={14} /><b>{s.c_open ?? 0}</b><span>open constraints</span></div>
          <div className={s.c_overdue ? "bad" : ""}><AlarmClock size={14} /><b>{s.c_overdue ?? 0}</b><span>overdue</span></div>
          <div title={exact(s.v4m)}><Wallet size={14} /><b>{fmM(s.v4m)}</b><span>4M {mu()}</span></div>
        </div>
        {canOpen && <div className="pc-actions" onClick={stop}>
          <button className="btn sm" onClick={() => open("lookahead/4m")}><CalendarRange size={14} />4-month</button>
          <button className="btn sm" onClick={() => open("imports?kind=4m")}><Upload size={14} />Import</button>
          <button className="btn sm primary" onClick={() => open("constraints-management")}>Constraints<ArrowRight size={14} /></button>
        </div>}
      </>}
    </div>
  );
}

function useAllUsers() {
  return useQuery({ queryKey: ["users", "all"], queryFn: () => api.get("/users/", { params: { page_size: 500, status: "active" } }).then((r) => r.data.results), staleTime: 60_000 });
}

const SCHEDULE_VIEWS = [["both", "Internal and External"], ["int", "Internal only"], ["ext", "External only"]];

function ProjectModal({ p, onClose }) {
  const isNew = !p.id;
  const [f, setF] = useState({ code: p.code || "", name: p.name || "", erp_no: p.erp_no || "", business_unit: p.business_unit || "Infrastructure BU", client: p.client || "", location: p.location || "", pd_id: "", pcm_id: "", is_active: p.is_active ?? true, schedule_view: p.schedule_view || "both" });
  const [del, setDel] = useState(false);
  const users = useAllUsers();
  const toast = useToast();
  const qc = useQueryClient();
  const [errs, setErrs] = useState({});
  const save = async () => {
    const e = {};
    if (!f.code.trim()) e.code = "Enter a short project code, e.g. IMR.";
    if (!f.name.trim()) e.name = "Enter the project name.";
    if (isNew && f.pd_id && f.pd_id === f.pcm_id) e.pcm_id = "The PCM must be a different person from the Project Director.";
    setErrs(e);
    if (Object.keys(e).length) { focusFirst(e, (k) => ({ code: "pc", name: "pn", pd_id: "ppd", pcm_id: "ppcm" })[k]); return; }
    try {
      if (isNew) await api.post("/projects/", f); else await api.patch(`/projects/${p.id}/`, f);
      toast(isNew ? `${f.code} — ${f.name} is created.${f.pd_id && f.pcm_id ? "" : " Assign its Project Director and PCM from Team when ready."}` : `Your changes to ${f.code || p.code} are saved.`, "ok", { title: isNew ? "Project created" : "Project saved" });
      if (!isNew && f.schedule_view !== p.schedule_view) qc.invalidateQueries(); else qc.invalidateQueries({ queryKey: ["projects"] });
      onClose();
    } catch (e) { toast(errorText(e), "bad"); }
  };
  const remove = async () => { try { await api.delete(`/projects/${p.id}/`); toast(`${p.code} and all its data were deleted permanently.`, "ok", { title: "Project deleted" }); qc.invalidateQueries({ queryKey: ["projects"] }); onClose(); } catch (e) { toast(errorText(e), "bad"); } };
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  return (
    <Overlay kind="modal" onClose={onClose} label="Project">
      <OHead onClose={onClose} icon={FolderKanban} eyebrow="Projects" title={isNew ? "New project" : `Edit ${p.code} — ${p.name}`} />
      <div className="ov-body">
        <FormSection icon={Hash} title="Identification" desc="Short code used everywhere in IPCM, and the ERP reference" cols={2} i={0}>
          <Field label="Project code" required htmlFor="pc" error={errs.code} hint={isNew ? "Up to 12 letters, e.g. IMR" : "Cannot be changed"} locked={!isNew}><input id="pc" className="input" value={f.code} disabled={!isNew} onChange={(e) => setF({ ...f, code: e.target.value.toUpperCase().replace(/[^A-Z0-9-]/g, "") })} maxLength={12} placeholder="IMR" /></Field>
          <Field label="ERP number" htmlFor="perp"><input id="perp" className="input" value={f.erp_no} onChange={set("erp_no")} maxLength={30} /></Field>
          <Field label="Project name" required full htmlFor="pn" error={errs.name}><input id="pn" className="input" value={f.name} onChange={set("name")} maxLength={200} /></Field>
        </FormSection>
        <FormSection icon={Building2} title="Organisation & location" cols={3} i={1}>
          <Field label="Business unit" htmlFor="pbu"><select id="pbu" className="select" value={f.business_unit} onChange={set("business_unit")}>{["Infrastructure BU", "HQ", "Equipment BU", "Production BU"].map((b) => <option key={b}>{b}</option>)}</select></Field>
          <Field label="Client" htmlFor="pcl"><input id="pcl" className="input" value={f.client} onChange={set("client")} maxLength={120} /></Field>
          <Field label="Location" htmlFor="ploc"><input id="ploc" className="input" value={f.location} onChange={set("location")} maxLength={120} /></Field>
        </FormSection>
        <FormSection icon={Layers} title="Schedules shown" desc="Which work activities the whole project shows — dashboards, look-ahead pages, critical path, constraints and reports" i={2}>
          <div className="seg" role="radiogroup" aria-label="Schedules shown">
            {SCHEDULE_VIEWS.map(([k, l]) => <button key={k} type="button" role="radio" aria-checked={f.schedule_view === k} className={f.schedule_view === k ? "on" : ""} onClick={() => setF({ ...f, schedule_view: k })}>{l}</button>)}
          </div>
          <p className="small muted mt-2">Internal = Al-Ayuni's own work activities; External = the client's work activities of the same project. Each is imported separately (Import → Schedule).
            {!isNew && p.schedules && <> Imported: {[p.schedules.int && "Internal", p.schedules.ext && "External"].filter(Boolean).join(" and ") || "none yet"}.</>}</p>
        </FormSection>
        {isNew ? <FormSection icon={UserPlus} title="Key roles (optional)" desc="Choose them now or assign them later from the project's team panel" cols={2} i={2}>
          <Field label="Project Director" hint="Optional" htmlFor="ppd" error={errs.pd_id}><UserSelect id="ppd" users={users.data} value={f.pd_id} onChange={(v) => setF({ ...f, pd_id: v })} placeholder="Assign later" /></Field>
          <Field label="Project Controls Manager" hint="Optional" htmlFor="ppcm" error={errs.pcm_id}><UserSelect id="ppcm" users={users.data} value={f.pcm_id} onChange={(v) => setF({ ...f, pcm_id: v })} placeholder="Assign later" /></Field>
        </FormSection> : <FormSection icon={Archive} title="State" desc="Change the PD, PCM and other members from the team panel" i={2}>
          <label className="check"><input type="checkbox" checked={f.is_active} onChange={set("is_active")} />Active — archived projects are hidden from users</label>
        </FormSection>}
      </div>
      <div className="ov-foot"><span>{!isNew && <button className="btn danger" onClick={() => setDel(true)}><Trash2 />Delete</button>}</span><span className="row"><button className="btn ghost" onClick={onClose}>Cancel</button><button className="btn primary" onClick={save}>{isNew ? "Create project" : "Save"}</button></span></div>
      {del && <Confirm title={`Delete ${p.code}?`} confirmLabel="Delete permanently" text="All activities, constraints, cases and history of this project are deleted. Archive it instead if you may need it later." onClose={() => setDel(false)} onConfirm={remove} />}
    </Overlay>
  );
}

function UserSelect({ users, value, onChange, exclude = [], id, placeholder = "Choose a person…" }) {
  return <select id={id} className="select" value={value} onChange={(e) => onChange(e.target.value)}><option value="">{placeholder}</option>{(users || []).filter((u) => !exclude.includes(u.id)).map((u) => <option key={u.id} value={u.id}>{u.full_name} — {u.job_title || u.email}</option>)}</select>;
}

function TeamDrawer({ p, onClose }) {
  const { data: meta } = useMeta();
  const users = useAllUsers();
  const toast = useToast();
  const qc = useQueryClient();
  const { data: team, refetch } = useQuery({ queryKey: ["team", p.id], queryFn: () => api.get(`/projects/${p.id}/team/`).then((r) => r.data) });
  const [add, setAdd] = useState({ user_id: "", role: "PLAN", department: "" });
  const setRole = async (user_id, role, department = "") => {
    try { const r = await api.post(`/projects/${p.id}/team/`, { user_id, role, department }); toast(r.data.moved_to_viewer?.length ? `The role is saved. ${r.data.moved_to_viewer.join(", ")} moved to Planner, as a project has one PD.` : `The team of ${p.code} is updated — the change applies at the person's next page load.`, r.data.moved_to_viewer?.length ? "warn" : "ok", { title: "Team updated" }); setAdd({ user_id: "", role: "PLAN", department: "" }); refetch(); qc.invalidateQueries({ queryKey: ["projects"] }); }
    catch (e) { toast(errorText(e), "bad"); }
  };
  const [rm, setRm] = useState(null);
  const remove = async (m) => { setRm(null); try { await api.delete(`/projects/${p.id}/team/${m.user_id}/`); refetch(); qc.invalidateQueries({ queryKey: ["projects"] }); toast(`${m.name} no longer has access to ${p.code}.`, "ok", { title: "Removed from the team" }); } catch (e) { toast(errorText(e), "bad"); } };
  if (!meta) return null;
  const roles = meta.project_roles;
  const deptRole = (r) => (meta.department_roles || []).includes(r);
  const depts = meta.departments || [];
  const deptSel = (value, onChange, label) => <select className="select w-auto" aria-label={label} value={value || ""} onChange={(e) => onChange(e.target.value)}><option value="">— department —</option>{depts.map((d) => <option key={d}>{d}</option>)}</select>;
  return (
    <Overlay onClose={onClose} label="Team">
      <OHead onClose={onClose} icon={UsersIcon} eyebrow={`${p.code} · ${p.name}`} title="Project team" meta={<span className="small muted">One Project Director per project — assigning a new PD moves the previous one to Planner. Site Department members need their department.</span>} />
      <div className="ov-body">
        <div className="card" style={{ background: "var(--soft)" }}><b>Add a member</b>
          <div className="row mt-2"><div className="grow" style={{ minWidth: 220 }}><UserSelect users={users.data} value={add.user_id} exclude={(team || []).map((m) => m.user_id)} onChange={(v) => setAdd({ ...add, user_id: v })} /></div>
            <select className="select w-auto" value={add.role} onChange={(e) => setAdd({ ...add, role: e.target.value })}>{roles.map((r) => <option key={r} value={r}>{meta.roles[r]}</option>)}</select>
            {deptRole(add.role) && deptSel(add.department, (x) => setAdd({ ...add, department: x }), "Department")}
            <button className="btn primary" disabled={!add.user_id || (deptRole(add.role) && !add.department)} onClick={() => setRole(add.user_id, add.role, add.department)}>Add</button></div></div>
        {!team ? <Loading /> : <table className="dt"><thead><tr><th>Member</th><th>Role on {p.code}</th><th /></tr></thead><tbody>
          {team.map((m) => <tr key={m.user_id}><td><span className="row nowrap-row"><Avatar name={m.name} id={m.user_id} /><span><b>{m.name}</b><br /><span className="small muted">{m.job_title} · {m.email}</span></span></span></td>
            <td><span className="row nowrap-row" style={{ gap: 6 }}><select className="select" value={m.role} onChange={(e) => setRole(m.user_id, e.target.value, m.department)} aria-label={`Role of ${m.name}`}>{roles.map((r) => <option key={r} value={r}>{meta.roles[r]}</option>)}</select>
              {deptRole(m.role) && deptSel(m.department, (x) => setRole(m.user_id, m.role, x), `Department of ${m.name}`)}</span></td>
            <td><button className="iconbtn" aria-label={`Remove ${m.name}`} disabled={m.role === "PD"} title={m.role === "PD" ? "Assign another PD first" : "Remove"} onClick={() => setRm(m)}><Trash2 size={16} /></button></td></tr>)}
        </tbody></table>}
      </div>
    {rm && <Confirm title={`Remove ${rm.name} from ${p.code}?`} confirmLabel="Remove" text="They lose access to this project's pages, approvals and notifications. Their past actions stay in the audit trail." onClose={() => setRm(null)} onConfirm={() => remove(rm)} />}
    </Overlay>
  );
}
