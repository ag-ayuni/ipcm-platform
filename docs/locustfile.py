"""IPCM load test: site and office users browsing the look-ahead, lists and bells, with think time."""
import json, random, urllib.request
from locust import HttpUser, between, task

import os
BASE = os.getenv("IPCM_LT_HOST", "http://127.0.0.1:8000")
ACCOUNTS = os.getenv("IPCM_LT_ACCOUNTS", "project.director.dgi@aicc.example,project.controls.manager.dgi@aicc.example").split(",")
PASSWORD = os.environ["IPCM_LT_PASSWORD"]          # never written in this file
TOKENS = []
for e in ACCOUNTS:
    try:
        r = urllib.request.urlopen(urllib.request.Request(BASE + "/api/auth/login/", data=json.dumps({"email": e, "password": PASSWORD}).encode(),
                                                          headers={"Content-Type": "application/json"}), timeout=30)
        d = json.loads(r.read()); TOKENS.append((d["access"], d["user"]))
    except Exception as x:  # noqa
        print("login failed", e, x)
print("tokens", len(TOKENS))


class SiteUser(HttpUser):
    host = BASE
    wait_time = between(3, 10)

    def on_start(self):
        tok, user = random.choice(TOKENS)
        self.client.headers.update({"Authorization": "Bearer " + tok, "Accept-Encoding": "gzip"})
        mem = user.get("memberships") or []
        self.pid, self.code = (mem[0]["project_id"], mem[0]["code"]) if mem else (1, "DGI")
        self.client.get("/api/meta/", name="meta"); self.client.get("/api/projects/", name="projects")

    @task(6)
    def bells(self):
        self.client.get(f"/api/notifications/?project={self.code}", name="notifications")
        self.client.get(f"/api/alerts/?project={self.code}", name="alerts")

    @task(3)
    def lookahead_4w(self):
        self.client.get(f"/api/projects/{self.pid}/summary/?horizon=v4w", name="summary 4w")
        self.client.get(f"/api/portfolio/?project={self.code}", name="portfolio")

    @task(2)
    def lookahead_4m(self):
        self.client.get(f"/api/projects/{self.pid}/summary/?horizon=v4m", name="summary 4m")

    @task(4)
    def activities(self):
        p = random.randint(1, 20)
        self.client.get(f"/api/projects/{self.pid}/activities/?window=v4m&page={p}&page_size=25", name="activities list")
        self.client.get(f"/api/projects/{self.pid}/activities/stats/?window=v4m", name="activities stats")

    @task(2)
    def constraints(self):
        self.client.get(f"/api/projects/{self.pid}/controls/constraints/?page_size=25", name="constraints list")
        self.client.get(f"/api/projects/{self.pid}/controls/management/", name="constraints management")

    @task(2)
    def inbox(self):
        self.client.get(f"/api/inbox/?project={self.code}", name="inbox")
