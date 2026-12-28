import unittest
from unittest.mock import Mock
from planner import plan, investigate, report
from agent import answer

class PlannerTests(unittest.TestCase):
    def test_plan(self):
        self.assertEqual(plan('Physics; Chemistry and also Biology'),['Physics','Chemistry','Biology'])
    def test_limit(self):
        with self.assertRaises(ValueError):
            plan('a;b;c;d;e')
    def test_deduplicate(self):
        item={'title':'A','text':'B','url':'https://example.com'}
        mock=Mock(return_value=([item],[]))
        tasks,evidence,errors=investigate('first;second',mock)
        self.assertEqual(len(evidence),1)
        self.assertEqual(mock.call_count,2)
    def test_no_results(self):
        result=report('topic',lambda q:([],['offline']))
        self.assertEqual(result['sources'],[])
    def test_offline(self):
        result=answer('/offline /plan topic')
        self.assertEqual(result['sources'],[])

if __name__=='__main__':
    unittest.main()
