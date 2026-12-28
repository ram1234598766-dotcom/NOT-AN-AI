import unittest
import inspect
from browser_research import research
from unittest.mock import patch
from browser_research import queries, source_url, safe_host, summarize

class BrowserResearchTests(unittest.TestCase):
    def test_page_visits_default_off(self):
        self.assertFalse(inspect.signature(research).parameters["read_pages"].default)

    def test_empty_summary(self):
        self.assertIn("No relevant", summarize([], "question"))
    def test_queries(self):
        self.assertEqual(len(queries("gravity", 3)), 3)
        with self.assertRaises(ValueError):
            queries("  ")

    def test_google_redirect(self):
        self.assertEqual(source_url("/url?q=https%3A%2F%2Fexample.com"), "https://example.com")
        self.assertEqual(source_url("http://example.com"), "")
        self.assertEqual(source_url("https://google.com/search?q=x"), "")

    @patch("browser_research.socket.getaddrinfo", return_value=[(0,0,0,"",("127.0.0.1",443))])
    def test_private_address(self, dns):
        self.assertFalse(safe_host("https://example.com"))
        self.assertFalse(safe_host("https://localhost"))

    def test_summary(self):
        rows = [{"url":"https://example.com","snippet":"Gravity attracts objects toward one another. Gravity attracts objects toward one another."}]
        self.assertEqual(summarize(rows,"gravity").count("https://example.com"), 1)
        self.assertIn("No relevant", summarize([], "gravity"))

if __name__ == "__main__":
    unittest.main()
