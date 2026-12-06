"""Group controls for the existing animated tab deck."""
import uuid
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QWidget,QHBoxLayout,QToolButton,QMenu,QInputDialog,QMessageBox,QScrollArea
COLORS={'Blue':'#60a5fa','Teal':'#2dd4bf','Green':'#4ade80','Yellow':'#facc15','Orange':'#fb923c','Pink':'#f472b6','Purple':'#a78bfa','Gray':'#9ca3af'}

def clean_group(value):
    if not isinstance(value,dict):return None
    name=value.get('name'); color=value.get('color')
    if not isinstance(name,str) or not name.strip():return None
    return {'name':name.strip()[:60],'color':color if color in COLORS.values() else COLORS['Blue'],'collapsed':value.get('collapsed') is True}

class TabGroups:
    def init_groups(self):
        self.group_defs={k:g for k,v in self.state.get('tab_groups',{}).items() if isinstance(k,str) and (g:=clean_group(v))} if isinstance(self.state.get('tab_groups'),dict) else {}
        self.group_members={}; self.fluid.group_colors={}; self.fluid.owner=self
        self.group_strip=QScrollArea(); self.group_strip.setWidgetResizable(True); self.group_strip.setFixedHeight(36); self.group_strip.setFrameShape(QScrollArea.Shape.NoFrame); self.group_strip.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.group_host=QWidget(); self.group_layout=QHBoxLayout(self.group_host); self.group_layout.setContentsMargins(8,0,8,0); self.group_layout.setSpacing(6); self.group_strip.setWidget(self.group_host); self.tabs.layout_.insertWidget(1,self.group_strip); self.group_strip.hide()
    def group_for(self,v):return self.group_members.get(id(v))
    def group_views(self,g):return [self.tabs.widget(i) for i in range(self.tabs.count()) if self.group_for(self.tabs.widget(i))==g and self.tabs.widget(i) not in self.closing]
    def restore_group(self,v,g):
        if isinstance(g,str) and g in self.group_defs and v not in self.pinned:self.group_members[id(v)]=g
    def group_snapshot(self,views):
        ids=[self.group_for(v) for v in views]; return {g:dict(self.group_defs[g]) for g in set(ids) if g in self.group_defs},ids
    def refresh_groups(self):
        if not hasattr(self,'group_layout'):return
        if getattr(self,'_refreshing_groups',False):return
        self._refreshing_groups=True
        try:
            current=self.current(); active=self.group_for(current)
            if current not in self.closing and active in self.group_defs:self.group_defs[active]['collapsed']=False
            self.fluid.group_colors={key:self.group_defs[g]['color'] for key,g in self.group_members.items() if g in self.group_defs}
            for i in range(self.tabs.count()):
                v=self.tabs.widget(i); g=self.group_defs.get(self.group_for(v),{}); self.fluid.setTabVisible(i,not g.get('collapsed',False))
            while self.group_layout.count():
                item=self.group_layout.takeAt(0)
                if item.widget():item.widget().hide(); item.widget().deleteLater()
            count=0
            for g,meta in self.group_defs.items():
                n=len(self.group_views(g))
                if not n:continue
                count+=1; b=QToolButton(); b.setText(('▸ ' if meta['collapsed'] else '▾ ')+meta['name']+f' · {n}'); b.setStyleSheet('QToolButton {border: 2px solid '+meta['color']+'; border-radius: 8px; padding: 2px 8px;}'); b.setToolTip('Click to collapse/expand; right-click for options'); b.clicked.connect(lambda checked=False,k=g:self.toggle_group(k)); b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu); b.customContextMenuRequested.connect(lambda p,w=b,k=g:self.group_menu(w,k,p)); self.group_layout.addWidget(b)
            self.group_layout.addStretch(); self.group_strip.setVisible(bool(count) and not self.focus_active); self.fluid.updateGeometry(); self.fluid.update()
        finally:self._refreshing_groups=False
    def toggle_group(self,g):
        meta=self.group_defs[g]; views=self.group_views(g)
        if not views:return
        if meta['collapsed']:
            meta['collapsed']=False; self.refresh_groups(); self.tabs.setCurrentIndex(self.tabs.indexOf(views[0]))
        else:
            if self.current() in views:
                other=next((self.tabs.widget(i) for i in range(self.tabs.count()) if self.tabs.widget(i) not in views and self.tabs.widget(i) not in self.closing and self.fluid.isTabVisible(i)),None)
                if other is None:other=self.new_tab(self.home_url())
                self.tabs.setCurrentIndex(self.tabs.indexOf(other))
            meta['collapsed']=True; self.refresh_groups()
        self.save()
    def edit_group(self,g=None,v=None):
        old=self.group_defs.get(g,{}); name,ok=QInputDialog.getText(self,'Tab group','Name',text=old.get('name',''))
        if not ok or not name.strip():return
        names=list(COLORS); previous=next((i for i,n in enumerate(names) if COLORS[n]==old.get('color')),0); color,ok=QInputDialog.getItem(self,'Tab group','Color',names,previous,False)
        if not ok:return
        if g is None:g=uuid.uuid4().hex
        self.group_defs[g]={'name':name.strip()[:60],'color':COLORS[color],'collapsed':old.get('collapsed',False)}
        if v is not None:self.assign_group(v,g)
        else:self.refresh_groups(); self.save()
    def assign_group(self,v,g):
        if self.tabs.indexOf(v)<0 or v in self.closing or v in self.pinned:return
        old=self.group_for(v)
        if g is None:self.group_members.pop(id(v),None)
        elif g in self.group_defs:
            self.group_members[id(v)]=g; self.group_defs[g]['collapsed']=False
            others=[self.tabs.indexOf(w) for w in self.group_views(g) if w is not v]
            if others:
                i=self.tabs.indexOf(v); last=max(others); self.fluid.slide_move(i,last if i<last else last+1)
        if old and old!=g and not self.group_views(old):self.group_defs.pop(old,None)
        self.refresh_groups(); self.save()
    def group_menu(self,b,g,p):
        m=QMenu(b); m.addAction('Rename / change color',lambda:self.edit_group(g)); m.addAction('New tab in group',lambda:self.assign_group(self.new_tab(self.home_url()),g)); m.addAction('Ungroup all tabs',lambda:self.ungroup(g)); m.exec(b.mapToGlobal(p))
    def ungroup(self,g):
        for v in self.group_views(g):self.group_members.pop(id(v),None)
        self.group_defs.pop(g,None); self.refresh_groups(); self.save()
    def add_group_menu(self,m,v):
        if v in self.pinned:return
        sub=m.addMenu('Add tab to group'); sub.addAction('New group…',lambda:self.edit_group(v=v))
        for g,meta in self.group_defs.items():
            if g!=self.group_for(v) and self.group_views(g):sub.addAction(meta['name'],lambda checked=False,k=g:self.assign_group(v,k))
        g=self.group_for(v)
        if g in self.group_defs:
            m.addAction('Edit group…',lambda:self.edit_group(g)); m.addAction('Remove from group',lambda:self.assign_group(v,None))
    def restore_drift_group(self,v,entry):
        meta=clean_group(entry.get('group'))
        if meta:
            g=entry.get('group_id'); g=g if isinstance(g,str) else uuid.uuid4().hex
            self.group_defs.setdefault(g,meta); self.assign_group(v,g)
