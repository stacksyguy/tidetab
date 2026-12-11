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

def read_credential(vault, key):
    raw = vault('lookup', key)
    if not raw: return None
    entry = json.loads(raw)
    if not isinstance(entry, dict) or not isinstance(entry.get('username'), str) or not isinstance(entry.get('password'), str): raise ValueError('Invalid credential record.')
    return entry

def write_credential(vault, key, username, password):
    if not password: raise ValueError('Password cannot be empty.')
    vault('store', key, json.dumps({'username':username,'password':password}, ensure_ascii=True))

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
