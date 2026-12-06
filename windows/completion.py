from platform_support import data_root, launch_browser, secret
import json, os, re, subprocess, sys, time, threading
from pathlib import Path
from PyQt6.QtCore import Qt,QUrl,QVariantAnimation,QEasingCurve,QObject,pyqtSignal
from PyQt6.QtGui import QPainter,QColor
from PyQt6.QtWidgets import *
from polish import fade,heading

class Switch(QCheckBox):
    def __init__(self):
        super().__init__(); self.setFixedSize(46,28); self.phase=0.; self.anim=QVariantAnimation(self); self.anim.setDuration(170); self.anim.setEasingCurve(QEasingCurve.Type.OutCubic); self.anim.valueChanged.connect(self.step); self.toggled.connect(self.move_knob)
    def hitButton(self, pos):
        # The painted track occupies the entire widget, not the native indicator.
        return self.rect().contains(pos)
    def step(self,v): self.phase=max(0.,min(1.,float(v))); self.update()
    def move_knob(self,on):
        self.anim.stop();
        if not getattr(self,'motion',True):self.step(float(on)); return
        self.anim.setStartValue(self.phase); self.anim.setEndValue(float(on)); self.anim.start()
    def paintEvent(self,e):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.setPen(Qt.PenStyle.NoPen); p.setOpacity(1 if self.isEnabled() else .4); p.setBrush(QColor('#258f86' if self.isChecked() else '#687780')); p.drawRoundedRect(2,3,42,22,11,11); p.setBrush(QColor('#ffffff')); p.drawEllipse(int(5+20*self.phase),6,16,16)
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QColor('#69d9c6')); p.drawRoundedRect(0,1,45,26,12,12)

from connected import Connected, avatar_pixmap, cached_avatar, fetch_avatar

class PickerPhotos(QObject):
    ready=pyqtSignal(str,bytes)

class Completion(Connected):
    def init_completion(self):
        self.menus['Menu'].add_item('New private window',lambda:self.launch_mode('--private'))
        if '--private' not in sys.argv:self.menus['Menu'].add_item('Profiles',self.profiles_dialog)
        if '--private' not in sys.argv:
            from accounts import accounts_dialog
            self.menus['Menu'].add_item('Tide Account',self.account_popup)
        self.menus['Library'].add_item('Download history',self.download_history)
        self.menus['Library'].add_item('Bookmark folders',self.bookmark_folders)
        if '--private' not in sys.argv:self.menus['Library'].add_item('Pocket backup',self.pocket_backup)
    def launch_mode(self,*args):
        if not args: args=('--default',)
        if args==('--default',) and self.account_root==data_root() and not self.account_private:return
        if not self.account_private and args[0] in ('--default','--profile'):
            base=data_root()
            if args[0]=='--profile' and (len(args)!=2 or not re.fullmatch(r'[A-Za-z0-9_-]{1,40}',args[1])):return
            self.host.queue_switch(base if args[0]=='--default' else base/'profiles'/args[1]); return
        try: launch_browser(Path(__file__).with_name('main.py'),*args)
        except OSError as exc:QMessageBox.warning(self,'Open profile',str(exc))
    def profiles_dialog(self):
        d=QDialog(self); d.resize(540,440); l=QVBoxLayout(d); heading(l,'Profiles','Choose a separate browsing space.'); items=QListWidget(); items.setObjectName('fluidList'); items.setSpacing(5); items.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); l.addWidget(items)
        root=data_root()/'profiles'; root.mkdir(parents=True,exist_ok=True)
        photos=PickerPhotos(d); avatars={}; pending=set()
        def photo_ready(key,data):
            pending.discard(key)
            if key not in avatars or not data:return
            avatar,name,path=avatars[key]
            avatar.setPixmap(avatar_pixmap(data,name,84).scaled(42,42,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
            try:(path/'avatar.cache').write_bytes(data)
            except OSError:pass
        photos.ready.connect(photo_ready)
        def refresh():
            avatars.clear(); items.clear()
            for p in [root.parent]+sorted(root.iterdir()):
                if not p.is_dir() or (p!=root.parent and not re.fullmatch(r'[A-Za-z0-9_-]{1,40}',p.name)):continue
                meta={}
                for filename in ('account.json','profile-label.json'):
                    try:meta=json.loads((p/filename).read_text()); break
                    except (OSError,ValueError):pass
                name=meta.get('name') or meta.get('email') or ('Account profile' if p.name.startswith(('google_','email_')) else 'Default profile' if p==root.parent else p.name)
                item=QListWidgetItem(); item.setData(Qt.ItemDataRole.UserRole,'' if p==root.parent else p.name)
                from PyQt6.QtCore import QSize
                item.setSizeHint(QSize(0,76)); items.addItem(item)
                card=QWidget(); card.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents); row=QHBoxLayout(card); row.setContentsMargins(12,6,12,6)
                avatar=QLabel(); avatar.setAlignment(Qt.AlignmentFlag.AlignCenter); avatar.setFixedSize(42,42); row.addWidget(avatar)
                data=cached_avatar(p) if meta.get('picture') else b''
                avatar.setPixmap(avatar_pixmap(data,name,84).scaled(42,42,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
                key=str(p); avatars[key]=(avatar,name,p); url=meta.get('picture','')
                if url.startswith('https://') and key not in pending:
                    pending.add(key)
                    def work(key=key,path=p,url=url):
                        data=fetch_avatar(path,url)
                        try:photos.ready.emit(key,data)
                        except RuntimeError:pass
                    threading.Thread(target=work,daemon=True).start()
                col=QVBoxLayout(); title=QLabel(name); title.setTextFormat(Qt.TextFormat.PlainText); title.setStyleSheet('font-weight:600;'); col.addWidget(title); sub=QLabel(meta.get('email') or 'Local browsing space'); sub.setTextFormat(Qt.TextFormat.PlainText); col.addWidget(sub); row.addLayout(col,1)
                if p==self.account_root:row.addWidget(QLabel('Current'))
                items.setItemWidget(item,card)
        def create():
            name,ok=QInputDialog.getText(d,'New profile','Name (letters, numbers, underscores or hyphens)')
            if ok and re.fullmatch(r'[A-Za-z0-9_-]{1,40}',name) and not name.startswith(('google_','email_')): (root/name).mkdir(exist_ok=True); refresh()
        def open_selected():
            item=items.currentItem()
            if item is None:return
            name=item.data(Qt.ItemDataRole.UserRole)
            if (root/name if name else root.parent)==self.account_root:d.accept();return
            self.launch_mode('--profile',name) if name else self.launch_mode(); d.accept()
        items.itemDoubleClicked.connect(lambda _:open_selected())
        row=QHBoxLayout(); l.addLayout(row)
        for label,fn in [('Create profile',create),('Switch profile',open_selected),('Done',d.accept)]:
            b=QPushButton(label); b.clicked.connect(fn); row.addWidget(b)
        refresh(); fade(self,d); d.exec()
    def permission(self,p):
        origin=p.origin().toDisplayString(); kind=p.permissionType().name
        answer=QMessageBox.question(self,'Website permission',f'{origin}\n\nAllow {kind} for this request?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
        p.grant() if answer==QMessageBox.StandardButton.Yes else p.deny()
    def remember_download(self,req,path):
        if req.state().name!='DownloadCompleted':return
        entries=self.state.setdefault('download_history',[]); entries.insert(0,{'path':path,'time':time.time(),'bytes':req.receivedBytes()}); del entries[500:]; self.save()
    def download_history(self):
        d=QDialog(self); d.resize(720,520); l=QVBoxLayout(d); heading(l,'Downloads','Completed files saved on this device.'); search=QLineEdit(); search.setPlaceholderText('Find a file…'); search.setClearButtonEnabled(True); l.addWidget(search); items=QListWidget(); items.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel); l.addWidget(items)
        def refresh():
            items.clear()
            for x in self.state.get('download_history',[]):
                if search.text().casefold() not in x['path'].casefold():continue
                i=QListWidgetItem(Path(x['path']).name+'  ·  '+str(x['bytes']//1024)+' KiB'); i.setData(Qt.ItemDataRole.UserRole,x['path']); i.setToolTip(x['path']); items.addItem(i)
        def open_file():
            from PyQt6.QtGui import QDesktopServices
            if items.currentItem(): QDesktopServices.openUrl(QUrl.fromLocalFile(items.currentItem().data(Qt.ItemDataRole.UserRole)))
        def clear():
            if QMessageBox.question(d,'Clear download history','Remove records only? Files will remain.')==QMessageBox.StandardButton.Yes:self.state['download_history']=[]; self.save(); refresh()
        row=QHBoxLayout(); l.addLayout(row)
        for label,fn in [('Clear history',clear),('Open file',open_file),('Done',d.accept)]:
            b=QPushButton(label); b.clicked.connect(fn); row.addWidget(b)
        search.textChanged.connect(refresh); refresh(); fade(self,d); d.exec()
    def bookmark_folders(self):
        d=QDialog(self); d.resize(690,500); l=QVBoxLayout(d); heading(l,'Bookmark folders','Organize saved pages into named collections.'); folder=QComboBox(); l.addWidget(folder); items=QListWidget(); l.addWidget(items)
        def refresh():
            old=folder.currentText(); folder.blockSignals(True); folder.clear(); folder.addItems(['All bookmarks','Unfiled']+sorted(self.state.setdefault('bookmark_folders',[]))); folder.setCurrentText(old); folder.blockSignals(False); show()
        def show():
            items.clear()
            for i,x in enumerate(self.state['bookmarks']):
                if folder.currentText() not in ('All bookmarks',x.get('folder','Unfiled')):continue
                item=QListWidgetItem(x['title']); item.setData(Qt.ItemDataRole.UserRole,i); items.addItem(item)
        def create():
            n,ok=QInputDialog.getText(d,'New folder','Folder name')
            if ok and n.strip() and n.strip() not in ['All bookmarks','Unfiled']+self.state['bookmark_folders']:self.state['bookmark_folders'].append(n.strip()); self.save(); refresh()
        def move():
            if not items.currentItem():return
            n,ok=QInputDialog.getItem(d,'Move bookmark','Destination',['Unfiled']+self.state['bookmark_folders'],editable=False)
            if ok:self.state['bookmarks'][items.currentItem().data(Qt.ItemDataRole.UserRole)]['folder']=n; self.save(); show()
        row=QHBoxLayout(); l.addLayout(row)
        for label,fn in [('New folder',create),('Move selected',move),('Done',d.accept)]:
            b=QPushButton(label); b.clicked.connect(fn); row.addWidget(b)
        folder.currentTextChanged.connect(show); items.itemActivated.connect(lambda i:self.new_tab(self.state['bookmarks'][i.data(Qt.ItemDataRole.UserRole)]['url'])); refresh(); fade(self,d); d.exec()
    def pocket_backup(self):
        try:
            from cryptography.fernet import Fernet
            from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
            import base64
        except ImportError: QMessageBox.information(self,'Pocket backup','Install optional encryption support: sudo pacman -S python-cryptography'); return
        action,ok=QInputDialog.getItem(self,'Pocket backup','Encrypted local transfer (not cloud sync)',['Export','Import'],editable=False)
        if not ok:return
        path=(QFileDialog.getSaveFileName(self,'Export backup','tidetab.pocket','Pocket (*.pocket)') if action=='Export' else QFileDialog.getOpenFileName(self,'Import backup','','Pocket (*.pocket)'))[0]
        if not path:return
        password,ok=QInputDialog.getText(self,'Backup password','Password (at least 12 characters)',QLineEdit.EchoMode.Password)
        if not ok or len(password)<12:return
        try:
            raw=Path(path).read_bytes() if action=='Import' else b''; salt=raw[4:20] if raw else os.urandom(16); f=Fernet(base64.urlsafe_b64encode(Scrypt(salt=salt,length=32,n=2**15,r=8,p=1).derive(password.encode())))
            if action=='Export':Path(path).write_bytes(b'TTP1'+salt+f.encrypt(json.dumps({k:self.state.get(k,[]) for k in ('bookmarks','drift','bookmark_folders')}).encode()))
            else:
                if raw[:4]!=b'TTP1':raise ValueError('Invalid backup')
                data=json.loads(f.decrypt(raw[20:])); validated={}
                for k in ('bookmarks','drift'):
                    validated[k]=[x for x in data[k] if isinstance(x,dict) and isinstance(x.get('title'),str) and isinstance(x.get('url'),str) and QUrl(x['url']).scheme() in ('http','https')]
                validated['bookmark_folders']=[x for x in data['bookmark_folders'] if isinstance(x,str)]
                if QMessageBox.question(self,'Import backup','Replace local bookmarks, folders and drifted shelf?')!=QMessageBox.StandardButton.Yes:return
                self.state.update(validated); self.save(); self.refresh_bookmarks()
            QMessageBox.information(self,'Pocket backup','Transfer complete.')
        except Exception as e:QMessageBox.warning(self,'Pocket backup','Transfer failed. Check password and file. '+str(e))
