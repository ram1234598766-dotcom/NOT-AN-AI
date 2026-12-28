import unittest
from unittest.mock import AsyncMock, MagicMock
import inspect
import re
import browser_research
from browser_research import research
from unittest.mock import patch
from browser_research import queries, source_url, safe_host, summarize

class BrowserResearchTests(unittest.TestCase):
    def test_page_visits_default_off(self):
        self.assertFalse(inspect.signature(research).parameters["read_pages"].default)

    @patch("browser_research._research", return_value=[])
    def test_invalid_input_never_launches(self, launch):
        with self.assertRaises(ValueError):
            research("   ")
        launch.assert_not_called()

    @patch("browser_research._research", return_value=[])
    def test_concurrent_research_is_rejected(self, launch):
        self.assertTrue(browser_research._RESEARCH_LOCK.acquire(blocking=False))
        try:
            with self.assertRaises(RuntimeError):
                research("gravity")
            launch.assert_not_called()
        finally:
            browser_research._RESEARCH_LOCK.release()
        self.assertEqual(research("gravity"), [])
        launch.assert_called_once()

    @patch("browser_research._research", side_effect=RuntimeError("blocked"))
    def test_failure_releases_lock(self, launch):
        for _ in range(2):
            with self.assertRaisesRegex(RuntimeError, "blocked"):
                research("gravity")
        self.assertEqual(launch.call_count, 2)

    def test_parallel_results_merge_in_query_order_and_deduplicate(self):
        first = {"url":"https://example.com/a","query":"first"}
        duplicate = {"url":"https://example.com/a","query":"second"}
        second = {"url":"https://example.com/b","query":"second"}
        self.assertEqual(browser_research.merge_results([[first],[duplicate,second],[]]), [first,second])

    def test_challenge_pattern_recognizes_common_verification_messages(self):
        for message in ("Our systems detected unusual traffic", "Please verify you are human",
                        "CAPTCHA required", "Confirm you are not a robot"):
            with self.subTest(message=message):
                self.assertIsNotNone(re.search(browser_research.CHALLENGE_TEXT, message, re.I))
        self.assertIsNone(re.search(browser_research.CHALLENGE_TEXT,
                                    "Quantum computing research results", re.I))

    def test_challenge_helper_returns_boolean(self):
        import asyncio
        page = MagicMock()
        locator = page.locator.return_value
        locator.count = AsyncMock(return_value=1)
        self.assertTrue(asyncio.run(browser_research.has_challenge(page)))
        locator.count = AsyncMock(return_value=0)
        self.assertFalse(asyncio.run(browser_research.has_challenge(page)))

    @patch("browser_research.has_challenge", new_callable=AsyncMock, return_value=False)
    @patch("browser_research.safe_host", return_value=True)
    def test_parallel_page_reads_preserve_failed_excerpts(self, safe, challenge):
        import asyncio
        browser = MagicMock()
        good, bad = MagicMock(), MagicMock()
        for page in (good, bad):
            page.route = AsyncMock()
            page.goto = AsyncMock()
            page.close = AsyncMock()
        good.locator.return_value.inner_text = AsyncMock(return_value="Readable article")
        bad.goto.side_effect = RuntimeError("unavailable")
        browser.new_page = AsyncMock(side_effect=[good, bad])
        rows = [{"url":"https://example.com/a","snippet":"Original A"},
                {"url":"https://example.com/b","snippet":"Original B"}]
        asyncio.run(browser_research.read_sources(browser, rows))
        self.assertEqual(rows[0]["snippet"], "Readable article")
        self.assertEqual(rows[0]["snippet_origin"], "page")
        self.assertEqual(rows[1]["snippet"], "Original B")
        self.assertNotIn("snippet_origin", rows[1])
        good.close.assert_awaited_once()
        bad.close.assert_awaited_once()

    @patch("browser_research.has_challenge", new_callable=AsyncMock, return_value=True)
    @patch("browser_research.safe_host", return_value=True)
    def test_challenged_source_preserves_search_excerpt(self, safe, challenge):
        import asyncio
        browser = MagicMock()
        page = MagicMock()
        page.route = AsyncMock()
        page.goto = AsyncMock()
        page.close = AsyncMock()
        browser.new_page = AsyncMock(return_value=page)
        rows = [{'url':'https://example.com/a', 'snippet':'Original search excerpt',
                 'snippet_origin':'search'}]
        asyncio.run(browser_research.read_sources(browser, rows))
        self.assertEqual(rows[0]['snippet'], 'Original search excerpt')
        self.assertEqual(rows[0]['snippet_origin'], 'search')
        page.locator.assert_not_called()
        page.close.assert_awaited_once()

    def test_excerpt_uses_nearby_card_text_not_heading(self):
        title = "Gravity basics"
        snippet = "Gravity attracts objects toward one another."
        candidates = [title, title + ' - ' + snippet, title + ' ' + 'x' * 2100]
        self.assertEqual(browser_research.choose_excerpt(candidates, title), snippet)
        self.assertEqual(browser_research.choose_excerpt([title], title), '')
        self.assertEqual(browser_research.choose_excerpt(['Unrelated result card text'], title), '')

    def test_excerpt_normalizes_and_bounds_text(self):
        title = "Gravity basics"
        snippet = "Gravity attracts objects. " * 60
        result = browser_research.choose_excerpt([title + '\n' + snippet], title)
        self.assertEqual(len(result), 1000)
        self.assertNotIn('\n', result)

    def test_async_excerpt_uses_evaluated_candidates(self):
        import asyncio
        link = MagicMock()
        link.evaluate = AsyncMock(return_value=['Gravity', 'Gravity - Gravity attracts all objects.'])
        self.assertEqual(asyncio.run(browser_research.result_excerpt(link, 'Gravity')),
                         'Gravity attracts all objects.')
        link.evaluate.assert_awaited_once()

    @patch("browser_research.search_tab", new_callable=AsyncMock)
    def test_concurrent_search_survives_one_failed_tab(self, search):
        import asyncio
        async def fake(context, query):
            if query == "bad":
                raise RuntimeError("tab failed")
            return [{"url": "https://example.com/" + query}]
        search.side_effect = fake
        batches = asyncio.run(browser_research.gather_searches(None, ["first", "bad", "last"]))
        self.assertEqual([row["url"] for row in browser_research.merge_results(batches)],
                         ["https://example.com/first", "https://example.com/last"])
        self.assertEqual(search.await_count, 3)

    def test_parallel_merge_preserves_successful_batches(self):
        good = [{"url": "https://example.com/a"}]
        batches = [RuntimeError("tab failed"), good, []]
        self.assertEqual(browser_research.merge_results(
            [batch for batch in batches if isinstance(batch, list)]), good)

    @patch("browser_research.search_tab", new_callable=AsyncMock, side_effect=RuntimeError("unavailable"))
    def test_all_search_tabs_fail_gracefully(self, search):
        import asyncio
        batches = asyncio.run(browser_research.gather_searches(None, ["one", "two"]))
        self.assertEqual(batches, [])
        self.assertEqual(browser_research.merge_results(batches), [])
        self.assertEqual(search.await_count, 2)

    @patch("browser_research.search_tab", new_callable=AsyncMock)
    def test_empty_search_input_does_not_open_tabs(self, search):
        import asyncio
        self.assertEqual(asyncio.run(browser_research.gather_searches(None, [])), [])
        search.assert_not_awaited()

    @patch("browser_research.search_tab", new_callable=AsyncMock)
    def test_cancelled_search_is_not_silently_discarded(self, search):
        import asyncio
        search.side_effect = asyncio.CancelledError()
        with self.assertRaises(asyncio.CancelledError):
            asyncio.run(browser_research.gather_searches(None, ["cancelled"]))

    @patch("browser_research.search_tab", new_callable=AsyncMock)
    def test_process_control_exception_is_not_silently_discarded(self, search):
        import asyncio
        class StopResearch(BaseException):
            pass
        search.side_effect = StopResearch("stop")
        with self.assertRaises(StopResearch):
            asyncio.run(browser_research.gather_searches(None, ["stop"]))

    def test_batch_filter_skips_ordinary_errors_but_propagates_cancellation(self):
        import asyncio
        good = [{"url": "https://example.com/a"}]
        self.assertEqual(browser_research.successful_batches([RuntimeError("failed"), good]), [good])
        with self.assertRaises(asyncio.CancelledError):
            browser_research.successful_batches([good, asyncio.CancelledError()])

    def test_injected_search_runner_preserves_order(self):
        import asyncio
        async def fake(context, query):
            if query == "first":
                await asyncio.sleep(0.01)
            return [{"url": "https://example.com/" + query}]
        batches = asyncio.run(browser_research.gather_searches(None, ["first", "second"], fake))
        self.assertEqual([batch[0]["url"] for batch in batches],
                         ["https://example.com/first", "https://example.com/second"])

    def test_injected_runner_is_called_with_context_and_query(self):
        import asyncio
        context = object()
        calls = []
        async def fake(received_context, query):
            calls.append((received_context, query))
            return []
        result = asyncio.run(browser_research.gather_searches(context, ["one", "two"], fake))
        self.assertEqual(result, [[], []])
        self.assertEqual(calls, [(context, "one"), (context, "two")])

    def test_empty_parallel_batches(self):
        self.assertEqual(browser_research.merge_results([[],[],[]]), [])

    def test_empty_summary(self):
        self.assertIn("No relevant", summarize([], "question"))
    def test_invalid_limits(self):
        for limit in (0, 6, True, 2.5):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                queries("gravity", limit)

    def test_query_whitespace(self):
        self.assertEqual(queries("  gravity   force ", 1), ["gravity force"])

    def test_queries_expand_by_question_intent(self):
        self.assertEqual(queries("compare solar and wind energy", 3), [
            "compare solar and wind energy",
            "compare solar and wind energy official sources",
            "compare solar and wind energy comparison key differences",
        ])
        self.assertIn("latest updates", queries("latest space mission news", 3)[2])
        self.assertIn("step by step", queries("how photosynthesis works", 3)[2])
        self.assertIn("causes and reasons", queries("why seasons change", 3)[2])
        self.assertEqual(queries("  explain gravity  ", 1), ["explain gravity"])
    def test_queries(self):
        self.assertEqual(len(queries("gravity", 3)), 3)
        with self.assertRaises(ValueError):
            queries("  ")

    def test_source_category_uses_exact_domain_suffix_boundaries(self):
        cases = {
            "https://www.gov.in/page": "government-domain",
            "https://data.nic.in/": "government-domain",
            "https://dept.example.gov/report": "government-domain",
            "https://university.ac.in/course": "academic-domain",
            "https://school.edu/resource": "academic-domain",
            "https://example.gov.com/": "general",
            "https://fakegov.com/": "general",
            "https://example.com/": "general",
            "not a url": "general",
        }
        for url, expected in cases.items():
            with self.subTest(url=url):
                self.assertEqual(browser_research.source_category(url), expected)

    def test_source_urls_reject_credentials_and_relative_links(self):
        self.assertEqual(source_url("https://user@example.com/path"), "")
        self.assertEqual(source_url("/search?q=gravity"), "")
        self.assertEqual(source_url("https://example.com/article"), "https://example.com/article")

    def test_malformed_and_nonstandard_port_urls_are_ignored(self):
        for url in ("https://[invalid/path", "https://example.com:bad/path",
                    "https://example.com:8443/path", "/url?q=https%3A%2F%2F%5Binvalid"):
            with self.subTest(url=url):
                self.assertEqual(source_url(url), "")
        self.assertEqual(source_url("https://example.com:443/path"),
                         "https://example.com:443/path")

    def test_source_fragments_are_removed_but_queries_preserved(self):
        self.assertEqual(source_url("https://example.com/a?x=1#section"),
                         "https://example.com/a?x=1")
        self.assertEqual(source_url("https://example.com/a#other"),
                         "https://example.com/a")

    def test_source_urls_reject_local_and_nonpublic_ip_hosts(self):
        for url in ("https://127.0.0.1/admin", "https://10.0.0.2/", "https://[::1]/",
                    "https://printer.local/", "https://service.internal/"):
            with self.subTest(url=url):
                self.assertEqual(source_url(url), "")

    def test_google_redirect(self):
        self.assertEqual(source_url("/url?q=https%3A%2F%2Fexample.com"), "https://example.com")
        self.assertEqual(source_url("http://example.com"), "")
        self.assertEqual(source_url("https://google.com/search?q=x"), "")

    @patch("browser_research.socket.getaddrinfo", return_value=[(0,0,0,"",("127.0.0.1",443))])
    def test_private_address(self, dns):
        self.assertFalse(safe_host("https://example.com"))
        self.assertFalse(safe_host("https://localhost"))

    def test_common_words_do_not_make_unrelated_passages_relevant(self):
        rows = [{"url":"https://example.com","snippet":"This is the best way to grow flowers in a garden."}]
        self.assertEqual(summarize(rows, "What is quantum physics?"), browser_research.NO_EVIDENCE)

    def test_multi_term_queries_require_two_topic_terms(self):
        rows = [{"url":"https://example.com","snippet":"Quantum theory has many applications in modern science."}]
        self.assertEqual(summarize(rows, "quantum computing"), browser_research.NO_EVIDENCE)
        rows[0]["snippet"] = "Quantum computing uses quantum mechanical principles."
        self.assertIn("Quantum computing", summarize(rows, "quantum computing"))

    def test_long_question_requires_proportional_topic_coverage(self):
        question = "quantum computing algorithms applications error correction hardware simulation chemistry optimization"
        rows = [{
            "url": "https://weak.example/page",
            "snippet": "Quantum computing remains an important and widely studied scientific field today."
        }]
        self.assertEqual(summarize(rows, question), browser_research.NO_EVIDENCE)
        rows[0]["snippet"] = (
            "Quantum computing algorithms use error correction and hardware simulation "
            "to study applications in chemistry and optimization."
        )
        self.assertNotEqual(summarize(rows, question), browser_research.NO_EVIDENCE)
    def test_summary_prefers_informative_excerpts_when_topic_overlap_ties(self):
        rows = [
            {"url": "https://brief.example/a",
             "snippet": "Quantum computing is important."},
            {"url": "https://detailed.example/b",
             "snippet": ("Quantum computing uses quantum mechanical principles to represent "
                         "information with quantum states, enabling algorithms for selected "
                         "problems in chemistry, optimisation, and scientific simulation.")},
        ]
        result = summarize(rows, "quantum computing")
        self.assertLess(result.index("Quantum computing uses quantum mechanical"),
                        result.index("Quantum computing is important."))

    def test_summary_uses_distinct_hosts_as_a_late_tiebreaker(self):
        shared = "Quantum computing studies quantum states and useful algorithms."
        unique = "Quantum computing studies quantum states and useful systems."
        rows = [
            {"url": "https://one.example/a", "snippet": shared},
            {"url": "https://two.example/b", "snippet": shared},
            {"url": "https://single.example/c", "snippet": unique},
        ]
        result = summarize(rows, "quantum computing")
        self.assertLess(result.index(shared), result.index(unique))

    def test_single_topic_term_remains_supported(self):
        rows = [{"url":"https://example.com","snippet":"Gravity attracts objects toward one another."}]
        self.assertIn("Gravity", summarize(rows, "gravity"))

    def test_matching_evidence_from_distinct_domains_is_grouped(self):
        sentence = "Quantum computing uses quantum mechanical principles."
        rows = [
            {"url": "https://example.com/a", "snippet": sentence},
            {"url": "https://research.edu/paper", "snippet": sentence},
        ]
        result = summarize(rows, "quantum computing")
        self.assertIn("identical excerpt found on 2 distinct domains", result)
        self.assertIn("not independent corroboration", result)
        self.assertIn("https://example.com/a", result)
        self.assertIn("https://research.edu/paper", result)

    def test_www_subdomain_is_normalized_for_corroboration(self):
        sentence = "Quantum computing uses quantum mechanical principles."
        rows = [
            {"url": "https://www.example.com/a", "snippet": sentence},
            {"url": "https://example.com/b", "snippet": sentence},
        ]
        result = summarize(rows, "quantum computing")
        self.assertNotIn("identical excerpt found on 2 distinct domains", result)

    def test_same_domain_does_not_count_as_independent_corroboration(self):
        sentence = "Quantum computing uses quantum mechanical principles."
        rows = [
            {"url": "https://example.com/a", "snippet": sentence},
            {"url": "https://www.example.com/b", "snippet": sentence},
        ]
        result = summarize(rows, "quantum computing")
        self.assertNotIn("identical excerpt found on 2 distinct domains", result)

    def test_possible_disagreement_flags_opposing_direction_terms(self):
        rows = [
            {"url": "https://one.example/a",
             "snippet": "Quantum computing performance increases with improved error correction."},
            {"url": "https://two.example/b",
             "snippet": "Quantum computing performance decreases with improved error correction."},
        ]
        hints = browser_research.possible_disagreements(rows, "quantum computing")
        self.assertEqual(len(hints), 1)
        self.assertEqual(hints[0]["type"], "possible-disagreement")
        self.assertIn("increase", hints[0]["signal"])
        self.assertEqual(len(hints[0]["statements"]), 2)
        self.assertIn("Lexical heuristic", hints[0]["caveat"])
        self.assertEqual(hints[0]["comparison_signals"]["different_hosts"], ["one.example", "two.example"])
        self.assertIn("quantum", hints[0]["comparison_signals"]["shared_topic_terms"])
        self.assertEqual(hints[0]["context_signals"]["shared"], ["conditional"])

    def test_opposing_claims_with_different_context_are_labelled_contextual(self):
        rows = [
            {"url": "https://one.example/a",
             "snippet": "Quantum computing performance increases in 2022 for adults at 20 percent."},
            {"url": "https://two.example/b",
             "snippet": "Quantum computing performance decreases in 2025 for children at 10 percent."},
        ]
        hints = browser_research.possible_disagreements(rows, "quantum computing")
        self.assertEqual(len(hints), 1)
        self.assertEqual(hints[0]["type"], "possible-contextual-difference")
        self.assertTrue(hints[0]["context_signals"]["differs"])
        self.assertIn("may not be directly comparable", hints[0]["caveat"])
        self.assertEqual(hints[0]["context_signals"]["first_only"], ["20 percent", "2022"])
        self.assertEqual(hints[0]["context_signals"]["second_only"], ["10 percent", "2025"])
        self.assertEqual(hints[0]["context_signals"]["shared"], ["population"])
        self.assertEqual(hints[0]["comparison_signals"]["shared_topic_terms"], ["computing", "quantum"])
        self.assertEqual(hints[0]["statements"][0]["host"], "one.example")

    def test_matching_context_keeps_possible_disagreement_label(self):
        rows = [
            {"url": "https://one.example/a",
             "snippet": "Quantum computing performance increases for adults at 20 percent."},
            {"url": "https://two.example/b",
             "snippet": "Quantum computing performance decreases for adults at 20 percent."},
        ]
        hints = browser_research.possible_disagreements(rows, "quantum computing")
        self.assertEqual(len(hints), 1)
        self.assertEqual(hints[0]["type"], "possible-disagreement")
        self.assertFalse(hints[0]["context_signals"]["differs"])

    def test_possible_disagreement_ignores_same_domain_and_unrelated_pairs(self):
        sentence_a = "Quantum computing performance increases with improved error correction."
        sentence_b = "Quantum computing performance decreases with improved error correction."
        same_domain = [
            {"url": "https://www.example.com/a", "snippet": sentence_a},
            {"url": "https://example.com/b", "snippet": sentence_b},
        ]
        self.assertEqual(browser_research.possible_disagreements(same_domain, "quantum computing"), [])
        unrelated = [
            {"url": "https://one.example/a", "snippet": "Quantum computing uses quantum mechanical principles."},
            {"url": "https://two.example/b", "snippet": "Quantum computing uses quantum mechanical principles."},
        ]
        self.assertEqual(browser_research.possible_disagreements(unrelated, "quantum computing"), [])

    def test_coverage_report_describes_terms_origins_domains_and_domain_labels(self):
        rows = [
            {"url": "https://www.gov.in/report", "snippet": "Quantum computing uses quantum states.",
             "snippet_origin": "page"},
            {"url": "https://research.edu/paper", "snippet": "Quantum computing studies algorithms.",
             "snippet_origin": "search"},
            {"url": "https://example.com/guide", "snippet": "General computing overview."},
        ]
        profile = browser_research.coverage_report(rows, "quantum computing algorithms")
        self.assertEqual(profile["topic_terms_found"], ["algorithms", "computing", "quantum"])
        self.assertEqual(profile["topic_terms_total"], 3)
        self.assertEqual(profile["result_excerpts"], 3)
        self.assertEqual(profile["distinct_domains"], 3)
        self.assertEqual(profile["excerpt_origins"], {"search": 1, "page": 1, "unknown": 1})
        self.assertEqual(profile["domain_label_counts"], {
            "government-domain": 1, "academic-domain": 1, "general": 1})

    def test_summary_discloses_coverage_and_limits_without_quality_verdict(self):
        rows = [
            {"url": "https://example.gov.in/page", "snippet": "Quantum computing uses quantum states.",
             "snippet_origin": "search"},
            {"url": "https://research.edu/paper", "snippet": "Quantum computing uses quantum algorithms.",
             "snippet_origin": "page"},
        ]
        result = summarize(rows, "quantum computing")
        self.assertIn("Research coverage (descriptive, not a quality score)", result)
        self.assertIn("2/2 query terms observed", result)
        self.assertIn("2 distinct domains", result)
        self.assertIn("Primary-source status is not assessed", result)
        self.assertIn("do not establish authority or accuracy", result)

    def test_summary(self):
        rows = [{"url":"https://example.com","snippet":"Gravity attracts objects toward one another. Gravity attracts objects toward one another."}]
        self.assertEqual(summarize(rows,"gravity").count("https://example.com"), 1)
        self.assertIn("No relevant", summarize([], "gravity"))

if __name__ == "__main__":
    unittest.main()
