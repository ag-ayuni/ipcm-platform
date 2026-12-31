import BrandLogo from "../components/BrandLogo";
import { Spinner } from "../components/Loading";
import IpcmLogo, { IPCM_FULL } from "../components/IpcmLogo";
import { ENV_LABEL } from "../utils";
import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { errorText } from "../api";
import { useAuth } from "../auth";

export default function Login() {
  const { login, user } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [keep, setKeep] = useState(false);
  const [show, setShow] = useState(false);
  const sp = new URLSearchParams(loc.search);
  const notice = sp.get("idle") ? "You were signed out after a period of inactivity." : sp.get("expired") ? "Your session ended. Please sign in again." : sp.get("signedout") ? "You have signed out securely." : "";
  if (user) return <Navigate to="/" replace />;
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try { await login(email.trim(), password, keep); nav(loc.state?.from || "/", { replace: true }); } catch (x) { setErr(errorText(x)); } finally { setBusy(false); }
  };
  return (
    <div className="login">
      <div className="art">
        <div className="login-stack">
          <div className="al-card al-first"><BrandLogo variant="full" title="Al-Ayuni" /><span><b>Al-Ayuni</b><small>Investment &amp; Contracting</small></span></div>
          <div className="login-brand">
            <IpcmLogo size={76} />
            <div><b>IPCM</b><span>{IPCM_FULL}</span>{ENV_LABEL && <span className="env-pill" title="This is not the production system">{ENV_LABEL}</span>}</div>
          </div>
        </div>
        <div>
          <h1>Clear the constraints before the work is due.</h1>
          <p className="login-lead">Master schedule, 4-week and 4-month look-ahead and Constraints Management in one place — with PCM → PD approval and VP, CEO and Board acceptance of uncontrolled works.</p>
        </div>
        <span className="brandfoot">Al-Ayuni Investment &amp; Contracting · Business Applications</span>
      </div>
      <form onSubmit={submit} aria-label="Sign in">
        <h2>Sign in</h2>
        <p className="muted">Use your company e-mail.</p>
        <div className="field mb-3"><label htmlFor="em">E-mail</label><input id="em" className="input" type="email" autoComplete="username" required maxLength={254} value={email} onChange={(e) => setEmail(e.target.value)} /></div>
        <div className="field mb-4"><label htmlFor="pw">Password</label><div className="pwwrap"><input id="pw" className="input" type={show ? "text" : "password"} autoComplete="current-password" required maxLength={256} value={password} onChange={(e) => setPassword(e.target.value)} />
          <button type="button" className="pwtoggle" aria-label={show ? "Hide password" : "Show password"} onClick={() => setShow(!show)}>{show ? "Hide" : "Show"}</button></div></div>
        <label className="check mb-4"><input type="checkbox" checked={keep} onChange={(e) => setKeep(e.target.checked)} />Keep me signed in on this device</label>
        {notice && !err && <div className="banner" role="status">{notice}</div>}
        {err && <div className="banner bad" role="alert">{err}</div>}
        <button type="submit" className="btn primary" style={{ width: "100%", justifyContent: "center" }} disabled={busy}>{busy ? <><Spinner size={15} />Signing in…</> : "Sign in"}</button>
        {import.meta.env.VITE_SHOW_DEMO_HINT === "1" && <p className="small muted mt-4">Demo accounts follow the pattern <code>project.director.imr@aicc.example</code> — see the README for the full list.</p>}
      </form>
    </div>
  );
}
