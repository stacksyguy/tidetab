"""Bookmark tree, search, folder menus, and Netscape HTML exchange."""
from pathlib import Path
from PyQt6.QtCore import Qt,QTimer,QUrl,QSize,QRectF
from PyQt6.QtGui import QIcon,QPixmap,QPainter,QPen,QColor,QPainterPath
from home_page import favicon_file, favicon_key
from PyQt6.QtWidgets import *
from bookmark_model import migrate,folder_name,move_folder,safe_url,NetscapeParser,export_html,manual_url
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

def bar_icon(kind,color):
    pix=QPixmap(32,32); pix.fill(Qt.GlobalColor.transparent); pix.setDevicePixelRatio(2)
    p=QPainter(pix); p.setRenderHint(QPainter.RenderHint.Antialiasing); pen=QPen(QColor(color),1.3); pen.setCapStyle(Qt.PenCapStyle.RoundCap); pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin); p.setPen(pen); p.setBrush(Qt.BrushStyle.NoBrush)
    if kind=='folder':
        path=QPainterPath(); path.moveTo(1.5,12.5); path.lineTo(1.5,4); path.quadTo(1.5,3,2.5,3); path.lineTo(6.5,3); path.lineTo(8.5,5); path.lineTo(13.5,5); path.quadTo(14.5,5,14.5,6); path.lineTo(14.5,12.5); path.quadTo(14.5,13.5,13.5,13.5); path.lineTo(2.5,13.5); path.quadTo(1.5,13.5,1.5,12.5); p.drawPath(path)
    else:
        p.drawEllipse(QRectF(1.5,1.5,13,13)); p.drawEllipse(QRectF(5,1.5,6,13)); p.drawLine(2,8,14,8)
    p.end(); return QIcon(pix)

class BookmarkBar(QWidget):
    def __init__(self):
        super().__init__(); self.items=[]; self.end_button=None; self.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed)
    def resizeEvent(self,e):
        super().resizeEvent(e); self.reflow()
    def reflow(self):
        if not self.end_button:return
        remaining=max(0,self.width()-25-self.end_button.sizeHint().width())
        overflow=False
        for b in self.items:
            w=b.sizeHint().width()+4
            show=not overflow and w<=remaining
            b.setVisible(show)
            if show:remaining-=w
            else:overflow=True

class BookmarkTools:
    def add_bookmark_dialog(self,parent=None,folder='',on_added=None):
        migrate(self.state)
        d=QDialog(parent or self); d.setWindowTitle('Add bookmark'); d.setMinimumWidth(420)
        layout=QVBoxLayout(d); form=QFormLayout(); layout.addLayout(form)
        title=QLineEdit(); title.setPlaceholderText('Bookmark name (optional)'); title.setMaxLength(512)
        address=QLineEdit(); address.setPlaceholderText('https://example.com'); address.setMaxLength(8192)
        destination=QComboBox(); destination.addItem('Bookmarks bar','')
        for path in self.state['bookmark_folders']:destination.addItem(path,path)
        destination.setCurrentIndex(max(0,destination.findData(folder)))
        form.addRow('Name',title); form.addRow('URL',address); form.addRow('Folder',destination)
        error=QLabel(); error.setWordWrap(True); layout.addWidget(error)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel); layout.addWidget(buttons)
        def submit():
            url=manual_url(address.text()); target=destination.currentData() or ''
            if not url:
                error.setText('Enter a valid HTTP or HTTPS address.'); address.setFocus(); return
            if target and target not in self.state['bookmark_folders']:
                error.setText('That folder no longer exists. Choose another folder.'); return
            if any(b['url']==url and b.get('folder','')==target for b in self.state['bookmarks']):
                error.setText('This page is already bookmarked in that folder.'); return
            entry={'title':title.text().strip() or url,'url':url,'folder':target}
            self.state['bookmarks'].append(entry)
            if self.save() is False:
                self.state['bookmarks'].remove(entry); error.setText('Could not save the bookmark. Try again.'); return
            d.accept()
        buttons.accepted.connect(submit); buttons.rejected.connect(d.reject); address.setFocus()
        if d.exec()==QDialog.DialogCode.Accepted:
            self.refresh_bookmarks()
            if on_added:on_added()
    def bookmark_bar_menu(self,pos):
        menu=QMenu(self.bookmark_strip); menu.setObjectName('bookmarkMenu')
        menu.addAction('Add page…',lambda:self.add_bookmark_dialog())
        menu.addAction('Bookmark manager',self.bookmark_folders)
        menu.exec(self.bookmark_strip.mapToGlobal(pos))
    def update_bookmark_icon(self,url,icon):
        if icon.isNull():return
        for target in getattr(self,'bookmark_icon_targets',{}).get(favicon_key(url),[]):
            target.setIcon(icon)
    def refresh_bookmarks(self):
        if not hasattr(self,'bookmark_layout'):return
        migrate(self.state); l=self.bookmark_layout; strip=self.bookmark_strip
        if not getattr(strip,'manual_add_connected',False):
            strip.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu); strip.customContextMenuRequested.connect(self.bookmark_bar_menu); strip.manual_add_connected=True
        strip.items=[]; strip.end_button=None; self.bookmark_icon_targets={}
        while l.count():
            item=l.takeAt(0)
            if item.widget():item.widget().hide(); item.widget().deleteLater()
        fg=self.fluid.colors[2]; folder_icon=bar_icon('folder',fg); globe=bar_icon('globe',fg)
        def decorate(target,url):
            f=favicon_file(self,url); icon=QIcon(str(f)) if f and f.is_file() else globe
            target.setIcon(icon if not icon.isNull() else globe)
            self.bookmark_icon_targets.setdefault(favicon_key(url),[]).append(target)
        def open_bookmark(url):
            view=self.current()
            if view is not None:view.setUrl(QUrl(url))
            else:self.new_tab(url)
        def menu_for(parent):
            m=QMenu(parent); m.setObjectName('bookmarkMenu'); return m
        def fill(menu,parent):
            for f in self.state['bookmark_folders']:
                if f.rpartition('/')[0]==parent:
                    sub=menu_for(menu); sub.setTitle(f.rpartition('/')[2]); sub.setIcon(folder_icon); menu.addMenu(sub); fill(sub,f)
            for b in self.state['bookmarks']:
                if b.get('folder','')==parent and safe_url(b['url']):
                    action=menu.addAction(b['title'][:80],lambda checked=False,u=b['url']:open_bookmark(u)); decorate(action,b['url'])
        def button(title):
            b=QToolButton(strip); b.setText(b.fontMetrics().elidedText(title,Qt.TextElideMode.ElideRight,122)); b.setToolTip(title); b.setIconSize(QSize(16,16)); b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon); b.setAutoRaise(True); b.setCursor(Qt.CursorShape.PointingHandCursor); b.setFixedHeight(max(24,b.fontMetrics().height()+6)); return b
        saved=getattr(self,'saved_groups',{})
        for g,meta in saved.items():
            b=button(meta['name']); b.setObjectName('savedGroupChip')
            color=QColor(meta['color']); panel=QColor(self.fluid.colors[1]); ink=QColor(fg)
            def blend(a,b,t):return QColor.fromRgbF(a.redF()*(1-t)+b.redF()*t,a.greenF()*(1-t)+b.greenF()*t,a.blueF()*(1-t)+b.blueF()*t).name()
            fill_color=blend(panel,color,.32); hover_color=blend(panel,color,.46)
            b.setFixedHeight(max(19,b.fontMetrics().height()+2))
            b.setStyleSheet(f"QToolButton#savedGroupChip {{background:{fill_color};color:{ink.name()};border:0;border-radius:5px;padding:0px 6px;min-height:0px;min-width:0px;}} QToolButton#savedGroupChip:hover {{background:{hover_color};}}")
            b.setToolTip(meta['name']+' — Open saved tab group'); b.clicked.connect(lambda checked=False,k=g:self.open_saved_group(k)); b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu); b.customContextMenuRequested.connect(lambda pos,w=b,k=g:self.saved_group_menu(w,k,pos)); l.addWidget(b,0,Qt.AlignmentFlag.AlignVCenter); strip.items.append(b)
        for f in [f for f in self.state['bookmark_folders'] if '/' not in f]:
            b=button(f); b.setIcon(folder_icon); m=menu_for(b); fill(m,f); b.setMenu(m); b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup); l.addWidget(b,0,Qt.AlignmentFlag.AlignVCenter); strip.items.append(b)
        for x in [b for b in self.state['bookmarks'] if not b.get('folder') and safe_url(b['url'])]:
            b=button(x['title']); decorate(b,x['url']); b.setToolTip(x['title']+'\n'+x['url']); b.clicked.connect(lambda checked=False,u=x['url']:open_bookmark(u)); l.addWidget(b,0,Qt.AlignmentFlag.AlignVCenter); strip.items.append(b)
        l.addStretch(); b=button('All bookmarks'); b.setIcon(folder_icon); m=menu_for(b); m.addAction('Add page…',lambda:self.add_bookmark_dialog()); m.addAction('Bookmark manager',self.bookmark_folders); m.addSeparator();
        if saved:
            sub=menu_for(m); sub.setTitle('Saved tab groups'); m.addMenu(sub)
            for g,meta in saved.items():sub.addAction(meta['name'],lambda checked=False,k=g:self.open_saved_group(k))
            m.addSeparator()
        fill(m,''); b.setMenu(m); b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup); l.addWidget(b,0,Qt.AlignmentFlag.AlignVCenter); strip.end_button=b
        strip.setFixedHeight(b.height()+7); strip.setVisible(self.state.get('bookmark_bar',True) and not self.focus_active and (getattr(self,'_fullscreen_saved',None) is None or getattr(self,'_full_revealed',False))); strip.reflow(); QTimer.singleShot(0,strip.reflow)
    def bookmark_folders(self):
        migrate(self.state); d=QDialog(self); d.setWindowTitle('Bookmark manager'); d.resize(850,590); l=QVBoxLayout(d); heading(l,'Bookmark manager','Add a page by URL, create nested folders, or import bookmarks from another browser.'); search=QLineEdit(); search.setPlaceholderText('Search titles, folders and URLs'); l.addWidget(search)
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
        for buttons in [[('Add bookmark',lambda:self.add_bookmark_dialog(d,parent_of(selected()),refresh)),('New folder',create),('Edit',edit),('Move to…',move_dialog),('Delete',remove),('Open',open_selected)],[('Import HTML',import_file),('Export HTML',export_file),('Done',d.accept)]]:
            row=QHBoxLayout(); l.addLayout(row)
            for name,fn in buttons:
                b=QPushButton(name); b.clicked.connect(lambda checked=False,f=fn:f()); row.addWidget(b)
        search.textChanged.connect(refresh); tree.itemDoubleClicked.connect(lambda i,c:open_selected(i.data(0,ROLE))); refresh(); fade(self,d); d.exec()
