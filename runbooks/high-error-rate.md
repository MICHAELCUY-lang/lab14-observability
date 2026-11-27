# HighErrorRate

**Meaning and impact.** More than 2% of requests return 5xx over one minute, with traffic above 0.5 requests/s, continuously for one minute. Orders may fail. Severity: page.

1. Confirm the signal in Prometheus:
   `job:http_errors:ratio_rate1m{job="lab14-app"}` and
   `job:http_requests:rate1m{job="lab14-app"}`.
2. Check `up{job="lab14-app"}`; if it is 0, follow the AppDown runbook.
3. In Loki, run `{service="lab14-app"} | json | __error__="" | msg="request" | status >= 500`.
   Copy a failed request's request_id and run
   `{service="lab14-app"} | json | __error__="" | request_id="COPIED_ID"`.
4. Run `docker compose logs --tail=100 lab14-app` and
   `curl -s http://localhost:8000/version`; compare the error start with a configuration or release change.

**Recovery.** For this lab, reset the fault switch:
`curl -s -X POST "http://localhost:8000/chaos?error_rate=0&slow_ms=0"`.
If code changed, review and restore the last known working version, then
`docker compose up -d --build lab14-app`. Keep traffic running while verifying the ratio falls below 2%, the alert becomes inactive, and the webhook receives RESOLVED. A one-minute rolling window means recovery is not immediate.

**Escalation.** Contact the app maintainer / assigned lab partner or instructor if it remains unhealthy for five minutes after rollback. Include UTC timestamps, the release version, the ratio and request rate, one failing request_id, and relevant logs. No personal contact has been invented.
