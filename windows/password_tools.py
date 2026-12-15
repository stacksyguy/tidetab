"""Explicit password management and user-triggered fill for the current site."""
from PyQt6.QtCore import Qt
from PyQt6.QtWebEngineCore import QWebEngineScript
from PyQt6.QtWidgets import QDialog,QFormLayout,QLineEdit,QDialogButtonBox,QMessageBox,QLabel
from password_logic import secure_origin,credential_id,read_credential,write_credential,fill_script,read_accounts,delete_account
from platform_support import secret
from library_logic import indexed_origins,update_origin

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

    def _manage_password_dialog(self,target=None):
        if target is None:target=self._password_target()
        if not target:return
        view,origin,key=target
        try: existing=read_credential(secret,key)
        except Exception:
            QMessageBox.warning(self,'Passwords','Secure storage is unavailable. Unlock or configure your operating system keyring.');return
        if existing:
            self._remember_password_origin(origin,True)
            from PyQt6.QtWidgets import QInputDialog
            accounts=read_accounts(secret,key)
            options=['Add another account']+[f'Account {i+1}: '+(r['username'] or '(no username)') for i,r in enumerate(accounts)]
            choice,ok=QInputDialog.getItem(self,'Password manager','Choose account',options,0,False)
            if not ok:return
            existing=accounts[options.index(choice)-1] if choice!=options[0] else None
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
                if QMessageBox.question(d,'Delete login','Delete this saved account?')!=QMessageBox.StandardButton.Yes:return
                try: remaining=delete_account(secret,key,existing['username'])
                except Exception: QMessageBox.warning(d,'Passwords','Could not remove saved login.');return
                self._remember_password_origin(origin,remaining);d.reject()
            remove.clicked.connect(delete)
        def save():
            try:
                if existing and user.text()!=existing['username']:
                    raise ValueError('Use Add another account to save a different username.')
                if not existing and any(r['username']==user.text() for r in read_accounts(secret,key)):
                    raise ValueError('Choose the existing account to replace its password.')
                write_credential(secret,key,user.text(),password.text())
            except Exception: QMessageBox.warning(d,'Passwords','Could not save login. Enter a password and ensure the system keyring is available.');return
            self._remember_password_origin(origin,True);d.accept()
        buttons.accepted.connect(save);buttons.rejected.connect(d.reject);d.exec()
    def fill_password(self):
        target=self._password_target()
        if not target:return
        view,origin,key=target
        try:
            rows=read_accounts(secret,key)
            entry=rows[0] if rows else None
            if len(rows)>1:
                from PyQt6.QtWidgets import QInputDialog
                labels=[f'Account {i+1}: '+(r['username'] or '(no username)') for i,r in enumerate(rows)]
                choice,ok=QInputDialog.getItem(self,'Fill saved login','Choose account',labels,0,False)
                if not ok:return
                entry=rows[labels.index(choice)]
        except Exception: QMessageBox.warning(self,'Passwords','Secure storage is unavailable.');return
        if not entry: QMessageBox.information(self,'Passwords','No saved login for this website. Use Password manager to add one.');return
        if self.current() is not view or secure_origin(view.url().toString())!=origin:return
        def done(ok):
            if not ok: self.statusBar().showMessage('No compatible same-site login form found.',5000)
        view.page().runJavaScript(fill_script(origin,entry['username'],entry['password']),int(QWebEngineScript.ScriptWorldId.ApplicationWorld.value),done)

    def _remember_password_origin(self,origin,present):
        try:
            update_origin(self.state,origin,present)
            if not self.save():raise OSError('Index save failed')
        except Exception:
            self.statusBar().showMessage('Password vault updated, but local library index could not be saved.',5000)
    def password_library(self):
        if self._chrome_private():
            QMessageBox.information(self,'Passwords','Password library is unavailable in private windows.');return
        try:
            from PyQt6.QtWidgets import QVBoxLayout,QListWidget,QPushButton
            d=QDialog(self);d.setWindowTitle('Saved passwords');d.resize(500,400);layout=QVBoxLayout(d)
            note=QLabel('Saved websites on this profile. Previously saved logins appear after opening Password manager on their website. Passwords remain in the system keyring.');note.setWordWrap(True);layout.addWidget(note)
            entries=QListWidget();layout.addWidget(entries);edit=QPushButton('Manage selected login');layout.addWidget(edit)
            def refresh():
                entries.clear();entries.addItems(indexed_origins(self.state));edit.setEnabled(entries.count()>0)
                if entries.count():entries.setCurrentRow(0)
            def manage():
                item=entries.currentItem()
                if item is None:return
                origin=item.text()
                try:self._manage_password_dialog((None,origin,credential_id(self.root,origin)))
                except Exception:QMessageBox.warning(d,'Passwords','Could not open saved login.')
                refresh()
            edit.clicked.connect(manage);entries.itemActivated.connect(lambda _:manage());refresh();d.exec()
        except Exception:QMessageBox.warning(self,'Passwords','Could not open the password library.')
