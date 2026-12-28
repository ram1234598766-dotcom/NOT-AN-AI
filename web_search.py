"""Explicit, bounded public web search. No API key is required for DuckDuckGo;
Google Programmable Search is optional and requires credentials.
"""
import html.parser
import json
import os
import re
import urllib.parse
import urllib.request

MAX_BYTES = 1000000
HEADERS = {'User-Agent': 'Mozilla/5.0 (compatible; NOT-AN-AI/13.0)'}

def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=10) as response:
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError('Search response too large')
        return raw.decode('utf-8', errors='replace')

def clean_url(url):
    if url.startswith('//'):
        url = 'https:' + url
    parsed = urllib.parse.urlsplit(url)
    if parsed.hostname in ('duckduckgo.com', 'html.duckduckgo.com') and parsed.path == '/l/' and 'uddg' in urllib.parse.parse_qs(parsed.query):
        url = urllib.parse.parse_qs(parsed.query)['uddg'][0]
        parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname:
        return ''
    return url

class Results(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.results = []
        self.current = None
        self.capture = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = a.get('class', '').split()
        if tag == 'a' and 'result__a' in classes:
            if self.current and self.current['url']:
                self.results.append(self.current)
            self.current = {'title':'', 'url':clean_url(a.get('href','')), 'text':''}
            self.capture = 'title'
        elif self.current and 'result__snippet' in classes:
            self.capture = 'text'

    def handle_data(self, data):
        if self.current and self.capture:
            self.current[self.capture] += data

    def handle_endtag(self, tag):
        if tag in ('a','div','span'):
            self.capture = None

    def finish(self):
        if self.current and self.current['url']:
            self.results.append(self.current)
            self.current = None
        return [{k:' '.join(v.split()) for k,v in r.items()} for r in self.results if r['title']]

def duckduckgo(query):
    parser = Results()
    parser.feed(fetch('https://html.duckduckgo.com/html/?' + urllib.parse.urlencode({'q':query})))
    return parser.finish()

def google(query):
    key, cx = os.environ.get('GOOGLE_SEARCH_API_KEY'), os.environ.get('GOOGLE_SEARCH_ENGINE_ID')
    if not key or not cx:
        raise ValueError('Google API credentials are not configured')
    url = 'https://www.googleapis.com/customsearch/v1?' + urllib.parse.urlencode({'key':key,'cx':cx,'q':query,'num':5})
    data = json.loads(fetch(url))
    return [{'title':x.get('title',''), 'url':clean_url(x.get('link','')), 'text':x.get('snippet','')} for x in data.get('items',[]) if clean_url(x.get('link',''))]

def search(query, providers=None):
    query = ' '.join(query.split())
    if not query or len(query)>300:
        raise ValueError('Enter a web search of 1 to 300 characters')
    providers = providers or ['duckduckgo']
    results, errors, seen = [], [], set()
    for name in providers:
        try:
            for item in {'duckduckgo':duckduckgo,'google':google}[name](query):
                url = item['url']
                if url not in seen:
                    seen.add(url)
                    results.append({**item,'provider':name})
        except (KeyError, ValueError, OSError) as exc:
            errors.append(name + ': ' + str(exc))
    return results[:8], errors

def report(query):
    query = ' '.join(query.split())
    if not query or len(query)>300:
        raise ValueError('Enter a web search of 1 to 300 characters')
    google_url = 'https://www.google.com/search?' + urllib.parse.urlencode({'q':query})
    link = {'title':'Open this search on Google','url':google_url,'text':'Opens Google in a new browser tab. Google has not been queried by this link yet.'}
    results, errors = search(query, ['duckduckgo'])
    if not results:
        detail = '; '.join(errors) if errors else 'No results returned.'
        return {'answer':'Automatic search unavailable: '+detail+'\\nOpen the Google search link below to search manually.','sources':[link],'mode':'Web search'}
    lines = ['Search results for: '+query, 'These are search snippets, not independently verified facts. Use the Google link to open the same search in your browser.']
    for i, item in enumerate(results,1):
        lines.append(str(i)+'. '+item['title']+'\\n'+item['text']+'\\n'+item['url'])
    return {'answer':'\\n\\n'.join(lines),'sources':[link]+results,'mode':'Web search'}
