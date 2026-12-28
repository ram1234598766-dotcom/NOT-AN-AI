import unittest
from text_tools import handle

class TextToolsTests(unittest.TestCase):
    def test_extractive(self):
        r = handle("/summarize Apples grow. Pears grow. Apples grow quickly. Apples are fruit.")
        self.assertEqual(r["mode"], "local text tools")
        self.assertIn("Apples", r["answer"])
    def test_keywords_deterministic(self):
        self.assertEqual(handle("/keywords cat dog cat")["answer"], "Keywords (word frequency):\ncat: 2\ndog: 1")
    def test_outline(self):
        self.assertIn("2.", handle("/outline First sentence. Second sentence.")["answer"])
    def test_empty(self):
        self.assertIn("Paste text", handle("/summarize")["answer"])
    def test_unknown(self):
        self.assertIsNone(handle("normal question"))
    def test_no_network(self):
        from unittest.mock import patch
        with patch("urllib.request.urlopen", side_effect=AssertionError("network called")):
            self.assertIn("Keywords", handle("/keywords local local")["answer"])
