"""Local, profile-scoped credentials; no state.json or cloud storage."""
import hashlib, json
from urllib.parse import urlsplit

def secure_origin(url):
    try:
        p = urlsplit(url)
        if p.scheme != 'https' or not p.hostname or p.username is not None or p.password is not None: return None
        host = p.hostname.encode('idna').decode('ascii').lower()
        if ':' in host: host = '[' + host + ']'
        port = p.port
        return 'https://' + host + (':' + str(port) if port not in (None, 443) else '')
    except (ValueError, UnicodeError): return None

def credential_id(profile, origin):
    if secure_origin(origin) != origin: raise ValueError('An HTTPS origin is required.')
    return 'web-password:' + hashlib.sha256((str(profile.resolve())+'\0'+origin).encode()).hexdigest()

def read_accounts(vault, key):
    raw = vault('lookup', key)
    if not raw: return []
    data = json.loads(raw)
    rows = data.get('accounts') if isinstance(data,dict) and 'accounts' in data else [data]
    if not isinstance(rows,list) or not rows or len(rows)>100: raise ValueError('Invalid credential record.')
    if any(not isinstance(r,dict) or not isinstance(r.get('username'),str) or not isinstance(r.get('password'),str) or not r['password'] for r in rows): raise ValueError('Invalid credential record.')
    if len({r['username'] for r in rows})!=len(rows): raise ValueError('Duplicate credential record.')
    return rows

def read_credential(vault,key):
    rows=read_accounts(vault,key)
    return rows[0] if rows else None

def write_credential(vault,key,username,password):
    if not password: raise ValueError('Password cannot be empty.')
    rows=read_accounts(vault,key)
    rows=[r for r in rows if r['username']!=username]+[{'username':username,'password':password}]
    if len(rows)>100:raise ValueError('Too many accounts for this website.')
    vault('store',key,json.dumps({'accounts':rows},ensure_ascii=True))

def delete_account(vault,key,username):
    rows=[r for r in read_accounts(vault,key) if r['username']!=username]
    if rows:vault('store',key,json.dumps({'accounts':rows},ensure_ascii=True))
    else:vault('clear',key)
    return bool(rows)

def fill_script(origin, username, password):
    # Run only in the main frame, on an explicitly selected HTTPS origin.
    # Never submit, never fill hidden/disabled fields or cross-origin forms.
    args = json.dumps([origin, username, password], ensure_ascii=True)
    return '''(([origin,user,pass])=>{
      if(location.origin!==origin || window!==window.top)return false;
      const visible=e=>!e.disabled&&!e.readOnly&&e.getClientRects().length>0&&getComputedStyle(e).visibility==='visible'&&getComputedStyle(e).opacity!=='0';
      const fields=[...document.querySelectorAll('input[type=password]')].filter(e=>visible(e)&&e.autocomplete!=='new-password');
      if(fields.length!==1)return false;
      const p=fields[0], form=p.form;
      if(!form || new URL(form.action||location.href,location.href).origin!==origin)return false;
      if([...form.querySelectorAll('[formaction]')].some(e=>new URL(e.getAttribute('formaction'),location.href).origin!==origin))return false;
      const users=[...form.elements].filter(e=>e instanceof HTMLInputElement&&['text','email','tel'].includes(e.type)&&visible(e));
      const u=users.find(e=>e.autocomplete==='username')||(users.length===1?users[0]:null);
      if(user&&!u)return false;
      const set=(e,v)=>{Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,v);e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));};
      if(u)set(u,user);set(p,pass);return true;
    })('''+args+''')'''
