"""Debounced, asynchronous address-bar completion with stale-result rejection."""
import threading
from PyQt6.QtCore import QObject, QTimer, Qt, pyqtSignal, QEvent
from PyQt6.QtWidgets import QCompleter, QApplication
from suggestion_logic import remote_eligible, fetch_suggestions, local_suggestions, merge_suggestions

class Omnibox(QObject):
    ready=pyqtSignal(object)
    def __init__(self,browser):
        super().__init__(browser); self.browser=browser; self.address=browser.address
        self.model=browser.suggestion_model; self.completer=browser.completer
        self.completer.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        self.completer.setMaxVisibleItems(9)
        self.token=0; self.active=False; self.query=''; self.remote=[]; self.local=[]
        self.timer=QTimer(self); self.timer.setSingleShot(True); self.timer.setInterval(300); self.timer.timeout.connect(self.request)
        self.ready.connect(self.receive); self.address.installEventFilter(self)
        self.completer.activated[str].connect(self.selected)
    def edit(self,text):
        self.token+=1; self.timer.stop(); self.query=text; self.local=local_suggestions(text,self.browser.state['bookmarks']+self.browser.state['history'])
        self.remote=[]; self.show()
        if self.eligible(): self.timer.start()
    def eligible(self):
        return remote_eligible(self.query,self.browser.state['engine'],self.browser.state.get('online_suggestions',True),self.browser._chrome_private())
    def eventFilter(self,obj,event):
        if obj is self.address and event.type()==QEvent.Type.KeyPress and event.key()==Qt.Key.Key_Escape:
            self.cancel()
        return super().eventFilter(obj,event)
    def cancel(self):
        self.token+=1; self.timer.stop(); self.query=''; self.remote=[]; self.local=[]; self.completer.popup().hide(); self.model.setStringList([])
    def request(self):
        if not self.eligible() or not self.address.hasFocus() or self.query!=self.address.text(): return
        if self.active:
            self.timer.start(); return
        token,query,engine=self.token,self.query,self.browser.state['engine']; self.active=True
        def work():
            try: values=fetch_suggestions(engine,query)
            except Exception: values=[]
            try: self.ready.emit((token,query,engine,values))
            except RuntimeError: pass
        threading.Thread(target=work,daemon=True).start()
    def receive(self,result):
        self.active=False
        token,query,engine,values=result
        if token!=self.token or query!=self.query or query!=self.address.text() or engine!=self.browser.state['engine'] or not self.eligible(): return
        if not self.address.hasFocus() and not self.completer.popup().hasFocus(): return
        self.remote=values; self.show()
    def show(self):
        values=merge_suggestions(self.remote,self.local)
        self.model.setStringList(values)
        if values and self.address.hasFocus():
            self.completer.setCompletionPrefix(self.query); self.completer.complete()
        elif not values: self.completer.popup().hide()
    def selected(self,text):
        # QCompleter inserts the selected value before/around activation. Determine
        # whether it is a URL by the same strict scheme check used for local rows.
        self.browser.navigate(force_search=text in self.remote or not text.startswith(('https://','http://')), selected=text)
