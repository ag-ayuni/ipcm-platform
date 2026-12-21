import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, ChevronsDownUp, ChevronsUpDown, Crosshair, Flag } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { api } from "../api";
import { fd, fmM, mu } from "../utils";
import { Empty, Loading, SchedTag, Spinner } from "./ui";

const DAY = 86400000;
const ROW = 32;
const LEFT = 380;
const ZOOMS = { month: { px: 4, label: "Month" }, quarter: { px: 1.5, label: "Quarter" }, year: { px: 0.55, label: "Year" } };
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const t = (iso) => (iso ? +new Date(iso + "T00:00:00Z") : null);
const PAGE = 200;

/** Gantt of the master schedule: work category → work package → activities, on one time scale. */
export default function Gantt({ project, params, onOpen, both }) {
  const pid = project.id;
  const roll = useQuery({ queryKey: ["gantt", pid, params], queryFn: () => api.get(`/projects/${pid}/activities/gantt/`, { params }).then((r) => r.data), placeholderData: (p) => p });
  const [zoom, setZoom] = useState(() => localStorage.getItem("ipcm.gantt.zoom") || "quarter");
  const [baseline, setBaseline] = useState(() => localStorage.getItem("ipcm.gantt.bl") === "1");
  const [openCat, setOpenCat] = useState(() => new Set());
  const [openPkg, setOpenPkg] = useState(() => new Set());
  const [tip, setTip] = useState(null);
  const scroller = useRef(null);
  useEffect(() => { try { localStorage.setItem("ipcm.gantt.zoom", zoom); localStorage.setItem("ipcm.gantt.bl", baseline ? "1" : "0"); } catch { /* storage unavailable */ } }, [zoom, baseline]);
  const d = roll.data;
  const px = ZOOMS[zoom].px;
  const range = useMemo(() => {
    if (!d?.total?.start) return null;
    const s = new Date(t(d.total.bl_start && baseline ? (d.total.bl_start < d.total.start ? d.total.bl_start : d.total.start) : d.total.start));
    const f = new Date(t(d.total.bl_finish && baseline ? (d.total.bl_finish > d.total.finish ? d.total.bl_finish : d.total.finish) : d.total.finish));
    const a = Date.UTC(s.getUTCFullYear(), s.getUTCMonth() - (zoom === "year" ? s.getUTCMonth() : zoom === "quarter" ? s.getUTCMonth() % 3 : 0), 1);
    const b = Date.UTC(f.getUTCFullYear(), f.getUTCMonth() + 1, 1);
    return { a, b, w: ((b - a) / DAY) * px };
  }, [d, px, zoom, baseline]);
  const x = (iso) => ((t(iso) - range.a) / DAY) * px;
  const scrollToday = () => { if (scroller.current && range && d?.today) scroller.current.scrollTo({ left: Math.max(0, x(d.today) - 300), behavior: "smooth" }); };
  useEffect(() => { if (range && d?.today) { const id = setTimeout(scrollToday, 50); return () => clearTimeout(id); } }, [!!range, zoom]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!d) return <Loading label="Loading the master schedule…" />;
  if (!d.total.n || !range) return <Empty title="No activity matches" icon={Flag} />;

  // header ticks
  const months = [], years = [];
  for (let m = new Date(range.a); +m < range.b; m = new Date(Date.UTC(m.getUTCFullYear(), m.getUTCMonth() + 1, 1))) months.push(+m);
  months.forEach((m) => { const y = new Date(m).getUTCFullYear(); if (!years.length || years[years.length - 1].y !== y) years.push({ y, from: m }); });
  const tick = (m) => { const dt = new Date(m); const mo = dt.getUTCMonth(); return zoom === "year" ? (mo % 3 === 0 ? `Q${mo / 3 + 1}` : null) : zoom === "quarter" ? MON[mo].slice(0, 3) : `${MON[mo]} ${String(dt.getUTCFullYear()).slice(2)}`; };
  const toggle = (set, setter, k) => { const n = new Set(set); n.has(k) ? n.delete(k) : n.add(k); setter(n); };
  const allOpen = d.groups.every((g) => openCat.has(g.name));
  const show = (e, content) => setTip({ x: e.clientX, y: e.clientY, content });

  return (
    <div className="gantt-wrap">
      <div className="gantt-bar">
        <div className="seg" role="radiogroup" aria-label="Zoom">{Object.entries(ZOOMS).map(([k, z]) => <button key={k} role="radio" aria-checked={zoom === k} className={zoom === k ? "on" : ""} onClick={() => setZoom(k)}>{z.label}</button>)}</div>
        <button className="btn sm" onClick={() => setOpenCat(allOpen ? new Set() : new Set(d.groups.map((g) => g.name)))}>{allOpen ? <ChevronsDownUp size={15} /> : <ChevronsUpDown size={15} />}{allOpen ? "Collapse all" : "Expand categories"}</button>
        <button className="btn sm" onClick={scrollToday}><Crosshair size={15} />Today</button>
        <label className="check"><input type="checkbox" checked={baseline} onChange={(e) => setBaseline(e.target.checked)} />Show baseline</label>
        <span className="gantt-legend">
          <span title="Category / package: earliest start to latest finish; the green part is the share of activities completed"><i className="lg-sum" />Group (green = completed)</span><span><i className="lg-ns" />Not Started</span><span><i className="lg-ip" />In Progress</span><span><i className="lg-done" />Completed</span>
          <span><i className="lg-crit" />Critical</span>{baseline && <span><i className="lg-bl" />Baseline</span>}<span><i className="lg-today" />Today</span>
        </span>
      </div>
      <div className="gantt-scroll" ref={scroller} onScroll={() => tip && setTip(null)}>
        <div className="gantt-grid" style={{ width: LEFT + range.w }}>
          <div className="gt-head" style={{ height: 50 }}>
            <div className="gt-left gt-hl">Work category · package · activity<span>{d.total.n.toLocaleString()} activities</span></div>
            <div className="gt-time" style={{ width: range.w }}>
              {years.map((y, i) => <div key={y.y} className="gt-year" style={{ left: ((y.from - range.a) / DAY) * px, width: (((years[i + 1]?.from || range.b) - y.from) / DAY) * px }}>{y.y}</div>)}
              {months.map((m) => { const lab = tick(m); return <div key={m} className={`gt-mon ${lab ? "" : "minor"}`} style={{ left: ((m - range.a) / DAY) * px }}>{lab}</div>; })}
            </div>
          </div>
          <div className="gt-body" style={{ backgroundSize: `${(30.44 * px)}px 100%` }}>
            <div className="gt-today" style={{ left: LEFT + x(d.today) }} title={`Today · ${fd(d.today)}`} />
            {months.map((m) => <div key={m} className={`gt-vline ${new Date(m).getUTCMonth() === 0 ? "yr" : ""}`} style={{ left: LEFT + ((m - range.a) / DAY) * px }} />)}
            {d.groups.map((g) => (
              <div key={g.name}>
                <SummaryRow level={0} g={g} open={openCat.has(g.name)} onToggle={() => toggle(openCat, setOpenCat, g.name)} x={x} baseline={baseline} show={show} hide={() => setTip(null)} />
                {openCat.has(g.name) && g.packages.map((p) => {
                  const k = `${g.name}|${p.name}`;
                  return <div key={k}>
                    <SummaryRow level={1} g={p} open={openPkg.has(k)} onToggle={() => toggle(openPkg, setOpenPkg, k)} x={x} baseline={baseline} show={show} hide={() => setTip(null)} />
                    {openPkg.has(k) && <PackageActivities pid={pid} params={{ ...params, wbs_major: g.key, wbs_sub: p.key }} n={p.n} x={x} baseline={baseline} onOpen={onOpen} show={show} hide={() => setTip(null)} both={both} />}
                  </div>;
                })}
              </div>
            ))}
          </div>
        </div>
      </div>
      {tip && createPortal(<div className="gt-tip" style={{ left: Math.min(tip.x + 14, window.innerWidth - 310), top: Math.min(tip.y + 14, window.innerHeight - 160) }}>{tip.content}</div>, document.body)}
    </div>
  );
}

function SummaryRow({ level, g, open, onToggle, x, baseline, show, hide }) {
  const has = g.start && g.finish;
  const pct = g.n ? Math.round((g.completed / g.n) * 100) : 0;
  const content = <><b>{g.name}</b><div>{fd(g.start)} → {fd(g.finish)}</div><div>{g.n.toLocaleString()} activities · {g.completed} completed · {g.in_progress} in progress</div>
    {g.critical > 0 && <div className="t-bad">{g.critical} critical to complete</div>}<div>{fmM(g.budget)} {mu()}</div>{baseline && g.bl_start && <div className="muted">Baseline {fd(g.bl_start)} → {fd(g.bl_finish)}</div>}</>;
  return (
    <div className={`gt-row sum l${level}`} style={{ height: ROW }}>
      <button className="gt-left gt-name" onClick={onToggle} aria-expanded={open} style={{ paddingLeft: 10 + level * 18 }}>
        {open ? <ChevronDown size={15} /> : <ChevronRight size={15} />}<span className="nm" title={g.name}>{g.name}</span>
        <span className="cnt">{g.n.toLocaleString()}{g.critical ? <em>{g.critical} crit</em> : null}</span>
      </button>
      {has && <div className="gt-track">
        {baseline && g.bl_start && <div className="gt-bl" style={{ left: x(g.bl_start), width: Math.max(2, x(g.bl_finish) - x(g.bl_start) + 1) }} />}
        <div className="gt-sum" style={{ left: x(g.start), width: Math.max(3, x(g.finish) - x(g.start) + 1) }} onMouseMove={(e) => show(e, content)} onMouseLeave={hide} onClick={onToggle}>
          <i style={{ width: `${pct}%` }} />
        </div>
      </div>}
    </div>
  );
}

function PackageActivities({ pid, params, n, x, baseline, onOpen, show, hide, both }) {
  const [pages, setPages] = useState(1);
  const q = useQuery({ queryKey: ["gantt-acts", pid, params, pages], placeholderData: (p) => p,
    queryFn: async () => { const out = []; for (let i = 1; i <= pages; i++) out.push(...(await api.get(`/projects/${pid}/activities/`, { params: { ...params, master: 1, ordering: "start", page_size: PAGE, page: i } })).data.results); return out; } });
  if (!q.data) return <div className="gt-row" style={{ height: ROW }}><div className="gt-left gt-name muted row" style={{ paddingLeft: 56, gap: 8 }}><Spinner size={14} />Loading activities…</div></div>;
  return <>
    {q.data.map((a) => {
      const s = a.start || a.finish, f = a.finish || a.start;
      const mile = s && f && s === f;
      const cls = a.critical && a.activity_status !== "Completed" ? "crit" : a.activity_status === "Completed" ? "done" : a.activity_status === "In Progress" ? "ip" : "ns";
      const content = <><b>{a.activity_id}</b> · {a.schedule === "ext" ? "External (Client)" : "Internal (Al-Ayuni)"}<div>{a.name}</div><div>{fd(a.start)}{a.start_actual ? " (A)" : ""} → {fd(a.finish)}{a.finish_actual ? " (A)" : ""}</div>
        <div>{a.activity_status} · Critical {a.critical_value ?? "–"}{a.critical ? " · critical" : ""}</div><div>{fmM(a.budget)} {mu()}</div>
        {baseline && a.bl_start && <div className="muted">Baseline {fd(a.bl_start)} → {fd(a.bl_finish)}{a.finish_var ? ` · ${a.finish_var > 0 ? "+" : ""}${a.finish_var} d` : ""}</div>}</>;
      return (
        <div key={a.id} className="gt-row gta" style={{ height: ROW }}>
          <button className="gt-left gt-name" onClick={() => onOpen(a.id, a.project_id)} style={{ paddingLeft: 56 }} title={`${a.activity_id} — ${a.name}`}>
            <span className="aid">{a.activity_id}<SchedTag s={a.schedule} /></span><span className="nm">{a.name}</span>
          </button>
          {s && <div className="gt-track">
            {baseline && a.bl_start && <div className="gt-bl" style={{ left: x(a.bl_start), width: Math.max(2, x(a.bl_finish || a.bl_start) - x(a.bl_start) + 1) }} />}
            {mile ? <div className={`gt-mile ${cls}`} style={{ left: x(s) - 6 }} onMouseMove={(e) => show(e, content)} onMouseLeave={hide} onClick={() => onOpen(a.id, a.project_id)} />
              : <div className={`gt-act ${cls}`} style={{ left: x(s), width: Math.max(3, x(f) - x(s) + 1) }} onMouseMove={(e) => show(e, content)} onMouseLeave={hide} onClick={() => onOpen(a.id, a.project_id)} />}
          </div>}
        </div>
      );
    })}
    {q.data.length < n && <div className="gt-row" style={{ height: ROW }}><div className="gt-left gt-name" style={{ paddingLeft: 56 }}>
      <button className="btn sm" onClick={() => setPages(pages + 1)} disabled={q.isFetching}>{q.isFetching ? <><Spinner size={14} />Loading…</> : `Show ${Math.min(PAGE, n - q.data.length)} more of ${n - q.data.length}`}</button></div></div>}
  </>;
}
