import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, refreshAccess, serverLogout, tokens } from "./api";

const IDLE_MINUTES = Number(import.meta.env.VITE_IDLE_MINUTES || 30);

const AuthCtx = createContext(null);
export const useAuth = () => useContext(AuthCtx);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);
  const qc = useQueryClient();

  const applyTheme = (t) => document.documentElement.setAttribute("data-theme", t || localStorage.getItem("ipcm.theme") || "horizon");
  useEffect(() => {
    applyTheme();
    if (!tokens.refresh) { setReady(true); return; }
    refreshAccess().then(() => api.get("/auth/me/")).then((r) => { setUser(r.data); applyTheme(r.data.theme); })
      .catch(() => tokens.clear()).finally(() => setReady(true));
  }, []);

  const login = async (email, password, keep = false) => {
    const { data } = await api.post("/auth/login/", { email, password });
    tokens.set(data.access, data.refresh, keep);
    qc.clear();
    setUser(data.user);
    applyTheme(data.user.theme);
    return data.user;
  };
  const logout = useCallback(async (reason) => {
    await serverLogout(); qc.clear(); setUser(null);
    if (reason) window.location.assign(`/login?${reason}=1`);
  }, [qc]);

  // Sign out after a period without any interaction (OWASP session management)
  useEffect(() => {
    if (!user) return;
    let t;
    const reset = () => { clearTimeout(t); t = setTimeout(() => logout("idle"), IDLE_MINUTES * 60_000); };
    const evs = ["pointerdown", "keydown", "wheel", "touchstart"];
    evs.forEach((e) => window.addEventListener(e, reset, { passive: true }));
    reset();
    return () => { clearTimeout(t); evs.forEach((e) => window.removeEventListener(e, reset)); };
  }, [user, logout]);
  const setTheme = useCallback(async (theme) => {
    localStorage.setItem("ipcm.theme", theme);
    applyTheme(theme);
    const { data } = await api.patch("/auth/me/", { theme });
    setUser(data);
  }, []);
  const refreshMe = async () => setUser((await api.get("/auth/me/")).data);

  return <AuthCtx.Provider value={{ user, ready, login, logout, setTheme, refreshMe }}>{children}</AuthCtx.Provider>;
}

const ToastCtx = createContext(() => {});
export const useToast = () => useContext(ToastCtx);
export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const close = useCallback((id) => setItems((x) => x.filter((t) => t.id !== id)), []);
  const push = useCallback((text, tone = "") => {
    const id = Math.random();
    setItems((x) => [...x.filter((t) => t.text !== text).slice(-3), { id, text, tone }]);
    // errors and warnings stay longer so they can be read
    setTimeout(() => close(id), tone === "bad" ? 9000 : tone === "warn" ? 7000 : 4000);
  }, [close]);
  const ICON = { ok: "✓", bad: "!", warn: "⚠" };
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toasts" aria-live="polite">{items.map((t) => (
        <div key={t.id} className={`toast ${t.tone}`} role={t.tone === "bad" ? "alert" : "status"}>
          {ICON[t.tone] && <span className="ticon" aria-hidden="true">{ICON[t.tone]}</span>}<span style={{ flex: 1 }}>{t.text}</span>
          <button type="button" className="tclose" aria-label="Dismiss" onClick={() => close(t.id)}>×</button>
        </div>))}</div>
    </ToastCtx.Provider>
  );
}
