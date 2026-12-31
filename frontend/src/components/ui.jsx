import { AlertTriangle, ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight, CircleAlert, Inbox, Lock, Search, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link } from "react-router-dom";
import { APPROVAL, RISK_TONE, STATUS, STEP_LABEL, STEP_TONE, amt, hue, initials } from "../utils";

export const Card = ({ title, actions, children, className = "", flush }) => (
  <section className={`card ${flush ? "flush" : ""} ${className}`}>
    {(title || actions) && <div className={`card-h ${flush ? "pad" : ""}`}>{title && <h3 className="m-0">{title}</h3>}{actions && <div className="row">{actions}</div>}</div>}
    {children}
  </section>
);
/** Animates the leading number of a value ("73.71 M", "38%", 1,312) from 0 when it appears or changes. */
export function CountUp({ value, ms = 900 }) {
  const str = String(value ?? "");
  const m = str.match(/^([^\d-]*)(-?[\d,]*\.?\d+)(.*)$/s);
  const target = m ? parseFloat(m[2].replace(/,/g, "")) : null;
  const dec = m && m[2].includes(".") ? m[2].split(".")[1].length : 0;
  const comma = m ? m[2].includes(",") || Math.abs(target) >= 1000 : false;
  const [n, setN] = useState(target ?? 0);
  const prev = useRef(0);
  useEffect(() => {
    if (target == null || matchMedia("(prefers-reduced-motion: reduce)").matches) { setN(target); return; }
    let raf, t0;
    const from = prev.current;
    const tick = (t) => {
      t0 = t0 || t;
      const p = Math.min(1, (t - t0) / ms), e = 1 - Math.pow(1 - p, 3);
      setN(from + (target - from) * e);
      if (p < 1) raf = requestAnimationFrame(tick); else prev.current = target;
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, ms]);
  if (target == null) return <>{value}</>;
  const txt = comma ? n.toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec }) : n.toFixed(dec);
  return <>{m[1]}{txt}{m[3]}</>;
}

/** KPI tile: animated value, optional icon, progress meter (0..1) and link. */
/** Number and unit on separate tokens (e.g. “21.68” + “M SAR”) so long values wrap and never run under the icon. */
function StatValue({ value }) {
  if (typeof value === "string" && /^[A-Za-z]/.test(value)) return <b className="v"><span className="n">{value}</span></b>;   // text such as “August 2026”
  const m = typeof value === "string" ? value.match(/^(.*\d)\s+([^\d\s][^\d]*)$/) : null;
  return <b className="v">{m ? <><span className="n"><CountUp value={m[1]} /></span><span className="u">{m[2]}</span></> : <span className="n"><CountUp value={value} /></span>}</b>;
}
export function Stat({ value, label, tone = "", icon: I, meter, to, i, title, onClick }) {
  const body = <>
    <div className="top"><StatValue value={value} />{I && <span className="ic" aria-hidden="true"><I /></span>}</div>
    <span className="l">{label}</span>
    {meter != null && <div className="meter" aria-hidden="true"><i style={{ width: `${Math.max(0, Math.min(1, meter)) * 100}%` }} /></div>}
  </>;
  const p = { className: `stat ${tone}`, style: i != null ? { "--i": i } : undefined, title };
  if (onClick) return <button type="button" onClick={onClick} {...p} className={`${p.className} statbtn`}>{body}</button>;
  return to ? <Link to={to} {...p}>{body}</Link> : <div {...p}>{body}</div>;
}
export const Pill = ({ tone = "", children, title }) => <span className={`pill ${tone}`} title={title}>{children}</span>;
export const StatusDot = ({ status }) => status ? <span className="row nowrap-row" style={{ gap: 6 }}><span className={`sdot s-${STATUS[status] || "none"}`} />{status}</span> : <span className="muted">—</span>;
/** No Issue confirmation by the PD / PCM (only shown for readiness No Issue). */
const NI_TONE = { Confirmed: "ok", "Awaiting PM": "warn", "Not Confirmed — under review": "bad", "Not requested": "" };
const NI_TIP = { "Awaiting PM": "Sent to the Project Manager — classify within 24 hours, then it is Confirmed automatically", "Not Confirmed — under review": "The PM did not confirm it — the PCM or PD returns it or classifies it as a constraint", "Not requested": "Not sent to the Project Manager yet — the PCM sends the look-ahead for confirmation" };
export const NiPill = ({ value, by, at, auto }) => value ? <Pill tone={NI_TONE[value] ?? "warn"} title={value === "Confirmed" ? (auto ? "Confirmed automatically — not classified within 24 hours" : by ? `Confirmed by ${by}${at ? ` on ${new Date(at).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" })}` : ""}` : "Confirmed") : NI_TIP[value]}>{value === "Confirmed" && auto ? "Confirmed (auto)" : value}</Pill> : <span className="muted">—</span>;
export const ApprovalPill = ({ state }) => { const [l, t] = APPROVAL[state] || APPROVAL.approved; return <Pill tone={t}>{l}</Pill>; };
export const StepPill = ({ step }) => <Pill tone={STEP_TONE[step]}>{STEP_LABEL[step]}</Pill>;
export const RiskPill = ({ risk }) => <Pill tone={RISK_TONE[risk]}>{risk} risk</Pill>;
export const Avatar = ({ name, id }) => <span className="av" style={{ background: `hsl(${hue(id ?? name)} 55% 42%)` }} aria-hidden="true">{initials(name)}</span>;
export const Empty = ({ title = "Nothing here", children, icon: I = Inbox }) => <div className="empty"><I /><h3>{title}</h3><div>{children}</div></div>;
import { Refreshing } from "./Loading";
export { Loading, Refreshing, Spinner, BusyPanel } from "./Loading";

export function Field({ label, hint, children, full, span2, changed, required, locked, htmlFor, error, warn }) {
  const msgId = htmlFor ? `${htmlFor}-msg` : undefined;
  return (
    <div className={`field ${full ? "full" : ""} ${span2 ? "span2" : ""} ${changed && !error ? "changed" : ""} ${error ? "err" : warn ? "wrn" : ""}`}>
      <label htmlFor={htmlFor}>{locked && <span className="lock" title="Locked — imported value"><Lock size={12} /></span>}{label}{required && <span className="req" title="Required">*</span>}</label>
      {children}
      {error ? <div className="fmsg bad" id={msgId} role="alert"><CircleAlert size={14} />{error}</div>
        : warn ? <div className="fmsg warn" id={msgId}><AlertTriangle size={14} />{warn}</div>
        : hint && <div className="hint">{hint}</div>}
    </div>
  );
}

/** Top-of-form summary of problems; each item jumps to its field. errors: {field: msg}; labels: {field: label}. */
export function ErrorSummary({ errors = {}, warnings = [], labels = {}, idOf = (k) => k, title }) {
  const keys = Object.keys(errors);
  if (!keys.length && !warnings.length) return null;
  const go = (k) => { const el = document.getElementById(idOf(k)); if (el) { el.scrollIntoView({ behavior: "smooth", block: "center" }); setTimeout(() => el.focus({ preventScroll: true }), 250); } };
  return (
    <div className={`esum ${keys.length ? "bad" : "warn"}`} role={keys.length ? "alert" : "status"} aria-live="polite">
      <div className="esum-h">{keys.length ? <CircleAlert size={18} /> : <AlertTriangle size={18} />}
        <b>{title || (keys.length ? `Please correct ${keys.length} field${keys.length > 1 ? "s" : ""} before saving` : `Please check ${warnings.length} warning${warnings.length > 1 ? "s" : ""}`)}</b></div>
      <ul>
        {keys.map((k) => <li key={k}><button type="button" onClick={() => go(k)}><b>{labels[k] || k}:</b> {errors[k]}</button></li>)}
        {warnings.map((w, i) => <li key={`w${i}`} className="w"><button type="button" onClick={() => w.field && go(w.field)}>{w.message}</button></li>)}
      </ul>
      {!keys.length && warnings.length > 0 && <div className="small">Warnings do not stop you from saving — they point at values that look unusual.</div>}
    </div>
  );
}

/** A titled group of fields inside any add / edit / detail form. */
export function FormSection({ icon: I, title, desc, children, cols, tone = "", aside, i = 0 }) {
  return (
    <section className={`fsec ${tone ? "tone-" + tone : ""}`} style={{ "--i": i }}>
      <div className="fsec-h">{I && <span className="fsec-ic"><I /></span>}<div><b>{title}</b>{desc && <small>{desc}</small>}</div>{aside && <div className="aside">{aside}</div>}</div>
      {(children || children === 0) && <div className="fsec-b">{cols ? <div className={`form ${cols === 2 ? "c2" : cols === 4 ? "c4" : ""}`}>{children}</div> : children}</div>}
    </section>
  );
}

/** Read-only label/value tiles. items: [{label, value, hl, icon}] */
export const InfoGrid = ({ items }) => <div className="info">{items.filter(Boolean).map((x) => <div key={x.label} className={x.hl ? "hl" : ""}><span>{x.icon}{x.label}</span><b>{x.value ?? "—"}</b></div>)}</div>;

export function Overlay({ onClose, children, kind = "drawer", wide, label }) {
  const box = useRef(null);
  const close = useRef(onClose);
  close.current = onClose;
  useEffect(() => {
    const prevFocus = document.activeElement;
    const k = (e) => {
      if (e.key === "Escape") close.current();
      if (e.key === "Tab" && box.current) { // keep keyboard focus inside the dialog
        const f = [...box.current.querySelectorAll("button,[href],input,select,textarea,[tabindex]:not([tabindex='-1'])")].filter((x) => !x.disabled && x.offsetParent);
        if (!f.length) return;
        if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
        else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
      }
    };
    document.addEventListener("keydown", k);
    document.body.style.overflow = "hidden";
    setTimeout(() => box.current?.querySelector(".ov-body input:not([disabled]),.ov-body select:not([disabled]),.ov-body textarea:not([disabled])")?.focus({ preventScroll: true }) || box.current?.focus(), 60);
    return () => { document.removeEventListener("keydown", k); document.body.style.overflow = ""; prevFocus?.focus?.(); };
  }, []);
  // Rendered into <body> so no animated / transformed ancestor can trap it under the sticky top bar
  return createPortal(
    <div className={`overlay ${kind === "modal" ? "modal-wrap" : ""}`} onMouseDown={(e) => e.target === e.currentTarget && onClose()} role="dialog" aria-modal="true" aria-label={label}>
      <div ref={box} tabIndex={-1} className={kind === "modal" ? `modal ${wide ? "wide" : ""}` : "drawer"}>{children}</div>
    </div>,
    document.body
  );
}
/** Dialog header: optional icon, eyebrow line, title, meta row (pills) and free content. */
export const OHead = ({ children, onClose, icon: I, eyebrow, title, meta }) => (
  <div className="ov-head">
    {I && <span className="ov-icon"><I /></span>}
    <div className="grow min-w-0">
      {eyebrow && <div className="ov-eyebrow">{eyebrow}</div>}
      {title && <h2 className="ov-title">{title}</h2>}
      {meta && <div className="row">{meta}</div>}
      {children}
    </div>
    <button className="iconbtn" onClick={onClose} aria-label="Close"><X /></button>
  </div>
);

export function Confirm({ title, text, confirmLabel = "Confirm", tone = "danger", onConfirm, onClose, children, icon, cancelLabel = "Cancel" }) {
  return (
    <Overlay kind="modal" onClose={onClose} label={title}>
      <OHead onClose={onClose} icon={icon} title={title} />
      <div className="ov-body"><p className="muted mt-0">{text}</p>{children}</div>
      <div className="ov-foot"><span /><span className="row"><button className="btn" onClick={onClose}>{cancelLabel}</button><button className={`btn ${tone}`} onClick={onConfirm}>{confirmLabel}</button></span></div>
    </Overlay>
  );
}

export function Pagination({ data, page, pageSize, onPage, onSize }) {
  if (!data) return null;
  const from = data.count ? (data.page - 1) * data.page_size + 1 : 0, to = Math.min(data.count, data.page * data.page_size);
  return (
    <div className="pager">
      <span>{from.toLocaleString()}–{to.toLocaleString()} of {data.count.toLocaleString()}</span>
      <span className="row">
        <label className="row" style={{ gap: 6 }}>Rows <select value={pageSize} onChange={(e) => onSize(e.target.value)} aria-label="Rows per page">{[10, 25, 50, 100, 200].map((n) => <option key={n}>{n}</option>)}</select></label>
        <button className="btn sm" disabled={data.page <= 1} onClick={() => onPage(1)} aria-label="First page"><ChevronsLeft /></button>
        <button className="btn sm" disabled={data.page <= 1} onClick={() => onPage(data.page - 1)} aria-label="Previous page"><ChevronLeft /></button>
        <span>Page <b>{data.page}</b> of {data.pages}</span>
        <button className="btn sm" disabled={data.page >= data.pages} onClick={() => onPage(data.page + 1)} aria-label="Next page"><ChevronRight /></button>
        <button className="btn sm" disabled={data.page >= data.pages} onClick={() => onPage(data.pages)} aria-label="Last page"><ChevronsRight /></button>
      </span>
    </div>
  );
}

/**
 * FilterBar: search + select filters + active-filter chips with a single "Clear all filters".
 * filters: [{key, label, options:[[value,label]]}]
 */
export function FilterBar({ f, filters, search = "Search", extra }) {
  const active = filters.filter((x) => f.values[x.key]).concat(f.values.q ? [{ key: "q", label: "Search" }] : []);
  const lab = (x) => x.key === "q" ? `“${f.values.q}”` : (x.options.find((o) => String(o[0]) === f.values[x.key])?.[1] ?? f.values[x.key]);
  const hasMore = filters.some((x) => x.more);
  const [more, setMore] = useState(() => filters.some((x) => x.more && f.values[x.key]));
  const shown = filters.filter((x) => !x.more || more || f.values[x.key]);
  return (
    <>
      <div className="filters">
        <div className="search"><Search /><input className="input" placeholder={search} defaultValue={f.values.q} key={f.values.q === "" ? "empty" : "q"}
          onChange={(e) => { clearTimeout(window.__fq); const v = e.target.value; window.__fq = setTimeout(() => f.set("q", v), 350); }} aria-label={search} /></div>
        {shown.map((x) => (
          <select key={x.key} className={`select ${f.values[x.key] ? "on" : ""}`} value={f.values[x.key]} onChange={(e) => f.set(x.key, e.target.value)} aria-label={x.label}>
            <option value="">{x.label}</option>
            {x.options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        ))}
        {hasMore && <button type="button" className="btn ghost sm" onClick={() => setMore(!more)} aria-expanded={more}>{more ? "Fewer filters" : `More filters (${filters.filter((x) => x.more).length})`}</button>}
        {extra}
      </div>
      {active.length > 0 && (
        <div className="chips">
          <span className="muted">{active.length} filter{active.length > 1 ? "s" : ""}:</span>
          {active.map((x) => <span className="chip" key={x.key}>{x.label}: <b>{lab(x)}</b><button onClick={() => f.set(x.key, "")} aria-label={`Remove ${x.label} filter`}><X size={14} /></button></span>)}
          <button className="btn sm ghost" onClick={() => f.clear()}>Clear all filters</button>
        </div>
      )}
    </>
  );
}

/** columns: [{key, label, render?, sort?, num?, className?}] */
export function DataTable({ columns, rows, ordering, onSort, onRow, selectable, selected, onSelect, rowClass, empty, loading }) {
  const allSel = selectable && rows.length > 0 && rows.every((r) => selected.has(r.id));
  return (
    <Refreshing on={!!loading}>
    <div className="tablewrap">
      <table className="dt">
        <thead><tr>
          {selectable && <th className="sticky1" style={{ width: 36 }}><input type="checkbox" checked={allSel} onChange={(e) => onSelect(rows.map((r) => r.id), e.target.checked)} aria-label="Select page" /></th>}
          {columns.map((c) => (
            <th key={c.key} className={`${c.num ? "num" : ""} ${c.thClass || ""}`}>
              {c.sort && onSort ? <button onClick={() => onSort(ordering === c.sort ? `-${c.sort}` : ordering === `-${c.sort}` ? "" : c.sort)}>
                {c.label}<span className={`sortic ${ordering === c.sort || ordering === `-${c.sort}` ? "on" : ""}`}>{ordering === `-${c.sort}` ? "▼" : "▲"}</span></button> : c.label}
            </th>
          ))}
        </tr></thead>
        <tbody>
          {rows.map((r, ri) => (
            <tr key={r.id} style={{ "--r": Math.min(ri, 30) }} className={`${onRow ? "click" : ""} ${selected?.has(r.id) ? "sel" : ""} ${rowClass ? rowClass(r) : ""}`} onClick={onRow ? () => onRow(r) : undefined}>
              {selectable && <td className="sticky1" onClick={(e) => e.stopPropagation()}><input type="checkbox" checked={selected.has(r.id)} onChange={(e) => onSelect([r.id], e.target.checked)} aria-label={`Select ${r.id}`} /></td>}
              {columns.map((c) => <td key={c.key} className={`${c.num ? "num" : ""} ${c.className ? (typeof c.className === "function" ? c.className(r) : c.className) : ""}`}>{c.render ? c.render(r) : r[c.key]}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
      {!rows.length && (empty || <Empty title="No records match these filters">Try clearing a filter.</Empty>)}
    </div>
    </Refreshing>
  );
}

/**
 * View switch (6.23): two or more ways of showing the same list, as option cards — icon, title, one-line description and a
 * selected mark — so it is clear they are alternative views. options: [{ key, label, desc, icon }].
 */
export function ViewSwitch({ label = "View", value, options, onChange, ariaLabel }) {
  return (
    <div className="vsw" role="radiogroup" aria-label={ariaLabel || label}>
      {label && <span className="vsw-lbl">{label}</span>}
      <div className="vsw-opts">
        {options.map(({ key, label: l, desc, icon: I }) => {
          const on = value === key;
          return <button key={key} type="button" role="radio" aria-checked={on} className={`vsw-opt ${on ? "on" : ""}`} onClick={() => !on && onChange(key)}>
            {I && <span className="vsw-ic"><I size={18} /></span>}
            <span className="vsw-txt"><b>{l}</b>{desc && <small>{desc}</small>}</span>
            <span className="vsw-dot" aria-hidden="true" />
          </button>;
        })}
      </div>
    </div>
  );
}

/** Workflow journey: steps [{key,label,sub}], current key, done keys, loop key */
export function Journey({ steps, current, loop }) {
  const ci = steps.findIndex((s) => s.key === current);
  return (
    <div className="journey" aria-label="Workflow progress">
      {steps.map((s, i) => {
        const cls = current === "done" || i < ci ? "done" : i === ci ? (loop ? "loop" : "cur") : "";
        return <div key={s.key} className={`jstep ${cls}`}><span className="n">{cls === "done" ? "✓" : cls === "loop" ? "!" : i + 1}</span><b>{s.label}</b>{s.sub && <span>{i === ci && loop ? loop : s.sub}</span>}</div>;
      })}
    </div>
  );
}

export const ReadinessBar = ({ status, total }) => (
  <div className="bar" role="img" aria-label="Readiness split">
    {["No Issue", "Controlled", "Uncontrolled", "Not set"].map((k) => { const v = status?.[k]?.value ?? status?.[k] ?? 0; const w = total ? (v / total) * 100 : 0; return w > 0 ? <i key={k} className={`s-${STATUS[k] || "none"}`} style={{ width: `${w}%` }} title={`${k}: ${amt(v)} (${Math.round(w)}%)`} /> : null; })}
  </div>
);
export const ReadinessLegend = () => <div className="legend">{[["No Issue", "ok"], ["Controlled", "ctl"], ["Uncontrolled", "unc"], ["Not set", "none"]].map(([l, c]) => <span key={l}><i className={`s-${c}`} />{l}</span>)}</div>;

export function History({ items }) {
  if (!items?.length) return <p className="muted small">No changes recorded yet.</p>;
  return <ul className="hist">{items.map((h, i) => (
    <li key={i}><b>{h.action}</b> · {h.user}{h.role ? ` (${h.role})` : ""} · <span className="muted">{new Date(h.at).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })}</span>
      {h.note && <div>“{h.note}”</div>}
      {h.changes?.length > 0 && <ul>{h.changes.map((c, j) => <li key={j}>{c.label || c.field}: <s className="muted">{c.from || "empty"}</s> → {c.to || "empty"}</li>)}</ul>}</li>
  ))}</ul>;
}

/** Internal (Al-Ayuni) / External (client) schedule tag — shown when the page holds both schedules. */
export function SchedTag({ s, show = true, any = false }) {
  if (!show) return null;
  if (!s) return any ? <span className="schedtag any" title="Not tied to the Internal or External schedule (raised by hand) — always shown">ANY</span> : null;
  return <span className={`schedtag ${s}`} title={s === "ext" ? "External (Client) schedule" : "Internal (Al-Ayuni) schedule"}>{s === "ext" ? "EXT" : "INT"}</span>;
}

/** Schedule filter, offered when the page holds both schedules. */
export const schedFilter = (both, more = false) => both ? [{ key: "schedule", label: "Internal and External", options: [["int", "Internal only"], ["ext", "External only"]], more }] : [];

/** Shows which project scope a portfolio-level page is filtered to (chosen in the sidebar's Project scope box). */
export function ScopeNote({ sc }) {
  if (!sc?.ready || sc.projects.length < 2) return null;
  return <span className={`pill ${sc.all ? "brand" : "info"}`} title="Change it in the Project scope box at the top of the menu">{sc.all ? `All projects (${sc.projects.length})` : `${sc.code} only`}</span>;
}
