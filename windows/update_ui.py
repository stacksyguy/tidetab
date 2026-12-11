"""Non-blocking update checks and explicit installation/restart consent."""
import json, os, shutil, subprocess, sys, threading
from pathlib import Path
from PyQt6.QtCore import QObject,QTimer,pyqtSignal,Qt
from PyQt6.QtWidgets import QApplication,QMessageBox
from update_core import check,download,VERSION
from platform_support import data_root

class Updates(QObject):
    finished=pyqtSignal(object)
    def __init__(self,host):
        super().__init__(host); self.host=host; self.busy=False; self.pending=None; self.restart=False; self.deferred=set(); self.folder=data_root()/'updates'/str(os.getpid()); self.finished.connect(self.complete)
        self.timer=QTimer(self); self.timer.setInterval(6*60*60*1000); self.timer.timeout.connect(self.auto); self.timer.start(); QTimer.singleShot(5000,self.auto)
    def auto(self):
        report=data_root()/'updates'/'result.txt'
        if report.exists() and not QApplication.activeModalWidget():
            try:
                message=report.read_text(); report.unlink(); QMessageBox.information(self.host,'TideTab update',message)
            except OSError: pass
        self.start(False)
    def start(self,manual=True):
        if self.busy or self.pending: return
        if QApplication.activeModalWidget():
            if not manual: QTimer.singleShot(5000,self.auto)
            return
        self.run('check',check,manual)
    def run(self,kind,fn,manual=True):
        self.busy=True
        def work():
            try: result=(kind,fn(),None,manual)
            except Exception as e: result=(kind,None,str(e),manual)
            self.finished.emit(result)
        threading.Thread(target=work,daemon=True).start()
    def choice(self,title,body,yes,no):
        d=QMessageBox(self.host); d.setWindowTitle(title); d.setTextFormat(Qt.TextFormat.PlainText); d.setText(body); a=d.addButton(yes,QMessageBox.ButtonRole.AcceptRole); b=d.addButton(no,QMessageBox.ButtonRole.RejectRole); d.setDefaultButton(b); d.exec(); return d.clickedButton()==a
    def complete(self,result):
        if QApplication.activeModalWidget(): QTimer.singleShot(1000,lambda:self.complete(result)); return
        self.busy=False; kind,value,error,manual=result
        if error:
            if 'CERTIFICATE_VERIFY_FAILED' in str(error): error=str(error)+'\n\nHTTPS verification failed. Check Windows root certificates, your system clock, and any HTTPS-inspecting proxy. Install the newest TideTab package manually if needed.'
            if manual or kind=='download': QMessageBox.warning(self.host,'TideTab update',error)
            return
        if kind=='check':
            if not value:
                if manual: QMessageBox.information(self.host,'TideTab update','No newer verified package is available.')
                return
            if not manual and value['tag'] in self.deferred:return
            if self.choice('TideTab update',f"{value['tag']} is available (development releases included).",'Install update','Not now'):
                self.run('download',lambda:download(value,self.folder))
            else:self.deferred.add(value['tag'])
        else:
            self.pending=value
            if self.choice('Update verified','The SHA-256 checksum matches. '+('The Windows installer will run when TideTab closes.' if value.get('kind')=='exe' else 'The update will be applied when TideTab closes.'),'Restart now','Restart later'):
                if self.host.browser.prepare_switch():
                    self.restart=True
                    if not self.host.close(): self.restart=False
    def on_exit(self):
        if not self.pending:return
        target=Path(__file__).resolve().parent
        self.folder.mkdir(parents=True,exist_ok=True)
        for name in ('update_core.py','update_helper.py','update_guard.py'): shutil.copy2(target/name,self.folder/name)
        job=self.folder/'job.json'; job.write_text(json.dumps({'pid':os.getpid(),'base':str(data_root()),'record':self.pending,'target':str(target),'restart':self.restart,'command':[sys.executable,str(target/'main.py'),*(['--default'] if self.host.browser.root==data_root() else ['--profile',self.host.browser.root.name])]}))
        subprocess.Popen([sys.executable,str(self.folder/'update_helper.py'),str(job)],cwd=str(self.folder), **({'creationflags':subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=='nt' else {'start_new_session':True}))
