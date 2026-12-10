"""Tab search and bookmark-all UI, shared across desktop platforms."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem,
    QLabel, QPushButton, QInputDialog, QMessageBox, QWidget
)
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

    def _compact_text(self, text, limit):
        text=' '.join((text or '').split())
        if len(text)<=limit: return text
        return text[:max(0,limit-1)].rstrip()+'…'

    def _search_item_widget(self, title, url, group):
        outer=QWidget()
        layout=QVBoxLayout(outer)
        layout.setContentsMargins(12,8,12,8)
        layout.setSpacing(2)

        top=QHBoxLayout()
        top.setContentsMargins(0,0,0,0)
        top.setSpacing(8)

        title_label=QLabel(self._compact_text(title or 'New tab', 88))
        title_label.setObjectName('searchTitle')
        title_label.setWordWrap(False)
        top.addWidget(title_label, 1)

        if group:
            group_label=QLabel(self._compact_text(group, 26))
            group_label.setObjectName('searchGroup')
            group_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            top.addWidget(group_label, 0)

        layout.addLayout(top)

        url_label=QLabel(self._compact_text(url or 'New tab', 92))
        url_label.setObjectName('searchUrl')
        url_label.setWordWrap(False)
        layout.addWidget(url_label)

        outer.setStyleSheet(
            '#searchTitle {font-size: 14px; font-weight: 600;}'
            '#searchUrl {font-size: 12px; color: palette(mid);}'
            '#searchGroup {font-size: 11px; color: palette(mid); padding: 1px 6px;}'
        )
        return outer

    def search_tabs(self):
        d=QDialog(self)
        d.setWindowTitle('Search tabs')
        d.resize(620,430)
        layout=QVBoxLayout(d)
        layout.setContentsMargins(14,14,14,14)
        layout.setSpacing(10)

        query=QLineEdit()
        query.setPlaceholderText('Search open tabs by title, URL or group')
        layout.addWidget(query)

        count=QLabel()
        count.setObjectName('searchCount')
        layout.addWidget(count)

        results=QListWidget()
        results.setUniformItemSizes(False)
        results.setSpacing(4)
        results.setAlternatingRowColors(False)
        layout.addWidget(results)

        button=QPushButton('Switch to tab')
        layout.addWidget(button)

        rows=self._open_tab_rows()
        matches=[]
        total=len(rows)

        def refresh():
            matches[:]=matching_tabs(rows,query.text())
            results.clear()
            for v,title,url,group in matches:
                item=QListWidgetItem()
                item.setToolTip((title or 'New tab') + ('\n'+url if url else ''))
                widget=self._search_item_widget(title,url,group)
                item.setSizeHint(widget.sizeHint())
                results.addItem(item)
                results.setItemWidget(item,widget)
            if query.text().strip():
                count.setText(f'{len(matches)} match(es) · {total} open tab(s)')
            else:
                count.setText(f'{total} open tab(s)')
            button.setEnabled(bool(matches))
            if matches:
                results.setCurrentRow(0)

        def activate():
            i=results.currentRow()
            if not 0<=i<len(matches): return
            v=matches[i][0]
            index=self.tabs.indexOf(v)
            if index<0 or v in self.closing:
                d.reject(); return
            group=self.group_defs.get(self.group_for(v))
            if group and group.get('collapsed'):
                group['collapsed']=False
                self.refresh_groups()
                index=self.tabs.indexOf(v)
            self.tabs.setCurrentIndex(index)
            self.save()
            d.accept()

        query.textChanged.connect(refresh)
        query.returnPressed.connect(activate)
        results.itemActivated.connect(lambda _:activate())
        button.clicked.connect(activate)
        refresh()
        query.setFocus()
        d.exec()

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
