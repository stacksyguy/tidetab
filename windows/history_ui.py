import time
from urllib.parse import urlsplit
from PyQt6.QtCore import Qt, QSize, QTimer, QPropertyAnimation, QEasingCurve
from PyQt6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,QPushButton,QListWidget,QListWidgetItem,QAbstractItemView,QMessageBox,QStyledItemDelegate,QStyle,QApplication)
from PyQt6.QtGui import QColor,QFont,QFontMetrics,QPainter,QPalette

class HistoryDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QSize(100, 34 if index.data(Qt.ItemDataRole.UserRole) is None else max(76, option.fontMetrics.height()*2+26))
    def paint(self,p,option,index):
        p.save(); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=option.rect.adjusted(3,2,-3,-2); entry=index.data(Qt.ItemDataRole.UserRole)
        fg=option.palette.color(QPalette.ColorRole.Text); muted=QColor(fg); muted.setAlpha(165)
        if entry is None:
            f=QFont(option.font); f.setBold(True); p.setFont(f); p.setPen(muted); p.drawText(r.adjusted(12,0,0,0),int(Qt.AlignmentFlag.AlignVCenter),index.data()); p.restore(); return
        if option.state & (QStyle.StateFlag.State_Selected|QStyle.StateFlag.State_MouseOver):
            c=QColor('#159c91'); c.setAlpha(55 if option.state & QStyle.StateFlag.State_Selected else 23); p.setPen(Qt.PenStyle.NoPen); p.setBrush(c); p.drawRoundedRect(r,12,12)
        host=urlsplit(entry.get('url','')).hostname or 'Page'; stamp=entry.get('time'); clock=time.strftime('%H:%M',time.localtime(stamp)) if stamp else ''
        p.setFont(option.font); fm=QFontMetrics(option.font); p.setPen(muted); p.drawText(r.adjusted(0,0,-14,0),int(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter),clock)
        icon=r.adjusted(12, (r.height()-36)//2,0,0); icon.setWidth(36); icon.setHeight(36); c=QColor('#159c91'); c.setAlpha(45); p.setBrush(c); p.setPen(Qt.PenStyle.NoPen); p.drawRoundedRect(icon,11,11); p.setPen(fg); p.drawText(icon,int(Qt.AlignmentFlag.AlignCenter),host[0].upper())
        left=r.left()+60; width=max(0,r.width()-60-fm.horizontalAdvance(clock)-34); f=QFont(option.font); f.setBold(True); p.setFont(f); p.setPen(fg); y=r.center().y()-3; p.drawText(left,y,QFontMetrics(f).elidedText(entry.get('title') or host,Qt.TextElideMode.ElideRight,width)); p.setFont(option.font); p.setPen(muted); p.drawText(left,y+fm.height()+4,fm.elidedText(entry.get('url',''),Qt.TextElideMode.ElideRight,width)); p.restore()

def show_history(browser):
    d=QDialog(browser); d.setWindowTitle('Browsing history'); d.resize(850,650); d.setMinimumSize(480,380)
    bg,panel,fg,muted,accent=browser.fluid.colors
    d.setStyleSheet(browser.styleSheet()+f'''QDialog {{background:{bg};}} QListWidget#historyList {{background:{panel};border:0;border-radius:16px;outline:0;}} QListWidget#historyList::item {{padding:0;border:0;}} QScrollBar:vertical {{background:transparent;width:9px;margin:4px 0;}} QScrollBar::handle:vertical {{background:{accent};border-radius:4px;min-height:32px;}} QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}} QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {{background:transparent;}} QPushButton#clearAll {{color:#d96a70;border:1px solid #b75d64;border-radius:12px;padding:9px 15px;}} QPushButton#clearAll:hover {{background:#713d43;color:white;}}''')
    l=QVBoxLayout(d); l.setContentsMargins(24,22,24,20); l.setSpacing(12)
    header=QHBoxLayout(); heading=QLabel('Browsing history'); f=heading.font(); f.setPointSize(f.pointSize()+8); f.setBold(True); heading.setFont(f); header.addWidget(heading); header.addStretch(); clear=QPushButton('Clear all history'); clear.setObjectName('clearAll'); header.addWidget(clear); l.addLayout(header)
    subtitle=QLabel('Find and revisit pages you have explored.'); subtitle.setStyleSheet(f'color:{muted}'); l.addWidget(subtitle)
    search=QLineEdit(); search.setPlaceholderText('Search history by title or website…'); search.setClearButtonEnabled(True); l.addWidget(search)
    items=QListWidget(); items.setObjectName('historyList'); items.setItemDelegate(HistoryDelegate(items)); items.setMouseTracking(True); items.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection); items.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel); items.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); l.addWidget(items,1)
    empty=QLabel(); empty.setAlignment(Qt.AlignmentFlag.AlignCenter); empty.setStyleSheet(f'color:{muted};padding:30px'); l.addWidget(empty,1)
    footer=QHBoxLayout(); count=QLabel(); count.setStyleSheet(f'color:{muted}'); footer.addWidget(count); footer.addStretch(); remove=QPushButton('Remove selected'); footer.addWidget(remove); close=QPushButton('Done'); footer.addWidget(close); l.addLayout(footer)
    def selection(): remove.setEnabled(bool(items.selectedItems()))
    def refresh():
        items.clear(); q=search.text().casefold().strip(); last=None; n=0
        for x in browser.state['history']:
            if q not in (x.get('title','')+' '+x.get('url','')).casefold(): continue
            stamp=x.get('time'); day=time.strftime('%Y-%m-%d',time.localtime(stamp)) if stamp else 'Earlier visits'
            if day!=last:
                label='Today' if day==time.strftime('%Y-%m-%d') else 'Yesterday' if day==time.strftime('%Y-%m-%d',time.localtime(time.time()-86400)) else day
                h=QListWidgetItem(label); h.setFlags(Qt.ItemFlag.NoItemFlags); items.addItem(h); last=day
            item=QListWidgetItem(); item.setData(Qt.ItemDataRole.UserRole,x); item.setToolTip(x.get('url','')); items.addItem(item); n+=1
        items.setVisible(n>0); empty.setVisible(n==0); empty.setText('No matching pages. Try another search.' if q else 'Your history is clear.\nNew visits will appear here.'); count.setText(f'{n:,} visits shown · {len(browser.state["history"]):,} total'); clear.setEnabled(bool(browser.state['history'])); selection()
    def delete_selected():
        for item in items.selectedItems():
            x=item.data(Qt.ItemDataRole.UserRole)
            if x in browser.state['history']: browser.state['history'].remove(x)
        browser.save(); refresh()
    def clear_all():
        if QMessageBox.question(d,'Clear all history?','Remove every saved browsing history entry? This cannot be undone. Bookmarks and downloads will remain.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)==QMessageBox.StandardButton.Yes:
            browser.state['history'].clear(); browser.closed.clear(); browser.save(); search.clear(); refresh()
    def open_item(item):
        x=item.data(Qt.ItemDataRole.UserRole)
        if x: browser.new_tab(x['url']); d.accept()
    timer=QTimer(d); timer.setSingleShot(True); timer.setInterval(100); timer.timeout.connect(refresh); search.textChanged.connect(lambda _:timer.start()); items.itemSelectionChanged.connect(selection); items.itemActivated.connect(open_item); remove.clicked.connect(delete_selected); clear.clicked.connect(clear_all); close.clicked.connect(d.accept); refresh()
    if browser.state.get('animations',True):
        d.setWindowOpacity(0); anim=QPropertyAnimation(d,b'windowOpacity',d); anim.setDuration(180); anim.setStartValue(0.0); anim.setEndValue(1.0); anim.setEasingCurve(QEasingCurve.Type.OutCubic); QTimer.singleShot(0,anim.start)
    d.exec()
