from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFontDatabase
from PyQt6.QtWidgets import QDockWidget, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPlainTextEdit, QLineEdit, QPushButton, QFileDialog, QMessageBox, QWidget, QToolButton
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings, QWebEngineScript
from PyQt6.QtWebEngineWidgets import QWebEngineView
from pathlib import Path

class DevToolsMixin:
    def open_devtools(self, view=None, inspect=False):
        view = view or self.current()
        if view is None: return
        if not hasattr(self, 'dev_dock'):
            dock = self.dev_dock = QDockWidget('Developer Tools', self)
            dock.setObjectName('developerTools')
            header=QWidget(dock); row=QHBoxLayout(header); row.setContentsMargins(8,3,5,3)
            row.addWidget(QLabel('Developer Tools')); row.addStretch()
            floating=QToolButton(header); floating.setText('↗'); floating.setToolTip('Detach / dock developer tools'); floating.clicked.connect(lambda:dock.setFloating(not dock.isFloating())); row.addWidget(floating)
            close=QPushButton('×  Close',header); close.setAccessibleName('Close developer tools'); close.setToolTip('Close developer tools (F12)'); close.setMinimumHeight(30); close.clicked.connect(dock.hide); row.addWidget(close)
            dock.setTitleBarWidget(header)
            self.dev_view = QWebEngineView(dock)
            self.dev_view.setPage(QWebEnginePage(self.profile, self.dev_view))
            self.dev_view.page().windowCloseRequested.connect(dock.hide)
            dock.setWidget(self.dev_view)
            dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea | Qt.DockWidgetArea.BottomDockWidgetArea)
            self.dev_view.loadFinished.connect(lambda ok: self.sync_devtools_theme() if ok else None)
            self.sync_devtools_theme()
            self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
            dock.visibilityChanged.connect(self.dev_visibility)
            self.dev_target = None
        if self.dev_target is not view:
            self.detach_devtools()
            self.dev_target = view
            view.page().setDevToolsPage(self.dev_view.page())
        self.dev_dock.show()
        if not self.dev_dock.isFloating() and self.dockWidgetArea(self.dev_dock) in (Qt.DockWidgetArea.RightDockWidgetArea, Qt.DockWidgetArea.LeftDockWidgetArea):
            self.resizeDocks([self.dev_dock], [max(340, int(self.width()*0.40))], Qt.Orientation.Horizontal)
        self.sync_devtools_theme()
        if inspect:
            view.page().triggerAction(QWebEnginePage.WebAction.InspectElement)
    def sync_devtools_theme(self):
        if not hasattr(self, 'dev_view'): return
        page = self.dev_view.page()
        dark = self.browser_dark()
        attr = getattr(QWebEngineSettings.WebAttribute, 'ForceDarkMode', None)
        if attr is not None: page.settings().setAttribute(attr, False)
        from PyQt6.QtGui import QColor
        page.setBackgroundColor(QColor('#202124' if dark else '#ffffff'))
        theme = 'dark' if dark else 'default'
        script = """(async () => {
          if (!['devtools:', 'chrome-devtools:'].includes(location.protocol)) return;
          const theme = '%s';
          try {
            const Common = await import('./core/common/common.js');
            Common.Settings.Settings.instance().moduleSetting('ui-theme').set(theme);
          } catch (e) {
            document.documentElement.classList.toggle('theme-with-dark-background', theme === 'dark');
            document.documentElement.style.colorScheme = theme === 'dark' ? 'dark' : 'light';
          }
        })();""" % theme
        scripts = page.scripts()
        old = scripts.find('TideTabDevToolsTheme')
        for item in old: scripts.remove(item)
        hook = QWebEngineScript(); hook.setName('TideTabDevToolsTheme')
        hook.setInjectionPoint(QWebEngineScript.InjectionPoint.Deferred)
        hook.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld.value)
        hook.setSourceCode(script); scripts.insert(hook)
        page.runJavaScript(script)

    def detach_devtools(self):
        target = getattr(self,'dev_target',None)
        self.dev_target = None
        if target is not None:
            target.page().setDevToolsPage(None)
    def dev_visibility(self, visible):
        if not visible: self.detach_devtools()
    def toggle_devtools(self):
        if getattr(self,'dev_dock',None) is not None and self.dev_dock.isVisible(): self.dev_dock.hide()
        else: self.open_devtools()
    def view_source(self, view=None):
        view = view or self.current()
        if view is None: return
        url = view.url().toString()
        if view.url().scheme() in ('http','https','file'):
            self.new_tab('view-source:'+url)
        else:
            view.page().toHtml(lambda html:self.show_dom_source(url,html))
    def show_dom_source(self,url,html):
        d=QDialog(self); d.setWindowTitle('Document HTML'); d.resize(900,650)
        layout=QVBoxLayout(d); label=QLabel('Live document HTML · '+url); label.setTextFormat(Qt.TextFormat.PlainText); label.setWordWrap(True); layout.addWidget(label)
        editor=QPlainTextEdit(); editor.setReadOnly(True); editor.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)); editor.setPlainText(html); layout.addWidget(editor)
        d.exec()
    def zoom_page(self, delta=0):
        v=self.current()
        if v:
            factor=1.0 if not delta else max(.25,min(5.0,round(v.zoomFactor()+delta,2)))
            v.setZoomFactor(factor); self.store_site_zoom(v,factor); self.statusBar().showMessage(f'Zoom: {factor:.0%}',1800)
    def copy_page_link(self):
        from PyQt6.QtWidgets import QApplication
        if self.current(): QApplication.clipboard().setText(self.current().url().toString()); self.statusBar().showMessage('Page link copied',1800)
