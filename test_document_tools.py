import unittest
from document_tools import extract, compare, ranked, handle
from agent import answer

class DocumentTests(unittest.TestCase):
    def test_extract(self):
        self.assertEqual(extract('Cats sleep. Dogs run. Cats play.','cats'),['Cats sleep.','Cats play.'])
    def test_empty(self):
        with self.assertRaises(ValueError): extract('','cats')
    def test_compare(self):
        result=compare('cats sleep','dogs sleep')
        self.assertEqual(result['shared'],['sleep'])
        self.assertAlmostEqual(result['similarity'],1/3)
    def test_offline(self):
        result=answer('/offline /extract cats\nCats sleep. Dogs run.')
        self.assertEqual(result['answer'],'Cats sleep.')
    def test_rare_term(self):
        matches=ranked('Cats sleep. Cats play. Cats nap. Quasars shine.','cats quasars')
        self.assertEqual(matches[0][1],3)
    def test_citation(self):
        result=handle('/evidence dogs\nCats sleep. Dogs run.')
        self.assertEqual(result['answer'],'[Sentence 2] Dogs run.')
    def test_no_match(self):
        self.assertEqual(ranked('Cats sleep.','dogs'),[])

if __name__=='__main__':unittest.main()
