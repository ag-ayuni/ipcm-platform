# IPCM — performance and capacity (v6.13.0)

## What makes IPCM fast under load

| Area | What is done |
|---|---|
| Web server | Gunicorn **gthread** workers (`backend/gunicorn.conf.py`): `WEB_CONCURRENCY` processes × `GUNICORN_THREADS` (16) threads; keep-alive 75 s (no resets behind the load balancer); workers recycled only after ~50,000 requests |
| Database | **Connection pool** per process (psycopg-pool, `DB_POOL_MAX`, default 16) instead of one connection per thread; every list uses indexed filters and `select_related` (5–31 queries per page, no N + 1) |
| Read cache | Heavy read answers — look-ahead summaries, activity lists and statistics, Constraints Management, clearance performance, critical path, versions, Overview, bells, My approvals — are cached per role (or per person for personal lists) and **tied to a data revision**: any change bumps the revision, so nobody sees data older than the last change. Answers refresh in the background after 5 minutes (±20 %), one request at a time (no recompute storms) |
| Payload | JSON compressed with gzip (Constraints Management: 2.4 MB → 141 KB); cached answers are stored compressed |
| Settings & roles | Read from a 30-second per-process cache (refreshed immediately in the process that saves them) |
| Memory | `MALLOC_ARENA_MAX=2` keeps threaded workers compact |

## Load test (26 Dec 2026)

**Tool:** Locust 2.48, 500 simulated users, each opening the look-ahead (4-week and 4-month), activity lists and statistics, Constraints Management, My approvals and the bells, with 3–10 s think time between steps. **Data:** the project with 5,163 activities. **Server:** 2 Gunicorn processes × 16 threads, PostgreSQL 16 — all on one 2-vCPU test machine that also ran the load generator.

| Measure (5 minutes, 500 users) | Result |
|---|---|
| Requests served | 40,260 (134 per second, steady) |
| Failed requests | **0** |
| Median response | **14 ms** |
| 95th percentile per page type | 71–120 ms |
| 95th percentile, all requests including the first sign-in burst of 500 users in 20 s | 310 ms |
| Memory per process after the test | ~295 MB |

Before these changes the same test gave a median of 21 s and about 18 requests per second.

## Sizing on Render

| People online at once | API plan | `WEB_CONCURRENCY` | Database plan |
|---|---|---|---|
| up to ~100 | 0.5 CPU / 512 MB (current) | 1 | basic-256mb |
| **up to ~500** | **standard — 1 CPU / 2 GB** | **2** | basic-1gb |
| more | standard × 2 instances (Render scaling) | 2 | larger basic / pro |

To change: edit `plan:` and `WEB_CONCURRENCY` in `render.yaml` and push (see the deployment notes). Each process uses up to `DB_POOL_MAX` database connections; keep `instances × WEB_CONCURRENCY × DB_POOL_MAX` below the database's connection limit.

## Re-run the test

```bash
pip install locust==2.48.0
locust -f docs/locustfile.py --headless -u 500 -r 25 -t 300s --host https://<api-host>
```
Accounts and the password come from `IPCM_LT_ACCOUNTS` / `IPCM_LT_PASSWORD` (see the file). Run it against a test environment, never production.
