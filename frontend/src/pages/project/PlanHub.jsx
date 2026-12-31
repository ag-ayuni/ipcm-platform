import { useQuery } from "@tanstack/react-query";
import { BadgeCheck, CalendarClock, CalendarDays, GitBranch, Layers, ShieldCheck, Table2 } from "lucide-react";
import { lazy, Suspense } from "react";
import { Navigate, NavLink, useParams } from "react-router-dom";
import { api } from "../../api";
import { Loading } from "../../components/ui";
import { useProject, useScope } from "../../hooks";
import { fmM, mu, pct } from "../../utils";

const Summary = lazy(() => import("./Summary"));
const Cases = lazy(() => import("./Cases"));
const NoIssue = lazy(() => import("./NoIssue"));
const Register = lazy(() => import("./Register"));
const Cpm = lazy(() => import("./Cpm"));
const Versions = lazy(() => import("./Versions"));

/* Two pages instead of six, built for site use: one tap between views, the key figure of every view on its tab,
   and the page reopens on the view last used. Addresses: /p/:code/lookahead/:hz and /p/:code/schedule/:view. */
const LAST = (hub) => `ipcm.hub.${hub}`;
const remember = (hub, tab) => { try { sessionStorage.setItem(LAST(hub), tab); } catch { /* storage unavailable */ } };
const recall = (hub, fallback) => { try { return sessionStorage.getItem(LAST(hub)) || fallback; } catch { return fallback; } };

/** Same data as the Overview — cached, so switching tabs costs nothing. */
function useFigures() {
  const sc = useScope();
  const q = useQuery({ queryKey: ["portfolio", sc.code], enabled: sc.ready, staleTime: 60_000,
    queryFn: () => api.get("/portfolio/", { params: { project: sc.param } }).then((r) => r.data) });
  return q.data?.totals;
}

function Hub({ hub, title, desc, tabs, active }) {
  const { code } = useProject();
  remember(hub, active);
  const tab = tabs.find((t) => t.key === active);
  return (
    <div className="hub">
      <div className="hubhead"><div><h2 className="m-0">{title}</h2><p className="muted small m-0">{desc}</p></div></div>
      <nav className="hubtabs" role="tablist" aria-label={title}>
        {tabs.map(({ key, label, icon: I, figure, hint, tone }) => (
          <NavLink key={key} role="tab" aria-selected={key === active} to={`/p/${code}/${hub}/${key}`} className={`hubtab${key === active ? " on" : ""}`}>
            <span className="hi" aria-hidden="true"><I size={20} /></span>
            <span className="ht"><b>{label}</b><span className={`hf ${tone || ""}`}>{figure ?? <span className="muted">…</span>}</span>{hint && <span className="hh">{hint}</span>}</span>
          </NavLink>
        ))}
      </nav>
      <div className="hubbody" role="tabpanel" aria-label={tab?.label}><Suspense fallback={<Loading />}>{tab?.el}</Suspense></div>
    </div>
  );
}

/** Look-ahead: 4-week · 4-month · No Issue confirmation (readiness) · Uncontrolled acceptance (the outcome of uncontrolled works in the 4-month window). */
export function LookAhead({ fixed }) {
  const { hz: p } = useParams();
  const hz = fixed || p;
  const { code } = useProject();
  const t = useFigures();
  const n = (x) => (t ? x : null);
  const tabs = [
    { key: "4w", label: "4-week look-ahead", icon: CalendarDays, figure: n(`${fmM(t?.v4w)} ${mu()}`), hint: "Weekly — the work of the next 4 weeks", el: <Summary key="4w" /> },
    { key: "4m", label: "4-month look-ahead", icon: CalendarClock, figure: n(`${fmM(t?.v4m)} ${mu()} · ${pct(t?.uncontrolled_4m, t?.v4m)} uncontrolled`), tone: t?.uncontrolled_4m ? "warn" : "",
      hint: "Monthly — readiness and value", el: <Summary key="4m" /> },
    { key: "no-issue", label: "No Issue confirmation", icon: BadgeCheck,
      figure: n(`${(t?.no_issue_confirmed ?? 0).toLocaleString()} / ${(t?.no_issue ?? 0).toLocaleString()} confirmed · ${pct(t?.no_issue_confirmed, t?.no_issue)}`),
      tone: t?.no_issue > t?.no_issue_confirmed ? "warn" : "ok", hint: "PCM requests · PM classifies within 24 h · PCM / PD review", el: <NoIssue /> },
    { key: "acceptance", label: "Uncontrolled acceptance", icon: ShieldCheck, figure: n(`${(t?.cases_open ?? 0).toLocaleString()} open case${t?.cases_open === 1 ? "" : "s"}`), tone: t?.cases_open ? "warn" : "ok",
      hint: "VP → CEO → Board decisions", el: <Cases /> },
  ];
  if (!tabs.some((x) => x.key === hz)) return <Navigate to={`/p/${code}/lookahead/${tabs.some((x) => x.key === recall("lookahead", "")) ? recall("lookahead", "") : "4w"}`} replace />;
  return <Hub hub="lookahead" title="Look-ahead" desc="Plan the coming weeks and months, enter and confirm readiness, and follow the acceptance of uncontrolled works — all on one page." tabs={tabs} active={hz} />;
}

/** Master schedule: activities · critical path · versions & comparison. */
export function Schedule() {
  const { view } = useParams();
  const { all, code } = useProject();
  const t = useFigures();
  const n = (x) => (t ? x : null);
  const tabs = [
    { key: "activities", label: "Master schedule", icon: Table2, figure: "All activities", hint: "Dates, budget, progress · List or Gantt", el: <Register /> },
    { key: "critical-path", label: "Critical path", icon: GitBranch, figure: n(`${(t?.critical_acts ?? 0).toLocaleString()} critical to complete`), tone: t?.critical_acts ? "bad" : "ok",
      hint: "Activities that drive the finish date", el: <Cpm /> },
    ...(all ? [] : [{ key: "versions", label: "Versions & comparison", icon: Layers, figure: "Every imported version", hint: "Compare any two, see what changed", el: <Versions /> }]),
  ];
  if (!tabs.some((x) => x.key === view)) return <Navigate to={`/p/${code}/schedule/${tabs.some((x) => x.key === recall("schedule", "")) ? recall("schedule", "") : "activities"}`} replace />;
  return <Hub hub="schedule" title="Master schedule" desc="All activities, the critical path and every imported version — switch views without leaving the page." tabs={tabs} active={view} />;
}
