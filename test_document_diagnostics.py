import unittest
from document_diagnostics import stats, duplicates, concordance, handle

class DiagnosticsTests(unittest.TestCase):
    def test_stats(self):
        out=stats("One fish. Two fish.")
        self.assertIn("Words: 4",out)
        self.assertIn("Unique words: 3",out)
        self.assertIn("Sentences: 2",out)
    def test_duplicates(self):
        out=duplicates("Hello, world! Hello world!")
        self.assertIn("Sentences 1, 2",out)
        self.assertIn("No repeated",duplicates("One. Two."))
    def test_concordance(self):
        self.assertIn("Literal matches: 2",concordance("cat","Cat and catfish"))
        self.assertIn("No literal",concordance("dog","Cat"))
    def test_limits_and_routing(self):
        with self.assertRaises(ValueError): stats("x"*19001)
        with self.assertRaises(ValueError): concordance("x"*201,"text")
        self.assertIsNone(handle("/unknown test"))
        self.assertIn("Words: 1",handle("/stats test")["answer"])
        self.assertIn("Literal matches: 1",handle("/concordance test\ntest")["answer"])

if __name__ == "__main__":
    unittest.main()
