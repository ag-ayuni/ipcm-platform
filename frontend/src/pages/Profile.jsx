import { useState } from "react";
import { KeyRound, Palette, ShieldCheck } from "lucide-react";
import { api, errorText, tokens } from "../api";
import { useAuth, useToast } from "../auth";
import { Card, Field, FormSection, Pill } from "../components/ui";

function scorePw(p) {
  if (!p) return 0;
  let s = Math.min(2, Math.floor(p.length / 6));
  if (/[a-z]/.test(p) && /[A-Z]/.test(p)) s++;
  if (/\d/.test(p)) s++;
  if (/[^\w]/.test(p)) s++;
  return Math.min(4, p.length < 10 ? Math.min(s, 1) : s - 1);
}
const PW = [["Too short", "bad"], ["Weak", "bad"], ["Fair", "warn"], ["Good", "ok"], ["Strong", "ok"]];

export default function Profile() {
  const { user, setTheme, refreshMe } = useAuth();
  const toast = useToast();
  const [pw, setPw] = useState({ current: "", new: "" });
  const [confirm, setConfirm] = useState("");
  const strength = scorePw(pw.new);
  const change = async (e) => {
    e.preventDefault();
    if (pw.new !== confirm) return toast("The new passwords do not match", "bad");
    try { const { data } = await api.post("/auth/change-password/", pw); if (data.access) tokens.set(data.access, data.refresh); toast("Use the new password next time you sign in. Your other sessions were signed out for safety.", "ok", { title: "Password changed" }); setPw({ current: "", new: "" }); setConfirm(""); await refreshMe?.(); }
    catch (x) { toast(errorText(x), "bad"); }
  };
  return (
    <>
      {user.must_change_password && <div className="banner warn mb-3" role="alert"><span><b>Choose your own password to continue.</b> Your password was set by an administrator; the rest of IPCM opens once you change it below.</span></div>}
      <h2>{user.full_name}</h2>
      <p className="lead">{user.email} · {user.job_title}</p>
      <div className="grid2">
        <Card title="Access">
          {user.global_role && <p><Pill tone="brand">{user.global_role_label}</Pill> on every project</p>}
          {user.memberships.map((m) => <div key={m.project_id} className="trow"><span>{m.code}</span><span>{m.role_label} — {m.name}</span></div>)}
          {!user.global_role && !user.memberships.length && <p className="muted">No project access yet.</p>}
        </Card>
        <Card title={<><Palette size={17} />Theme</>}>
          {[["horizon", "Horizon — blue on white", "#2563eb"], ["desert", "Desert — teal on sand", "#0f766e"]].map(([k, l, c]) => (
            <label key={k} className="check mb-2"><input type="radio" name="theme" checked={user.theme === k} onChange={() => setTheme(k)} /><span className="row"><span className="swatch" style={{ background: c }} />{l}</span></label>
          ))}
        </Card>
        <FormSection icon={KeyRound} title="Change password" desc="At least 10 characters. Changing it signs out your other sessions." i={2}>
          <form onSubmit={change} className="form c2">
            <Field label="Current password" required htmlFor="pwc" full><input id="pwc" className="input" type="password" autoComplete="current-password" maxLength={256} value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} required /></Field>
            <Field label="New password" required htmlFor="pwn" hint={pw.new ? <span className={`t-${PW[strength][1]}`}>Strength: {PW[strength][0]}</span> : "Use a long passphrase"}><input id="pwn" className="input" type="password" autoComplete="new-password" maxLength={256} value={pw.new} onChange={(e) => setPw({ ...pw, new: e.target.value })} required minLength={10} />
              <div className="bar mt-1" style={{ height: 6 }} aria-hidden="true"><i className={`s-${["unc", "unc", "ctl", "ok", "ok"][strength]}`} style={{ width: `${(strength + 1) * 20}%` }} /></div></Field>
            <Field label="Repeat new password" required htmlFor="pwr" hint={confirm && confirm !== pw.new ? <span className="t-bad">Does not match</span> : null}><input id="pwr" className="input" type="password" autoComplete="new-password" maxLength={256} value={confirm} onChange={(e) => setConfirm(e.target.value)} required /></Field>
            <div className="full"><button type="submit" className="btn primary" disabled={!pw.current || pw.new.length < 10 || pw.new !== confirm}><ShieldCheck />Change password</button></div>
          </form>
        </FormSection>
      </div>
    </>
  );
}
