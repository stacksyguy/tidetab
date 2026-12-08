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
