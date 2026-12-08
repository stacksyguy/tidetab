"""Tab search and bookmark-all UI, shared across desktop platforms."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog,QVBoxLayout,QLineEdit,QListWidget,QListWidgetItem,QLabel,QPushButton,QInputDialog,QMessageBox
from chrome_tab_logic import matching_tabs, bookmark_batch

class ChromeTabTools:
    def _open_tab_rows(self):
        rows=[]
        for i in range(self.tabs.count()):
            v=self.tabs.widget(i)
            if v is None or v in self.closing: continue
            group=self.group_defs.get(self.group_for(v),{}).get('name','')
            url=v.url().toString()
            if self._chrome_is_home(v): url=''
            rows.append((v,v.title() or 'New tab',url,group))
        return rows

    def search_tabs(self):
        d=QDialog(self); d.setWindowTitle('Search tabs'); d.resize(580,420)
        layout=QVBoxLayout(d); query=QLineEdit(); query.setPlaceholderText('Search open tabs by title, URL or group'); layout.addWidget(query)
        count=QLabel(); layout.addWidget(count); results=QListWidget(); results.setUniformItemSizes(True); layout.addWidget(results)
        button=QPushButton('Switch to tab'); layout.addWidget(button)
        rows=self._open_tab_rows(); matches=[]
        def refresh():
            matches[:]=matching_tabs(rows,query.text()); results.clear()
            for v,title,url,group in matches:
                item=QListWidgetItem(title+('  ·  '+group if group else '')+'\n'+(url or 'New tab')); item.setToolTip(url)
                results.addItem(item)
            count.setText(f'{len(matches)} open tab(s)'); button.setEnabled(bool(matches))
            if matches: results.setCurrentRow(0)
        def activate():
            i=results.currentRow()
            if not 0<=i<len(matches): return
            v=matches[i][0]; index=self.tabs.indexOf(v)
            if index<0 or v in self.closing: d.reject(); return
            group=self.group_defs.get(self.group_for(v))
            if group and group.get('collapsed'):
                group['collapsed']=False; self.refresh_groups(); index=self.tabs.indexOf(v)
            self.tabs.setCurrentIndex(index); self.save(); d.accept()
        query.textChanged.connect(refresh); query.returnPressed.connect(activate); results.itemActivated.connect(lambda _:activate()); button.clicked.connect(activate)
        refresh(); query.setFocus(); d.exec()

    def bookmark_all_tabs(self):
        if self._chrome_private():
            QMessageBox.information(self,'Bookmark all tabs','Bookmark all tabs is unavailable in private windows.'); return
        rows=[(title,url) for _,title,url,_ in self._open_tab_rows()]
        name,ok=QInputDialog.getText(self,'Bookmark all tabs','New bookmark folder:',text='Open tabs')
        if not ok: return
        try: folder,entries=bookmark_batch(rows,name,self.state['bookmark_folders'])
        except ValueError as exc: QMessageBox.warning(self,'Bookmark all tabs',str(exc)); return
        self.state['bookmark_folders'].append(folder); self.state['bookmarks'].extend(entries)
        if not self.save():
            self.state['bookmark_folders'].remove(folder); del self.state['bookmarks'][-len(entries):]; return
        self.refresh_bookmarks(); self.statusBar().showMessage(f'Bookmarked {len(entries)} pages in {folder}',4000)
