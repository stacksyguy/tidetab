"""Backward-compatible bookmark folders stored as slash-delimited paths."""
from html.parser import HTMLParser
from html import escape
from urllib.parse import urlsplit

def safe_url(u):
    try:return isinstance(u,str) and urlsplit(u).scheme.lower() in ('http','https') and bool(urlsplit(u).hostname)
    except ValueError:return False

def manual_url(value):
    value=value.strip()
    if not value or any(c.isspace() or ord(c)<32 for c in value):return ''
    if '://' not in value:
        # Bare hostnames (including localhost and host:port) are convenient.
        # Reject explicit non-web schemes rather than turning them into hosts.
        if ':' in value.split('/')[0] and not value.split('/')[0].rsplit(':',1)[-1].isdigit():return ''
        value='https://'+value
    try:
        parts=urlsplit(value)
        if not safe_url(value) or parts.username is not None or parts.password is not None:return ''
        parts.port
    except ValueError:return ''
    return value

def folder_name(s):return s.strip().replace('/','／')[:100]
def path_parts(path):return [p for p in path.split('/') if p] if isinstance(path,str) else []
def prefixes(path):
    parts=path_parts(path); return ['/'.join(parts[:i]) for i in range(1,len(parts)+1)]
def migrate(state):
    folders=state.get('bookmark_folders',[]); folders=folders if isinstance(folders,list) else []
    if state.get('bookmark_tree_version')!=1:
        folders=[folder_name(f) for f in folders if isinstance(f,str) and f not in ('Unfiled','All bookmarks')]
        for b in state['bookmarks']:
            f=b.get('folder',''); b['folder']=folder_name(f) if isinstance(f,str) and f!='Unfiled' else ''
    else:
        for b in state['bookmarks']:
            if not isinstance(b.get('folder'),str):b['folder']=''
    state['bookmark_folders']=sorted({p for f in folders+[b.get('folder','') for b in state['bookmarks']] if isinstance(f,str) for p in prefixes(f)})
    state['bookmark_tree_version']=1

def move_folder(state,src,dst):
    if not src or not dst or dst==src or dst.startswith(src+'/') or dst in state['bookmark_folders']:return False
    if any(len(dst+p[len(src):])>2048 or (dst+p[len(src):]).count('/')>=32 for p in state['bookmark_folders'] if p==src or p.startswith(src+'/')):return False
    def rename(p):return dst+p[len(src):] if p==src or p.startswith(src+'/') else p
    state['bookmark_folders']=[rename(p) for p in state['bookmark_folders']]
    for b in state['bookmarks']:b['folder']=rename(b.get('folder',''))
    migrate(state);return True

class NetscapeParser(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True); self.stack=[]; self.pending=None; self.capture=None; self.text=[]; self.href=''; self.folders=set(); self.bookmarks=[]
    def handle_starttag(self,tag,attrs):
        if tag=='h3':self.capture='h3'; self.text=[]
        elif tag=='a':self.capture='a'; self.text=[]; self.href=dict(attrs).get('href','')
        elif tag=='dl':
            self.stack.append(self.pending or ''); self.pending=None
    def handle_data(self,data):
        if self.capture:self.text.append(data)
    def handle_endtag(self,tag):
        if tag=='dl':
            if self.stack:self.stack.pop()
        elif tag==self.capture:
            text=''.join(self.text).strip(); parent='/'.join(x for x in self.stack if x)
            if tag=='h3':
                self.pending=folder_name(text) or 'Folder'; self.folders.add('/'.join(filter(None,[parent,self.pending])))
            elif safe_url(self.href):self.bookmarks.append({'title':text or self.href,'url':self.href,'folder':parent})
            self.capture=None

def export_html(state):
    lines=['<!DOCTYPE NETSCAPE-Bookmark-file-1>','<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">','<TITLE>Bookmarks</TITLE>','<H1>Bookmarks</H1>']
    def branch(parent,indent):
        lines.append(indent+'<DL><p>')
        for b in state['bookmarks']:
            if b.get('folder','')==parent and safe_url(b['url']):lines.append(indent+'    <DT><A HREF="'+escape(b['url'],quote=True)+'">'+escape(b['title'])+'</A>')
        for f in state['bookmark_folders']:
            if f.rpartition('/')[0]==parent:
                lines.append(indent+'    <DT><H3>'+escape(f.rpartition('/')[2])+'</H3>'); branch(f,indent+'    ')
        lines.append(indent+'</DL><p>')
    branch('','');return '\n'.join(lines)+'\n'
