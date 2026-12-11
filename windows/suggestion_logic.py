"""Privacy-aware search completion helpers; no browser dependencies."""
import json, re
from urllib.parse import quote_plus, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, HTTPSHandler
from secure_http import verified_context

ENDPOINTS = {
    'Google': 'https://suggestqueries.google.com/complete/search?client=firefox&ie=UTF-8&q=',
    'DuckDuckGo': 'https://duckduckgo.com/ac/?q=',
    'Bing': 'https://www.bing.com/osjson.aspx?query=',
    'Brave': 'https://search.brave.com/api/suggest?q=',
}

def remote_eligible(text, engine, enabled=True, private=False):
    q = text.strip()
    return (enabled and not private and engine in ENDPOINTS and 2 <= len(q) <= 160
            and not re.search(r'[:/@\\?#=&]|\b(?:localhost|password|token|secret)\b', q, re.I)
            and not re.search(r'\b[\w-]+\.[\w-]+\b', q)
            and not any(ord(c)<32 for c in q))

def parse_suggestions(raw):
    data = json.loads(raw)
    if not isinstance(data,list): return []
    if len(data)>1 and isinstance(data[1],list): data=data[1]
    out=[]; seen=set()
    for item in data:
        value=item.get('phrase') if isinstance(item,dict) else item
        if not isinstance(value,str): continue
        value=' '.join(value.split())
        if not value or len(value)>160 or value.casefold() in seen or value.lower().startswith(('http:','https:','file:','javascript:','about:')): continue
        seen.add(value.casefold()); out.append(value)
        if len(out)==8: break
    return out

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def fetch_suggestions(engine, text):
    if not remote_eligible(text,engine): return []
    url=ENDPOINTS[engine]+quote_plus(text.strip())
    with build_opener(NoRedirect(), HTTPSHandler(context=verified_context())).open(Request(url,headers={'User-Agent':'TideTab/0.52','Accept':'application/json'}),timeout=4) as response:
        raw=response.read(128*1024+1)
    if len(raw)>128*1024: return []
    return parse_suggestions(raw)

def local_suggestions(text, entries):
    q=text.strip().casefold(); result=[]
    if not q: return result
    for entry in entries:
        url=entry.get('url','')
        if url.startswith(('https://','http://')) and q in (entry.get('title','')+' '+url).casefold() and url not in result:
            result.append(url)
        if len(result)>=6: break
    return result

def merge_suggestions(remote,local):
    return list(dict.fromkeys(remote[:8]+local[:6]))[:12]
