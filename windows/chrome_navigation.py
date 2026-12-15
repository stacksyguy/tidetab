"""Nonmodal find bar and keyboard tab navigation."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QShortcut, QKeySequence
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLineEdit, QLabel, QToolButton, QFrame
from PyQt6.QtWebEngineCore import QWebEnginePage
from chrome_tab_logic import navigation_target, FindRequests

class ChromeNavigation:
    def init_chrome_navigation(self):
        self._find_view=None
        self._find_requests=FindRequests()
        self._find_bar=QFrame(self.tabs)
        self._find_bar.setObjectName('findBar')
        self._find_bar.setStyleSheet('#findBar {border:1px solid palette(mid);border-radius:8px;background:palette(window);}')
        row=QHBoxLayout(self._find_bar); row.setContentsMargins(8,4,8,4); row.setSpacing(5)
        self._find_query=QLineEdit(); self._find_query.setPlaceholderText('Find in page'); self._find_query.setAccessibleName('Find in page'); self._find_query.setMinimumWidth(110); self._find_query.setMaximumWidth(260)
        row.addWidget(self._find_query,1)
        self._find_count=QLabel(''); self._find_count.setMinimumWidth(62); self._find_count.setAlignment(Qt.AlignmentFlag.AlignCenter); row.addWidget(self._find_count)
        for glyph,tip,fn in [('↑','Previous match (Shift+Enter)',lambda:self._run_find(True)),('↓','Next match (Enter)',lambda:self._run_find()),('×','Close find (Esc)',self._close_find)]:
            button=QToolButton(); button.setText(glyph); button.setToolTip(tip); button.setAccessibleName(tip); button.setFixedSize(30,30); button.clicked.connect(lambda checked=False,f=fn:f()); row.addWidget(button)
        host=QWidget(self.tabs); layout=QHBoxLayout(host); layout.setContentsMargins(6,3,10,3); layout.addStretch(1); layout.addWidget(self._find_bar); self._find_host=host
        self.tabs.layout_.insertWidget(self.tabs.layout_.indexOf(self.tabs.content_splitter),host); host.hide()
        self._find_query.textChanged.connect(lambda _:self._run_find())
        self._find_query.returnPressed.connect(self._run_find)
        self._find_shortcuts=[]
        def bind(key,fn,parent=None,context=Qt.ShortcutContext.WidgetWithChildrenShortcut):
            s=QShortcut(QKeySequence(key),parent or self); s.setContext(context); s.activated.connect(fn); self._find_shortcuts.append(s); return s
        bind('Shift+Return',lambda:self._run_find(True),self._find_query)
        bind('Shift+Enter',lambda:self._run_find(True),self._find_query)
        self._find_escape=bind('Esc',self._close_find); self._find_escape.setEnabled(False)
        bind('Ctrl+Tab',lambda:self._navigate_tab(1))
        bind('Ctrl+Shift+Tab',lambda:self._navigate_tab(-1))
        bind('Ctrl+PgDown',lambda:self._navigate_tab(1))
        bind('Ctrl+PgUp',lambda:self._navigate_tab(-1))
        for n in range(1,10): bind(f'Ctrl+{n}',lambda n=n:self._navigate_tab(position=n))
        # Rebind the find UI when the active tab changes.
        self.tabs.currentChanged.connect(self._find_tab_changed)

    def _navigate_tab(self,step=1,position=None):
        visible=[]
        for i in range(self.tabs.count()):
            v=self.tabs.widget(i)
            if v is None or v in self.closing: continue
            if self.group_defs.get(self.group_for(v),{}).get('collapsed'): continue
            visible.append(i)
        target=navigation_target(visible,self.tabs.currentIndex(),step,position)
        if target is not None:
            self.tabs.setCurrentIndex(target)
            if self.current(): self.current().setFocus()
            self.save()

    def find_page(self):
        if not self.current(): return
        self._find_host.show(); self._find_escape.setEnabled(True)
        if hasattr(self,"_full_escape"):self._full_escape.setEnabled(False)
        self._find_tab_changed()
        self._find_query.setFocus(); self._find_query.selectAll()

    def _detach_find_view(self):
        self._find_requests.next()
        v=self._find_view; self._find_view=None
        if v is not None:
            try:
                v.loadFinished.disconnect(self._find_loaded)
                v.page().findText('')
            except (RuntimeError,TypeError): pass

    def _find_tab_changed(self,*_):
        if self._find_host.isHidden(): return
        v=self.current()
        if v is not self._find_view:
            self._detach_find_view(); self._find_view=v
            if v is not None: v.loadFinished.connect(self._find_loaded)
        self._run_find()

    def _find_loaded(self,ok):
        if ok and not self._find_host.isHidden(): self._run_find()

    def _run_find(self,back=False):
        v=self._find_view
        token=self._find_requests.next()
        if v is None or self._find_host.isHidden(): return
        query=self._find_query.text()
        self._find_count.setText('' if not query else '…')
        flags=QWebEnginePage.FindFlag.FindBackward if back else QWebEnginePage.FindFlag(0)
        def done(result):
            if not self._find_requests.accepts(token): return
            try:
                if not self._find_host.isHidden(): self._find_count.setText(f'{result.activeMatch()} / {result.numberOfMatches()}' if query else '')
            except RuntimeError: pass
        try: v.page().findText(query,flags,done)
        except RuntimeError: self._find_count.clear()

    def _close_find(self):
        self._find_host.hide(); self._find_escape.setEnabled(False); self._detach_find_view(); self._find_count.clear()
        if hasattr(self,"_full_escape"):self._full_escape.setEnabled(self._fullscreen_saved is not None)
        if self.current(): self.current().setFocus()
