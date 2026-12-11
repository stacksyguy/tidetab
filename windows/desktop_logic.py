"""Pure policy helpers for desktop tools."""
import re
from urllib.parse import urlsplit

def page_ranges(text):
    text=text.strip()
    if not text: return []
    result=[]
    for part in text.split(','):
        m=re.fullmatch(r'\s*([1-9]\d{0,4})(?:\s*-\s*([1-9]\d{0,4}))?\s*',part)
        if not m: raise ValueError('Use page numbers or ranges, e.g. 1-3, 5.')
        a=int(m[1]); b=int(m[2] or a)
        if b<a: raise ValueError('Page range must be increasing.')
        result.append((a,b))
    return result

def temporary_download(popup, committed, pinned, grouped, save_page, state):
    return popup and not any((committed,pinned,grouped,save_page)) and state in ('DownloadInProgress','DownloadCompleted')

def google_landing(url):
    u=urlsplit(url)
    return u.scheme=='https' and u.netloc=='www.google.com' and u.path in ('','/')

def google_session_cookie(name, domain, removed=False):
    return not removed and name in (b'SID',b'__Secure-1PSID',b'__Secure-3PSID') and domain.lower().lstrip('.')=='google.com'

def restored_mode(browser_fullscreen, website_fullscreen):
    return bool(browser_fullscreen or website_fullscreen)
