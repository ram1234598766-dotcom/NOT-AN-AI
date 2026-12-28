import json
import logging
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import config
from agent import JsonLogFormatter


class ConfigTests(unittest.TestCase):
    def test_defaults_are_local_and_bounded(self):
        with patch.dict(os.environ, {}, clear=True):
            settings = config.load_config()
        self.assertEqual(settings.database_path, config.ROOT / "agent.db")
        self.assertEqual(settings.port, 8080)
        self.assertEqual(settings.request_max_bytes, 100000)
        self.assertEqual(settings.research_timeout_seconds, 10)
        self.assertEqual(settings.log_level, "INFO")
        self.assertEqual(settings.max_concurrent_requests, 8)

    def test_environment_overrides(self):
        values = {
            "NOT_AN_AI_DB": "~/not-an-ai-test.sqlite3",
            "NOT_AN_AI_PORT": "0",
            "NOT_AN_AI_MAX_REQUEST_BYTES": "50000",
            "NOT_AN_AI_RESEARCH_TIMEOUT": "5",
            "NOT_AN_AI_LOG_LEVEL": "debug",
            "NOT_AN_AI_MAX_CONCURRENT_REQUESTS": "12",
        }
        with patch.dict(os.environ, values, clear=True):
            settings = config.load_config()
        self.assertEqual(settings.database_path, Path("~/not-an-ai-test.sqlite3").expanduser())
        self.assertEqual(settings.port, 0)
        self.assertEqual(settings.request_max_bytes, 50000)
        self.assertEqual(settings.research_timeout_seconds, 5)
        self.assertEqual(settings.log_level, "DEBUG")
        self.assertEqual(settings.max_concurrent_requests, 12)

    def test_json_log_formatter_emits_structured_fields(self):
        record = logging.LogRecord("agent.http", logging.WARNING, "", 0, "request failed: %s", ("timeout",), None)
        payload = json.loads(JsonLogFormatter().format(record))
        self.assertEqual(payload["level"], "WARNING")
        self.assertEqual(payload["logger"], "agent.http")
        self.assertEqual(payload["message"], "request failed: timeout")
        self.assertIn("timestamp", payload)

    def test_rejects_invalid_settings(self):
        cases = (
            ({"NOT_AN_AI_PORT": "65536"}, "NOT_AN_AI_PORT"),
            ({"NOT_AN_AI_MAX_REQUEST_BYTES": "0"}, "NOT_AN_AI_MAX_REQUEST_BYTES"),
            ({"NOT_AN_AI_RESEARCH_TIMEOUT": "61"}, "NOT_AN_AI_RESEARCH_TIMEOUT"),
            ({"NOT_AN_AI_LOG_LEVEL": "VERBOSE"}, "NOT_AN_AI_LOG_LEVEL"),
            ({"NOT_AN_AI_MAX_CONCURRENT_REQUESTS": "0"}, "NOT_AN_AI_MAX_CONCURRENT_REQUESTS"),
            ({"NOT_AN_AI_MAX_CONCURRENT_REQUESTS": "65"}, "NOT_AN_AI_MAX_CONCURRENT_REQUESTS"),
        )
        for values, expected in cases:
            with self.subTest(values=values), patch.dict(os.environ, values, clear=True):
                with self.assertRaisesRegex(ValueError, expected):
                    config.load_config()


if __name__ == "__main__":
    unittest.main()
