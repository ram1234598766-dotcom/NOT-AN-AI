"""Bounded offline literal find-and-replace preview."""
def handle(q):
 if not q.casefold().startswith('/replace '): return None
 parts=q[9:].split('\n',2)
 if len(parts)!=3: raise ValueError('Use /replace, then old text, new text, and document on separate lines')
 old,new,doc=parts
 if not old: raise ValueError('Search text cannot be empty')
 if len(q)>19000: raise ValueError('Replacement input exceeds 19,000 characters')
 count=doc.count(old)
 if not count: return {'answer':'No matches found. Document unchanged.','sources':[],'mode':'offline replace'}
 result=doc.replace(old,new)
 if len(result)>19000: raise ValueError('Replacement output exceeds 19,000 characters')
 return {'answer':f'{count} replacement(s):\n\n'+result,'sources':[],'mode':'offline replace'}
