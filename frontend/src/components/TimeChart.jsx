import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, ChevronsDownUp, ChevronsUpDown, Crosshair, Flag, GanttChartSquare, List } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { api } from "../api";
import { fd } from "../utils";
import { Empty, Loading, Refreshing } from "./ui";

const DAY = 86400000;
const ROW = 32;
const ZOOMS = { month: { px: 4, label: "Month" }, quarter: { px: 1.5, label: "Quarter" }, year: { px: 0.55, label: "Year" } };
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const t = (iso) => (iso ? +new Date(String(iso).slice(0, 10) + "T00:00:00Z") : null);
const todayIso = () => new Date().toISOString().slice(0, 10);

/** List / Gantt switch, kept in the page address under `view`. */
export function ViewSwitch({ value, onChange }) {
  const g = value === "gantt";
  return (
    <div className="seg viewseg" role="radiogroup" aria-label="View">
      <button type="button" role="radio" aria-checked={!g} className={!g ? "on" : ""} onClick={() => onChange("")}><List size={15} />List</button>
      <button type="button" role="radio" aria-checked={g} className={g ? "on" : ""} onClick={() => onChange("gantt")}><GanttChartSquare size={15} />Gantt</button>
    </div>
  );
}

/** Every row of a paginated list (up to `cap`), for the time chart. */
export function useAllRows(key, url, params, enabled, cap = 3000) {
  const [progress, setProgress] = useState(null);   // { done, total } while pages are loading
  const q = useQuery({
    queryKey: ["allrows", key, url, params], enabled, placeholderData: (p) => p,
    queryFn: async () => {
      const out = []; let page = 1, count = 0;
      setProgress(null);
      do {
        const r = (await api.get(url, { params: { ...params, page, page_size: 500 } })).data;
        out.push(...r.results); count = r.count; page += 1;
        setProgress({ done: out.length, total: Math.min(count, cap) });
        if (!r.results.length) break;
      } while (out.length < count && out.length < cap);
      setProgress(null);
      return { rows: out, count };
    },
  });
  return { ...q, progress };
}

/**
 * Gantt of any list. `item(r)` → { key, id, name, tag, start, finish, cls, actual:[s,f], bl:[s,f], marks:[{date, cls, title}], tip }.
 * `groupBy(r)` → [level-1 name, level-2 name?] groups rows under collapsible summary bars.
 */
export default function TimeChart({ rows, count, loading, progress, item, groupBy, onOpen, legend = [], title = "Activity", storeKey = "gantt", emptyTitle = "Nothing to show" }) {
  const [zoom, setZoom] = useState(() => { try { return localStorage.getItem(`ipcm.${storeKey}.zoom`) || "quarter"; } catch { return "quarter"; } });
  const [baseline, setBaseline] = useState(false);
  const [closed, setClosed] = useState(() => new Set());
  const [tip, setTip] = useState(null);
  const scroller = useRef(null);
  useEffect(() => { try { localStorage.setItem(`ipcm.${storeKey}.zoom`, zoom); } catch { /* storage unavailable */ } }, [zoom, storeKey]);
  const items = useMemo(() => (rows || []).map((r) => ({ r, ...item(r) })).filter((x) => x.start || x.finish), [rows, item]);
  const hasBl = items.some((x) => x.bl?.[0]);
  const hasActual = items.some((x) => x.actual?.[0]);
  // groups (two levels at most)
  const tree = useMemo(() => {
    if (!groupBy) return null;
    const g = new Map();
    items.forEach((x) => {
      const [a, b] = groupBy(x.r);
      if (!g.has(a)) g.set(a, { name: a, items: [], subs: new Map() });
      const ga = g.get(a); ga.items.push(x);
      if (b != null) { if (!ga.subs.has(b)) ga.subs.set(b, { name: b, items: [] }); ga.subs.get(b).items.push(x); }
    });
    return [...g.values()];
  }, [items, groupBy]);
  useEffect(() => { if (tree && items.length > 250) setClosed(new Set(tree.map((g) => g.name))); else setClosed(new Set()); }, [tree, items.length]);
  const span = (list) => {
    let s = null, f = null;
    list.forEach((x) => { const a = x.start || x.finish, b = x.finish || x.start; if (a && (!s || a < s)) s = a; if (b && (!f || b > f)) f = b;
      if (baseline && x.bl?.[0]) { if (x.bl[0] < s) s = x.bl[0]; if ((x.bl[1] || x.bl[0]) > f) f = x.bl[1] || x.bl[0]; }
      (x.marks || []).forEach((m) => { if (m.date && m.date < s) s = m.date; if (m.date && m.date > f) f = m.date; });
      if (x.actual?.[1] && x.actual[1] > f) f = x.actual[1]; });
    return [s, f];
  };
  const px = ZOOMS[zoom].px;
  const range = useMemo(() => {
    if (!items.length) return null;
    const [s0, f0] = span(items);
    const s = new Date(t(s0)), f = new Date(t(f0 > todayIso() ? f0 : f0));
    const a = Date.UTC(s.getUTCFullYear(), s.getUTCMonth() - (zoom === "year" ? s.getUTCMonth() : zoom === "quarter" ? s.getUTCMonth() % 3 : 0), 1);
    const b = Date.UTC(f.getUTCFullYear(), f.getUTCMonth() + 1, 1);
    return { a, b, w: ((b - a) / DAY) * px };
  }, [items, px, zoom, baseline]); // eslint-disable-line react-hooks/exhaustive-deps
  const x = (iso) => ((t(iso) - range.a) / DAY) * px;
  const today = todayIso();
  const todayIn = range && t(today) >= range.a && t(today) <= range.b;
  const scrollToday = () => { if (scroller.current && range && todayIn) scroller.current.scrollTo({ left: Math.max(0, x(today) - 300), behavior: "smooth" }); };
  useEffect(() => { if (range) { const id = setTimeout(scrollToday, 60); return () => clearTimeout(id); } }, [!!range, zoom]); // eslint-disable-line react-hooks/exhaustive-deps
  if (loading && !rows) return <Loading label="Loading the Gantt chart…" progress={progress} />;
  if (!items.length) return <Empty title={emptyTitle} icon={Flag} />;
  const months = [], years = [];
  for (let m = new Date(range.a); +m < range.b; m = new Date(Date.UTC(m.getUTCFullYear(), m.getUTCMonth() + 1, 1))) months.push(+m);
  months.forEach((m) => { const y = new Date(m).getUTCFullYear(); if (!years.length || years[years.length - 1].y !== y) years.push({ y, from: m }); });
  const tick = (m) => { const dt = new Date(m), mo = dt.getUTCMonth(); return zoom === "year" ? (mo % 3 === 0 ? `Q${mo / 3 + 1}` : null) : zoom === "quarter" ? MON[mo] : `${MON[mo]} ${String(dt.getUTCFullYear()).slice(2)}`; };
  const show = (e, content) => setTip({ x: e.clientX, y: e.clientY, content });
  const hide = () => setTip(null);
  const toggle = (k) => { const n = new Set(closed); n.has(k) ? n.delete(k) : n.add(k); setClosed(n); };
  const allOpen = tree && closed.size === 0;

  const Sum = ({ k, name, list, level }) => {
    const [s, f] = span(list);
    const open = !closed.has(k);
    return (
      <div className={`gt-row sum l${level}`} style={{ height: ROW }}>
        <button className="gt-left gt-name" onClick={() => toggle(k)} aria-expanded={open} style={{ paddingLeft: 10 + level * 18 }}>
          {open ? <ChevronDown size={15} /> : <ChevronRight size={15} />}<span className="nm" title={name}>{name}</span><span className="cnt">{list.length.toLocaleString()}</span>
        </button>
        {s && <div className="gt-track"><div className="gt-sum" style={{ left: x(s), width: Math.max(3, x(f) - x(s) + 1) }} onClick={() => toggle(k)}
          onMouseMove={(e) => show(e, <><b>{name}</b><div>{fd(s)} → {fd(f)}</div><div>{list.length.toLocaleString()} rows</div></>)} onMouseLeave={hide} /></div>}
      </div>
    );
  };
  const Row = ({ it, level }) => {
    const s = it.start || it.finish, f = it.finish || it.start;
    return (
      <div className="gt-row gta" style={{ height: ROW }}>
        <button className="gt-left gt-name" onClick={() => onOpen?.(it.r)} style={{ paddingLeft: 20 + level * 18 }} title={`${it.id} — ${it.name || ""}`}>
          <span className="aid">{it.id}{it.tag}</span><span className="nm">{it.name}</span>
        </button>
        <div className="gt-track">
          {baseline && it.bl?.[0] && <div className="gt-bl" style={{ left: x(it.bl[0]), width: Math.max(2, x(it.bl[1] || it.bl[0]) - x(it.bl[0]) + 1) }} />}
          {s === f ? <div className={`gt-mile ${it.cls}`} style={{ left: x(s) - 6 }} onMouseMove={(e) => show(e, it.tip)} onMouseLeave={hide} onClick={() => onOpen?.(it.r)} />
            : <div className={`gt-act ${it.cls}`} style={{ left: x(s), width: Math.max(3, x(f) - x(s) + 1) }} onMouseMove={(e) => show(e, it.tip)} onMouseLeave={hide} onClick={() => onOpen?.(it.r)} />}
          {it.actual?.[0] && <div className="gt-actual" style={{ left: x(it.actual[0]), width: Math.max(3, x(it.actual[1] || today) - x(it.actual[0]) + 1) }} onMouseMove={(e) => show(e, it.tip)} onMouseLeave={hide} />}
          {(it.marks || []).filter((m) => m.date).map((m, i) => <div key={i} className={`gt-mark ${m.cls || ""}`} style={{ left: x(m.date) - 4 }} onMouseMove={(e) => show(e, <><b>{m.title}</b><div>{fd(m.date)}</div></>)} onMouseLeave={hide} />)}
        </div>
      </div>
    );
  };

  return (
    <Refreshing on={!!loading} label={progress ? `Loading ${progress.done.toLocaleString()} of ${progress.total.toLocaleString()} rows…` : "Updating…"}>
    <div className="gantt-wrap">
      <div className="gantt-bar">
        <div className="seg" role="radiogroup" aria-label="Zoom">{Object.entries(ZOOMS).map(([k, z]) => <button key={k} role="radio" aria-checked={zoom === k} className={zoom === k ? "on" : ""} onClick={() => setZoom(k)}>{z.label}</button>)}</div>
        {tree && <button className="btn sm" onClick={() => setClosed(allOpen ? new Set(tree.map((g) => g.name)) : new Set())}>{allOpen ? <ChevronsDownUp size={15} /> : <ChevronsUpDown size={15} />}{allOpen ? "Collapse all" : "Expand all"}</button>}
        {todayIn && <button className="btn sm" onClick={scrollToday}><Crosshair size={15} />Today</button>}
        {hasBl && <label className="check"><input type="checkbox" checked={baseline} onChange={(e) => setBaseline(e.target.checked)} />Show baseline</label>}
        <span className="gantt-legend">
          {legend.map(([cls, label]) => <span key={label}><i className={cls} />{label}</span>)}
          {hasActual && <span><i className="lg-actual" />Actual</span>}{baseline && <span><i className="lg-bl" />Baseline</span>}{todayIn && <span><i className="lg-today" />Today</span>}
        </span>
      </div>
      {count > (rows?.length || 0) && <div className="banner warn" style={{ margin: 10 }}>Showing the first {rows.length.toLocaleString()} of {count.toLocaleString()} — narrow the filters to see the rest.</div>}
      <div className="gantt-scroll" ref={scroller} onScroll={() => tip && hide()}>
        <div className="gantt-grid" style={{ width: 380 + range.w }}>
          <div className="gt-head" style={{ height: 50 }}>
            <div className="gt-left gt-hl">{title}<span>{items.length.toLocaleString()} shown{rows.length > items.length ? ` · ${(rows.length - items.length).toLocaleString()} without dates` : ""}</span></div>
            <div className="gt-time" style={{ width: range.w }}>
              {years.map((y, i) => <div key={y.y} className="gt-year" style={{ left: ((y.from - range.a) / DAY) * px, width: (((years[i + 1]?.from || range.b) - y.from) / DAY) * px }}>{y.y}</div>)}
              {months.map((m) => { const lab = tick(m); return <div key={m} className={`gt-mon ${lab ? "" : "minor"}`} style={{ left: ((m - range.a) / DAY) * px }}>{lab}</div>; })}
            </div>
          </div>
          <div className="gt-body">
            {todayIn && <div className="gt-today" style={{ left: 380 + x(today) }} />}
            {months.map((m) => <div key={m} className={`gt-vline ${new Date(m).getUTCMonth() === 0 ? "yr" : ""}`} style={{ left: 380 + ((m - range.a) / DAY) * px }} />)}
            {tree ? tree.map((g) => <div key={g.name}>
              <Sum k={g.name} name={g.name} list={g.items} level={0} />
              {!closed.has(g.name) && (g.subs.size ? [...g.subs.values()].map((sb) => { const k = `${g.name}|${sb.name}`; return <div key={k}>
                <Sum k={k} name={sb.name} list={sb.items} level={1} />
                {!closed.has(k) && sb.items.map((it) => <Row key={it.key} it={it} level={2} />)}</div>; })
                : g.items.map((it) => <Row key={it.key} it={it} level={1} />))}
            </div>) : items.map((it) => <Row key={it.key} it={it} level={0} />)}
          </div>
        </div>
      </div>
      {tip && createPortal(<div className="gt-tip" style={{ left: Math.min(tip.x + 14, window.innerWidth - 310), top: Math.min(tip.y + 14, window.innerHeight - 160) }}>{tip.content}</div>, document.body)}
    </div>
    </Refreshing>
  );
}
