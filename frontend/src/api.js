import axios from "axios";

// VITE_API_URL is set for split deployments (e.g. Render static site + API service). Locally /api is proxied.
const raw = import.meta.env.VITE_API_URL || "";
const base = raw ? (raw.startsWith("http") ? raw : `https://${raw}`).replace(/\/$/, "") : "";
export const api = axios.create({ baseURL: `${base}/api`, timeout: 120_000 });

/*
 * Token handling (OWASP A07):
 * - the short-lived access token lives only in memory (never in web storage);
 * - the rotating refresh token is kept for the browser tab (sessionStorage), or on the device (localStorage)
 *   only when the user ticks "Keep me signed in"; every refresh rotates it and the old one is blacklisted server-side;
 * - signing out revokes the refresh token on the server.
 */
// v5.1 renamed browser storage keys from "ufuq.*" to "ipcm.*": carry them over once, so nobody is signed out or loses settings
for (const store of [localStorage, sessionStorage]) {
  try {
    for (const k of Object.keys(store)) {
      if (k.startsWith("ufuq.")) { const n = "ipcm." + k.slice(5); if (store.getItem(n) === null) store.setItem(n, store.getItem(k)); store.removeItem(k); }
    }
  } catch { /* storage unavailable */ }
}
const KEY = "ipcm.rt";
let access = null;
const store = {
  get access() { return access; },
  get refresh() { return sessionStorage.getItem(KEY) || localStorage.getItem(KEY); },
  get persistent() { return !!localStorage.getItem(KEY); },
  set(a, r, persist) {
    access = a;
    if (r) {
      const keep = persist ?? this.persistent;
      sessionStorage.removeItem(KEY); localStorage.removeItem(KEY);
      (keep ? localStorage : sessionStorage).setItem(KEY, r);
    }
  },
  clear() { access = null; sessionStorage.removeItem(KEY); localStorage.removeItem(KEY); },
};
export const tokens = store;
// remove tokens written by earlier versions
["ipcm.access", "ipcm.refresh"].forEach((k) => localStorage.removeItem(k));

/* Requests in flight — drives the thin progress bar under the top bar (components/Loading.jsx → TopProgress).
   Background polling passes { silent: true } so it never flashes the bar. */
const inflightSubs = new Set();
let inflightN = 0;
const bump = (d) => { inflightN = Math.max(0, inflightN + d); inflightSubs.forEach((f) => f()); };
export const inflight = { get: () => inflightN, subscribe: (f) => { inflightSubs.add(f); return () => inflightSubs.delete(f); } };
const release = (cfg) => { if (cfg && cfg._counted && !cfg._released) { cfg._released = true; bump(-1); } };

api.interceptors.request.use((cfg) => {
  if (store.access) cfg.headers.Authorization = `Bearer ${store.access}`;
  if (!cfg.silent && !cfg._counted) { cfg._counted = true; cfg._released = false; bump(1); }
  return cfg;
});

let refreshing = null;
export async function refreshAccess() {
  if (!store.refresh) throw new Error("no session");
  refreshing = refreshing || axios.post(`${base}/api/auth/refresh/`, { refresh: store.refresh }).finally(() => { refreshing = null; });
  const { data } = await refreshing;
  store.set(data.access, data.refresh);
  return data.access;
}

api.interceptors.response.use(
  (r) => { release(r.config); return r; },
  async (err) => {
    const orig = err.config || {};
    release(orig);
    orig._counted = false;
    if (err.response?.status === 401 && store.refresh && !orig._retry && !String(orig.url).includes("/auth/login")) {
      orig._retry = true;
      try {
        await refreshAccess();
        return api(orig);
      } catch {
        store.clear();
        if (!location.pathname.startsWith("/login")) window.location.assign("/login?expired=1");
      }
    }
    return Promise.reject(err);
  }
);

export async function serverLogout() {
  const r = store.refresh;
  store.clear();
  if (r) { try { await axios.post(`${base}/api/auth/logout/`, { refresh: r }); } catch { /* already invalid */ } }
}

export const errorText = (e) =>
  e?.response?.data?.detail || (Array.isArray(e?.response?.data) ? e.response.data.join(" ") : null) ||
  (e?.code === "ECONNABORTED" ? "The server took too long to answer." : e?.message) || "Something went wrong";

/* Excel downloads being prepared — shown as a small "Preparing your Excel file…" card (components/Loading.jsx → DownloadChip). */
const dlSubs = new Set();
let dlN = 0;
const dlBump = (d) => { dlN = Math.max(0, dlN + d); dlSubs.forEach((f) => f()); };
export const downloads = { get: () => dlN, subscribe: (f) => { dlSubs.add(f); return () => dlSubs.delete(f); } };

export async function download(url, params) {
  dlBump(1);
  let r;
  try { r = await api.get(url, { params, responseType: "blob" }); } finally { dlBump(-1); }
  const name = ((r.headers["content-disposition"] || "").match(/filename="([^"]+)"/)?.[1] || "report.xlsx").replace(/[^\w.\-]/g, "_");
  const href = URL.createObjectURL(r.data);
  const a = Object.assign(document.createElement("a"), { href, download: name, rel: "noopener" });
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(href), 2000);
}
