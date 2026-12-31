import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, CircleX, Inbox, Mail, Send, Server, UserCheck, Users } from "lucide-react";
import { useEffect, useState } from "react";
import { api, errorText } from "../../api";
import { useAuth, useToast } from "../../auth";
import { Field, FormSection, Loading, Pagination, Pill } from "../../components/ui";
import { useDebounce } from "../../hooks";
import { focusFirst, serverFieldErrors } from "../../validation";
import { fdt } from "../../utils";

/* Well-known servers — fill the connection fields in one click; everything stays editable. */
const PRESETS = [
  ["Microsoft 365", { host: "smtp.office365.com", port: 587, security: "starttls" }],
  ["Google Workspace", { host: "smtp.gmail.com", port: 587, security: "starttls" }],
];
const FIELDS = ["enabled", "host", "port", "security", "username", "from_email", "from_name", "reply_to", "timeout", "app_url", "roles", "min_level"];
const TEST_FIELDS = ["host", "port", "security", "username", "from_email", "from_name", "reply_to", "timeout"];

/** System settings → E-mail notifications (SMTP): its own save, and a step-by-step connection test with the values on screen. */
export default function EmailSettings() {
  const { user } = useAuth();
  const toast = useToast();
  const { data, refetch } = useQuery({ queryKey: ["email-settings"], queryFn: () => api.get("/settings/email/").then((r) => r.data) });
  const [f, setF] = useState(null);
  const [pw, setPw] = useState("");
  const [clearPw, setClearPw] = useState(false);
  const [errs, setErrs] = useState({});
  const [busy, setBusy] = useState(false);
  const [to, setTo] = useState(user?.email || "");
  const [test, setTest] = useState(null);
  const [testing, setTesting] = useState(false);
  useEffect(() => { if (data) setF(Object.fromEntries(FIELDS.map((k) => [k, data[k]]))); }, [data]);
  if (!f) return <Loading />;
  const set = (k, v) => { setF({ ...f, [k]: v }); if (errs[k]) setErrs(({ [k]: _, ...r }) => r); };
  const inp = (k, extra = {}) => ({ id: `em_${k}`, className: "input", value: f[k] ?? "", "aria-invalid": !!errs[k] || undefined, onChange: (e) => set(k, e.target.value), ...extra });
  const dirty = FIELDS.some((k) => JSON.stringify(f[k]) !== JSON.stringify(data[k])) || !!pw || clearPw;

  const check = (forTest) => {
    const e = {};
    if ((f.enabled || forTest) && !f.host?.trim()) e.host = "Enter the SMTP server, e.g. smtp.office365.com.";
    else if (f.host && !/^[A-Za-z0-9.-]+$/.test(f.host.trim())) e.host = "Enter the server name only — no http://, spaces or port.";
    const p = Number(f.port);
    if (!Number.isInteger(p) || p < 1 || p > 65535) e.port = "Enter a port between 1 and 65535 — usually 587 (STARTTLS) or 465 (SSL/TLS).";
    if ((f.enabled || forTest) && !f.from_email?.trim()) e.from_email = "Enter the address e-mails are sent from.";
    const mailRe = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (f.from_email && !mailRe.test(f.from_email.trim())) e.from_email = "This is not a valid e-mail address.";
    if (f.reply_to && !mailRe.test(f.reply_to.trim())) e.reply_to = "This is not a valid e-mail address.";
    const t = Number(f.timeout);
    if (!Number.isInteger(t) || t < 5 || t > 120) e.timeout = "Timeout must be between 5 and 120 seconds.";
    if (f.app_url && !/^https?:\/\/[^\s]+$/.test(f.app_url.trim())) e.app_url = "Enter the full address, e.g. https://ayn-ipcm.onrender.com";
    if (f.enabled && !f.roles?.length) e.roles = "Choose at least one role to receive e-mails.";
    if (forTest && !mailRe.test(to.trim())) e.to = "Enter the address that should receive the test.";
    setErrs(e);
    if (Object.keys(e).length) { focusFirst(e, (k) => `em_${k}`); return false; }
    return true;
  };

  const save = async () => {
    if (!check(false)) { toast("Some values need attention — see the highlighted fields.", "bad", { title: "E-mail settings not saved" }); return; }
    setBusy(true);
    try {
      await api.put("/settings/email/", { ...f, port: Number(f.port), timeout: Number(f.timeout), ...(pw ? { password: pw } : {}), ...(clearPw ? { clear_password: true } : {}) });
      setPw(""); setClearPw(false);
      toast(f.enabled ? `E-mail copies of notifications go to: ${f.roles.map((r) => data.role_options.find((o) => o[0] === r)?.[1] || r).join(", ")}.` : "Saved. E-mail sending is switched off.", "ok", { title: "E-mail settings saved" });
      await refetch();
    } catch (x) { setErrs(Object.fromEntries(Object.entries(serverFieldErrors(x)).map(([k, v]) => [k, v]))); toast(errorText(x), "bad", { title: "E-mail settings not saved" }); }
    finally { setBusy(false); }
  };

  const runTest = async () => {
    if (!check(true)) return;
    setTesting(true); setTest(null);
    try {
      const body = { to: to.trim(), ...Object.fromEntries(TEST_FIELDS.map((k) => [k, f[k]])), port: Number(f.port), timeout: Number(f.timeout), ...(pw ? { password: pw } : {}) };
      const r = await api.post("/settings/email/test/", body, { timeout: (Number(f.timeout) + 15) * 4000 });
      setTest(r.data);
      toast(r.data.ok ? { tone: "ok", title: "Test e-mail sent", text: `The server accepted it for ${r.data.to}. Check the inbox (and the junk folder).` }
        : { tone: "bad", title: "E-mail test failed", text: r.data.problem });
      refetch();
    } catch (x) { setErrs(serverFieldErrors(x)); toast(errorText(x), "bad", { title: "Test not run" }); }
    finally { setTesting(false); }
  };

  const failed = test?.steps?.find((s) => !s.ok);
  return (
    <div className="mt-4">
      <h2 className="m-0" id="email">E-mail notifications</h2>
      <p className="lead">Send an e-mail copy of IPCM notifications (approvals, returns, acceptance decisions, escalations…) to the roles you choose. Prepare the mail server here and test it — sending starts only when you switch it on.</p>
      <div className={`banner ${data.enabled ? (data.last_error && (!data.last_sent_at || data.last_error_at > data.last_sent_at) ? "bad" : "ok") : ""}`}>
        <span className="row"><Mail size={18} /><span>
          <b>{data.enabled ? "E-mail sending is on" : "E-mail sending is off"}</b>
          {data.last_test_at && <> · last test {fdt(data.last_test_at)}: {data.last_test_ok ? <b style={{ color: "var(--ok)" }}>passed</b> : <><b style={{ color: "var(--bad)" }}>failed</b> — {data.last_test_message}</>}</>}
          {data.last_sent_at && <> · last e-mail sent {fdt(data.last_sent_at)}</>}
          {data.last_error && (!data.last_sent_at || data.last_error_at > data.last_sent_at) && <><br /><b style={{ color: "var(--bad)" }}>Last sending problem ({fdt(data.last_error_at)}):</b> {data.last_error}</>}
        </span></span>
      </div>

      <FormSection icon={Server} title="Mail server (SMTP)" desc="The account IPCM signs in with to send e-mails" i={0}
        aside={<span className="row" style={{ gap: 6 }}>{PRESETS.map(([n, v]) => <button key={n} type="button" className="btn sm" onClick={() => setF({ ...f, ...v })}>{n}</button>)}</span>}>
        <div className="form">
          <Field label="Send e-mails" full><label className="check"><input id="em_enabled" type="checkbox" checked={!!f.enabled} onChange={(e) => set("enabled", e.target.checked)} />
            Send an e-mail copy of notifications to the selected roles</label></Field>
          <Field label="SMTP server" required={f.enabled} hint="e.g. smtp.office365.com" htmlFor="em_host" error={errs.host}><input {...inp("host", { placeholder: "smtp.office365.com", autoComplete: "off", spellCheck: false })} /></Field>
          <Field label="Port" required htmlFor="em_port" error={errs.port} hint="587 for STARTTLS · 465 for SSL/TLS · 25 for an internal relay"><input {...inp("port", { type: "number", inputMode: "numeric" })} /></Field>
          <Field label="Security" htmlFor="em_security"><select {...inp("security")}>{data.security_options.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></Field>
          <Field label="Timeout (seconds)" htmlFor="em_timeout" error={errs.timeout} hint="How long to wait for the server"><input {...inp("timeout", { type: "number", inputMode: "numeric" })} /></Field>
          <Field label="User name" htmlFor="em_username" hint="Usually the full mailbox address; leave empty for an anonymous internal relay"><input {...inp("username", { autoComplete: "off", spellCheck: false })} /></Field>
          <Field label="Password" htmlFor="em_password" error={errs.password}
            hint={data.password_set ? (data.password_readable ? "A password is saved (encrypted). Leave empty to keep it." : "The saved password can no longer be read — enter it again.") : "Stored encrypted; never shown again after saving."}>
            <input id="em_password" className="input" type="password" autoComplete="new-password" value={pw} placeholder={data.password_set ? "•••••••• saved" : ""} onChange={(e) => { setPw(e.target.value); if (e.target.value) setClearPw(false); }} />
            {data.password_set && <label className="check small mt-1"><input type="checkbox" checked={clearPw} onChange={(e) => { setClearPw(e.target.checked); if (e.target.checked) setPw(""); }} />Remove the saved password</label>}
          </Field>
          <Field label="From address" required={f.enabled} htmlFor="em_from_email" error={errs.from_email} hint="The signed-in account must be allowed to send as this address"><input {...inp("from_email", { type: "email", placeholder: "ipcm@aicc.example" })} /></Field>
          <Field label="From name" htmlFor="em_from_name"><input {...inp("from_name", { placeholder: "IPCM" })} /></Field>
          <Field label="Reply-to address" htmlFor="em_reply_to" error={errs.reply_to} hint="Optional — where replies go"><input {...inp("reply_to", { type: "email" })} /></Field>
          <Field label="IPCM address (for links)" htmlFor="em_app_url" error={errs.app_url} hint="E-mails link to the page of each notification">
            <div className="row" style={{ gap: 6 }}><input {...inp("app_url", { placeholder: "https://ayn-ipcm.onrender.com" })} />
              <button type="button" className="btn sm" onClick={() => set("app_url", window.location.origin)}>Use this address</button></div>
          </Field>
        </div>
      </FormSection>

      <FormSection icon={Users} title="Who receives e-mails — by role" desc="A person receives an e-mail when one of their roles — on the notification's project, or their global role — is ticked, unless their personal switch below says otherwise" i={1}>
        <div className="form">
          <Field label="Roles" full error={errs.roles} htmlFor="em_roles">
            <div id="em_roles" className="row" style={{ flexWrap: "wrap", gap: "6px 16px" }}>
              {data.role_options.map(([k, l]) => <label key={k} className="check"><input type="checkbox" checked={f.roles?.includes(k) || false}
                onChange={(e) => set("roles", e.target.checked ? [...(f.roles || []), k] : (f.roles || []).filter((x) => x !== k))} />{l}</label>)}
            </div>
            <div className="row mt-1" style={{ gap: 6 }}><button type="button" className="btn sm ghost" onClick={() => set("roles", data.role_options.map((o) => o[0]))}>All roles</button>
              <button type="button" className="btn sm ghost" onClick={() => set("roles", ["PD", "PCM", "VP", "CEO", "BOARD"])}>Approvers only</button></div>
          </Field>
          <Field label="Which notifications" htmlFor="em_min_level"><select {...inp("min_level")}>{data.level_options.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></Field>
        </div>
      </FormSection>

      <div className="row end">
        <button className="btn ghost" disabled={!dirty || busy} onClick={() => { setF(Object.fromEntries(FIELDS.map((k) => [k, data[k]]))); setPw(""); setClearPw(false); setErrs({}); }}>Discard changes</button>
        <button className="btn primary" disabled={!dirty || busy} onClick={save}>{busy ? "Saving…" : "Save e-mail settings"}</button>
      </div>

      <PeopleSwitches roleLabel={(c) => data.role_options.find((o) => o[0] === c)?.[1] || c} counts={data.user_overrides} onChange={refetch} />
      <Outbox enabled={data.enabled} />

      <FormSection icon={Send} title="Test the connection" desc="Uses the values on screen — saved or not — and sends one test e-mail. Every step is checked so you see exactly where it fails." i={2}>
        <div className="form">
          <Field label="Send the test to" htmlFor="em_to" error={errs.to}><input id="em_to" className="input" type="email" value={to} onChange={(e) => { setTo(e.target.value); if (errs.to) setErrs(({ to: _, ...r }) => r); }} /></Field>
          <Field label={"\u00a0"}><button type="button" className="btn primary" disabled={testing} onClick={runTest}><Send size={15} />{testing ? "Testing…" : "Send test e-mail"}</button></Field>
        </div>
        {test && (
          <div className="mt-2" aria-live="polite">
            <div className={`banner ${test.ok ? "ok" : "bad"}`}><span className="row">{test.ok ? <CheckCircle2 size={18} /> : <CircleX size={18} />}<span>
              {test.ok ? <><b>Test passed.</b> The server accepted the e-mail for {test.to}. Check the inbox (and the junk folder).</>
                : <><b>Test failed at “{failed?.step}”.</b> {failed?.detail}{failed?.hint && <><br /><b>What to do:</b> {failed.hint}</>}</>}
            </span></span></div>
            <ol className="mailsteps">
              {test.steps.map((s) => <li key={s.step} className={s.ok ? "ok" : "bad"}>
                {s.ok ? <CheckCircle2 size={16} /> : <CircleX size={16} />}<div><b>{s.step}</b> <span className="muted small">{s.ms} ms</span><br /><span className="small">{s.detail}</span></div>
              </li>)}
            </ol>
          </div>
        )}
      </FormSection>
    </div>
  );
}

/** Per-person switch: Follow the role (default) · Always · Never — saved at once. */
function PeopleSwitches({ roleLabel, counts, onChange }) {
  const toast = useToast();
  const [q, setQ] = useState("");
  const [only, setOnly] = useState("");
  const [page, setPage] = useState(1);
  const [size, setSize] = useState(10);
  const dq = useDebounce(q);
  const { data, refetch } = useQuery({ queryKey: ["email-people", dq, only, page, size],
    queryFn: () => api.get("/users/", { params: { q: dq || undefined, email_notifications: only || undefined, status: "active", page, page_size: size } }).then((r) => r.data) });
  const setSwitch = async (u, val) => {
    try {
      await api.patch(`/users/${u.id}/`, { email_notifications: val });
      toast(val === "role" ? `${u.full_name} now follows the switches of their roles.` : val === "on" ? `${u.full_name} receives e-mail copies of all their notifications, whatever their role.` : `${u.full_name} will not receive notification e-mails.`, "ok", { title: "E-mail switch saved" });
      refetch(); onChange();
    } catch (x) { toast(errorText(x), "bad", { title: "Switch not saved" }); }
  };
  return (
    <FormSection icon={UserCheck} title="Who receives e-mails — by person" desc="Override the role switches for specific people: Always, or Never. Saved immediately." i={2}
      aside={<span className="small muted">{counts?.on ?? 0} always · {counts?.off ?? 0} never</span>}>
      <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
        <input className="input" style={{ maxWidth: 320 }} placeholder="Search name, e-mail or job title" aria-label="Search people" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
        <select className="select w-auto" aria-label="Show" value={only} onChange={(e) => { setOnly(e.target.value); setPage(1); }}>
          <option value="">Everyone</option><option value="on">Always</option><option value="off">Never</option><option value="role">Follow the role</option></select>
      </div>
      {!data ? <Loading /> : <div className="tablewrap mh-none mt-2"><table className="dt">
        <thead><tr><th>Person</th><th>Roles</th><th>E-mail copies</th></tr></thead>
        <tbody>{data.results.map((u) => <tr key={u.id}>
          <td><b>{u.full_name}</b><br /><span className="small muted">{u.email}</span></td>
          <td className="small">{[u.global_role && roleLabel(u.global_role), ...u.memberships.map((m) => `${roleLabel(m.role)} (${m.code})`)].filter(Boolean).join(" · ") || <span className="muted">—</span>}</td>
          <td><select className="select w-auto" aria-label={`E-mail copies for ${u.full_name}`} value={u.email_notifications} onChange={(e) => setSwitch(u, e.target.value)}>
            <option value="role">Follow the role</option><option value="on">Always</option><option value="off">Never</option></select>
            {u.email_notifications !== "role" && <Pill tone={u.email_notifications === "on" ? "ok" : "warn"}>{u.email_notifications === "on" ? "Always" : "Never"}</Pill>}</td>
        </tr>)}</tbody></table>
        {!data.results.length && <p className="muted small" style={{ padding: 12 }}>Nobody matches.</p>}</div>}
      {data && <Pagination data={data} pageSize={size} onPage={setPage} onSize={(z) => { setSize(z); setPage(1); }} />}
    </FormSection>
  );
}

const OUT_TONE = { simulated: "brand", sent: "ok", failed: "bad", queued: "warn", skipped: "" };

/** The e-mails the in-app notifications stand for: simulated while e-mail is off, then sent / failed. */
function Outbox({ enabled }) {
  const [st, setSt] = useState("");
  const [q, setQ] = useState("");
  const dq = useDebounce(q);
  const { data } = useQuery({ queryKey: ["email-outbox", st, dq], refetchInterval: 30000,
    queryFn: () => api.get("/settings/email/outbox/", { params: { status: st || undefined, q: dq || undefined } }).then((r) => r.data) });
  const c = data?.counts || {};
  return (
    <FormSection icon={Inbox} title="Notification e-mails" i={2}
      desc={enabled ? "Every notification and the e-mail sent for it — the latest 200." : "E-mail is off: every notification still records the e-mail it would send (To or CC, address, subject), so you can check who would receive what before switching e-mail on."}
      aside={<span className="small muted">{enabled ? `${c.sent ?? 0} sent · ${c.failed ?? 0} failed` : `${c.simulated ?? 0} simulated`} · {c.skipped ?? 0} skipped</span>}>
      <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
        <input className="input" style={{ maxWidth: 320 }} placeholder="Search subject, person or address" aria-label="Search e-mails" value={q} onChange={(e) => setQ(e.target.value)} />
        <select className="select w-auto" aria-label="Status" value={st} onChange={(e) => setSt(e.target.value)}>
          <option value="">Any status</option><option value="simulated">Simulated (e-mail off)</option><option value="sent">Sent</option><option value="failed">Failed</option><option value="queued">Sending</option><option value="skipped">Skipped</option></select>
      </div>
      {!data ? <Loading /> : <div className="tablewrap mt-2" style={{ maxHeight: 420 }}><table className="dt">
        <thead><tr><th>When</th><th>To</th><th>Subject</th><th>E-mail</th></tr></thead>
        <tbody>{data.results.map((r) => <tr key={r.id}>
          <td className="nowrap small">{fdt(r.at)}</td>
          <td><Pill tone={r.cc ? "" : "brand"}>{r.cc ? "CC" : "To"}</Pill> <b>{r.name}</b><br /><span className="small muted">{r.to || "no address"}</span></td>
          <td className="small"><b>{r.cc ? "For information: " : ""}{r.title}</b>{r.body && <><br /><span className="muted">{r.body}</span></>}</td>
          <td className="small"><Pill tone={OUT_TONE[r.status]}>{r.status_label}</Pill>{r.note && r.status !== "simulated" && <><br /><span className="muted">{r.note}</span></>}</td>
        </tr>)}</tbody></table>
        {!data.results.length && <p className="muted small" style={{ padding: 12 }}>No notification e-mails yet.</p>}</div>}
    </FormSection>
  );
}
