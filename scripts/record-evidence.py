"""Run real fault experiments and preserve API/command output. No synthetic results."""
import json
import pathlib
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "evidence"
OUT.mkdir(exist_ok=True)
timeline = []
stop = threading.Event()


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def save(name, value):
    path = OUT / (name + (".txt" if isinstance(value, str) else ".json"))
    path.write_text(value if isinstance(value, str) else json.dumps(value, indent=2), encoding="utf-8")


def mark(message):
    print(stamp(), message, flush=True)
    timeline.append({"time_utc": stamp(), "event": message})
    save("timeline", timeline)


def get(url, data=None, headers=None):
    url = url.replace("http://localhost:", "http://127.0.0.1:")
    req = urllib.request.Request(url, data=data, headers=headers or {})
    with urllib.request.urlopen(req, timeout=20) as res:
        return res.read().decode()


def api(url):
    return json.loads(get(url))


def cmd(*args):
    p = subprocess.run(["docker", "compose", *args], cwd=ROOT, capture_output=True, text=True)
    output = p.stdout + p.stderr
    if p.returncode:
        raise RuntimeError(output)
    return output


def chaos(error_rate=0, slow_ms=0):
    return api_post("http://localhost:8000/chaos?" + urllib.parse.urlencode({
        "error_rate": error_rate, "slow_ms": slow_ms}))


def api_post(url):
    return json.loads(get(url, data=b""))


def traffic():
    while not stop.is_set():
        try:
            get("http://localhost:8000/api/orders")
        except (OSError, urllib.error.URLError):
            pass
        stop.wait(0.1)


def prom(query):
    return api("http://localhost:9090/api/v1/query?" + urllib.parse.urlencode({"query": query}))


def snapshot(name):
    save(name + "-alerts", api("http://localhost:9090/api/v1/alerts"))
    save(name + "-alertmanager", api("http://localhost:9093/api/v2/alerts"))
    save(name + "-webhook", cmd("logs", "--no-color", "--timestamps", "webhook"))


def wait_state(alert, state, timeout=180):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        alerts = api("http://localhost:9090/api/v1/alerts")["data"]["alerts"]
        matches = [a for a in alerts if a["labels"]["alertname"] == alert]
        observed = matches[0]["state"] if matches else "inactive"
        if observed == state:
            name = alert.lower() + "-" + state
            snapshot(name)
            mark(alert + " -> " + state)
            return
        time.sleep(2)
    raise TimeoutError(alert + " did not reach " + state)


def wait_webhook(alert, status, timeout=150):
    token = "[" + status + "] " + alert
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        output = cmd("logs", "--no-color", "--timestamps", "webhook")
        if token in output:
            save(alert.lower() + "-" + status.lower() + "-notification", output)
            mark(token + " received by webhook")
            return
        time.sleep(3)
    raise TimeoutError(token)


def loki(query, instant=False):
    endpoint = "query" if instant else "query_range"
    params = {"query": query, "limit": 100}
    if not instant:
        params["start"] = str(int((time.time() - 900) * 1e9))
        params["end"] = str(int(time.time() * 1e9))
    return api("http://localhost:3100/loki/api/v1/" + endpoint + "?" + urllib.parse.urlencode(params))


def await_loki(query):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        result = loki(query)
        if result["data"]["result"]:
            return result
        time.sleep(3)
    raise TimeoutError("Loki did not return matching logs")


try:
    save("01-compose-ps", cmd("ps"))
    save("02-promtool", cmd("exec", "-T", "prometheus", "promtool", "check", "config", "/etc/prometheus/prometheus.yml"))
    save("03-rules-check", cmd("exec", "-T", "prometheus", "promtool", "check", "rules", "/etc/prometheus/rules.yml"))
    save("04-alertmanager-check", cmd("exec", "-T", "alertmanager", "amtool", "check-config", "/etc/alertmanager/alertmanager.yml"))
    save("05-alloy-check", cmd("exec", "-T", "alloy", "alloy", "validate", "/etc/alloy/config.alloy") or "Alloy validation passed (exit 0; no output).")
    chaos()
    threading.Thread(target=traffic, daemon=True).start()
    mark("Baseline traffic started")
    time.sleep(35)
    save("06-targets", api("http://localhost:9090/api/v1/targets"))
    save("07-rules-loaded", api("http://localhost:9090/api/v1/rules"))
    save("08-metrics", get("http://localhost:8000/metrics"))
    mark("Baseline targets, metrics and loaded rules captured")
    chaos(error_rate=0.1)
    mark("Injected ERROR_RATE=0.1")
    wait_state("HighErrorRate", "pending")
    wait_state("HighErrorRate", "firing")
    wait_webhook("HighErrorRate", "FIRING")
    save("09-promql-rate-by-route", prom('sum by (route) (rate(http_requests_total{job="lab14-app"}[1m]))'))
    save("10-promql-error-ratio", prom('job:http_errors:ratio_rate1m{job="lab14-app"}'))
    save("11-logql-5xx", await_loki('{service="lab14-app"} | json | __error__="" | msg="request" | status >= 500'))
    # A forced 503 provides a deterministic failed-request trace.
    chaos(error_rate=1)
    rid = "demo-local-503"
    try:
        get("http://localhost:8000/api/orders", headers={"X-Request-ID": rid})
    except urllib.error.HTTPError as error:
        save("12-request-response", "HTTP " + str(error.code) + "\nX-Request-ID: " + error.headers.get("X-Request-ID", "") + "\n" + error.read().decode())
    save("13-logql-request-id", await_loki('{service="lab14-app"} | json | __error__="" | request_id="' + rid + '"'))
    save("14-logql-count-by-status", loki('sum by (status) (count_over_time({service="lab14-app"} | json | __error__="" | msg="request" [5m]))', instant=True))
    chaos()
    mark("Recovered ERROR_RATE=0")
    wait_state("HighErrorRate", "inactive")
    wait_webhook("HighErrorRate", "RESOLVED")
    chaos(slow_ms=600)
    mark("Injected SLOW_MS=600")
    wait_state("HighLatencyP95", "pending")
    wait_state("HighLatencyP95", "firing")
    wait_webhook("HighLatencyP95", "FIRING")
    save("15-promql-p95", prom('job:http_request_duration_seconds:p95_1m{job="lab14-app"}'))
    save("16-promql-p95-by-route", prom('histogram_quantile(0.95, sum by (route, le) (rate(http_request_duration_seconds_bucket{job="lab14-app"}[1m])))'))
    save("17-logql-p95-ms", loki('quantile_over_time(0.95, {service="lab14-app"} | json | msg="request" | path="/api/orders" | unwrap duration_ms | __error__="" [1m]) by (path)', instant=True))
    cmd("stop", "lab14-app")
    mark("Stopped app while HighLatencyP95 was active")
    wait_state("AppDown", "pending")
    wait_state("AppDown", "firing")
    # Alertmanager needs the source alert before it marks the symptom inhibited.
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        alerts = api("http://localhost:9093/api/v2/alerts")
        if any(a["labels"]["alertname"] == "HighLatencyP95" and a["status"]["inhibitedBy"] for a in alerts):
            save("18-inhibition", alerts)
            mark("HighLatencyP95 inhibited by AppDown")
            break
        time.sleep(1)
    else:
        save("18-inhibition", alerts)
        mark("No overlapping symptom remained in Alertmanager; inspect saved states")
    wait_webhook("AppDown", "FIRING")
    cmd("start", "lab14-app")
    mark("Restarted app; in-memory chaos resets to defaults")
    wait_state("AppDown", "inactive")
    wait_webhook("AppDown", "RESOLVED")
    wait_state("HighLatencyP95", "inactive")
    wait_webhook("HighLatencyP95", "RESOLVED")
    chaos()
    save("19-final-compose-ps", cmd("ps"))
    snapshot("20-final")
    mark("All experiments completed; app healthy; traffic stopping")
finally:
    stop.set()
    try:
        cmd("start", "lab14-app")
        chaos()
    except Exception as exc:
        mark("Cleanup requires attention: " + str(exc))
