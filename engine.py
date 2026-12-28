import ast, operator, re, math, unicodedata
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod,ast.Pow:operator.pow,ast.UAdd:operator.pos,ast.USub:operator.neg}
def calculate(expr):
 if len(expr)>200: raise ValueError('Expression too long')
 def visit(n,depth=0):
  if depth>20: raise ValueError('Expression too deep')
  if isinstance(n,ast.Expression): return visit(n.body,depth+1)
  if isinstance(n,ast.Constant) and type(n.value) in (int,float): return n.value
  if isinstance(n,ast.UnaryOp) and type(n.op) in OPS: return OPS[type(n.op)](visit(n.operand,depth+1))
  if isinstance(n,ast.BinOp) and type(n.op) in OPS:
   a,b=visit(n.left,depth+1),visit(n.right,depth+1)
   if isinstance(n.op,ast.Pow) and (abs(b)>100 or abs(a)>10**50): raise ValueError('Exponent too large')
   v=OPS[type(n.op)](a,b)
   if abs(v)>10**100: raise ValueError('Result too large')
   return v
  raise ValueError('Only arithmetic is supported')
 result=visit(ast.parse(expr,mode='eval'))
 if not math.isfinite(result): raise ValueError('Non-finite result')
 return result
STOP=set('what who when where why how is are was were the a an of in on for to and does do did tell me about explain'.split())
def normalize_text(text):
 if not isinstance(text,str): raise TypeError('Text must be a string')
 return ' '.join(unicodedata.normalize('NFKC',text).casefold().split())
def terms(s): return set(re.findall(r'[^\W_]+',normalize_text(s)))-STOP
def classify_local_intent(text):
 normalized=normalize_text(text).strip(' ?!.')
 if normalized in {'hello','hi','help','what can you do'}: return 'help'
 if re.fullmatch(r'(?:calculate\\s+|=\\s*)?[\\d\\s.+*/%()\\-]+',normalized) and any(c.isdigit() for c in normalized): return 'calculator'
 return None
def rank(q,pages):
 words=terms(q); out=[]
 for p in pages:
  for sentence in re.split(r'(?<=[.!?])\s+',p.get('extract','')):
   overlap=words & terms(sentence); title=words & terms(p.get('title','')); score=len(overlap)+.5*len(title)
   if score and sentence: out.append({'title':p['title'],'url':p.get('fullurl',''),'text':sentence,'score':score})
 return sorted(out,key=lambda x:-x['score'])[:8]
def respond(q):
 m=re.fullmatch(r'\s*(?:calculate\s+|=\s*)?([\d\s.+*/%()\-]+)\s*',q,re.I)
 if m and any(c.isdigit() for c in m[1]):
  try: return {'answer':str(calculate(m[1])),'sources':[],'mode':'local calculator'}
  except (ValueError,SyntaxError,ArithmeticError) as e: return {'answer':'Cannot calculate: '+str(e),'sources':[],'mode':'local calculator'}
 if q.casefold().strip(' ?!.') in {'hello','hi','help','what can you do'}:
  return {'answer':'I can calculate arithmetic locally and look up encyclopedia passages online. I do not use a pretrained model or generate original research answers.','sources':[],'mode':'local help'}
 return None
