# Guided-journey videos

The three videos played in **Help → Guided journeys** are recordings of the real IPCM screens: the administrator creates the
project team (video 0), then the script signs in as each of those people and does the work in the browser while it records.

| Video | Chapters |
|---|---|
| `people.mp4` — Project team: users and roles | 1 The administrator opens the project team (no PD / PCM yet) · 2 Creates the Project Director (Adam Reed) · 3 the Project Controls Manager (Lena Park) · 4 the Project Manager (Marco Silva) · 5 the Procurement department's people (Nora Fischer, Sam Patel — Site Department, Procurement) · 6 The team and the roles' permissions · 7 First sign-in: the Project Director sets his own password |
| `constraint.mp4` — Look-ahead → constraint cleared & released | 1 Import the 4-month look-ahead (PD) · 2 Constraints updated · 3 The PCM sets the action date · 4 Procurement creates the task · 5 The assignee divides it into subtasks · 6 Progress to 100 % · 7 Closure request to the PCM · 8 The PCM confirms — constraint closed, amount released · 9 Dashboards and statistics |
| `no-issue.mp4` — No Issue activities confirmation | 1 The PCM sends the look-ahead for confirmation · 2 The PD confirms · 3 The PM classifies (Confirmed / Not Confirmed) · 4 The PCM classifies it as a constraint · 5 Outcome in Constraints Management |

Each video comes with `<name>.chapters.vtt`, `<name>.captions.vtt`, `<name>.json` (length and chapters) and `<name>.jpg`
(poster), all in `frontend/public/journeys/`. The web server streams them only when a video is played.

## Record them again (after the screens change)

Use a **separate, throw-away database** — never a live one.

```bash
# 1. a fresh database with Imam Muslim Road's master schedule only (the 4-month look-ahead is imported on screen);
#    setup_db.py takes the PD, PCM, PM and Procurement members off IMR — video 0 creates them on screen
mkdir /tmp/video_files && cp <IMR files>/Imam_Muslim_Master_Schedule.xlsx /tmp/video_files/
export DATABASE_URL=postgres://.../ipcm_video DEMO_PASSWORD='<password of the seeded administrator>'
python manage.py migrate && python manage.py seed_demo --data /tmp/video_files
python manage.py shell < ../tools/journey-videos/setup_db.py

# 2. needs Linux with Xvfb and an ffmpeg that has libsvtav1 (apt install xvfb ffmpeg): the browser is captured without loss
#    on a virtual display, then encoded as AV1 (JOURNEY_CRF, default 60 — lower is larger; JOURNEY_FPS, default 15);
#    start IPCM on that database (backend + frontend), then record (Python 3.11+, Playwright, ffmpeg)
pip install playwright && playwright install chromium
python tools/journey-videos/record_journeys.py --base http://127.0.0.1:4173 --files <folder with 4_Months_Look_Ahead.xlsx>
```

Passwords: `ADMIN_PASSWORD` (the seeded administrator, default the demo password), `JOURNEY_FIRST_PASSWORD` (the temporary
password the administrator gives the new people) and `JOURNEY_PASSWORD` (the one each person chooses at first sign-in; video 0
shows the Project Director doing it, and the script does the same for the others between video 0 and video 1).

The script writes the files to `frontend/public/journeys/`; rebuild the frontend to ship them. `--only people`, `--only constraint` or
`--only no-issue` records one video (videos 1 and 2 need the people of video 0). If a step cannot be done (for example a button was renamed), the script stops and
saves a screenshot of that moment next to the raw recordings.
