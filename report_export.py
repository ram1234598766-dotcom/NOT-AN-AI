"""Export existing research text without fetching remote resources."""
import html
import re

def safe_filename(name):
    name=re.sub(r'[^A-Za-z0-9._-]+','-',name.strip()).strip('.-')
    return (name[:80] or 'research')+'.html'

def render(title, body):
    if not title.strip() or not body.strip():
        raise ValueError('Provide a title and report text')
    if len(title)>200 or len(body)>100000:
        raise ValueError('Report is too large')
    t=html.escape(title)
    paragraphs=''.join('<p>'+html.escape(p).replace('\n','<br>')+'</p>' for p in re.split(r'\n\s*\n',body))
    return '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>'+t+'</title><main><h1>'+t+'</h1>'+paragraphs+'</main></html>'

def handle(command):
    if not command.lower().startswith('/export '):
        return None
    parts=command[8:].split('\n',1)
    if len(parts)!=2:
        raise ValueError('Use /export TITLE followed by a newline and report text')
    title,body=parts
    return {'answer':render(title,body),'filename':safe_filename(title),'sources':[],'mode':'HTML export'}
