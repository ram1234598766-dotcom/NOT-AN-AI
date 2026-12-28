"""Deterministic research planning and evidence assembly."""
import re
from urllib.parse import urlsplit
from web_search import search

def plan(query):
    query = ' '.join(query.split()).strip(' ?')
    if not query or len(query)>300:
        raise ValueError('Enter a research topic of up to 300 characters')
    # Split only explicit independent questions, not ordinary conjunctions.
    parts = re.split(r'\s*;\s*|\s+and also\s+', query, flags=re.I)
    parts = [p for p in parts if p]
    if len(parts)>4:
        raise ValueError('Please provide at most four research topics')
    return parts

def domain(url):
    return (urlsplit(url).hostname or '').lower().removeprefix('www.')

def investigate(query, search_fn=None):
    search_fn = search_fn or search
    tasks = plan(query)
    evidence, failures, seen = [], [], set()
    for task in tasks:
        results, errors = search_fn(task)
        failures.extend(errors)
        for item in results[:5]:
            if item['url'] not in seen:
                seen.add(item['url'])
                evidence.append({**item, 'task':task})
    return tasks, evidence, failures

def report(query, search_fn=None):
    tasks, evidence, failures = investigate(query, search_fn)
    if not evidence:
        return {'answer':'No evidence retrieved. '+ '; '.join(failures),
                'sources':[], 'mode':'Research planner'}
    lines = ['Research plan:']
    lines.extend(str(i)+'. '+task for i,task in enumerate(tasks,1))
    lines.append('Retrieved evidence (search snippets; not independently verified):')
    for i,item in enumerate(evidence,1):
        lines.append(str(i)+'. ['+domain(item['url'])+'] '+item['title']+
                     '\n'+item['text']+'\n'+item['url'])
    if failures:
        lines.append('Provider limitations: '+ '; '.join(failures))
    lines.append('Conclusion: review the linked sources before relying on these findings.')
    return {'answer':'\n\n'.join(lines),'sources':evidence,'mode':'Research planner'}
