import unittest
from chrome_research_command import run

class ChromeResearchCommandTests(unittest.TestCase):
    def test_explicit_search_options_and_sources(self):
        calls = []
        def search(question, **options):
            calls.append((question, options))
            return [
                {"title": "Example", "url": "https://example.com/a",
                 "snippet": "Quantum computing uses quantum mechanical principles."},
                {"title": "Duplicate", "url": "https://example.com/a",
                 "snippet": "Duplicate excerpt"},
                {"title": "Unsafe", "url": "http://localhost/",
                 "snippet": "Private destination"},
            ]
        result = run("  quantum computing  ", search)
        self.assertEqual(calls, [("quantum computing", {"limit": 3, "read_pages": False})])
        self.assertEqual(len(result["sources"]), 1)
        self.assertEqual(result["sources"][0]["source_category"], "general")
        self.assertIn("https://example.com/a", result["answer"])
        self.assertTrue(result["evidence"])
        self.assertIn("not independently verified", result["mode"])

    def test_source_signals_are_transparent_and_not_a_trust_score(self):
        rows = [
            {"title": "A", "url": "https://www.research.edu/a",
             "snippet": "Quantum computing uses quantum mechanical principles."},
            {"title": "B", "url": "https://research.edu/b",
             "snippet": "Quantum computing uses quantum mechanical principles."},
            {"title": "C", "url": "https://example.com/c",
             "snippet": "Quantum computing uses quantum mechanical principles."},
        ]
        result = run("quantum computing", lambda *a, **k: rows)
        self.assertEqual(len(result["source_signals"]), 3)
        first = result["source_signals"][0]
        self.assertEqual(first["domain_hint"], "academic-domain")
        self.assertEqual(first["matched_topic_terms"], ["computing", "quantum"])
        self.assertEqual(first["matching_domains_in_results"], 1)
        self.assertIn("not source credibility", first["limitations"])
        self.assertNotIn("trust_score", first)

    def test_invalid_questions_do_not_search(self):
        def search(*args, **kwargs):
            self.fail("Invalid input must not start Chrome")
        for value in ("", "  ", "x" * 301, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                run(value, search)

    def test_possible_disagreements_are_returned_separately(self):
        rows = [
            {"title": "A", "url": "https://one.example/a",
             "snippet": "Quantum computing performance increases with improved error correction."},
            {"title": "B", "url": "https://two.example/b",
             "snippet": "Quantum computing performance decreases with improved error correction."},
        ]
        result = run("quantum computing", lambda *a, **k: rows)
        self.assertEqual(len(result["possible_disagreements"]), 1)
        self.assertEqual(result["possible_disagreements"][0]["type"], "possible-disagreement")

    def test_empty_results(self):
        result = run("example", lambda *a, **k: [])
        self.assertEqual(result["sources"], [])
        self.assertIn("No relevant", result["answer"])
        self.assertFalse(result["evidence"])

    def test_irrelevant_sources_are_not_evidence(self):
        result = run("quantum physics", lambda *a, **k: [{"title": "Other", "url": "https://example.com", "snippet": "A completely unrelated gardening article."}])
        self.assertTrue(result["sources"])
        self.assertFalse(result["evidence"])

    def test_source_limit(self):
        def search(*args, **kwargs):
            return [{"title": str(i), "url": "https://example.com/" + str(i),
                     "snippet": "Example search excerpt"} for i in range(20)]
        self.assertEqual(len(run("example", search)["sources"]), 10)

if __name__ == "__main__":
    unittest.main()
