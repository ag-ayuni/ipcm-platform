import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BellRing } from "lucide-react";
import { useEffect, useState } from "react";
import { api, errorText } from "../../api";
import { useToast } from "../../auth";
import { Field, FormSection, Loading } from "../../components/ui";
import { serverFieldErrors } from "../../validation";

const NUM = [["ni_confirm_hours", "No Issue classification by the PM (hours)", "From the PCM's confirmation request", 1, 720],
  ["la_confirm_hours", "Look-ahead confirmation by the PD (hours)", "From the PCM's confirmation request", 1, 720],
  ["not_ours_days", "Not Our Responsibility window (days)", "From the day the department receives a constraint", 0, 60],
  ["overdue_escalation_days", "Overdue escalation after (days)", "The Head of Department is notified this many days after the required date", 0, 60]];
const pick = (d) => ({ ...Object.fromEntries(NUM.map(([k]) => [k, d[k]])), ni_auto_confirm: d.ni_auto_confirm, reminder_days: (d.reminder_days || []).join(", ") });

/** Reference data → Workflow & reminders: the deadlines of the Roles & Responsibilities matrix. */
export default function WorkflowSettings() {
  const toast = useToast();
  const qc = useQueryClient();
  const { data, refetch } = useQuery({ queryKey: ["settings"], queryFn: () => api.get("/settings/").then((r) => r.data) });
  const [f, setF] = useState(null);
  const [errs, setErrs] = useState({});
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (data) setF(pick(data)); }, [data]);
  if (!f) return <Loading />;
  const base = pick(data);
  const dirty = Object.keys(f).some((k) => String(f[k]) !== String(base[k]));
  const set = (k, v) => { setF({ ...f, [k]: v }); if (errs[k]) setErrs(({ [k]: _, ...r }) => r); };
  const save = async () => {
    const e = {};
    for (const [k, l, , lo, hi] of NUM) { const v = Number(f[k]); if (f[k] === "" || !Number.isInteger(v) || v < lo || v > hi) e[k] = `${l} must be a whole number from ${lo} to ${hi}.`; }
    if (!/^\s*\d{1,2}(\s*,\s*\d{1,2}){0,5}\s*$/.test(String(f.reminder_days || ""))) e.reminder_days = "Enter one to six numbers of days from 0 to 90, e.g. 7, 1.";
    setErrs(e);
    if (Object.keys(e).length) return;
    setBusy(true);
    try { await api.put("/settings/", f); toast("The new deadlines apply to new requests and to the next check (every few minutes).", "ok", { title: "Workflow & reminders saved" }); refetch(); qc.invalidateQueries({ queryKey: ["meta"] }); }
    catch (x) { setErrs(serverFieldErrors(x)); toast(errorText(x), "bad", { title: "Not saved" }); } finally { setBusy(false); }
  };
  return (
    <FormSection icon={BellRing} title="Workflow & reminders" i={0} desc="Deadlines of the Roles & Responsibilities matrix. Notifications, reminders and escalations follow them.">
      <div className="form">
        {NUM.map(([k, l, h, lo, hi]) => <Field key={k} label={l} hint={h} htmlFor={`w_${k}`} error={errs[k]}>
          <input id={`w_${k}`} type="number" inputMode="numeric" className="input" min={lo} max={hi} value={f[k]} onChange={(e) => set(k, e.target.value)} /></Field>)}
        <Field label="Reminders before the required date (days)" hint="Comma-separated, e.g. 7, 1 — the smallest is the final reminder (also to the Focal Point)" htmlFor="w_reminder_days" error={errs.reminder_days}>
          <input id="w_reminder_days" className="input" value={f.reminder_days} onChange={(e) => set("reminder_days", e.target.value)} /></Field>
        <Field label="Automatic confirmation" full><label className="check"><input type="checkbox" checked={f.ni_auto_confirm} onChange={(e) => set("ni_auto_confirm", e.target.checked)} />No Issue activities the PM has not classified by the deadline are Confirmed automatically</label></Field>
      </div>
      <div className="row end mt-2">
        <button className="btn ghost" disabled={!dirty || busy} onClick={() => { setF(base); setErrs({}); }}>Discard changes</button>
        <button className="btn primary" disabled={!dirty || busy} onClick={save}>{busy ? "Saving…" : "Save"}</button>
      </div>
    </FormSection>
  );
}
