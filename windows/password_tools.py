"""Explicit password management and user-triggered fill for the current site."""
from PyQt6.QtCore import Qt
from PyQt6.QtWebEngineCore import QWebEngineScript
from PyQt6.QtWidgets import QDialog,QFormLayout,QLineEdit,QDialogButtonBox,QMessageBox,QLabel
from password_logic import secure_origin,credential_id,read_credential,write_credential,fill_script
from platform_support import secret

class PasswordTools:
    def _password_target(self):
        if self._chrome_private():
            QMessageBox.information(self,'Passwords','Passwords are unavailable in private windows.'); return None
        view=self.current()
        origin=secure_origin(view.url().toString()) if view is not None else None
        if not origin:
            QMessageBox.information(self,'Passwords','Open an HTTPS website first.'); return None
        return view,origin,credential_id(self.root,origin)
    def manage_password(self):
        try:
            self._manage_password_dialog()
        except Exception:
            QMessageBox.warning(self,'Passwords','Could not open the password manager. Your saved credentials have not been changed.')

    def _manage_password_dialog(self):
        target=self._password_target()
        if not target:return
        view,origin,key=target
        try: existing=read_credential(secret,key)
        except Exception:
            QMessageBox.warning(self,'Passwords','Secure storage is unavailable. Unlock or configure your operating system keyring.');return
        d=QDialog(self);d.setWindowTitle('Password manager');layout=QFormLayout(d)
        website=QLabel(origin); website.setTextFormat(Qt.TextFormat.PlainText)
        layout.addRow('Website',website)
        user=QLineEdit();user.setText(existing['username'] if existing else '')
        password=QLineEdit();password.setEchoMode(QLineEdit.EchoMode.Password);password.setPlaceholderText('Enter password to save or replace')
        layout.addRow('Username',user);layout.addRow('Password',password)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);layout.addRow(buttons)
        if existing:
            remove=buttons.addButton('Delete saved login',QDialogButtonBox.ButtonRole.DestructiveRole)
            def delete():
                if QMessageBox.question(d,'Delete login','Delete the saved login for this website?')!=QMessageBox.StandardButton.Yes:return
                try: secret('clear',key)
                except Exception: QMessageBox.warning(d,'Passwords','Could not remove saved login.');return
                d.reject()
            remove.clicked.connect(delete)
        def save():
            try: write_credential(secret,key,user.text(),password.text())
            except Exception: QMessageBox.warning(d,'Passwords','Could not save login. Enter a password and ensure the system keyring is available.');return
            d.accept()
        buttons.accepted.connect(save);buttons.rejected.connect(d.reject);d.exec()
    def fill_password(self):
        target=self._password_target()
        if not target:return
        view,origin,key=target
        try: entry=read_credential(secret,key)
        except Exception: QMessageBox.warning(self,'Passwords','Secure storage is unavailable.');return
        if not entry: QMessageBox.information(self,'Passwords','No saved login for this website. Use Password manager to add one.');return
        if self.current() is not view or secure_origin(view.url().toString())!=origin:return
        def done(ok):
            if not ok: self.statusBar().showMessage('No compatible same-site login form found.',5000)
        view.page().runJavaScript(fill_script(origin,entry['username'],entry['password']),int(QWebEngineScript.ScriptWorldId.ApplicationWorld.value),done)
