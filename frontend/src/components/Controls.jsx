import { Flag } from "lucide-react";
import { C_STATUS, LIFECYCLE, PRIORITY_TONE, fd } from "../utils";
import { Journey, Pill } from "./ui";

export const CStatus = ({ s }) => { const [l, t] = C_STATUS[s] || [s, ""]; return <Pill tone={t}>{l}</Pill>; };
export const Priority = ({ p, critical }) => <span className="row nowrap-row gap-1"><Pill tone={PRIORITY_TONE[p]}>{p}</Pill>{critical && <span title="Threatens critical-path work or a milestone" className="t-bad"><Flag size={14} /></span>}</span>;
export const Due = ({ c }) => (
  <span className="nowrap">{fd(c.required_by) || <span className="muted">not set</span>}
    {c.overdue ? <><br /><Pill tone="bad">{c.days_overdue} d overdue</Pill></> : c.forecast_late ? <><br /><Pill tone="warn">forecast late</Pill></> : null}</span>
);
/** Identify → Register → Assign → Close */
export const Lifecycle = ({ stage, counts }) => {
  const steps = counts ? LIFECYCLE.map((s) => ({ ...s, sub: `${counts[s.key] ?? 0} constraint${counts[s.key] === 1 ? "" : "s"}` })) : LIFECYCLE;
  return <Journey steps={steps} current={counts ? "done" : stage === "done" ? "done" : stage} />;
};
