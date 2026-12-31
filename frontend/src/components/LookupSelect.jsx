import { useState } from "react";
import { useAuth } from "../auth";
import { useMeta } from "../hooks";

/** Dropdown fed by the shared lookup list; "+ Add new value" appears only when settings and role allow it. */
export default function LookupSelect({ list, value, onChange, perms, disabled, id, placeholder = "— empty —", noAdd = false }) {
  const { data: meta } = useMeta();
  const { user } = useAuth();
  const [adding, setAdding] = useState(false);
  const vals = (meta?.lookups?.[list]?.values || []).map((v) => v.value);
  if (value && !vals.includes(value)) vals.push(value);
  // the Responsible department list is kept by administrators (Lookups) — departments drive roles, reminders and requests
  const canAdd = !noAdd && list !== "action_by" && (user?.is_admin || (meta?.settings?.allow_team_add_values && (perms || []).includes("add_lookup_values")));
  if (adding) {
    return <input id={id} className="input" autoFocus placeholder="Type the new value, then press Enter"
      onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); onChange(e.currentTarget.value.trim()); setAdding(false); } if (e.key === "Escape") setAdding(false); }}
      onBlur={(e) => { if (e.target.value.trim()) onChange(e.target.value.trim()); setAdding(false); }} />;
  }
  return (
    <select id={id} className="select" value={value || ""} disabled={disabled} onChange={(e) => e.target.value === "__new" ? setAdding(true) : onChange(e.target.value)}>
      <option value="">{placeholder}</option>
      {vals.map((v) => <option key={v} value={v}>{v}</option>)}
      {canAdd && <option value="__new">+ Add new value…</option>}
    </select>
  );
}
