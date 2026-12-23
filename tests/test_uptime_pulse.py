"""Offline tests: a local HTTP server on 127.0.0.1, no external network.

Run from the project root:  python3 -m unittest discover -s tests -v
"""

import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from uptime_pulse import telegram
from uptime_pulse.checker import check_url
from uptime_pulse.cli import load_targets, main
from uptime_pulse.dashboard import render_dashboard
from uptime_pulse.store import Store


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/ok":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")
        elif self.path == "/missing":
            self.send_response(404)
            self.end_headers()
        else:
            self.send_response(500)
            self.end_headers()

    def log_message(self, *args):  # keep test output clean
        pass


class UptimePulseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_ok_endpoint_is_up(self):
        result = check_url(f"{self.base}/ok", name="local")
        self.assertTrue(result.ok)
        self.assertEqual(result.status_code, 200)
        self.assertIsNotNone(result.latency_ms)

    def test_404_is_down_unless_expected(self):
        self.assertFalse(check_url(f"{self.base}/missing").ok)
        self.assertTrue(
            check_url(f"{self.base}/missing", expected_status=(404,)).ok
        )

    def test_unreachable_is_down_not_exception(self):
        result = check_url("http://127.0.0.1:1/", timeout=2)
        self.assertFalse(result.ok)
        self.assertIsNone(result.status_code)
        self.assertTrue(result.error)

    def test_store_history_and_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "t.db"
            with Store(db) as store:
                store.record(check_url(f"{self.base}/ok", name="local"))
                store.record(check_url(f"{self.base}/missing", name="local"))
                self.assertFalse(store.last_ok(f"{self.base}/missing"))
                self.assertEqual(len(store.history()), 2)
                summary = store.summary()
                self.assertEqual(len(summary), 2)
                up = [s for s in summary if s["url"].endswith("/ok")][0]
                self.assertEqual(up["uptime_pct"], 100.0)
                self.assertTrue(up["last_ok"])

    def test_dashboard_escapes_and_lists_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            with Store(Path(tmp) / "t.db") as store:
                store.record(check_url(f"{self.base}/ok", name="<script>x</script>"))
                page = render_dashboard(store)
            self.assertIn("uptime-pulse status", page)
            self.assertIn("&lt;script&gt;", page)
            self.assertNotIn("<script>x</script>", page)

    def test_telegram_disabled_without_env(self):
        self.assertFalse(telegram.configured(env={}))
        self.assertFalse(telegram.send_alert("hi", env={}))
        self.assertTrue(
            telegram.configured(env={"UPTIME_PULSE_TELEGRAM_TOKEN": "x",
                                     "UPTIME_PULSE_TELEGRAM_CHAT_ID": "1"})
        )

    def test_cli_check_exit_codes_and_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "t.db")
            config = Path(tmp) / "targets.json"
            config.write_text(json.dumps(
                {"targets": [{"name": "local", "url": f"{self.base}/ok"}]}
            ))
            self.assertEqual(load_targets(str(config))[0]["name"], "local")
            self.assertEqual(main(["check", "--config", str(config), "--db", db]), 0)
            self.assertEqual(main(["check", f"{self.base}/missing", "--db", db]), 1)
            out = Path(tmp) / "dashboard.html"
            self.assertEqual(main(["dashboard", "--db", db, "--out", str(out)]), 0)
            self.assertIn("local", out.read_text(encoding="utf-8"))
            self.assertEqual(main(["history", "--db", db]), 0)

    def test_no_token_in_environment_needed(self):
        # The default run must never require secrets.
        for key in ("UPTIME_PULSE_TELEGRAM_TOKEN", "UPTIME_PULSE_TELEGRAM_CHAT_ID"):
            self.assertNotIn(key, os.environ)


if __name__ == "__main__":
    unittest.main()
