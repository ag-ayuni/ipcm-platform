import BrandLogo from "./BrandLogo";
import { DownloadChip, Loading, TopProgress } from "./Loading";
import IpcmLogo, { IPCM_FULL } from "./IpcmLogo";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  History, ClipboardList, ListTodo, Route, ChevronDown,
  AlertTriangle, Bell, CalendarDays, TrendingUp, BookOpen, ClipboardCheck, Database, FolderKanban, LayoutGrid,
  FileCheck2, Layers, LogOut, ScanSearch, Menu, OctagonAlert, Palette, PanelLeftClose, PanelLeftOpen, Settings2, Table2, Upload, UserCog, Users,
} from "lucide-react";
import { Suspense, useEffect, useLayoutEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate, useParams } from "react-router-dom";
import { api, errorText } from "../api";
import { useAuth, useToast } from "../auth";
import { setScope, useMeta, useProjects, useScope, useScopeCode } from "../hooks";
import { APP_VERSION, ENV_LABEL, ago, cur, setAppTimeZone, setCurrency, setMoneyScale, schedState } from "../utils";
import { Avatar } from "./ui";

const TITLES = {
  "": "Portfolio overview", projects: "Projects", inbox: "My approvals", notifications: "Notifications", help: "User guide", audit: "Audit trail",
  profile: "My profile", "admin/reference-data": "Reference data", "admin/settings": "System settings", "admin/users": "Users & access", "admin/data-rules": "Import & data rules",
  constraints: "Constraints Management", "constraints-management": "Constraints Management", "task-register": "Clearance Task Register", "action-plan": "Clearance Task Register", tasks: "Clearance Task Register", performance: "Constraint Clearance Performance", journeys: "Guided journeys",
  lookahead: "Look-ahead", schedule: "Master schedule", "no-issue": "No Issue confirmation", imports: "Data import & quality",
};

/** A menu section the person can fold (remembered in this browser); a folded section shows a dot when the page open is in it. */
function NavSec({ id, title, closed, toggle, children }) {
  const shut = closed.includes(id);
  return <div className={`navsec ${shut ? "closed" : ""}`}>
    <button type="button" className="navh" aria-expanded={!shut} aria-controls={`nav-${id}`} title={shut ? `Show ${title}` : `Hide ${title}`} onClick={() => toggle(id)}>
      <span>{title}</span><ChevronDown className="navh-ic" aria-hidden="true" /></button>
    <div className="navitems" id={`nav-${id}`}><div>{children}</div></div>
  </div>;
}

function useOutside(ref, onOut) {
  useEffect(() => {
    const h = (e) => ref.current && !ref.current.contains(e.target) && onOut();
    document.addEventListener("mousedown", h);
    return () => document.removeEventListener("mousedown", h);
  }, [ref, onOut]);
}

function Bells() {
  const nav = useNavigate();
  const sc = useScope();
  const qc = useQueryClient();
  const toast = useToast();
  const [open, setOpen] = useState(null);
  const ref = useRef(null);
  useOutside(ref, () => setOpen(null));
  const notes = useQuery({ queryKey: ["notifications", "bell", sc.code], enabled: sc.ready, queryFn: () => api.get("/notifications/", { params: { page_size: 12, project: sc.param }, silent: true }).then((r) => r.data), refetchInterval: 60_000 });
  const alerts = useQuery({ queryKey: ["alerts", sc.code], enabled: sc.ready, queryFn: () => api.get("/alerts/", { params: { project: sc.param }, silent: true }).then((r) => r.data), refetchInterval: 120_000 });
  const markAll = async () => {
    try { await api.post("/notifications/", { project: sc.param }); qc.invalidateQueries({ queryKey: ["notifications"] }); toast("All your notifications are marked as read.", "ok", { title: "Marked as read" }); }
    catch (e) { toast(errorText(e), "bad"); }
  };
  const go = (link) => { setOpen(null); if (link) nav(link); };
  const list = open === "danger" || open === "warning" ? (alerts.data?.alerts || []).filter((a) => a.level === open) : [];
  return (
    <div className="row bells nowrap-row" style={{ position: "relative", gap: 10 }} ref={ref}>
      <button className={`iconbtn ${alerts.data?.danger > 0 ? "ring-bad" : ""}`} onClick={() => setOpen(open === "danger" ? null : "danger")} aria-label={`${alerts.data?.danger || 0} critical alerts`} title="Critical alerts">
        <OctagonAlert color="var(--bad)" />{alerts.data?.danger > 0 && <span className="dot bad">{alerts.data.danger}</span>}
      </button>
      <button className="iconbtn" onClick={() => setOpen(open === "warning" ? null : "warning")} aria-label={`${alerts.data?.warning || 0} warnings`} title="Warnings">
        <AlertTriangle color="var(--warn)" />{alerts.data?.warning > 0 && <span className="dot warn">{alerts.data.warning}</span>}
      </button>
      <button className="iconbtn" onClick={() => setOpen(open === "notes" ? null : "notes")} aria-label={`${notes.data?.unread || 0} unread notifications`} title="Notifications">
        <Bell />{notes.data?.unread > 0 && <span className="dot">{notes.data.unread}</span>}
      </button>
      {open && (
        <div className="popover" role="dialog" aria-label="Notifications">
          <div className="row spread" style={{ padding: "12px 14px", borderBottom: "1px solid var(--line)" }}>
            <b>{open === "notes" ? "Notifications" : open === "danger" ? "Critical — act now" : "Warnings"}</b>
            {open === "notes" ? <span className="row"><button className="btn sm ghost" onClick={markAll}>Mark all read</button><button className="btn sm" onClick={() => go("/notifications")}>See all</button></span>
              : <span className="muted small">Live checks of your projects</span>}
          </div>
          {open === "notes" ? (notes.data?.results || []).map((n) => (
            <a key={n.id} href={n.link || "#"} className={`pop-item ${n.is_read ? "" : "unread"}`} onClick={(e) => { e.preventDefault(); api.post("/notifications/", { ids: [n.id] }).then(() => qc.invalidateQueries({ queryKey: ["notifications"] })); go(n.link); }}>
              <Bell color={`var(--${n.level === "danger" ? "bad" : n.level === "warning" ? "warn" : n.level === "success" ? "ok" : "brand"})`} />
              <span><b>{n.title}</b><br /><span className="small muted">{n.body}</span><br /><span className="small muted">{n.project ? n.project + " · " : ""}{ago(n.at)}</span> <span className={`pill ${n.cc ? "" : "brand"}`} style={{ fontSize: 11 }} title={n.cc ? "For information and follow-up" : "You are expected to act"}>{n.cc ? "CC" : "To"}</span></span>
            </a>
          )) : list.map((a, i) => (
            <a key={i} href={a.link} className="pop-item" onClick={(e) => { e.preventDefault(); go(a.link); }}>
              {a.level === "danger" ? <OctagonAlert color="var(--bad)" /> : <AlertTriangle color="var(--warn)" />}
              <span><b>{a.project} · {a.title}</b><br /><span className="small muted">{a.body}</span></span>
            </a>
          ))}
          {((open === "notes" && !notes.data?.results?.length) || (open !== "notes" && !list.length)) && <p className="muted" style={{ padding: 16 }}>All clear.</p>}
        </div>
      )}
    </div>
  );
}

function UserMenu() {
  const { user, logout, setTheme } = useAuth();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  useOutside(ref, () => setOpen(false));
  const role = user.global_role ? user.global_role_label : user.memberships.map((m) => `${m.role} · ${m.code}`).join(", ") || "No project access";
  return (
    <div style={{ position: "relative" }} ref={ref}>
      <button className="userbtn" onClick={() => setOpen(!open)} aria-expanded={open}><Avatar name={user.full_name} id={user.id} /><span><b>{user.full_name}</b><small>{role}</small></span></button>
      {open && (
        <div className="menu" role="menu">
          <div className="small muted" style={{ padding: "6px 10px" }}>Theme</div>
          {[["horizon", "Horizon — blue", "#2563eb"], ["desert", "Desert — teal & sand", "#0f766e"]].map(([k, l, c]) => (
            <button key={k} onClick={() => setTheme(k).then(() => toast(`The ${l} theme is applied and saved for your next sign-in.`, "ok", { title: "Theme changed" })).catch((e) => toast(errorText(e), "bad", { title: "Theme not saved" }))}><span className="swatch" style={{ background: c }} />{l}{user.theme === k ? " ✓" : ""}</button>
          ))}
          <hr />
          <Link to="/profile" onClick={() => setOpen(false)}><UserCog size={16} />My profile & password</Link>
          <Link to="/help" onClick={() => setOpen(false)}><BookOpen size={16} />User guide</Link>
          <hr />
          <button onClick={() => logout("signedout")}><LogOut size={16} />Sign out</button>
        </div>
      )}
    </div>
  );
}

function SchedChip({ ps, all }) {
  const st = ps.map(schedState);
  const shows = new Set(st.flatMap((x) => x.shows));
  const cls = shows.size === 2 ? "both" : shows.has("ext") ? "ext" : "int";
  const label = shows.size === 2 ? "Internal + External" : shows.has("ext") ? "External (Client)" : shows.has("int") ? "Internal (Al-Ayuni)" : "No schedule imported";
  const one = !all && st[0];
  const tip = one ? `Data shown: ${label}. Setting “Schedules shown”: ${{ both: "Internal and External", int: "Internal only", ext: "External only" }[one.view]} (Projects → Edit). Imported: ${[one.has.int && "Internal", one.has.ext && "External"].filter(Boolean).join(" and ") || "none"}.`
    : "Data shown across the projects, each by its own “Schedules shown” setting";
  return <span className={`curchip sched ${cls}`} title={tip}><i className={`dot ${cls}`} />{label}{one && one.view !== "both" ? " · only" : ""}</span>;
}

/** One colour per project, from its record number: projects get distinct colours (the first twelve all differ), and a colour
 *  never changes when other projects are added. The same colour is used on the Projects page, the scope banner and the sidebar. */
const PROJECT_COLORS = ["#006FBA", "#D97706", "#0F766E", "#7C3AED", "#DB2777", "#0E7490", "#4D7C0F", "#C026D3", "#C2410C", "#1D4ED8", "#059669", "#A16207"];
export const projectColor = (projects, code) => {
  if (!code) return "#475569";
  const p = (projects || []).find((x) => x.code === code);
  if (p?.id) return PROJECT_COLORS[(p.id - 1) % PROJECT_COLORS.length];
  let h = 2166136261;   // FNV-1a — fallback when the project record is not loaded
  for (const ch of code) { h ^= ch.charCodeAt(0); h = Math.imul(h, 16777619) >>> 0; }
  return PROJECT_COLORS[h % PROJECT_COLORS.length];
};

/** The scope banner under the top bar, on every page: which project (or all projects) everything below shows. */
function ScopeBanner({ isAll, current, projects, onSwitch, pc }) {
  if (!projects.length) return null;
  const color = isAll ? "#334155" : projectColor(projects, current?.code);
  return (
    <div className="scopebar" style={{ "--pc": color }} role="status" aria-live="polite" aria-label={isAll ? "Showing all projects" : `Showing project ${current?.code} ${current?.name}`}>
      <span className="sb-code">{isAll ? <Layers size={18} /> : current?.code}</span>
      <div className="sb-text min-w-0">
        <span className="sb-eyebrow">{isAll ? "Showing" : "Selected project"}</span>
        <b className="sb-name">{isAll ? `All projects (${projects.length})` : current?.name}</b>
        <span className="sb-meta">{isAll
          ? <>{projects.map((p) => <span key={p.code} className="sb-dot" style={{ "--c": projectColor(projects, p.code) }}>{p.code}</span>)}<span>· combined, read-only</span></>
          : <>{[current?.business_unit, current?.client && `client ${current.client}`, current?.location].filter(Boolean).join(" · ")}{current?.role && <span className="sb-role">You are {current.role}</span>}{current?.import_locked && <span className="sb-role">import locked</span>}</>}</span>
      </div>
      {projects.length > 1 && (
        <label className="sb-switch">
          <span>Change</span>
          <select value={pc || ""} onChange={(e) => onSwitch(e.target.value)} aria-label="Change project">
            <option value="ALL">All projects ({projects.length})</option>
            {projects.map((p) => <option key={p.id} value={p.code}>{p.code} · {p.name}</option>)}
          </select>
        </label>
      )}
    </div>
  );
}

const SIDE_KEY = "ipcm.menuScroll";

export default function Layout() {
  const { user } = useAuth();
  const { data: projects = [] } = useProjects();
  const { data: meta } = useMeta();
  // display currency from System settings — set before children render so every amount uses it
  if (meta?.settings) { setCurrency(meta.settings.currency, meta.settings.usd_rate); setMoneyScale(meta.settings.money_scale); }
  if (meta?.time_zone) setAppTimeZone(meta.time_zone);
  const { code } = useParams();
  const loc = useLocation();
  const nav = useNavigate();
  const [open, setOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem("ipcm.side") === "1");
  const [closedSecs, setClosedSecs] = useState(() => { try { const v = JSON.parse(localStorage.getItem("ipcm.nav.closed") || "[]"); return Array.isArray(v) ? v : []; } catch { return []; } });
  const scopeRaw = useScopeCode();
  const sc = useScope();
  const inbox = useQuery({ queryKey: ["inbox", sc.code], enabled: sc.ready, queryFn: () => api.get("/inbox/", { params: { project: sc.param }, silent: true }).then((r) => r.data), refetchInterval: 90_000 });
  useEffect(() => setOpen(false), [loc.pathname]);
  useEffect(() => { localStorage.setItem("ipcm.side", collapsed ? "1" : "0"); }, [collapsed]);
  useEffect(() => {
    const k = (e) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "b") { e.preventDefault(); setCollapsed((c) => !c); } };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, []);
  const remembered = scopeRaw;
  const isAll = code === "ALL" || (!code && remembered === "ALL" && projects.length > 1);
  const current = isAll ? null : projects.find((p) => p.code === code) || projects.find((p) => p.code === remembered) || projects[0];
  useEffect(() => { if (code) setScope(code); }, [code]);
  const pc = isAll ? "ALL" : current?.code;
  const sub = code ? loc.pathname.replace(`/p/${code}/`, "").replace(/\/\d+$/, "").replace(/\/$/, "") : loc.pathname.slice(1);
  const title = TITLES[sub] || TITLES[sub.split("/")[0]] || (sub.startsWith("constraints") ? "Constraints Management" : "IPCM");
  const toggleSec = (id) => setClosedSecs((c) => {
    const n = c.includes(id) ? c.filter((x) => x !== id) : [...c, id];
    try { localStorage.setItem("ipcm.nav.closed", JSON.stringify(n)); } catch { /* not remembered */ }
    return n;
  });
  const L = ({ to, icon: I, children, count, nested }) => <NavLink to={to} end={!nested} data-tip={children} aria-label={collapsed ? children : undefined}><I /><span className="lbl">{children}</span>{count > 0 && <span className="pill solid-bad count">{count}</span>}</NavLink>;
  const switchTo = (c) => {
    if (!code) { setScope(c); return; }   // overview, approvals, notifications, projects: stay on the page, now scoped
    let rest = loc.pathname.replace(`/p/${code}`, "");
    if (rest.startsWith("/cases/") || rest.startsWith("/lookahead/acceptance/")) rest = "/lookahead/acceptance";
    if (c === "ALL" && rest.startsWith("/schedule/versions")) rest = "/schedule/activities";
    if (/^\/constraints\/\d+/.test(rest)) rest = "/" + rest.split("/")[1];
    if (c === "ALL" && rest.startsWith("/imports")) rest = "/imports?view=quality";
    setScope(c);
    nav(`/p/${c}${rest || "/lookahead"}`);
  };
  const totals = projects.length;
  const sideRef = useRef(null);
  // keep the menu where the user scrolled it: restore after any remount (reload, sign-in) and reveal the active item if it is hidden
  useLayoutEffect(() => {
    const el = sideRef.current;
    if (!el) return undefined;
    let y = 0;
    try { y = Number(sessionStorage.getItem(SIDE_KEY)) || 0; } catch { /* storage unavailable */ }
    if (!y) return undefined;
    const apply = () => { if (el.scrollHeight - el.clientHeight >= y - 2) { el.scrollTop = y; return true; } return false; };
    if (apply()) return undefined;
    const ro = new ResizeObserver(() => { if (apply()) ro.disconnect(); });   // the menu grows once projects and counts arrive
    [...el.children].forEach((c) => ro.observe(c));
    const stop = setTimeout(() => ro.disconnect(), 5000);
    return () => { ro.disconnect(); clearTimeout(stop); };
  }, []);
  useEffect(() => {
    const el = sideRef.current, a = el?.querySelector("nav a.active");
    if (!el || !a) return;
    const r = a.getBoundingClientRect(), s = el.getBoundingClientRect();
    if (r.top < s.top || r.bottom > s.bottom) a.scrollIntoView({ block: "nearest" });
  }, [loc.pathname]);
  useEffect(() => { document.title = `${ENV_LABEL ? `[${ENV_LABEL}] ` : ""}${isAll ? "All projects" : current?.code || "IPCM"} · ${title} — IPCM`; }, [isAll, current?.code, title]);
  return (
    <div className={`shell ${open ? "open" : ""} ${collapsed ? "collapsed" : ""}`}>
      <aside className="side" aria-label="Main navigation" ref={sideRef} onScroll={(e) => { try { sessionStorage.setItem(SIDE_KEY, String(e.currentTarget.scrollTop)); } catch { /* storage unavailable */ } }}>
        <div className="brandstack">
          <Link to="/" className="al-hero" title="Al-Ayuni Investment & Contracting — overview" aria-label="Al-Ayuni Investment & Contracting — overview">
            <BrandLogo variant="full" title="Al-Ayuni" animate={false} />
          </Link>
          <Link className="logo" to="/" title={`IPCM — ${IPCM_FULL}`}>
            <IpcmLogo size={collapsed ? 32 : 30} />
            <span className="logo-txt"><b>IPCM</b><small>{IPCM_FULL}</small></span>
          </Link>
          <button className="sidebtn collapse-btn" onClick={() => setCollapsed(!collapsed)} aria-label={collapsed ? "Expand menu" : "Collapse menu"} title={`${collapsed ? "Expand" : "Collapse"} menu (Ctrl+B)`}>
            {collapsed ? <PanelLeftOpen /> : <PanelLeftClose />}
          </button>
        </div>
        <div className="projbox" style={{ "--pc": isAll ? "#94a3b8" : projectColor(projects, current?.code) }}>
          <label htmlFor="projsel"><span>Project scope</span><span>{isAll ? `${totals} projects` : current?.role || ""}</span></label>
          <select id="projsel" value={pc || ""} onChange={(e) => switchTo(e.target.value)} disabled={!projects.length}>
            {!projects.length && <option>No project access</option>}
            {projects.length > 1 && <option value="ALL">◎ All projects ({totals})</option>}
            {projects.length > 1 && <option disabled>──────────</option>}
            {projects.map((p) => <option key={p.id} value={p.code}>{p.code} · {p.name}</option>)}
          </select>
          {(isAll || current?.import_locked) && <div className="projmeta">{isAll ? <><span>Read-only portfolio view</span><span>combined figures</span></> : <span>import locked</span>}</div>}
        </div>
        <div className="projrail" style={{ "--pc": isAll ? "#94a3b8" : projectColor(projects, current?.code) }} title={isAll ? "All projects" : current?.name}>{isAll ? "ALL" : pc}</div>
        <nav className="nav">
          <NavSec closed={closedSecs} toggle={toggleSec} id="portfolio" title="Portfolio">
            <L to="/" icon={LayoutGrid}>Overview</L>
            <L to="/projects" icon={FolderKanban}>Projects</L>
            <L to="/inbox" icon={ClipboardCheck} count={inbox.data?.total}>My approvals</L>
          </NavSec>
          {pc && <>
            <NavSec closed={closedSecs} toggle={toggleSec} id="planning" title={`Planning · ${isAll ? "all projects" : pc}`}>
              <L to={`/p/${pc}/lookahead`} icon={CalendarDays} nested>Look-ahead</L>
              <L to={`/p/${pc}/schedule`} icon={Table2} nested>Master schedule</L>
            </NavSec>
            <NavSec closed={closedSecs} toggle={toggleSec} id="constraints" title="Constraint management">
              <L to={`/p/${pc}/constraints-management`} icon={ClipboardList}>Constraints Management</L>
              <L to={`/p/${pc}/task-register`} icon={ListTodo}>Clearance Task Register</L>
              <L to={`/p/${pc}/performance`} icon={TrendingUp}>Clearance performance</L>
            </NavSec>
            <NavSec closed={closedSecs} toggle={toggleSec} id="data" title="Data">
              {isAll ? <L to={`/p/${pc}/imports?view=quality`} icon={ScanSearch}>Data quality</L>
                : <L to={`/p/${pc}/imports`} icon={Upload}>Data import & quality</L>}
            </NavSec>
          </>}
          {user.is_admin && <NavSec closed={closedSecs} toggle={toggleSec} id="admin" title="Administration">
            <L to="/admin/users" icon={Users}>Users & access</L>
            <L to="/admin/reference-data" icon={Database}>Reference data</L>
            <L to="/admin/data-rules" icon={FileCheck2}>Import & data rules</L>
            <L to="/admin/settings" icon={Settings2}>System settings</L>
            <L to="/audit" icon={History}>Audit trail</L>
          </NavSec>}
          {!user.is_admin && projects.some((p) => (p.perms || []).includes("view_audit")) && <NavSec closed={closedSecs} toggle={toggleSec} id="governance" title="Governance"><L to="/audit" icon={History}>Audit trail</L></NavSec>}
          <NavSec closed={closedSecs} toggle={toggleSec} id="help" title="Help">
            {pc && !isAll && <L to={`/p/${pc}/journeys`} icon={Route}>Guided journeys</L>}
            <L to="/help" icon={BookOpen}>User guide</L>
          </NavSec>
        </nav>
        <div className="sidefoot">IPCM v{APP_VERSION} · Al-Ayuni Business Applications</div>
      </aside>
      <div className="scrim" onClick={() => setOpen(false)} />
      <div className="min-w-0">
        <div className="topwrap">
        <header className="topbar">
          <div className="row nowrap-row min-w-0">
            <button className="iconbtn hamb" onClick={() => setOpen(true)} aria-label="Open menu"><Menu /></button>
            <div className="titles">
              <div className="crumb">IPCM / {code ? <Link to="/projects">Projects</Link> : "Portfolio"}{ENV_LABEL && <span className="env-pill" title="This is not the production system">{ENV_LABEL}</span>}</div>
              <h1>{title}</h1>
            </div>
          </div>
          <div className="row nowrap-row" style={{ gap: 10 }}>{code && (isAll ? projects.length > 0 : current) && <SchedChip ps={isAll ? projects : [current]} all={isAll} />}
          <span className="curchip" title={`Amounts shown in ${cur() === "USD" ? "US Dollars" : "Saudi Riyals"}`}>{cur()}</span><Bells /><UserMenu /></div>
        </header>
        <ScopeBanner isAll={isAll} current={current} projects={projects} onSwitch={switchTo} pc={pc} />
        <TopProgress />
        </div>
        <main className="main" key={`${loc.pathname.split("/").slice(0, 4).join("/")}|${cur()}`}>
          {/* pages load inside the shell, so the menu (and where it is scrolled to) stays put while a page is fetched */}
          <Suspense fallback={<Loading label="Opening the page…" />}><Outlet /></Suspense></main>
        <DownloadChip />
      </div>
    </div>
  );
}

export const ThemeIcon = Palette;
