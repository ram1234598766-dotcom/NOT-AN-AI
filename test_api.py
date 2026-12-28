import json,tempfile,threading,unittest,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
import agent
class ApiTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.patch=patch.object(agent,'DB',Path(self.tmp.name)/'test.db');self.patch.start()
  with agent.db():pass
  self.server=agent.BoundedThreadingHTTPServer(('127.0.0.1',0),agent.Handler,agent.CONFIG.max_concurrent_requests)
  self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
  self.base='http://127.0.0.1:'+str(self.server.server_port)
 def tearDown(self):
  self.server.shutdown();self.server.server_close();self.thread.join();self.patch.stop();self.tmp.cleanup()
 def call(self,path,data=None):
  req=urllib.request.Request(self.base+path,data=json.dumps(data).encode() if data is not None else None,headers={'Content-Type':'application/json'})
  with urllib.request.urlopen(req,timeout=5) as r:return json.load(r)
 def test_saved_sources_create_deduplicate_list_and_delete(self):
  source={'title':'Example research','url':'https://example.org/article','text':'  Useful   excerpt  '}
  created=self.call('/api/saved-sources',source)
  self.assertTrue(created['ok'])
  self.assertEqual(created['source']['text'],'Useful excerpt')
  same=self.call('/api/saved-sources',{'title':'Updated title','url':source['url'],'text':'Updated excerpt'})
  self.assertEqual(same['source']['id'],created['source']['id'])
  rows=self.call('/api/saved-sources')
  self.assertEqual(len(rows),1)
  self.assertEqual(rows[0]['title'],'Updated title')
  deleted=self.call('/api/saved-sources',{'action':'delete','id':rows[0]['id']})
  self.assertEqual(deleted,{'ok':True,'deleted':True})
  self.assertEqual(self.call('/api/saved-sources'),[])
 def test_saved_source_provenance_survives_updates_and_collections(self):
  citation={'url':'https://doi.org/10.1234/original','identifier':'10.1234/original','relationship':'doi-identifier-in-excerpt','reference_context':'The report cites DOI 10.1234/original for the underlying method.','matched_search_result_count':2,'matched_search_result_domains':['archive.example','journal.example'],'matched_search_results':[{'title':'Underlying method','url':'https://journal.example/article','domain':'journal.example','match_basis':'visible-identifier'}],'matched_search_result':True,'match_basis':'visible-identifier','matched_title':'Underlying method','matched_search_result_url':'https://journal.example/article'}
  provenance={'query':'quantum computing','retrieved_at':'2026-12-28T12:00:00+00:00','published_at':'2026-10-12','snippet_origin':'page','source_category':'academic-domain','evidence_signal':{'claim_type':'explanatory-or-supporting-detail','classification_basis':'A causal connector was detected; this is not verification.','note':'Language-pattern classification only; it does not establish truth.','publication_date_assessment':'older-than-one-year','publication_date_note':'Recency is not credibility.','excerpt_assessment':'topic-relevant','explicit_citation_references':[citation],'explicit_citation_reference_count':10,'explicit_citation_references_omitted':9,'explicit_citation_trail_note':'Visible references do not prove support or original-source status.'}}
  created=self.call('/api/saved-sources',{'title':'Provenance source','url':'https://research.example.org/paper','text':'Evidence excerpt','provenance':provenance})
  self.assertEqual(created['source']['provenance'],provenance)
  source_id=created['source']['id']
  self.call('/api/saved-sources',{'title':'Updated title','url':'https://research.example.org/paper','text':'Updated excerpt'})
  listed=self.call('/api/saved-sources')[0]
  self.assertEqual(listed['provenance'],provenance)
  collection_id=self.call('/api/collections',{'name':'Provenance collection'})['id']
  self.call('/api/collections',{'action':'add','collection_id':collection_id,'source_id':source_id})
  self.assertEqual(self.call('/api/collections')[0]['sources'][0]['provenance'],provenance)
  for invalid in ('not an object',{'unexpected':'value'},{'snippet_origin':'browser'},{'source_category':'trusted'},{'query':'x'*301},{'published_at':'x'*81},{'evidence_signal':{'claim_type':'truth-score'}},{'evidence_signal':{'claim_type':'factual-sounding-claim','unexpected':'bad'}},{'evidence_signal':{'explicit_citation_references':'not-a-list'}},{'evidence_signal':{'explicit_citation_references':[{'url':'https://example.org','unexpected':'field'}]}},{'evidence_signal':{'explicit_citation_reference_count':10,'explicit_citation_references_omitted':1,'explicit_citation_references':[citation]}},{'evidence_signal':{'explicit_citation_references_omitted':-1}}):
   with self.subTest(invalid=invalid):
    with self.assertRaises(urllib.error.HTTPError) as caught:
     self.call('/api/saved-sources',{'title':'Invalid provenance','url':'https://example.org/invalid-'+str(len(str(invalid))),'provenance':invalid})
    self.assertEqual(caught.exception.code,400)

 def test_saved_source_reader_notes_and_progress(self):
  created=self.call('/api/saved-sources',{'title':'Reader test','url':'https://example.org/reader','text':'Source excerpt'})
  source_id=created['source']['id']
  updated=self.call('/api/saved-sources',{'action':'update','id':source_id,'note':'My key points','read':True})
  self.assertEqual(updated['source']['note'],'My key points')
  self.assertIsNotNone(updated['source']['read_at'])
  rows=self.call('/api/saved-sources')
  self.assertEqual(rows[0]['note'],'My key points')
  self.assertIsNotNone(rows[0]['read_at'])
  reset=self.call('/api/saved-sources',{'action':'update','id':source_id,'note':'Revised notes','read':False})
  self.assertEqual(reset['source']['note'],'Revised notes')
  self.assertIsNone(reset['source']['read_at'])
  for invalid in ({'note':'x'*4001,'read':False},{'note':'ok','read':'yes'}):
   with self.assertRaises(urllib.error.HTTPError) as caught:
    self.call('/api/saved-sources',{'action':'update','id':source_id,**invalid})
   self.assertEqual(caught.exception.code,400)
 def test_saved_sources_bulk_progress_is_atomic_and_validated(self):
  sources=[self.call('/api/saved-sources',{'title':'Bulk '+str(i),'url':'https://example.org/progress-'+str(i)})['source'] for i in range(2)]
  ids=[source['id'] for source in sources]
  result=self.call('/api/saved-sources',{'action':'bulk-progress','ids':ids,'read':True})
  self.assertEqual(result,{'ok':True,'updated':2,'read':True})
  self.assertTrue(all(row['read_at'] is not None for row in self.call('/api/saved-sources')))
  self.call('/api/saved-sources',{'action':'bulk-progress','ids':[ids[0]],'read':False})
  rows={row['id']:row for row in self.call('/api/saved-sources')}
  self.assertIsNone(rows[ids[0]]['read_at'])
  self.assertIsNotNone(rows[ids[1]]['read_at'])
  for invalid in ({'ids':[],'read':True},{'ids':[ids[0],ids[0]],'read':True},{'ids':[True],'read':True},{'ids':[ids[0]],'read':'yes'},{'ids':[999999],'read':True}):
   with self.subTest(invalid=invalid):
    with self.assertRaises(urllib.error.HTTPError):self.call('/api/saved-sources',{'action':'bulk-progress',**invalid})
  self.assertIsNone({row['id']:row for row in self.call('/api/saved-sources')}[ids[0]]['read_at'])

 def test_saved_sources_reject_unsafe_or_invalid_urls(self):
  for url in ('javascript:alert(1)','file:///etc/passwd','https://user:pass@example.org/','not a url',''):
   with self.subTest(url=url):
    req=urllib.request.Request(self.base+'/api/saved-sources',data=json.dumps({'title':'Unsafe','url':url}).encode(),headers={'Content-Type':'application/json'})
    with self.assertRaises(urllib.error.HTTPError) as caught:urllib.request.urlopen(req,timeout=5)
    self.assertEqual(caught.exception.code,400)
    self.assertEqual(json.load(caught.exception)['code'],'invalid_request')
 def test_capabilities_endpoint_returns_stable_manifest(self):
  result=self.call('/api/capabilities')
  self.assertEqual(result['count'],len(result['capabilities']))
  ids=[item['id'] for item in result['capabilities']]
  self.assertEqual(len(ids),len(set(ids)))
  self.assertIn('calculator',ids)
  self.assertIn('wikipedia-research',ids)
  self.assertTrue(all({'id','name','category','description','mode','network_required'} <= set(item) for item in result['capabilities']))
  self.assertTrue(all(item['mode'] in ('offline','online') for item in result['capabilities']))
  self.assertTrue(all(item['network_required'] for item in result['capabilities'] if item['mode']=='online'))
 def test_runtime_tool_discovery_endpoint(self):
  for path in ('/api/tools','/api/v1/tools'):
   result=self.call(path)
   self.assertEqual(result['count'],len(result['tools']))
   self.assertEqual([item['name'] for item in result['tools']],['document-export','document-tools','document-diagnostics','text-diff','text-replace','text-tools','calculator-and-help','local-knowledge','web-search','research-planner','wikipedia-research'])
   online=[item['name'] for item in result['tools'] if item['network_required']]
   self.assertEqual(online,['web-search','research-planner','wikipedia-research'])
   self.assertEqual(result['tools'][0]['name'],'document-export')
   self.assertTrue(all({'name','network_required','mode'} <= set(item) for item in result['tools']))
   self.assertTrue(all(item['mode'] in ('offline','online') for item in result['tools']))
   self.assertTrue(all(item['network_required'] for item in result['tools'] if item['mode']=='online'))
   self.assertFalse(any('handler' in item for item in result['tools']))
 def test_port_configuration(self):
  for value,expected in [('0',0),('8080',8080),('65535',65535)]:
   with self.subTest(value=value):self.assertEqual(agent.valid_port(value),expected)
  for value in ('-1','65536','abc','1.5',''):
   with self.subTest(value=value):
    with self.assertRaises(agent.argparse.ArgumentTypeError):agent.valid_port(value)
 def test_structured_errors_preserve_legacy_message(self):
  for path,data,status,code,message in (
   ('/api/unknown',None,404,'not_found','Not found'),
   ('/api/history?conversation=bad',None,400,'invalid_conversation','Invalid conversation'),
   ('/api/history?conversation=999',None,404,'conversation_not_found','Conversation not found'),
   ('/api/ask',{'q':'','conversation':1},400,'invalid_request','Enter a question of up to 20,000 characters'),
   ('/api/ask',{'q':'hi','conversation':999},404,'conversation_not_found','Conversation not found'),
  ):
   with self.subTest(path=path,data=data):
    with self.assertRaises(urllib.error.HTTPError) as caught:self.call(path,data)
    self.assertEqual(caught.exception.code,status)
    body=json.load(caught.exception)
    self.assertEqual(body,{'error':message,'code':code})
 def test_malformed_request_bodies(self):
  for raw,message,code in ((b'{','Request body must contain valid JSON','invalid_json'),(b'[]','Expected a JSON object','invalid_request'),(b'null','Expected a JSON object','invalid_request')):
   with self.subTest(raw=raw):
    req=urllib.request.Request(self.base+'/api/ask',data=raw,headers={'Content-Type':'application/json'})
    with self.assertRaises(urllib.error.HTTPError) as caught:urllib.request.urlopen(req,timeout=5)
    self.assertEqual(caught.exception.code,400)
    body=json.load(caught.exception)
    self.assertEqual(body['code'],code)
    self.assertEqual(body['error'],message)
  req=urllib.request.Request(self.base+'/api/ask',data=b'x'*100001,headers={'Content-Type':'application/json'})
  with self.assertRaises(urllib.error.HTTPError) as caught:urllib.request.urlopen(req,timeout=5)
  self.assertEqual(caught.exception.code,413)
  self.assertEqual(json.load(caught.exception),{'error':'Request body exceeds 100,000 bytes','code':'request_too_large'})
  self.assertEqual(self.call('/api/history'),[])
 def test_unexpected_handler_failure_is_sanitized(self):
  with patch.object(agent,'answer',side_effect=RuntimeError('secret internal detail')):
   req=urllib.request.Request(self.base+'/api/ask',data=json.dumps({'q':'hello'}).encode(),headers={'Content-Type':'application/json'})
   with self.assertRaises(urllib.error.HTTPError) as caught:urllib.request.urlopen(req,timeout=5)
   self.assertEqual(caught.exception.code,500)
   self.assertEqual(json.load(caught.exception),{'error':'The request could not be completed','code':'internal_error'})
 def test_ui(self):
  with urllib.request.urlopen(self.base,timeout=5) as r:self.assertIn(b'NOT-AN-AI',r.read())
 def test_conversation_isolation_and_persistence(self):
  cid=self.call('/api/conversations',{})['id']
  self.assertEqual(self.call('/api/ask',{'q':'2+3*4','conversation':cid})['answer'],'14')
  self.assertEqual(self.call('/api/history'),[])
  rows=self.call('/api/history?conversation='+str(cid))
  self.assertEqual([r['content'] for r in rows],['2+3*4','14'])
  self.assertEqual(rows[1]['mode'],'local calculator')
  self.assertEqual(self.call('/api/conversations')[0]['title'],'2+3*4')
 def test_offline_never_calls_network_handlers(self):
  with patch.object(agent,'web_report',side_effect=AssertionError('network called')), patch.object(agent,'plan_report',side_effect=AssertionError('network called')), patch.object(agent,'research',side_effect=AssertionError('network called')):
   for q in ('/offline /web test','/offline /plan test','/offline /research test','/offline 2+3'):
    result=self.call('/api/ask',{'q':q})
    self.assertTrue(result['answer'])
 def test_claim_comparisons_persist_in_conversation_history(self):
  comparison={'type':'possible-contextual-difference','signal':'opposing terms','context_signals':{'first':['2022'],'second':['2025'],'shared':[],'first_only':['2022'],'second_only':['2025'],'differs':True},'comparison_signals':{'shared_topic_terms':['example'],'different_hosts':['one.example','two.example']},'statements':[{'text':'First statement','url':'https://one.example/a','host':'one.example'},{'text':'Second statement','url':'https://two.example/b','host':'two.example'}],'caveat':'Heuristic only.'}
  created=self.call('/api/conversations',{})
  cid=created['id']
  result={'answer':'Comparison summary','sources':[],'possible_disagreements':[comparison],'mode':'Research'}
  with patch.object(agent,'answer',return_value=result):
   response=self.call('/api/ask',{'q':'compare these claims','conversation':cid})
  self.assertEqual(response['possible_disagreements'],[comparison])
  history=self.call('/api/history?conversation='+str(cid))
  self.assertEqual(history[-1]['comparisons'],[comparison])
  self.assertEqual(history[-1]['sources'],[])
  self.assertEqual(history[0]['comparisons'],[])

 def test_migration(self):
  self.server.shutdown()
  Path(agent.DB).unlink(missing_ok=True)
  with agent.db() as c:
   c.execute('DELETE FROM chat_messages');c.execute('DELETE FROM conversations');c.execute('INSERT INTO messages VALUES (?,?)',('user','legacy'))
  with agent.db() as c:self.assertEqual(c.execute('SELECT content FROM chat_messages').fetchall(),[('legacy',)])
  with agent.db() as c:
   self.assertEqual(c.execute('SELECT count(*) FROM chat_messages').fetchone()[0],1)
   self.assertIn('comparisons',{row[1] for row in c.execute('PRAGMA table_info(chat_messages)')})
 def test_health_endpoint_reports_database_readiness(self):
  self.assertEqual(self.call('/api/health'),{'ok':True,'service':'not-an-ai','database':'ok'})
  self.assertEqual(self.call('/api/v1/health'),{'ok':True,'service':'not-an-ai','database':'ok'})
 def test_health_endpoint_sanitizes_database_failures(self):
  with patch.object(agent,'db',side_effect=agent.sqlite3.OperationalError('private database path')):
   req=urllib.request.Request(self.base+'/api/v1/health')
   with self.assertRaises(urllib.error.HTTPError) as caught:urllib.request.urlopen(req,timeout=5)
   self.assertEqual(caught.exception.code,503)
   self.assertEqual(json.load(caught.exception),{'error':'Local database unavailable','code':'database_unavailable'})
 def test_versioned_api_aliases_preserve_existing_behavior(self):
  created=self.call('/api/v1/conversations',{})
  cid=created['id']
  result=self.call('/api/v1/ask',{'q':'6*7','conversation':cid})
  self.assertEqual(result['answer'],'42')
  history=self.call('/api/v1/history?conversation='+str(cid))
  self.assertEqual([row['content'] for row in history],['6*7','42'])
  self.assertEqual(self.call('/api/conversations')[0]['id'],cid)

 def test_saved_source_tags_are_normalized_persisted_and_validated(self):
  source_id=self.call('/api/saved-sources',{'title':'Tagged source','url':'https://example.org/tagged'})['source']['id']
  updated=self.call('/api/saved-sources',{'action':'update','id':source_id,'note':'Notes','read':False,'tags':[' Physics ','mechanics','PHYSICS','exam   prep']})
  self.assertEqual(updated['source']['tags'],['exam prep','mechanics','physics'])
  self.assertEqual(self.call('/api/saved-sources')[0]['tags'],['exam prep','mechanics','physics'])
  self.call('/api/saved-sources',{'action':'update','id':source_id,'note':'Keep tags','read':False})
  self.assertEqual(self.call('/api/saved-sources')[0]['tags'],['exam prep','mechanics','physics'])
  for tags in ('physics',[''],['x'*33],['tag']*13):
   with self.subTest(tags=tags):
    with self.assertRaises(urllib.error.HTTPError) as caught:self.call('/api/saved-sources',{'action':'update','id':source_id,'note':'','read':False,'tags':tags})
    self.assertEqual(caught.exception.code,400)
  self.call('/api/saved-sources',{'action':'update','id':source_id,'note':'','read':False,'tags':[]})
  self.assertEqual(self.call('/api/saved-sources')[0]['tags'],[])

 def test_research_collections_create_membership_update_and_delete(self):
  source=self.call('/api/saved-sources',{'title':'Collection source','url':'https://example.org/collection'})['source']
  created=self.call('/api/collections',{'name':'Physics','description':'Mechanics references'})
  collection_id=created['id']
  self.assertGreater(collection_id,0)
  self.call('/api/collections',{'action':'add','collection_id':collection_id,'source_id':source['id']})
  self.call('/api/collections',{'action':'add','collection_id':collection_id,'source_id':source['id']})
  rows=self.call('/api/collections')
  saved=self.call('/api/saved-sources')[0]
  self.assertEqual(saved['collections'],['Physics'])
  self.assertEqual(len(rows),1)
  self.assertEqual(rows[0]['name'],'Physics')
  self.assertEqual(rows[0]['description'],'Mechanics references')
  self.assertEqual([item['id'] for item in rows[0]['sources']],[source['id']])
  self.call('/api/collections',{'action':'remove','collection_id':collection_id,'source_id':source['id']})
  self.assertEqual(self.call('/api/collections')[0]['sources'],[])
  self.call('/api/collections',{'action':'add','collection_id':collection_id,'source_id':source['id']})
  self.call('/api/collections',{'action':'update','collection_id':collection_id,'name':'Physics II','description':'Updated'})
  self.assertEqual(self.call('/api/collections')[0]['name'],'Physics II')
  updated=self.call('/api/collections')[0]
  self.assertEqual(updated['description'],'Updated')
  for invalid in ({'name':'','description':''},{'name':'x'*101,'description':''},{'name':'Valid','description':'x'*501}):
   with self.subTest(invalid=invalid):
    with self.assertRaises(urllib.error.HTTPError) as caught:self.call('/api/collections',{'action':'update','collection_id':collection_id,**invalid})
    self.assertEqual(caught.exception.code,400)
  duplicate=self.call('/api/collections',{'name':'Existing collection'})['id']
  with self.assertRaises(urllib.error.HTTPError) as caught:self.call('/api/collections',{'action':'update','collection_id':collection_id,'name':'Existing collection','description':'Updated'})
  self.assertEqual(caught.exception.code,409)
  self.call('/api/collections',{'action':'delete','collection_id':duplicate})
  deleted=self.call('/api/collections',{'action':'delete','collection_id':collection_id})
  self.assertEqual(deleted,{'ok':True,'deleted':True})
  self.assertEqual(self.call('/api/collections'),[])

 def test_collection_bulk_tagging_is_atomic_and_scoped(self):
  sources=[self.call('/api/saved-sources',{'title':'Bulk '+str(i),'url':'https://example.org/bulk-'+str(i)})['source'] for i in range(2)]
  collection_id=self.call('/api/collections',{'name':'Bulk tags'})['id']
  for source in sources:self.call('/api/collections',{'action':'add','collection_id':collection_id,'source_id':source['id']})
  result=self.call('/api/collections',{'action':'bulk-tags','collection_id':collection_id,'source_ids':[s['id'] for s in sources],'tag':'  Exam   Prep ','operation':'add'})
  self.assertEqual(result['count'],2)
  self.assertEqual([item['tags'] for item in result['updated']],[['exam prep'],['exam prep']])
  self.call('/api/collections',{'action':'bulk-tags','collection_id':collection_id,'source_ids':[sources[0]['id']],'tag':'exam prep','operation':'remove'})
  rows={item['id']:item for item in self.call('/api/collections')[0]['sources']}
  self.assertEqual(rows[sources[0]['id']]['tags'],[])
  self.assertEqual(rows[sources[1]['id']]['tags'],['exam prep'])
  outside=self.call('/api/saved-sources',{'title':'Outside','url':'https://example.org/outside'})['source']
  with self.assertRaises(urllib.error.HTTPError) as caught:
   self.call('/api/collections',{'action':'bulk-tags','collection_id':collection_id,'source_ids':[outside['id']],'tag':'bad'})
  self.assertEqual(caught.exception.code,400)
  for invalid in (
   {'source_ids':[],'tag':'ok'},
   {'source_ids':[sources[0]['id']]*2,'tag':'ok'},
   {'source_ids':[True],'tag':'ok'},
   {'source_ids':[sources[0]['id']],'tag':'x'*33},
   {'source_ids':[sources[0]['id']],'tag':'ok','operation':'replace'},
  ):
   with self.subTest(invalid=invalid):
    with self.assertRaises(urllib.error.HTTPError) as caught:
     self.call('/api/collections',{'action':'bulk-tags','collection_id':collection_id,**invalid})
    self.assertEqual(caught.exception.code,400)

 def test_collection_pdf_export_returns_real_pdf_attachment(self):
  provenance={'query':'PDF export research','retrieved_at':'2026-12-28T12:00:00+00:00','published_at':'2026-10-12','snippet_origin':'page','source_category':'academic-domain','evidence_signal':{'claim_type':'requires-verification','classification_basis':'Strong predictive wording was detected.','note':'This is a language heuristic, not a truth verdict.','explicit_citation_references':[{'url':'https://doi.org/10.1234/export','identifier':'10.1234/export','relationship':'doi-identifier-in-excerpt','reference_context':'The source cites DOI 10.1234/export.','matched_search_result_count':2,'matched_search_result_domains':['archive.example','journal.example'],'matched_search_results':[{'title':'Underlying export paper','url':'https://journal.example/export','domain':'journal.example','match_basis':'visible-identifier'}]}],'explicit_citation_reference_count':10,'explicit_citation_references_omitted':9,'explicit_citation_trail_note':'Visible references do not prove claim support or original-source status.'}}
  source=self.call('/api/saved-sources',{'title':'PDF source','url':'https://example.org/pdf','text':'A short excerpt.','provenance':provenance})['source']
  self.call('/api/saved-sources',{'action':'update','id':source['id'],'note':'Keep this note','read':False,'tags':['science','revision']})
  collection_id=self.call('/api/collections',{'name':'PDF collection','description':'Export description'})['id']
  self.call('/api/collections',{'action':'add','collection_id':collection_id,'source_id':source['id']})
  with urllib.request.urlopen(self.base+'/api/collections/'+str(collection_id)+'/export.pdf',timeout=5) as response:
   pdf=response.read()
   self.assertEqual(response.headers.get_content_type(),'application/pdf')
   self.assertIn('attachment;',response.headers.get('Content-Disposition',''))
  self.assertTrue(pdf.startswith(b'%PDF-1.4'))
  self.assertTrue(pdf.endswith(b'%%EOF\n'))
  self.assertIn(b'PDF collection',pdf)
  self.assertIn(b'PDF source',pdf)
  self.assertIn(b'Tags: revision, science',pdf)
  self.assertIn(b'Research query: PDF export research',pdf)
  self.assertIn(b'Excerpt origin: page',pdf)
  self.assertIn(b'Language signal: requires-verification',pdf)
  self.assertIn(b'language heuristic, not a truth verdict',pdf)
  self.assertIn(b'Explicit references visible in excerpt',pdf)
  self.assertIn(b'https://doi.org/10.1234/export',pdf)
  self.assertIn(b'Candidate result matches: 2',pdf)
  self.assertIn(b'9 additional visible reference(s) omitted',pdf)
  with urllib.request.urlopen(self.base+'/api/collections/'+str(collection_id)+'/export.pdf?notes=0&excerpts=0&tags=0',timeout=5) as response:custom_pdf=response.read()
  self.assertNotIn(b'Reading notes:',custom_pdf)
  self.assertNotIn(b'Excerpt:',custom_pdf)
  self.assertNotIn(b'Tags:',custom_pdf)
  self.assertIn(b'Research query: PDF export research',custom_pdf)
  with self.assertRaises(urllib.error.HTTPError) as caught:
   urllib.request.urlopen(self.base+'/api/collections/99999/export.pdf',timeout=5)
  self.assertEqual(caught.exception.code,404)

 def test_research_collection_names_are_unique(self):
  first=self.call('/api/collections',{'name':'Unique name'})['id']
  with self.assertRaises(urllib.error.HTTPError) as caught:self.call('/api/collections',{'name':'Unique name'})
  self.assertEqual(caught.exception.code,409)
  self.assertEqual(json.load(caught.exception)['code'],'collection_name_conflict')
  second=self.call('/api/collections',{'name':'Another name'})['id']
  with self.assertRaises(urllib.error.HTTPError) as caught:
   self.call('/api/collections',{'action':'update','collection_id':second,'name':'Unique name'})
  self.assertEqual(caught.exception.code,409)
  self.assertEqual(json.load(caught.exception)['code'],'collection_name_conflict')
  self.assertEqual([item['id'] for item in self.call('/api/collections')],[second,first])

 def test_research_collections_validate_input_and_cascade_source_delete(self):
  for payload in ({'name':''},{'name':'x'*101},{'name':'Valid','description':'x'*501}):
   with self.subTest(payload=payload):
    with self.assertRaises(urllib.error.HTTPError) as caught:self.call('/api/collections',payload)
    self.assertEqual(caught.exception.code,400)
  collection_id=self.call('/api/collections',{'name':'Reading list'})['id']
  source_id=self.call('/api/saved-sources',{'title':'Cascade','url':'https://example.org/cascade'})['source']['id']
  for payload in (
   {'action':'add','collection_id':True,'source_id':source_id},
   {'action':'add','collection_id':collection_id,'source_id':'1'},
   {'action':'add','collection_id':9999,'source_id':source_id},
   {'action':'add','collection_id':collection_id,'source_id':9999},
  ):
   with self.subTest(payload=payload):
    with self.assertRaises(urllib.error.HTTPError):self.call('/api/collections',payload)
  self.call('/api/collections',{'action':'add','collection_id':collection_id,'source_id':source_id})
  self.call('/api/saved-sources',{'action':'delete','id':source_id})
  self.assertEqual(self.call('/api/collections')[0]['sources'],[])

if __name__=='__main__':unittest.main()
