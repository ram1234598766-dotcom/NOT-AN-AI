"""Bounded offline line comparison."""
import difflib

def handle(q):
 if not q.casefold().startswith('/diff '): return None
 parts=q[6:].split('\n---\n')
 if len(parts)!=2: raise ValueError('Use /diff followed by two texts separated by a line containing ---')
 before,after=parts
 if not before.strip() or not after.strip(): raise ValueError('Both texts are required')
 if len(before)+len(after)>18000: raise ValueError('Comparison is limited to 18,000 characters')
 a,b=before.splitlines(),after.splitlines()
 if max(len(a),len(b))>300: raise ValueError('Comparison is limited to 300 lines per text')
 diff=list(difflib.unified_diff(a,b,fromfile='Before',tofile='After',lineterm='',n=2))
 if not diff: answer='No line changes found.'
 else:
  answer='\n'.join(diff[:250])
  if len(diff)>250: answer+='\n[Diff truncated after 250 lines]'
 return {'answer':answer,'sources':[],'mode':'offline diff'}
