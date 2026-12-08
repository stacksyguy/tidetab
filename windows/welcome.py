"""First-run onboarding; preview never writes settings or opens authentication."""
from pathlib import Path
from PyQt6.QtCore import Qt, QPropertyAnimation, QEasingCurve
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QComboBox,QStackedWidget,QWidget,QGraphicsOpacityEffect,QMessageBox,QCheckBox)

# RELEASE CLEANUP: remove this flag and the Settings preview entry before public beta.
ENABLE_WELCOME_PREVIEW = False

def needs_welcome(base):
    return not any((base/name).exists() for name in ('welcome-complete','state.json','profile','cache','profiles'))

def show_welcome(owner, preview=False):
    d=QDialog(owner); d.setWindowTitle('Welcome to TideTab'+(' · Test preview' if preview else '')); d.resize(580,490)
    layout=QVBoxLayout(d); layout.setContentsMargins(32,24,32,24); layout.setSpacing(14)
    logo=QLabel(); logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
    logo.setPixmap(QPixmap(str(Path(__file__).parent/'assets'/'tidetab-app.png')).scaled(88,88,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)); layout.addWidget(logo)
    step=QLabel(); step.setAlignment(Qt.AlignmentFlag.AlignCenter); layout.addWidget(step)
    stack=QStackedWidget(); layout.addWidget(stack,1)
    def page(title,description):
        w=QWidget(); l=QVBoxLayout(w); l.setSpacing(12)
        h=QLabel(title); h.setStyleSheet('font-size:26px;font-weight:600'); h.setAlignment(Qt.AlignmentFlag.AlignCenter); h.setWordWrap(True); l.addWidget(h)
        text=QLabel(description); text.setWordWrap(True); text.setAlignment(Qt.AlignmentFlag.AlignCenter); l.addWidget(text); stack.addWidget(w); return l
    l=page('Welcome to TideTab','A calmer web, with living tabs, a searchable Drifted Shelf and a space of your own.'); l.addStretch()
    l=page('Make it yours','Choose your appearance. System follows your desktop preference.'); theme=QComboBox(); theme.addItems(['System','Light','Dark','Seafoam','Warm Sand','Dark Slate']); theme.setAccessibleName('Theme'); l.addWidget(theme); l.addStretch()
    l=page('Search your way','Choose the search engine used for searches and new tabs.'); engine=QComboBox(); engine.addItems(['DuckDuckGo','Google','Brave','Bing']); engine.setAccessibleName('Search engine'); l.addWidget(engine); l.addStretch()
    l=page('Your account','Register with Google, sign in with an existing account, or keep browsing locally. You can always add an account later.'); account=QComboBox(); account.addItems(['Continue locally','Sign in / register with Google']); account.setAccessibleName('Account choice'); l.addWidget(account); l.addStretch()
    l=page('Cloud sync','Optional: sync selected browsing data with your TideTab account. Cloud data is not end-to-end encrypted. You can skip this and enable sync later.'); sync=QCheckBox('Set up cloud sync (sign-in required)'); l.addWidget(sync); l.addStretch()
    l=page('Ready to browse','Your preferences are ready. Enjoy the web at your own pace.'); l.addStretch()
    if preview:
        note=QLabel('TEST PREVIEW · No settings or accounts will be changed.'); note.setWordWrap(True); layout.addWidget(note)
    footer=QHBoxLayout(); skip=QPushButton('Close preview' if preview else 'Skip setup'); back=QPushButton('Back'); nxt=QPushButton('Next'); nxt.setObjectName('primaryAction'); footer.addWidget(skip); footer.addStretch(); footer.addWidget(back); footer.addWidget(nxt); layout.addLayout(footer)
    def update(i):
        stack.setCurrentIndex(i); step.setText(f'Step {i+1} of {stack.count()}'); back.setEnabled(i>0); nxt.setText('Finish' if i==stack.count()-1 else 'Next')
        if owner.state.get('animations',True):
            if hasattr(d,'transition'): d.transition.stop(); d.transition.deleteLater()
            effect=QGraphicsOpacityEffect(stack); stack.setGraphicsEffect(effect); effect.setOpacity(.65)
            anim=QPropertyAnimation(effect,b'opacity',d); anim.setDuration(180); anim.setStartValue(.65); anim.setEndValue(1.); anim.setEasingCurve(QEasingCurve.Type.OutCubic); d.transition=anim; anim.start(QPropertyAnimation.DeletionPolicy.KeepWhenStopped)
    def advance():
        if stack.currentIndex()==stack.count()-1:d.accept()
        else:update(stack.currentIndex()+1)
    skip.clicked.connect(d.reject); back.clicked.connect(lambda:update(max(0,stack.currentIndex()-1))); nxt.clicked.connect(advance); update(0)
    result=d.exec()
    if preview:return
    if result==QDialog.DialogCode.Accepted:
        owner.state.update(theme=theme.currentText(),engine=engine.currentText()); owner.apply_theme(); owner.home()
        if not owner.save(): QMessageBox.warning(owner,'Welcome','Preferences could not be saved.'); return
    try:(owner.root/'welcome-complete').touch()
    except OSError:pass
    if result==QDialog.DialogCode.Accepted and (account.currentIndex()==1 or sync.isChecked()):
        from accounts import accounts_dialog
        if sync.isChecked():
            def authenticated(session):
                owner.connect_account(session)
                if owner.host.pending is not None:
                    owner.host.welcome_sync_requested=True
                else:
                    from PyQt6.QtCore import QTimer
                    QTimer.singleShot(0,owner.sync_dialog)
            accounts_dialog(owner,on_authenticated=authenticated)
        else: accounts_dialog(owner)
