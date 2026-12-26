import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState, useSyncExternalStore } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { api } from "./api";

/* ---- Project scope chosen in the sidebar ----------------------------------------------------------------------------
   One value for the whole app: the project code in the URL (/p/<code>/…) or, on pages without one (overview, approvals,
   notifications, projects), the last project chosen. "ALL" = all projects. Every list, count and chart follows it. */
const SCOPE_KEY = "ipcm.project";
const scopeListeners = new Set();
const readScope = () => { try { return localStorage.getItem(SCOPE_KEY) || "ALL"; } catch { return "ALL"; } };
export function setScope(code) {
  try { localStorage.setItem(SCOPE_KEY, code || "ALL"); } catch { /* storage unavailable: scope lives in the URL only */ }
  scopeListeners.forEach((f) => f());
}
const subscribeScope = (f) => { scopeListeners.add(f); return () => scopeListeners.delete(f); };
/** Raw scope code ("ALL" or a project code). Use useScope() for the resolved one. */
export function useScopeCode() {
  const { code } = useParams();
  const stored = useSyncExternalStore(subscribeScope, readScope, () => "ALL");
  return code || stored;
}
/** Resolved scope: a project the user can see, or ALL. With a single project, ALL means that project. */
export function useScope() {
  const raw = useScopeCode();
  const q = useProjects();
  const ps = q.data || [];
  const hit = raw !== "ALL" && ps.find((p) => p.code === raw);
  const code = hit ? hit.code : ps.length === 1 ? ps[0].code : "ALL";
  return { code, all: code === "ALL", project: hit || (ps.length === 1 ? ps[0] : null), projects: ps, param: code === "ALL" ? undefined : code, ready: !!q.data };
}

export const useMeta = () => {
  const { code } = useParams();
  const stored = useSyncExternalStore(subscribeScope, readScope, () => "ALL");
  const sc = code || stored;
  return useQuery({ queryKey: ["meta", sc], queryFn: () => api.get("/meta/", { params: sc && sc !== "ALL" ? { project: sc } : {} }).then((r) => r.data), staleTime: 60_000, placeholderData: (p) => p });
};
export const useProjects = () => useQuery({ queryKey: ["projects"], queryFn: () => api.get("/projects/").then((r) => r.data), staleTime: 30_000 });

/** "All projects" pseudo project: read-only portfolio scope served by the API at project id 0. */
/** Pages an administrator keeps to administrators only (System settings → Page access): can(key) is false for others. */
/** Where each planning view lives since 6.11: two pages with tabs (Look-ahead, Master schedule). */
export const PLAN = { "4w": "lookahead/4w", "4m": "lookahead/4m", cases: "lookahead/acceptance", register: "schedule/activities", cpm: "schedule/critical-path", versions: "schedule/versions" };

export const ALL = { id: 0, code: "ALL", name: "All projects", role: null, portfolio: true, import_locked: false };

export function useProject() {
  const { code } = useParams();
  const q = useProjects();
  const project = code === "ALL" ? (q.data ? ALL : undefined) : q.data?.find((p) => p.code === code);
  const byId = (id) => q.data?.find((p) => p.id === id);
  // Internal / External tags are shown when the page can hold both schedules
  const both = code === "ALL" ? (q.data || []).some((p) => p.schedule_view !== "int" && p.schedules?.ext) : !!project && project.schedule_view === "both" && !!project.schedules?.ext;
  // permissions of the person's role on this project (none in the read-only "All projects" view)
  const perms = code === "ALL" ? [] : project?.perms || [];
  const can = (p) => perms.includes(p);
  return { project, code, loading: q.isLoading, role: project?.role, perms, can, all: code === "ALL", projects: q.data || [], byId, both };
}

export function useDebounce(v, ms = 350) {
  const [d, setD] = useState(v);
  useEffect(() => { const t = setTimeout(() => setD(v), ms); return () => clearTimeout(t); }, [v, ms]);
  return d;
}

/** Filters live in the URL so a filtered view can be bookmarked, shared or cleared in one click. */
export function useUrlFilters(keys) {
  const [sp, setSp] = useSearchParams();
  const values = useMemo(() => Object.fromEntries(keys.map((k) => [k, sp.get(k) || ""])), [sp, keys.join()]);
  const set = (k, v) => {
    const n = new URLSearchParams(sp);
    if (v === "" || v == null) n.delete(k); else n.set(k, v);
    if (k !== "page") n.delete("page");
    setSp(n, { replace: true });
  };
  const setMany = (obj) => {
    const n = new URLSearchParams(sp);
    Object.entries(obj).forEach(([k, v]) => (v === "" || v == null ? n.delete(k) : n.set(k, v)));
    n.delete("page");
    setSp(n, { replace: true });
  };
  const clear = (keep = ["page_size", "ordering"]) => {
    const n = new URLSearchParams();
    keep.forEach((k) => sp.get(k) && n.set(k, sp.get(k)));
    setSp(n, { replace: true });
  };
  const all = Object.fromEntries(sp.entries());
  return { values, set, setMany, clear, all, params: sp };
}
