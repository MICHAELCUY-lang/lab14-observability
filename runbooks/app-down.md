# AppDown

**Meaning and impact.** `up{job="lab14-app"} == 0` or its series is absent for 30 seconds. Prometheus cannot scrape at least one expected app target, or none is discovered. A scrape failure alone does not prove all user requests fail. Severity: page.

1. Check `up{job="lab14-app"}` in Prometheus and inspect Target health for the scrape error.
2. Run `docker compose ps -a` and `docker compose logs --tail=100 lab14-app`.
3. Run `curl -i http://localhost:8000/healthz` and
   `curl -s http://localhost:8000/metrics`.
4. If the app responds locally but scraping fails, check
   `monitoring/prometheus.yml` for `lab14-app:8000`, the Compose network, and
   `docker compose logs --tail=100 prometheus`.

**Recovery.** For the deliberate stop, use `docker compose start lab14-app`.
For a bad build, restore reviewed source and run
`docker compose up -d --build lab14-app`.
Confirm `up=1`, healthz returns 200, AppDown becomes inactive, and the webhook receives RESOLVED. Inspect Alloy if log discovery has not recovered after about a minute.

**Notification behavior.** AppDown inhibits HighErrorRate and HighLatencyP95 with the same job label while they overlap. Inhibition changes notifications in Alertmanager; it does not change Prometheus alert evaluation. No symptom to inhibit is expected once stale metrics age out.

**Escalation.** Contact the app maintainer / lab partner or instructor if a restart or rollback does not recover within five minutes. Attach the target error, container state, last logs, and UTC incident times.
