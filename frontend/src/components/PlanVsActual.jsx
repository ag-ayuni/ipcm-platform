/**
 * Actual vs planned — what an earlier look-ahead planned to start and finish before the next file's data date,
 * against what the next file reports (activity status In Progress / Completed, or an actual “A” date).
 * Activities the next file no longer lists are shown apart: their progress is not known.
 */
import { CalendarCheck2, CalendarClock, CalendarX2, FastForward, Flag } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Card, Pill, Stat, StatusDot } from "./ui";
import { fd, fmM, mu } from "../utils";

const pct = (x) => (x == null ? "—" : `${x}%`);
const tone = (x) => (x == null ? "" : x >= 80 ? "ok" : x >= 50 ? "warn" : "bad");

function Bar({ r, label }) {
  const tot = r.planned || 1;
  const seg = [["done", "var(--ok)", label[0]], ["not_done", "var(--bad)", label[1]], ["not_listed", "var(--line)", "not in the later file"]];
  return (
    <div className="pva-bar" role="img" aria-label={seg.map(([k, , l]) => `${r[k]} ${l}`).join(", ")}>
      {seg.map(([k, c, l]) => r[k] ? <i key={k} style={{ width: `${(100 * r[k]) / tot}%`, background: c }} title={`${r[k]} ${l} · ${fmM(r[`${k}_value`])} ${mu()}`} /> : null)}
    </div>
  );
}

function Block({ r, title, icon: Icon, words }) {
  return (
    <div className="pva-block">
      <div className="pva-head"><Icon size={16} /><b>{title}</b><span className={`pva-rate t-${tone(r.rate)}`}>{pct(r.rate)}</span></div>
      {r.planned ? <>
        <div className="small muted">{r.done} of {r.planned - r.not_listed} {words[0]} · value {fmM(r.done_value)} of {fmM(r.planned_value - r.not_listed_value)} {mu()} ({pct(r.value_rate)})</div>
        <Bar r={r} label={[words[1], words[2]]} />
        <div className="pva-legend small">
          <span><i style={{ background: "var(--ok)" }} />{r.done} {words[1]}</span>
          <span><i style={{ background: "var(--bad)" }} />{r.not_done} {words[2]}</span>
          {r.not_listed > 0 && <span><i style={{ background: "var(--line)" }} />{r.not_listed} not in the later file</span>}
        </div>
      </> : <div className="small muted">Nothing was planned in this period.</div>}
    </div>
  );
}

/** compact: the summary pages (top of the late list only); full: the version comparison. */
export default function PlanVsActual({ d, project, compact }) {
  const [n, setN] = useState(compact ? 10 : 50);
  const [what, setWhat] = useState("start");
  if (!d) return null;
  const late = d.late.filter((x) => x.what === what);
  return (
    <Card title="Actual vs planned" actions={<span className="small muted">{d.from.label} <span aria-hidden>→</span> {d.to.label}</span>}>
      <p className="small muted mt-0">
        Planned in <b>{d.from.label}</b> for {fd(d.period_from)} – {fd(d.period_to)} ({d.days} days, up to the next data date), against what <b>{d.to.label}</b> reports.
        Started = In Progress or Completed (or an actual start); finished = Completed (or an actual finish). Rates leave out activities the later file no longer lists.
      </p>
      <div className="pva-grid">
        <Block r={d.start} title="Planned starts" icon={CalendarCheck2} words={["started", "started", "not started"]} />
        <Block r={d.finish} title="Planned finishes" icon={CalendarClock} words={["finished", "finished", "not finished"]} />
      </div>
      <div className="stats mt-2">
        <Stat value={d.start.not_done + d.finish.not_done} label="planned starts / finishes not achieved" tone={d.start.not_done + d.finish.not_done ? "bad" : "ok"} icon={CalendarX2} />
        <Stat value={d.ahead} label={`started ahead of plan · ${fmM(d.ahead_value)} ${mu()}`} tone="ok" icon={FastForward} />
      </div>
      {d.by_readiness.length > 0 && <>
        <h4 className="mb-1">Planned starts by readiness at planning</h4>
        <div className="tablewrap mh-none"><table className="dt">
          <thead><tr><th>Readiness in {d.from.label}</th><th className="num">Planned</th><th className="num">Started</th><th className="num">Not started</th><th className="num">Not in the later file</th><th className="num">Started %</th></tr></thead>
          <tbody>{d.by_readiness.map((r) => <tr key={r.readiness}><td><StatusDot status={r.readiness === "Not set" ? "" : r.readiness} /></td><td className="num">{r.planned}</td>
            <td className="num t-ok">{r.done}</td><td className="num t-bad">{r.not_done}</td><td className="num muted">{r.not_listed}</td><td className="num"><b>{pct(r.rate)}</b></td></tr>)}</tbody>
        </table></div>
      </>}
      {d.late_total > 0 && <>
        <div className="row mt-3" style={{ justifyContent: "space-between" }}>
          <h4 className="m-0">Planned but not achieved</h4>
          <span className="seg" role="group" aria-label="Starts or finishes">
            {[["start", "Starts"], ["finish", "Finishes"]].map(([k, l]) => <button key={k} className={what === k ? "on" : ""} aria-pressed={what === k} onClick={() => setWhat(k)}>{l} ({d.late.filter((x) => x.what === k).length})</button>)}
          </span>
        </div>
        {late.length ? <div className="tablewrap mh-none"><table className="dt">
          <thead><tr><th>Activity</th><th>Planned {what}</th><th>{what === "start" ? "Start" : "Finish"} now</th><th className="num">Slip (days)</th><th>Readiness when planned</th><th className="num">Value ({mu()})</th></tr></thead>
          <tbody>{late.slice(0, n).map((x) => <tr key={x.activity_id + x.what}>
            <td className="wrapcell"><Link to={`/p/${project.code}/schedule/activities?q=${encodeURIComponent(x.activity_id)}`}><b>{x.activity_id}</b></Link>{x.critical && <> <Pill tone="bad"><Flag size={11} /> critical</Pill></>}<br /><span className="small muted">{x.name}</span></td>
            <td>{fd(x.planned)}</td><td>{x.now ? fd(x.now) : "—"}</td><td className={`num ${x.slip > 0 ? "t-bad" : ""}`}>{x.slip == null ? "—" : x.slip > 0 ? `+${x.slip}` : x.slip}</td>
            <td><StatusDot status={x.readiness} />{x.remarks && <div className="small muted clamp2" title={x.remarks}>{x.remarks}</div>}</td><td className="num">{fmM(x.budget)}</td></tr>)}</tbody>
        </table></div> : <p className="small muted">None.</p>}
        {late.length > n && <div className="pager"><button className="btn sm" onClick={() => setN(n + 200)}>Show more ({late.length - n} more)</button></div>}
        {d.late_total > d.late.length && <p className="small muted">The first {d.late.length.toLocaleString()} of {d.late_total.toLocaleString()} are listed{compact ? " — compare the two versions for all of them" : ""}.</p>}
      </>}
    </Card>
  );
}
