"""Homepage completion: native network requests, no web-page network privileges."""
import json
import threading
import time
from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from suggestion_logic import remote_eligible, fetch_suggestions, local_suggestions
from session_logic import suggestion_rows, valid_home_state

HOME_CSS = '''<style>
.home-search-wrap{position:relative;max-width:590px;margin:30px auto;z-index:3}
.home-search-wrap form{margin:0;max-width:none}
#home-suggestions{position:absolute;top:calc(100% + 6px);left:0;right:0;background:#f4fafb;color:#183c46;border-radius:18px;padding:6px;box-shadow:0 12px 30px #0003;text-align:left;max-height:300px;overflow:auto}
#home-suggestions[hidden]{display:none}#home-suggestions button{width:100%;display:flex;align-items:center;gap:10px;border:0;border-radius:10px;background:transparent;color:inherit;padding:9px 12px;text-align:left;font:inherit;transform:none;box-shadow:none}
#home-suggestions button:hover,#home-suggestions button[aria-selected=true]{background:#dbecee;transform:none}
#home-suggestions .suggest-text{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}#home-suggestions .suggest-icon{opacity:.65;flex:none;font-size:16px}
@media(prefers-color-scheme:dark){#home-suggestions{background:#203d48;color:#e4f9f7}#home-suggestions button:hover,#home-suggestions button[aria-selected=true]{background:#31545f}}
</style>'''
HOME_JS = '''<script>
(()=>{
 const q=document.getElementById('q'), form=document.getElementById('search');
 const wrap=document.createElement('div');wrap.className='home-search-wrap';form.parentNode.insertBefore(wrap,form);wrap.appendChild(form);
 const list=document.createElement('div');list.id='home-suggestions';list.setAttribute('role','listbox');list.setAttribute('aria-label','Search suggestions');list.hidden=true;wrap.appendChild(list);
 q.setAttribute('role','combobox');q.setAttribute('aria-autocomplete','list');q.setAttribute('aria-controls',list.id);q.setAttribute('aria-expanded','false');q.setAttribute('autocomplete','off');
 const docId=String(Date.now())+'-'+String(Math.random());let revision=0, dismissed=false, rows=[], selected=-1;
 function highlight(i){selected=i;Array.from(list.children).forEach((el,j)=>el.setAttribute('aria-selected',String(j===i)));if(i>=0){q.setAttribute('aria-activedescendant',list.children[i].id);list.children[i].scrollIntoView({block:'nearest'});}else q.removeAttribute('aria-activedescendant');}
 function clear(){rows=[];list.replaceChildren();list.hidden=true;q.setAttribute('aria-expanded','false');highlight(-1);}
 function close(){dismissed=true;revision++;clear();}
 function choose(row){if(!row)return;q.value=row.text;close();if(row.search){location.href=engine.replace('{query}',encodeURIComponent(row.text));}else if(/^https?:\\/\\//i.test(row.text)){location.href=row.text;}}
 function state(){return {id:docId,revision,query:q.value,focused:document.activeElement===q&&document.hasFocus()&&!dismissed};}
 window.tidetabHomeSuggestionState=state;
 window.tidetabHomeSuggestionShow=(expected,values)=>{const s=state();if(!s.focused||s.id!==expected.id||s.revision!==expected.revision||s.query!==expected.query)return;clear();rows=Array.isArray(values)?values.slice(0,12):[];rows.forEach((row,i)=>{const b=document.createElement('button');b.type='button';b.id='home-suggestion-'+i;b.setAttribute('role','option');b.setAttribute('aria-selected','false');b.tabIndex=-1;const icon=document.createElement('span');icon.className='suggest-icon';icon.textContent=row.search?'⌕':'↗';icon.setAttribute('aria-hidden','true');const label=document.createElement('span');label.className='suggest-text';label.textContent=row.text;b.append(icon,label);b.addEventListener('mousedown',e=>e.preventDefault());b.addEventListener('click',()=>choose(row));list.appendChild(b);});list.hidden=!rows.length;q.setAttribute('aria-expanded',String(!!rows.length));};
 q.addEventListener('input',()=>{revision++;dismissed=false;clear();});q.addEventListener('focus',()=>{revision++;dismissed=false;clear();});q.addEventListener('blur',close);window.addEventListener('blur',close);q.addEventListener('click',()=>{if(dismissed){dismissed=false;revision++;}});
 q.addEventListener('keydown',e=>{if(e.key==='Escape'){close();return;}if(!rows.length)return;if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();const n=rows.length;highlight(e.key==='ArrowDown'?(selected+1)%n:(selected<=0?n-1:selected-1));}else if(e.key==='Enter'&&selected>=0){e.preventDefault();choose(rows[selected]);}});
 form.addEventListener('submit',close);
})();
</script>'''

class HomeSuggestions(QObject):
    ready=pyqtSignal(object)
    def __init__(self, owner, is_home):
        super().__init__(owner); self.owner=owner; self.is_home=is_home
        self.view=None; self.key=None; self.state=None; self.since=0; self.requested=False; self.busy=False; self.polling=False; self.serial=0
        self.timer=QTimer(self); self.timer.setInterval(150); self.timer.timeout.connect(self.poll); self.ready.connect(self.receive); self.timer.start()
    def current_home(self):
        try:
            if self.owner.retiring or not self.owner.isVisible(): return None
            v=self.owner.current()
            return v if v is not None and v not in self.owner.closing and self.is_home(self.owner,v.url()) and self.is_home(self.owner,v.page().url()) else None
        except RuntimeError: return None
    def home_guard(self,v):
        # A queued JavaScript call may execute after navigation: check the
        # document's exact local path before calling the page's bridge.
        expected=json.dumps(bytes(v.page().url().toEncoded()).decode('ascii'))
        return '(location.protocol === "file:" && location.host === new URL('+expected+').host && location.pathname === new URL('+expected+').pathname)' 
    def poll(self):
        v=self.current_home()
        if v is not self.view:
            self.view=v; self.key=None; self.state=None; self.serial+=1
        if v is None or self.polling: return
        self.polling=True; serial=self.serial
        try: v.page().runJavaScript(self.home_guard(v)+' && typeof window.tidetabHomeSuggestionState === "function" ? window.tidetabHomeSuggestionState() : null',lambda result:self.polled(v,serial,result))
        except RuntimeError: self.polling=False
    def polled(self,v,serial,result):
        self.polling=False
        if self.owner.retiring or v is not self.current_home() or serial!=self.serial: return
        if not valid_home_state(result): self.key=None; self.state=None; return
        self.state=result
        engine=self.owner.state['engine']; enabled=self.owner.state.get('online_suggestions',True); private=self.owner._chrome_private()
        key=(result['id'],result['revision'],result['query'],engine,enabled,private)
        if key!=self.key:
            self.key=key; self.since=time.monotonic(); self.requested=False
            self.local=local_suggestions(result['query'],self.owner.state['bookmarks']+self.owner.state['history'])
            self.show(v,result,suggestion_rows([],self.local))
        if not self.requested and not self.busy and time.monotonic()-self.since>=.3 and remote_eligible(result['query'],engine,enabled,private):
            self.requested=True; self.busy=True; query=result['query']
            def work():
                try: values=fetch_suggestions(engine,query)
                except Exception: values=[]
                try: self.ready.emit((serial,key,values))
                except RuntimeError: pass
            threading.Thread(target=work,daemon=True).start()
    def show(self,v,state,rows):
        if v is not self.current_home():return
        try:v.page().runJavaScript('if('+self.home_guard(v)+' && typeof window.tidetabHomeSuggestionShow === "function") window.tidetabHomeSuggestionShow('+json.dumps(state)+','+json.dumps(rows)+')')
        except RuntimeError:pass
    def receive(self,result):
        self.busy=False; serial,key,values=result
        if self.owner.retiring or serial!=self.serial or key!=self.key or self.state is None or self.view is not self.current_home():return
        if not remote_eligible(self.state['query'],self.owner.state['engine'],self.owner.state.get('online_suggestions',True),self.owner._chrome_private()) or key[3]!=self.owner.state['engine']:return
        self.show(self.view,self.state,suggestion_rows(values,self.local))
