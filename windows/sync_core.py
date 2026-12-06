"""Cloud synchronization protocol. No Qt dependency; optimistic revision checks."""
import json,hashlib,uuid,math
from urllib.request import Request,urlopen
from urllib.parse import urlencode,urlsplit
from urllib.error import HTTPError
from bookmark_model import safe_url,prefixes
MAX_BYTES=4_000_000
SHARED=('bookmarks','drift','preferences','history')
PREF_DEFAULTS={'theme':'System','animations':True,'website_theme':'Follow browser','reading_font':False,'reading_spacing':True,'reading_family':'OpenDyslexic','interface_font':'System default','interface_size':13,'letter_spacing':3,'word_spacing':8,'line_spacing':165,'home_dashboard':True,'home_background':'Ocean','home_links':'Google | https://google.com\nYouTube | https://youtube.com\nGitHub | https://github.com\nGmail | https://mail.google.com','home_clock':False,'home_recent':False,'bookmark_bar':False,'engine':'DuckDuckGo','custom':'https://duckduckgo.com/?q={query}','custom_home':'','minutes':1440,'auto_archive':True,'protect_saved':True,'block':True,'explore':False,'restore_tabs':True}
ENUMS={'theme':('System','Light','Dark','Seafoam','Warm Sand','Dark Slate'),'website_theme':('Follow browser','Always dark','Original website'),'home_background':('Ocean','Plain','Sunset','Custom'),'engine':('DuckDuckGo','Google','Brave','Bing','Custom')}
BOUNDS={'interface_size':(11,20),'letter_spacing':(0,20),'word_spacing':(0,40),'line_spacing':(100,250),'minutes':(1,10080)}
def encoded(v):return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')
def digest(v):return hashlib.sha256(encoded(v)).hexdigest()
def valid_url(u):
    if not safe_url(u) or len(u)>16384:return False
    try:return not (urlsplit(u).username or urlsplit(u).password)
    except ValueError:return False

def entries(rows,kind):
    if not isinstance(rows,list):raise ValueError('Invalid page list')
    out=[]
    for r in rows:
        if not isinstance(r,dict) or not valid_url(r.get('url')) or not isinstance(r.get('title'),str):continue
        item={'url':r['url'],'title':r['title'][:4096]}
        if kind=='bookmarks':item['folder']=r.get('folder','') if isinstance(r.get('folder',''),str) else ''
        if kind=='history':
            t=r.get('time',0); item['time']=t if type(t) in (int,float) and math.isfinite(t) else 0
        if kind=='drift' and isinstance(r.get('group_id'),str) and isinstance(r.get('group'),dict):
            g=r['group']; color=g.get('color'); name=g.get('name');
            if isinstance(name,str) and isinstance(color,str):item.update(group_id=r['group_id'][:100],group={'name':name[:60],'color':color[:16],'collapsed':g.get('collapsed') is True})
        out.append(item)
    return out

def prefs(s):
    out={}
    for k,d in PREF_DEFAULTS.items():
        v=s.get(k,d)
        if type(v) is not type(d):v=d
        if k in ENUMS and v not in ENUMS[k]:v=d
        if k in BOUNDS:v=max(BOUNDS[k][0],min(BOUNDS[k][1],v))
        if isinstance(v,str) and len(v)>20000:v=d
        if k=='custom' and ('{query}' not in v or not valid_url(v.replace('{query}','test')) or not v.startswith('https://')):v=d
        if k=='custom_home' and v and (not valid_url(v) or not v.startswith('https://')):v=d
        if k=='home_links':
            lines=[]
            for line in v.splitlines()[:24]:
                name,sep,u=line.partition('|'); u=u.strip()
                if sep and name.strip() and valid_url(u):lines.append(name.strip()[:50]+' | '+u)
            v='\n'.join(lines)
        out[k]=v
    return out

def shared_snapshot(state,kind):
    if kind=='bookmarks':
        rows=entries(state.get('bookmarks',[]),kind); fs=state.get('bookmark_folders',[])
        return {'items':rows,'folders':sorted({p for f in (fs if isinstance(fs,list) else [])+[b['folder'] for b in rows] if isinstance(f,str) and len(f)<=2048 and len(prefixes(f))<=32 for p in prefixes(f)})}
    if kind=='preferences':return prefs(state)
    return {'items':entries(state.get(kind,[]),kind)}

def normalize(kind,data):
    if not isinstance(data,dict) or len(encoded(data))>MAX_BYTES:raise ValueError('Invalid or oversized cloud collection')
    if kind=='bookmarks':
        if not isinstance(data.get('items'),list) or not isinstance(data.get('folders'),list):raise ValueError('Invalid bookmarks')
        result=shared_snapshot({'bookmarks':data['items'],'bookmark_folders':data['folders']},kind)
    elif kind=='preferences':result=prefs(data)
    elif kind in ('history','drift'):result={'items':entries(data.get('items'),kind)}
    else:return data
    # Only accept the exact data schema emitted by this client. Do not silently drop remote content.
    if digest(result)!=digest(data):raise ValueError('Unsupported cloud collection format: '+kind)
    return result

def choose(local,remote,baseline,force=None):
    """Decision for a single shared collection. Force is bound to both exact snapshots."""
    lh=digest(local); rh=digest(remote) if remote is not None else None
    if lh==rh:return 'same'
    if force and force.get('local')==lh and force.get('remote')==rh and force.get('choice') in ('push','pull') and (force['choice']!='pull' or remote is not None):return force['choice']
    if remote is None:return 'push' if baseline is None else 'conflict'
    if baseline is not None and lh==baseline:return 'pull'
    if baseline is not None and rh==baseline:return 'push'
    # On first contact, do not overwrite either device, even if one looks empty.
    return 'conflict'

class API:
    def __init__(self,url,key,token,uid):self.url=url+'/rest/v1/tidetab_sync';self.key=key;self.token=token;self.uid=str(uuid.UUID(uid))
    def request(self,method,params,body=None):
        payload=encoded(body) if body is not None else None
        req=Request(self.url+'?'+urlencode(params),data=payload,headers={'apikey':self.key,'Authorization':'Bearer '+self.token,'Content-Type':'application/json','Prefer':'return=representation'},method=method)
        try:
            with urlopen(req,timeout=15) as r:
                raw=r.read(16_000_001)
                if len(raw)>16_000_000:raise RuntimeError('Cloud response too large')
                return json.loads(raw or b'[]')
        except HTTPError as e:raise RuntimeError(f'Cloud sync HTTP {e.code}') from None
    def fetch(self,kind):
        rows=self.request('GET',{'user_id':'eq.'+self.uid,'collection':'eq.'+kind,'select':'collection,data,revision','limit':'1'})
        return rows[0] if rows else None
    def devices(self):
        return self.request('GET',{'user_id':'eq.'+self.uid,'collection':'like.device_*','select':'collection,data,updated_at','order':'updated_at.desc','limit':'30'})
    def write(self,kind,data,row):
        if len(encoded(data))>MAX_BYTES:raise ValueError('Collection exceeds 4 MB')
        if row is None:
            return self.request('POST',{}, {'user_id':self.uid,'collection':kind,'data':data})
        return self.request('PATCH',{'user_id':'eq.'+self.uid,'collection':'eq.'+kind,'revision':'eq.'+str(row['revision'])},{'data':data})

def exchange(api,snapshots,baselines,forces):
    results={}
    for kind,local in snapshots.items():
        try:
            if len(encoded(local))>MAX_BYTES:raise ValueError('Collection exceeds 4 MB')
            row=api.fetch(kind); remote=row['data'] if row else None
            if remote is not None and kind in SHARED:remote=normalize(kind,remote)
            action=choose(local,remote,baselines.get(kind),forces.get(kind))
            if kind.startswith('device_'):action='same' if remote==local else 'push'
            if action=='push':
                written=api.write(kind,local,row)
                if not written:raise RuntimeError('Cloud changed during sync; retry')
                results[kind]={'action':'same','hash':digest(local),'local':digest(local)}
            elif action=='same':results[kind]={'action':'same','hash':digest(local),'local':digest(local)}
            elif action=='pull':results[kind]={'action':'pull','data':remote,'hash':digest(remote),'local':digest(local)}
            else:results[kind]={'action':'conflict','local':digest(local),'remote':digest(remote) if remote is not None else None}
        except (ValueError,RuntimeError,OSError,KeyError,TypeError) as e:results[kind]={'action':'error','message':str(e)}
    return results
