"""Measure API response times through the Caddy proxy (NFR3).

    python docs/tools/latency.py http://localhost:8080 .env [requests]

Signs in with SEED_STUDENT_EMAIL / SEED_STUDENT_PASSWORD from the env file (never printed) and
times sequential requests. Writes docs/evaluation/latency.csv and prints a summary table.
"""

import csv
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

base, env_file = sys.argv[1], Path(sys.argv[2])
n = int(sys.argv[3]) if len(sys.argv) > 3 else 200
env = {}
for line in env_file.read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip("'\"")

c = httpx.Client(base_url=base, timeout=30)
r = c.post(
    "/api/v1/auth/login",
    json={"email": env["SEED_STUDENT_EMAIL"], "password": env["SEED_STUDENT_PASSWORD"]},
)
r.raise_for_status()
c.headers["X-CSRF-Token"] = r.json()["csrfToken"]
pack = c.get("/api/v1/packs").json()["data"][0]["id"]
lesson = c.get("/api/v1/lessons").json()["data"][0]["id"]

targets = {
    "GET /api/health": "/api/health",
    "GET /api/v1/lessons": "/api/v1/lessons",
    "GET /api/v1/lessons/{id}": f"/api/v1/lessons/{lesson}",
    "GET /api/v1/packs/{id}": f"/api/v1/packs/{pack}",
    "GET /api/v1/review": "/api/v1/review",
    "GET /api/v1/search?q=render": "/api/v1/search?q=render",
}
rows = []
for name, path in targets.items():
    c.get(path)  # warm up
    times = []
    for _ in range(n):
        t = time.perf_counter()
        resp = c.get(path)
        times.append((time.perf_counter() - t) * 1000)
        assert resp.status_code == 200, (name, resp.status_code)
    times.sort()
    rows.append(
        {
            "endpoint": name,
            "requests": n,
            "mean_ms": round(statistics.mean(times), 1),
            "median_ms": round(statistics.median(times), 1),
            "p95_ms": round(times[int(0.95 * n) - 1], 1),
            "max_ms": round(times[-1], 1),
        }
    )
out = Path(__file__).resolve().parents[1] / "evaluation" / "latency.csv"
with out.open("w", newline="", encoding="utf-8") as f:
    f.write(f"# measured {datetime.now(UTC).isoformat(timespec='seconds')} against {base}\n")
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
for row in rows:
    print(row)
