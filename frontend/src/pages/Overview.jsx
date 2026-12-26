import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api, download } from "../api";
import { BadgeCheck, CalendarClock, Download, Gavel, GitBranch, ShieldAlert } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { ReadinessBars } from "../components/Charts";
import { Card, Empty, Journey, Loading, Pill, ReadinessBar, SchedTag, Stat } from "../components/ui";
import { fmM, pct, mu, schedState } from "../utils";
import { useScope } from "../hooks";
import { ScopeNote } from "../components/ui";

export default function Overview() {
  const nav = useNavigate();
  const sc = useScope();
  const { data, isLoading } = useQuery({ queryKey: ["portfolio", sc.code], enabled: sc.ready, queryFn: () => api.get("/portfolio/", { params: { project: sc.param } }).then((r) => r.data) });
  if (isLoading || !data) return <Loading />;
  const P = sc.code;   // links open the same scope: one project or ALL
  const t = data.totals, ps = data.projects;
  if (!ps.length) return <Card><Empty title="You are not on any project team yet">Ask the system administrator to add you to a project.</Empty></Card>;
  const unc = t.uncontrolled_4m, cs = data.cases_by_step || {};
  const rows = ps.filter((p) => p.stats.v4m > 0).map((p) => ({ name: p.code, ...Object.fromEntries(Object.entries(p.stats.status_4m)) }));
  return (
    <>
      <div className="pagehead"><h2>{sc.all ? `${ps.length} project${ps.length > 1 ? "s" : ""}` : `${ps[0].code} · ${ps[0].name}`} <ScopeNote sc={sc} /></h2><span className="row">{ps.length > 1 && <Link className="btn" to="/p/ALL/lookahead/4m">All projects view</Link>}<button className="btn" onClick={() => download(`/reports/portfolio.xlsx${sc.param ? `?project=${encodeURIComponent(sc.param)}` : ""}`)}><Download />Portfolio Excel</button></span></div>
      <div className="stats">
        <Stat value={t.critical_acts} label="critical activities to complete" tone="bad" icon={GitBranch} to={`/p/${P}/schedule/critical-path`} />
        <Stat value={t.c_open} label={`open constraints · ${t.c_overdue} overdue`} tone="brand" icon={ShieldAlert} meter={t.c_open ? t.c_overdue / t.c_open : 0} to={`/p/${P}/constraints-management`} />
        <Stat value={`${fmM(t.v4m)} ${mu()}`} label={`next 4 months · ${pct(unc, t.v4m)} uncontrolled`} tone="brand" icon={CalendarClock} meter={t.v4m ? unc / t.v4m : 0} to={`/p/${P}/lookahead/4m`} />
        <Stat value={(cs.vp || 0) + (cs.ceo || 0) + (cs.board || 0) + (cs.cr || 0)} label="acceptance cases open" tone="warn" icon={Gavel} to="/inbox" />
        <Stat value={`${(t.no_issue_confirmed || 0).toLocaleString()} / ${(t.no_issue || 0).toLocaleString()}`} label={`No Issue activities confirmed · ${pct(t.no_issue_confirmed || 0, t.no_issue || 0)}`}
          tone={t.no_issue > t.no_issue_confirmed ? "warn" : "ok"} icon={BadgeCheck} meter={t.no_issue ? t.no_issue_confirmed / t.no_issue : 0} to={`/p/${P}/lookahead/no-issue?confirmation=not_confirmed`} />
      </div>
      <div className="split">
        <Card title="Next 4 months — budget by readiness">{rows.length ? <><ReadinessBars rows={rows} onPick={(code) => nav(`/p/${code}/lookahead/4m`)} /></> : <Empty title="No look-ahead imported yet" />}</Card>
        <Card title="Uncontrolled works acceptance — portfolio">
          <Journey current="vp" steps={[{ key: "pd", label: "PD submits", sub: "" }, { key: "vp", label: "VP PM", sub: `${cs.vp || 0} waiting` }, { key: "ceo", label: "CEO Infra", sub: `${cs.ceo || 0} waiting` }, { key: "board", label: "Board", sub: `${cs.board || 0} waiting` }, { key: "done", label: "Accepted", sub: `${cs.done || 0} cases` }]} />
          <p className="small muted">{cs.cr || 0} case(s) are back with a Project Director for cost reduction.</p>
          <Link className="btn" to="/inbox">Open my approvals</Link>
        </Card>
      </div>
      <Card title="Projects" flush>
        <div className="tablewrap mh-none">
          <table className="dt"><thead><tr><th>Project</th><th>Team</th><th className="num">4W ({mu()})</th><th className="num">4M ({mu()})</th><th style={{ width: 160 }}>4M readiness</th><th className="num">Uncontrolled</th><th>Acceptance</th><th className="num">Constraints open</th><th className="num">Overdue</th><th className="num">Critical</th><th className="num">No Issue confirmed</th><th className="num">Drawings approved</th><th className="num">PO placed</th></tr></thead>
            <tbody>{ps.map((p) => (
              <tr key={p.id}>
                <td><Link to={`/p/${p.code}`}><b>{p.code}</b></Link>{schedState(p).shows.map((k) => <SchedTag key={k} s={k} />)}<br /><span className="small muted">{p.name}</span></td>
                <td className="small team"><div title={p.pd[0]?.name}><span className="muted">PD</span> {p.pd[0]?.name || <Pill tone="bad">none</Pill>}</div>
                  <div title={p.pcm.map((x) => x.name).join(", ")}><span className="muted">PCM</span> {p.pcm[0]?.name || <Pill tone="bad">none</Pill>}{p.pcm.length > 1 && <span className="muted"> +{p.pcm.length - 1}</span>}</div></td>
                <td className="num">{fmM(p.stats.v4w)}</td><td className="num">{fmM(p.stats.v4m)}</td>
                <td><ReadinessBar status={p.stats.status_4m} total={p.stats.v4m} /></td>
                <td className="num">{pct(p.stats.uncontrolled_4m, p.stats.v4m)}</td>
                <td>{p.stats.cases_open ? <Pill tone="warn">{p.stats.cases_open} open</Pill> : null} {p.stats.cases_done ? <Pill tone="ok">{p.stats.cases_done} accepted</Pill> : null}</td>
                <td className="num"><Link to={`/p/${p.code}/constraints-management`}>{p.stats.c_open}</Link></td>
                <td className="num">{p.stats.c_overdue ? <Pill tone="bad">{p.stats.c_overdue}</Pill> : 0}</td>
                <td className="num"><Link to={`/p/${p.code}/schedule/critical-path`}>{p.stats.critical_acts}</Link></td>
                <td className="num nowrap" title={`${p.stats.no_issue_confirmed} of ${p.stats.no_issue} No Issue activities confirmed`}>{p.stats.no_issue ? <Link to={`/p/${p.code}/lookahead/no-issue`}>{p.stats.no_issue_confirmed.toLocaleString()} / {p.stats.no_issue.toLocaleString()}</Link> : <span className="muted">—</span>}</td>
                <td className="num">{pct(p.stats.eng_approved, p.stats.eng_total)}</td><td className="num">{pct(p.stats.proc_po, p.stats.proc_total)}</td>
              </tr>))}</tbody></table>
        </div>
      </Card>
    </>
  );
}
