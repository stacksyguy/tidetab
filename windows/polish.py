from PyQt6.QtCore import Qt,QTimer,QPropertyAnimation,QEasingCurve
from PyQt6.QtWidgets import *
from PyQt6.QtGui import QFont
from history_ui import HistoryDelegate

def fade(browser,d):
    if browser.state.get('animations',True):
        d.setWindowOpacity(0); a=QPropertyAnimation(d,b'windowOpacity',d); a.setDuration(230); a.setStartValue(0.0); a.setEndValue(1.0); a.setEasingCurve(QEasingCurve.Type.OutCubic); d._tide_fade=a; QTimer.singleShot(0,a.start)

def heading(layout,title,subtitle):
    h=QLabel(title); h.setStyleSheet('font-size:27px;font-weight:600;'); layout.addWidget(h)
    s=QLabel(subtitle); s.setWordWrap(True); s.setStyleSheet('padding-bottom:6px;'); layout.addWidget(s)

def library(browser,key):
    drift=key=='drift'; title='Drifted shelf' if drift else 'Bookmarks'
    d=QDialog(browser); d.setWindowTitle(title); d.resize(820,610); d.setMinimumSize(460,360)
    l=QVBoxLayout(d); l.setContentsMargins(24,22,24,20); l.setSpacing(12)
    heading(l,title,'Restore pages that drifted out of your workspace.' if drift else 'Keep your favorite places close at hand.')
    search=QLineEdit(); search.setPlaceholderText('Search by title or website…'); search.setClearButtonEnabled(True); l.addWidget(search)
    items=QListWidget(); items.setObjectName('fluidList'); items.setItemDelegate(HistoryDelegate(items)); items.setMouseTracking(True); items.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel); items.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); items.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection); l.addWidget(items,1)
    empty=QLabel(); empty.setAlignment(Qt.AlignmentFlag.AlignCenter); l.addWidget(empty,1)
    footer=QHBoxLayout(); count=QLabel(); footer.addWidget(count); footer.addStretch(); rename=QPushButton('Rename'); remove=QPushButton('Remove selected'); op=QPushButton('Restore tab' if drift else 'Open page'); op.setObjectName('primaryAction'); done=QPushButton('Done');
    for b in (rename,remove,op,done):footer.addWidget(b)
    rename.setVisible(not drift); l.addLayout(footer)
    def selected():return [i.data(Qt.ItemDataRole.UserRole) for i in items.selectedItems()]
    def selection():
        n=len(selected()); rename.setEnabled(n==1); op.setEnabled(n==1); remove.setEnabled(n>0)
    def refresh():
        items.clear(); q=search.text().strip().casefold()
        for x in browser.state[key]:
            if q not in (x.get('title','')+' '+x.get('url','')).casefold():continue
            i=QListWidgetItem(); i.setData(Qt.ItemDataRole.UserRole,x); i.setToolTip(x['url']); items.addItem(i)
        n=items.count(); items.setVisible(n>0); empty.setVisible(n==0); empty.setText('No matching pages.' if q else 'No archived pages yet.' if drift else 'No bookmarks yet. Press Ctrl+D to save a page.'); count.setText(f'{n} pages'); selection()
    def open_item(x):
        v=browser.new_tab(x['url'])
        if drift:browser.restore_drift_group(v,x); browser.state[key].remove(x); browser.save()
        d.accept()
    def delete():
        for x in selected():browser.state[key].remove(x)
        browser.save(); browser.refresh_bookmarks(); refresh()
    def edit():
        x=selected()[0]; name,ok=QInputDialog.getText(d,'Rename bookmark','Name:',text=x['title'])
        if ok and name.strip():
            idx=browser.state[key].index(x); browser.state[key][idx]['title']=name.strip(); browser.save(); browser.refresh_bookmarks(); refresh()
    timer=QTimer(d); timer.setSingleShot(True); timer.setInterval(90); timer.timeout.connect(refresh); search.textChanged.connect(lambda _:timer.start()); items.itemSelectionChanged.connect(selection); items.itemActivated.connect(lambda i:open_item(i.data(Qt.ItemDataRole.UserRole))); op.clicked.connect(lambda:open_item(selected()[0])); remove.clicked.connect(delete); rename.clicked.connect(edit); done.clicked.connect(d.accept); refresh(); fade(browser,d); d.exec()

def reading(browser,text,title,subtitle):
    d=QDialog(browser); d.setWindowTitle(title); d.resize(780,650); l=QVBoxLayout(d); l.setContentsMargins(24,22,24,20); l.setSpacing(12); heading(l,title,subtitle)
    t=QPlainTextEdit(text or 'No readable text'); t.setReadOnly(True); t.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth); t.setStyleSheet('font-size:17px;padding:18px;'); l.addWidget(t,1)
    if browser.state.get('reading_font') and browser.reading_family():
        font=QFont(t.font()); font.setFamily(browser.reading_family()); t.setFont(font)
    row=QHBoxLayout(); row.addStretch(); copy=QPushButton('Copy text'); copy.clicked.connect(lambda:QApplication.clipboard().setText(t.toPlainText())); row.addWidget(copy); done=QPushButton('Done'); done.setObjectName('primaryAction'); done.clicked.connect(d.accept); row.addWidget(done); l.addLayout(row); fade(browser,d); d.exec()
