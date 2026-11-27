import io
import json
import logging
import unittest

from app import CHAOS, JsonFormatter, app, log


class ObservabilityTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.old_chaos = dict(CHAOS)
        CHAOS.update(error_rate=0, slow_ms=0)
        self.stream = io.StringIO()
        self.handler = logging.StreamHandler(self.stream)
        self.handler.setFormatter(JsonFormatter())
        log.addHandler(self.handler)

    def tearDown(self):
        CHAOS.update(self.old_chaos)
        log.removeHandler(self.handler)

    def test_failed_request_can_be_followed_across_two_log_lines(self):
        self.client.post("/chaos?error_rate=1")
        self.stream.truncate(0)
        self.stream.seek(0)
        res = self.client.get("/api/orders", headers={"X-Request-ID": "test-request-503"})
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.headers["X-Request-ID"], "test-request-503")
        lines = [json.loads(line) for line in self.stream.getvalue().splitlines()]
        self.assertEqual(len(lines), 2)
        self.assertEqual({line["request_id"] for line in lines}, {"test-request-503"})
        self.assertEqual(lines[-1]["status"], 503)
        self.assertEqual(lines[-1]["msg"], "request")

    def test_metrics_expose_counter_and_histogram_without_scrape_feedback(self):
        self.client.get("/api/orders")
        first = self.client.get("/metrics").data.decode()
        second = self.client.get("/metrics").data.decode()
        self.assertIn('http_requests_total{method="GET",route="/api/orders",status="200"}', first)
        self.assertIn("http_request_duration_seconds_bucket", first)
        self.assertNotIn('route="/metrics"', second)
        metric = lambda s: [x for x in s.splitlines() if x.startswith("http_requests_total{")]
        self.assertEqual(metric(first), metric(second))

    def test_invalid_chaos_is_rejected_without_partial_update(self):
        before = dict(CHAOS)
        for query in ["error_rate=2", "error_rate=nan", "slow_ms=-1", "error_rate=0.5&slow_ms=abc"]:
            self.assertEqual(self.client.post("/chaos?" + query).status_code, 400)
            self.assertEqual(CHAOS, before)

    def test_unknown_urls_share_one_bounded_metric_route(self):
        for suffix in ["customer-123", "customer-456"]:
            self.assertEqual(self.client.get("/" + suffix).status_code, 404)
        text = self.client.get("/metrics").data.decode()
        self.assertIn('route="unmatched"', text)
        self.assertNotIn('route="/customer-123"', text)


if __name__ == "__main__":
    unittest.main()
