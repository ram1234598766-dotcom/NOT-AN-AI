import argparse,json,logging,sqlite3,sys,time,urllib.parse,urllib.request
from config import load_config
from storage import open_database
from http_validation import RequestValidationError,read_json_object
from contracts import ToolRegistry
from http.server import BaseHTTPRequestHandler
from bounded_server import BoundedThreadingHTTPServer
from api_routes import normalize_api_path
from capabilities import list_capabilities
from pathlib import Path
from engine import respond,rank
from knowledge import handle as knowledge_handle
import update_api
from web_search import report as web_report
from planner import report as plan_report
from document_tools import handle as document_handle
from document_diagnostics import handle as diagnostics_handle
from text_tools import handle as text_handle
from text_diff import handle as diff_handle
from text_replace import handle as replace_handle
from report_export import handle as export_handle
from pdf_export import render as render_pdf, safe_filename as pdf_safe_filename
ROOT=Path(__file__).resolve().parent
CONFIG=load_config()
DB=CONFIG.database_path
def db():
 return open_database(DB,timeout=10)

def _saved_source_tags(connection, source_id):
 return [row[0] for row in connection.execute('SELECT tag FROM saved_source_tags WHERE source_id=? ORDER BY tag COLLATE NOCASE',(source_id,)).fetchall()]
def _source_provenance(value):
 try:
  result=json.loads(value or '{}')
  return result if isinstance(result,dict) else {}
 except (TypeError,ValueError):
  return {}
def _validated_source_provenance(value):
 if value is None:return None
 if not isinstance(value,dict):raise ValueError('Source provenance must be an object')
 allowed={'query','retrieved_at','published_at','snippet_origin','source_category','evidence_signal'}
 if set(value)-allowed:raise ValueError('Source provenance contains unsupported fields')
 query=value.get('query','')
 retrieved=value.get('retrieved_at','')
 published=value.get('published_at')
 origin=value.get('snippet_origin','search')
 category=value.get('source_category','general')
 if not isinstance(query,str) or len(query)>300:raise ValueError('Provenance query must be up to 300 characters')
 if not isinstance(retrieved,str) or len(retrieved)>40:raise ValueError('Provenance retrieval timestamp is invalid')
 if published is not None and (not isinstance(published,str) or len(published)>80):raise ValueError('Provenance publication date is invalid')
 if origin not in ('search','page'):raise ValueError('Provenance excerpt origin is invalid')
 if category not in ('government-domain','academic-domain','general'):raise ValueError('Provenance source category is invalid')
 evidence=value.get('evidence_signal')
 if evidence is not None:
  allowed_evidence={'claim_type','classification_basis','note','publication_date_assessment','publication_date_note','excerpt_assessment','explicit_citation_references','explicit_citation_reference_count','explicit_citation_references_omitted','explicit_citation_trail_note'}
  if not isinstance(evidence,dict) or set(evidence)-allowed_evidence:raise ValueError('Evidence signal is invalid')
  for key,item in evidence.items():
   if key not in ('explicit_citation_references','explicit_citation_reference_count','explicit_citation_references_omitted') and (not isinstance(item,str) or len(item)>500):raise ValueError('Evidence signal fields must be short text values')
  if evidence.get('claim_type') not in (None,'recommendation-or-opinion','requires-verification','explanatory-or-supporting-detail','factual-sounding-claim','unclassified'):raise ValueError('Evidence claim type is invalid')
  references=evidence.get('explicit_citation_references',[])
  if not isinstance(references,list) or len(references)>8:raise ValueError('Citation references must be a list of up to eight entries')
  for key in ('explicit_citation_reference_count','explicit_citation_references_omitted'):
   if key in evidence and (not isinstance(evidence[key],int) or isinstance(evidence[key],bool) or evidence[key]<0):raise ValueError('Citation reference counts must be non-negative integers')
  for reference in references:
   allowed_reference={'url','identifier','relationship','reference_context','matched_search_result_count','matched_search_result_domains','matched_search_results','matched_search_result','match_basis','matched_title','matched_search_result_url'}
   if not isinstance(reference,dict) or set(reference)-allowed_reference:raise ValueError('Citation reference entry is invalid')
   limits={'url':2048,'identifier':300,'relationship':100,'reference_context':280,'match_basis':100,'matched_title':240,'matched_search_result_url':2048}
   if any(not isinstance(reference.get(key,''),str) or len(reference.get(key,''))>limit for key,limit in limits.items()):raise ValueError('Citation reference text is invalid')
   if 'matched_search_result' in reference and not isinstance(reference['matched_search_result'],bool):raise ValueError('Citation match indicator is invalid')
   match_count=reference.get('matched_search_result_count',0)
   if not isinstance(match_count,int) or isinstance(match_count,bool) or match_count<0:raise ValueError('Citation match count is invalid')
   domains=reference.get('matched_search_result_domains',[])
   matches=reference.get('matched_search_results',[])
   if not isinstance(domains,list) or len(domains)>5 or any(not isinstance(domain,str) or len(domain)>253 for domain in domains):raise ValueError('Citation match domains are invalid')
   if not isinstance(matches,list) or len(matches)>5:raise ValueError('Citation match details are invalid')
   for match in matches:
    if not isinstance(match,dict) or set(match)-{'title','url','domain','match_basis'}:raise ValueError('Citation match detail is invalid')
    if any(not isinstance(match.get(key,''),str) or len(match.get(key,''))>limit for key,limit in (('title',240),('url',2048),('domain',253),('match_basis',100))):raise ValueError('Citation match detail is invalid')
  total=evidence.get('explicit_citation_reference_count')
  omitted=evidence.get('explicit_citation_references_omitted')
  if total is not None and omitted is not None and len(references)+omitted!=total:raise ValueError('Citation reference counts do not match the visible list')
  evidence={key:evidence[key] for key in allowed_evidence if key in evidence}
 result={'query':query,'retrieved_at':retrieved,'published_at':published,'snippet_origin':origin,'source_category':category}
 if evidence is not None:result['evidence_signal']=evidence
 return json.dumps(result,separators=(',',':'))

def search_history(c,q):
 q=q.strip()
 if not q or len(q)>100: raise ValueError('Enter 1 to 100 search characters')
 pattern='%'+q.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%'
 rows=c.execute("""SELECT conversation,content FROM chat_messages
 WHERE content LIKE ? ESCAPE '\\' ORDER BY id DESC LIMIT 30""",(pattern,)).fetchall()
 return [{'conversation':cid,'snippet':content[:240]} for cid,content in rows]
def research(q):
 with db() as c:
  row=c.execute('SELECT data FROM cache_v2 WHERE q=? AND saved>?',(q,time.time()-86400)).fetchone()
  if row:return json.loads(row[0]),True
 url='https://en.wikipedia.org/w/api.php?'+urllib.parse.urlencode({'action':'query','generator':'search','gsrsearch':q,'gsrlimit':5,'prop':'extracts|info','exintro':1,'explaintext':1,'inprop':'url','format':'json','formatversion':2})
 req=urllib.request.Request(url,headers={'User-Agent':'NOT-AN-AI/12.0 local research client'})
 with urllib.request.urlopen(req,timeout=CONFIG.research_timeout_seconds) as r:
  raw=r.read(2000001)
  if len(raw)>2000000:raise ValueError('Research response too large')
  data=json.loads(raw)
 if 'error' in data:raise ValueError('Research provider returned an error')
 out=rank(q,data.get('query',{}).get('pages',[]))
 with db() as c:
  c.execute('DELETE FROM cache_v2 WHERE saved<?',(time.time()-86400,))
  c.execute('INSERT OR REPLACE INTO cache_v2 VALUES(?,?,?)',(q,json.dumps(out),time.time()))
 return out,False
def research_report(passages):
 unique=[]; seen=set()
 for p in passages:
  text=' '.join(p.get('text','').split())
  if not text or text.casefold() in seen:continue
  seen.add(text.casefold()); unique.append(p)
  if len(unique)==5:break
 if not unique:return {'answer':'No relevant passage found. Try more specific terms.','sources':[]}
 lines=['Relevant encyclopedia passages (not independently verified):']
 for p in unique:lines.append(p.get('title','Source')+': '+p['text'])
 return {'answer':'\n\n'.join(lines),'sources':unique}
def _contract_result(result):
 if result is None:return None
 normalized={key:result[key] for key in ('answer','sources','mode') if key in result}
 normalized['sources']=[
  {key:str(source.get(key,'')) for key in ('title','url','text') if key in source}
  for source in result.get('sources',[]) if isinstance(source,dict)
 ]
 return normalized

def _wikipedia_tool(q):
 sources,cached=research(q)
 report=research_report(sources)
 report['mode']='Wikipedia cache' if cached else 'Wikipedia research'
 return report

def _register_tool(registry,name,handler,network=False):
 registry.register({'name':name,'handler':lambda q: _contract_result(handler(q)),'network':network})

def _build_tool_registry():
 registry=ToolRegistry()
 _register_tool(registry,'document-export',export_handle)
 _register_tool(registry,'document-tools',document_handle)
 _register_tool(registry,'document-diagnostics',diagnostics_handle)
 _register_tool(registry,'text-diff',diff_handle)
 _register_tool(registry,'text-replace',replace_handle)
 _register_tool(registry,'text-tools',text_handle)
 _register_tool(registry,'calculator-and-help',respond)
 def local_knowledge(q):
  with db() as connection:return knowledge_handle(connection,q)
 _register_tool(registry,'local-knowledge',local_knowledge)
 _register_tool(registry,'web-search',web_report,True)
 _register_tool(registry,'research-planner',plan_report,True)
 _register_tool(registry,'wikipedia-research',_wikipedia_tool,True)
 return registry

TOOL_REGISTRY=_build_tool_registry()
LOCAL_TOOL_ORDER=('document-export','document-tools','document-diagnostics','text-diff','text-replace','text-tools','calculator-and-help','local-knowledge')

def answer(q):
 q=q.strip()
 offline=q.casefold()=='/offline' or q.casefold().startswith('/offline ')
 if offline:q=q[8:].strip()
 if not q:raise ValueError('Enter a question')
 force_plan=q.casefold().startswith('/plan ')
 if force_plan:q=q[6:].strip()
 force_web=q.casefold().startswith('/web ')
 if force_web:q=q[5:].strip()
 force_research=q.casefold().startswith('/research ')
 if force_research:q=q[10:].strip()
 if not q:raise ValueError('Enter a research question')
 if offline and (force_research or force_web or force_plan):return {'answer':'Online research is disabled by /offline.','sources':[],'mode':'offline only'}
 if force_plan:return TOOL_REGISTRY.run('research-planner',q,offline)
 if force_web:return TOOL_REGISTRY.run('web-search',q,offline)
 if force_research:return TOOL_REGISTRY.run('wikipedia-research',q,offline)
 result=TOOL_REGISTRY.run_first(LOCAL_TOOL_ORDER,q,offline)
 if result is not None:return result
 if offline:return {'answer':'No local answer available. Rephrase or allow online research.','sources':[],'mode':'offline only'}
 # Default online fallback: try visible Chrome without requiring a command.
 # Import lazily so offline use never requires Playwright.
 try:
  from chrome_research_command import run as chrome_research
  result=chrome_research(q)
  if result.get('sources') and result.get('evidence') is True:return result
 except Exception:
  logging.info('Chrome research unavailable; trying encyclopedia fallback')
 try:return TOOL_REGISTRY.run('wikipedia-research',q,offline)
 except Exception:return {'answer':'Internet lookup unavailable. Check your connection or retry later.','sources':[],'mode':'offline'}
class JsonLogFormatter(logging.Formatter):
 def format(self,record):
  return json.dumps({'timestamp':self.formatTime(record,'%Y-%m-%dT%H:%M:%S'),'level':record.levelname,'logger':record.name,'message':record.getMessage()})

class Handler(BaseHTTPRequestHandler):
 def log_message(self,format,*args):
  logging.info('http %s - %s',self.address_string(),format%args)
 def json(self,data,status=200):
  raw=json.dumps(data).encode()
  self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(raw)
 def error(self,code,message,status=400):
  """Return a stable machine-readable code and backward-compatible message."""
  return self.json({'error':message,'code':code},status)
 def do_GET(self):
  path=urllib.parse.urlsplit(self.path)
  route=normalize_api_path(path.path)
  if route=='/api/tools':
   tools=TOOL_REGISTRY.metadata()
   return self.json({'tools':tools,'count':len(tools)})
  if route=='/api/capabilities':
   return self.json({'capabilities':list_capabilities(),'count':len(list_capabilities())})
  if route=='/api/health':
   try:
    with db() as connection:
     connection.execute('SELECT 1').fetchone()
    return self.json({'ok':True,'service':'not-an-ai','database':'ok'})
   except sqlite3.Error:
    logging.exception('Health check database operation failed')
    return self.error('database_unavailable','Local database unavailable',503)
  if route=='/api/update':
   return self.json(update_api.check())
  if route=='/':
   raw=(ROOT/'index.html').read_bytes()
   self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'self'");self.end_headers();self.wfile.write(raw)
  elif route=='/api/conversations':
   with db() as c:c.execute('CREATE TABLE IF NOT EXISTS conversation_pins (conversation INTEGER PRIMARY KEY REFERENCES conversations(id) ON DELETE CASCADE)');rows=c.execute('SELECT c.id,c.title,p.conversation IS NOT NULL FROM conversations c LEFT JOIN conversation_pins p ON p.conversation=c.id ORDER BY p.conversation IS NOT NULL DESC,c.id DESC').fetchall()
   self.json([{'id':i,'title':t,'pinned':bool(p)} for i,t,p in rows])
  elif route=='/api/search':
   q=urllib.parse.parse_qs(path.query).get('q',[''])[0]
   try:
    with db() as c: results=search_history(c,q)
   except ValueError as e:return self.error('invalid_request',str(e))
   return self.json(results)
  elif route=='/api/saved-sources':
   with db() as c:
    rows=c.execute('SELECT id,title,url,excerpt,created,note,read_at,provenance FROM saved_sources ORDER BY created DESC,id DESC LIMIT 500').fetchall()
    memberships={}
    if rows:
     source_ids=[row[0] for row in rows]
     placeholders=','.join('?' for _ in source_ids)
     for source_id,name in c.execute(f'SELECT cs.source_id,rc.name FROM collection_sources cs JOIN research_collections rc ON rc.id=cs.collection_id WHERE cs.source_id IN ({placeholders}) ORDER BY rc.name COLLATE NOCASE',source_ids).fetchall():
      memberships.setdefault(source_id,[]).append(name)
    sources=[{'id':i,'title':t,'url':u,'text':e,'created':created,'note':note,'read_at':read_at,'provenance':_source_provenance(provenance),'tags':_saved_source_tags(c,i),'collections':memberships.get(i,[])} for i,t,u,e,created,note,read_at,provenance in rows]
   return self.json(sources)
  elif route=='/api/collections':
   with db() as c:
    rows=c.execute('SELECT id,name,description,created,updated FROM research_collections ORDER BY updated DESC,id DESC').fetchall()
    collections=[]
    for collection_id,name,description,created,updated in rows:
     sources=c.execute('''SELECT s.id,s.title,s.url,s.excerpt,s.created,s.note,s.read_at,s.provenance
       FROM collection_sources cs JOIN saved_sources s ON s.id=cs.source_id
       WHERE cs.collection_id=? ORDER BY cs.added DESC,s.id DESC''',(collection_id,)).fetchall()
     collections.append({'id':collection_id,'name':name,'description':description,'created':created,'updated':updated,
       'sources':[{'id':i,'title':t,'url':u,'text':e,'created':created_at,'note':note,'read_at':read_at,'provenance':_source_provenance(provenance),'tags':_saved_source_tags(c,i)}
        for i,t,u,e,created_at,note,read_at,provenance in sources]})
   return self.json(collections)
  elif route.startswith('/api/collections/') and route.endswith('/export.pdf'):
   parts=route.strip('/').split('/')
   if len(parts)!=4 or parts[0:2]!=['api','collections'] or parts[3]!='export.pdf':
    return self.error('not_found','Not found',404)
   try:collection_id=int(parts[2])
   except ValueError:return self.error('invalid_collection','Invalid collection ID')
   if collection_id<1:return self.error('invalid_collection','Invalid collection ID')
   with db() as c:
    collection=c.execute('SELECT name,description FROM research_collections WHERE id=?',(collection_id,)).fetchone()
    if not collection:return self.error('collection_not_found','Collection not found',404)
    rows=c.execute('''SELECT s.id,s.title,s.url,s.note,s.excerpt,s.provenance FROM collection_sources cs
      JOIN saved_sources s ON s.id=cs.source_id
      WHERE cs.collection_id=? ORDER BY cs.added,s.id''',(collection_id,)).fetchall()
    sources=[{'title':title,'url':url,'note':note,'text':excerpt,'provenance':_source_provenance(provenance),'tags':_saved_source_tags(c,source_id)} for source_id,title,url,note,excerpt,provenance in rows]
   options=urllib.parse.parse_qs(path.query)
   include_notes=options.get('notes',['1'])[-1]!='0'
   include_excerpts=options.get('excerpts',['1'])[-1]!='0'
   include_tags=options.get('tags',['1'])[-1]!='0'
   for source in sources:
    if not include_notes:source['note']=''
    if not include_excerpts:source['text']=''
    if not include_tags:source['tags']=[]
   try:raw=render_pdf(collection[0],collection[1],sources)
   except ValueError as error:return self.error('pdf_export_invalid',str(error))
   filename=pdf_safe_filename(collection[0])
   self.send_response(200);self.send_header('Content-Type','application/pdf');self.send_header('Content-Length',str(len(raw)));self.send_header('Content-Disposition','attachment; filename="'+filename+'"');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(raw)
  elif route=='/api/history':
   try:cid=int(urllib.parse.parse_qs(path.query).get('conversation',['1'])[0])
   except ValueError:return self.error('invalid_conversation','Invalid conversation')
   with db() as c:
    if not c.execute('SELECT 1 FROM conversations WHERE id=?',(cid,)).fetchone():return self.error('conversation_not_found','Conversation not found',404)
    rows=c.execute('SELECT role,content,mode,sources,comparisons FROM chat_messages WHERE conversation=? ORDER BY id',(cid,)).fetchall()
   self.json([{'role':r,'content':t,'mode':m,'sources':json.loads(s or '[]'),'comparisons':json.loads(comparisons or '[]')} for r,t,m,s,comparisons in rows])
  else:self.error('not_found','Not found',404)
 def do_POST(self):
  path=normalize_api_path(urllib.parse.urlsplit(self.path).path)
  if path not in ('/api/ask','/api/conversations','/api/delete','/api/conversations/rename','/api/conversations/pin','/api/update/apply','/api/saved-sources','/api/collections'):return self.error('not_found','Not found',404)
  if self.headers.get('Origin') not in (None,'http://'+self.headers.get('Host','')):return self.error('origin_rejected','Origin rejected',403)
  try:
   try:
    data=read_json_object(self.rfile,self.headers,CONFIG.request_max_bytes)
   except RequestValidationError as e:
    return self.error(e.code,str(e),e.status)
   if path=='/api/update/apply':
    if self.headers.get('Origin')!='http://'+self.headers.get('Host',''):return self.error('browser_origin_required','Browser origin required',403)
    result=update_api.apply(data.get('sha'))
    return self.json(result,200 if result['ok'] else 409)
   if path=='/api/saved-sources':
    action=data.get('action','save')
    if action=='delete':
     source_id=data.get('id')
     if type(source_id) is not int or source_id<1:raise ValueError('Invalid saved source ID')
     with db() as c:
      cursor=c.execute('DELETE FROM saved_sources WHERE id=?',(source_id,))
      deleted=cursor.rowcount==1
     return self.json({'ok':True,'deleted':deleted})
    if action=='bulk-progress':
     ids=data.get('ids')
     read=data.get('read')
     if not isinstance(ids,list) or not 1<=len(ids)<=100 or any(type(source_id) is not int or source_id<1 for source_id in ids) or len(set(ids))!=len(ids):raise ValueError('Select 1 to 100 unique saved source IDs')
     if type(read) is not bool:raise ValueError('Read status must be true or false')
     with db() as c:
      placeholders=','.join('?' for _ in ids)
      found={row[0] for row in c.execute(f'SELECT id FROM saved_sources WHERE id IN ({placeholders})',ids).fetchall()}
      if found!=set(ids):return self.error('saved_source_not_found','One or more saved sources were not found',404)
      c.execute(f'UPDATE saved_sources SET read_at=? WHERE id IN ({placeholders})',[time.time() if read else None,*ids])
     return self.json({'ok':True,'updated':len(ids),'read':read})
    if action=='update':
     source_id=data.get('id')
     note=data.get('note','')
     read=data.get('read',False)
     tags=data.get('tags')
     if type(source_id) is not int or source_id<1:raise ValueError('Invalid saved source ID')
     if not isinstance(note,str) or len(note)>4000:raise ValueError('Reading notes must be up to 4,000 characters')
     if type(read) is not bool:raise ValueError('Read status must be true or false')
     if tags is not None:
      if not isinstance(tags,list) or len(tags)>12 or any(not isinstance(tag,str) or not tag.strip() or len(tag.strip())>32 for tag in tags):raise ValueError('Use up to 12 non-empty tags, each no longer than 32 characters')
      normalized=[];seen=set()
      for tag in tags:
       value=' '.join(tag.strip().split()).casefold()
       if value not in seen:normalized.append(value);seen.add(value)
     with db() as c:
      cursor=c.execute('UPDATE saved_sources SET note=?,read_at=? WHERE id=?',(note,time.time() if read else None,source_id))
      if cursor.rowcount!=1:return self.error('saved_source_not_found','Saved source not found',404)
      if tags is not None:
       c.execute('DELETE FROM saved_source_tags WHERE source_id=?',(source_id,))
       c.executemany('INSERT INTO saved_source_tags(source_id,tag) VALUES(?,?)',[(source_id,tag) for tag in normalized])
      row=c.execute('SELECT id,title,url,excerpt,created,note,read_at,provenance FROM saved_sources WHERE id=?',(source_id,)).fetchone()
      source_tags=_saved_source_tags(c,source_id)
     return self.json({'ok':True,'source':{'id':row[0],'title':row[1],'url':row[2],'text':row[3],'created':row[4],'note':row[5],'read_at':row[6],'provenance':_source_provenance(row[7]),'tags':source_tags}})
    if action!='save':raise ValueError('Unsupported saved source action')
    title=data.get('title','Untitled source')
    url=data.get('url','')
    excerpt=data.get('text','')
    provenance=_validated_source_provenance(data.get('provenance'))
    if not isinstance(title,str) or not title.strip() or len(title)>240:raise ValueError('Source title must contain 1 to 240 characters')
    if not isinstance(url,str) or len(url)>2048:raise ValueError('Source URL must be up to 2,048 characters')
    parsed=urllib.parse.urlsplit(url)
    if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password:raise ValueError('Only valid public HTTP or HTTPS source URLs can be saved')
    if not isinstance(excerpt,str):raise ValueError('Source excerpt must be text')
    excerpt=' '.join(excerpt.split())[:1000]
    with db() as c:
     c.execute('INSERT INTO saved_sources(title,url,excerpt,created,provenance) VALUES(?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET title=excluded.title,excerpt=excluded.excerpt,provenance=COALESCE(?,saved_sources.provenance)',(title.strip(),parsed.geturl(),excerpt,time.time(),provenance or '{}',provenance))
     row=c.execute('SELECT id,title,url,excerpt,created,note,read_at,provenance FROM saved_sources WHERE url=?',(parsed.geturl(),)).fetchone()
     source_tags=_saved_source_tags(c,row[0])
    return self.json({'ok':True,'source':{'id':row[0],'title':row[1],'url':row[2],'text':row[3],'created':row[4],'note':row[5],'read_at':row[6],'provenance':_source_provenance(row[7]),'tags':source_tags}})
   if path=='/api/collections':
    action=data.get('action','create')
    if action=='create':
     name=data.get('name','')
     description=data.get('description','')
     if not isinstance(name,str) or not name.strip() or len(name.strip())>100:raise ValueError('Collection name must contain 1 to 100 characters')
     if not isinstance(description,str) or len(description)>500:raise ValueError('Collection description must be up to 500 characters')
     now=time.time()
     with db() as c:
      if c.execute('SELECT 1 FROM research_collections WHERE name=?',(name.strip(),)).fetchone():
       return self.error('collection_name_conflict','A collection with that name already exists',409)
      cursor=c.execute('INSERT INTO research_collections(name,description,created,updated) VALUES(?,?,?,?)',(name.strip(),description.strip(),now,now))
      collection_id=cursor.lastrowid
     return self.json({'ok':True,'id':collection_id})
    collection_id=data.get('collection_id')
    if type(collection_id) is not int or collection_id<1:raise ValueError('Invalid collection ID')
    if action=='update':
     name=data.get('name','')
     description=data.get('description','')
     if not isinstance(name,str) or not name.strip() or len(name.strip())>100:raise ValueError('Collection name must contain 1 to 100 characters')
     if not isinstance(description,str) or len(description)>500:raise ValueError('Collection description must be up to 500 characters')
     with db() as c:
      if not c.execute('SELECT 1 FROM research_collections WHERE id=?',(collection_id,)).fetchone():
       return self.error('collection_not_found','Collection not found',404)
      if c.execute('SELECT 1 FROM research_collections WHERE name=? AND id<>?',(name.strip(),collection_id)).fetchone():
       return self.error('collection_name_conflict','A collection with that name already exists',409)
      cursor=c.execute('UPDATE research_collections SET name=?,description=?,updated=? WHERE id=?',(name.strip(),description.strip(),time.time(),collection_id))
      if cursor.rowcount!=1:return self.error('collection_not_found','Collection not found',404)
     return self.json({'ok':True})
    if action=='delete':
     with db() as c:
      cursor=c.execute('DELETE FROM research_collections WHERE id=?',(collection_id,))
      if cursor.rowcount!=1:return self.error('collection_not_found','Collection not found',404)
     return self.json({'ok':True,'deleted':True})
    if action=='bulk-tags':
     source_ids=data.get('source_ids')
     tag=data.get('tag','')
     operation=data.get('operation','add')
     if not isinstance(source_ids,list) or not 1<=len(source_ids)<=100 or any(type(source_id) is not int or source_id<1 for source_id in source_ids) or len(set(source_ids))!=len(source_ids):raise ValueError('Select 1 to 100 unique saved source IDs')
     if not isinstance(tag,str) or not tag.strip() or len(tag.strip())>32:raise ValueError('Tag must contain 1 to 32 characters')
     if operation not in ('add','remove'):raise ValueError('Tag operation must be add or remove')
     normalized=' '.join(tag.strip().split()).casefold()
     with db() as c:
      if not c.execute('SELECT 1 FROM research_collections WHERE id=?',(collection_id,)).fetchone():
       return self.error('collection_not_found','Collection not found',404)
      placeholders=','.join('?' for _ in source_ids)
      members={row[0] for row in c.execute(f'SELECT source_id FROM collection_sources WHERE collection_id=? AND source_id IN ({placeholders})',(collection_id,*source_ids)).fetchall()}
      if members!=set(source_ids):return self.error('collection_sources_mismatch','Every selected source must belong to this collection',400)
      if operation=='add':
       for source_id in source_ids:
        existing=_saved_source_tags(c,source_id)
        if normalized not in existing and len(existing)>=12:raise ValueError('A source can have at most 12 tags; remove a tag before adding another')
       c.executemany('INSERT OR IGNORE INTO saved_source_tags(source_id,tag) VALUES(?,?)',[(source_id,normalized) for source_id in source_ids])
      else:
       c.executemany('DELETE FROM saved_source_tags WHERE source_id=? AND tag=?',[(source_id,normalized) for source_id in source_ids])
      c.execute('UPDATE research_collections SET updated=? WHERE id=?',(time.time(),collection_id))
      updated=[{'id':source_id,'tags':_saved_source_tags(c,source_id)} for source_id in source_ids]
     return self.json({'ok':True,'updated':updated,'count':len(updated),'operation':operation})
    if action in ('add','remove'):
     source_id=data.get('source_id')
     if type(source_id) is not int or source_id<1:raise ValueError('Invalid saved source ID')
     with db() as c:
      if not c.execute('SELECT 1 FROM research_collections WHERE id=?',(collection_id,)).fetchone():
       return self.error('collection_not_found','Collection not found',404)
      if not c.execute('SELECT 1 FROM saved_sources WHERE id=?',(source_id,)).fetchone():
       return self.error('saved_source_not_found','Saved source not found',404)
      if action=='add':
       c.execute('INSERT OR IGNORE INTO collection_sources(collection_id,source_id,added) VALUES(?,?,?)',(collection_id,source_id,time.time()))
      else:
       c.execute('DELETE FROM collection_sources WHERE collection_id=? AND source_id=?',(collection_id,source_id))
      c.execute('UPDATE research_collections SET updated=? WHERE id=?',(time.time(),collection_id))
     return self.json({'ok':True,'action':action})
    raise ValueError('Unsupported collection action')
   if path=='/api/conversations':
    with db() as c:cid=c.execute('INSERT INTO conversations(title,created) VALUES(?,?)',('New conversation',time.time())).lastrowid
    return self.json({'id':cid,'title':'New conversation'})
   cid=data.get('conversation',1)
   if type(cid) is not int or cid<1:raise ValueError('Invalid conversation')
   with db() as c:
    if not c.execute('SELECT 1 FROM conversations WHERE id=?',(cid,)).fetchone():return self.error('conversation_not_found','Conversation not found',404)
    if path=='/api/delete':
     if cid==1:
      c.execute('DELETE FROM chat_messages WHERE conversation=1')
      c.execute('UPDATE conversations SET title=? WHERE id=1',('New conversation',))
     else:c.execute('DELETE FROM conversations WHERE id=?',(cid,))
     return self.json({'ok':True})
   if path=='/api/conversations/pin':
    pinned=data.get('pinned')
    if type(pinned) is not bool:raise ValueError('Pinned must be true or false')
    with db() as c:
     c.execute('CREATE TABLE IF NOT EXISTS conversation_pins (conversation INTEGER PRIMARY KEY REFERENCES conversations(id) ON DELETE CASCADE)')
     if pinned:c.execute('INSERT OR IGNORE INTO conversation_pins VALUES(?)',(cid,))
     else:c.execute('DELETE FROM conversation_pins WHERE conversation=?',(cid,))
    return self.json({'ok':True,'pinned':pinned})
   if path=='/api/conversations/rename':
    title=data.get('title')
    if not isinstance(title,str) or not title.strip() or len(title.strip())>100:raise ValueError('Enter a title of 1 to 100 characters')
    with db() as c:c.execute('UPDATE conversations SET title=? WHERE id=?',(title.strip(),cid))
    return self.json({'ok':True,'id':cid,'title':title.strip()})
   q=data.get('q','')
   if not isinstance(q,str) or not q.strip() or len(q)>20000:raise ValueError('Enter a question of up to 20,000 characters')
   result=answer(q)
   with db() as c:
    c.executemany('INSERT INTO chat_messages(conversation,role,content,mode,sources,comparisons,created) VALUES(?,?,?,?,?,?,?)',[(cid,'user',q,None,None,None,time.time()),(cid,'assistant',result['answer'],result['mode'],json.dumps(result['sources']),json.dumps(result.get('possible_disagreements',[])),time.time())])
    c.execute("UPDATE conversations SET title=? WHERE id=? AND title='New conversation'",(q[:60],cid))
   self.json(result)
  except (ValueError,TypeError,json.JSONDecodeError) as e:self.error('invalid_request',str(e))
  except sqlite3.Error as e:
   self.log_error('Database operation failed: %s',e)
   self.error('database_error','A local database operation failed',500)
  except Exception as e:
   self.log_error('Request failed: %s',e)
   self.error('internal_error','The request could not be completed',500)
def valid_port(value):
 try: port=int(value)
 except ValueError: raise argparse.ArgumentTypeError('port must be an integer between 0 and 65535') from None
 if not 0<=port<=65535:raise argparse.ArgumentTypeError('port must be between 0 and 65535')
 return port

def main():
 p=argparse.ArgumentParser()
 p.add_argument('--port',type=valid_port,default=CONFIG.port,help='local HTTP port (0 selects an available port)')
 args=p.parse_args()
 log_handler=logging.StreamHandler(sys.stderr)
 log_handler.setFormatter(JsonLogFormatter())
 logging.basicConfig(level=getattr(logging,CONFIG.log_level),handlers=[log_handler],force=True)
 with db():pass
 with BoundedThreadingHTTPServer(('127.0.0.1',args.port),Handler,CONFIG.max_concurrent_requests) as server:
  server.daemon_threads=False
  print('Open http://127.0.0.1:'+str(server.server_port),flush=True)
  try:server.serve_forever()
  except KeyboardInterrupt:logging.info('Shutdown requested; closing server and waiting for active requests')
  finally:server.server_close()

if __name__=='__main__':main()
