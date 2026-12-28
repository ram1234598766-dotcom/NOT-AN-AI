import argparse,json,logging,sqlite3,sys,time,urllib.parse,urllib.request
from config import load_config
from storage import open_database
from contracts import ToolRegistry
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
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
ROOT=Path(__file__).resolve().parent
CONFIG=load_config()
DB=CONFIG.database_path
def db():
 return open_database(DB,timeout=10)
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
 if force_plan:return plan_report(q)
 if force_web:return web_report(q)
 with db() as c:
  if force_research:result=None
  elif q.casefold().startswith(('/learn ','/forget ','/find ')) or q.casefold()=='/knowledge':result=knowledge_handle(c,q)
  else:result=export_handle(q) or document_handle(q) or diagnostics_handle(q) or diff_handle(q) or replace_handle(q) or text_handle(q) or respond(q) or knowledge_handle(c,q)
 if result is not None:return result
 if offline:return {'answer':'No local answer available. Rephrase or allow online research.','sources':[],'mode':'offline only'}
 try:
  sources,cached=research(q)
  report=research_report(sources)
  report['mode']='Wikipedia cache' if cached else 'Wikipedia research'
  return report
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
  route=path.path.replace('/api/v1/','/api/',1) if path.path.startswith('/api/v1/') else path.path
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
   with db() as c:rows=c.execute('SELECT id,title FROM conversations ORDER BY id DESC').fetchall()
   self.json([{'id':i,'title':t} for i,t in rows])
  elif route=='/api/search':
   q=urllib.parse.parse_qs(path.query).get('q',[''])[0]
   try:
    with db() as c: results=search_history(c,q)
   except ValueError as e:return self.error('invalid_request',str(e))
   return self.json(results)
  elif route=='/api/history':
   try:cid=int(urllib.parse.parse_qs(path.query).get('conversation',['1'])[0])
   except ValueError:return self.error('invalid_conversation','Invalid conversation')
   with db() as c:
    if not c.execute('SELECT 1 FROM conversations WHERE id=?',(cid,)).fetchone():return self.error('conversation_not_found','Conversation not found',404)
    rows=c.execute('SELECT role,content,mode,sources FROM chat_messages WHERE conversation=? ORDER BY id',(cid,)).fetchall()
   self.json([{'role':r,'content':t,'mode':m,'sources':json.loads(s or '[]')} for r,t,m,s in rows])
  else:self.error('not_found','Not found',404)
 def do_POST(self):
  path=urllib.parse.urlsplit(self.path).path
  if path.startswith('/api/v1/'):
   path='/api/'+path[len('/api/v1/'):]
  if path not in ('/api/ask','/api/conversations','/api/delete','/api/update/apply'):return self.error('not_found','Not found',404)
  if self.headers.get('Origin') not in (None,'http://'+self.headers.get('Host','')):return self.error('origin_rejected','Origin rejected',403)
  try:
   if self.headers.get('Transfer-Encoding'):
    return self.error('unsupported_transfer_encoding','Transfer-Encoding is not supported',400)
   raw_length=self.headers.get('Content-Length')
   try:n=int(raw_length or '0')
   except ValueError:return self.error('invalid_content_length','Invalid Content-Length',400)
   if n<=0:return self.error('invalid_request','Request body is required',400)
   if n>CONFIG.request_max_bytes:return self.error('request_too_large',f'Request body exceeds {CONFIG.request_max_bytes:,} bytes',413)
   raw=self.rfile.read(n)
   if len(raw)!=n:return self.error('incomplete_request','Request body was incomplete',400)
   try:data=json.loads(raw)
   except json.JSONDecodeError:return self.error('invalid_json','Request body must contain valid JSON',400)
   if not isinstance(data,dict):raise ValueError('Expected a JSON object')
   if path=='/api/update/apply':
    if self.headers.get('Origin')!='http://'+self.headers.get('Host',''):return self.error('browser_origin_required','Browser origin required',403)
    result=update_api.apply(data.get('sha'))
    return self.json(result,200 if result['ok'] else 409)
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
   q=data.get('q','')
   if not isinstance(q,str) or not q.strip() or len(q)>20000:raise ValueError('Enter a question of up to 20,000 characters')
   result=answer(q)
   with db() as c:
    c.executemany('INSERT INTO chat_messages(conversation,role,content,mode,sources,created) VALUES(?,?,?,?,?,?)',[(cid,'user',q,None,None,time.time()),(cid,'assistant',result['answer'],result['mode'],json.dumps(result['sources']),time.time())])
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
 with ThreadingHTTPServer(('127.0.0.1',args.port),Handler) as server:
  server.daemon_threads=False
  print('Open http://127.0.0.1:'+str(server.server_port),flush=True)
  try:server.serve_forever()
  except KeyboardInterrupt:logging.info('Shutdown requested; closing server and waiting for active requests')
  finally:server.server_close()

if __name__=='__main__':main()
