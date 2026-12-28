import unittest
from datetime import date
from chrome_research_command import classify_excerpt, publication_date_signal, run

class ChromeResearchCommandTests(unittest.TestCase):
    def test_excerpt_language_classification_is_conservative(self):
        cases = {
            "The device should be inspected before use.": "recommendation-or-opinion",
            "The result changes because temperature increases.": "explanatory-or-supporting-detail",
            "Quantum computing uses quantum mechanical principles.": "factual-sounding-claim",
            "This method is guaranteed to work for everyone.": "requires-verification",
            "The never-ending computation uses quantum states.": "factual-sounding-claim",
            "The system will eliminate all errors.": "requires-verification",
            "": "unclassified",
        }
        for excerpt, expected in cases.items():
            with self.subTest(excerpt=excerpt):
                self.assertEqual(classify_excerpt(excerpt)["claim_type"], expected)
        self.assertIn("not verification", classify_excerpt("A descriptive statement.")["classification_basis"])

    def test_source_signals_include_claim_type_and_limitations(self):
        result = run("quantum computing", lambda *a, **k: [{
            "title": "Example", "url": "https://example.com/a",
            "snippet": "Quantum computing uses quantum mechanical principles because quantum states encode information.",
        }])
        signal = result["source_signals"][0]
        self.assertEqual(signal["claim_type"], "explanatory-or-supporting-detail")
        self.assertIn("does not establish truth", signal["claim_type_note"])
        attached = result["sources"][0]["evidence_signal"]
        self.assertEqual(attached["claim_type"], "explanatory-or-supporting-detail")
        self.assertIn("causal or explanatory connector", attached["classification_basis"])
        self.assertIn("does not establish truth", attached["note"])
    def test_source_signals_include_publication_date_assessment(self):
        today = date.today()
        result = run("quantum computing", lambda *args, **kwargs: [{
            "title": "Recent paper",
            "url": "https://example.edu/paper",
            "snippet": "Quantum computing uses quantum mechanical principles in research.",
            "published_at": today.isoformat(),
        }])
        signal = result["source_signals"][0]
        self.assertEqual(signal["publication_age_days"], 0)
        self.assertEqual(signal["publication_date_assessment"], "within-30-days")
        self.assertIn("not a measure of credibility", signal["publication_date_note"])

    def test_publication_date_signal_is_explicit_and_does_not_claim_credibility(self):
        today = date(2026, 12, 28)
        self.assertEqual(publication_date_signal(None, today), {
            "publication_age_days": None,
            "publication_date_assessment": "not-provided",
        })
        self.assertEqual(publication_date_signal("not-a-date", today)["publication_date_assessment"], "unparseable")
        self.assertEqual(publication_date_signal("2026-12-20", today), {
            "publication_age_days": 8,
            "publication_date_assessment": "within-30-days",
        })
        self.assertEqual(publication_date_signal("2025-12-27", today)["publication_date_assessment"], "older-than-one-year")
        self.assertEqual(publication_date_signal("2027-01-02", today), {
            "publication_age_days": -5,
            "publication_date_assessment": "future-dated",
        })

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

    def test_sources_keep_query_and_retrieval_provenance(self):
        rows = [
            {"title": "Dated source", "url": "https://example.com/a",
             "snippet": "Quantum computing uses quantum mechanical principles.",
             "published_at": "2026-10-12", "snippet_origin": "page"},
            {"title": "Search excerpt", "url": "https://example.org/b",
             "snippet": "Quantum computing applies quantum mechanics to information."},
        ]
        result = run("quantum computing", lambda *a, **k: rows)
        first, second = result["sources"]
        self.assertEqual(first["provenance"]["query"], "quantum computing")
        self.assertEqual(first["provenance"]["published_at"], "2026-10-12")
        self.assertEqual(first["provenance"]["snippet_origin"], "page")
        self.assertEqual(first["provenance"]["source_category"], "general")
        self.assertEqual(second["provenance"]["published_at"], None)
        self.assertEqual(second["provenance"]["snippet_origin"], "search")
        self.assertTrue(second["provenance"]["retrieved_at"].endswith("+00:00"))
        self.assertEqual(first["provenance"]["retrieved_at"],
                         second["provenance"]["retrieved_at"])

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


    def test_source_material_hints_are_cautious_and_attached_to_sources(self):
        cases = [
            ("Original research paper", "https://example.org/paper",
             "Quantum computing research paper describes methods and results.",
             "research-publication-candidate"),
            ("Systematic review", "https://example.org/review",
             "A systematic review of quantum computing evidence.",
             "review-or-synthesis-candidate"),
            ("Latest news", "https://example.com/news/quantum",
             "Quantum computing breakthrough announced today.",
             "news-or-commentary-candidate"),
            ("Open dataset", "https://example.gov.in/datasets/quantum",
             "Quantum computing benchmark dataset.",
             "dataset-or-record-candidate"),
            ("Quantum computing", "https://example.com/page",
             "Quantum computing uses quantum mechanical principles.",
             "unclear"),
        ]
        for title, url, excerpt, expected in cases:
            with self.subTest(title=title):
                hint = __import__("chrome_research_command").source_material_hint(title, url, excerpt)
                self.assertEqual(hint["source_material_hint"], expected)
                self.assertIn("does not confirm", hint["source_material_note"])
        result = run("quantum computing", lambda *a, **k: [{
            "title": "Original research paper",
            "url": "https://example.org/paper",
            "snippet": "Quantum computing research paper describes methods and results.",
        }])
        signal = result["source_signals"][0]
        self.assertEqual(signal["source_material_hint"], "research-publication-candidate")
        attached = result["sources"][0]["evidence_signal"]
        self.assertEqual(attached["source_material_hint"], "research-publication-candidate")
        self.assertIn("primary-source status", attached["source_material_note"])

    def test_source_diversity_counts_distinct_hosts_and_domain_hints(self):
        rows = [
            {"title": "A", "url": "https://www.research.edu/a",
             "snippet": "Quantum computing uses quantum mechanical principles."},
            {"title": "B", "url": "https://research.edu/b",
             "snippet": "Quantum computing uses quantum mechanical principles."},
            {"title": "C", "url": "https://example.com/c",
             "snippet": "Quantum computing uses quantum mechanical principles."},
        ]
        diversity = run("quantum computing", lambda *a, **k: rows)["source_diversity"]
        self.assertEqual(diversity["source_count"], 3)
        self.assertEqual(diversity["distinct_host_count"], 2)
        self.assertEqual(diversity["domain_category_counts"]["academic-domain"], 2)
        self.assertEqual(diversity["domain_category_counts"]["general"], 1)
        self.assertIn("not quality ratings", diversity["note"])

    def test_canonical_url_duplicates_are_removed_but_query_variants_remain(self):
        rows = [
            {"title": "A", "url": "https://www.example.com/article/",
             "snippet": "Quantum computing uses quantum mechanical principles."},
            {"title": "B", "url": "https://example.com/article",
             "snippet": "Duplicate canonical URL."},
            {"title": "C", "url": "https://example.com/article?version=2",
             "snippet": "Quantum computing uses quantum mechanical principles."},
        ]
        result = run("quantum computing", lambda *a, **k: rows)
        self.assertEqual(len(result["sources"]), 2)
        self.assertEqual(result["sources"][0]["title"], "A")
        self.assertEqual(result["sources"][1]["title"], "C")

    def test_excerpt_assessment_uses_visible_length_and_topic_overlap(self):
        rows = [
            {"title": "Empty", "url": "https://empty.example/a", "snippet": ""},
            {"title": "Short", "url": "https://short.example/a", "snippet": "Quantum"},
            {"title": "Relevant", "url": "https://relevant.example/a",
             "snippet": "Quantum computing uses quantum mechanical principles in modern research, enabling new approaches to complex scientific problems."},
            {"title": "Weak", "url": "https://weak.example/a",
             "snippet": "This longer excerpt describes unrelated gardening methods, seasonal planting schedules, soil preparation, and ordinary backyard maintenance throughout the year."},
        ]
        result = run("quantum computing", lambda *a, **k: rows)
        assessments = {row["url"]: row["excerpt_assessment"] for row in result["source_signals"]}
        self.assertEqual(assessments["https://empty.example/a"], "empty")
        self.assertEqual(assessments["https://short.example/a"], "short")
        self.assertEqual(assessments["https://relevant.example/a"], "topic-relevant")
        self.assertEqual(assessments["https://weak.example/a"], "low-topic-overlap")


    def test_near_duplicate_excerpt_domains_are_reported_separately(self):
        rows = [
            {"title": "A", "url": "https://one.example/a",
             "snippet": "Quantum computing systems rely on quantum bits and quantum gates for information processing."},
            {"title": "B", "url": "https://two.example/b",
             "snippet": "Quantum computing systems rely on quantum bits and quantum gates for information processing today."},
            {"title": "C", "url": "https://three.example/c",
             "snippet": "Quantum computing research explores entirely different algorithms and hardware architectures."},
        ]
        result = run("quantum computing", lambda *a, **k: rows)
        signals = {item["url"]: item for item in result["source_signals"]}
        self.assertEqual(signals["https://one.example/a"]["near_duplicate_excerpt_domains"], 1)
        self.assertEqual(signals["https://two.example/b"]["near_duplicate_excerpt_domains"], 1)
        self.assertEqual(signals["https://three.example/c"]["near_duplicate_excerpt_domains"], 0)
        self.assertIn("heuristic", signals["https://one.example/a"]["similarity_note"])

    def test_original_record_locator_hints_are_cautious(self):
        module = __import__("chrome_research_command")
        direct = module.original_record_locator_hint(
            "Study record", "https://pubmed.ncbi.nlm.nih.gov/12345/",
            "A study record.")
        self.assertEqual(direct["original_record_locator_hint"],
                         "direct-record-url-candidate")
        doi = module.original_record_locator_hint(
            "Research summary", "https://example.org/article",
            "The report cites DOI 10.1234/Example.2026.")
        self.assertEqual(doi["original_record_locator_hint"],
                         "identifier-mentioned-in-excerpt")
        self.assertIn("10.1234/Example.2026",
                      doi["original_record_identifiers"])
        unclear = module.original_record_locator_hint(
            "General article", "https://example.org/article",
            "A general discussion without a recognized identifier.")
        self.assertEqual(unclear["original_record_locator_hint"],
                         "no-recognized-record-locator")
        self.assertIn("do not confirm", direct["original_record_locator_note"])

    def test_original_record_locator_metadata_is_attached_to_sources(self):
        result = run("study record", lambda *a, **k: [{
            "title": "Study record",
            "url": "https://pubmed.ncbi.nlm.nih.gov/12345/",
            "snippet": "A study record.",
        }])
        signal = result["source_signals"][0]
        attached = result["sources"][0]["evidence_signal"]
        self.assertEqual(signal["original_record_locator_hint"],
                         "direct-record-url-candidate")
        self.assertEqual(attached["original_record_locator_hint"],
                         "direct-record-url-candidate")
        self.assertIn("original work", attached["original_record_locator_note"])

    def test_cross_domain_overlap_signals_describe_titles_and_exact_excerpts(self):
        rows = [
            {"title": "Quantum computing overview and methods",
             "url": "https://one.example/a",
             "snippet": "Quantum computing systems rely on quantum bits and quantum gates for information processing."},
            {"title": "Quantum computing overview methods",
             "url": "https://two.example/b",
             "snippet": "Quantum computing systems rely on quantum bits and quantum gates for information processing. Additional distinct context appears here."},
            {"title": "Marine biology field guide",
             "url": "https://three.example/c",
             "snippet": "Marine ecosystems contain diverse organisms and complex food webs across coastal environments."},
        ]
        result = run("quantum computing", lambda *a, **k: rows)
        signals = {item["url"]: item for item in result["source_signals"]}
        first = signals["https://one.example/a"]
        self.assertEqual(first["exact_excerpt_match_domains"], ["two.example"])
        self.assertEqual(first["exact_excerpt_match_domain_count"], 1)
        self.assertEqual(first["similar_title_domains"], ["two.example"])
        self.assertEqual(first["similar_title_domain_count"], 1)
        self.assertIn("do not establish copying", first["relationship_note"])
        unrelated = signals["https://three.example/c"]
        self.assertEqual(unrelated["exact_excerpt_match_domain_count"], 0)
        self.assertEqual(unrelated["similar_title_domain_count"], 0)

    def test_explicit_citation_trail_only_lists_visible_safe_references(self):
        from chrome_research_command import explicit_citation_trail
        source = {
            "url": "https://report.example/story",
            "text": "The report cites https://doi.org/10.1234/example.2026 and "
                    "https://records.example/study?id=7. It also mentions "
                    "http://localhost/private and DOI 10.5678/record.2025.",
        }
        matches = [{
            "url": "https://doi.org/10.1234/example.2026",
            "title": "Underlying record",
        }]
        trail = explicit_citation_trail(source, matches)
        refs = trail["explicit_citation_references"]
        self.assertEqual(len(refs), 3)
        self.assertTrue(refs[0]["matched_search_result"])
        self.assertEqual(refs[0]["match_basis"], "canonical-url")
        self.assertEqual(refs[0]["relationship"], "explicit-url-in-excerpt")
        self.assertEqual(refs[1]["relationship"], "explicit-url-in-excerpt")
        self.assertEqual(refs[2]["relationship"], "doi-identifier-in-excerpt")
        self.assertTrue(all("localhost" not in item["url"] for item in refs))
        self.assertTrue(all("localhost" not in item.get("matched_search_result_url", "") for item in refs))
        self.assertIn("does not prove", trail["explicit_citation_trail_note"])

    def test_citation_trail_reports_total_and_omitted_reference_counts(self):
        from chrome_research_command import explicit_citation_trail
        links = " ".join(
            "See https://references.example/item/" + str(index) + "."
            for index in range(10)
        )
        trail = explicit_citation_trail({
            "url": "https://report.example/story", "text": links,
        }, [])
        self.assertEqual(len(trail["explicit_citation_references"]), 8)
        self.assertEqual(trail["explicit_citation_reference_count"], 10)
        self.assertEqual(trail["explicit_citation_references_omitted"], 2)
        self.assertIn("at most eight are displayed", trail["explicit_citation_trail_note"])

    def test_citation_reference_context_captures_sentence_and_is_bounded(self):
        from chrome_research_command import explicit_citation_trail
        sentence = ("The authors describe the protocol in detail and cite "
                    "DOI 10.9999/underlying.2024 for the original method.")
        trail = explicit_citation_trail({
            "url": "https://report.example/summary", "text": sentence,
        }, [])
        reference = trail["explicit_citation_references"][0]
        self.assertIn("describe the protocol", reference["reference_context"])
        self.assertIn("10.9999/underlying.2024", reference["reference_context"])
        self.assertIn("original method", reference["reference_context"])
        self.assertLessEqual(len(reference["reference_context"]), 280)

        long_text = ("Opening context " + ("additional detail " * 40)
                     + "See https://reference.example/paper for the method. "
                     + ("closing detail " * 40))
        long_trail = explicit_citation_trail({
            "url": "https://report.example/long", "text": long_text,
        }, [])
        long_context = long_trail["explicit_citation_references"][0]["reference_context"]
        self.assertLessEqual(len(long_context), 280)
        self.assertIn("https://reference.example/paper", long_context)

    def test_citation_context_is_empty_when_excerpt_has_no_reference(self):
        from chrome_research_command import explicit_citation_trail
        trail = explicit_citation_trail({
            "url": "https://report.example/summary",
            "text": "A research excerpt without any visible citation.",
        }, [])
        self.assertEqual(trail["explicit_citation_references"], [])
        self.assertEqual(trail["explicit_citation_reference_count"], 0)

    def test_doi_citation_matches_publisher_result_by_visible_identifier(self):
        from chrome_research_command import explicit_citation_trail
        source = {
            "url": "https://news.example/report",
            "text": "The report cites DOI 10.9999/underlying.2024.",
        }
        publisher_result = {
            "url": "https://publisher.example/article/42",
            "title": "Underlying research article",
            "text": "Article metadata lists DOI 10.9999/underlying.2024.",
        }
        trail = explicit_citation_trail(source, [publisher_result])
        reference = trail["explicit_citation_references"][0]
        self.assertTrue(reference["matched_search_result"])
        self.assertEqual(reference["matched_title"], "Underlying research article")
        self.assertEqual(reference["matched_search_result_url"], publisher_result["url"])
        self.assertEqual(reference["match_basis"], "visible-identifier")

    def test_doi_citation_reports_distinct_matching_results_and_domains(self):
        from chrome_research_command import explicit_citation_trail
        source = {
            "url": "https://news.example/report",
            "text": "The report cites DOI 10.9999/underlying.2024.",
        }
        results = [
            {
                "url": "https://publisher-one.example/article/42",
                "title": "Underlying article",
                "text": "DOI 10.9999/underlying.2024.",
            },
            {
                "url": "https://publisher-two.example/record/42",
                "title": "Underlying article mirror",
                "text": "DOI 10.9999/underlying.2024.",
            },
            {
                "url": "https://publisher-one.example/article/42",
                "title": "Duplicate result",
                "text": "DOI 10.9999/underlying.2024.",
            },
            {
                "url": "https://unrelated.example/article",
                "title": "Unrelated article",
                "text": "No matching identifier here.",
            },
        ]
        trail = explicit_citation_trail(source, results)
        reference = trail["explicit_citation_references"][0]
        self.assertEqual(reference["matched_search_result_count"], 2)
        self.assertEqual(
            reference["matched_search_result_domains"],
            ["publisher-one.example", "publisher-two.example"],
        )

        self.assertEqual(
            reference["matched_search_results"],
            [
                {
                    "title": "Underlying article",
                    "url": "https://publisher-one.example/article/42",
                    "domain": "publisher-one.example",
                    "match_basis": "visible-identifier",
                },
                {
                    "title": "Underlying article mirror",
                    "url": "https://publisher-two.example/record/42",
                    "domain": "publisher-two.example",
                    "match_basis": "visible-identifier",
                },
            ],
        )

    def test_malformed_candidate_url_does_not_break_citation_trail(self):
        from chrome_research_command import explicit_citation_trail
        source = {
            "url": "https://news.example/report",
            "text": "The report cites DOI 10.9999/underlying.2024.",
        }
        malformed = {
            "url": "https://publisher.example:invalid/article",
            "title": "Underlying article",
            "text": "DOI 10.9999/underlying.2024.",
        }
        trail = explicit_citation_trail(source, [malformed])
        reference = trail["explicit_citation_references"][0]
        self.assertEqual(reference["matched_search_result_count"], 0)
        self.assertEqual(reference["matched_search_result_domains"], [])
        self.assertFalse(reference["matched_search_result"])

        self.assertEqual(reference["matched_search_results"], [])
    def test_non_text_candidate_url_is_ignored_safely(self):
        from chrome_research_command import explicit_citation_trail
        source = {
            "url": "https://news.example/report",
            "text": "The report cites DOI 10.9999/underlying.2024.",
        }
        malformed = {
            "url": 42,
            "title": "Underlying article",
            "text": "DOI 10.9999/underlying.2024.",
        }
        trail = explicit_citation_trail(source, [malformed])
        reference = trail["explicit_citation_references"][0]
        self.assertEqual(reference["matched_search_result_count"], 0)
        self.assertEqual(reference["matched_search_results"], [])

    def test_unmatched_citation_has_zero_matching_results(self):
        from chrome_research_command import explicit_citation_trail
        source = {
            "url": "https://news.example/report",
            "text": "The report cites DOI 10.9999/underlying.2024.",
        }
        trail = explicit_citation_trail(source, [])
        reference = trail["explicit_citation_references"][0]
        self.assertEqual(reference["matched_search_result_count"], 0)
        self.assertEqual(reference["matched_search_result_domains"], [])

    def test_citing_source_does_not_match_its_own_doi_reference(self):
        from chrome_research_command import explicit_citation_trail
        source = {
            "url": "https://report.example/story",
            "title": "Report mentioning its reference",
            "text": "The report cites DOI 10.9999/underlying.2024.",
        }
        trail = explicit_citation_trail(source, [source])
        reference = trail["explicit_citation_references"][0]
        self.assertFalse(reference["matched_search_result"])
        self.assertEqual(reference["match_basis"], "")

    def test_doi_match_rejects_identifier_substrings(self):
        from chrome_research_command import explicit_citation_trail
        source = {
            "url": "https://news.example/report",
            "text": "The report cites DOI 10.9999/underlying.2024.",
        }
        unrelated = {
            "url": "https://publisher.example/article/longer-id",
            "title": "Different article",
            "text": "DOI 10.9999/underlying.20240 identifies this other record.",
        }
        trail = explicit_citation_trail(source, [unrelated])
        reference = trail["explicit_citation_references"][0]
        self.assertFalse(reference["matched_search_result"])
        self.assertEqual(reference["match_basis"], "")
        self.assertEqual(reference["matched_search_result_url"], "")

    def test_doi_match_accepts_identifier_followed_by_punctuation(self):
        from chrome_research_command import citation_identifier_visible
        candidate = {
            "url": "https://publisher.example/article",
            "title": "Research article (10.9999/underlying.2024).",
            "text": "",
        }
        self.assertTrue(
            citation_identifier_visible("10.9999/underlying.2024", candidate)
        )

    def test_explicit_citation_trail_is_attached_to_source_evidence(self):
        rows = [{
            "title": "Report",
            "url": "https://report.example/story",
            "snippet": "The report cites https://doi.org/10.1234/example.2026.",
        }]
        result = run("report citation", lambda *a, **k: rows)
        signal = result["sources"][0]["evidence_signal"]
        self.assertEqual(signal["explicit_citation_reference_count"], 1)
        self.assertEqual(
            signal["explicit_citation_references"][0]["relationship"],
            "explicit-url-in-excerpt",
        )
        self.assertIn("does not prove", signal["explicit_citation_trail_note"])

    def test_citation_truncation_count_is_attached_to_source_and_saved_provenance(self):
        links = " ".join(
            "See https://references.example/item/" + str(index) + "."
            for index in range(10)
        )
        rows = [{
            "title": "Report",
            "url": "https://report.example/story",
            "snippet": links,
        }]
        result = run("report references", lambda *a, **k: rows)
        source = result["sources"][0]
        signal = source["evidence_signal"]
        self.assertEqual(signal["explicit_citation_reference_count"], 10)
        self.assertEqual(len(signal["explicit_citation_references"]), 8)
        self.assertEqual(signal["explicit_citation_references_omitted"], 2)
        self.assertEqual(
            source["provenance"]["evidence_signal"]["explicit_citation_references_omitted"],
            2,
        )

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
