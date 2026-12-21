import { useEffect, useState } from "react";
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart, ReferenceLine, ResponsiveContainer, Sector, Tooltip, XAxis, YAxis,
} from "recharts";
import { axisMoney, fmM, mu } from "../utils";

// chart text uses the same scale as the UI: 12px ticks (11px on phones)
const axis = { fontSize: 12, fill: "var(--mut)", fontFamily: "var(--font)" };
const ANIM = { isAnimationActive: true, animationDuration: 900, animationEasing: "ease-out" };

export function useNarrow(px = 640) {
  const q = `(max-width:${px}px)`;
  const [n, setN] = useState(() => typeof window !== "undefined" && matchMedia(q).matches);
  useEffect(() => { const m = matchMedia(q); const h = () => setN(m.matches); m.addEventListener("change", h); return () => m.removeEventListener("change", h); }, [q]);
  return n;
}

/** Card-style tooltip used by every chart. */
function Tip({ active, payload, label, fmt = (v) => v?.toLocaleString?.("en-US") ?? v, total }) {
  if (!active || !payload?.length) return null;
  const sum = payload.reduce((a, p) => a + (Number(p.value) || 0), 0);
  return (
    <div className="charttip">
      <b>{label ?? payload[0]?.payload?.name}</b>
      {payload.map((p) => <div className="r" key={p.dataKey}><span><i style={{ background: p.color || p.fill || p.payload?.fill }} />{p.name}</span><b className="m-0">{fmt(p.value)}</b></div>)}
      {total && payload.length > 1 && <div className="r mt-1" style={{ borderTop: "1px solid var(--line)", paddingTop: 4 }}><span>Total</span><b className="m-0">{fmt(sum)}</b></div>}
    </div>
  );
}

/** Clickable legend: click a series to hide / show it. */
function Toggle({ series, hidden, setHidden }) {
  if (series.length < 2) return null;
  return (
    <div className="chartlegend" role="group" aria-label="Show or hide series">
      {series.map((s) => (
        <button key={s.key} type="button" className={hidden.has(s.key) ? "off" : ""} aria-pressed={!hidden.has(s.key)}
          onClick={() => setHidden((h) => { const n = new Set(h); n.has(s.key) ? n.delete(s.key) : n.add(s.key); return n.size === series.length ? h : n; })}>
          <i style={{ background: s.color }} />{s.name}
        </button>
      ))}
    </div>
  );
}

/** Planned (dashed) vs actual (filled area) cumulative S-curve, one axis. */
export function SCurve({ data, planned, actual, todayLabel }) {
  const series = [{ key: planned, name: "Planned", color: "var(--c2)" }, { key: actual, name: "Actual", color: "var(--c1)" }];
  const [hidden, setHidden] = useState(new Set());
  const id = `g${planned}${actual}`;
  return (
    <>
      <div className="chart"><ResponsiveContainer>
        <AreaChart data={data} margin={{ top: 10, right: 12, left: -14, bottom: 0 }}>
          <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="var(--c1)" stopOpacity={0.35} /><stop offset="100%" stopColor="var(--c1)" stopOpacity={0.02} /></linearGradient></defs>
          <CartesianGrid stroke="var(--line)" vertical={false} />
          <XAxis dataKey="month" tick={axis} tickLine={false} axisLine={{ stroke: "var(--line)" }} minTickGap={22} />
          <YAxis tick={axis} tickLine={false} axisLine={false} allowDecimals={false} width={44} />
          <Tooltip content={<Tip />} cursor={{ stroke: "var(--brand)", strokeWidth: 1, strokeDasharray: "4 3" }} />
          {todayLabel && <ReferenceLine x={todayLabel} stroke="var(--mut)" strokeDasharray="3 3" label={{ value: "Today", position: "insideTopRight", fill: "var(--mut)", fontSize: 11 }} />}
          {!hidden.has(planned) && <Area {...ANIM} type="monotone" dataKey={planned} name="Planned" stroke="var(--c2)" strokeWidth={2} strokeDasharray="6 4" fill="transparent" dot={false} activeDot={{ r: 5 }} />}
          {!hidden.has(actual) && <Area {...ANIM} animationBegin={250} type="monotone" dataKey={actual} name="Actual" stroke="var(--c1)" strokeWidth={2.6} fill={`url(#${id})`} dot={false} activeDot={{ r: 6, strokeWidth: 2, stroke: "var(--card)" }} connectNulls={false} />}
        </AreaChart>
      </ResponsiveContainer></div>
      <Toggle series={series} hidden={hidden} setHidden={setHidden} />
    </>
  );
}

const READY = [{ key: "No Issue", name: "No Issue", color: "var(--ok)" }, { key: "Controlled", name: "Controlled", color: "var(--warn)" },
  { key: "Uncontrolled", name: "Uncontrolled", color: "var(--bad)" }, { key: "Not set", name: "Not set", color: "var(--none)" }];

/** Horizontal stacked bars of readiness value (SAR) per row. rows: [{name, "No Issue":v, ...}] */
export function ReadinessBars({ rows, height, onPick }) {
  return <GroupedBars data={rows} x="name" horizontal series={READY.map((s) => ({ ...s, stack: "a" }))} height={height || Math.max(220, rows.length * 34 + 60)} money total onPick={onPick} />;
}

/** Vertical or horizontal bars; stacked when series share `stack`. Hover dims the other categories; legend toggles series. */
export function GroupedBars({ data, x, series, height = 280, horizontal, money, total, onPick, marks = [] }) {
  const narrow = useNarrow();
  const [hidden, setHidden] = useState(new Set());
  const [hover, setHover] = useState(null);
  const fmt = money ? (v) => `${fmM(v)} ${mu()}` : (v) => (Number(v) || 0).toLocaleString("en-US");
  const vis = series.filter((s) => !hidden.has(s.key));
  const lastStack = vis.length ? vis[vis.length - 1].key : null;
  const catW = narrow ? 96 : 160;
  return (
    <>
      <div className="chart" style={{ height }}><ResponsiveContainer>
        <BarChart data={data} layout={horizontal ? "vertical" : "horizontal"} margin={{ top: 8, right: 14, left: horizontal ? 4 : -12, bottom: 0 }}
          onMouseMove={(s) => setHover(s?.activeTooltipIndex ?? null)} onMouseLeave={() => setHover(null)}
          onClick={(s) => onPick && s?.activeLabel != null && onPick(s.activeLabel)} style={onPick ? { cursor: "pointer" } : undefined}>
          <CartesianGrid stroke="var(--line)" vertical={!!horizontal} horizontal={!horizontal} />
          {horizontal
            ? <><XAxis type="number" tick={axis} axisLine={false} tickLine={false} allowDecimals={false} tickFormatter={money ? axisMoney : undefined} />
              <YAxis type="category" dataKey={x} width={catW} tick={{ ...axis, fill: "var(--ink)", fontSize: narrow ? 11 : 12 }} axisLine={false} tickLine={false} interval={0} /></>
            : <><XAxis dataKey={x} tick={{ ...axis, fontSize: narrow ? 10 : 12 }} tickLine={false} axisLine={{ stroke: "var(--line)" }} interval={0} angle={-28} textAnchor="end" height={narrow ? 70 : 62} />
              <YAxis tick={axis} axisLine={false} tickLine={false} allowDecimals={false} width={money ? 56 : 52} tickFormatter={money ? axisMoney : (v) => Number(v).toLocaleString("en-US")} /></>}
          <Tooltip content={<Tip fmt={fmt} total={total} />} cursor={{ fill: "var(--brand-soft)", opacity: 0.6 }} />
          {!horizontal && marks.map((m) => <ReferenceLine key={m.label} x={m.x} stroke={m.color} strokeWidth={2} strokeOpacity={0.35} label={{ value: m.label, position: m.bottom ? "insideBottomLeft" : "insideTopLeft", fill: m.color, fontSize: 11, fontWeight: 700 }} />)}
          {vis.map((s, si) => (
            <Bar key={s.key} {...ANIM} animationBegin={si * 120} dataKey={s.key} name={s.name} fill={s.color} stackId={s.stack} maxBarSize={46}
              radius={s.stack ? (s.key === lastStack ? (horizontal ? [0, 5, 5, 0] : [5, 5, 0, 0]) : 0) : horizontal ? [0, 5, 5, 0] : [5, 5, 0, 0]}>
              {data.map((_, i) => <Cell key={i} fillOpacity={hover == null || hover === i ? 1 : 0.35} style={{ transition: "fill-opacity .2s" }} />)}
            </Bar>
          ))}
        </BarChart>
      </ResponsiveContainer></div>
      <Toggle series={series} hidden={hidden} setHidden={setHidden} />
    </>
  );
}

/** Donut with an animated active slice and centre total. data: [{name, value, color}] */
export function Donut({ data, height = 240, money, centerLabel = "total" }) {
  const [active, setActive] = useState(null);
  const sum = data.reduce((a, d) => a + (d.value || 0), 0);
  const cur = active != null ? data[active] : null;
  const fmt = (v) => (money ? `${fmM(v)} ${mu()}` : (v || 0).toLocaleString("en-US"));
  const shape = (p) => <Sector {...p} outerRadius={p.outerRadius + 7} />;
  return (
    <div className="chart" style={{ height, position: "relative" }}>
      <ResponsiveContainer>
        <PieChart>
          <Pie {...ANIM} data={data} dataKey="value" nameKey="name" innerRadius="62%" outerRadius="84%" paddingAngle={2} stroke="var(--card)" strokeWidth={2}
            activeIndex={active ?? undefined} activeShape={shape} onMouseEnter={(_, i) => setActive(i)} onMouseLeave={() => setActive(null)}>
            {data.map((d) => <Cell key={d.name} fill={d.color} />)}
          </Pie>
        </PieChart>
      </ResponsiveContainer>
      <div className="ta-c" style={{ position: "absolute", inset: 0, display: "grid", placeItems: "center", pointerEvents: "none" }}>
        <div><b className="donut-val">{fmt(cur ? cur.value : sum)}</b><span className="small muted">{cur ? `${cur.name} · ${sum ? Math.round((cur.value / sum) * 100) : 0}%` : centerLabel}</span></div>
      </div>
    </div>
  );
}

/** Small area sparkline for stat tiles and tables. */
export function Spark({ data, k = "v", color = "var(--brand)", height = 46 }) {
  return (
    <div style={{ height }}><ResponsiveContainer>
      <AreaChart data={data} margin={{ top: 4, right: 0, left: 0, bottom: 0 }}>
        <Area {...ANIM} type="monotone" dataKey={k} stroke={color} strokeWidth={2} fill={color} fillOpacity={0.12} dot={false} />
      </AreaChart>
    </ResponsiveContainer></div>
  );
}


/** Weekly trend lines on one axis. series: [{key, name, color}]; percent: 0–100 axis; target: reference line. */
export function TrendLines({ data, x, series, height = 260, percent, target, targetLabel = "Target", marks = [] }) {
  const [hidden, setHidden] = useState(new Set());
  const vis = series.filter((s) => !hidden.has(s.key));
  const fmt = percent ? (v) => (v == null ? "—" : `${v}%`) : (v) => (v == null ? "—" : Number(v).toLocaleString("en-US"));
  return (
    <>
      <div className="chart" style={{ height }}><ResponsiveContainer>
        <LineChart data={data} margin={{ top: 10, right: 16, left: -8, bottom: 0 }}>
          <CartesianGrid stroke="var(--line)" vertical={false} />
          <XAxis dataKey={x} tick={axis} tickLine={false} axisLine={{ stroke: "var(--line)" }} />
          <YAxis tick={axis} axisLine={false} tickLine={false} allowDecimals={false} width={44} domain={percent ? [0, 100] : [0, "auto"]} tickFormatter={percent ? (v) => `${v}%` : undefined} />
          <Tooltip content={<Tip fmt={fmt} />} />
          {target != null && <ReferenceLine y={target} stroke="var(--ok)" strokeDasharray="5 4" label={{ value: `${targetLabel} ${target}%`, position: "insideTopRight", fill: "var(--ok)", fontSize: 12 }} />}
          {marks.map((m) => <ReferenceLine key={m.label} x={m.x} stroke={m.color} strokeWidth={2} strokeOpacity={0.5} label={{ value: m.label, position: m.bottom ? "insideBottomLeft" : "insideTopLeft", fill: m.color, fontSize: 11, fontWeight: 700 }} />)}
          {vis.map((s, i) => <Line key={s.key} {...ANIM} animationBegin={i * 120} type="monotone" dataKey={s.key} name={s.name} stroke={s.color} strokeWidth={2.5}
            dot={{ r: 3, strokeWidth: 0, fill: s.color }} activeDot={{ r: 5 }} connectNulls />)}
        </LineChart>
      </ResponsiveContainer></div>
      <Toggle series={series} hidden={hidden} setHidden={setHidden} />
    </>
  );
}
