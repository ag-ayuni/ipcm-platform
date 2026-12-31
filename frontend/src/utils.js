export const fmt = (n) => (Number(n) || 0).toLocaleString("en-US", { maximumFractionDigits: 0 });

/*
 * Display currency (System settings). Amounts are stored in Saudi Riyal (SAR) exactly as imported;
 * when USD is selected they are shown converted with the configured rate (SAR per 1 USD, default 3.75 — the peg).
 * Inputs typed in the display currency are converted back with toSar() before they are sent to the server.
 */
const CUR = { code: "SAR", rate: 3.75 };
export const CURRENCIES = { SAR: { name: "Saudi Riyal", short: "SAR" }, USD: { name: "US Dollar", short: "USD" } };
export const setCurrency = (code, rate) => { CUR.code = code === "USD" ? "USD" : "SAR"; CUR.rate = Number(rate) > 0 ? Number(rate) : 3.75; };
export const cur = () => CUR.code;
export const conv = (sar) => { const n = Number(sar) || 0; return CUR.code === "USD" ? n / CUR.rate : n; };
export const toSar = (v) => { if (v === "" || v == null) return v; const n = Number(v); if (Number.isNaN(n)) return v; return CUR.code === "USD" ? Math.round(n * CUR.rate * 100) / 100 : n; };
export const fromSar = (v) => { if (v === "" || v == null) return v; const n = Number(v); if (Number.isNaN(n)) return v; return CUR.code === "USD" ? Math.round((n / CUR.rate) * 100) / 100 : n; };
/*
 * Amounts shown as (System settings → Display currency → Amounts shown as):
 *   auto  M from one million, K from one thousand, otherwise the amount itself — 19.94 M · 850.50 K · 820
 *   K     thousands only  — 19,940.31 K · 0.82 K
 *   M     millions only   — 19.94 M · 0.00 M (the previous behaviour)
 *   full  every riyal     — 19,940,312
 * fmM(n) gives the number (with K / M in auto mode), mu() the unit that follows it, amt(n) both, exact(n) the full amount.
 */
const SCALES = ["auto", "K", "M", "full"];
export const setMoneyScale = (m) => { CUR.scale = SCALES.includes(m) ? m : "auto"; };
export const moneyScale = () => CUR.scale || "auto";
const d2 = (x) => x.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const fmM = (n) => {
  const v = conv(n), a = Math.abs(v), m = moneyScale();
  if (m === "M") return d2(v / 1e6);
  if (m === "K") return d2(v / 1e3);
  if (m === "full" || a < 1e3) return fmt(v);
  return a < 1e6 ? `${d2(v / 1e3)} K` : `${d2(v / 1e6)} M`;
};
/** unit after fmM(): "SAR" (auto / full — K or M is already on the number), "K SAR", "M SAR" */
export const mu = () => { const m = moneyScale(); return m === "M" || m === "K" ? `${m} ${CUR.code}` : CUR.code; };
/** amount with its unit, e.g. "850.50 K SAR" */
export const amt = (n) => `${fmM(n)} ${mu()}`;
/** short axis label: 19.9M · 850K · 820 (or the K / M only scale) */
export const axisMoney = (n) => {
  const v = conv(n), a = Math.abs(v), m = moneyScale();
  const c = (x) => x.toLocaleString("en-US", { maximumFractionDigits: 1 });
  if (m === "M" || (m !== "K" && m !== "full" && a >= 1e6)) return `${c(v / 1e6)}M`;
  if (m === "K" || (m === "auto" && a >= 1e3)) return `${c(v / 1e3)}K`;
  return fmt(v);
};
/** exact amount for tooltips, e.g. "850,512 SAR" */
export const exact = (n) => `${fmt(conv(n))} ${CUR.code}`;
/** full amount in the display currency, no decimals */
export const money = (n) => fmt(conv(n));
export const pct = (a, b) => (b ? Math.round((a / b) * 100) + "%" : "–");
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const fd = (s) => {
  if (!s) return "";
  const [y, m, d] = String(s).slice(0, 10).split("-").map(Number);
  return `${String(d).padStart(2, "0")}-${MON[m - 1]}-${String(y).slice(2)}`;
};
/** Today's date (YYYY-MM-DD) in IPCM's time zone — the server checks dates in that zone, so a device on another zone
 * (or UTC) does not propose yesterday's or tomorrow's date. Set from the meta data on sign-in; Asia/Riyadh by default. */
const APP_TZ = { zone: "Asia/Riyadh" };
export const setAppTimeZone = (z) => { try { if (z) { new Intl.DateTimeFormat("en-CA", { timeZone: z }); APP_TZ.zone = z; } } catch { /* unknown zone: keep the default */ } };
export const todayIso = () => { try { return new Intl.DateTimeFormat("en-CA", { timeZone: APP_TZ.zone, year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date()); } catch { return new Date().toISOString().slice(0, 10); } };
export const fdt = (s) => (s ? new Date(s).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" }) : "");
export const ago = (s) => {
  if (!s) return "";
  const m = Math.round((Date.now() - new Date(s).getTime()) / 60000);
  if (m < 1) return "just now";
  if (m < 60) return `${m} min ago`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h} h ago`;
  return `${Math.round(h / 24)} d ago`;
};
export const STATUS = { "No Issue": "ok", Controlled: "ctl", Uncontrolled: "unc" };
export const STATUS_COLORS = { "No Issue": "var(--ok)", Controlled: "var(--warn)", Uncontrolled: "var(--bad)", "Not set": "var(--none)" };
export const ORDER = ["No Issue", "Controlled", "Uncontrolled", "Not set"];
export const APPROVAL = { approved: ["Approved", "ok"], draft: ["Draft", "warn"], submitted: ["Awaiting PD", "brand"], returned: ["Returned", "bad"] };
export const STEP_LABEL = { vp: "At VP of PM", ceo: "At CEO Infra", board: "At Board", cr: "Cost reduction", done: "Board accepted" };
export const STEP_TONE = { vp: "brand", ceo: "brand", board: "brand", cr: "warn", done: "ok" };
export const RISK_TONE = { Low: "ok", Medium: "warn", High: "bad", Critical: "solid-bad" };
export const initials = (n) => String(n || "?").replace(/[^A-Za-z0-9 ]/g, "").split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join("").toUpperCase() || "?";
export const hue = (s) => [...String(s)].reduce((a, c) => a + c.charCodeAt(0), 0) * 37 % 360;
export const cssVar = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
export const clean = (o) => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== "" && v != null));

// ---- integrated project controls
export const C_STATUS = { open: ["Open", "brand"], closed: ["Closed", "ok"] };
export const PRIORITY_TONE = { Low: "", Medium: "brand", High: "warn", Critical: "solid-bad" };
export const LIFECYCLE = [
  { key: "identify", label: "Identify", sub: "spotted in a look-ahead" }, { key: "register", label: "Register", sub: "category, activities, dates" },
  { key: "assign", label: "Assign", sub: "owner & required date" }, { key: "close", label: "Close", sub: "evidence — work ready" },
];
/** Environment label baked in at build time (e.g. “Test environment” on the Render test deployment); empty in production. */
export const ENV_LABEL = (import.meta.env.VITE_ENV_LABEL || "").trim();
export const APP_VERSION = "6.25.1";

/** What the pages show: the project's “Schedules shown” setting against the schedules actually imported. */
export function schedState(p) {
  const has = { int: !!p.schedules?.int, ext: !!p.schedules?.ext };
  const view = p.schedule_view || "both";
  const shows = view === "both" ? ["int", "ext"].filter((k) => has[k]) : [view];
  return { has, view, shows };
}
