"""Supabase authentication; passwords are never persisted by the client."""
import json, secrets, hashlib, base64, threading, time
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from urllib.parse import urlencode, urlparse, parse_qs
from http.server import HTTPServer, BaseHTTPRequestHandler
from PyQt6.QtCore import QObject, pyqtSignal, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QDialog,QVBoxLayout,QLabel,QLineEdit,QPushButton,QMessageBox,QCheckBox
from polish import heading,fade
URL='https://sezimkknlepavqjneqvn.supabase.co'
KEY='sb_publishable_Qf5CrpkqaUkOArAl1xtghQ_UhAPnx4T'
REDIRECT='http://127.0.0.1:8765/callback'
def request(path, data=None, token=None, method=None):
    headers={'apikey':KEY,'Content-Type':'application/json'}
    if token: headers['Authorization']='Bearer '+token
    try:
        with urlopen(Request(URL+'/auth/v1/'+path, data=json.dumps(data).encode() if data is not None else None,headers=headers,method=method),timeout=20) as r:
            return json.loads(r.read() or b'{}')
    except HTTPError as exc:
        try:
            body=json.loads(exc.read(8192)); message=body.get('msg') or body.get('message') or body.get('error_description') or body.get('error_code')
        except (ValueError,AttributeError):message=None
        raise RuntimeError(f'Authentication HTTP {exc.code}: {message or exc.reason}') from None
class Bridge(QObject):
    result=pyqtSignal(object); error=pyqtSignal(str)
def accounts_dialog(owner, on_authenticated=None):
    d=QDialog(owner); d.resize(440,420); l=QVBoxLayout(d); heading(l,'Welcome to TideTab','Sign in with an existing account, or register using Google.')
    status=QLabel(''); status.setTextFormat(__import__('PyQt6.QtCore',fromlist=['Qt']).Qt.TextFormat.PlainText); status.setWordWrap(True); l.addWidget(status)
    bridge=Bridge(d); buttons=[]; cancelled=threading.Event()
    d.finished.connect(lambda _:cancelled.set())
    def busy(on):
        for b in buttons:b.setEnabled(not on)
    def run(fn):
        busy(True); status.setText('Connecting securely…')
        def worker():
            try:
                result=fn()
                if not cancelled.is_set():bridge.result.emit(result)
            except Exception as e:
                if not cancelled.is_set():bridge.error.emit(str(e))
        threading.Thread(target=worker,daemon=True).start()
    def result(r):
        busy(False)
        try:
            (on_authenticated or owner.connect_account)(r); d.accept()
        except Exception as e: error(str(e))
    def error(s):busy(False); status.setText('Sign-in failed: '+s)
    bridge.result.connect(result); bridge.error.connect(error)
    email=QLineEdit(); email.setPlaceholderText('Email address'); email.setAccessibleName('Email address'); l.addWidget(email)
    password=QLineEdit(); password.setPlaceholderText('Password'); password.setAccessibleName('Password'); password.setEchoMode(QLineEdit.EchoMode.Password); l.addWidget(password)
    show=QCheckBox('Show password'); show.toggled.connect(lambda on:password.setEchoMode(QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password)); l.addWidget(show)
    buttons.extend([email,password,show])
    def email_auth():
        address=email.text().strip(); pw=password.text()
        if '@' not in address or not pw:
            status.setText('Enter your email address and password.'); return
        def authenticate():
            r=request('token?grant_type=password',{'email':address,'password':pw})
            if not r.get('refresh_token') or not r.get('user'):
                raise RuntimeError('No session returned. Sign in with an existing confirmed account.')
            return r
        run(authenticate)
    b=QPushButton('Sign in'); b.clicked.connect(lambda:email_auth()); l.addWidget(b); buttons.append(b)
    password.returnPressed.connect(lambda:email_auth() if password.isEnabled() else None)
    l.addWidget(QLabel('Or continue with Google'))
    def google():
        verifier=secrets.token_urlsafe(48); challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('='); received=[]
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                p=urlparse(self.path)
                if p.path!='/callback':self.send_error(404);return
                if self.headers.get('Host') != '127.0.0.1:8765' or p.netloc or p.scheme or len(p.query)>8192:
                    self.send_error(400); return
                params=parse_qs(p.query)
                codes=params.get('code',[])
                if len(codes)!=1 or not codes[0] or 'error' in params:
                    self.send_error(400); return
                received.append(params)
                self.send_response(200); self.send_header('Cache-Control','no-store'); self.send_header('Content-Type','text/plain; charset=utf-8'); self.send_header('Referrer-Policy','no-referrer'); self.end_headers(); self.wfile.write(b'Return to TideTab to finish signing in.')
            def setup(self):
                self.request.settimeout(3)
                super().setup()
            def log_message(self,*args):pass
        try:server=HTTPServer(('127.0.0.1',8765),Handler); server.timeout=.5
        except OSError as e:error(str(e));return
        link=URL+'/auth/v1/authorize?'+urlencode({'provider':'google','redirect_to':REDIRECT,'code_challenge':challenge,'code_challenge_method':'s256'})
        if not QDesktopServices.openUrl(QUrl(link)):server.server_close();error('Could not open system browser');return
        def wait():
            with server:
                deadline=time.monotonic()+180
                while not received and not cancelled.is_set() and time.monotonic()<deadline:server.handle_request()
            if cancelled.is_set() or not received or not received[0].get('code'):raise RuntimeError('Google sign-in cancelled, timed out, or not configured')
            return request('token?grant_type=pkce',{'auth_code':received[0]['code'][0],'code_verifier':verifier})
        run(wait)
    b=QPushButton('Continue with Google'); b.setObjectName('primaryAction'); b.clicked.connect(google); l.addWidget(b); buttons.append(b)
    b=QPushButton('Continue locally'); b.clicked.connect(d.reject); l.addWidget(b); fade(owner,d); return d.exec() == QDialog.DialogCode.Accepted


def password_dialog(owner):
    if owner.account_private or not owner.account_meta or not owner.account_session:
        QMessageBox.information(owner,'TideTab password','Sign in to your TideTab account first. If reconnecting, wait a moment and try again.'); return
    d=QDialog(owner); d.setWindowTitle('Set TideTab password'); l=QVBoxLayout(d)
    heading(l,'Set TideTab password','Use a new password, not your Google password. This enables email login for your existing account.')
    fields=[]
    for label in ('New password','Confirm password'):
        field=QLineEdit(); field.setPlaceholderText(label); field.setAccessibleName(label); field.setEchoMode(QLineEdit.EchoMode.Password); l.addWidget(field); fields.append(field)
    status=QLabel(); status.setWordWrap(True); status.setTextFormat(__import__('PyQt6.QtCore',fromlist=['Qt']).Qt.TextFormat.PlainText); l.addWidget(status)
    save=QPushButton('Save password'); l.addWidget(save); cancel=QPushButton('Cancel'); l.addWidget(cancel); cancel.clicked.connect(d.reject)
    bridge=Bridge(d); cancelled=threading.Event(); d.finished.connect(lambda _:cancelled.set())
    def done(result):
        QMessageBox.information(d,'Password saved','You can now sign in with your email and new TideTab password.'); d.accept()
    def error(message):
        status.setText(message); save.setEnabled(True)
    bridge.result.connect(done); bridge.error.connect(error)
    def submit():
        pw=fields[0].text()
        if len(pw)<8 or pw!=fields[1].text():
            status.setText('Use at least 8 characters and enter the same password twice.'); return
        token=(owner.account_session or {}).get('access_token')
        if not token: error('Sign in again first.'); return
        save.setEnabled(False); status.setText('Saving securely…')
        def work():
            try:
                result=request('user',{'password':pw},token=token,method='PUT')
                if not cancelled.is_set():bridge.result.emit(result)
            except Exception as exc:
                if not cancelled.is_set():bridge.error.emit(str(exc))
        threading.Thread(target=work,daemon=True).start()
    save.clicked.connect(submit); d.exec()
