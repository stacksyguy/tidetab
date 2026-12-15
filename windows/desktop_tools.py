"""Fullscreen, printing and conservative temporary-tab cleanup."""
import sys, tempfile, weakref, time
from pathlib import Path
from PyQt6 import sip
from PyQt6.QtCore import Qt, QTimer, QUrl, QMarginsF
from PyQt6.QtGui import QShortcut, QKeySequence, QCursor, QPageLayout, QPageSize, QPageRanges
from PyQt6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QComboBox,QLineEdit,QDoubleSpinBox,QFileDialog,QMessageBox,QApplication)
from PyQt6.QtWebEngineCore import QWebEnginePage,QWebEngineSettings,QWebEngineProfile
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtPrintSupport import QPrinter,QPrintDialog
from desktop_logic import page_ranges,temporary_download,google_landing,google_session_cookie,restored_mode

class DesktopTools:
    def init_desktop_tools(self):
        self._browser_full=False; self._site_full=None; self._fullscreen_saved=None; self._full_revealed=False
        self._full_timer=QTimer(self); self._full_timer.setInterval(120); self._full_timer.timeout.connect(self._fullscreen_tick)
        self._full_hint=QPushButton('Exit fullscreen (F11)',self); self._full_hint.hide(); self._full_hint.clicked.connect(self.exit_fullscreen)
        self._full_hint_timer=QTimer(self); self._full_hint_timer.setSingleShot(True); self._full_hint_timer.timeout.connect(self._full_hint.hide)
        self._desktop_shortcuts=[]
        for key,fn in [('F11',self.toggle_fullscreen),('Ctrl+P',self.print_preview)]+([('Ctrl+Meta+F',self.toggle_fullscreen)] if sys.platform=='darwin' else []):
            s=QShortcut(QKeySequence(key),self); s.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut); s.activated.connect(fn); self._desktop_shortcuts.append(s)
        self._full_escape=QShortcut(QKeySequence('Esc'),self); self._full_escape.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut); self._full_escape.activated.connect(self.exit_fullscreen); self._full_escape.setEnabled(False)
        self.tabs.currentChanged.connect(self._fullscreen_tab_changed)
        self.profile.cookieStore().cookieAdded.connect(self._google_cookie_added)
        self.menus['Menu'].add_item('Fullscreen',self.toggle_fullscreen)
        self.menus['Menu'].add_item('Print / Save as PDF',self.print_preview)

    def configure_desktop_view(self,v):
        v.settings().setAttribute(QWebEngineSettings.WebAttribute.FullScreenSupportEnabled,True)
        v.page().fullScreenRequested.connect(lambda req:self._site_fullscreen(v,req))
        v.page().windowCloseRequested.connect(lambda:self._popup_self_close(v))
        v.page().printRequested.connect(lambda:self.print_preview(v) if self.current() is v else None)
        v.loadStarted.connect(lambda: setattr(v,'_google_landing_loaded',False))
        v.loadFinished.connect(lambda ok:self._temporary_loaded(v,ok))

    def toggle_fullscreen(self):
        if self._site_full is not None: self.exit_fullscreen(); return
        self._browser_full=not self._browser_full; self._apply_fullscreen()

    def exit_fullscreen(self):
        self._browser_full=False
        v=self._site_full; self._site_full=None
        if v is not None and not sip.isdeleted(v): v.page().triggerAction(QWebEnginePage.WebAction.ExitFullScreen)
        self._apply_fullscreen()

    def _site_fullscreen(self,v,request):
        if request.toggleOn():
            if self.current() is not v or not hasattr(self,'_full_timer') or v in self.closing: request.reject(); return
            self._site_full=v; request.accept(); self._apply_fullscreen()
        else:
            request.accept()
            if getattr(self,"_site_full",None) is v: self._site_full=None; self._apply_fullscreen()

    def _fullscreen_tab_changed(self,*_):
        if self._site_full is not None and self.current() is not self._site_full:
            v=self._site_full; self._site_full=None
            if not sip.isdeleted(v): v.page().triggerAction(QWebEnginePage.WebAction.ExitFullScreen)
            self._apply_fullscreen()

    def _fullscreen_chrome(self,reveal):
        self._full_revealed=reveal
        visible=reveal and not self.focus_active
        self.tabs.strip_host.setVisible(visible); self.bar.setVisible(visible); self.wave.setVisible(visible)
        self.refresh_bookmarks(); self.statusBar().setVisible(False)
        dock=getattr(self,'dev_dock',None)
        if dock is not None: dock.hide()

    def _apply_fullscreen(self):
        active=restored_mode(self._browser_full,self._site_full is not None)
        if active and self._fullscreen_saved is None:
            self.close_lens()
            dock=getattr(self,'dev_dock',None)
            self._fullscreen_saved=(self.host.windowState(),self.statusBar().isHidden(),bool(dock and dock.isVisible()),bool(self.split_view and self.split_view.isVisible()))
            if not self._find_host.isHidden(): self._close_find()
            for menu in self.menus.values(): menu.hide()
            if self.download_popup: self.download_popup.hide()
            self._full_started=time.monotonic(); self.host.showFullScreen(); self._fullscreen_chrome(False);
            if self.split_view is not None: self.split_view.hide()
            self._full_timer.start()
            self._full_hint.adjustSize(); self._full_hint.move(max(0,(self.width()-self._full_hint.width())//2),10); self._full_hint.show(); self._full_hint.raise_(); self._full_hint_timer.start(3500)
        elif active:
            self._fullscreen_chrome(False)
        elif self._fullscreen_saved is not None:
            state,status_hidden,dock_visible,split_visible=self._fullscreen_saved; self._fullscreen_saved=None
            self._full_timer.stop(); self._full_hint_timer.stop(); self._full_hint.hide()
            self.host.setWindowState(state); self.host.show()
            self.tabs.strip_host.setVisible(not self.focus_active); self.bar.setVisible(not self.focus_active); self.wave.setVisible(not self.focus_active); self.refresh_bookmarks(); self.statusBar().setVisible(not status_hidden)
            dock=getattr(self,'dev_dock',None)
            if dock is not None: dock.setVisible(dock_visible)
            if self.split_view is not None: self.split_view.setVisible(split_visible)
        self._full_escape.setEnabled(active and self._find_host.isHidden())
        if self.current(): self.current().setFocus()

    def _fullscreen_tick(self):
        if self._fullscreen_saved is None:return
        if not self.host.isFullScreen():
            if time.monotonic()-self._full_started>2: self.exit_fullscreen()
            return
        pos=self.mapFromGlobal(QCursor.pos()); inside=0<=pos.x()<self.width()
        reveal=self._browser_full and self._site_full is None and inside and 0<=pos.y()<(125 if self._full_revealed else 5)
        if self.address.hasFocus() or any(m.isVisible() for m in self.menus.values()): reveal=self._browser_full and self._site_full is None
        if reveal!=self._full_revealed:self._fullscreen_chrome(reveal)
        self._full_escape.setEnabled(self._find_host.isHidden())

    def new_popup_tab(self,opener,kind):
        v=self.new_tab(); v._temporary_popup=True; v._temporary_opener=weakref.ref(opener); v._temporary_committed=False
        if kind==QWebEnginePage.WebWindowType.WebBrowserBackgroundTab and self.tabs.indexOf(opener)>=0:self.tabs.setCurrentIndex(self.tabs.indexOf(opener))
        return v

    def _temporary_loaded(self,v,ok):
        if ok and getattr(v,'_temporary_popup',False) and v.url().scheme() not in ('','about'):
            v._temporary_committed=True
        if getattr(v,'_google_signin',False):
            v._google_landing_loaded=bool(ok and google_landing(v.url().toString())); self._maybe_finish_google(v)

    def open_google_signin(self,url):
        opener=self.current(); v=self.new_tab(); v._temporary_popup=True; v._temporary_opener=weakref.ref(opener) if opener else lambda:None
        v._google_signin=True; v._google_cookie=False; v._google_landing_loaded=False; v._temporary_committed=False; v.setUrl(QUrl(url)); return v

    def _google_cookie_added(self,cookie):
        if not google_session_cookie(bytes(cookie.name()),cookie.domain()):return
        for i in range(self.tabs.count()):
            v=self.tabs.widget(i)
            if getattr(v,'_google_signin',False) and (v.url().host()=='accounts.google.com' or google_landing(v.url().toString())):
                v._google_cookie=True
                self._maybe_finish_google(v)

    def _maybe_finish_google(self,v):
        if getattr(v,'_google_signin',False) and getattr(v,'_google_cookie',False) and getattr(v,'_google_landing_loaded',False) and google_landing(v.url().toString()) and not v.loading:
            self._close_temporary(v)

    def keep_temporary_tab(self,v):
        if v is not None:
            v._temporary_popup=False; v._google_signin=False

    def _popup_self_close(self,v):
        if getattr(v,'_temporary_popup',False):
            active=next((r for r,_ in self.downloads if not r.isFinished() and r.page() is v.page()),None)
            self._close_temporary(v,active)

    def _close_temporary(self,v,download=None):
        if self.retiring or sip.isdeleted(v) or self.tabs.indexOf(v)<0 or v in self.closing or v in self.pinned or self.group_for(v):return
        opener=getattr(v,'_temporary_opener',lambda:None)()
        if v is self.current() and opener is not None and not sip.isdeleted(opener) and self.tabs.indexOf(opener)>=0 and opener not in self.closing:
            self.tabs.setCurrentIndex(self.tabs.indexOf(opener))
        if download is not None and not download.isFinished():v._retained_download=download
        self.close_tab(self.tabs.indexOf(v),remember=False)

    def cleanup_download_tab(self,req):
        page=req.page(); v=next((self.tabs.widget(i) for i in range(self.tabs.count()) if self.tabs.widget(i).page() is page),None) if page is not None else None
        if v is None or self.tabs.indexOf(v)<0:return
        if temporary_download(getattr(v,'_temporary_popup',False),getattr(v,'_temporary_committed',False),v in self.pinned,bool(self.group_for(v)),req.isSavePageDownload(),req.state().name):
            self._close_temporary(v,req)

    def dispose_closed_view(self,v):
        req=getattr(v,'_retained_download',None)
        if req is None or req.isFinished():v.stop(); v.deleteLater(); return
        v.hide(); v.setParent(self)
        def finished(*_):
            if req.isFinished():
                try: req.stateChanged.disconnect(finished)
                except (RuntimeError,TypeError): pass
                if not sip.isdeleted(v):v.deleteLater()
        req.stateChanged.connect(finished)
        finished()

    def print_preview(self,view=None):
        v=view or self.current()
        if v is None:return
        if getattr(self,"_fullscreen_saved",None) is not None:self.exit_fullscreen()
        dialog=PrintPreview(self,v); dialog.exec(); dialog.dispose()

class PrintPreview(QDialog):
    def __init__(self,owner,source):
        super().__init__(owner); self.owner=owner; self.source=source; self.setWindowTitle('Print preview'); self.resize(1000,720)
        self.temp=tempfile.TemporaryDirectory(prefix='tidetab-print-'); self.pdf=None; self.serial=0; self.closed=False; self.printer=None
        outer=QVBoxLayout(self); controls=QHBoxLayout(); outer.addLayout(controls)
        self.paper=QComboBox(); self.paper.addItems(['A4','Letter','Legal','A3','A5']); controls.addWidget(QLabel('Paper')); controls.addWidget(self.paper)
        self.orientation=QComboBox(); self.orientation.addItems(['Portrait','Landscape']); controls.addWidget(self.orientation)
        self.margin=QDoubleSpinBox(); self.margin.setRange(0,35); self.margin.setValue(10); self.margin.setSuffix(' mm'); controls.addWidget(QLabel('Margins')); controls.addWidget(self.margin)
        self.pages=QLineEdit(); self.pages.setPlaceholderText('All pages'); self.pages.setToolTip('Example: 1-3, 5'); controls.addWidget(QLabel('Pages')); controls.addWidget(self.pages)
        self.refresh=QPushButton('Preview'); controls.addWidget(self.refresh); self.refresh.clicked.connect(self.generate)
        self.profile=QWebEngineProfile(self); self.profile.downloadRequested.connect(lambda req:req.cancel()); self.preview=QWebEngineView(self); self.preview.setPage(QWebEnginePage(self.profile,self.preview)); self.preview.settings().setAttribute(QWebEngineSettings.WebAttribute.PdfViewerEnabled,True); outer.addWidget(self.preview,1)
        self.status=QLabel(''); outer.addWidget(self.status); buttons=QHBoxLayout(); outer.addLayout(buttons); buttons.addStretch()
        self.save=QPushButton('Save as PDF'); self.print_button=QPushButton('Print…'); cancel=QPushButton('Close')
        for b in (self.save,self.print_button,cancel):buttons.addWidget(b)
        self.save.clicked.connect(self.save_pdf); self.print_button.clicked.connect(self.print_native); cancel.clicked.connect(self.reject)
        for widget,signal in ((self.paper,self.paper.currentIndexChanged),(self.orientation,self.orientation.currentIndexChanged),(self.margin,self.margin.valueChanged),(self.pages,self.pages.textChanged)):
            signal.connect(self.invalidate)
        self.generate()
    def invalidate(self,*_):
        self.serial+=1; self.pdf=None; self.save.setEnabled(False); self.print_button.setEnabled(False); self.status.setText('Settings changed. Select Preview to regenerate.')
    def layout_settings(self):
        ranges=QPageRanges()
        for a,b in page_ranges(self.pages.text()):ranges.addRange(a,b)
        m=self.margin.value(); size=QPageSize(getattr(QPageSize.PageSizeId,self.paper.currentText())); orientation=getattr(QPageLayout.Orientation,self.orientation.currentText())
        layout=QPageLayout(size,orientation,QMarginsF(m,m,m,m),QPageLayout.Unit.Millimeter)
        if not layout.isValid():raise ValueError('Invalid page layout.')
        return layout,ranges
    def generate(self):
        self.invalidate(); token=self.serial
        try:layout,ranges=self.layout_settings()
        except ValueError as e:self.status.setText(str(e)); return
        if sip.isdeleted(self.source):self.status.setText('The original tab was closed.'); return
        self.status.setText('Generating preview…'); self.refresh.setEnabled(False)
        def ready(data):
            if self.closed or sip.isdeleted(self):return
            self.refresh.setEnabled(True)
            if token!=self.serial:return
            raw=bytes(data)
            if not raw.startswith(b'%PDF-'):self.status.setText('Could not generate a PDF for this page.'); return
            try:
                self.pdf=Path(self.temp.name)/f'preview-{token}.pdf'; self.pdf.write_bytes(raw)
                self.preview.setUrl(QUrl.fromLocalFile(str(self.pdf)))
                self.save.setEnabled(True); self.print_button.setEnabled(True); self.status.setText('Preview ready.')
            except OSError as exc:self.pdf=None; self.status.setText(str(exc))
        try:self.source.page().printToPdf(ready,layout,ranges)
        except (RuntimeError,TypeError) as e:self.refresh.setEnabled(True); self.status.setText(str(e))
    def save_pdf(self):
        if self.pdf is None:return
        path,_=QFileDialog.getSaveFileName(self,'Save webpage as PDF','page.pdf','PDF files (*.pdf)')
        if not path:return
        if not path.lower().endswith('.pdf'):
            path+='.pdf'
            if Path(path).exists() and QMessageBox.question(self,'Replace PDF?', 'Replace the existing PDF?')!=QMessageBox.StandardButton.Yes:return
        try:Path(path).write_bytes(self.pdf.read_bytes()); self.status.setText('Saved '+path)
        except OSError as e:QMessageBox.warning(self,'Save PDF',str(e))
    def print_native(self):
        if self.pdf is None or self.printer is not None or sip.isdeleted(self.source):return
        layout,ranges=self.layout_settings(); printer=QPrinter(QPrinter.PrinterMode.HighResolution); printer.setPageLayout(layout); printer.setPageRanges(ranges)
        chooser=QPrintDialog(printer,self)
        if chooser.exec()!=QDialog.DialogCode.Accepted:return
        self.printer=printer; self.print_button.setEnabled(False); self.save.setEnabled(False); self.refresh.setEnabled(False); self.status.setText('Printing…')
        def done(ok):
            if sip.isdeleted(self):return
            try:self.source.printFinished.disconnect(done)
            except (RuntimeError,TypeError):pass
            self.printer=None; self.refresh.setEnabled(True); self.print_button.setEnabled(self.pdf is not None); self.save.setEnabled(self.pdf is not None); self.status.setText('Print job submitted.' if ok else 'Printing failed.')
        self.source.printFinished.connect(done); self.source.print(printer)
    def reject(self):
        if self.printer is not None:return
        super().reject()
    def closeEvent(self,event):
        if self.printer is not None:event.ignore(); return
        super().closeEvent(event)
    def dispose(self):
        self.closed=True; self.preview.stop(); sip.delete(self.preview); sip.delete(self.profile); self.temp.cleanup(); self.deleteLater()
