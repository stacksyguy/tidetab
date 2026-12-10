"""Pure helpers for Chrome-style tab search and bookmark-all-tabs."""
from bookmark_model import safe_url, folder_name
from urllib.parse import urlsplit

def matching_tabs(rows, query):
    terms=query.casefold().split()
    return [row for row in rows if all(term in ' '.join(str(x) for x in row[1:]).casefold() for term in terms)]

def bookmark_batch(rows, name, existing_folders):
    name=folder_name(name)
    if not name or name in ('Unfiled','All bookmarks'):
        raise ValueError('Enter a valid folder name.')
    if name in existing_folders:
        raise ValueError('A folder with that name already exists.')
    entries=[]; seen=set()
    for title,url in rows:
        if not safe_url(url) or url in seen: continue
        parts=urlsplit(url)
        if parts.username is not None or parts.password is not None: continue
        seen.add(url); entries.append({'title':title or url,'url':url,'folder':name})
    if not entries: raise ValueError('There are no web pages to bookmark.')
    return name,entries


def navigation_target(visible, current, step=1, position=None):
    """Choose a visible, non-closing tab in strip order; position 9 means last."""
    if not visible: return None
    if position is not None:
        if position == 9: return visible[-1]
        return visible[position-1] if 1 <= position <= min(8,len(visible)) else None
    if current not in visible: return visible[0] if step > 0 else visible[-1]
    return visible[(visible.index(current)+step)%len(visible)]

class FindRequests:
    """Reject callbacks from superseded searches or closed find sessions."""
    def __init__(self): self.generation=0
    def next(self):
        self.generation+=1
        return self.generation
    def accepts(self, token): return token==self.generation
