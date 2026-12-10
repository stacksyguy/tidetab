"""Recently closed tabs UI; memory only, isolated per browser profile."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog,QVBoxLayout,QLabel,QListWidget,QListWidgetItem,QPushButton,QHBoxLayout
from session_logic import closed_entry,push_closed,saved_url
from tab_groups import clean_group

class RecentTabs:
    def remember_closed(self,v,i):
        g=self.group_for(v)
        entry=closed_entry(saved_url(v.url().toString(),v.page().requestedUrl().toString(),getattr(v,'_session_url','')),v.title(),i,v in self.pinned,g,self.group_defs.get(g))
        self.closed=push_closed(self.closed,entry)
    def reopen(self):
        if self.closed:self.restore_recent(self.closed[-1])
    def restore_recent(self,entry):
        if not any(item is entry for item in self.closed):return
        v=self.new_tab(entry['url'])
        if entry.get('pinned'):self.set_pinned(v,True)
        else:
            g=entry.get('group_id'); meta=clean_group(entry.get('group'))
            if g and meta:
                if g not in self.group_defs:self.group_defs[g]={**meta,'collapsed':False}
                self.restore_group(v,g)
            else:
                start=len(self.pinned); target=max(start,min(entry['index'],self.tabs.count()-1))
                self.fluid.slide_move(self.tabs.indexOf(v),target)
        self.refresh_groups();self.tabs.setCurrentIndex(self.tabs.indexOf(v));self.closed=[item for item in self.closed if item is not entry];self.save()
    def recently_closed_tabs(self):
        d=QDialog(self);d.setWindowTitle('Recently closed tabs');d.resize(560,380)
        layout=QVBoxLayout(d);heading=QLabel('Recently closed tabs');heading.setStyleSheet('font-size:20px;font-weight:600');layout.addWidget(heading)
        layout.addWidget(QLabel('Tabs closed in this browsing session.'))
        items=QListWidget();items.setTextElideMode(Qt.TextElideMode.ElideRight);items.setUniformItemSizes(True);items.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff);layout.addWidget(items,1)
        entries=list(reversed(self.closed))
        for entry in entries:
            title=' '.join(entry['title'].split());item=QListWidgetItem(title+'  ·  '+entry['url']);item.setToolTip(entry['url']);items.addItem(item)
        if not entries:layout.addWidget(QLabel('No recently closed tabs.'))
        footer=QHBoxLayout();layout.addLayout(footer);footer.addStretch();restore=QPushButton('Reopen tab');restore.setEnabled(bool(entries));footer.addWidget(restore);done=QPushButton('Done');footer.addWidget(done)
        def activate():
            i=items.currentRow()
            if 0<=i<len(entries):self.restore_recent(entries[i]);d.accept()
        items.itemActivated.connect(lambda _:activate());restore.clicked.connect(activate);done.clicked.connect(d.reject)
        if entries:items.setCurrentRow(0)
        d.exec()
