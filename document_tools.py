"""Deterministic analysis of user-provided documents."""
import math
import re
from collections import Counter

STOP = set('the a an and or of to in is are was were for on with as by at from this that it be'.split())

def terms(text):
    return [x for x in re.findall(r"[a-z0-9]+",text.lower()) if x not in STOP]

def sentences(text):
    return [x.strip() for x in re.split(r'(?<=[.!?])\s+|\n+',text) if x.strip()]

def ranked(text, query, limit=5):
    if not text.strip() or len(text)>50000:
        raise ValueError('Enter a document of 1 to 50000 characters')
    words = set(terms(query))
    if not words:
        raise ValueError('Enter a meaningful search query')
    parts=sentences(text)
    tokenized=[terms(s) for s in parts]
    df=Counter(w for tokens in tokenized for w in set(tokens))
    scored=[]
    for i,tokens in enumerate(tokenized):
        hits=words.intersection(tokens)
        if hits:
            score=sum(math.log(1+len(parts)/df[w]) for w in hits)
            scored.append((score,i,parts[i]))
    return sorted(scored,key=lambda x:(-x[0],x[1]))[:limit]

def extract(text, query, limit=5):
    return [s for _,_,s in sorted(ranked(text,query,limit),key=lambda x:x[1])]

def compare(left,right):
    if not left.strip() or not right.strip() or len(left)+len(right)>50000:
        raise ValueError('Enter two documents totaling up to 50000 characters')
    a,b=set(terms(left)),set(terms(right))
    union=a|b
    return {'shared':sorted(a&b), 'left_only':sorted(a-b),
            'right_only':sorted(b-a), 'similarity':len(a&b)/len(union) if union else 0}

def handle(command):
    for prefix in ('/extract ', '/evidence '):
        if command.lower().startswith(prefix):
            parts=command[len(prefix):].split('\n',1)
            if len(parts)!=2:raise ValueError('Use '+prefix.strip()+' QUERY followed by a newline and document text')
            if prefix=='/evidence ':
                matches=ranked(parts[1],parts[0])
                answer='\n\n'.join('[Sentence {}] {}'.format(i+1,s) for _,i,s in matches)
                mode='Local evidence ranking'
            else:
                answer='\n\n'.join(extract(parts[1],parts[0]))
                mode='Local document extraction'
            return {'answer':answer or 'No matching passage found.','sources':[], 'mode':mode}
    if command.lower().startswith('/compare '):
        parts=command[9:].split('\n---\n',1)
        if len(parts)!=2:raise ValueError('Separate two documents with a line containing ---')
        result=compare(*parts)
        lines=['Vocabulary overlap: {:.1%}'.format(result['similarity'])]
        for key,label in [('shared','Shared terms'),('left_only','First document only'),('right_only','Second document only')]:
            lines.append(label+': '+', '.join(result[key][:40]))
        return {'answer':'\n'.join(lines),'sources':[], 'mode':'Local document comparison'}
    return None
