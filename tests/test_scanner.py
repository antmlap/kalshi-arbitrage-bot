"""Offline checks. Never contact a market, use account data or submit an order."""
import contextlib
import io
import os
import sys
import unittest
from unittest.mock import patch

from bot import KalshiArbitrageBot, main
from kalshi_client import KalshiClient


class PublicClientTests(unittest.TestCase):
    def setUp(self):
        config = {
            "KALSHI_API_BASE_URL": "https://example.invalid",
            "KALSHI_API_KEY": "dummy-id",
            "KALSHI_API_SECRET": "dummy-secret",
            "API_MIN_INTERVAL": "0",
        }
        env = patch.dict(os.environ, config, clear=True)
        env.start()
        self.addCleanup(env.stop)
        send = patch("requests.Session.send")
        self.send = send.start()
        self.addCleanup(send.stop)
        self.send.return_value.status_code = 200
        self.send.return_value.json.return_value = {"markets": [{"ticker": "SAMPLE"}]}
        self.client = KalshiClient()
        self.addCleanup(self.client.session.close)

    def test_scan_omits_configured_credentials_and_sets_timeout(self):
        self.assertEqual(self.client.get_markets(), [{"ticker": "SAMPLE"}])
        self.send.assert_called_once()
        request = self.send.call_args.args[0]
        self.assertEqual(request.method, "GET")
        self.assertNotIn("dummy-secret", str(request.headers))
        self.assertNotIn("dummy-id", str(request.headers))
        self.assertIsNotNone(self.send.call_args.kwargs.get("timeout"))

    def test_unsupported_private_operations_stop_before_network(self):
        self.assertIsNone(self.client.get_portfolio())
        self.assertIsNone(self.client.place_order("SAMPLE", "yes", "buy", 1, 5))
        self.send.assert_not_called()

    def test_cli_rejects_execution_before_scanning(self):
        with patch.object(sys, "argv", ["bot.py", "--auto-execute"]), \
                contextlib.redirect_stderr(io.StringIO()) as stderr, \
                self.assertRaises(SystemExit) as result:
            main()
        self.assertEqual(result.exception.code, 2)
        self.assertIn("read-only", stderr.getvalue())
        self.send.assert_not_called()

    @patch("bot.time.sleep")
    def test_one_scan_does_not_sleep_after_completion(self, sleep):
        bot = KalshiArbitrageBot()
        self.addCleanup(bot.client.session.close)
        with patch.object(bot, "scan_all_opportunities", return_value=([], [], 0)) as scan:
            bot.run_continuous(max_scans=1)
        scan.assert_called_once()
        sleep.assert_not_called()


class RequestTests(unittest.TestCase):
    @patch("kalshi_client.time.sleep")
    @patch("requests.Session.send")
    def test_rate_limit_retries_once_with_timeout(self, send, sleep):
        import requests

        limited = requests.Response()
        limited.status_code = 429
        limited.headers["Retry-After"] = "1"
        send.return_value = limited
        client = KalshiClient()
        self.addCleanup(client.session.close)
        with self.assertRaises(requests.HTTPError):
            client._make_request("GET", "/markets")
        self.assertEqual(send.call_count, 2)
        self.assertEqual(client.request_count, 2)
        self.assertEqual(sleep.call_count, 1)
        self.assertGreater(sleep.call_args.args[0], 0)
        self.assertTrue(all(call.kwargs["timeout"] for call in send.call_args_list))
