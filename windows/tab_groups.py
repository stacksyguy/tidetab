"""Group controls for the existing animated tab deck."""
import uuid
from PyQt6.QtCore import Qt,QUrl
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
        self.fluid.group_headers={}
        self.saved_groups={}
        raw=self.state.get('saved_tab_groups',{})
        if isinstance(raw,dict):
            for g,entry in raw.items():
                if not isinstance(g,str) or not isinstance(entry,dict):continue
                meta=clean_group(entry); urls=entry.get('urls')
                if meta and isinstance(urls,list):
                    urls=[u for u in urls if isinstance(u,str) and u and QUrl(u).scheme() not in ('javascript','vbscript')]
                    if urls:self.saved_groups[g]={**meta,'urls':urls}
        self.state['saved_tab_groups']=self.saved_groups
    def group_for(self,v):return self.group_members.get(id(v))
    def group_views(self,g):return [self.tabs.widget(i) for i in range(self.tabs.count()) if self.group_for(self.tabs.widget(i))==g and self.tabs.widget(i) not in self.closing]
    def restore_group(self,v,g):
        if isinstance(g,str) and g in self.group_defs and v not in self.pinned:self.group_members[id(v)]=g
    def group_snapshot(self,views):
        ids=[self.group_for(v) for v in views]; return {g:dict(self.group_defs[g]) for g in set(ids) if g in self.group_defs},ids
    def refresh_groups(self,animate=False):
        if not hasattr(self,'group_defs') or getattr(self,'_refreshing_groups',False):return
        self._refreshing_groups=True
        try:
            current=self.current(); active=self.group_for(current)
            if current not in self.closing and active in self.group_defs:self.group_defs[active]['collapsed']=False
            # Keep each group contiguous; preserve its first position and internal order.
            views=[self.tabs.widget(i) for i in range(self.tabs.count())]
            ordered=[]; seen=set()
            for v in views:
                g=self.group_for(v)
                if g not in self.group_defs:ordered.append(v)
                elif g not in seen:
                    seen.add(g); ordered.extend(w for w in views if self.group_for(w)==g)
            for i,v in enumerate(ordered):
                j=self.tabs.indexOf(v)
                if j!=i:self.fluid.moveTab(j,i)
            self.fluid.group_colors={key:self.group_defs[g]['color'] for key,g in self.group_members.items() if g in self.group_defs}
            headers={}; targets={}; first=set()
            for i in range(self.tabs.count()):
                v=self.tabs.widget(i); g=self.group_for(v); meta=self.group_defs.get(g)
                leader=meta is not None and g not in first
                if leader:
                    first.add(g); headers[id(v)]=(g,meta['name'],meta['color'],meta['collapsed'])
                if meta:targets[id(v)]=0.0 if meta['collapsed'] else 1.0
            self.fluid.set_group_layout(headers,targets,animate=animate); self.fluid.update()
        finally:self._refreshing_groups=False
    def toggle_group(self,g):
        meta=self.group_defs[g]; views=self.group_views(g)
        if not views:return
        if meta['collapsed']:
            meta['collapsed']=False; self.refresh_groups(animate=True); self.tabs.setCurrentIndex(self.tabs.indexOf(views[0]))
        else:
            if self.current() in views:
                other=next((self.tabs.widget(i) for i in range(self.tabs.count()) if self.tabs.widget(i) not in views and self.tabs.widget(i) not in self.closing and self.fluid.isTabVisible(i)),None)
                if other is None:other=self.new_tab(self.home_url())
                self.tabs.setCurrentIndex(self.tabs.indexOf(other))
            meta['collapsed']=True; self.refresh_groups(animate=True)
        self.save()
    def edit_group(self,g=None,v=None):
        old=self.group_defs.get(g,{}); name,ok=QInputDialog.getText(self,'Tab group','Name',text=old.get('name',''))
        if not ok or not name.strip():return
        names=list(COLORS); previous=next((i for i,n in enumerate(names) if COLORS[n]==old.get('color')),0); color,ok=QInputDialog.getItem(self,'Tab group','Color',names,previous,False)
        if not ok:return
        if g is None:g=uuid.uuid4().hex
        self.group_defs[g]={'name':name.strip()[:60],'color':COLORS[color],'collapsed':old.get('collapsed',False)}
        if g in self.saved_groups:
            self.saved_groups[g].update(name=self.group_defs[g]['name'],color=self.group_defs[g]['color']); self.refresh_bookmarks()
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
    def close_group(self,g):
        views=self.group_views(g)
        if not views:return
        urls=[v.url().toString() or v.page().requestedUrl().toString() or self.home_url() for v in views]
        old=self.saved_groups.get(g)
        self.saved_groups[g]={**self.group_defs[g],'collapsed':False,'urls':urls}
        # Persist before closing any live tabs. Private profiles remain memory-only.
        if not self.save():
            if old is None:self.saved_groups.pop(g,None)
            else:self.saved_groups[g]=old
            QMessageBox.warning(self,'Close group','Could not save the group. Its tabs are still open.')
            return
        if self.current() in views:
            other=next((self.tabs.widget(i) for i in range(self.tabs.count()) if self.tabs.widget(i) not in views and self.tabs.widget(i) not in self.closing and self.fluid.isTabVisible(i)),None)
            if other is None:other=self.new_tab(self.home_url())
            self.tabs.setCurrentIndex(self.tabs.indexOf(other))
        for v in views:self.close_tab(self.tabs.indexOf(v),remember=False)
        self.save(); self.refresh_bookmarks()
    def open_saved_group(self,g):
        entry=self.saved_groups.get(g)
        if not entry:return
        views=self.group_views(g)
        if views:
            self.group_defs[g]['collapsed']=False; self.refresh_groups(animate=True); self.tabs.setCurrentIndex(self.tabs.indexOf(views[0])); self.save(); return
        # Wait for pending close animations before reusing the group ID.
        if any(self.group_for(v)==g for v in self.closing):return
        self.group_defs[g]={**clean_group(entry),'collapsed':False}
        for url in entry['urls']:
            v=self.new_tab(url); self.restore_group(v,g)
        self.refresh_groups(); self.save(); self.refresh_bookmarks()
    def remove_saved_group(self,g):
        if g not in self.saved_groups:return
        if QMessageBox.question(self,'Delete saved group','Remove this saved group? Open tabs will not be closed.')!=QMessageBox.StandardButton.Yes:return
        self.saved_groups.pop(g,None); self.save(); self.refresh_bookmarks()
    def saved_group_menu(self,b,g,p):
        m=QMenu(b); m.addAction('Open group',lambda:self.open_saved_group(g))
        if self.group_views(g):m.addAction('Close group',lambda:self.close_group(g))
        m.addSeparator(); m.addAction('Delete saved group',lambda:self.remove_saved_group(g)); m.exec(b.mapToGlobal(p))
    def group_menu(self,b,g,p):
        m=QMenu(b); m.addAction('Rename / change color',lambda:self.edit_group(g)); m.addAction('New tab in group',lambda:self.assign_group(self.new_tab(self.home_url()),g)); m.addSeparator(); m.addAction('Close group',lambda:self.close_group(g)); m.addAction('Ungroup all tabs',lambda:self.ungroup(g)); m.exec(b.mapToGlobal(p))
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
