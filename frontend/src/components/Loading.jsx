/**
 * One loading language for the whole application:
 *  - TopProgress    thin bar under the top bar whenever anything talks to the server (every request, automatically)
 *  - Spinner        small ring inside a button that is working
 *  - Loading        first load of a page, card, list or Gantt: animated schedule bars, a message and, when known, progress
 *  - Refreshing     the content stays visible but dims, with a "Updating…" chip, while new data arrives (filters, paging)
 *  - BusyPanel      long operations (checking a file, importing, data-quality checks): steps, real upload progress,
 *                   elapsed time and a note to keep the page open
 * All of it respects "reduce motion".
 */
import { CheckCircle2, Circle, LoaderCircle } from "lucide-react";
import { useEffect, useState, useSyncExternalStore } from "react";
import { downloads, inflight } from "../api";

export function Spinner({ size = 16, label }) {
  return <span className="ipcm-spin" style={{ width: size, height: size }} role={label ? "status" : undefined} aria-label={label} />;
}

/** Animated mini look-ahead (three bars filling in turn) — the IPCM loading mark. */
export function LoadMark({ size = 44 }) {
  return (
    <span className="loadmark" style={{ width: size, height: size, padding: `${Math.round(size * 0.2)}px ${Math.round(size * 0.16)}px`, gap: Math.max(3, Math.round(size * 0.1)) }} aria-hidden="true">
      <i /><i /><i />
    </span>
  );
}

/** First load. `progress` = { done, total } shows a determinate bar (e.g. rows loaded for a Gantt). */
export function Loading({ rows = 4, label = "Loading data…", progress, compact }) {
  const pct = progress?.total ? Math.min(100, Math.round((100 * progress.done) / progress.total)) : null;
  return (
    <div className={`loadbox ${compact ? "compact" : ""}`} role="status" aria-live="polite" aria-busy="true">
      <div className="loadhead">
        <LoadMark size={compact ? 32 : 44} />
        <div>
          <b>{label}</b>
          {pct != null ? <span className="muted small">{progress.done.toLocaleString()} of {progress.total.toLocaleString()} · {pct}%</span>
            : <span className="muted small">One moment, please</span>}
        </div>
      </div>
      <div className={`loadbar ${pct == null ? "indet" : ""}`}><i style={pct != null ? { width: `${pct}%` } : undefined} /></div>
      {!compact && <div className="loadskel">{Array.from({ length: rows }, (_, i) => <div key={i} className="skeleton" style={{ width: `${92 - (i % 3) * 14}%` }} />)}</div>}
    </div>
  );
}

/** Keeps the current content on screen, dimmed, with an "Updating…" chip while newer data loads. */
export function Refreshing({ on, label = "Updating…", children }) {
  const show = useDelayed(on, 180);
  return (
    <div className={`refreshing ${show ? "on" : ""}`} aria-busy={on || undefined}>
      {children}
      {show && <div className="refchip" role="status"><Spinner size={14} />{label}</div>}
    </div>
  );
}

/** Long operation panel. steps: [labels]; stepEvery: seconds per estimated step; upload: 0–100 real upload percentage. */
export function BusyPanel({ title, steps = [], upload, stepEvery = 4, note = "Large files can take a minute — please keep this page open." }) {
  const [t, setT] = useState(0);
  useEffect(() => { const s = Date.now(); const id = setInterval(() => setT(Math.floor((Date.now() - s) / 1000)), 500); return () => clearInterval(id); }, []);
  // step 0 follows the real upload; the others advance on time and the last one waits for the server
  const uploading = upload != null && upload < 100;
  const cur = uploading ? 0 : Math.min(steps.length - 1, 1 + Math.floor(Math.max(0, t - 1) / stepEvery));
  const mm = `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`;
  return (
    <div className="busypanel" role="status" aria-live="polite" aria-busy="true">
      <div className="busyhead"><LoadMark size={52} /><div><b>{title}</b><span className="muted small">Elapsed {mm}</span></div></div>
      <div className={`loadbar ${uploading ? "" : "indet"}`}><i style={uploading ? { width: `${upload}%` } : undefined} /></div>
      <ol className="busysteps">
        {steps.map((s, i) => (
          <li key={s} className={i < cur ? "done" : i === cur ? "now" : ""}>
            {i < cur ? <CheckCircle2 size={16} /> : i === cur ? <LoaderCircle size={16} className="spin" /> : <Circle size={16} />}
            <span>{s}{i === 0 && upload != null && uploading ? ` — ${upload}%` : ""}</span>
          </li>))}
      </ol>
      <p className="small muted m-0">{note}</p>
    </div>
  );
}

/** Thin progress bar under the top bar for every server request (appears after 200 ms so quick calls stay silent). */
export function TopProgress() {
  const n = useSyncExternalStore(inflight.subscribe, inflight.get, () => 0);
  const show = useDelayed(n > 0, 200);
  return <div className={`topprogress ${show ? "on" : ""}`} aria-hidden="true"><i /></div>;
}

function useDelayed(on, ms) {
  const [show, setShow] = useState(false);
  useEffect(() => {
    if (!on) { setShow(false); return undefined; }
    const id = setTimeout(() => setShow(true), ms);
    return () => clearTimeout(id);
  }, [on, ms]);
  return show;
}

/** Bottom-right card while an Excel file is being prepared. */
export function DownloadChip() {
  const n = useSyncExternalStore(downloads.subscribe, downloads.get, () => 0);
  if (!n) return null;
  return <div className="dlchip" role="status" aria-live="polite"><Spinner size={16} /><span><b>Preparing your Excel file…</b><small>The download starts by itself.</small></span></div>;
}
