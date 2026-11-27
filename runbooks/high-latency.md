# HighLatencyP95

**Meaning.** The one-minute histogram estimate of p95 is above 0.5 seconds for one minute. Severity: ticket. At least part of the order path is slow.

**Check.** Query `job:http_request_duration_seconds:p95_1m{job="lab14-app"}`, inspect the dashboard's p95 by route panel, then query Loki:
`{service="lab14-app"} | json | __error__="" | msg="request" | duration_ms > 500`.
Compare with `up{job="lab14-app"}` and the error ratio. Metric latency is in seconds; logged duration_ms is in milliseconds.

**Recover.** In this lab:
`curl -s -X POST "http://localhost:8000/chaos?slow_ms=0"`.
Keep traffic running; confirm p95 falls below 0.5, the alert becomes inactive, and the webhook receives RESOLVED. Bucket interpolation means metric p95 is an estimate, not an exact request duration.

**Escalate.** If latency persists for five minutes, send the app maintainer / instructor the UTC times, version, affected routes, graph and one slow request_id.
