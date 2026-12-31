/*
 * Client-side checks that mirror the server rules (apps/core/datarules.py), so users see problems
 * next to the field before saving. The server always re-checks — it is the source of truth.
 */
import { todayIso } from "./utils";
export const DMIN = "2000-01-01";
export const DMAX = "2100-12-31";

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const dshow = (iso) => {
  if (!iso) return "";
  const [y, m, d] = String(iso).slice(0, 10).split("-");
  return `${d}-${MON[+m - 1]}-${y}`;
};
const num = (v) => (v === "" || v == null ? null : Number(String(v).replace(/,/g, "")));
// Pure calendar check (no time zones): rejects 2026-02-31 and similar.
const isDate = (v) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(v).slice(0, 10));
  if (!m) return false;
  const [y, mo, d] = [+m[1], +m[2], +m[3]];
  const t = new Date(Date.UTC(y, mo - 1, d));
  return t.getUTCFullYear() === y && t.getUTCMonth() === mo - 1 && t.getUTCDate() === d;
};
const fmtN = (n) => Number(n).toLocaleString("en-US", { maximumFractionDigits: 2 });

/** Type-level checks for one value. Returns a message or null. */
export function checkValue(label, type, v) {
  if (v === "" || v == null) return null;
  if (type === "date") {
    v = String(v).slice(0, 10);
    if (!isDate(v)) return `Enter a valid date for ${label}.`;
    if (v < DMIN || v > DMAX) return `${label} must be between 2000 and 2100.`;
  }
  if (type === "money" || type === "num") {
    const n = num(v);
    if (Number.isNaN(n)) return `${label} must be a number.`;
    if (n < 0) return `${label} cannot be negative.`;
  }
  if ((type === "text" || type === "list") && String(v).length > (type === "text" ? 2000 : 500)) return `${label} is too long.`;
  return null;
}

/**
 * Validate a record. F: {key: {label, type}}; rules: data_rules[kind] from /meta.
 * required: list of field keys to enforce (defaults to the rules when enforce_in_forms is on).
 * Returns { errors: {field: message}, warnings: [{field, message}] }.
 */
export function validateRecord(kind, values, F, rules, { required, milestones = [], today = todayIso(), settings = {} } = {}) {
  const errors = {};
  const warnings = [];
  const E = (f, m) => { if (!errors[f]) errors[f] = m; };
  const W = (f, m) => warnings.push({ field: f, message: m });
  const req = required ?? (rules?.enforce_in_forms ? rules.required : []) ?? [];
  for (const k of req) if (F[k] && (values[k] === "" || values[k] == null)) E(k, `${F[k].label} is required.`);
  for (const [k, f] of Object.entries(F)) { const m = checkValue(f.label, f.type, values[k]); if (m) E(k, m); }
  if (rules && rules.date_checks === false) return { errors, warnings };
  const v = values;
  const ok = (k) => v[k] && isDate(v[k]);

  if (kind === "la") {
    if (ok("start") && ok("finish") && v.finish < v.start) E("finish", `Finish ${dshow(v.finish)} is before Start ${dshow(v.start)}.`);
    const ticked = Object.keys(F).filter((k) => k.startsWith("c_") && (v[k] === true || v[k] === "true"));
    if (v.status === "No Issue" && ticked.length) (settings.block_no_issue_constraints === false ? W : E)("status", `Data validation issue: readiness is No Issue but ${ticked.length} constraint${ticked.length > 1 ? "s are" : " is"} selected. Clear them or change the readiness.`);
    if ((v.status === "Controlled" || v.status === "Uncontrolled") && !ticked.length) W("status", `The activity is ${v.status} but no constraint is selected.`);
    for (const k of ticked) if (!v["d_" + k.slice(2)]) (settings.require_action_dates ? E : W)("d_" + k.slice(2), `${settings.require_action_dates ? "Enter the" : "No"} action date ${settings.require_action_dates ? "for" : "yet for"} “${F[k].label}”.`);
  }
  if (kind === "eng") {
    for (const k of ["actual_sub", "actual_app"]) if (ok(k) && v[k] > today) E(k, `${F[k].label} ${dshow(v[k])} is in the future — actual dates must be today or earlier.`);
    if (ok("actual_sub") && ok("actual_app") && v.actual_app < v.actual_sub) E("actual_app", `Actual approval ${dshow(v.actual_app)} is before actual submission ${dshow(v.actual_sub)}.`);
    if (ok("planned_sub") && ok("planned_app") && v.planned_app < v.planned_sub) W("planned_app", `Planned approval ${dshow(v.planned_app)} is before planned submission ${dshow(v.planned_sub)}.`);
    if (ok("actual_app") && !v.actual_sub) W("actual_sub", "An approval date is recorded but there is no actual submission date.");
    if (v.review_code && !v.actual_sub) W("review_code", "An approval code is recorded but the drawing has no actual submission date.");
  }
  if (kind === "proc") {
    let prev = null;
    for (const ms of milestones) {
      const a = ms.actual;
      if (ok(a) && v[a] > today) E(a, `${ms.label} actual ${dshow(v[a])} is in the future — actual dates must be today or earlier.`);
      if (ok(a) && prev && v[a] < prev.d) W(a, `${ms.label} was achieved on ${dshow(v[a])}, before ${prev.label} (${dshow(prev.d)}).`);
      if (ok(a)) prev = { label: ms.label, d: v[a] };
    }
    if (ok("ds_a") && ok("df_a") && v.df_a < v.ds_a) E("df_a", `Delivery complete ${dshow(v.df_a)} is before delivery start ${dshow(v.ds_a)}.`);
    if (ok("ds_p") && ok("df_p") && v.df_p < v.ds_p) W("df_p", `Planned delivery complete ${dshow(v.df_p)} is before planned delivery start ${dshow(v.ds_p)}.`);
    const q = num(v.qty_planned) ?? num(v.quantity), d = num(v.qty_delivered);
    if (q != null && d != null && q > 0 && d > q) W("qty_delivered", `Delivered quantity (${fmtN(d)}) exceeds the planned quantity (${fmtN(q)}).`);
  }
  return { errors, warnings };
}

/** Field errors returned by the API ({errors: {field: [msg]}}) as {field: msg}. */
export function serverFieldErrors(e) {
  const er = e?.response?.data?.errors;
  if (!er || typeof er !== "object") return {};
  return Object.fromEntries(Object.entries(er).map(([k, v]) => [k, Array.isArray(v) ? v.join(" ") : String(v)]));
}

/** Focus and scroll to the first field with an error. ids: field key → element id. */
export function focusFirst(errors, idOf = (k) => k) {
  const k = Object.keys(errors)[0];
  if (!k) return;
  const el = document.getElementById(idOf(k));
  if (el) { el.scrollIntoView({ behavior: "smooth", block: "center" }); setTimeout(() => el.focus({ preventScroll: true }), 250); }
}
