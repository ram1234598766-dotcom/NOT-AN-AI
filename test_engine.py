import unittest,sqlite3
from knowledge import handle as knowledge
from engine import calculate,rank,respond
from agent import answer,research_report
from unittest.mock import patch
class Tests(unittest.TestCase):
 def test_arithmetic(self):
  self.assertEqual(calculate('(2+3)*4'),20)
  self.assertEqual(calculate('2**10'),1024)
 def test_intent_dispatch_matches_existing_arithmetic_boundary(self):
  from engine import classify_local_intent
  for query in ('2+2',' CALCULATE 6*7 ','= 8/2','2**1000'):
   self.assertEqual(classify_local_intent(query),'calculator')
   self.assertEqual(respond(query)['mode'],'local calculator')
  for query in ('2+2?','calculate 2+2!','calculate gravity','...'):
   self.assertIsNone(classify_local_intent(query))
   self.assertIsNone(respond(query))
  self.assertEqual(respond('2+2')['answer'],'4')
  self.assertIn('Cannot calculate',respond('2**1000')['answer'])

 def test_reject(self):
  for x in ['2**1000','__import__("os")','1/0']:
   with self.assertRaises((ValueError,SyntaxError,ArithmeticError)):calculate(x)
 def test_offline_no_network(self):
  with patch('agent.research',side_effect=AssertionError('network called')):
   self.assertEqual(answer('/offline explain quantum gravity')['mode'],'offline only')
   self.assertEqual(answer('/offline calculate 2+2')['answer'],'4')
 def test_empty_offline(self):
  with self.assertRaises(ValueError):answer('/offline ')
 def test_knowledge(self):
  with sqlite3.connect(':memory:') as c:
   self.assertIn('Saved',knowledge(c,'/learn Physics\nGravity attracts objects.')['answer'])
   self.assertIn('Gravity attracts',knowledge(c,'/find gravity')['answer'])
   self.assertIn('Physics',knowledge(c,'/knowledge')['answer'])
   self.assertIn('Deleted',knowledge(c,'/forget Physics')['answer'])
   self.assertIn('No local',knowledge(c,'/find gravity')['answer'])
 def test_knowledge_ranking_and_source_limit(self):
  with sqlite3.connect(':memory:') as c:
   knowledge(c,'/learn General\n'+'\n'.join(['Gravity moves matter.']*8))
   knowledge(c,'/learn Specific\nGravity affects magnetars.')
   result=knowledge(c,'/find gravity magnetars')
   self.assertEqual(result['sources'][0]['title'],'Specific')
   self.assertLessEqual(len(result['sources']),5)
   self.assertEqual(knowledge(c,'/find nonexistent')['sources'],[])
 def test_knowledge_tie_order_is_deterministic(self):
  with sqlite3.connect(':memory:') as c:
   knowledge(c,'/learn Zebra\nGravity pulls objects.')
   knowledge(c,'/learn Alpha\nGravity pulls objects.')
   first=knowledge(c,'/find gravity')
   self.assertEqual(first,knowledge(c,'/find gravity'))
   self.assertEqual([x['title'] for x in first['sources']],['Alpha','Zebra'])
 def test_knowledge_bounds(self):
  with sqlite3.connect(':memory:') as c:
   knowledge(c,'/learn X\nfirst gravity passage.')
   knowledge(c,'/learn X\nreplacement gravity passage.')
   self.assertNotIn('first',knowledge(c,'/find gravity')['answer'])
   with self.assertRaises(ValueError):knowledge(c,'/learn Y\n'+'x'*18001)
   with self.assertRaises(ValueError):knowledge(c,'/find ')
 def test_knowledge_case(self):
  with sqlite3.connect(':memory:') as c:
   self.assertIn('Saved',knowledge(c,'/LEARN Mixed Case\nGravity pulls objects.')['answer'])
   self.assertIn('Gravity',knowledge(c,'/FIND gravity')['answer'])
   self.assertIn('Mixed Case',knowledge(c,'/KNOWLEDGE')['answer'])
   self.assertIn('Deleted',knowledge(c,'/FORGET Mixed Case')['answer'])
 def test_research_report(self):
  rows=[{'title':'A','text':'Same passage','url':'https://en.wikipedia.org/wiki/A'},{'title':'B','text':'same passage','url':'https://en.wikipedia.org/wiki/B'},{'title':'C','text':'Other passage','url':'https://en.wikipedia.org/wiki/C'}]
  report=research_report(rows)
  self.assertEqual(len(report['sources']),2)
  self.assertIn('Other passage',report['answer'])
  self.assertEqual(research_report([])['sources'],[])
 def test_explicit_research(self):
  with patch('agent.research',return_value=([],False)) as lookup:
   self.assertEqual(answer('/research gravity')['mode'],'Wikipedia research')
   lookup.assert_called_once_with('gravity')
 def test_help(self):self.assertEqual(respond('hello')['sources'],[])
 def test_local_intent_classifier(self):
  from engine import classify_local_intent
  for query in ('hello',' HELP! ','what can you do?'):
   self.assertEqual(classify_local_intent(query),'help')
  for query in ('2+2','calculate 6*7','= 8/2'):
   self.assertEqual(classify_local_intent(query),'calculator')
  for query in ('research gravity','calculate gravity','...',''):
   self.assertIsNone(classify_local_intent(query))
  with self.assertRaises(TypeError):classify_local_intent(None)

 def test_unicode_retrieval_normalization(self):
  from engine import normalize_text, terms
  self.assertEqual(normalize_text('  ＰＨＹＳＩＣＳ  '),'physics')
  self.assertEqual(terms('Straße'),terms('STRASSE'))
  self.assertEqual(terms('Cafe\u0301'),terms('Café'))
  with self.assertRaises(TypeError):normalize_text(None)

 def test_rank(self):
  p=[{'title':'Gravity','extract':'Gravity attracts objects. Light travels fast.','fullurl':'https://en.wikipedia.org/wiki/Gravity'}]
  self.assertEqual(rank('what is gravity',p)[0]['text'],'Gravity attracts objects.')
  self.assertEqual(rank('banana',p),[])

 def test_contract_boundary_normalizes_tool_metadata(self):
  from agent import _contract_result
  result=_contract_result({'answer':'ready','sources':[{'title':'Source','url':'https://example.test','text':'Passage','rank':2}],'mode':'local','debug':'internal'})
  self.assertEqual(set(result),{'answer','sources','mode'})
  self.assertEqual(result['sources'],[{'title':'Source','url':'https://example.test','text':'Passage'}])
 def test_registry_wires_existing_local_tools(self):
  from agent import TOOL_REGISTRY,LOCAL_TOOL_ORDER
  self.assertEqual(TOOL_REGISTRY.names(),list(LOCAL_TOOL_ORDER)+['web-search','research-planner','wikipedia-research'])
  self.assertEqual(answer('/offline calculate 6*7')['answer'],'42')
 def test_registry_forced_web_dispatch(self):
  from agent import TOOL_REGISTRY
  expected={'answer':'search dispatched','sources':[],'mode':'Web search'}
  with patch.object(TOOL_REGISTRY,'run',return_value=expected) as dispatch:
   self.assertEqual(answer('/web test query'),expected)
   dispatch.assert_called_once_with('web-search','test query',False)
 def test_registry_forced_planner_dispatch(self):
  from agent import TOOL_REGISTRY
  expected={'answer':'plan dispatched','sources':[],'mode':'Research planner'}
  with patch.object(TOOL_REGISTRY,'run',return_value=expected) as dispatch:
   self.assertEqual(answer('/plan test topic'),expected)
   dispatch.assert_called_once_with('research-planner','test topic',False)
 def test_registry_offline_blocks_network(self):
  from agent import TOOL_REGISTRY
  with patch('agent.web_report',side_effect=AssertionError('network called')):
   self.assertEqual(answer('/offline calculate 2+2')['answer'],'4')
   with self.assertRaises(PermissionError):
    TOOL_REGISTRY.run('web-search','blocked query',True)

if __name__=='__main__':unittest.main()
