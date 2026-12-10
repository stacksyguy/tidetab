"""Per-origin site permissions and per-host zoom."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog,QVBoxLayout,QFormLayout,QLabel,QComboBox,QPushButton,QDialogButtonBox,QMessageBox,QInputDialog
from site_logic import PERMISSIONS,origin_key,zoom_value,permission_decision

class SiteControls:
    def apply_site_zoom(self,view,url):
        view.setZoomFactor(zoom_value(self.state['site_zoom'],url.toString()))
    def store_site_zoom(self,view,factor):
        key=origin_key(view.url().toString(),True)
        if key:
            if factor==1.0: self.state['site_zoom'].pop(key,None)
            else: self.state['site_zoom'][key]=factor
            for other in self.findChildren(type(view)):
                if origin_key(other.url().toString(),True)==key: other.setZoomFactor(factor)
            self.save()
    def handle_site_permission(self,p):
        origin=origin_key(p.origin().toString()); kind=p.permissionType().name
        if not origin or not p.isValid(): p.deny(); return
        rules=self.state['site_permissions']; decision=permission_decision(rules,origin,kind)
        if decision=='Allow': p.grant(); return
        if decision=='Block': p.deny(); return
        label=PERMISSIONS.get(kind,'Camera and microphone' if kind=='MediaAudioVideoCapture' else kind)
        d=QMessageBox(self); d.setWindowTitle('Website permission'); d.setTextFormat(Qt.TextFormat.PlainText)
        d.setText(f'{origin}\n\nAllow access to {label.lower()}?')
        yes=d.addButton('Allow once',QMessageBox.ButtonRole.AcceptRole)
        no=d.addButton('Block once',QMessageBox.ButtonRole.RejectRole); d.setDefaultButton(no)
        always=never=None
        if kind in PERMISSIONS or kind=='MediaAudioVideoCapture':
            always=d.addButton('Always allow',QMessageBox.ButtonRole.ActionRole)
            never=d.addButton('Always block',QMessageBox.ButtonRole.ActionRole)
        d.exec(); button=d.clickedButton()
        if not p.isValid(): return
        if button is not None and button in (always,never):
            row=rules.setdefault(origin,{})
            if not isinstance(row,dict): row={}; rules[origin]=row
            for k in (('MediaAudioCapture','MediaVideoCapture') if kind=='MediaAudioVideoCapture' else (kind,)):
                row[k]='Allow' if button==always else 'Block'
            self.save()
        if button is not None and button in (yes,always): p.grant()
        else: p.deny()
    def site_permissions_dialog(self,origin=None):
        if origin is None:
            v=self.current(); origin=origin_key(v.url().toString()) if v else ''
        if not origin:
            QMessageBox.information(self,'Site permissions','Open an HTTP or HTTPS website first.'); return
        d=QDialog(self); d.setWindowTitle('Site permissions'); l=QVBoxLayout(d)
        label=QLabel(origin); label.setTextFormat(Qt.TextFormat.PlainText); label.setWordWrap(True); l.addWidget(label)
        info=QLabel('Choose how TideTab handles future requests. Reload the website after changing a permission; existing media streams may need to be stopped separately.'); info.setWordWrap(True); l.addWidget(info)
        form=QFormLayout(); l.addLayout(form); boxes={}
        for key,name in PERMISSIONS.items():
            box=QComboBox(); box.addItems(['Ask','Allow','Block']); box.setCurrentText(permission_decision(self.state['site_permissions'],origin,key)); form.addRow(name,box); boxes[key]=box
        reset=QPushButton('Reset all to Ask'); reset.clicked.connect(lambda: [b.setCurrentText('Ask') for b in boxes.values()]); l.addWidget(reset)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel); buttons.accepted.connect(d.accept); buttons.rejected.connect(d.reject); l.addWidget(buttons)
        if d.exec()!=QDialog.DialogCode.Accepted: return
        row={key:b.currentText() for key,b in boxes.items() if b.currentText()!='Ask'}
        if row: self.state['site_permissions'][origin]=row
        else: self.state['site_permissions'].pop(origin,None)
        self.save()
    def manage_site_permissions(self):
        origins=sorted(k for k in self.state['site_permissions'] if origin_key(k)==k)
        v=self.current(); current=origin_key(v.url().toString()) if v else ''
        if current and current not in origins: origins.insert(0,current)
        if not origins:
            QMessageBox.information(self,'Site permissions','No site permissions saved.'); return
        value,ok=QInputDialog.getItem(self,'Site permissions','Choose a website:',origins,0,False)
        if ok: self.site_permissions_dialog(value)
