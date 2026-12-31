import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Network } from "lucide-react";
import { useEffect, useState } from "react";
import { api, errorText } from "../../api";
import { useToast } from "../../auth";
import { Confirm, FormSection, Loading, Pill } from "../../components/ui";

/** System settings → Constraint departments: which department each look-ahead constraint column goes to. */
export default function DepartmentMap() {
  const toast = useToast();
  const qc = useQueryClient();
  const { data, refetch } = useQuery({ queryKey: ["department-map"], queryFn: () => api.get("/settings/departments/").then((r) => r.data) });
  const [m, setM] = useState(null);
  const [ask, setAsk] = useState(false);
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (data) setM(Object.fromEntries(data.columns.map((c) => [c.key, c.department]))); }, [data]);
  if (!data || !m) return <Loading />;
  const changed = data.columns.filter((c) => m[c.key] !== c.department);
  const moving = changed.reduce((n, c) => n + c.open_with_department, 0);
  const save = async (apply_open) => {
    setBusy(true);
    try {
      const r = await api.put("/settings/departments/", { map: m, apply_open });
      toast(`${changed.length} constraint column${changed.length > 1 ? "s" : ""} now go to the new department${r.data.moved ? ` — ${r.data.moved} open constraint${r.data.moved > 1 ? "s" : ""} moved and the departments notified` : "; open constraints stay where they are"}.`, "ok", { title: "Constraint departments saved" });
      setAsk(false); refetch(); ["management", "constraints", "inbox", "portfolio"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
    } catch (e) { toast(errorText(e), "bad", { title: "Not saved" }); } finally { setBusy(false); }
  };
  return (
    <FormSection icon={Network} title="Constraint departments" i={0}
      desc="Each constraint column of the look-ahead goes to one responsible department — the Site Department that clears it, its Focal Point and Head of Department. The default is the department the column header names."
      aside={<span className="small muted">{data.unassigned_open ? <Pill tone="warn" title="Open constraints without a responsible department">{data.unassigned_open} unassigned</Pill> : "All assigned"}</span>}>
      <div className="tablewrap mh-none"><table className="dt">
        <thead><tr><th>Constraint column</th><th>Responsible department</th><th className="num">Open constraints</th></tr></thead>
        <tbody>{data.columns.map((c) => <tr key={c.key}>
          <td><b>{c.label}</b>{m[c.key] !== c.default && <><br /><span className="small muted">Default: {c.default}</span></>}</td>
          <td><select className="select w-auto" aria-label={`Department for ${c.label}`} value={m[c.key]} onChange={(e) => setM({ ...m, [c.key]: e.target.value })}>
            {[...new Set([m[c.key], ...data.departments.map((d) => d.name)])].map((d) => <option key={d}>{d}</option>)}</select>
            {m[c.key] !== c.department && <Pill tone="warn">changed</Pill>}</td>
          <td className="num">{c.open}</td>
        </tr>)}</tbody></table></div>
      <p className="small muted">Departments are managed in the <b>Departments</b> tab. Open constraints per department: {data.departments.map((d) => `${d.name} ${d.open}`).join(" · ")}.</p>
      <div className="row end">
        <button className="btn ghost" disabled={!changed.length || busy} onClick={() => setM(Object.fromEntries(data.columns.map((c) => [c.key, c.department])))}>Discard changes</button>
        <button className="btn primary" disabled={!changed.length || busy} onClick={() => (moving ? setAsk(true) : save(false))}>Save departments</button>
      </div>
      {ask && <Confirm tone="primary" icon={Network} title="Move the open constraints too?" confirmLabel="Save and move them"
        text={`${moving} open constraint${moving > 1 ? "s are" : " is"} still with the former department. Move ${moving > 1 ? "them" : "it"} to the new one (the new department is notified and gets three days for Not Our Responsibility), or keep ${moving > 1 ? "them" : "it"} and apply the change to new constraints only.`}
        onClose={() => setAsk(false)} onConfirm={() => save(true)}>
        <button className="btn" disabled={busy} onClick={() => save(false)}>Save, keep them with the former department</button>
      </Confirm>}
    </FormSection>
  );
}
