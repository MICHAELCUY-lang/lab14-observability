# lab14-observability

Local solution for Assignment 6 / Practice 14, Track B (Docker Compose). The Flask app exposes RED metrics and writes JSON logs. Prometheus evaluates recording and alert rules; Alertmanager sends notifications to a webhook; Grafana loads a dashboard from JSON; Alloy forwards logs from every container in this project to Loki.

Repository: https://github.com/MICHAELCUY-lang/lab14-observability. The local origin remote and runbook URLs are configured for this repository. No files have been pushed yet.

## Start the stack

On Windows, the assignment recommends Ubuntu WSL2 with Docker Desktop integration. The Compose commands below also work in PowerShell. Start Docker Desktop first. Use `python3` in Ubuntu, or `python` / `py` on Windows.

1. Open a terminal in this project folder.
2. Run `python3 scripts/init-env.py`. It generates a random password in `.env`; do not upload that file.
3. Run `docker compose config --quiet`.
4. Run `docker compose up -d --build`.
5. Check `docker compose ps`: all seven services should be Up.
6. Run `python3 scripts/traffic.py` in a second terminal. Keep it running during the experiments.

| Service | Local address |
|---|---|
| App / metrics | http://127.0.0.1:8000/metrics |
| Prometheus | http://127.0.0.1:9090 |
| Alertmanager | http://127.0.0.1:9093 |
| Grafana | http://127.0.0.1:3000/d/lab14-red |
| Loki readiness | http://127.0.0.1:3100/ready |
| Alloy | http://127.0.0.1:12345 |

Grafana login: user `admin`, password from `.env` (read it locally with `cat .env` or `Get-Content .env`). Keep the password out of the report. All published ports bind to 127.0.0.1.

## Validate the configuration

```sh
docker compose exec -T prometheus promtool check config /etc/prometheus/prometheus.yml
docker compose exec -T prometheus promtool check rules /etc/prometheus/rules.yml
docker compose exec -T alertmanager amtool check-config /etc/alertmanager/alertmanager.yml
docker compose exec -T alloy alloy validate /etc/alloy/config.alloy
docker compose run --rm --no-deps -v "$PWD/tests:/tests:ro" lab14-app python -m unittest discover -s /tests -v
```

Promtool should find six rules: three recording rules and three alerts. Successful Alloy validation produces no output. In PowerShell, use `-v "${PWD}/tests:/tests:ro"` for the test mount.

## Project contents

- `app/`: Flask app, dependencies and Dockerfile; the container runs as appuser.
- `compose.yaml`: seven services with the image versions specified in the assignment.
- `monitoring/`: Prometheus, alert rules, Alertmanager, Loki, Alloy, webhook receiver and Grafana provisioning.
- `dashboards/lab14.json`: six panels, UID `lab14-red`, including TODO 2, "p95 by route".
- `runbooks/`: high-error-rate, app-down and high-latency.
- `queries/`: ready-to-use PromQL and LogQL queries.
- `docs/theory.md`: answers to the ten defence questions and the stretch explanation.
- `scripts/record-evidence.py`: automated experiments that preserve actual execution evidence.
- `evidence/`: local execution results; ignored by Git by default.

## Completed TODOs

TODO 1: `HighLatencyP95` checks the p95 recording rule for values above 0.5 seconds for 1m, with `severity: ticket`, a summary using `humanizeDuration`, and a runbook.
TODO 2: the "p95 by route" panel uses histogram_quantile with `sum by (route, le)`, seconds as its unit, and `{{route}}` as its legend.

Small changes from the sample include chaos parameter validation, X-Request-ID on /metrics responses, a `msg="request"` filter to count requests without also counting database timeout messages, parser-error filters in LogQL, persistent Grafana/Alloy/Alertmanager volumes, and inhibition restricted to the same job. The three core recording rules follow the assignment.

## Manual experiments and screenshots

Keep traffic running. In PowerShell, use `curl.exe` if `curl` is an Invoke-WebRequest alias.

```sh
curl -s -X POST "http://127.0.0.1:8000/chaos?error_rate=0.1"
docker compose logs -f webhook
```

Watch Prometheus Alerts: HighErrorRate should become pending, then firing; wait for FIRING in the webhook output. Traffic must exceed 0.5 requests/second. A high error ratio alone will not trigger the alert below that traffic threshold. Plot the three queries in `queries/promql.txt`, capture screenshots, and explain their units.

```sh
curl -s -X POST "http://127.0.0.1:8000/chaos?error_rate=0"
```

Wait for the alert to become inactive and for RESOLVED in the webhook output. Then test latency:

```sh
curl -s -X POST "http://127.0.0.1:8000/chaos?slow_ms=600"
```

Wait for HighLatencyP95 to become pending and firing, and for the FIRING notification. To demonstrate inhibition, stop the app while HighLatencyP95 is still firing:

```sh
docker compose stop lab14-app
```

Wait for AppDown to fire. In Alertmanager, show inhibited alerts. HighLatencyP95 will be suppressed while the alerts overlap. If the symptom has already disappeared as old metric samples leave the query window, explain that condition using the actual evidence. HighErrorRate is also an inhibition target, but there will be no HighErrorRate to inhibit if it recovered during the previous step.

```sh
docker compose start lab14-app
curl -s -X POST "http://127.0.0.1:8000/chaos?error_rate=0&slow_ms=0"
```

Chaos state is held in memory, so restarting the app also restores its defaults. Confirm that the app is UP and the webhook receives RESOLVED.

In Grafana Explore, select Loki and run `queries/logql.txt`. Send a request with a chosen ID:

```sh
curl -si -H "X-Request-ID: demo-local-1" http://127.0.0.1:8000/api/orders
```

Search for `request_id="demo-local-1"`. For a failed request, copy the request_id from a 503 line: the same ID should appear in a "database timeout" message and a request summary.

The dashboard comes from `dashboards/lab14.json`; data sources are provisioned from files. Edit the JSON and allow about 10 seconds for reloading. The data source UIDs must be `prometheus` and `loki`. Metric p95 is measured in seconds; log p95 is measured in milliseconds.

## Automated experiments

```sh
python3 scripts/record-evidence.py
```

The script changes chaos settings, stops/starts only lab14-app, generates traffic, and writes the UTC timeline, alert states, notifications and PromQL/LogQL results to `evidence/`. It takes several minutes because of `for: 1m` and the rolling windows. Run it separately from manual experiments and unnecessary extra traffic. It records API and command output; UI screenshots included in this package were captured separately. Archive previous evidence before another run so that results from different runs are kept distinct.

## Publish to the configured GitHub repository

```sh
python3 scripts/set-repo.py https://github.com/MICHAELCUY-lang/lab14-observability
git init -b main
git add .gitignore README.md app monitoring dashboards runbooks queries scripts tests docs compose.yaml
git status --short
git commit -m "Complete observability lab with RED metrics, alerts, dashboard and logs"
git remote add origin https://github.com/MICHAELCUY-lang/lab14-observability.git
git push -u origin main
```

The working folder already contains local commits and the origin remote, so skip `git init` and `git remote add` there. The ZIP omits Git history; use those commands when starting from the ZIP. If the remote repository was created with an initial README, clone it and copy the project into that clone to avoid unrelated histories. Before committing, confirm that `.env` is not staged. After updating runbook URLs:

```sh
curl -X POST http://127.0.0.1:9090/-/reload
```

GitHub publication and Canvas submission are deferred at this local stage.

## Stop the stack

Stop traffic with Ctrl+C, then use `docker compose stop` to preserve data and `docker compose start` to resume. Use `docker compose down` to remove containers and the network. `docker compose down -v` also removes stored data; use it when you intend to clear the lab results.
