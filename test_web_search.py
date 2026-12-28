import unittest
from unittest.mock import patch
from web_search import Results, clean_url, search, report
from agent import answer

class WebSearchTests(unittest.TestCase):
    def test_parse_and_unwrap(self):
        parser=Results()
        parser.feed('<a class="result__a" href="//example.com/a">Example</a><div class="result__snippet">Useful text</div>')
        # Protocol-relative direct URLs are normalized to HTTPS.
        self.assertEqual(parser.finish()[0]['url'],'https://example.com/a')
        parser=Results()
        parser.feed('<a class="result__a" href="https://example.com/a">Example</a><div class="result__snippet">Useful text</div>')
        self.assertEqual(parser.finish()[0]['text'],'Useful text')
    def test_deduplicate(self):
        item={'title':'A','url':'https://example.com','text':'B'}
        with patch('web_search.duckduckgo',return_value=[item,item]):
            results,errors=search('test')
        self.assertEqual(len(results),1)
    def test_google_link_without_automatic_results(self):
        with patch('web_search.duckduckgo',side_effect=OSError('unavailable')), patch('web_search.google') as google:
            result=report('C++ search & test')
        self.assertEqual(result['sources'][0]['url'],'https://www.google.com/search?q=C%2B%2B+search+%26+test')
        google.assert_not_called()
        self.assertIn('Automatic search unavailable',result['answer'])
    def test_google_link_precedes_automatic_results(self):
        item={'title':'Example','url':'https://example.com','text':'Snippet'}
        with patch('web_search.duckduckgo',return_value=[item]):
            result=report('test')
        self.assertEqual(result['sources'][1]['url'],'https://example.com')
        self.assertIn('not independently verified',result['answer'])
    def test_offline_does_not_search(self):
        with patch('agent.web_report',side_effect=AssertionError):
            result=answer('/offline /web test')
        self.assertEqual(result['sources'],[])

if __name__=='__main__':
    unittest.main()
