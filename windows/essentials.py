from PyQt6.QtCore import Qt,QUrl
from PyQt6.QtWidgets import QMenu,QToolButton,QInputDialog,QMessageBox,QWidget,QHBoxLayout,QLabel
from urllib.parse import quote_plus

class Essentials:
    def init_essentials(self):
        self.fluid.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.fluid.customContextMenuRequested.connect(self.tab_menu)
        self.site_button=QToolButton(); self.site_button.setText('ⓘ'); self.site_button.setToolTip('Site information'); self.site_button.clicked.connect(self.site_info)
        self.bar.insertWidget(self.nav_actions['Save'],self.site_button)
        from bookmark_ui import BookmarkBar
        self.bookmark_strip=BookmarkBar(); self.bookmark_strip.setObjectName("bookmarkStrip"); self.bookmark_layout=QHBoxLayout(self.bookmark_strip); self.bookmark_layout.setContentsMargins(5,2,8,5); self.bookmark_layout.setSpacing(4)
        self.tabs.layout_.insertWidget(2,self.bookmark_strip)
        self.refresh_bookmarks()
        self.menus['Library'].add_item('Toggle bookmarks bar',self.toggle_bookmarks)
        self.menus['Library'].add_item('Edit current bookmark',self.edit_bookmark)
        self.menus['Menu'].add_item('Site information',self.site_info)
        self.menus['Menu'].add_item('Restore tabs on startup',self.toggle_restore)
        for name,back in [('Back',True),('Forward',False)]:
            b=self.bar.widgetForAction(self.nav_actions[name]); b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu); b.customContextMenuRequested.connect(lambda p,w=b,k=back:self.navigation_menu(w,p,k))
    def toggle_restore(self):
        self.state['restore_tabs']=not self.state.get('restore_tabs',True); self.save(); self.statusBar().showMessage('Restore tabs on startup: '+('On' if self.state['restore_tabs'] else 'Off'),3000)
    def tab_menu(self,p):
        group=self.fluid.header_at(p)
        if group is not None:self.group_menu(self.fluid,group,p); return
        i=self.fluid.tabAt(p); v=self.tabs.widget(i) if i>=0 else None
        if v is None:return
        m=QMenu(self); m.addAction('Duplicate tab',lambda:self.new_tab(v.url().toString())); m.addAction('Unmute tab' if v.page().isAudioMuted() else 'Mute tab',lambda:v.page().setAudioMuted(not v.page().isAudioMuted()))
        def pin(): self.tabs.setCurrentIndex(self.tabs.indexOf(v)); self.pin()
        m.addAction('Unpin tab' if v in self.pinned else 'Pin tab',pin)
        def move_visible(delta):
            i=self.tabs.indexOf(v); j=i+delta
            while 0<=j<self.tabs.count() and not self.fluid.isTabVisible(j):j+=delta
            if 0<=j<self.tabs.count() and (self.tabs.widget(j) in self.pinned)==(v in self.pinned):self.fluid.slide_move(i,j); self.refresh_groups(); self.save()
        m.addAction('Move left',lambda:move_visible(-1))
        m.addAction('Move right',lambda:move_visible(1))
        self.add_group_menu(m,v)
        m.addSeparator(); m.addAction('Close tab',lambda:self.close_tab(self.tabs.indexOf(v)))
        def close_others(right=False):
            for w in [self.tabs.widget(j) for j in range(self.tabs.count()) if j!=i and (not right or j>i)]:
                if w not in self.pinned:self.close_tab(self.tabs.indexOf(w))
        m.addAction('Close other unpinned tabs',lambda:close_others()); m.addAction('Close unpinned tabs to the right',lambda:close_others(True)); m.exec(self.fluid.mapToGlobal(p))
    def site_info(self):
        v=self.current()
        if not v:return
        u=v.url(); scheme=u.scheme(); msg='HTTPS address (not a guarantee of site safety)' if scheme=='https' else 'Unencrypted HTTP address' if scheme=='http' else 'Local or internal page'
        dialog=QMessageBox(self); dialog.setWindowTitle('Site information'); dialog.setTextFormat(Qt.TextFormat.PlainText); dialog.setText(f'{u.host() or scheme}\n\n{msg}\n\n{u.toDisplayString()}'); settings=dialog.addButton('Site permissions',QMessageBox.ButtonRole.ActionRole); settings.setEnabled(scheme in ('http','https')); dialog.addButton(QMessageBox.StandardButton.Close); dialog.exec()
        if dialog.clickedButton()==settings:
            from site_logic import origin_key
            self.site_permissions_dialog(origin_key(u.toString()))
    def navigation_menu(self,b,p,back):
        v=self.current()
        if not v:return
        h=v.history(); entries=h.backItems(15) if back else h.forwardItems(15); m=QMenu(self)
        for item in (reversed(entries) if back else entries):m.addAction(item.title() or item.url().toString(),lambda checked=False,x=item:h.goToItem(x))
        if not entries:m.addAction('No history').setEnabled(False)
        m.exec(b.mapToGlobal(p))
    def refresh_bookmarks(self):
        if not hasattr(self,'bookmark_layout'):return
        l=self.bookmark_layout
        while l.count():
            item=l.takeAt(0)
            if item.widget():item.widget().deleteLater()
        for x in self.state['bookmarks'][:8]:
            b=QToolButton(); b.setText(x['title'][:22]); b.setToolTip(x['url']); b.clicked.connect(lambda checked=False,u=x['url']:self.new_tab(u)); l.addWidget(b)
        b=QToolButton(); b.setText('All bookmarks'); b.clicked.connect(lambda:self.shelf('bookmarks')); l.addWidget(b); l.addStretch(); self.bookmark_strip.setVisible(self.state.get('bookmark_bar',True) and not self.focus_active)
    def toggle_bookmarks(self):
        self.state['bookmark_bar']=not self.state.get('bookmark_bar',True); self.refresh_bookmarks(); self.save()
    def edit_bookmark(self):
        v=self.current()
        if not v:return
        x=next((x for x in self.state['bookmarks'] if x['url']==v.url().toString()),None)
        if x is None:self.bookmark(); return
        title,ok=QInputDialog.getText(self,'Edit bookmark','Name:',text=x['title'])
        if ok and title.strip():x['title']=title.strip(); self.save(); self.refresh_bookmarks()
