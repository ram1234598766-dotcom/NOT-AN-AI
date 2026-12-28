import unittest
from report_export import render, safe_filename
from agent import answer

class ExportTests(unittest.TestCase):
    def test_escape(self):
        result=render('<script>', '<img src=x onerror=alert(1)>')
        self.assertNotIn('<script>',result)
        self.assertNotIn('<img',result)
    def test_filename(self):
        self.assertEqual(safe_filename('../test'),'test.html')
    def test_offline(self):
        result=answer('/offline /export Test\nHello')
        self.assertEqual(result['mode'],'HTML export')
        self.assertIn('<p>Hello</p>',result['answer'])

if __name__=='__main__': unittest.main()
