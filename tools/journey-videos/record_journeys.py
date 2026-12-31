"""Record the three Guided-journey videos from the real IPCM screens.

The script signs in as each role in turn and does the real work in the browser — import the 4-month look-ahead, set the
action date, create the task and its subtasks, update progress to 100 %, send the closure request, the PCM's decision and
the release of the amount; then the No Issue confirmation cycle — while the screen is
recorded without loss. A visible pointer,
the step title and the person signed in are drawn over the page. Each step's start time is written to WebVTT chapter and
caption files, and the recordings are encoded to small AV1 MP4 files with ffmpeg.

Prepare a database first (see README.md in this folder), start IPCM, then:
    python record_journeys.py --base http://127.0.0.1:4173 --files /path/to/imr-excel-files --out ../../frontend/public/journeys
"""
import argparse
import asyncio
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from zoneinfo import ZoneInfo

from playwright.async_api import async_playwright

PW = os.environ.get("JOURNEY_PASSWORD", "Ipcm@Demo2026")            # the password each person chooses at first sign-in
FIRST_PW = os.environ.get("JOURNEY_FIRST_PASSWORD", "Welcome@IPCM27")  # the temporary password the administrator sets
ADMIN = (os.environ.get("ADMIN_EMAIL", "system.administrator@aicc.example"), os.environ.get("ADMIN_PASSWORD", "Ufuq@2026"))
# The people of the videos — created on screen in video 0, then doing the work in videos 1 and 2.
# key: (e-mail, full name, job title, project role, department)
PEOPLE = {
    "PD": ("adam.reed@aicc.example", "Adam Reed", "Project Director", "PD", ""),
    "PCM": ("lena.park@aicc.example", "Lena Park", "Project Controls Manager", "PCM", ""),
    "PM": ("marco.silva@aicc.example", "Marco Silva", "Project Manager", "PM", ""),
    "PO": ("nora.fischer@aicc.example", "Nora Fischer", "Procurement Officer", "SITE", "Procurement"),
    "PE": ("sam.patel@aicc.example", "Sam Patel", "Procurement Engineer", "SITE", "Procurement"),
}
ACC = {k: (v[0], v[1], v[2]) for k, v in PEOPLE.items()}
NAME = {k: f"{v[1]} · {v[2]}" for k, v in PEOPLE.items()}
TZ = os.environ.get("JOURNEY_TZ", "Asia/Riyadh")   # IPCM's TIME_ZONE: the browser and the dates the script types use it too
W, H, FPS = 1440, 900, 24

# Pointer, step card and person badge drawn over the real page (kept across reloads with sessionStorage).
OVERLAY = r"""
(() => {
  const css = `#jv-cur{position:fixed;left:0;top:0;width:22px;height:22px;z-index:2147483647;pointer-events:none;transition:transform .05s linear;filter:drop-shadow(0 2px 3px rgba(0,0,0,.35))}
  #jv-cur.down::after{content:"";position:absolute;left:-14px;top:-14px;width:28px;height:28px;border-radius:50%;background:rgba(37,99,235,.35);animation:jvr .45s ease-out}
  @keyframes jvr{from{transform:scale(.3);opacity:1}to{transform:scale(1.6);opacity:0}}
  #jv-card{position:fixed;left:18px;bottom:18px;z-index:2147483646;pointer-events:none;display:flex;align-items:center;gap:12px;
    padding:10px 18px 10px 10px;border-radius:14px;background:rgba(15,23,42,.92);color:#fff;font:600 15px/1.3 system-ui,Segoe UI,Arial;box-shadow:0 10px 30px rgba(0,0,0,.3);max-width:520px}
  #jv-card b{display:grid;place-items:center;min-width:34px;height:34px;border-radius:10px;background:#2563eb;font-size:17px}
  #jv-card small{display:block;font-weight:500;color:#93c5fd;font-size:12.5px;margin-top:2px}
  /* the page's own fades and ambient animations are held still: each one costs as much as a whole new screen */
  *,*::before,*::after{animation-duration:.001s!important;animation-delay:0s!important;animation-iteration-count:1!important;transition-duration:0s!important;transition-delay:0s!important}
  #jv-cur{transition-duration:.05s!important} #jv-cur.down::after{animation-duration:.45s!important}`;
  const add = () => {
    if (!document.body || document.getElementById('jv-cur')) return;
    const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
    const c = document.createElement('div'); c.id = 'jv-cur';
    c.innerHTML = '<svg viewBox="0 0 24 24" width="22" height="22"><path d="M3 2l7 19 2.6-7.4L20 11z" fill="#fff" stroke="#0f172a" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    document.body.appendChild(c);
    const p = JSON.parse(sessionStorage.getItem('jv-pos') || '[720,450]'); c.style.transform = `translate(${p[0]}px,${p[1]}px)`;
    window.__jvCard();
  };
  window.__jvCard = () => {
    const s = JSON.parse(sessionStorage.getItem('jv-card') || 'null'); let el = document.getElementById('jv-card');
    if (!s) { el && el.remove(); return; }
    if (!el) { el = document.createElement('div'); el.id = 'jv-card'; document.body.appendChild(el); }
    el.innerHTML = `<b>${s.n}</b><span>${s.t}<small>${s.who}</small></span>`;
  };
  document.addEventListener('mousemove', (e) => { const c = document.getElementById('jv-cur'); if (c) c.style.transform = `translate(${e.clientX}px,${e.clientY}px)`;
    sessionStorage.setItem('jv-pos', JSON.stringify([e.clientX, e.clientY])); }, true);
  document.addEventListener('mousedown', () => { const c = document.getElementById('jv-cur'); if (c) { c.classList.remove('down'); void c.offsetWidth; c.classList.add('down'); } }, true);
  document.addEventListener('DOMContentLoaded', add); if (document.readyState !== 'loading') add();
  const watch = () => document.documentElement ? new MutationObserver(add).observe(document.documentElement, { childList: true }) : setTimeout(watch, 20);
  watch();
})();
"""


class Rec:
    """One recording: the page, the pointer, and the chapter / caption timeline."""

    def __init__(self, page, base):
        self.p, self.base, self.t0 = page, base, time.monotonic()
        self.x, self.y = W / 2, H / 2
        self.chapters, self.captions = [], []

    def now(self):
        return time.monotonic() - self.t0

    async def wait(self, ms):
        await self.p.wait_for_timeout(ms)

    async def chapter(self, title, who, caption):
        n = len(self.chapters) + 1
        self.chapters.append({"n": n, "title": title, "who": who, "start": self.now()})
        await self.p.evaluate("([n,t,w]) => { sessionStorage.setItem('jv-card', JSON.stringify({n, t, who: w})); window.__jvCard && window.__jvCard(); }", [n, title, who])
        await self.say(caption)
        await self.wait(1400)

    async def say(self, text):
        t = self.now()
        if self.captions:
            self.captions[-1]["end"] = t
        self.captions.append({"start": t, "end": None, "text": text})

    async def move(self, x, y, steps=22):
        for i in range(1, steps + 1):
            k = i / steps
            e = k * k * (3 - 2 * k)
            await self.p.mouse.move(self.x + (x - self.x) * e, self.y + (y - self.y) * e)
            await self.wait(12)
        self.x, self.y = x, y

    async def point(self, loc, pause=350):
        loc = loc.first if hasattr(loc, "first") else loc
        await loc.scroll_into_view_if_needed()
        await self.wait(150)
        b = await loc.bounding_box()
        if b:
            await self.move(b["x"] + min(b["width"] / 2, 60), b["y"] + b["height"] / 2)
        await self.wait(pause)

    async def click(self, loc, after=900):
        await self.point(loc)
        await loc.first.click(timeout=60000)          # waits until nothing (e.g. a notice) covers it
        try:
            b = await loc.first.bounding_box(timeout=400)
        except Exception:                             # the click navigated away (e.g. Sign out)
            b = None
        if b:
            self.x, self.y = b["x"] + min(b["width"] / 2, 60), b["y"] + b["height"] / 2
        await self.wait(after)

    async def type(self, loc, text, delay=22, clear=True):
        await self.click(loc, 200)
        if clear:
            await loc.first.fill("")
        await loc.first.press_sequentially(text, delay=delay)
        await self.wait(300)

    async def date(self, loc, iso):
        await self.click(loc, 200)
        await loc.first.fill(iso)
        await self.wait(400)

    async def select(self, loc, label=None, value=None):
        """Choose an option by its value, or by the start of its text (e.g. a person's name before " · job title")."""
        await self.point(loc)
        if label:
            value = await loc.first.evaluate("(s, t) => { const o = [...s.options].find((x) => x.text.trim().startsWith(t)); return o ? o.value : null; }", label)
            if value is None:
                raise RuntimeError(f"No option starting with {label!r}")
        await loc.first.select_option(value)
        await self.wait(500)

    async def go(self, path, wait=1600):
        await self.p.goto(self.base + path)
        await self.p.wait_for_load_state("networkidle")
        await self.wait(wait)

    async def sign_in(self, who, first=False, password=None):
        email = ADMIN[0] if who == "ADMIN" else ACC[who][0]
        password = password or (ADMIN[1] if who == "ADMIN" else PW)
        if not first:
            for _ in range(3):                        # close an open panel or dialog first (its ✕ button)
                close = self.p.locator("button.iconbtn[aria-label='Close']")
                if await close.count() and await close.last.is_visible():
                    await self.click(close.last, 700)
                else:
                    break
            await self.click(self.p.locator("button.userbtn"), 500)
            await self.click(self.p.locator(".menu button", has_text="Sign out"), 1200)
        else:
            await self.go("/login", 800)
        await self.type(self.p.locator("#em"), email, delay=14)
        await self.click(self.p.locator("#pw"), 150)
        await self.p.locator("#pw").press_sequentially(password, delay=20)
        await self.click(self.p.locator("button[type=submit]"), 300)
        await self.p.wait_for_url(lambda u: "/login" not in u)
        await self.p.wait_for_load_state("networkidle")
        await self.wait(1200)

    async def scroll(self, loc, block="start"):
        await loc.first.evaluate(f"e => e.scrollIntoView({{behavior:'smooth', block:'{block}'}})")
        await self.wait(900)

    async def drawer_top(self):
        await self.p.locator(".ov-body").last.evaluate("e => e.scrollTo({top: 0, behavior: 'smooth'})")
        await self.wait(800)


def vtt_time(s):
    s = max(0.0, s)
    return f"{int(s // 3600):02d}:{int(s % 3600 // 60):02d}:{s % 60:06.3f}"


def write_vtt(rec, end, out, name, offset):
    ch = ["WEBVTT", ""]
    for i, c in enumerate(rec.chapters):
        e = rec.chapters[i + 1]["start"] if i + 1 < len(rec.chapters) else end
        ch += [str(i + 1), f"{vtt_time(c['start'] - offset)} --> {vtt_time(e - offset)}", f"{c['n']}. {c['title']}", ""]
    (out / f"{name}.chapters.vtt").write_text("\n".join(ch), encoding="utf-8")
    cc = ["WEBVTT", ""]
    for i, c in enumerate(rec.captions):
        e = c["end"] or end
        # placed right of the step card drawn at the bottom left of the picture
        cc += [str(i + 1), f"{vtt_time(c['start'] - offset)} --> {vtt_time(e - offset)} position:66% size:62% align:center", c["text"], ""]
    (out / f"{name}.captions.vtt").write_text("\n".join(cc), encoding="utf-8")
    meta = {"project": "IMR", "duration": round(end - offset, 2), "chapters": [{"n": c["n"], "title": c["title"], "who": c["who"], "start": round(c["start"] - offset, 2)} for c in rec.chapters],
            "recorded": dt.datetime.now(ZoneInfo(TZ)).date().isoformat()}
    (out / f"{name}.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")


# AV1 with its screen-content tools (palette, intra-block copy): made for text and flat colours. From the lossless capture it
# gives a sharper picture than H.264 in a fraction of the bytes. Plays in Chrome, Edge and Firefox, and in Safari on devices
# with an AV1 decoder (the player says so when a browser cannot play it).
SVT = "tune=0:scm=1"
CRF = os.environ.get("JOURNEY_CRF", "60")
OUT_FPS = os.environ.get("JOURNEY_FPS", "15")
COLOUR = "scale=in_range=pc:out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int,format=yuv420p"


def encode(src, dst, poster, start, length, chapters):
    """AV1 MP4 at the recording's resolution. Each chapter is encoded on its own, so it opens on a key frame (jumping to a
    chapter is immediate) and no other key frame is stored; the parts are then joined without re-encoding."""
    parts, fps = src.parent / "parts", int(OUT_FPS)
    shutil.rmtree(parts, ignore_errors=True); parts.mkdir()
    cuts = [0] + [round(c * fps) for c in chapters[1:]] + [int(length * fps)]
    whole = parts / "whole.mkv"                       # the cut at the final frame rate, still lossless
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", str(src), "-an", "-vf", f"fps={fps},{COLOUR}",
                    "-c:v", "libx264", "-qp", "0", "-preset", "ultrafast", str(whole)], check=True)
    for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(whole), "-vf", f"trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS", "-c:v", "libsvtav1",
                        "-preset", "4", "-crf", CRF, "-g", "9999", "-svtav1-params", SVT, "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                        "-video_track_timescale", "15360", str(parts / f"{i:02d}.mp4")], check=True, stderr=subprocess.DEVNULL)
    (parts / "list.txt").write_text("".join(f"file '{i:02d}.mp4'\n" for i in range(len(cuts) - 1)))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", str(parts / "list.txt"), "-c", "copy", "-movflags", "+faststart", str(dst)], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "4", "-i", str(whole), "-frames:v", "1", "-vf", "scale=960:-2", "-q:v", "6", str(poster)], check=True)


# ---------------------------------------------------------------- journey 1
async def journey_constraint(r, files, action_date, task_end):
    p = r.p
    await r.sign_in("PD", first=True)
    await r.chapter("Import the 4-month look-ahead", NAME["PD"],
                    "The Project Director imports the monthly 4-month look-ahead exported from P6 — the IMR file of 1,265 activities.")
    await r.click(p.locator("nav.nav a", has_text="Data import & quality"), 1200)
    await r.click(p.get_by_role("tab", name="4-month look-ahead"), 1000)
    await r.point(p.locator("label.drop"))
    await p.locator("#file").set_input_files(str(Path(files) / "4_Months_Look_Ahead.xlsx"))
    await r.wait(900)
    await r.say("The data date of the look-ahead is entered; the file is checked against the Import & data rules before anything is saved.")
    await r.date(p.locator("#ddate"), "2026-08-01")
    await r.type(p.locator("#vnote"), "Monthly look-ahead issued at the progress meeting", delay=18)
    await r.click(p.locator("button", has_text="Check file"), 600)
    await p.locator(".fsec", has_text="File check").wait_for(timeout=120000)
    await r.wait(800)
    await r.say("The file check: 1,265 activities, the readiness split, critical activities and the data-quality grade.")
    await r.scroll(p.locator(".fsec", has_text="File check"))
    await r.wait(2600)
    await r.say("Import — the version is saved and every activity's readiness and constraints come from the file.")
    await r.click(p.locator("button.primary", has_text="Import as"), 800)
    await p.locator(".busyoverlay").wait_for(state="detached", timeout=180000)
    await r.wait(2500)

    await r.chapter("Constraints updated from the imported data", "IPCM — automatic synchronisation",
                    "IPCM synchronises the constraints straight away: one constraint per constraint column ticked in the file, each holding its activities.")
    await r.click(p.locator("nav.nav a", has_text="Constraints Management"), 2200)
    await r.wait(1500)
    await r.say("Each constraint shows its responsible department, its activities and the 4-month amount it holds.")
    await r.scroll(p.locator("table").first, "start")
    await r.point(p.locator("tr", has_text="Subcontractor (Procurement)"), 1800)
    await r.point(p.locator("tr", has_text="Material (Procurement)"), 1500)

    await r.chapter("The PCM sets the action date", NAME["PCM"],
                    "The Project Controls Manager opens the Subcontractor (Procurement) constraint and sets its action date — the required clearance date.")
    await r.sign_in("PCM")
    await r.click(p.locator("nav.nav a", has_text="Constraints Management"), 2200)
    await r.click(p.locator("tr", has_text="Subcontractor (Procurement)").locator("button[aria-label^='Open C-']"), 1800)
    await r.date(p.locator("#cd_req"), action_date)
    await r.say("The action date bounds every task of the constraint: a task cannot end after it.")
    await r.click(p.locator(".ov-foot button.primary", has_text="Save"), 1800)
    await r.drawer_top()
    await r.wait(1500)
    await r.click(p.locator(".ov-foot button", has_text="Close"), 800)

    await r.chapter("Procurement creates the clearance task", NAME["PO"],
                    "Procurement sees only its own constraints. The Procurement Officer opens Subcontractor (Procurement) and creates its clearance task.")
    await r.sign_in("PO")
    await r.click(p.locator("nav.nav a", has_text="Constraints Management"), 2200)
    await r.click(p.locator("tr", has_text="Subcontractor (Procurement)").locator("button[aria-label^='Open C-']"), 1800)
    await r.scroll(p.locator(".fsec", has_text="Tasks (0)"), "center")
    await r.click(p.get_by_role("button", name="Create task"), 1500)
    await r.say("The task gets a title, an assignee of the department, a priority and an end date on or before the action date.")
    await r.type(p.locator("#tf_title"), "Award the subcontracts and mobilise the subcontractors", delay=16)
    await r.select(p.locator("#tf_ass"), label=NAME["PE"])
    await r.select(p.locator("#tf_pr"), value="High")
    await r.date(p.locator("#tf_due"), task_end)
    await r.type(p.locator("#tf_desc"), "Tender, evaluate and award the subcontracts for the held activities, sign the agreements and confirm mobilisation before the action date.", delay=8)
    await r.click(p.locator(".ov-foot button", has_text="Create task").last, 2200)
    await r.say("The task is created and the assignee is notified.")
    await r.wait(2000)

    await r.chapter("The assignee divides the task into subtasks", NAME["PE"],
                    "The assignee is notified, opens the task from My tasks and divides it into weighted subtasks, each with its own person and dates.")
    await r.sign_in("PE")
    await r.click(p.locator("button[title=Notifications]"), 1600)
    await p.keyboard.press("Escape"); await r.wait(500)
    await r.click(p.locator("nav.nav a", has_text="My approvals"), 2000)
    await r.click(p.locator("a", has_text="T-0001").first, 2200)
    subs = [("Issue the requests for quotation and evaluate the bids", NAME["PE"], 2),
            ("Sign the subcontract agreements and confirm mobilisation", NAME["PO"], 1)]
    for title, who, w in subs:
        await r.click(p.get_by_role("button", name="Add subtask").first, 900)
        await r.type(p.locator("#st_title"), title, delay=14)
        await r.select(p.locator("#st_ass"), label=who)
        await r.type(p.locator("#st_w"), str(w), delay=60)
        await r.date(p.locator("#st_due"), task_end)
        await r.click(p.locator(".actionform button", has_text="Add subtask"), 1800)
    await r.scroll(p.locator(".fsec", has_text="Subtasks (2)"), "start")
    await r.wait(1500)

    await r.chapter("Progress updated until 100 %", f"{NAME['PE']} · {NAME['PO']}",
                    "Each subtask's progress is updated; the task's progress is the weighted average of its subtasks.")

    async def sub(num, pct, note):
        await r.click(p.locator("tr", has_text=num).get_by_role("button", name="Update"), 700)
        await r.point(p.locator("#sp_pct"))
        await p.locator("#sp_pct").fill(str(pct)); await r.wait(500)
        await r.type(p.locator("#sp_note"), note, delay=10)
        await r.click(p.get_by_role("button", name="Complete subtask" if pct == 100 else "Save progress"), 1800)
        await r.scroll(p.locator(".fsec", has_text="Subtasks (2)"), "start")
        await r.wait(1200)

    await sub("T-0001.1", 60, "RFQ issued to five subcontractors; four bids received, technical evaluation complete")
    await sub("T-0001.1", 100, "Evaluation approved; subcontractors recommended for award")
    await r.say(f"The second subtask is completed by its assignee, {ACC['PO'][1]} (Procurement Officer).")
    await r.sign_in("PO")
    await r.click(p.locator("nav.nav a", has_text="My approvals"), 2000)
    await r.click(p.locator("a", has_text="T-0001").first, 2200)
    await sub("T-0001.2", 100, "Subcontract agreements signed; both subcontractors mobilised on site")

    await r.chapter("Completed at 100 % — closure request to the PCM", NAME["PE"],
                    "With every subtask completed, the assignee completes the task. As it is the constraint's last open task, the closure request goes to the PCM.")
    await r.sign_in("PE")
    await r.click(p.locator("nav.nav a", has_text="My approvals"), 2000)
    await r.click(p.locator("a", has_text="T-0001").first, 2200)
    await r.click(p.get_by_role("button", name="Complete (100 %) · request closure"), 900)
    await r.type(p.locator("#tk_note"), "Subcontracts awarded and signed after the approved evaluation; both subcontractors mobilised on site.", delay=10)
    await r.click(p.get_by_role("button", name="Complete & request closure").first, 900)
    await r.click(p.locator(".ov-foot button", has_text="Complete & request closure").last, 2400)
    await r.drawer_top()
    await r.say("The closure request is sent to the PCM with the completion evidence — the constraint is not closed directly.")
    await r.wait(3000)

    await r.chapter("The PCM decides — constraint closed and amount released", NAME["PCM"],
                    "The PCM is notified of the closure request, reviews the evidence and the amount it will release, and confirms.")
    await r.sign_in("PCM")
    await r.click(p.locator("button[title=Notifications]"), 1800)
    await p.keyboard.press("Escape"); await r.wait(500)
    await r.click(p.locator("nav.nav a", has_text="Constraints Management"), 2200)
    await r.click(p.locator("tr", has_text="Subcontractor (Procurement)").locator("button[aria-label^='Open C-']"), 1800)
    await r.click(p.get_by_role("button", name="Decide the request").first, 900)
    await r.select(p.locator("#a_dec"), value="confirmed")
    await r.scroll(p.locator(".actionform").first, "center")
    await r.wait(1500)
    await r.type(p.locator("#a_dn"), "Signed subcontracts and mobilisation checked on site — closure confirmed.", delay=12)
    await r.click(p.locator(".actionform button", has_text="Decide the request"), 2600)
    await r.drawer_top()
    await r.say("The constraint is closed on the task's completion date and all its activities are released.")
    await r.wait(3500)
    await r.click(p.locator(".ov-foot button", has_text="Close"), 800)

    await r.chapter("Reflected in the dashboards and statistics", NAME["PCM"],
                    "The released amount shows at once in Constraints Management, the Clearance performance and the Clearance Task Register.")
    await r.click(p.locator("button", has_text="Closed constraints"), 2000)
    await r.say("Constraints Management: the constraint is listed under Closed constraints with its released amount.")
    await r.point(p.locator(".stat", has_text="released amount"), 2500)
    await r.say("Clearance performance: the constraint closed this month and the amount released are counted at once.")
    await r.click(p.locator("nav.nav a", has_text="Clearance performance"), 2500)
    await r.click(p.locator("button", has_text="Monthly"), 2200)
    sel = p.locator("label.cc-pick.sel select")
    cur = await sel.evaluate("s => [...s.options].find((o) => o.text.includes('to date'))?.value")
    if cur:
        await r.point(sel); await sel.select_option(cur); await r.wait(2000)
    await r.point(p.locator(".cc-kpi", has_text="Released amount"), 2600)
    await r.click(p.locator("nav.nav a", has_text="Clearance Task Register"), 2600)
    await r.wait(1500)


# ---------------------------------------------------------------- journey 2
async def journey_no_issue(r, action_date):
    p = r.p
    await r.sign_in("PCM", first=True)
    await r.chapter("The PCM sends the look-ahead for confirmation", NAME["PCM"],
                    "The PCM sends the look-ahead for confirmation: the Project Director confirms the look-ahead and every No Issue activity goes to the Project Manager.")
    await r.go("/p/IMR/lookahead/no-issue", 2000)
    await r.click(p.get_by_role("button", name="Send for confirmation"), 900)
    await r.type(p.locator("#ni_req"), "Please confirm the No Issue activities of the current look-ahead.", delay=12)
    await r.click(p.locator(".ov-foot button.primary", has_text="Send").last, 2500)
    await r.say("The request is sent — the PM classifies each activity within 24 hours, otherwise it is Confirmed automatically.")
    await r.wait(2500)

    await r.chapter("The Project Director confirms the look-ahead", NAME["PD"],
                    "The Project Director is notified and confirms the look-ahead.")
    await r.sign_in("PD")
    await r.go("/p/IMR/lookahead/no-issue", 2000)
    await r.click(p.get_by_role("button", name="Confirm look-ahead").first, 900)
    await r.type(p.locator("#ni_la"), "Look-ahead reviewed with the site team.", delay=14)
    await r.click(p.locator(".ov-foot button.ok", has_text="Confirm look-ahead").last, 2500)
    await r.wait(1500)

    await r.chapter("The Project Manager classifies the activities", NAME["PM"],
                    "The Project Manager classifies each No Issue activity: Confirmed, or Not Confirmed with notes for the PCM and PD.")
    await r.sign_in("PM")
    await r.go("/p/IMR/lookahead/no-issue?confirmation=pending&window=v4m", 2400)
    rows = p.locator("table.dt tbody tr")
    await rows.first.locator("input[type=checkbox]").wait_for(timeout=30000)
    await r.scroll(p.locator(".bulkbar"), "start")
    for i in range(3):
        await r.click(rows.nth(i).locator("input[type=checkbox]"), 350)
    await r.click(p.locator(".bulkbar button", has_text="Confirmed"), 900)
    await r.click(p.locator(".ov-foot button.ok", has_text="Confirm").last, 2400)
    await r.say("One activity is Not Confirmed — the material for it is not approved yet.")
    await r.click(rows.nth(0).locator("input[type=checkbox]"), 400)
    await r.click(p.locator(".bulkbar button", has_text="Not Confirmed"), 900)
    await r.type(p.locator("#ni_note"), "Material approval and delivery are not confirmed for the planned start.", delay=12)
    await r.click(p.locator(".ov-foot button.danger").last, 2500)
    await r.wait(1200)

    await r.chapter("The PCM reviews and classifies it as a constraint", NAME["PCM"],
                    "The PCM reviews the Not Confirmed activity and classifies it as a Controllable constraint — Material (Procurement), with its action date and details.")
    await r.sign_in("PCM")
    await r.go("/p/IMR/lookahead/no-issue?confirmation=not_confirmed", 2400)
    await r.click(p.locator("table.dt tbody tr").nth(0).locator("input[type=checkbox]"), 400)
    await r.click(p.locator(".bulkbar button", has_text="Classify as constraint"), 900)
    await r.select(p.locator("#cl_ctl"), value="Controlled")
    await r.select(p.locator("#cl_col"), label="Material (Procurement)")
    await r.date(p.locator("#cl_ad"), action_date)
    await r.type(p.locator("#cl_note"), "Material approval pending — Procurement to secure the approval and the delivery before the action date.", delay=10)
    await r.click(p.locator(".ov-foot button.primary", has_text="Classify").last, 3000)
    await r.wait(1500)

    await r.chapter("Outcome — a constraint in Constraints Management", NAME["PCM"],
                    "The activity's readiness changes to Controlled and it now sits under the Material (Procurement) constraint, whose clearance follows the first journey.")
    await r.click(p.locator("nav.nav a", has_text="Constraints Management"), 2400)
    await r.click(p.locator("tr", has_text="Material (Procurement)").locator("button[aria-label^='Open C-']"), 2000)
    await r.click(p.locator(".ov-body button[role=tab]", has_text="Activities"), 1800)
    await r.wait(3500)


# ---------------------------------------------------------------- video 0: the project team
async def journey_people(r):
    p = r.p
    await r.sign_in("ADMIN", first=True)
    await r.chapter("The administrator opens the project team", "System administrator",
                    "Everything starts with the people. The system administrator opens Users & access → Project teams: Imam Muslim Road has no Project Director or Project Controls Manager yet.")
    await r.click(p.locator("nav.nav a", has_text="Users & access"), 1600)
    await r.click(p.get_by_role("tab", name="Project teams").or_(p.locator(".tabs button", has_text="Project teams")), 1200)
    await r.click(p.locator(".cfgnav button", has_text="IMR"), 1800)
    await r.point(p.locator(".pill", has_text="No Project Director"), 1600)
    await r.click(p.locator(".tabs button", has_text="Users").first, 1200)

    intro = {
        "PD": ("Create the Project Director", "The Project Director imports the look-aheads, approves readiness, confirms the look-ahead and reviews Not Confirmed activities."),
        "PCM": ("Create the Project Controls Manager", "The Project Controls Manager runs the constraints: sets action dates, sends the confirmation requests and decides the closure requests."),
        "PM": ("Create the Project Manager", "The Project Manager classifies the No Issue activities of the look-ahead: Confirmed or Not Confirmed."),
        "PO": ("Create the Procurement department's people", "A Site Department member works for one department on the project — here Procurement, which creates the tasks of its own constraints."),
    }
    for k in ("PD", "PCM", "PM", "PO", "PE"):
        email, name, title, role, dept = PEOPLE[k]
        if k in intro:
            await r.chapter(intro[k][0], "System administrator", intro[k][1])
        else:
            await r.say(f"A second Procurement person, {name}, will be the task's assignee.")
        await r.click(p.get_by_role("button", name="New user"), 1200)
        await r.type(p.locator("#ufn"), name, delay=18)
        await r.type(p.locator("#uem"), email, delay=10)
        await r.type(p.locator("#ujt"), title, delay=14)
        await r.type(p.locator("#upw"), FIRST_PW, delay=14)
        await r.scroll(p.locator(".fsec", has_text="Project memberships"), "center")
        await r.select(p.locator("select[aria-label='Add to project']"), label="IMR")
        await r.select(p.locator("select[aria-label='Role on IMR']"), value=role)
        if dept:
            await r.select(p.locator("select[aria-label='Department on IMR']"), label=dept)
        await r.wait(900)
        await r.click(p.locator(".ov-foot button.primary", has_text="Create user"), 2200)

    await r.chapter("The project team is ready", "System administrator",
                    "Imam Muslim Road now has its Project Director, Project Controls Manager, Project Manager and the Procurement department — each sees only what the role allows.")
    await r.click(p.locator(".tabs button", has_text="Project teams"), 1200)
    await r.click(p.locator(".cfgnav button", has_text="IMR"), 2600)
    await r.say("Roles & permissions shows what every role can do — import, confirm, create tasks, decide requests.")
    await r.click(p.locator(".tabs button", has_text="Roles & permissions"), 3200)

    await r.chapter("First sign-in: each person sets their own password", NAME["PD"],
                    "The password set by the administrator is temporary: at the first sign-in IPCM asks each person to choose their own.")
    await r.sign_in("PD", password=FIRST_PW)
    await r.wait(1200)
    await r.type(p.locator("#pwc"), FIRST_PW, delay=16)
    await r.type(p.locator("#pwn"), PW, delay=16)
    await r.type(p.locator("#pwr"), PW, delay=16)
    await r.click(p.get_by_role("button", name="Change password"), 2600)
    await r.say(f"{ACC['PD'][1]} is signed in — the other people set their passwords the same way. They do the work in the next two videos.")
    await r.click(p.locator("nav.nav a", has_text="Overview"), 3000)


async def first_passwords(base):
    """Off camera, between video 0 and video 1: the other people choose their own password at first sign-in (as shown for
    the Project Director), through the same endpoint the profile page uses."""
    async with async_playwright() as pw:
        api = await pw.request.new_context(base_url=base)
        for k in ("PCM", "PM", "PO", "PE"):
            r = await api.post("/api/auth/login/", data={"email": ACC[k][0], "password": FIRST_PW})
            if r.status != 200:
                print(f"{ACC[k][0]}: first sign-in not possible ({r.status}) — already done?"); continue
            tok = (await r.json())["access"]
            c = await api.post("/api/auth/change-password/", data={"current": FIRST_PW, "new": PW}, headers={"Authorization": f"Bearer {tok}"})
            print(f"{ACC[k][1]}: own password set ({c.status})")
        await api.dispose()


class ScreenGrab:
    """A lossless recording of the browser window on a virtual display (Xvfb + ffmpeg x11grab).

    Playwright's own recorder writes a 1 Mbit/s VP8 file: its noise blurs the text and then has to be stored again by the
    final encoder, which is what made the videos heavy. Here every pixel is the browser's own."""

    DISPLAY = os.environ.get("JOURNEY_DISPLAY", ":97")

    def __init__(self, dst):
        self.dst, self.log = dst, dst.with_suffix(".log")

    def display(self):
        self.x = subprocess.Popen(["Xvfb", self.DISPLAY, "-screen", "0", f"{W}x{H}x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1.5)

    def start(self, x, y):
        self.f = subprocess.Popen(["ffmpeg", "-y", "-hide_banner", "-f", "x11grab", "-draw_mouse", "0", "-framerate", str(FPS), "-video_size", f"{W}x{H}",
                                   "-i", f"{self.DISPLAY}+{x},{y}", "-c:v", "libx264rgb", "-qp", "0", "-preset", "ultrafast", str(self.dst)],
                                  stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=open(self.log, "w"))
        for _ in range(100):                          # ffmpeg reports the wall-clock time of the first frame
            m = re.search(r"start: (\d+\.\d+)", self.log.read_text())
            if m:
                self.t0 = float(m.group(1)); return
            time.sleep(0.1)
        raise RuntimeError(f"Screen recording did not start — see {self.log}")

    def stop(self):
        if getattr(self, "f", None) and self.f.poll() is None:
            self.f.communicate(b"q", timeout=60)

    def close(self):
        self.stop(); self.x.terminate(); self.x.wait()


async def record(name, fn, args, base, raw, out):
    prefs = raw / "profile" / "Default" / "Preferences"      # no "Save password?" or leaked-password bubble over the page
    prefs.parent.mkdir(parents=True, exist_ok=True)
    prefs.write_text(json.dumps({"credentials_enable_service": False, "profile": {"password_manager_enabled": False, "password_manager_leak_detection": False},
                                 "autofill": {"profile_enabled": False, "credit_card_enabled": False}, "translate": {"enabled": False}}))
    grab = ScreenGrab(raw / f"{name}.mkv"); grab.display()
    try:
        async with async_playwright() as pw:
            # one full-screen (kiosk) window of exactly W × H, so the page fills it
            ctx = await pw.chromium.launch_persistent_context(
                str(raw / "profile"), executable_path=os.environ.get("CHROME") or None, headless=False, no_viewport=True, timezone_id=TZ, locale="en-GB", reduced_motion="reduce",
                ignore_default_args=["--enable-automation"], env={**os.environ, "DISPLAY": grab.DISPLAY},
                args=["--kiosk", "--window-position=0,0", f"--window-size={W + 1},{H + 1}", "--force-device-scale-factor=1", "--disable-lcd-text", "--test-type", "--disable-save-password-bubble",
                      "--disable-features=PasswordLeakDetection,Translate,AutofillServerCommunication"])
            await ctx.add_init_script(OVERLAY)
            page = ctx.pages[0]
            await page.goto(base + "/login"); await page.wait_for_load_state("networkidle")
            x, y = await find_page(page, raw)
            grab.start(x, y)
            r = Rec(page, base)
            wall = time.time()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            try:
                await fn(r, *args)
            except Exception:
                await page.screenshot(path=str(raw.parent / f"failed-{name}.png"))
                print(f"{name}: stopped — see {raw.parent / f'failed-{name}.png'} · last caption: {r.captions[-1]['text'] if r.captions else ''}")
                raise
            end = r.now()
            grab.stop()
            await ctx.close()
    finally:
        grab.close()
    start = max(0.0, (r.chapters[0]["start"] - 1.2) if r.chapters else 0.0)
    write_vtt(r, end, out, name, start)
    cut = wall - grab.t0 + start
    (raw / f"{name}.cut").write_text(f"{cut:.3f} {end - start:.3f}")
    if os.environ.get("JOURNEY_RAW_ONLY"):
        print(f"{name}: recorded {end - start:.0f} s, page errors: {errors}"); return
    encode(grab.dst, out / f"{name}.mp4", out / f"{name}.jpg", cut, end - start, [c["start"] - start for c in r.chapters])
    print(f"{name}: {end - start:.0f} s, {len(r.chapters)} chapters, {(out / f'{name}.mp4').stat().st_size / 1e6:.2f} MB, page errors: {errors}")


async def find_page(page, raw):
    """Where the page sits on the virtual display: a coloured marker is drawn in its corners and found in a screenshot."""
    await page.evaluate("() => { const d = document.createElement('div'); d.id = 'jv-mark'; d.style.cssText = 'position:fixed;inset:0;z-index:2147483647;background:#ff00ff'; document.body.appendChild(d); }")
    await page.wait_for_timeout(600)
    w, h = W, H
    px = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "x11grab", "-draw_mouse", "0", "-video_size", f"{w}x{h}", "-i", ScreenGrab.DISPLAY,
                         "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    i = px.index(b"\xff\x00\xff" * 200) // 3
    x, y = i % w, i // w
    size = await page.evaluate("[innerWidth, innerHeight]")
    row = px[(y * w + x) * 3:(y * w + x + W) * 3]; last = px[((y + H - 1) * w + x) * 3:((y + H - 1) * w + x + W) * 3]
    if row != b"\xff\x00\xff" * W or last != b"\xff\x00\xff" * W:
        raise RuntimeError(f"The page is not fully visible on the virtual display (found at {x},{y}, page {size})")
    await page.evaluate("() => document.getElementById('jv-mark').remove()")
    return x, y


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:4173")
    ap.add_argument("--files", required=True, help="folder with 4_Months_Look_Ahead.xlsx (IMR)")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[2] / "frontend" / "public" / "journeys"))
    ap.add_argument("--only", choices=("people", "constraint", "no-issue"))
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    raw = Path("/tmp/jv-raw"); shutil.rmtree(raw, ignore_errors=True); raw.mkdir()
    t = dt.datetime.now(ZoneInfo(TZ)).date()
    ad = (t + dt.timedelta(days=21)).isoformat()
    if a.only in (None, "people"):
        await record("people", journey_people, (), a.base, raw / "p", out)
        await first_passwords(a.base)
    if a.only in (None, "constraint"):
        await record("constraint", journey_constraint, (a.files, ad, (t + dt.timedelta(days=18)).isoformat()), a.base, raw / "c", out)
    if a.only in (None, "no-issue"):
        await record("no-issue", journey_no_issue, ((t + dt.timedelta(days=14)).isoformat(),), a.base, raw / "n", out)

if __name__ == "__main__":
    asyncio.run(main())
