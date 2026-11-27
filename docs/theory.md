# Defence answers

## 1. RED and USE

RED means Rate, Errors and Duration. This lab measures requests per second, the 5xx error ratio and the distribution of application latency. USE means Utilization, Saturation and Errors for resources such as CPU, memory, disk and network. In Track A, kube-prometheus-stack installs node-exporter for host metrics and kube-state-metrics for Kubernetes object state. CPU saturation includes signals such as run queues or throttling, beyond CPU utilization alone. This Track B implementation focuses on RED and does not install node-exporter.

## 2. Counters, rate and restarts

http_requests_total accumulates requests since the process started; a value of 10,000 alone does not describe the current load. rate(counter[1m]) estimates the increase per second over a one-minute window and accounts for counter resets when a process restarts. It requires at least two samples and cannot recover requests that were never scraped. Across multiple pods, calculate rate for each series before summing; summing counters before calculating rate can hide resets.

## 3. The error-ratio query

The numerator sums the rate of 5xx requests for job lab14-app; the denominator sums the rate of all requests for that job. A result of 0.1 means 10%, with no physical unit. The ratio distinguishes one error in ten requests (10%) from one error in a thousand requests (0.1%). Before the first 5xx response, the status 503 child counter does not exist, so the numerator is empty rather than automatically zero. A window without traffic can produce NaN or empty series; the additional rate >0.5 condition avoids paging on very small amounts of traffic.

## 4. Histograms and p95

rate(bucket[1m]) calculates the sample rate in each cumulative bucket. sum by (le) preserves bucket boundaries while combining instances. histogram_quantile(0.95, ...) estimates the value below which 95% of observations fall. Averaging pod-level p95 values does not produce the p95 of all requests, because pods may have very different traffic volumes and distributions. Bucket boundaries determine interpolation precision. With boundaries at 0.5 and 0.75 seconds, results near the 0.5 threshold remain estimates. Convert alert_p95_ms to seconds when comparing it with this histogram: 500 ms = 0.5 s. Add buckets around the threshold when greater precision is needed.

## 5. for: 1m and notification delay

An expression that becomes true makes an alert pending. It must remain true for the same label set for one minute before firing. If it becomes false, the pending timer resets. Other delays include waiting for the next scrape (5s), the next rule evaluation (5s), the effect of the 1m rolling window, delivery to Alertmanager and group_wait of 10s. Updates may wait for group_interval of 1m. Prometheus determines pending and firing; the webhook arrival time is later than the start of the errors.

## 6. Prometheus and Alertmanager

Prometheus scrapes and stores series, evaluates queries and rules, and determines when an alert fires. Alertmanager routes, groups, deduplicates and suppresses notifications. Grouping combines alerts with the same group_by label values. Inhibition suppresses symptoms while a related source alert is firing, such as AppDown suppressing HighLatencyP95 for the same job. A silence is manual suppression based on matchers and a time interval, for example during maintenance. Neither changes whether the alert is firing in Prometheus. send_resolved: true requests a notification after recovery.

## 7. Discovery in Track A

Although the local implementation uses Track B, the Track A discovery chain is: the operator selects a ServiceMonitor; the ServiceMonitor selects a Service; the Service selects pods. The ServiceMonitor selector must match the Service labels; the endpoint port must match the Service port name (http); the Service selector must match the pod labels. The release: monitoring metadata label must match the serviceMonitorSelector on the Prometheus resource belonging to Helm release monitoring. Namespace selectors must also allow lab14. The same release label on a PrometheusRule allows its rules to be discovered. Track B uses the static target lab14-app:8000 in prometheus.yml.

## 8. request_id and cardinality

Each request has a nearly unique ID. Using it as a stored Loki label would create a very large number of streams and increase index overhead. High cardinality in Prometheus also creates too many time series. Keep request_id as a JSON field, use stable service/project labels to select streams, then parse and filter at query time. To follow a request, read X-Request-ID or copy an ID from a 503 log, then run {service="lab14-app"} | json | __error__="" | request_id="ID". A failed 503 request has one error message and one request summary.

## 9. Dashboards as code

The dashboard source is dashboards/lab14.json, with UID lab14-red. Provisioning tells Grafana to read that folder every 10 seconds. A recreated Grafana container loads the data sources and dashboard from the same files. The grafana-data volume preserves other state, while JSON remains the dashboard source. Changes made only in the UI can be rejected or overwritten by provisioning; edit or export the JSON and commit it. The password is stored in a local .env file ignored by Git.

## 10. Reuse in the final project

The practice document describes the campus-app pattern: RED metrics with method/route/status, a ServiceMonitor, PrometheusRule, dashboard ConfigMap, Loki/Alloy, tested alerts, runbooks and following one request_id. Reusable files include app instrumentation, queries, dashboard JSON, recording and alert rules, the two runbooks and Loki/Alloy configuration. For Kubernetes, adapt the Compose configuration into Helm values, a PrometheusRule, ServiceMonitor and dashboard ConfigMap as shown in Track A. The separate final-project rubric was not provided, so its exact monitoring and logging requirements must be checked against that document.

# Stretch: a maintenance silence

The selected stretch is a 15-minute maintenance silence.

```sh
docker compose exec alertmanager amtool --alertmanager.url=http://localhost:9093 silence add alertname=AppDown --duration=15m --comment="planned restart" --author=local-student
docker compose exec alertmanager amtool --alertmanager.url=http://localhost:9093 silence query
```

Record the silence ID returned by the command. When the app is stopped, AppDown can still become pending/firing in Prometheus, while Alertmanager suppresses notifications until the silence ends or is expired:

```sh
docker compose exec alertmanager amtool --alertmanager.url=http://localhost:9093 silence expire SILENCE_ID
```

Create this silence after the main AppDown FIRING demonstration so that its required notification is delivered. The report contains the actual stretch results; the commands alone do not prove execution.

Additional SLO concept: a 99% success target permits a 1% error budget. A threshold of 14.4 times that budget equals a 14.4% error ratio. An error ratio of 20% exceeds it; 5% does not, provided both the 5m and 1h windows actually show those ratios. After a sudden change, the 1h window may take time to cross the threshold. This is a conceptual burn-rate explanation, not a tested SLO experiment.
