import re
import unittest

from pdf_export import _safe_link_url, render, safe_filename


class PdfExportTests(unittest.TestCase):
    def test_filename_truncation_removes_trailing_punctuation(self):
        self.assertEqual(safe_filename("a" * 79 + "." + "suffix"),
                         "a" * 79 + ".pdf")
        self.assertEqual(safe_filename("a" * 79 + "-" + "suffix"),
                         "a" * 79 + ".pdf")

    def test_rejects_malformed_percent_escapes(self):
        for url in ("https://example.org/%", "https://example.org/%2",
                    "https://example.org/%GG"):
            self.assertEqual(_safe_link_url(url), "")
        self.assertEqual(_safe_link_url("https://example.org/a%20b"),
                         "https://example.org/a%20b")

    def test_generates_valid_pdf_structure_and_selectable_content(self):
        pdf = render(
            "Physics revision",
            "Mechanics references",
            [{
                "title": "Newton's laws",
                "url": "https://example.org/newton",
                "note": "Remember (action) and \\reaction.",
                "text": "A useful excerpt.",
                "tags": ["mechanics", "exam prep"],
                "provenance": {"query": "Newton laws " + chr(10) + "continued safely", "retrieved_at": "2026-12-28T12:00:00+00:00", "published_at": "2026-10-12", "snippet_origin": "page", "source_category": "academic-domain"},
            }],
        )
        self.assertTrue(pdf.startswith(b"%PDF-1.4"))
        self.assertTrue(pdf.endswith(b"%%EOF\n"))
        self.assertIn(b"Physics revision", pdf)
        self.assertIn(b"Newton's laws", pdf)
        self.assertIn(b"https://example.org/newton", pdf)
        self.assertIn(b"Tags: mechanics, exam prep", pdf)
        self.assertIn(b"Research query: Newton laws continued safely", pdf)
        self.assertIn(b"Retrieved: 2026-12-28T12:00:00+00:00", pdf)
        self.assertIn(b"Published: 2026-10-12", pdf)
        self.assertIn(b"Excerpt origin: page", pdf)
        self.assertIn(b"Domain category: academic-domain", pdf)
        self.assertIn(b"\\(action\\)", pdf)

    def test_includes_visible_citation_trail_and_omission_notice(self):
        pdf = render("Citation collection", sources=[{
            "title": "Research overview",
            "url": "https://overview.example/report",
            "provenance": {
                "evidence_signal": {
                    "explicit_citation_references": [{
                        "url": "https://doi.org/10.1234/original",
                        "identifier": "10.1234/original",
                        "relationship": "doi-identifier-in-excerpt",
                        "reference_context": "The report cites DOI 10.1234/original for the underlying method.",
                        "matched_search_result_count": 2,
                        "matched_search_result_domains": ["journal.example", "archive.example"],
                        "matched_search_results": [{
                            "title": "Underlying method",
                            "url": "https://journal.example/article",
                            "domain": "journal.example",
                            "match_basis": "visible-identifier",
                        }],
                        "matched_search_result": True,
                        "match_basis": "visible-identifier",
                        "matched_title": "Underlying method",
                        "matched_search_result_url": "https://journal.example/article",
                    }] + [
                        {"url": "https://example.org/reference-%d" % index}
                        for index in range(7)
                    ],
                    "explicit_citation_reference_count": 10,
                    "explicit_citation_references_omitted": 2,
                    "explicit_citation_trail_note": "Visible references do not prove that the target supports the report.",
                },
            },
        }])
        self.assertIn(b"Explicit references visible in excerpt", pdf)
        self.assertIn(b"https://doi.org/10.1234/original", pdf)
        self.assertIn(b"Excerpt context:", pdf)
        self.assertIn(b"Candidate result matches: 2", pdf)
        self.assertIn(b"journal.example, archive.example", pdf)
        self.assertIn(b"independent corroboration", pdf)
        self.assertIn(b"Underlying method", pdf)
        self.assertIn(b"visible-identifier", pdf)
        self.assertIn(b"2 additional visible reference", pdf)
        self.assertIn(b"10 detected", pdf)
        self.assertIn(b"do not prove", pdf)

    def test_pdf_urls_are_safe_clickable_annotations(self):
        pdf = render("Linked sources", sources=[{
            "title": "Source",
            "url": "https://example.org/source",
            "provenance": {"evidence_signal": {
                "explicit_citation_references": [
                    {"url": "https://doi.org/10.1234/example"},
                    {"url": "http://insecure.example/reference"},
                ],
            }},
        }])
        self.assertIn(b"/Subtype /Link", pdf)
        self.assertIn(b"/S /URI /URI (https://example.org/source)", pdf)
        self.assertIn(b"/S /URI /URI (https://doi.org/10.1234/example)", pdf)
        self.assertNotIn(b"/S /URI /URI (http://insecure.example/reference)", pdf)
        self.assertIn(b"/Annots [", pdf)
        xref = pdf.index(b"xref\n")
        lines = pdf[xref:].splitlines()
        count = int(lines[1].split()[1])
        for number, line in enumerate(lines[3:3 + count - 1], 1):
            offset = int(line[:10])
            self.assertTrue(pdf[offset:].startswith(("%d 0 obj" % number).encode("ascii")))

    def test_unsafe_source_and_citation_urls_remain_text_only(self):
        unsafe_source = "https://example.org/source with space"
        unsafe_citation = "http://insecure.example/reference"
        safe_citation = "https://example.org/safe-reference"
        pdf = render("Unsafe links", sources=[{
            "title": "Source",
            "url": unsafe_source,
            "provenance": {"evidence_signal": {
                "explicit_citation_references": [
                    {"url": unsafe_citation},
                    {"url": safe_citation},
                ],
            }},
        }])
        self.assertIn(unsafe_source.encode("ascii"), pdf)
        self.assertIn(unsafe_citation.encode("ascii"), pdf)
        self.assertNotIn(b"/URI (" + unsafe_source.encode("ascii") + b")", pdf)
        self.assertNotIn(b"/URI (" + unsafe_citation.encode("ascii") + b")", pdf)
        self.assertIn(b"/URI (" + safe_citation.encode("ascii") + b")", pdf)
        self.assertEqual(pdf.count(b"/Subtype /Link"), 1)

    def test_pdf_link_url_rejects_unsafe_destinations(self):
        for value in ("http://example.org", "javascript:alert(1)",
                      "https://user:pass@example.org/path",
                      "https://example.org:8443/path", "https://[invalid",
                      "https:///missing-host", "https://example.org/" + "x" * 2048,
                      "https://example.org/a b", "https://example.org/a\nb",
                      "https://example.org/a\tb", "https://example.org/a\\b",
                      "https://example.org/é", "https://example.org/a\x7fb",
                      None, 42):
            with self.subTest(value=value):
                self.assertEqual(_safe_link_url(value), "")
        for value in ("https://example.org/path",
                      "https://example.org:443/path?q=1",
                      "https://example.org/caf%C3%A9"):
            with self.subTest(value=value):
                self.assertEqual(_safe_link_url(value), value)

    def test_link_annotations_are_assigned_to_their_own_pages(self):
        urls = ["https://example.org/page/%d" % index for index in range(12)]
        pdf = render("Multiple pages", sources=[
            {"title": "Source %d" % index, "url": url,
             "text": "research " * 110}
            for index, url in enumerate(urls)
        ])
        xref = pdf[pdf.index(b"xref\n"):].splitlines()
        count = int(xref[1].split()[1])
        offsets = [int(line[:10]) for line in xref[3:3 + count - 1]]
        objects = {number: pdf[offset:(offsets[number] if number < len(offsets) else pdf.index(b"xref\n"))]
                   for number, offset in enumerate(offsets, 1)}
        pages = [body for body in objects.values()
                 if b"/Type /Page " in body]
        self.assertGreater(len(pages), 1)
        assigned = set()
        assigned_refs = set()
        for page in pages:
            if b"/Annots [" not in page:
                continue
            refs = re.findall(rb"(\d+) 0 R", page.split(b"/Annots [", 1)[1].split(b"]", 1)[0])
            for ref in refs:
                self.assertNotIn(ref, assigned_refs)
                assigned_refs.add(ref)
                annotation = objects[int(ref)]
                self.assertIn(b"/Subtype /Link", annotation)
                match = re.search(rb"/URI \(([^)]+)\)", annotation)
                self.assertIsNotNone(match)
                self.assertNotIn(match.group(1), assigned)
                assigned.add(match.group(1))
        self.assertEqual(assigned, {url.encode() for url in urls})
        annotation_refs = {str(number).encode("ascii")
                           for number, body in objects.items()
                           if b"/Subtype /Link" in body}
        self.assertEqual(assigned_refs, annotation_refs)


    def test_rejects_malformed_citation_trail_metadata(self):
        invalid_signals = (
            {"explicit_citation_references": "not-a-list"},
            {"explicit_citation_references": [{"url": "https://example.org", "unexpected": "field"}]},
            {"explicit_citation_references": [{"url": "https://example.org", "matched_search_results": [{"url": "https://example.org", "unexpected": "field"}]}]},
            {"explicit_citation_references_omitted": -1},
            {"explicit_citation_reference_count": True},
            {"explicit_citation_references": [{"url": "https://example.org"}],
             "explicit_citation_reference_count": 3,
             "explicit_citation_references_omitted": 1},
            {"explicit_citation_references": [{"url": "https://example.org"}],
             "explicit_citation_reference_count": 0},
        )
        for signal in invalid_signals:
            with self.subTest(signal=signal):
                with self.assertRaises(ValueError):
                    render("Citation validation", sources=[{
                        "title": "Source",
                        "provenance": {"evidence_signal": signal},
                    }])

    def test_page_breaks_and_xref_offsets(self):
        pdf = render("Long collection", sources=[
            {
                "title": "Long source %d" % index,
                "url": "https://example.org/long/%d" % index,
                "text": ("research " * 100)[:1000],
            }
            for index in range(10)
        ])
        self.assertRegex(pdf, rb"/Count [2-9][0-9]*")
        xref = pdf.index(b"xref\n")
        lines = pdf[xref:].splitlines()
        count = int(lines[1].split()[1])
        for number, line in enumerate(lines[3:3 + count - 1], 1):
            offset = int(line[:10])
            self.assertTrue(pdf[offset:].startswith(("%d 0 obj" % number).encode("ascii")))

    def test_link_rectangles_stay_within_page_bounds(self):
        pdf = render("Link geometry", sources=[
            {"title": "Source %d" % index,
             "url": "https://example.org/source/%d" % index,
             "text": "research " * 100}
            for index in range(12)
        ])
        rects = re.findall(rb"/Rect [[]([^]]+)[]]", pdf)
        self.assertEqual(len(rects), 12)
        for raw in rects:
            left, bottom, right, top = map(float, raw.split())
            self.assertLessEqual(0, left)
            self.assertLess(left, right)
            self.assertLessEqual(right, 612)
            self.assertLessEqual(0, bottom)
            self.assertLess(bottom, top)
            self.assertLessEqual(top, 792)

    def test_startxref_and_content_stream_lengths_are_byte_accurate(self):
        pdf = render("Stream offsets", sources=[
            {"title": "Source %d" % index, "text": "evidence " * 100}
            for index in range(8)
        ])
        lines = pdf.splitlines()
        xref_offset = int(lines[-2])
        self.assertEqual(lines[-3], b"startxref")
        self.assertTrue(pdf[xref_offset:].startswith(b"xref" + bytes([10])))
        stream_start = b"stream" + bytes([10])
        stream_end = bytes([10]) + b"endstream"
        streams = re.findall(rb"/Length (\d+) >>" + bytes([10]) + stream_start,
                             pdf)
        self.assertGreater(len(streams), 1)
        cursor = 0
        for raw_length in streams:
            marker = b"/Length " + raw_length + b" >>" + bytes([10]) + stream_start
            start = pdf.index(marker, cursor) + len(marker)
            end = pdf.index(stream_end, start)
            self.assertEqual(end - start, int(raw_length))
            cursor = end + len(stream_end)

    def test_pdf_without_safe_links_has_no_annotations(self):
        for sources in ([], [{"title": "Unsafe", "url": "http://example.org"}]):
            with self.subTest(sources=sources):
                pdf = render("No clickable links", sources=sources)
                self.assertNotIn(b"/Subtype /Link", pdf)
                self.assertNotIn(b"/Annots [", pdf)
                self.assertNotIn(b"/S /URI", pdf)
                self.assertTrue(pdf.endswith(b"%%EOF" + bytes([10])))

    def test_pdf_url_parentheses_are_escaped_without_losing_clickability(self):
        url = "https://example.org/path(a)"
        pdf = render("Parenthesized URL", sources=[{"title": "Source", "url": url}])
        escaped = b"https://example.org/path" + bytes([92, 40]) + b"a" + bytes([92, 41])
        self.assertIn(b"/S /URI /URI (" + escaped + b")", pdf)
        self.assertEqual(pdf.count(b"/Subtype /Link"), 1)

    def test_filename_is_safe(self):
        self.assertEqual(safe_filename("../../Physics: revision"), "Physics-revision.pdf")
        self.assertEqual(safe_filename("!!!"), "research-collection.pdf")

    def test_rejects_invalid_or_oversized_content(self):
        for args in (
            ("", "", []),
            ("x" * 201, "", []),
            ("Title", "x" * 1001, []),
            ("Title", "", [None]),
            ("Title", "", [{}] * 201),
        ):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    render(*args)


if __name__ == "__main__":
    unittest.main()
