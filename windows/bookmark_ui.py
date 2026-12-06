"""Bookmark tree, search, folder menus, and Netscape HTML exchange."""
from pathlib import Path
from PyQt6.QtCore import Qt,QTimer
from PyQt6.QtWidgets import *
from bookmark_model import migrate,folder_name,move_folder,safe_url,NetscapeParser,export_html
from polish import heading,fade
ROLE=Qt.ItemDataRole.UserRole

class BookmarkTree(QTreeWidget):
    def __init__(self,move):
        super().__init__(); self.move=move; self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove); self.setDefaultDropAction(Qt.DropAction.MoveAction); self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    def dropEvent(self,e):
        source=self.currentItem(); target=self.itemAt(e.position().toPoint())
        if source and source is not target:
            dest=target.data(0,ROLE) if target else ('folder','')
            if dest and dest[0]=='folder':
                source_data=source.data(0,ROLE); parent=dest[1]; e.accept(); QTimer.singleShot(0,lambda:self.move(source_data,parent)); return
        e.ignore()

class BookmarkTools:
    def refresh_bookmarks(self):
        if not hasattr(self,'bookmark_layout'):return
        migrate(self.state); l=self.bookmark_layout
        while l.count():
            item=l.takeAt(0)
            if item.widget():item.widget().hide(); item.widget().deleteLater()
        def fill(menu,parent):
            for f in self.state['bookmark_folders']:
                if f.rpartition('/')[0]==parent:fill(menu.addMenu(f.rpartition('/')[2]),f)
            for b in self.state['bookmarks']:
                if b.get('folder','')==parent and safe_url(b['url']):menu.addAction(b['title'][:80],lambda checked=False,u=b['url']:self.new_tab(u))
        roots=[f for f in self.state['bookmark_folders'] if '/' not in f]
        for f in roots[:6]:
            b=QToolButton(); b.setText('▸ '+f[:22]); m=QMenu(b); fill(m,f); b.setMenu(m); b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup); l.addWidget(b)
        for x in [b for b in self.state['bookmarks'] if not b.get('folder') and safe_url(b['url'])][:max(0,8-len(roots[:6]))]:
            b=QToolButton(); b.setText(x['title'][:22]); b.setToolTip(x['url']); b.clicked.connect(lambda checked=False,u=x['url']:self.new_tab(u)); l.addWidget(b)
        b=QToolButton(); b.setText('All bookmarks'); b.clicked.connect(self.bookmark_folders); l.addWidget(b); l.addStretch(); self.bookmark_strip.setVisible(self.state.get('bookmark_bar',False) and not self.focus_active)
    def bookmark_folders(self):
        migrate(self.state); d=QDialog(self); d.setWindowTitle('Bookmark manager'); d.resize(850,590); l=QVBoxLayout(d); heading(l,'Bookmark manager','Create nested folders, drag items into folders, or import bookmarks from another browser.'); search=QLineEdit(); search.setPlaceholderText('Search titles, folders and URLs'); l.addWidget(search)
        tree=BookmarkTree(lambda item,parent:move(item,parent)); tree.setHeaderLabels(['Name','Address']); tree.header().setSectionResizeMode(0,QHeaderView.ResizeMode.ResizeToContents); tree.header().setStretchLastSection(True); l.addWidget(tree,1)
        def selected():return tree.currentItem().data(0,ROLE) if tree.currentItem() else None
        def refresh():
            migrate(self.state); tree.clear(); q=search.text().casefold(); nodes={}; root=QTreeWidgetItem(tree,['Bookmarks','']); root.setData(0,ROLE,('folder','')); root.setFlags(root.flags() & ~Qt.ItemFlag.ItemIsDragEnabled); nodes['']=root
            for f in self.state['bookmark_folders']:
                parent,_,name=f.rpartition('/'); n=QTreeWidgetItem(nodes[parent],[name,'']); n.setData(0,ROLE,('folder',f)); nodes[f]=n
            for i,b in enumerate(self.state['bookmarks']):
                if q not in (b['title']+' '+b['url']+' '+b.get('folder','')).casefold():continue
                n=QTreeWidgetItem(nodes.get(b.get('folder',''),root),[b['title'],b['url']]); n.setData(0,ROLE,('bookmark',i)); n.setFlags(n.flags() & ~Qt.ItemFlag.ItemIsDropEnabled)
            tree.expandAll(); tree.setCurrentItem(root)
        def commit():self.save(); self.refresh_bookmarks(); refresh()
        def parent_of(item):
            if not item:return ''
            return item[1] if item[0]=='folder' else self.state['bookmarks'][item[1]].get('folder','')
        def create():
            parent=parent_of(selected()); name,ok=QInputDialog.getText(d,'New folder','Folder name'); name=folder_name(name)
            path='/'.join(filter(None,[parent,name]))
            if ok and name and len(path)<=2048 and path.count('/')<32 and path not in self.state['bookmark_folders']:self.state['bookmark_folders'].append(path); commit()
        def move(item,parent):
            if not item:return
            kind,value=item
            if kind=='folder':
                if not value:return
                dst='/'.join(filter(None,[parent,value.rpartition('/')[2]]))
                if not move_folder(self.state,value,dst):return
            else:self.state['bookmarks'][value]['folder']=parent
            commit()
        def move_dialog():
            item=selected()
            if not item:return
            paths=['']+self.state['bookmark_folders']; labels=['(Root)']+['Folder: '+x for x in paths[1:]]; n,ok=QInputDialog.getItem(d,'Move item','Destination',labels,0,False)
            if ok:move(item,paths[labels.index(n)])
        def edit():
            item=selected()
            if not item:return
            kind,value=item
            if kind=='folder':
                if not value:return
                parent,_,old=value.rpartition('/'); name,ok=QInputDialog.getText(d,'Rename folder','Name',text=old); name=folder_name(name)
                if ok and name and move_folder(self.state,value,'/'.join(filter(None,[parent,name]))):commit()
            else:
                b=self.state['bookmarks'][value]; title,ok=QInputDialog.getText(d,'Edit bookmark','Name',text=b['title'])
                if not ok or not title.strip():return
                url,ok=QInputDialog.getText(d,'Edit bookmark','URL',text=b['url'])
                if ok and safe_url(url):b.update(title=title.strip(),url=url); commit()
                elif ok:QMessageBox.warning(d,'Invalid URL','Only HTTP and HTTPS bookmarks are supported.')
        def remove():
            item=selected()
            if not item:return
            kind,value=item
            if kind=='folder':
                if not value:return
                if QMessageBox.question(d,'Delete folder','Delete this folder and its subfolders? Bookmarks inside will be moved to its parent.')!=QMessageBox.StandardButton.Yes:return
                matches=lambda p:p==value or p.startswith(value+'/'); self.state['bookmark_folders']=[f for f in self.state['bookmark_folders'] if not matches(f)]
                for b in self.state['bookmarks']:
                    if matches(b.get('folder','')):b['folder']=value.rpartition('/')[0]
            else:del self.state['bookmarks'][value]
            commit()
        def open_selected(item=None):
            item=item or selected()
            if item and item[0]=='bookmark':
                u=self.state['bookmarks'][item[1]]['url']
                if safe_url(u):self.new_tab(u)
        def import_file():
            path,_=QFileDialog.getOpenFileName(d,'Import bookmarks','','HTML bookmarks (*.html *.htm);;All files (*)')
            if not path:return
            try:
                p=Path(path)
                if p.stat().st_size>20_000_000:raise ValueError('File exceeds 20 MB')
                parser=NetscapeParser(); parser.feed(p.read_text(encoding='utf-8-sig',errors='replace')); parser.close()
                if any(len(f)>2048 or f.count('/')>=32 for f in parser.folders):raise ValueError('Folder nesting or path length exceeds the supported limit')
                existing={(b['url'],b.get('folder','')) for b in self.state['bookmarks']}; count=0
                for b in parser.bookmarks:
                    key=(b['url'],b['folder'])
                    if key not in existing:self.state['bookmarks'].append(b); existing.add(key); count+=1
                self.state['bookmark_folders'].extend(parser.folders); commit(); QMessageBox.information(d,'Import complete',f'Imported {count} new bookmarks.')
            except (OSError,ValueError,RecursionError) as e:QMessageBox.warning(d,'Import failed',str(e))
        def export_file():
            path,_=QFileDialog.getSaveFileName(d,'Export bookmarks','bookmarks.html','HTML bookmarks (*.html)')
            if not path:return
            try:Path(path).write_text(export_html(self.state),encoding='utf-8')
            except (OSError,RecursionError) as e:QMessageBox.warning(d,'Export failed',str(e))
        for buttons in [[('New folder',create),('Edit',edit),('Move to…',move_dialog),('Delete',remove),('Open',open_selected)],[('Import HTML',import_file),('Export HTML',export_file),('Done',d.accept)]]:
            row=QHBoxLayout(); l.addLayout(row)
            for name,fn in buttons:
                b=QPushButton(name); b.clicked.connect(lambda checked=False,f=fn:f()); row.addWidget(b)
        search.textChanged.connect(refresh); tree.itemDoubleClicked.connect(lambda i,c:open_selected(i.data(0,ROLE))); refresh(); fade(self,d); d.exec()
