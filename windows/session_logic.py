"""Pure helpers for homepage suggestions and session recovery."""
from suggestion_logic import merge_suggestions

def valid_home_state(value):
    return (isinstance(value,dict) and value.get('focused') is True and isinstance(value.get('id'),str)
            and len(value['id'])<=100 and type(value.get('revision')) is int
            and isinstance(value.get('query'),str) and 0<len(value['query'].strip())<=512)

def suggestion_rows(remote,local):
    return [{'text':text,'search':text in remote} for text in merge_suggestions(remote,local)]

def saved_url(current,requested,previous=''):
    # During first navigation Qt may not have committed a URL yet.
    return current or requested or previous or ''

def active_view(views,index):
    if not views:return None
    if type(index) is not int:index=0
    return views[max(0,min(index,len(views)-1))]

def closed_entry(url,title,index,pinned=False,group_id=None,group=None):
    if not isinstance(url,str) or not url.startswith(('http://','https://')):return None
    result={'url':url,'title':title or url,'index':max(0,index),'pinned':bool(pinned)}
    if not pinned and isinstance(group_id,str) and isinstance(group,dict):result.update(group_id=group_id,group=dict(group))
    return result

def push_closed(entries,entry,limit=30):
    return (entries+[entry])[-limit:] if entry is not None else list(entries)
