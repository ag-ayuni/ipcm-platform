"""Gunicorn settings for IPCM — sized for ~500 people online at once on one 1-CPU / 2 GB instance (see docs/PERFORMANCE.md).

Threads, not extra processes: most of a request's time is spent waiting on PostgreSQL, so each process serves
GUNICORN_THREADS requests at once while sharing one copy of the application in memory.
"""
import os

bind = f"0.0.0.0:{os.getenv('PORT', '8000')}"
workers = int(os.getenv("WEB_CONCURRENCY", "2"))
worker_class = "gthread"
threads = int(os.getenv("GUNICORN_THREADS", "16"))   # threads waiting on the database or on a cache refresh use no CPU
timeout = int(os.getenv("GUNICORN_TIMEOUT", "120"))          # large Excel imports
graceful_timeout = 30
keepalive = int(os.getenv("GUNICORN_KEEPALIVE", "75"))     # longer than the load balancer's idle timeout: no resets on reused connections
# recycle a worker after this many requests (steady memory). Kept high: each worker holds its own read cache, and a recycle
# empties it — at 100 requests/s, 2,000 would recycle every ~40 s and cause recompute storms.
max_requests = int(os.getenv("GUNICORN_MAX_REQUESTS", "50000"))
max_requests_jitter = 5000
accesslog = "-"
access_log_format = '%(h)s "%(r)s" %(s)s %(b)s %(M)sms'
# request-size limits (defence against oversized headers)
limit_request_line = 8190
limit_request_fields = 100
limit_request_field_size = 8190
