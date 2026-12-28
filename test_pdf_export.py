import unittest

from pdf_export import render, safe_filename


class PdfExportTests(unittest.TestCase):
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
