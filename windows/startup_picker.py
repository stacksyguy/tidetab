"""Startup chooser, before any Chromium profile is opened."""
import threading, json
from desktop_theme import picker_palette
from PyQt6.QtGui import QPainter, QColor, QPalette
from PyQt6.QtCore import QVariantAnimation, QEasingCurve, QRectF, QTimer, QPropertyAnimation
from PyQt6.QtCore import Qt, QObject, pyqtSignal
from PyQt6.QtWidgets import QApplication,QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QScrollArea,QWidget
from connected import avatar_pixmap,cached_avatar,fetch_avatar
from startup import account_meta

class Photos(QObject):
    ready=pyqtSignal(str,bytes)

class Card(QPushButton):
    def __init__(self,motion):
        super().__init__(); self.motion=motion; self.level=0.; self.anim=QVariantAnimation(self); self.anim.setEasingCurve(QEasingCurve.Type.OutCubic); self.anim.valueChanged.connect(self.step)
    def step(self,v):self.level=float(v); self.update()
    def move_to(self,v):
        self.anim.stop(); self.anim.setStartValue(self.level); self.anim.setEndValue(float(v)); self.anim.setDuration(210 if self.motion else 0); self.anim.start()
    def enterEvent(self,e):self.move_to(1); super().enterEvent(e)
    def leaveEvent(self,e):self.move_to(0); super().leaveEvent(e)
    def paintEvent(self,e):
        super().paintEvent(e); p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); c=QColor(self.palette().color(QPalette.ColorRole.Highlight)); c.setAlphaF(.13*self.level); p.setPen(Qt.PenStyle.NoPen); p.setBrush(c); p.drawRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1),13,13); p.end()

def pick_profile(base,candidates):
    dialog=QDialog(); dialog.setWindowTitle('TideTab — Choose your profile'); dialog.resize(510,460)
    palette=picker_palette(QApplication.instance())
    dialog.setPalette(palette)
    try: motion=json.loads((candidates[0]/'state.json').read_text()).get('animations',True)
    except (OSError,ValueError,IndexError,AttributeError): motion=True
    R=QPalette.ColorRole
    bg,base_color,fg,line,accent=[palette.color(role).name() for role in (R.Window,R.Base,R.WindowText,R.Mid,R.Highlight)]
    dialog.setStyleSheet(f'QDialog, QScrollArea, QWidget#profileBody {{background:{bg};color:{fg};}} QPushButton {{border:1px solid {line};border-radius:14px;padding:12px;background:{base_color};color:{fg};}} QPushButton:hover,QPushButton:focus {{border:1px solid {accent};}} QLabel {{color:{fg};background:transparent;}}')
    layout=QVBoxLayout(dialog); layout.setContentsMargins(26,24,26,24); layout.setSpacing(12)
    title=QLabel('Who’s browsing?'); title.setStyleSheet('font-size:26px;font-weight:600;'); layout.addWidget(title)
    layout.addWidget(QLabel('Choose your TideTab profile to continue.'))
    scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QScrollArea.Shape.NoFrame); layout.addWidget(scroll,1)
    body=QWidget(); body.setObjectName('profileBody'); rows=QVBoxLayout(body); rows.setContentsMargins(2,2,2,2); rows.setSpacing(10); scroll.setWidget(body)
    selected=None; photos=Photos(dialog); avatars={}
    def choose(path):
        nonlocal selected
        selected=path; dialog.accept()
    def update(key,data):
        if data and key in avatars:
            label,name,path=avatars[key]; label.setPixmap(avatar_pixmap(data,name,48))
            try:(path/'avatar.cache').write_bytes(data)
            except OSError:pass
    photos.ready.connect(update)
    for i,path in enumerate(candidates):
        meta=account_meta(path)
        if not meta:continue
        name=meta.get('name') or meta.get('email') or 'Account profile'
        button=Card(motion); button.setMinimumHeight(82); button.setAccessibleName(name); button.setCursor(Qt.CursorShape.PointingHandCursor); rows.addWidget(button)
        row=QHBoxLayout(button); row.setContentsMargins(12,8,12,8)
        avatar=QLabel(); avatar.setFixedSize(48,48); avatar.setPixmap(avatar_pixmap(cached_avatar(path),name,48)); row.addWidget(avatar)
        col=QVBoxLayout(); label=QLabel(name); label.setTextFormat(Qt.TextFormat.PlainText); label.setWordWrap(True); label.setStyleSheet('font-weight:600;font-size:15px;'); col.addWidget(label)
        email=QLabel(meta.get('email','')); email.setTextFormat(Qt.TextFormat.PlainText); email.setWordWrap(True); col.addWidget(email); row.addLayout(col,1)
        if i==0:row.addWidget(QLabel('Recent'))
        for child in button.findChildren(QWidget):child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        button.clicked.connect(lambda checked=False,p=path:choose(p)); avatars[str(path)]=(avatar,name,path)
        url=meta.get('picture','')
        if url.startswith('https://') and not cached_avatar(path):
            def work(p=path,u=url):
                data=fetch_avatar(p,u)
                try:photos.ready.emit(str(p),data)
                except RuntimeError:pass
            threading.Thread(target=work,daemon=True).start()
    rows.addStretch(); local=QPushButton('Continue with Default profile'); local.clicked.connect(lambda:choose(base)); layout.addWidget(local)
    cancel=QPushButton('Cancel'); cancel.clicked.connect(dialog.reject); layout.addWidget(cancel)
    if motion:
        dialog.setWindowOpacity(0.0); fade=QPropertyAnimation(dialog,b'windowOpacity',dialog); fade.setDuration(240); fade.setStartValue(0.0); fade.setEndValue(1.0); fade.setEasingCurve(QEasingCurve.Type.OutCubic); QTimer.singleShot(0,fade.start)
    dialog.exec(); return selected
