import re,math
from engine import terms
def init(c):
 c.execute('CREATE TABLE IF NOT EXISTS knowledge(id INTEGER PRIMARY KEY,title TEXT UNIQUE NOT NULL,body TEXT NOT NULL)')
def handle(c,q):
 init(c)
 if q.split('\n',1)[0].casefold().startswith('/learn '):
  title,sep,body=q[7:].partition('\n')
  if not sep or not title.strip() or not body.strip() or len(title.strip())>100:raise ValueError('Use /learn title followed by a newline and text')
  if len(body)>18000:raise ValueError('Document exceeds 18,000 characters')
  if not c.execute('SELECT 1 FROM knowledge WHERE title=?',(title.strip(),)).fetchone() and c.execute('SELECT count(*) FROM knowledge').fetchone()[0]>=100:raise ValueError('Knowledge base is full (100 documents)')
  c.execute('INSERT INTO knowledge(title,body) VALUES(?,?) ON CONFLICT(title) DO UPDATE SET body=excluded.body',(title.strip(),body.strip()))
  return {'answer':'Saved locally: '+title.strip(),'sources':[],'mode':'local knowledge'}
 if q.casefold()=='/knowledge':
  rows=c.execute('SELECT title FROM knowledge ORDER BY title').fetchall()
  return {'answer':'Saved documents:\n'+'\n'.join(x[0] for x in rows) if rows else 'No documents saved.','sources':[],'mode':'local knowledge'}
 if q.casefold().startswith('/forget '):
  title=q[8:].strip()
  n=c.execute('DELETE FROM knowledge WHERE title=?',(title,)).rowcount
  return {'answer':'Deleted: '+title if n else 'Document not found.','sources':[],'mode':'local knowledge'}
 query=q[6:].strip() if q.casefold().startswith('/find ') else q
 if q.startswith('/find ') and not query:raise ValueError('Enter search terms')
 words=terms(query); matches=[]
 documents=c.execute('SELECT title,body FROM knowledge ORDER BY title').fetchall()
 passages=[]
 for title,body in documents:
  for line in re.split(r'\\n+|(?<=[.!?])\\s+',body):
   if line.strip():passages.append((title,line,terms(line)))
 frequencies={word:sum(word in tokens for _,_,tokens in passages) for word in words}
 for title,line,tokens in passages:
  overlap=words & tokens
  score=sum(math.log((len(passages)+1)/(frequencies[word]+1))+1 for word in overlap)/math.sqrt(max(1,len(tokens)))
  if score:matches.append((score,title,line))
 if matches:
  matches.sort(key=lambda x:(-x[0],x[1],x[2])); best=matches[:5]
  return {'answer':'Local document matches:\\n'+'\\n'.join(t+': '+line for _,t,line in best),'sources':[{'title':t,'text':line,'url':''} for _,t,line in best],'mode':'local knowledge'}
 if q.startswith('/find '):return {'answer':'No local document matches.','sources':[],'mode':'local knowledge'}
 return None
