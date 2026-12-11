"""Account-specific local profiles; refresh tokens stored in the OS keyring."""
import json, os, re, threading
from platform_support import data_root, secret
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlencode
from PyQt6.QtCore import Qt, QTimer, QSize, QRectF, QObject, pyqtSignal
from PyQt6.QtGui import QPixmap,QPainter,QPainterPath,QColor,QIcon
from PyQt6.QtWidgets import QToolButton,QMenu,QMessageBox,QLabel,QWidget,QVBoxLayout
from accounts import request, accounts_dialog, password_dialog
BASE=data_root()/'profiles'
def avatar_pixmap(data, name, size=84):
    pix=QPixmap(size,size); pix.fill(Qt.GlobalColor.transparent)
    painter=QPainter(pix); painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path=QPainterPath(); path.addEllipse(QRectF(0,0,size,size)); painter.setClipPath(path)
    painter.fillRect(pix.rect(),QColor('#287f86')); src=QPixmap(); src.loadFromData(data)
    if not src.isNull():
        side=min(src.width(),src.height()); src=src.copy((src.width()-side)//2,(src.height()-side)//2,side,side); painter.drawPixmap(pix.rect(),src)
    else:
        painter.setPen(QColor('white')); font=painter.font(); font.setPixelSize(size//2); font.setBold(True); painter.setFont(font); painter.drawText(pix.rect(),Qt.AlignmentFlag.AlignCenter,(name or '•')[0].upper())
    painter.end(); return pix

def cached_avatar(root):
    try:return (root/'avatar.cache').read_bytes()
    except OSError:return b''

def fetch_avatar(root,url):
    if not url.startswith('https://'):return b''
    try:
        with urlopen(url,timeout=10) as response:data=response.read(1000001)
        if len(data)>1000000:return b''
        return data
    except Exception:return b''

class Signals(QObject):
    session=pyqtSignal(object); photo=pyqtSignal(bytes)
class Connected:
    def init_account_toolbar(self,root,private):
        self.account_root=root; self._account_lock=threading.Lock(); self._account_generation=0; self.account_session=None; self.account_meta={}; self.account_private=private; self.account_signals=Signals(self); self.account_signals.session.connect(self.account_restored); self.account_signals.photo.connect(lambda data:self.account_photo(data) if self.account_meta else None)
        self.account_button=QToolButton(); self.account_button.setFixedSize(34,34); self.account_button.setIconSize(QSize(28,28)); self.account_button.setAccessibleName('Browser profile'); self.account_button.clicked.connect(self.account_popup)
        self.bar.insertWidget(self.menu_button.defaultAction() or next(a for a in self.bar.actions() if self.bar.widgetForAction(a) is self.menu_button),self.account_button)
        self.account_button.setVisible(not private); self.account_photo(b'')
        if private:return
        try:self.account_meta=json.loads((root/'account.json').read_text())
        except (OSError,ValueError):pass
        self.update_account_avatar()
        self.account_timer=QTimer(self); self.account_timer.setInterval(35*60*1000); self.account_timer.timeout.connect(self.restore_account); self.account_timer.start(); QTimer.singleShot(0,self.restore_account)
    def account_photo(self,data):
        pix=avatar_pixmap(data,self.account_meta.get('name') or self.account_meta.get('email'),56)
        pix.setDevicePixelRatio(2); self.account_button.setIcon(QIcon(pix))
        if data and self.account_meta and not self.account_private:
            try:(self.account_root/'avatar.cache').write_bytes(data)
            except OSError:pass
    def update_account_avatar(self):
        self.account_button.setToolTip(self.account_meta.get('email','Local profile')); self.account_photo(cached_avatar(self.account_root) if self.account_meta else b''); url=self.account_meta.get('picture','')
        if url.startswith('https://'):
            def work():
                data=fetch_avatar(self.account_root,url)
                if data:
                    try:self.account_signals.photo.emit(data)
                    except RuntimeError:pass
            threading.Thread(target=work,daemon=True).start()
    def connect_account(self,r):
        u=r['user']; uid=u['id'].replace('-',''); 
        if not re.fullmatch('[a-f0-9]{32}',uid):raise ValueError('Invalid account identifier')
        provider=u.get('app_metadata',{}).get('provider','email'); legacy=BASE/('google_'+uid); name=legacy.name if legacy.exists() or provider=='google' else 'email_'+uid; root=BASE/name; root.mkdir(parents=True,exist_ok=True); m=u.get('user_metadata',{}); meta={'provider':provider,'uid':uid,'email':u.get('email',''),'name':m.get('full_name') or m.get('name') or u.get('email',''),'picture':m.get('avatar_url') or m.get('picture') or ''}
        secret('store',uid,r['refresh_token']); (root/'account.json').write_text(json.dumps(meta)); 
        if root==self.account_root:
            self.account_meta=meta; self.account_session=r; self.update_account_avatar()
        else:self.launch_mode('--profile',name)
    def restore_account(self):
        uid=self.account_meta.get('uid'); generation=self._account_generation
        if not uid or not self._account_lock.acquire(blocking=False):return
        def work():
            try:
                token=secret('lookup',uid)
                if token:
                    r=request('token?grant_type=refresh_token',{'refresh_token':token})
                    if generation==self._account_generation:
                        secret('store',uid,r['refresh_token']); self.account_signals.session.emit((generation,r))
            except Exception:pass
            finally:self._account_lock.release()
        threading.Thread(target=work,daemon=True).start()
    def account_restored(self,result):
        generation,r=result
        if generation==self._account_generation and self.account_meta:self.account_session=r
    def google_website_signin(self):
        if self.account_private or not self.account_meta: return
        params={"continue":"https://www.google.com/", "Email":self.account_meta.get("email", "")}
        self.open_google_signin("https://accounts.google.com/ServiceLogin?"+urlencode(params))
    def account_popup(self):
        if self.account_private:return
        menu=type(self.popup)(self); menu.setFixedWidth(300); menu.setStyleSheet(self.styleSheet())
        header=QWidget(menu); layout=QVBoxLayout(header); layout.setContentsMargins(12,12,12,10); layout.setSpacing(5)
        avatar=QLabel(); avatar.setPixmap(self.account_button.icon().pixmap(QSize(48,48))); avatar.setAlignment(Qt.AlignmentFlag.AlignCenter); layout.addWidget(avatar)
        for value in [self.account_meta.get('name') or 'Local profile',self.account_meta.get('email',''),('Signed in' if self.account_session else 'Offline / reconnecting') if self.account_meta else 'On this device']:
            if not value:continue
            label=QLabel(value); label.setTextFormat(Qt.TextFormat.PlainText); label.setWordWrap(True); label.setAlignment(Qt.AlignmentFlag.AlignCenter); layout.addWidget(label)
        menu.items.addWidget(header)
        if self.account_meta and self.state.get('google_integration',True):
            menu.add_item('Sign in to Google websites',self.google_website_signin)
        menu.add_item('Add account',lambda:accounts_dialog(self))
        if self.account_root != BASE.parent:
            menu.add_item('Switch to Default profile',lambda:self.launch_mode())
        menu.add_item('Switch / manage profiles',self.profiles_dialog)
        if self.account_meta:
            menu.add_item('Set / change TideTab password',lambda:password_dialog(self))
            menu.add_item('Cloud sync',self.sync_dialog)
            menu.add_item('Sign out',self.account_signout)
        if getattr(self,'profile_popup',None):self.profile_popup.hide(); self.profile_popup.deleteLater()
        self.profile_popup=menu; menu.open_at(self.account_button)
    def account_signout(self):
        if QMessageBox.question(self,'Sign out','Remove remembered TideTab login? Local browsing data and Google website cookies stay on this device. Sign out of Google websites separately.')!=QMessageBox.StandardButton.Yes:return
        if not self._account_lock.acquire(blocking=False):
            QMessageBox.information(self,'Sign out','Account refresh in progress. Please try again shortly.'); return
        self._account_generation+=1
        token=(self.account_session or {}).get('access_token')
        try:secret('clear',self.account_meta['uid'])
        except Exception as e:QMessageBox.warning(self,'Sign out',str(e));return
        finally:self._account_lock.release()
        (self.account_root/'profile-label.json').write_text(json.dumps({'name':self.account_meta.get('name',''),'email':self.account_meta.get('email','')})); (self.account_root/'account.json').unlink(missing_ok=True); (self.account_root/'avatar.cache').unlink(missing_ok=True); self.account_session=None; self.account_meta={}; self.account_photo(b''); self.account_button.setToolTip('Local profile')
        if hasattr(self,'_sync_conflicts'):self._sync_conflicts.clear(); self._sync_forces.clear(); self._sync_status='Signed out'
        if token:
            def revoke():
                try:request('logout?scope=local',token=token,method='POST')
                except Exception:pass  # Local sign-out remains effective if offline.
            threading.Thread(target=revoke,daemon=True).start()
