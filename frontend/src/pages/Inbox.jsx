import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { Card, Empty, Journey, Loading, RiskPill, ScopeNote } from "../components/ui";
import { ago, fd, fdt, fmM, mu } from "../utils";
import { PLAN, useScope } from "../hooks";
import { CStatus, Due, Priority } from "../components/Controls";

const Row = ({ to, children }) => <Link to={to} className="pop-item mb-2" style={{ borderRadius: 10, border: "1px solid var(--line)" }}>{children}</Link>;

export default function Inbox() {
  const { user } = useAuth();
  const plan = PLAN["4m"];   // where readiness approvals are done
  const sc = useScope();
  const { data, isLoading } = useQuery({ queryKey: ["inbox", sc.code], enabled: sc.ready, queryFn: () => api.get("/inbox/", { params: { project: sc.param } }).then((r) => r.data) });
  if (isLoading || !data) return <Loading />;
  const d = data;
  const nothing = !d.total && !d.not_escalated.length && !d.drafts.length && !d.no_issue?.length && !d.department?.length && !d.no_department?.length && !d.my_tasks?.length && !d.tasks_attention?.length;
  return (
    <>
      <div className="pagehead"><h2>{d.total ? `${d.total} item${d.total > 1 ? "s need" : " needs"} your action` : "Nothing waiting on you"}</h2><ScopeNote sc={sc} /></div>
      {nothing && <Card><Empty title="All clear">You have no approvals, decisions or returned items.</Empty></Card>}
      {d.escalated.length > 0 && <Card title={`Constraints escalated to you (${d.escalated.length})`}>
        {d.escalated.map((c) => <Row key={c.id} to={`/p/${c.project.code}/constraints-management?c=${c.id}`}><span className="grow"><b>{c.project.code} · {c.number}</b> — {c.title}<br /><span className="small muted">{c.owner_party} · required {fd(c.required_by)}{c.overdue ? ` · ${c.days_overdue} days overdue` : ""}</span></span><Priority p={c.priority} critical={c.critical} /></Row>)}
      </Card>}
      {d.my_constraints.length > 0 && <Card title={`Constraints you own (${d.my_constraints.length})`}>
        {d.my_constraints.map((c) => <Row key={c.id} to={`/p/${c.project.code}/constraints-management?c=${c.id}`}><span className="grow"><b>{c.project.code} · {c.number}</b> — {c.title}<br /><span className="small muted">Resolve with evidence before the required date</span></span><Due c={c} /><CStatus s={c.status} /></Row>)}
      </Card>}
      {d.decisions.length > 0 && <Card title={`Uncontrolled-works cases awaiting your decision (${d.decisions.length})`}>
        {d.decisions.map((c) => <Row key={c.id} to={`/p/${c.project}/lookahead/acceptance/${c.id}`}><span className="grow"><b>{c.project} · {c.number}</b> — {c.party} · {c.horizon}<br /><span className="small muted">{fmM(c.value)} {mu()} · waiting {ago(c.since)}</span></span><RiskPill risk={c.risk} /></Row>)}
      </Card>}
      {d.cost_reduction.length > 0 && <Card title="Cost reduction requested — your plan is needed">
        {d.cost_reduction.map((c) => <Row key={c.id} to={`/p/${c.project}/lookahead/acceptance/${c.id}`}><span className="grow"><b>{c.project} · {c.number}</b> — {c.party}<br /><span className="small muted">{fmM(c.value)} {mu()} · since {ago(c.since)}</span></span><RiskPill risk={c.risk} /></Row>)}
      </Card>}
      {d.register.length > 0 && <Card title="Readiness changes awaiting your approval">
        {d.register.map((x) => <Row key={x.project} to={`/p/${x.project}/${plan}?approval=submitted`}><span className="grow"><b>{x.project}</b> — {x.count} activit{x.count > 1 ? "ies" : "y"} submitted by the PCM</span><span className="btn sm primary">Review</span></Row>)}
      </Card>}
      {d.my_tasks?.length > 0 && <Card title={`My tasks (${d.my_tasks.length})`}>
        {d.my_tasks.map((x) => <Row key={`${x.kind}${x.number}`} to={`/p/${x.project}/task-register?t=${x.id}`}><span className="grow"><b>{x.project} · {x.kind === "subtask" ? "Subtask " : ""}{x.number}</b> — {x.title}<br /><span className="small muted">{x.constraint} · {x.progress}% done · due {fd(x.due)}{x.overdue && <> · <span className="t-bad">overdue</span></>}</span></span><span className="btn sm primary">Update</span></Row>)}
      </Card>}
      {d.tasks_attention?.length > 0 && <Card title="Your department's tasks">
        {d.tasks_attention.map((x) => <Row key={x.project} to={x.no_task ? `/p/${x.project}/constraints-management?owner_party=${encodeURIComponent(x.department)}` : `/p/${x.project}/task-register${x.overdue ? "?overdue=1" : "?assignee=none"}`}><span className="grow"><b>{x.project} · {x.department}</b> — {[x.no_task && `${x.no_task} open constraint${x.no_task > 1 ? "s" : ""} without a task`, x.unassigned && `${x.unassigned} not assigned`].filter(Boolean).join(" · ")}{x.overdue ? <> · <span className="t-bad">{x.overdue} overdue</span></> : ""}</span><span className="btn sm">{x.no_task ? "Create tasks" : "Open"}</span></Row>)}
      </Card>}
      {d.lookahead?.length > 0 && <Card title="Look-ahead confirmation requests">
        {d.lookahead.map((x) => <Row key={x.project} to={`/p/${x.project}/lookahead/no-issue`}><span className="grow"><b>{x.project}</b> — confirm the look-ahead by {fdt(x.due)}{x.overdue && <> · <span className="t-bad">overdue</span></>}</span><span className="btn sm ok">Confirm</span></Row>)}
      </Card>}
      {d.no_issue?.length > 0 && <Card title="No Issue activities waiting for your classification">
        {d.no_issue.map((x) => <Row key={x.project} to={`/p/${x.project}/lookahead/no-issue?confirmation=pending`}><span className="grow"><b>{x.project}</b> — {x.count.toLocaleString()} activit{x.count > 1 ? "ies" : "y"} awaiting you · classify by {fdt(x.due)}, then they are Confirmed automatically</span><span className="btn sm ok">Classify</span></Row>)}
      </Card>}
      {d.ni_review?.length > 0 && <Card title="Not Confirmed by the Project Manager — your review">
        {d.ni_review.map((x) => <Row key={x.project} to={`/p/${x.project}/lookahead/no-issue?confirmation=not_confirmed`}><span className="grow"><b>{x.project}</b> — {x.count.toLocaleString()} activit{x.count > 1 ? "ies" : "y"}: return for confirmation or classify as a constraint</span><span className="btn sm">Review</span></Row>)}
      </Card>}
      {d.requests?.length > 0 && <Card title={`Department requests waiting for your decision (${d.requests.length})`}>
        {d.requests.map((x) => <Row key={x.id} to={`/p/${x.project}/constraints-management?c=${x.id}`}><span className="grow"><b>{x.project} · {x.number}</b> — {x.title}<br /><span className="small muted">{x.kind_label} from {x.department} · {fdt(x.at)}</span></span><span className="btn sm primary">Decide</span></Row>)}
      </Card>}
      {d.department?.length > 0 && <Card title={`Open constraints of your department — ${d.department[0].department}`}>
        {d.department.map((x) => <Row key={x.project} to={`/p/${x.project}/constraints-management?owner_party=${encodeURIComponent(x.department)}`}><span className="grow"><b>{x.project}</b> — {x.count.toLocaleString()} open{x.overdue ? <> · <span className="t-bad">{x.overdue} overdue</span></> : ""}{x.due_7 ? <> · <span className="t-warn">{x.due_7} due within 7 days</span></> : ""}</span><span className="btn sm">Open</span></Row>)}
      </Card>}
      {d.no_department?.length > 0 && <Card title="Open constraints without a department">
        {d.no_department.map((x) => <Row key={x.project} to={`/p/${x.project}/constraints-management?owner_party=Not%20assigned`}><span className="grow"><b>{x.project}</b> — {x.count.toLocaleString()} constraint{x.count > 1 ? "s" : ""}: assign the responsible department so it receives reminders and requests</span><span className="btn sm">Assign</span></Row>)}
      </Card>}
      {d.not_escalated.length > 0 && <Card title="Approved uncontrolled works not yet submitted for acceptance">
        {d.not_escalated.map((x) => <Row key={x.project} to={`/p/${x.project}/lookahead/acceptance`}><span className="grow"><b>{x.project}</b> — {x.count} activities · {fmM(x.value)} {mu()} (4-months value)</span><span className="btn sm">Submit cases</span></Row>)}
      </Card>}
      {d.returned.length > 0 && <Card title="Returned to you by the PD">
        {d.returned.map((x) => <Row key={x.project} to={`/p/${x.project}/${plan}?approval=returned`}><span className="grow"><b>{x.project}</b> — {x.count} activit{x.count > 1 ? "ies" : "y"} with the PD's reason</span><span className="btn sm danger">Fix</span></Row>)}
      </Card>}
      {d.drafts.length > 0 && <Card title="Your drafts not yet submitted">
        {d.drafts.map((x) => <Row key={x.project} to={`/p/${x.project}/${plan}?approval=draft`}><span className="grow"><b>{x.project}</b> — {x.count} draft{x.count > 1 ? "s" : ""}</span><span className="btn sm">Open</span></Row>)}
      </Card>}
      {!user.global_role && !user.memberships.length && <p className="muted">You have no project role yet.</p>}
    </>
  );
}
