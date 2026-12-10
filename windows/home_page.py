import base64, html, json, tempfile
from home_suggestions import HOME_CSS, HOME_JS
from pathlib import Path
from urllib.parse import urlsplit
from PyQt6.QtCore import QUrl, QTimer
from PyQt6.QtGui import QImage
from PyQt6.QtWidgets import QDialog,QFormLayout,QComboBox,QCheckBox,QPlainTextEdit,QPushButton,QFileDialog,QDialogButtonBox,QMessageBox
from PyQt6.QtWebEngineCore import QWebEnginePage

DEFAULT_LINKS='Google | https://google.com\nYouTube | https://youtube.com\nGitHub | https://github.com\nGmail | https://mail.google.com'
class HomePage(QWebEnginePage):
    def __init__(self, owner, parent):
        super().__init__(owner.profile,parent); self.owner=owner
    def acceptNavigationRequest(self,url,kind,main):
        if main and is_home(self.owner,self.url()) and is_home(self.owner,url) and url.fragment() in ('customize','drift'):
            self.dispatch_home_action(url.fragment())
            return False
        return super().acceptNavigationRequest(url,kind,main)
    def dispatch_home_action(self,action):
        if getattr(self,'action_pending',False): return
        self.action_pending=True
        def run():
            try:
                if self.owner.retiring or self.owner.current() is not self.parent(): return
                if action=='customize': customize(self.owner)
                elif action=='drift': self.owner.shelf('drift')
            finally: self.action_pending=False
        QTimer.singleShot(0,run)

def path(owner):
    if not hasattr(owner,'_home_dir'):
        owner._home_dir=tempfile.TemporaryDirectory(prefix='tidetab-home-') if owner.profile.isOffTheRecord() else None
    return (Path(owner._home_dir.name) if owner._home_dir else owner.root)/'home.html'
def is_home(owner,url):
    if not url.isLocalFile(): return False
    import os
    return os.path.normcase(os.path.abspath(url.toLocalFile())) == os.path.normcase(os.path.abspath(str(path(owner))))
def links(raw):
    result=[]
    for line in raw.splitlines()[:24]:
        name,sep,url=line.partition('|'); url=url.strip()
        if sep and name.strip() and urlsplit(url).scheme in ('https','http') and urlsplit(url).netloc: result.append((name.strip()[:50],url))
    return result

def favicon_key(url):
    u=QUrl(url)
    return u.host().lower() if u.scheme() in ('http','https') else ''

def favicon_dir(owner):
    return path(owner).parent/'home-icons'

def favicon_file(owner,url):
    import hashlib
    key=favicon_key(url)
    return favicon_dir(owner)/(hashlib.sha256(key.encode()).hexdigest()+'.png') if key else None

def remember_favicon(owner,view,icon):
    if owner.retiring or icon.isNull(): return
    try:
        f=favicon_file(owner,view.url().toString())
        if f is None: return
        f.parent.mkdir(parents=True,exist_ok=True)
        icon.pixmap(48,48).save(str(f),'PNG')
    except (OSError,RuntimeError): pass

def favicon_markup(owner,url):
    try:
        f=favicon_file(owner,url)
        if f and f.is_file() and f.stat().st_size<=65536:
            return '<img class="site-icon" alt="" src="data:image/png;base64,'+base64.b64encode(f.read_bytes()).decode()+'">'
    except OSError: pass
    return ''

def local_font_css(family, alias="TideTabLocalUI"):
    # Qt application fonts are not necessarily visible to Chromium on Windows.
    # Embed only locally downloaded fonts for this internal page.
    import sys
    from platform_support import data_root
    selected=family
    rules=[]
    if sys.platform in ('win32','darwin') and selected in ('Google Sans','Inter','Roboto','Lexend','Atkinson Hyperlegible','OpenDyslexic'):
        for f in sorted((data_root()/'fonts'/selected).glob('*')):
            if f.suffix.lower() not in ('.ttf','.otf'): continue
            try:
                if f.stat().st_size>16*1024*1024: continue
                payload=base64.b64encode(f.read_bytes()).decode('ascii')
            except OSError: continue
            name=f.stem.lower(); style='italic' if 'italic' in name else 'normal'
            weight='100 900' if 'wght' in name else '700' if 'bold' in name else '400'
            fmt='truetype' if f.suffix.lower()=='.ttf' else 'opentype'
            rules.append(f'@font-face{{font-family:"{alias}";src:url(data:font/{f.suffix[1:].lower()};base64,{payload}) format("{fmt}");font-style:{style};font-weight:{weight};font-display:swap;}}')
    return ''.join(rules), (json.dumps(alias)+',' if rules else '')+json.dumps(family)

def home_font_css(owner):
    family=(owner.reading_family() if owner.state.get("reading_font") else None) or owner.interface_family()
    return local_font_css(family)

def render(owner,engine_url):
    s=owner.state; dark=owner.browser_dark(); esc=html.escape
    bg,fg=('#102e3c','#e4f9f7') if dark else ('#e5f5f4','#183c46')
    theme=s.get('home_background','Ocean'); wallpaper=s.get('home_wallpaper','')
    background={'Ocean':f'linear-gradient(145deg,{bg},#268c99)','Plain':bg,'Sunset':'linear-gradient(145deg,#513c68,#e6a17b)'}.get(theme,bg)
    if theme=='Custom' and wallpaper.startswith('data:image/png;base64,'): background='linear-gradient(#0005,#0005),url('+wallpaper+') center/cover'; fg='#fff'
    logo=base64.b64encode((Path(__file__).parent/'assets'/'tidetab-app.png').read_bytes()).decode()
    def tiles(items): return ''.join(f'<a class="tile" href="{esc(url,quote=True)}"><span>{favicon_markup(owner,url) or esc(name[:1].upper())}</span>{esc(name)}</a>' for name,url in items)
    recent=[]; seen=set()
    if s.get('home_recent',False):
        for item in s['history']:
            url=item['url']; name=item['title']
            if url not in seen and url.startswith(('https://','http://')): recent.append((name[:35],url)); seen.add(url)
            if len(recent)==6:break
    font_rules,family=home_font_css(owner)
    size=max(11,min(20,int(s.get('interface_size',13))))
    if s.get('explore'): size=max(16,size)
    config=json.dumps(engine_url).replace('<','\\u003c')
    doc=f'''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; font-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>New Tab</title><style>
    {font_rules}
    *{{box-sizing:border-box}}body{{margin:0;background:{background};color:{fg};font:{size+3}px {family},system-ui;min-height:100vh}}main{{max-width:760px;margin:auto;padding:9vh 24px 100px;text-align:center;position:relative}}h1{{font-size:48px;margin:8px}}.logo{{width:88px;height:88px;object-fit:contain}}form{{display:flex;margin:30px auto;max-width:620px;background:#f4fafb;border-radius:32px;padding:8px;box-shadow:0 8px 30px #0002}}input{{flex:1;min-width:0;border:0;background:transparent;padding:12px 18px;font:inherit;color:#183c46;outline:none}}button,a{{font:inherit;color:inherit}}button{{border:0;border-radius:24px;background:#246c79;color:white;padding:10px 20px;cursor:pointer}}.tiles{{display:flex;justify-content:center;flex-wrap:wrap;gap:16px}}.tile{{width:100px;text-decoration:none;overflow-wrap:anywhere;font-size:{size}px;padding:8px;border-radius:18px}}.tile span{{display:grid;place-items:center;margin:0 auto 8px;width:48px;height:48px;border-radius:18px;background:#ffffff35;font-size:22px}}.site-icon{{width:28px;height:28px;object-fit:contain}}a:hover{{background:#ffffff25}}.actions{{position:fixed;bottom:20px;right:20px;display:flex;gap:8px}}.actions a{{padding:12px 18px;border-radius:24px;background:#173e50;color:white;text-decoration:none}}.wave{{position:fixed;bottom:-60px;left:-10%;width:120%;height:140px;border-radius:48%;background:#37b8b62b;pointer-events:none;animation:wave 9s ease-in-out infinite alternate}}@keyframes wave{{to{{transform:translateY(-25px) rotate(3deg)}}}}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
    main{{padding-top:clamp(35px,12vh,150px)}}h1{{font-size:{round(44*size/13)}px;letter-spacing:-2px;font-weight:650}}.logo{{width:76px;height:76px}}form{{max-width:590px;padding:6px;transition:box-shadow .2s,transform .2s}}form:focus-within{{box-shadow:0 0 0 3px #65cfcf88,0 12px 35px #0003;transform:translateY(-2px)}}.tile,.tile span,.actions a,button{{transition:transform .2s ease,background .2s ease,box-shadow .2s ease}}.tile:hover{{transform:translateY(-4px)}}.tile:hover span{{box-shadow:0 8px 20px #0002}}.actions a:hover,button:hover{{transform:translateY(-2px);background:#297f8a}}.tile:active,button:active{{transform:scale(.96)}}.actions{{flex-wrap:wrap;justify-content:flex-end;left:20px}}body{{background-attachment:fixed}}main{{animation:arrive .32s ease-out both}}@keyframes arrive{{from{{opacity:0;transform:translateY(8px)}}to{{opacity:1;transform:translateY(0)}}}}@media(prefers-reduced-motion:reduce){{*{{transition:none!important;animation:none!important}}}}{'' if s.get('animations',True) else '*{transition:none!important;animation:none!important}'}
    </style></head><body>{'<div class="wave"></div>' if theme=='Ocean' and s.get('animations',True) else ''}<main><img class="logo" src="data:image/png;base64,{logo}"><h1>TideTab</h1><div>A fresh start with every tide.</div>{'<h2 id="clock"></h2>' if s.get('home_clock',False) else ''}<form id="search"><input id="q" aria-label="Search or enter URL" placeholder="Search {esc(s['engine'])} or enter a URL" required><button>Search</button></form><div class="tiles">{tiles(links(s.get('home_links',DEFAULT_LINKS)))}</div>{'<h3>Recently visited</h3><div class="tiles">'+tiles(recent)+'</div>' if recent else ''}</main><div class="actions"><a href="#drift">Drifted Shelf</a><a href="#customize">Customize TideTab</a></div><script>const engine={config};document.getElementById('search').onsubmit=e=>{{e.preventDefault();let q=document.getElementById('q').value.trim();if(!q)return;location.href=/^https?:\\/\\//i.test(q)?q:/^[a-z0-9.-]+\\.[a-z]{{2,}}(?:\\/[^ ]*)?$/i.test(q)?'https://'+q:engine.replace('{{query}}',encodeURIComponent(q));}};function clock(){{let c=document.getElementById('clock');if(c)c.textContent=new Date().toLocaleTimeString([],{{hour:'2-digit',minute:'2-digit'}});}}clock();if(document.getElementById('clock'))setInterval(clock,1000);</script>{HOME_CSS}{HOME_JS}</body></html>'''
    p=path(owner); p.write_text(doc,encoding='utf-8'); return QUrl.fromLocalFile(str(p)).toString()

def customize(owner):
    from PyQt6.QtWidgets import (QVBoxLayout,QHBoxLayout,QLabel,QWidget,QListWidget,QStackedWidget,QLineEdit,QListWidgetItem)
    from PyQt6.QtCore import QBuffer,QIODevice,Qt,QPropertyAnimation,QEasingCurve
    from PyQt6.QtGui import QPixmap
    if owner.retiring:return
    s=owner.state; d=QDialog(owner); d.setWindowTitle('Customize TideTab'); d.resize(690,490)
    outer=QVBoxLayout(d); outer.setContentsMargins(20,20,20,20); outer.setSpacing(14)
    heading=QLabel('Make TideTab yours'); heading.setStyleSheet('font-size:22px;font-weight:600');outer.addWidget(heading)
    outer.addWidget(QLabel('Personalize the home page for this profile.'))
    body=QHBoxLayout();outer.addLayout(body,1);nav=QListWidget();nav.addItems(['Wallpaper','Shortcuts','Layout']);nav.setFixedWidth(145);nav.setSpacing(5);body.addWidget(nav)
    pages=QStackedWidget();body.addWidget(pages,1);nav.currentRowChanged.connect(pages.setCurrentIndex)
    def section(title,description):
        w=QWidget(); l=QVBoxLayout(w); l.setContentsMargins(12,4,4,4);l.setSpacing(12); h=QLabel(title);h.setStyleSheet('font-size:18px;font-weight:600');l.addWidget(h);desc=QLabel(description);desc.setWordWrap(True);l.addWidget(desc);pages.addWidget(w);return l
    f=section('Wallpaper','Choose a background and preview it before saving.')
    bg=QComboBox();bg.addItems(['Ocean','Plain','Sunset','Custom']);bg.setCurrentText(s.get('home_background','Ocean'));f.addWidget(bg)
    wallpaper=[s.get('home_wallpaper','')];preview=QLabel('TideTab');preview.setAlignment(Qt.AlignmentFlag.AlignCenter);preview.setFixedHeight(160);f.addWidget(preview)
    def update_preview():
        preview.clear(); colors={'Ocean':'#247e90','Plain':'#536b73','Sunset':'#9b617e','Custom':'#536b73'};preview.setStyleSheet('border-radius:14px;background:'+colors[bg.currentText()]+';color:white;font-size:26px;font-weight:600')
        if bg.currentText()=='Custom' and wallpaper[0].startswith('data:image/png;base64,'):
            pix=QPixmap();pix.loadFromData(base64.b64decode(wallpaper[0].split(',',1)[1]));preview.setPixmap(pix.scaled(preview.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        else:preview.setText('TideTab')
    bg.currentTextChanged.connect(update_preview);update_preview();choose=QPushButton('Choose image…');f.addWidget(choose);f.addStretch()
    def pick():
        filename,_=QFileDialog.getOpenFileName(d,'Wallpaper','','Images (*.png *.jpg *.jpeg *.webp)')
        if not filename:return
        image=QImage(filename)
        if image.isNull(): QMessageBox.warning(d,'Wallpaper','Unable to open image');return
        image=image.scaled(1920,1080,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation);buf=QBuffer();buf.open(QIODevice.OpenModeFlag.WriteOnly);image.save(buf,'PNG');wallpaper[0]='data:image/png;base64,'+base64.b64encode(bytes(buf.data())).decode();bg.setCurrentText('Custom');update_preview()
    choose.clicked.connect(pick)
    f=section('Shortcuts','Select a shortcut to edit it, or move it up and down.')
    items=QListWidget();f.addWidget(items,1)
    def add_item(name,url):
        item=QListWidgetItem(name);item.setData(Qt.ItemDataRole.UserRole,url);items.addItem(item)
    for name,url in links(s.get('home_links',DEFAULT_LINKS)):add_item(name,url)
    name=QLineEdit();name.setPlaceholderText('Website name');url=QLineEdit();url.setPlaceholderText('https://example.com');f.addWidget(name);f.addWidget(url)
    def select_item():
        item=items.currentItem()
        if item:name.setText(item.text());url.setText(item.data(Qt.ItemDataRole.UserRole))
    items.currentItemChanged.connect(lambda *_:select_item())
    def edit(add=False):
        parsed=links(name.text()+' | '+url.text())
        if not parsed:QMessageBox.warning(d,'Shortcut','Enter a name and a valid HTTP or HTTPS URL.');return
        n,u=parsed[0];item=items.currentItem()
        if add or item is None:
            if items.count()>=24:return
            add_item(n,u);items.setCurrentRow(items.count()-1)
        else:item.setText(n);item.setData(Qt.ItemDataRole.UserRole,u)
    def move(delta):
        i=items.currentRow();j=i+delta
        if i>=0 and 0<=j<items.count():items.insertItem(j,items.takeItem(i));items.setCurrentRow(j)
    row=QHBoxLayout();f.addLayout(row)
    for label,action in [('Add',lambda:edit(True)),('Update',edit),('Remove',lambda:items.takeItem(items.currentRow()) if items.currentRow()>=0 else None),('↑',lambda:move(-1)),('↓',lambda:move(1))]:
        b=QPushButton(label);b.clicked.connect(lambda checked=False,fn=action:fn());row.addWidget(b)
    f=section('Layout','Choose what appears below the search bar.')
    clock=QCheckBox('Show clock');clock.setChecked(s.get('home_clock',False));f.addWidget(clock);recent=QCheckBox('Recently visited websites');recent.setChecked(s.get('home_recent',False));f.addWidget(recent);f.addStretch()
    nav.setCurrentRow(0)
    buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);outer.addWidget(buttons);buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject)
    if s.get('animations',True):
        d.setWindowOpacity(0);anim=QPropertyAnimation(d,b'windowOpacity',d);anim.setDuration(200);anim.setStartValue(0.0);anim.setEndValue(1.0);anim.setEasingCurve(QEasingCurve.Type.OutCubic);QTimer.singleShot(0,anim.start)
    if d.exec():
        raw='\n'.join(items.item(i).text()+' | '+items.item(i).data(Qt.ItemDataRole.UserRole) for i in range(items.count()))
        s.update(home_background=bg.currentText(),home_wallpaper=wallpaper[0],home_links=raw,home_clock=clock.isChecked(),home_recent=recent.isChecked());owner.save();owner.refresh_home()
