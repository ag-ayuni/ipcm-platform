"""Outgoing e-mail (SMTP) for IPCM notifications.

* The settings live in EmailSetting (System settings → E-mail notifications); only administrators read or change them.
* The SMTP password is encrypted at rest (Fernet, key derived from DJANGO_SECRET_KEY) and never returned by the API.
* `diagnose()` runs the connection step by step and reports the exact step that failed, the server's own reply and a hint.
* `queue()` is called by `notify()`: after the database commit, e-mail copies are sent in a background thread so that
  approvals never wait for the mail server. Failures are recorded (last_error) and shown in System settings.
"""
import base64
import hashlib
import logging
import smtplib
import socket
import ssl
import threading
import time
from email.utils import formataddr, make_msgid

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.mail import EmailMultiAlternatives, get_connection
from django.db import close_old_connections, transaction
from django.utils import timezone
from django.utils.html import escape

from .models import EmailSetting

log = logging.getLogger("ipcm.mail")
LEVEL_RANK = {"info": 0, "success": 0, "warning": 1, "danger": 2}


# ---------- password at rest ----------
def _fernet():
    key = hashlib.sha256(b"ipcm-smtp-password|" + settings.SECRET_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def encrypt(pw):
    return _fernet().encrypt(pw.encode()).decode() if pw else ""


def decrypt(token):
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken:      # DJANGO_SECRET_KEY changed since the password was saved
        return None


# ---------- configuration ----------
def config(es, override=None):
    """Saved settings, optionally replaced by unsaved form values (for "Send test e-mail" before saving)."""
    o = override or {}
    pw = o.get("password") or None
    c = {"host": (o.get("host", es.host) or "").strip(), "port": int(o.get("port", es.port) or 0),
         "security": o.get("security", es.security), "username": (o.get("username", es.username) or "").strip(),
         "password": pw if pw is not None else decrypt(es.password_enc), "from_email": (o.get("from_email", es.from_email) or "").strip(),
         "from_name": (o.get("from_name", es.from_name) or "").strip(), "reply_to": (o.get("reply_to", es.reply_to) or "").strip(),
         "timeout": int(o.get("timeout", es.timeout) or 20)}
    return c


def _sender(c):
    return formataddr((c["from_name"], c["from_email"])) if c["from_name"] else c["from_email"]


def _connection(c):
    backend = getattr(settings, "IPCM_EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend")
    return get_connection(backend=backend, host=c["host"], port=c["port"], username=c["username"] or None, password=c["password"] or None,
                          use_tls=c["security"] == "starttls", use_ssl=c["security"] == "ssl", timeout=c["timeout"], fail_silently=False)


# ---------- step-by-step test ----------
def _reply(e):
    """The server's own words from an SMTP exception, e.g. 535 5.7.139 Authentication unsuccessful…"""
    code = getattr(e, "smtp_code", None)
    msg = getattr(e, "smtp_error", b"")
    msg = msg.decode(errors="replace") if isinstance(msg, bytes) else str(msg or "")
    return f"{code} {msg}".strip() if code else (msg or str(e) or e.__class__.__name__)


AUTH_HINT = ("Check the user name (usually the full mailbox address) and the password. For Microsoft 365: SMTP AUTH must be enabled for this mailbox "
             "(Microsoft 365 admin center → Users → Mail → Manage email apps → Authenticated SMTP), and accounts with multi-factor sign-in need an app password "
             "or an exception from your IT security policy.")


def diagnose(c, to):
    """Connect, secure, sign in and send one test message, recording every step. Returns a dict for the API."""
    steps = []
    t0 = time.monotonic()

    def step(name, ok, detail="", hint=""):
        steps.append({"step": name, "ok": ok, "detail": detail, "hint": hint, "ms": int((time.monotonic() - t0) * 1000)})
        return ok

    def result(ok):
        bad = next((s for s in steps if not s["ok"]), None)
        return {"ok": ok, "steps": steps, "problem": bad and f"{bad['step']}: {bad['detail']}", "hint": bad and bad["hint"]}

    # 1 — settings complete
    missing = [k for k, lab in (("host", "SMTP server"), ("port", "Port"), ("from_email", "From address")) if not c[k]]
    if missing or not to:
        names = {"host": "SMTP server", "port": "Port", "from_email": "From address"}
        what = ", ".join(names[k] for k in missing) + (", test recipient" if not to else "")
        step("Settings", False, f"Missing: {what}.", "Fill in the missing values, then test again.")
        return result(False)
    if c["password"] is None:
        step("Settings", False, "The saved password can no longer be read — the server's secret key changed since it was saved.", "Enter the password again and save.")
        return result(False)
    step("Settings", True, f"{c['host']}:{c['port']} · {dict(EmailSetting.SECURITY)[c['security']].split(' (')[0]} · from {c['from_email']}")

    # 2 — name lookup
    try:
        addrs = sorted({a[4][0] for a in socket.getaddrinfo(c["host"], c["port"], proto=socket.IPPROTO_TCP)})
        step("Find the server (DNS)", True, f"{c['host']} → {', '.join(addrs[:3])}")
    except socket.gaierror as e:
        step("Find the server (DNS)", False, f"The name “{c['host']}” could not be found ({e.strerror or e}).",
             "Check the spelling of the SMTP server, e.g. smtp.office365.com, and that this server can resolve internet names.")
        return result(False)

    # 3 — connect (and SSL handshake for SSL/TLS)
    ctx = ssl.create_default_context()
    srv = None
    try:
        if c["security"] == "ssl":
            srv = smtplib.SMTP_SSL(c["host"], c["port"], timeout=c["timeout"], context=ctx)
        else:
            srv = smtplib.SMTP(c["host"], c["port"], timeout=c["timeout"])
        banner = (srv.ehlo_resp or b"").decode(errors="replace") if srv.ehlo_resp else ""
        step("Connect", True, f"Connected to {c['host']}:{c['port']}" + (" over SSL/TLS" if c["security"] == "ssl" else "") + (f" — {banner[:120]}" if banner else ""))
    except ConnectionRefusedError:
        step("Connect", False, f"Connection refused on port {c['port']} — nothing accepts mail there.",
             "Check the port: 587 for STARTTLS, 465 for SSL/TLS, 25 for an internal relay. A firewall may also reject it.")
        return result(False)
    except (socket.timeout, TimeoutError):
        step("Connect", False, f"No answer from {c['host']}:{c['port']} within {c['timeout']} seconds.",
             "A firewall is probably blocking outgoing SMTP from the IPCM server, or the port is wrong. Some hosting providers block ports 25/465/587 — ask them to open it.")
        return result(False)
    except ssl.SSLError as e:
        step("Connect", False, f"The secure (SSL/TLS) handshake failed: {e.reason or e}.",
             "This port may expect STARTTLS instead: try Security = STARTTLS with port 587.")
        return result(False)
    except (smtplib.SMTPException, OSError) as e:
        step("Connect", False, f"{e.__class__.__name__}: {_reply(e)}", "Check the server name and port.")
        return result(False)

    try:
        # 4 — greet and secure the connection
        try:
            srv.ehlo()
            feats = ", ".join(sorted(k.upper() for k in srv.esmtp_features)) or "none"
            step("Greet the server (EHLO)", True, f"Server features: {feats}")
        except smtplib.SMTPException as e:
            step("Greet the server (EHLO)", False, _reply(e), "The server rejected the greeting; check that this is an SMTP server.")
            return result(False)
        if c["security"] == "starttls":
            if not srv.has_extn("starttls"):
                step("Secure the connection (STARTTLS)", False, "The server does not offer STARTTLS on this port.",
                     "Use Security = SSL/TLS (port 465), or None only for an internal relay that does not support encryption.")
                return result(False)
            try:
                srv.starttls(context=ctx)
                srv.ehlo()
                step("Secure the connection (STARTTLS)", True, f"Encrypted with {srv.sock.version() if hasattr(srv.sock, 'version') else 'TLS'}")
            except ssl.SSLCertVerificationError as e:
                step("Secure the connection (STARTTLS)", False, f"The server's certificate is not trusted: {e.verify_message or e}.",
                     "The certificate does not match the server name or is self-signed. Use the server name on its certificate (e.g. smtp.office365.com).")
                return result(False)
            except (ssl.SSLError, smtplib.SMTPException) as e:
                step("Secure the connection (STARTTLS)", False, f"STARTTLS failed: {_reply(e)}", "Try Security = SSL/TLS with port 465.")
                return result(False)
        elif c["security"] == "none":
            step("Secure the connection", True, "Not encrypted (Security = None) — use only on an internal network.")

        # 5 — sign in
        if c["username"]:
            if not srv.has_extn("auth"):
                step("Sign in", False, "The server does not offer sign-in (AUTH) on this connection.",
                     "Most servers offer sign-in only after STARTTLS or SSL/TLS — check Security. For an anonymous internal relay, leave the user name empty.")
                return result(False)
            try:
                srv.login(c["username"], c["password"] or "")
                step("Sign in", True, f"Signed in as {c['username']}")
            except smtplib.SMTPAuthenticationError as e:
                step("Sign in", False, f"The server refused the user name or password — {_reply(e)}", AUTH_HINT)
                return result(False)
            except smtplib.SMTPException as e:
                step("Sign in", False, _reply(e), AUTH_HINT)
                return result(False)
        else:
            step("Sign in", True, "No user name — sending without signing in (anonymous relay).")

        # 6 — send
        from email.message import EmailMessage
        m = EmailMessage()
        m["Subject"] = "IPCM test e-mail — outgoing mail works"
        m["From"] = _sender(c)
        m["To"] = to
        if c["reply_to"]:
            m["Reply-To"] = c["reply_to"]
        m["Message-ID"] = make_msgid(domain=c["from_email"].split("@")[-1] or None)
        m.set_content(f"This is a test from IPCM System settings → E-mail notifications.\n\nServer: {c['host']}:{c['port']}\n"
                      f"Sent: {timezone.localtime():%d %b %Y %H:%M}\n\nIf you received it, IPCM can send e-mail notifications.")
        try:
            refused = srv.send_message(m)
            if refused:
                step("Send the test e-mail", False, "; ".join(f"{k}: {v[0]} {v[1].decode(errors='replace') if isinstance(v[1], bytes) else v[1]}" for k, v in refused.items()),
                     "The server refused the recipient. Check the address, or whether the server may send outside your organisation.")
                return result(False)
            step("Send the test e-mail", True, f"Accepted by the server for {to}. Check the inbox (and the junk folder).")
        except smtplib.SMTPSenderRefused as e:
            step("Send the test e-mail", False, f"The From address {c['from_email']} was refused — {_reply(e)}",
                 "The signed-in account must be allowed to send as this address (e.g. Send As permission in Microsoft 365), or use the account's own address as From.")
            return result(False)
        except smtplib.SMTPRecipientsRefused as e:
            step("Send the test e-mail", False, "; ".join(f"{k}: {v[0]} {v[1].decode(errors='replace') if isinstance(v[1], bytes) else v[1]}" for k, v in e.recipients.items()),
                 "The server refused the recipient. Check the address, or whether the server may send outside your organisation.")
            return result(False)
        except smtplib.SMTPDataError as e:
            step("Send the test e-mail", False, f"The message was refused — {_reply(e)}", "The server's policy refused the message; the reply above gives the reason.")
            return result(False)
        except (smtplib.SMTPException, OSError) as e:
            step("Send the test e-mail", False, f"{e.__class__.__name__}: {_reply(e)}", "The connection was lost while sending; test again.")
            return result(False)
        return result(True)
    finally:
        try:
            srv.quit()
        except Exception:      # noqa: BLE001 — closing after an error
            try:
                srv.close()
            except Exception:  # noqa: BLE001  # nosec B110 — closing a broken connection; nothing to report
                pass


# ---------- notification e-mails ----------
def _roles_of(user, project_id, memberships):
    r = set(memberships.get((user.pk, project_id), [])) if project_id else {x for (u, _), roles in memberships.items() if u == user.pk for x in roles}
    if user.global_role:
        r.add(user.global_role)
    return r


def wants_email(user, user_roles, role_on):
    """Per-person switch first (Always / Never), then the role switches (System settings → E-mail notifications)."""
    if user.email_notifications == "off":
        return False
    if user.email_notifications == "on":
        return True
    return bool(user_roles & role_on) or (user.is_superuser and "ADMIN" in role_on)


def queue(notifications):
    """Called by notify(): the e-mail each notification stands for. E-mail on → sent after the commit, in the background, and
    each row is marked sent / failed. E-mail off → the row keeps the e-mail it would have sent (simulated), so the flow can be
    checked before e-mail is switched on. Rows for people who get no e-mail (switched off, no address, below the minimum
    level) are marked skipped with the reason."""
    if not notifications:
        return
    from apps.accounts import roles as R
    from apps.accounts.models import ProjectMembership, User
    from .models import Notification
    es = EmailSetting.objects.filter(pk=1).first()
    on = bool(es and es.enabled)
    role_on = {c for c, r in R.all_roles().items() if r["email_notify"] and r["is_active"]}
    floor = LEVEL_RANK.get(es.min_level if es else "info", 0)
    users = {u.pk: u for u in User.objects.filter(pk__in={n.user_id for n in notifications}).only(
        "id", "email", "full_name", "is_active", "is_superuser", "global_role", "email_notifications")}      # fresh switches, not the caller's copies
    mem = {}
    for u, p, r in ProjectMembership.objects.filter(user_id__in=users).values_list("user_id", "project_id", "role"):
        mem.setdefault((u, p), []).append(r)
    base = (es.app_url or "").rstrip("/") if es else ""
    jobs, rows = [], []
    for n in notifications:
        u = users.get(n.user_id)
        why = ("no e-mail address" if not u or not u.email else "inactive account" if not u.is_active
               else f"below the minimum level ({es.get_min_level_display().lower()})" if LEVEL_RANK.get(n.level, 0) < floor
               else "" if wants_email(u, _roles_of(u, n.project_id, mem), role_on) else "e-mail switched off for this person or role")
        n.email_to = (u.email if u else "")[:254]
        if why:
            n.email_status, n.email_note = "skipped", why
        elif not on:
            n.email_status, n.email_note = "simulated", "E-mail notifications are off in System settings — this e-mail would be sent"
        else:
            n.email_status, n.email_note = "queued", ""
            jobs.append({"id": n.pk, "to": u.email, "name": u.full_name, "title": n.title, "body": n.body, "level": n.level, "cc": n.cc,
                         "project": f"{n.project.code} · {n.project.name}" if n.project_id else "", "link": f"{base}{n.link}" if base and n.link else ""})
        if n.pk:
            rows.append(n)
    if rows:
        Notification.objects.bulk_update(rows, ["email_status", "email_to", "email_note"])
    if not jobs:
        return
    cfg = config(es)
    if getattr(settings, "IPCM_EMAIL_ASYNC", True):
        transaction.on_commit(lambda: threading.Thread(target=_send, args=(cfg, jobs, True), name="ipcm-mail", daemon=True).start())
    else:
        transaction.on_commit(lambda: _send(cfg, jobs, False))


LEVEL_WORD = {"danger": "Urgent", "warning": "Attention", "success": "Done", "info": "For your information"}


def _message(c, j):
    lines = [f"Dear {j['name']},", ""] + (["For your information (CC)."] if j.get("cc") else []) + [j["title"]] + ([j["body"]] if j["body"] else []) + ([f"Project: {j['project']}"] if j["project"] else [])
    if j["link"]:
        lines += ["", f"Open in IPCM: {j['link']}"]
    lines += ["", "— IPCM · Integrated Project Controls & Constraint Management", "This e-mail repeats a notification in IPCM. Please do not reply unless a reply address is given."]
    colour = {"danger": "#dc2626", "warning": "#d97706", "success": "#16a34a"}.get(j["level"], "#2563eb")
    html = (f"<div style=\"font-family:Segoe UI,Arial,sans-serif;font-size:14px;color:#0f172a;max-width:560px\">"
            f"<p>Dear {escape(j['name'])},</p>" + ("<p style=\"color:#64748b\">For your information (CC).</p>" if j.get("cc") else "")
            + f""
            f"<div style=\"border-left:4px solid {colour};padding:8px 14px;background:#f8fafc;border-radius:6px\">"
            f"<div style=\"font-size:12px;color:{colour};font-weight:700;text-transform:uppercase\">{LEVEL_WORD.get(j['level'], '')}</div>"
            f"<div style=\"font-weight:700;font-size:16px;margin:2px 0\">{escape(j['title'])}</div>"
            + (f"<div>{escape(j['body'])}</div>" if j["body"] else "")
            + (f"<div style=\"color:#64748b;margin-top:4px\">Project: {escape(j['project'])}</div>" if j["project"] else "")
            + "</div>"
            + (f"<p><a href=\"{escape(j['link'])}\" style=\"display:inline-block;background:#2563eb;color:#fff;padding:8px 16px;border-radius:8px;text-decoration:none\">Open in IPCM</a></p>" if j["link"] else "")
            + "<p style=\"color:#64748b;font-size:12px\">IPCM · Integrated Project Controls &amp; Constraint Management — this e-mail repeats a notification in IPCM.</p></div>")
    m = EmailMultiAlternatives(subject=(f"[IPCM] For information: {j['title']}" if j.get("cc") else f"[IPCM] {j['title']}")[:180], body="\n".join(lines), from_email=_sender(c), to=[j["to"]],
                               reply_to=[c["reply_to"]] if c["reply_to"] else None)
    m.attach_alternative(html, "text/html")
    return m


def _send(cfg, jobs, in_thread):
    if in_thread:
        close_old_connections()
    err = None
    try:
        if cfg["password"] is None:
            raise RuntimeError("The saved SMTP password can no longer be read (the server's secret key changed). Enter it again in System settings.")
        with _connection(cfg) as conn:
            conn.send_messages([_message(cfg, j) for j in jobs])
    except Exception as e:  # noqa: BLE001 — any failure is recorded for the administrator
        err = f"{e.__class__.__name__}: {_reply(e)}"
        log.warning("notification e-mail failed: %s", err)
    try:
        now = timezone.now()
        from .models import Notification
        ids = [j["id"] for j in jobs if j.get("id")]
        if err:
            EmailSetting.objects.filter(pk=1).update(last_error=f"{len(jobs)} e-mail(s) not sent — {err}"[:2000], last_error_at=now)
            Notification.objects.filter(pk__in=ids).update(email_status="failed", email_note=err[:300])
        else:
            EmailSetting.objects.filter(pk=1).update(last_sent_at=now)
            Notification.objects.filter(pk__in=ids).update(email_status="sent", email_note=f"Sent {timezone.localtime(now):%d %b %Y %H:%M}")
    finally:
        if in_thread:
            close_old_connections()
