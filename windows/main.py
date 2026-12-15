import sys, json, time, math, os

# Set Chromium flags before importing any Qt WebEngine modules.
_flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
if "--disable-smooth-scrolling" not in _flags and "--enable-smooth-scrolling" not in _flags:
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (_flags + " --enable-smooth-scrolling").strip()
# Register before loading application modules so an updater cannot replace them mid-startup.
if __name__=='__main__':
    from update_guard import register
    from platform_support import data_root as _update_data_root
    from pathlib import Path as _UpdatePath
    _update_process_lock=register(_update_data_root(),_UpdatePath(__file__).resolve().parent)
from home_page import HomePage, is_home, render, remember_favicon, local_font_css
from platform_support import data_root, launch_browser, secret
from completion import Completion, Switch
from startup import remembered_profiles, mark_used
from developer_tools import DevToolsMixin
from extras import Extras
from essentials import Essentials
from tab_groups import TabGroups
from bookmark_ui import BookmarkTools
from bookmark_model import migrate
from chrome_tab_tools import ChromeTabTools
from chrome_navigation import ChromeNavigation
from omnibox import Omnibox
from home_suggestions import HomeSuggestions
from recent_tabs import RecentTabs
from desktop_tools import DesktopTools
from password_tools import PasswordTools
from lens_tools import LensTools
from session_logic import saved_url, active_view
from site_controls import SiteControls
from cloud_sync import CloudSync

from pathlib import Path
from urllib.parse import quote_plus, urlsplit
from PyQt6 import sip
from PyQt6.QtGui import QPalette, QDesktopServices, QIcon, QPainter, QPixmap, QColor, QPen, QPainterPath, QFontMetrics, QFont, QFontDatabase
from PyQt6.QtCore import QPointF, QSize, QRectF, QPoint, QVariantAnimation, QEasingCurve
from PyQt6.QtCore import QStringListModel, QUrl, QTimer, Qt, QStandardPaths
from PyQt6.QtWidgets import *
from PyQt6.QtWebEngineCore import QWebEngineDownloadRequest, QWebEngineProfile, QWebEnginePage, QWebEngineUrlRequestInterceptor, QWebEngineSettings, QWebEngineScript
from PyQt6.QtWebEngineWidgets import QWebEngineView

ROOT=data_root(); from welcome import needs_welcome, show_welcome
FIRST_RUN=needs_welcome(ROOT)
ROOT.mkdir(parents=True,exist_ok=True)
PRIVATE='--private' in sys.argv
if '--profile' in sys.argv:
    import re
    name=sys.argv[sys.argv.index('--profile')+1]
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,40}',name): raise SystemExit('Invalid profile')
    ROOT=ROOT/'profiles'/name; ROOT.mkdir(parents=True,exist_ok=True)
FILE=ROOT/'state.json'
DEFAULT={'online_suggestions':True,'site_zoom':{},'site_permissions':{},'home_dashboard':True,'download_folder':'','ask_download_location':False,'animations':True,'custom_home':'','theme':'System','engine':'DuckDuckGo','custom':'https://duckduckgo.com/?q={query}','minutes':1440,'block':True,'explore':False,'history':[],'bookmarks':[],'drift':[],'tabs':[]}
ENGINES={'DuckDuckGo':'https://duckduckgo.com/?q={query}','Google':'https://www.google.com/search?q={query}','Brave':'https://search.brave.com/search?q={query}','Bing':'https://www.bing.com/search?q={query}'}
HOMES={'Google':'https://www.google.com/','DuckDuckGo':'https://duckduckgo.com/','Brave':'https://search.brave.com/','Bing':'https://www.bing.com/'}
class Blocker(QWebEngineUrlRequestInterceptor):
    def __init__(self,state): super().__init__(); self.state=state
    def interceptRequest(self,info):
        host=info.requestUrl().host().lower()
        if self.state['block'] and any(host==d or host.endswith('.'+d) for d in ['doubleclick.net','googlesyndication.com','google-analytics.com','adservice.google.com','scorecardresearch.com','adnxs.com','adsrvr.org','criteo.com','criteo.net','taboola.com','outbrain.com','rubiconproject.com','quantserve.com','hotjar.com','segment.io']): info.block(True)
class View(QWebEngineView):
    def __init__(self,owner):
        super().__init__(); self.owner=owner; self.touched=time.time(); self.setPage(HomePage(owner,self)); self.page().permissionRequested.connect(owner.permission) if hasattr(self.page(),"permissionRequested") else None
    def createWindow(self,kind): return self.owner.new_popup_tab(self,kind)
    def contextMenuEvent(self,event):
        menu=self.createStandardContextMenu()
        menu.setStyleSheet(self.owner.styleSheet())
        menu.addSeparator()
        selected=self.selectedText().strip()
        if selected: menu.addAction('Search selected text',lambda:self.owner.new_tab(ENGINES.get(self.owner.state['engine'],self.owner.state['custom']).replace('{query}',quote_plus(selected))))
        menu.addAction('Toggle dark mode for this site',lambda:self.owner.toggle_site_theme(self))
        menu.addAction('View page source',lambda:self.owner.view_source(self))
        menu.addAction('Developer tools',lambda:self.owner.open_devtools(self))
        menu.addAction('Inspect element',lambda:self.owner.open_devtools(self,True))
        menu.exec(event.globalPos()); menu.deleteLater()
class FluidTabs(QTabBar):
    def __init__(self):
        super().__init__(); self.loading=False; self.phase=0; self.motion=True; self.birth={}; self.dying={}; self.widths={}; self.hover=-1; self.fade={}; self.pins=set(); self.offsets={}; self.drag_key=None; self.press_x=0; self.drag_x=0; self.dragging=False; self.colors=('#202124','#303134','#e8eaed','#aeb4bd','#41454c'); self.setMouseTracking(True); self.setDrawBase(False); self.setUsesScrollButtons(True); self.setFixedHeight(36)
        self.group_progress={}; self.group_targets={}; self.group_transitions={}
        self.anim=QTimer(self); self.anim.setInterval(16); self.anim.timeout.connect(self.frame); self.currentChanged.connect(self.wake); self.tabMoved.connect(self.wake)
    def target_width(self,key): return 48 if key in self.pins else 220
    def header(self,i):
        return getattr(self,'group_headers',{}).get(self.tabData(i)) if 0<=i<self.count() else None
    def header_width(self,i):
        h=self.header(i)
        return min(142,max(40,self.fontMetrics().horizontalAdvance(h[1])+24)) if h else 0
    def header_rect(self,i):
        r=self.tabRect(i); width=self.header_width(i)
        return QRectF(r.x(),r.y(),min(r.width(),width),r.height())
    def header_at(self,point):
        i=self.tabAt(point)
        return self.header(i)[0] if i>=0 and self.header(i) and self.header_rect(i).contains(QPointF(point)) else None
    def body_rect(self,i):
        r=self.tabRect(i); h=self.header(i)
        if h:r.setLeft(min(r.right()+1,r.left()+self.header_width(i)))
        return r
    def group_fraction(self,key):
        return self.group_progress.get(key,1.0)
    def group_body_width(self,i,minimum=False):
        key=self.tabData(i); width=self.widths.get(key,self.target_width(key))
        if minimum:width=min(76,width)
        return round(width*self.group_fraction(key))
    def tabSizeHint(self,i):
        return QSize(self.header_width(i)+self.group_body_width(i),36)
    def minimumTabSizeHint(self,i):
        return QSize(self.header_width(i)+self.group_body_width(i,True),36)
    def set_group_layout(self,headers,targets,animate=False):
        # Targets are keyed by stable view IDs, not moving tab indices.
        self.group_headers=headers
        now=time.monotonic()
        for key in set(self.group_targets)-set(targets):
            self.group_targets.pop(key,None); self.group_progress.pop(key,None); self.group_transitions.pop(key,None)
        for key,target in targets.items():
            previous=self.group_targets.get(key,1.0)
            self.group_targets[key]=target
            if target!=previous or key not in self.group_progress:
                start=self.group_fraction(key)
                if animate and self.motion and abs(start-target)>.001:
                    self.group_transitions[key]=(start,target,now)
                else:
                    self.group_transitions.pop(key,None); self.group_progress[key]=target
            if not self.motion:
                self.group_transitions.pop(key,None); self.group_progress[key]=target
        self.update_group_visibility()
        self.refresh_sizes()
    def update_group_visibility(self):
        for i in range(self.count()):
            key=self.tabData(i)
            visible=bool(self.header(i) or self.group_targets.get(key,1.0)>0 or self.group_fraction(key)>0 or key in self.group_transitions)
            if self.isTabVisible(i)!=visible:self.setTabVisible(i,visible)
    def advance_groups(self,now):
        changed=bool(self.group_transitions)
        for key,(start,target,began) in list(self.group_transitions.items()):
            if self.index_for(key)<0:
                self.group_transitions.pop(key,None); self.group_progress.pop(key,None); self.group_targets.pop(key,None); continue
            t=min(1.0,max(0.0,(now-began)/.24)) if self.motion else 1.0
            eased=t*t*(3-2*t)
            self.group_progress[key]=start+(target-start)*eased
            if t>=1:
                self.group_progress[key]=target; self.group_transitions.pop(key,None)
        if changed:self.update_group_visibility()
        return changed
    def sizeHint(self):
        return QSize(sum(self.tabSizeHint(i).width() for i in range(self.count()) if self.isTabVisible(i)),36)
    def minimumSizeHint(self):
        return QSize(min(76,self.sizeHint().width()),36)
    def wake(self,*args):
        if not self.anim.isActive(): self.anim.start()
    def frame(self):
        self.phase=(self.phase+2)%100
        now=time.monotonic()
        for key,t in list(self.birth.items()):
            f=min(1,(now-t)/.34) if self.motion else 1
            self.widths[key]=max(1,round(self.target_width(key)*(1-(1-f)**3)))
            if f>=1: self.birth.pop(key,None); self.widths.pop(key,None)
        for key,t in self.dying.items():
            f=min(1,(now-t)/.30)
            self.widths[key]=max(1,round(self.target_width(key)*(1-f)**2))
        group_geometry=self.advance_groups(now)
        geometry=bool(self.birth or self.dying or group_geometry)
        if geometry or getattr(self,'was_animating',False):
            self.setIconSize(QSize(16 if self.phase%4==0 else 17,16))
            self.updateGeometry()
        self.was_animating=geometry
        fading=False
        for i in list(self.fade):
            if i>=self.count(): self.fade.pop(i,None)
        for i in range(self.count()):
            target=1 if i==self.hover or i==self.currentIndex() else 0
            value=self.fade.get(i,0)+(target-self.fade.get(i,0))*(.18 if self.motion else 1)
            if abs(value-target)<=.005: value=target
            else: fading=True
            self.fade[i]=value
        for key,value in list(self.offsets.items()):
            value=value*.72 if self.motion else 0
            if abs(value)<.5: self.offsets.pop(key,None)
            else: self.offsets[key]=value
        self.update()
        if not geometry and not fading and not self.offsets: self.anim.stop()
    def index_for(self,key):
        return next((i for i in range(self.count()) if self.tabData(i)==key),-1)
    def slide_move(self,a,b):
        if a==b:return
        before={self.tabData(i):self.tabRect(i).x()+self.offsets.get(self.tabData(i),0) for i in range(self.count())}
        self.moveTab(a,b)
        if self.motion:
            for i in range(self.count()):
                key=self.tabData(i)
                if key!=self.drag_key:self.offsets[key]=before[key]-self.tabRect(i).x()
        self.wake()
    def refresh_sizes(self):
        self.setIconSize(QSize(17 if self.iconSize().width()==16 else 16,16)); self.updateGeometry(); self.wake()
    def mouseMoveEvent(self,e):
        x=e.position().x(); hover=self.tabAt(e.position().toPoint())
        if hover!=self.hover: self.hover=hover; self.wake()
        if self.drag_key is not None and e.buttons() & Qt.MouseButton.LeftButton:
            i=self.index_for(self.drag_key)
            if i<0:return
            if not self.dragging and abs(x-self.press_x)>=QApplication.startDragDistance(): self.dragging=True
            if self.dragging:
                self.drag_x=x-self.grab_offset
                center=self.drag_x+self.tabRect(i).width()/2
                left=next((j for j in range(i-1,-1,-1) if self.isTabVisible(j)),-1); right=next((j for j in range(i+1,self.count()) if self.isTabVisible(j)),self.count())
                for j in (left,right):
                    if 0<=j<self.count() and (self.tabData(j) in self.pins)==(self.drag_key in self.pins):
                        if (j<i and center<self.tabRect(j).center().x()) or (j>i and center>self.tabRect(j).center().x()):
                            if hasattr(self,'owner'):
                                self.drop_group=self.owner.group_members.get(self.tabData(j)); self.crossed_group=True
                            self.slide_move(i,j); break
                self.update(); return
        super().mouseMoveEvent(e)
    def leaveEvent(self,e): self.hover=-1; self.wake(); super().leaveEvent(e)
    def mousePressEvent(self,e):
        point=e.position().toPoint(); i=self.tabAt(point); group=self.header_at(point)
        if group is not None:
            if e.button()==Qt.MouseButton.LeftButton:self._pressed_group=group
            e.accept(); return
        if i>=0 and self.group_targets.get(self.tabData(i),1.0)==0:
            e.accept(); return
        if i>=0 and (e.button()==Qt.MouseButton.MiddleButton or (e.button()==Qt.MouseButton.LeftButton and self.tabData(i) not in self.pins and e.position().x()>self.tabRect(i).right()-29)):
            self.tabCloseRequested.emit(i); return
        if i>=0 and e.button()==Qt.MouseButton.LeftButton:
            self.drag_key=self.tabData(i); self.press_x=e.position().x(); self.grab_offset=self.press_x-self.tabRect(i).x(); self.dragging=False; self.crossed_group=False; self.drop_group=None
        super().mousePressEvent(e)
    def mouseDoubleClickEvent(self,e):
        if self.header_at(e.position().toPoint()) is not None:e.accept(); return
        super().mouseDoubleClickEvent(e)
    def mouseReleaseEvent(self,e):
        pressed=getattr(self,'_pressed_group',None)
        if e.button()==Qt.MouseButton.LeftButton and pressed is not None:
            self._pressed_group=None
            if self.header_at(e.position().toPoint())==pressed and pressed in self.owner.group_defs:self.owner.toggle_group(pressed)
            e.accept(); return
        if e.button()==Qt.MouseButton.LeftButton and self.drag_key is not None:
            i=self.index_for(self.drag_key)
            if self.dragging and self.motion and i>=0:self.offsets[self.drag_key]=self.drag_x-self.tabRect(i).x()
            was_drag=self.dragging; crossed=getattr(self,'crossed_group',False); target=getattr(self,'drop_group',None); self.drag_key=None; self.dragging=False; self.wake()
            if was_drag and crossed and i>=0 and hasattr(self,'owner'):
                v=self.owner.tabs.widget(i)
                if self.owner.group_for(v)!=target:self.owner.assign_group(v,target)
                else:self.owner.refresh_groups(); self.owner.save()
        super().mouseReleaseEvent(e)
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg,panel,fg,muted,accent=self.colors
        p.fillRect(self.rect(),QColor(bg)); p.setFont(self.font())
        order=[i for i in range(self.count()) if self.isTabVisible(i)]
        drag=self.index_for(self.drag_key) if self.dragging else -1
        if drag in order:order.remove(drag); order.append(drag)
        for i in order:
            r=self.tabRect(i); key=self.tabData(i); header=self.header(i)
            if header:
                hr=self.header_rect(i); color=QColor(header[2]); chip=hr.adjusted(4,8,-4,-8)
                p.save(); p.setClipRect(hr); p.setPen(Qt.PenStyle.NoPen); p.setBrush(color); p.drawRoundedRect(chip,6,6)
                luminance=.2126*color.redF()+.7152*color.greenF()+.0722*color.blueF()
                p.setPen(QColor('#202124' if luminance>.52 else '#ffffff'))
                text=self.fontMetrics().elidedText(header[1],Qt.TextElideMode.ElideRight,max(0,int(chip.width())-12))
                p.drawText(chip,int(Qt.AlignmentFlag.AlignCenter),text)
                fraction=self.group_fraction(key)
                if fraction>0:
                    p.setOpacity(fraction); p.setPen(Qt.PenStyle.NoPen); p.setBrush(color); p.drawRect(QRectF(chip.center().x(),hr.bottom()-3,hr.right()-chip.center().x(),3))
                p.restore()
                r=self.body_rect(i)
            if self.motion:r.translate(round(self.drag_x-self.tabRect(i).x() if i==drag else self.offsets.get(key,0)),0)
            if r.width()<=0 or self.group_fraction(key)<=0:continue
            now=time.monotonic(); scale=1.0
            if self.motion and key in self.birth: scale=min(1,(now-self.birth[key])/.34)
            if self.motion and key in self.dying: scale=max(0,1-min(1,(now-self.dying[key])/.30))
            scale=scale*scale*(3-2*scale); p.save(); p.setOpacity(scale*self.group_fraction(key)); p.setClipRect(r); p.translate(r.x(),r.y()+r.height()); p.scale(1,.8+.2*scale); p.translate(-r.x(),-r.y()-r.height())
            active=i==self.currentIndex(); x,y,w,h=r.x(),r.y(),r.width(),r.height()
            p.setPen(Qt.PenStyle.NoPen)
            if active:
                path=QPainterPath(); path.moveTo(x,y+h); path.quadTo(x+8,y+h,x+8,y+h-8); path.lineTo(x+8,y+10); path.quadTo(x+8,y+2,x+16,y+2); path.lineTo(x+w-16,y+2); path.quadTo(x+w-8,y+2,x+w-8,y+10); path.lineTo(x+w-8,y+h-8); path.quadTo(x+w-8,y+h,x+w,y+h); path.closeSubpath(); p.fillPath(path,QColor(panel))
            else:
                c=QColor(accent); c.setAlphaF(.65*self.fade.get(i,0)); p.setBrush(c); p.drawRoundedRect(QRectF(x+4,y+3,w-8,h-6),9,9)
            color=getattr(self,'group_colors',{}).get(key)
            if color:p.setBrush(QColor(color)); p.drawRect(QRectF(x,y+h-3,max(0,w),3))
            if key in self.pins:
                icon=self.tabIcon(i)
                if icon.isNull():icon=self.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon)
                icon.paint(p,x+(w-16)//2,y+10,16,16); p.restore(); continue
            if not self.tabIcon(i).isNull(): self.tabIcon(i).paint(p,x+17,y+10,16,16)
            p.setPen(QColor(fg if active else muted)); text=self.fontMetrics().elidedText(self.tabText(i),Qt.TextElideMode.ElideRight,max(0,w-72)); p.drawText(QRectF(x+40,y,w-72,h),int(Qt.AlignmentFlag.AlignVCenter),text)
            cx=x+w-22; cy=y+h/2
            pen=QPen(QColor(fg if active else muted),1.4); pen.setCapStyle(Qt.PenCapStyle.RoundCap); p.setPen(pen); p.drawLine(QPointF(cx-4,cy-4),QPointF(cx+4,cy+4)); p.drawLine(QPointF(cx+4,cy-4),QPointF(cx-4,cy+4))
            p.restore()
        p.end()

class TabDeck(QWidget):
    currentChanged=__import__('PyQt6.QtCore',fromlist=['pyqtSignal']).pyqtSignal(int)
    tabCloseRequested=__import__('PyQt6.QtCore',fromlist=['pyqtSignal']).pyqtSignal(int)
    def __init__(self):
        super().__init__(); self.layout_=QVBoxLayout(self); self.layout_.setContentsMargins(0,0,0,0); self.layout_.setSpacing(0); self.strip=QHBoxLayout(); self.strip.setContentsMargins(8,4,8,0); self.strip.setSpacing(0); self.strip_host=QWidget(); self.strip_host.setFixedHeight(40); self.strip_host.setLayout(self.strip); self.layout_.addWidget(self.strip_host); self.stack=QStackedWidget(); self.content_splitter=QSplitter(Qt.Orientation.Horizontal); self.content_splitter.setChildrenCollapsible(False); self.content_host=QWidget(); self.content_layout=QVBoxLayout(self.content_host); self.content_layout.setContentsMargins(0,0,0,0); self.content_layout.setSpacing(0); self.content_layout.addWidget(self.stack,1); self.content_splitter.addWidget(self.content_host); self.layout_.addWidget(self.content_splitter,1)
    def setTabBar(self,b):
        self.b=b; self.strip.addWidget(b,0,Qt.AlignmentFlag.AlignLeft); b.currentChanged.connect(self.select); b.tabCloseRequested.connect(self.tabCloseRequested); b.tabMoved.connect(self.move)
    def select(self,i):
        if i<0 or i>=self.stack.count(): return
        self.stack.setCurrentIndex(i)
        if getattr(self,"_selected",None) is not self.stack.currentWidget():
            self._selected=self.stack.currentWidget(); self.currentChanged.emit(i)
    def move(self,a,b):
        w=self.stack.widget(a); self.stack.removeWidget(w); self.stack.insertWidget(b,w); self.select(self.b.currentIndex())
    def setTabsClosable(self,x):self.b.setTabsClosable(False)
    def setMovable(self,x):self.b.setMovable(False)
    def setTabPosition(self,x):pass
    def setDocumentMode(self,x):self.b.setDocumentMode(x)
    def tabBar(self):return self.b
    def setCornerWidget(self,w):
        if not hasattr(self,'corner'):self.corner=w; self.strip.addWidget(w); self.strip.addStretch(1)
    def cornerWidget(self):return self.corner
    def addTab(self,w,t):
        i=self.stack.addWidget(w); self.b.addTab(t); self.b.setTabData(i,id(w)); self.b.birth[id(w)]=time.monotonic(); self.b.widths[id(w)]=1 if self.b.motion else 220; self.b.updateGeometry(); self.b.wake(); return i
    def removeTab(self,i):
        w=self.stack.widget(i); self.b.blockSignals(True)
        try:
            self.b.removeTab(i)
            if self.b.currentIndex()>=0:
                target=self.b.currentIndex(); self.stack.setCurrentIndex(target if target<i else target+1)
            self.stack.removeWidget(w)
        finally: self.b.blockSignals(False)
        self.b.updateGeometry(); self.b.wake(); self.select(self.b.currentIndex())
    def currentWidget(self):return self.stack.currentWidget()
    def currentIndex(self):return self.b.currentIndex()
    def setCurrentIndex(self,i):
        if 0<=i<self.count() and hasattr(self.b,'owner'):
            owner=self.b.owner; g=owner.group_for(self.widget(i))
            if g in owner.group_defs and owner.group_defs[g]['collapsed']:
                v=self.widget(i); owner.group_defs[g]['collapsed']=False; owner.refresh_groups(animate=True); i=self.indexOf(v)
        self.b.setCurrentIndex(i); self.select(i)
    def count(self):return self.stack.count()
    def widget(self,i):return self.stack.widget(i)
    def indexOf(self,w):return self.stack.indexOf(w)
    def setTabText(self,i,t):self.b.setTabText(i,t)
    def setTabToolTip(self,i,t):self.b.setTabToolTip(i,t)
    def setTabIcon(self,i,t):self.b.setTabIcon(i,t)

class TideWave(QWidget):
    def __init__(self):
        super().__init__(); self.setFixedHeight(10); self.motion=True; self.active=False; self.progress=0.; self.target=0.; self.phase=0.; self.started=0.; self.finished=None; self.bg='#303134'; self.timer=QTimer(self); self.timer.setInterval(16); self.timer.timeout.connect(self.frame)
    def begin(self,progress=0):
        self.active=True; self.started=time.monotonic(); self.finished=None; self.progress=0.; self.target=progress/100; self.phase=0.; self.timer.start(); self.update()
    def set_progress(self,value):
        self.target=max(self.target,value/100); self.update()
    def finish(self):
        if self.active:
            self.target=1.; self.finished=time.monotonic()
    def reset(self):
        self.active=False; self.finished=None; self.timer.stop(); self.update()
    def frame(self):
        elapsed=time.monotonic()-self.started
        goal=max(self.target,min(.12,elapsed*.12))
        if self.finished is not None: goal=min(1,max(self.progress,elapsed/.85))
        self.progress+=(goal-self.progress)*(.12 if self.motion else 1); self.phase+=.23 if self.motion else 0
        if self.finished is not None and time.monotonic()-self.finished>1.1 and elapsed>1.1: self.reset()
        self.update()
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.fillRect(self.rect(),QColor(self.bg))
        if not self.active: p.end(); return
        opacity=1. if self.finished is None else max(0.,1-max(0.,time.monotonic()-self.finished-.75)/.35)
        p.setOpacity(opacity); w=self.width(); end=min(w,max(20,w*self.progress)); p.setClipRect(QRectF(0,0,end,self.height()))
        for color,offset,amp in [('#278ba8',1.6,2.8),('#69e5cf',0.,2.3)]:
            path=QPainterPath(); path.moveTo(0,10)
            for x in range(0,int(end)+5,4):
                y=4+amp*math.sin(x/19-self.phase+offset) if self.motion else 2
                path.lineTo(x,y)
            path.lineTo(end+4,10); path.closeSubpath(); p.fillPath(path,QColor(color))
        p.end()

class MotionButton(QPushButton):
    def __init__(self, text, owner):
        super().__init__(text); self.owner=owner; self.level=0.; self.anim=QVariantAnimation(self); self.anim.setEasingCurve(QEasingCurve.Type.OutCubic); self.anim.setDuration(200); self.anim.valueChanged.connect(self.tint); self.setCursor(Qt.CursorShape.PointingHandCursor)
    def tint(self,value):
        self.level=float(value); self.update()
    def animate(self,target):
        self.anim.stop(); self.anim.setStartValue(self.level); self.anim.setEndValue(float(target)); self.anim.setDuration(200 if self.owner.state.get('animations',True) else 0); self.anim.start()
    def enterEvent(self,e): self.animate(1); super().enterEvent(e)
    def leaveEvent(self,e): self.animate(0); super().leaveEvent(e)
    def paintEvent(self,e):
        super().paintEvent(e);
        if not self.isEnabled(): return
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); c=QColor('#69d9c6'); c.setAlphaF(.15*self.level if not self.isDown() else .26); p.setPen(Qt.PenStyle.NoPen); p.setBrush(c); p.drawRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1),9,9); p.end()

class HoverOverlay(QWidget):
    def __init__(self,button,owner):
        super().__init__(button); self.button=button; self.owner=owner; self.level=0.; self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents); self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground); self.anim=QVariantAnimation(self); self.anim.setEasingCurve(QEasingCurve.Type.OutCubic); self.anim.valueChanged.connect(self.change); button.installEventFilter(self); self.setGeometry(button.rect()); self.show()
    def change(self,v): self.level=float(v); self.update()
    def eventFilter(self,obj,event):
        from PyQt6.QtCore import QEvent
        t=event.type()
        if t==QEvent.Type.Resize: self.setGeometry(obj.rect())
        if t in (QEvent.Type.Enter,QEvent.Type.Leave,QEvent.Type.MouseButtonPress,QEvent.Type.MouseButtonRelease):
            target={QEvent.Type.Enter:.13,QEvent.Type.Leave:0.,QEvent.Type.MouseButtonPress:.27,QEvent.Type.MouseButtonRelease:.13}[t]; self.anim.stop(); self.anim.setDuration(190 if self.owner.state.get('animations',True) else 0); self.anim.setStartValue(self.level); self.anim.setEndValue(target); self.anim.start()
        return False
    def paintEvent(self,e):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); c=QColor('#69d9c6'); c.setAlphaF(self.level); p.setPen(Qt.PenStyle.NoPen); p.setBrush(c); p.drawRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1),12,12); p.end()

class WindowCloseButton(QToolButton):
    def __init__(self, owner):
        super().__init__(); self.owner=owner; self.level=0.0
        self.anim=QVariantAnimation(self); self.anim.setEasingCurve(QEasingCurve.Type.OutCubic); self.anim.valueChanged.connect(self.set_level)
    def set_level(self, value):
        self.level=float(value); self.update()
    def animate(self, target):
        self.anim.stop(); self.anim.setStartValue(self.level); self.anim.setEndValue(float(target)); self.anim.setDuration(190 if self.owner.state.get('animations',True) else 0); self.anim.start()
    def enterEvent(self,e):
        self.animate(1); super().enterEvent(e)
    def leaveEvent(self,e):
        self.animate(0); super().leaveEvent(e)
    def paintEvent(self,e):
        super().paintEvent(e)
        if self.level <= 0: return
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c=QColor('#d93025'); c.setAlphaF(self.level); p.setPen(Qt.PenStyle.NoPen); p.setBrush(c); p.drawRoundedRect(QRectF(self.rect()),6,6)
        c=QColor('white'); c.setAlphaF(self.level); pen=QPen(c,1.6); pen.setCapStyle(Qt.PenCapStyle.RoundCap); p.setPen(pen)
        x=self.width()/2; y=self.height()/2; p.drawLine(QPointF(x-5,y-5),QPointF(x+5,y+5)); p.drawLine(QPointF(x+5,y-5),QPointF(x-5,y+5)); p.end()

class TideMenuButton(QToolButton):
    def __init__(self, owner):
        super().__init__(); self.owner=owner; self.phase=0.0
        self.logo=QPixmap(str(Path(__file__).resolve().parent/'assets'/'tidetab-app.png'))
        self.morph=QVariantAnimation(self); self.morph.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.morph.valueChanged.connect(self.set_phase)
    def eventFilter(self,obj,event):
        from PyQt6.QtCore import QEvent
        if event.type() in (QEvent.Type.Show,QEvent.Type.Hide): self.set_menu_open(event.type()==QEvent.Type.Show)
        return super().eventFilter(obj,event)
    def set_phase(self, value):
        self.phase=float(value); self.update()
    def set_menu_open(self, opened):
        self.morph.stop(); target=1.0 if opened else 0.0
        if not self.owner.state.get('animations',True): self.set_phase(target); return
        self.morph.setDuration(max(1,int(320*abs(target-self.phase))))
        self.morph.setStartValue(self.phase); self.morph.setEndValue(target); self.morph.start()
    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        x=self.width()/2; y=self.height()/2; t=self.phase
        c=QColor(self.owner.fluid.colors[2]); c.setAlphaF(max(0.,1.-t*1.65)); p.setPen(Qt.PenStyle.NoPen); p.setBrush(c)
        for offset in (-6.,0.,6.):
            p.drawEllipse(QPointF(x,y+offset*(1.-t)),1.8+1.1*t,1.8+1.1*t)
        if not self.logo.isNull() and t>0.18:
            a=min(1.,(t-.18)/.82); size=12+18*a
            p.save(); p.setOpacity(a); rect=QRectF(x-size/2,y-size/2,size,size)
            p.drawPixmap(rect,self.logo,QRectF(self.logo.rect())); p.restore()
        p.end()

class RoundedMenu(QFrame):
    def __init__(self,owner):
        super().__init__(owner,Qt.WindowType.Popup|Qt.WindowType.FramelessWindowHint); self.owner=owner; self.setObjectName('roundedPopup'); self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground); self.setFixedWidth(260); outer=QVBoxLayout(self); outer.setContentsMargins(7,7,7,7); self.scroll=QScrollArea(self); self.scroll.setWidgetResizable(True); self.scroll.setFrameShape(QFrame.Shape.NoFrame); self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); self.scroll.setStyleSheet('QScrollArea, QScrollArea > QWidget > QWidget {background:transparent;border:0;}'); outer.addWidget(self.scroll); self.content=QWidget(); self.items=QVBoxLayout(self.content); self.items.setContentsMargins(3,3,3,3); self.items.setSpacing(2); self.scroll.setWidget(self.content); self.scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus); self.anim=QVariantAnimation(self); self.anim.setEasingCurve(QEasingCurve.Type.OutCubic); self.anim.valueChanged.connect(lambda v:self.setWindowOpacity(float(v)))
    def add_item(self,label,fn):
        b=MotionButton(label,self.owner); b.setObjectName('popupItem'); b.clicked.connect(lambda checked=False: self.invoke(fn)); self.items.addWidget(b); b.installEventFilter(self)
    def eventFilter(self,obj,event):
        from PyQt6.QtCore import QEvent
        if event.type()==QEvent.Type.FocusIn: self.scroll.ensureWidgetVisible(obj,0,4)
        if event.type()==QEvent.Type.KeyPress:
            if event.key()==Qt.Key.Key_Escape: self.hide(); return True
            if event.key() in (Qt.Key.Key_Up,Qt.Key.Key_Down):
                self.focusNextPrevChild(event.key()==Qt.Key.Key_Down); return True
        return super().eventFilter(obj,event)
    def invoke(self,fn): self.hide(); fn()
    def open_at(self,anchor):
        self.content.adjustSize(); screen=anchor.screen().availableGeometry(); self.setFixedHeight(min(max(40,self.items.sizeHint().height()+16),max(40,int(screen.height()*.65)))); self.scroll.verticalScrollBar().setValue(0); pos=anchor.mapToGlobal(QPoint(anchor.width()-self.width(),anchor.height()+5)); screen=anchor.screen().availableGeometry(); pos.setX(max(screen.left(),min(pos.x(),screen.right()-self.width()+1))); pos.setY(max(screen.top(),min(pos.y(),screen.bottom()-self.height()+1))); self.move(pos); self.anim.stop(); self.setWindowOpacity(.2 if self.owner.state.get('animations',True) else 1.); self.show(); first=self.content.findChild(MotionButton); first.setFocus() if first else None; self.anim.setDuration(220 if self.owner.state.get('animations',True) else 0); self.anim.setStartValue(self.windowOpacity()); self.anim.setEndValue(1.); self.anim.start()
    def paintEvent(self,e):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.setBrush(QColor(self.owner.fluid.colors[1])); p.setPen(QPen(QColor(self.owner.fluid.colors[4]),1)); p.drawRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1),17,17); p.end()

class DownloadButton(QToolButton):
    def __init__(self,owner):
        super().__init__(); self.owner=owner; self.setFixedSize(32,32); self.setToolTip('Downloads'); self.setAccessibleName('Downloads')
    def refresh(self,*args): self.update()
    def paintEvent(self,event):
        super().paintEvent(event); p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); active=[r for r,_ in self.owner.downloads if not r.isFinished()]; fg=self.owner.fluid.colors[2]; pen=QPen(QColor('#69d9c6' if active else fg),1.7); pen.setCapStyle(Qt.PenCapStyle.RoundCap); p.setPen(pen)
        for x,y,a,b in [(16,7,16,19),(11,14,16,19),(16,19,21,14),(8,22,8,25),(8,25,24,25),(24,25,24,22)]: p.drawLine(x,y,a,b)
        if active:
            total=sum(max(0,r.totalBytes()) for r in active); received=sum(r.receivedBytes() for r in active); p.setPen(QPen(QColor('#69d9c6'),2)); p.drawArc(QRectF(2,2,28,28),90*16,-int(360*16*min(1,received/total)) if total else -90*16)
        p.end()

class Browser(QMainWindow, TabGroups, BookmarkTools, CloudSync, Extras, DevToolsMixin, Essentials, Completion, ChromeTabTools, ChromeNavigation, SiteControls, RecentTabs, DesktopTools, PasswordTools, LensTools):
    def __init__(self, root, host, restore_switch=False):
        super().__init__(host.pages); self.setWindowFlags(Qt.WindowType.Widget); self.host=host; self.root=root; self.state_file=root/'state.json'; self.retiring=False; self.state=json.loads(json.dumps(DEFAULT))
        try:
            loaded=json.loads(self.state_file.read_text()) if not PRIVATE else {}
            if isinstance(loaded,dict):
                for key,value in loaded.items():
                    if key not in DEFAULT or type(value) is type(DEFAULT[key]): self.state[key]=value
                for key in ('history','bookmarks','drift'):
                    self.state[key]=[x for x in self.state[key] if isinstance(x,dict) and isinstance(x.get('url'),str) and isinstance(x.get('title'),str)]
                self.state['tabs']=[x for x in self.state['tabs'] if isinstance(x,str)]
                self.state['minutes']=max(1,self.state['minutes'])
        except (OSError,ValueError): pass
        migrate(self.state)
        # One-time upgrade: show the bookmarks bar on existing profiles too.
        if not self.state.get("bookmark_bar_default_v3"):
            self.state["bookmark_bar"]=True; self.state["bookmark_bar_default_v3"]=True
        self.state.setdefault('website_theme','Follow browser'); self.state.setdefault('light_sites',[]); self.state.setdefault('reading_font',False); self.state.setdefault('reading_spacing',True)
        self.original_font=QFont(QApplication.instance().font())
        self.state.setdefault('reading_family','OpenDyslexic'); self.state.setdefault('interface_font','System default'); self.state.setdefault('interface_size',13)
        for key,value in [('letter_spacing',3),('word_spacing',8),('line_spacing',165)]: self.state.setdefault(key,value)
        self.profile=QWebEngineProfile(self) if PRIVATE else QWebEngineProfile('TideTab',self)
        if not PRIVATE:
            self.profile.setPersistentStoragePath(str(self.root/'profile')); self.profile.setCachePath(str(self.root/'cache')); self.profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
        self.profile.setPersistentPermissionsPolicy(QWebEngineProfile.PersistentPermissionsPolicy.AskEveryTime)
        self.blocker=Blocker(self.state); self.profile.setUrlRequestInterceptor(self.blocker); self.profile.downloadRequested.connect(self.download)
        self.setWindowTitle('TideTab v0.52.0-dev.12'+(' · Private' if PRIVATE else '')); self.resize(1250,800)
        self.tabs=TabDeck(); self.fluid=FluidTabs(); self.tabs.setTabBar(self.fluid); self.tabs.setTabsClosable(True); self.tabs.setMovable(True); self.tabs.setTabPosition(QTabWidget.TabPosition.North); self.tabs.setDocumentMode(True); self.tabs.tabBar().setExpanding(False); self.tabs.tabBar().setElideMode(Qt.TextElideMode.ElideRight); self.setCentralWidget(self.tabs)
        self.tabs.tabCloseRequested.connect(self.close_tab); self.tabs.currentChanged.connect(self.changed)
        self.bar=QToolBar(); self.bar.setMovable(False); self.bar.setFloatable(False); self.bar.setIconSize(__import__('PyQt6.QtCore',fromlist=['QSize']).QSize(20,20)); self.tabs.layout_.insertWidget(1,self.bar); self.tabs.setCornerWidget(QToolButton()); self.tabs.cornerWidget().setText("+"); self.tabs.cornerWidget().setFixedSize(32,32); self.tabs.cornerWidget().setToolTip("New tab"); self.tabs.cornerWidget().clicked.connect(lambda:self.new_tab(self.home_url())); self.tabs.setCornerWidget(self.tabs.cornerWidget())
        self.wave=TideWave(); self.tabs.layout_.insertWidget(2,self.wave); self.focus_active=False; self.closing=set(); self.closed=[]; self.pinned=set(); self.downloads=[]; self.split_view=None
        self.nav_actions={}
        for label,fn in [('Back',lambda:self.current() and self.current().back()),('Forward',lambda:self.current() and self.current().forward()),('Reload',lambda:self.current() and self.current().reload()),('Home',self.home),('New tab',lambda:self.new_tab(self.home_url()))]:
            self.nav_actions[label]=self.bar.addAction(label,fn)
        self.address=QLineEdit(); self.address.setClearButtonEnabled(False); self.address.setMinimumWidth(100); self.address.setPlaceholderText('Search or enter an address'); self.address.returnPressed.connect(self.navigate); self.bar.addWidget(self.address); self.suggestion_model=QStringListModel(self); self.completer=QCompleter(self.suggestion_model,self); self.completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive); self.completer.setFilterMode(Qt.MatchFlag.MatchContains); self.address.setCompleter(self.completer); self.omnibox=Omnibox(self); self.address.textEdited.connect(self.omnibox.edit)
        self.nav_actions['TideLens']=self.bar.addAction('TideLens',self.open_lens); self.nav_actions['TideLens'].setToolTip('TideLens — select a region to analyze'); self.nav_actions['TideLens'].setVisible(not PRIVATE)
        self.nav_actions['Save']=self.bar.addAction('Save',self.bookmark)
        self.download_button=DownloadButton(self); self.bar.addWidget(self.download_button); self.download_button.clicked.connect(self.download_manager); self.download_popup=None
        self.menu_buttons={}; self.menus={}
        groups=[('Library','Library — history, bookmarks and drifted tabs',[('History',lambda:self.shelf('history')),('Bookmarks',self.bookmark_folders),('Drifted shelf',lambda:self.shelf('drift')),('Reopen closed tab',self.reopen),('Recently closed tabs',self.recently_closed_tabs),('Bookmark all tabs',self.bookmark_all_tabs)]),('Workspace','Workspace — tab and reading tools',[('Search tabs',self.search_tabs),('Canvas Stream',self.canvas),('Focus mode',self.focus_mode),('Split screen',self.split_screen),('Pin / unpin current tab',self.pin),('Reader view',self.reader),('Read aloud',self.speak),('Explain Simply',self.explain),('Explore hub',self.explore_hub)]),('Developer','Developer tools and page source',[('Developer tools     F12',self.toggle_devtools),('View page source     Ctrl+U',self.view_source),('Inspect element',lambda:self.open_devtools(inspect=True))]),('Menu','TideTab menu',[('Find in page',self.find_page),('Copy page link',self.copy_page_link),('Zoom in',lambda:self.zoom_page(.1)),('Zoom out',lambda:self.zoom_page(-.1)),('Reset zoom',self.zoom_page),('Settings',self.settings)])]
        for name,tip,items in groups:
            button=TideMenuButton(self) if name=='Menu' else QToolButton(); button.setText(name if name!='Menu' else ''); button.setToolTip(tip); button.setAccessibleName(name); button.setFixedSize(32,32); button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            menu=RoundedMenu(self); heading=QLabel(name if name!='Menu' else 'TideTab'); heading.setContentsMargins(12,5,12,5); heading.setStyleSheet('font-weight:600;'); menu.items.addWidget(heading)
            for label,fn in items: menu.add_item(label,fn)
            self.menu_buttons[name]=button; self.menus[name]=menu; self.bar.addWidget(button)
            button.clicked.connect(lambda checked=False,n=name:self.open_group(n))
        self.menu_button=self.menu_buttons['Menu']; self.popup=self.menus['Menu']; self.popup.installEventFilter(self.menu_button)
        self.setWindowIcon(QIcon(str(Path(__file__).resolve().parent/'assets'/'tidetab-app.png')))
        for button in self.bar.findChildren(QToolButton)+[self.tabs.cornerWidget()]:
            button.setCursor(Qt.CursorShape.PointingHandCursor); button._motion=HoverOverlay(button,self)
        self.nav_actions['New tab'].setVisible(False)
        self.init_essentials(); self.menus['Menu'].add_item('Site permissions',self.manage_site_permissions); self.menus['Menu'].add_item('Password manager',self.manage_password); self.menus['Menu'].add_item('Saved passwords',self.password_library); self.menus['Menu'].add_item('TideLens settings',self.configure_lens); self.menus['Menu'].add_item('Fill saved login',self.fill_password); self.init_completion(); self.init_groups(); self.init_account_toolbar(self.root, PRIVATE); self.close_button=WindowCloseButton(self); self.close_button.setObjectName("browserClose"); self.close_button.setFixedSize(32,32); self.close_button.setText("×"); self.close_button.setToolTip("Close browser window"); self.close_button.setAccessibleName("Close browser window"); self.close_button.setCursor(Qt.CursorShape.PointingHandCursor); self.close_button.clicked.connect(self.host.close); self.install_window_controls(); self.apply_theme(); urls=list(self.state['tabs']) if restore_switch or self.state.get("restore_tabs",True) else []; self.restoring=True
        restored_views=[]
        saved_pins=self.state.get('pinned_tabs',[])
        if not isinstance(saved_pins,list):saved_pins=[]
        memberships=self.state.get('tab_group_membership',[])
        if not isinstance(memberships,list):memberships=[]
        for index,url in enumerate(urls or [self.home_url()]):
            v=self.new_tab(url or self.home_url()); restored_views.append(v)
            if urls and index in saved_pins:self.set_pinned(v,True)
            elif urls and index<len(memberships):self.restore_group(v,memberships[index])
        selected=active_view(restored_views,self.state.get('active_tab',0)); self.tabs.setCurrentIndex(self.tabs.indexOf(selected)); self.restoring=False; self.refresh_groups(); self.timer=QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(10000); self.init_cloud()
        self._session_timer=QTimer(self); self._session_timer.setSingleShot(True); self._session_timer.setInterval(350); self._session_timer.timeout.connect(self.save); self.fluid.tabMoved.connect(lambda *_:self.schedule_session_save()); self.home_suggestions=HomeSuggestions(self,is_home); self.schedule_session_save()
        self.init_chrome_navigation(); self.init_desktop_tools()
        for key,fn in [('Ctrl+Shift+A',self.search_tabs),('Ctrl+Shift+D',self.bookmark_all_tabs),('Ctrl+Shift+N',lambda:self.launch_mode('--private')),('Ctrl+Shift+B',self.toggle_bookmarks),('Ctrl+D',self.bookmark),('Ctrl+Shift+O',self.bookmark_folders),('Ctrl+T',lambda:self.new_tab(self.home_url())),('Ctrl+L',self.address.setFocus),('Ctrl+W',lambda:self.close_tab(self.tabs.currentIndex())),('Ctrl+Shift+T',self.reopen),('Ctrl+F',self.find_page),('Ctrl+H',lambda:self.shelf('history')),('Ctrl+J',self.download_manager),('Ctrl+Shift+S',self.split_screen),('F9',self.focus_mode),('F12',self.toggle_devtools),('Ctrl+Shift+I',self.toggle_devtools),('Ctrl+U',self.view_source),('Ctrl+Shift+C',lambda:self.open_devtools(inspect=True)),('Ctrl++',lambda:self.zoom_page(.1)),('Ctrl+=',lambda:self.zoom_page(.1)),('Ctrl+-',lambda:self.zoom_page(-.1)),('Ctrl+0',self.zoom_page)]:
            from PyQt6.QtGui import QShortcut,QKeySequence
            s=QShortcut(QKeySequence(key),self); s.activated.connect(fn)
    def _chrome_is_home(self,v): return is_home(self,v.url())
    def _chrome_private(self): return PRIVATE
    def open_group(self,name):
        menu=self.menus[name]
        for other in self.menus.values():
            if other is not menu: other.hide()
        if self.download_popup is not None: self.download_popup.hide()
        if menu.isVisible(): menu.hide()
        else: menu.open_at(self.menu_buttons[name])
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'fluid'): self.fluid.setMaximumWidth(max(80,self.width()-65))
    def current(self): return self.tabs.currentWidget()
    def schedule_session_save(self):
        if not PRIVATE and not self.retiring and not getattr(self,'restoring',False) and hasattr(self,'_session_timer'):self._session_timer.start()
    def save(self):
        if PRIVATE or self.retiring or getattr(self,'restoring',False):return True
        views=[self.tabs.widget(i) for i in range(self.tabs.count()) if self.tabs.widget(i) not in self.closing]
        self.state['tabs']=[saved_url(v.url().toString(),v.page().requestedUrl().toString(),getattr(v,'_session_url','')) for v in views]; self.state['active_tab']=views.index(self.current()) if self.current() in views else 0; self.state['pinned_tabs']=[i for i,v in enumerate(views) if v in self.pinned]
        self.state['tab_groups'],self.state['tab_group_membership']=self.group_snapshot(views)
        try:
            payload=json.dumps(self.state,indent=2)
            if getattr(self,'_saved_payload',None)==payload:return True
            tmp=self.state_file.with_suffix('.tmp'); tmp.write_text(payload); tmp.replace(self.state_file); self._saved_payload=payload; return True
        except OSError as exc:self.statusBar().showMessage('Could not save browsing data: '+str(exc),5000); return False
    def new_tab(self,url=None):
        v=View(self); v._session_url=url or ''; v.loading=False; v.progress=0; self.style_page(v); v.loadProgress.connect(lambda n:self.progress_changed(v,n)); v.loadStarted.connect(lambda:self.loading(v,True)); v.loadFinished.connect(lambda ok:self.loading(v,False)); i=self.tabs.addTab(v,'New tab'); self.tabs.setCurrentIndex(i)
        v.iconChanged.connect(lambda icon:remember_favicon(self,v,icon)); v.iconChanged.connect(lambda icon:self.update_bookmark_icon(v.url().toString(),icon)); v.iconChanged.connect(lambda icon:self.tabs.setTabIcon(self.tabs.indexOf(v),icon) if self.tabs.indexOf(v)>=0 else None); v.titleChanged.connect(lambda title:self.title(v,title)); v.urlChanged.connect(lambda u:self.url_changed(v,u)); v.loadFinished.connect(lambda ok:self.record(v) if ok else None)
        self.configure_desktop_view(v)
        if url:
            if is_home(self,QUrl(url)): url=render(self,ENGINES.get(self.state["engine"],self.state["custom"]))
            v._session_url=url; v.setUrl(QUrl(url))
        self.schedule_session_save(); return v
    def title(self,v,title):
        i=self.tabs.indexOf(v)
        if i>=0: self.tabs.setTabText(i,(title or 'New tab')[:28]); self.tabs.setTabToolTip(i,title)
    def install_window_controls(self):
        if sys.platform in ('win32','darwin'):
            self.close_button.hide()
            return
        self.tabs.strip.addWidget(self.close_button,0,Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    def url_changed(self,v,u):
        if not u.isEmpty():v._session_url=u.toString()
        self.schedule_session_save()
        if is_home(self,u) and u.fragment() in ('customize','drift'):
            v.page().dispatch_home_action(u.fragment())
            v.page().runJavaScript("history.replaceState(null, '', location.pathname + location.search)")
        self.apply_site_zoom(v,u)
        self.style_page(v)
        if v==self.current(): self.omnibox.cancel(); self.address.setText('' if is_home(self,u) else u.toString())
    def changed(self,i):
        if self.retiring:return
        v=self.current()
        if v and not getattr(self,'restoring',False) and hasattr(self,'group_defs') and self.group_defs.get(self.group_for(v),{}).get('collapsed'):self.refresh_groups()
        if v: self.omnibox.cancel(); v.touched=time.time(); self.address.setText('' if is_home(self,v.url()) else v.url().toString()); self.fluid.loading=v.loading; self.fluid.update(); self.wave.begin(v.progress) if v.loading else self.wave.reset()
        self.schedule_session_save()
    def loading(self,v,active):
        v.loading=active
        if active: v.progress=0
        if v==self.current():
            self.fluid.loading=active; self.fluid.update()
            if active: self.wave.begin()
            else: self.wave.finish()
    def progress_changed(self,v,n):
        v.progress=n
        if v==self.current() and v.loading: self.wave.set_progress(n)
    def reading_families(self):
        families=QFontDatabase.families()
        return [f for f in ('OpenDyslexic','Lexend','Atkinson Hyperlegible') if f in families]
    def reading_family(self):
        families=self.reading_families(); preferred=self.state.get('reading_family','OpenDyslexic')
        return preferred if preferred in families else (families[0] if families else None)
    def toggle_site_theme(self,v=None):
        v=v or self.current()
        if not v or not v.url().host(): return
        host=v.url().host().lower(); sites=self.state['light_sites']
        if host in sites: sites.remove(host)
        else: sites.append(host)
        for view in self.findChildren(View): self.style_page(view)
        self.save()
        self.statusBar().showMessage('Website appearance updated: '+host,2500)
    def style_page(self,v):
        mode=self.state.get('website_theme','Follow browser')
        normal=not is_home(self,v.url()) and v.url().scheme() in ('','http','https','file','about')
        excepted=v.url().host().lower() in self.state['light_sites']
        # Follow browser uses the native Qt/Chromium color preference, not inversion.
        # Forced recoloring is an explicit opt-in and never applied to exceptions.
        force=normal and not excepted and mode=='Always dark'
        v.page().setBackgroundColor(QColor('#202124' if force or (normal and not excepted and mode=='Follow browser' and self.browser_dark()) else '#ffffff'))
        attr=getattr(QWebEngineSettings.WebAttribute,'ForceDarkMode',None)
        if attr is not None: v.settings().setAttribute(attr,force)
        css=''
        if normal and (excepted or mode=='Original website'):
            # Do not override authored colors or invert media.
            pass
        elif force and attr is None:
            # Older Qt: only request dark native controls; never repaint authored text.
            css+='html {color-scheme:dark;} '
        if normal and self.state.get('reading_font') and self.reading_family():
            rules,family=local_font_css(self.reading_family(), "TideTabReadingLocal")
            css+=rules
            css+='body, p, h1,h2,h3,h4,h5,h6, li, label, input, textarea, button, select, a, td, th, blockquote, article, main, div:not([class*="icon"]), span:not([class*="icon"]) {font-family:'+family+', sans-serif!important;} '
            css+='pre,code,kbd,samp,pre * {font-family:monospace!important;} '
            if self.state.get('reading_spacing'): css+='p,li,blockquote,article {line-height:%s!important;letter-spacing:%sem!important;word-spacing:%sem!important;} ' % (self.state['line_spacing']/100,self.state['letter_spacing']/100,self.state['word_spacing']/100)
        js="""(() => { const css=%s; function apply(){if(!document.documentElement)return; let el=document.getElementById('tidetab-reading-style'); if(!css){if(el)el.remove();return;} if(!el){el=document.createElement('style');el.id='tidetab-reading-style';(document.head||document.documentElement).appendChild(el);} el.textContent=css;} apply(); if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',apply,{once:true}); })();""" % json.dumps(css)
        scripts=v.page().scripts()
        for old in scripts.find('TideTabReading'): scripts.remove(old)
        hook=QWebEngineScript(); hook.setName('TideTabReading'); hook.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady); hook.setWorldId(QWebEngineScript.ScriptWorldId.ApplicationWorld.value); hook.setRunsOnSubFrames(True); hook.setSourceCode(js); scripts.insert(hook)
        v.page().runJavaScript(js,QWebEngineScript.ScriptWorldId.ApplicationWorld.value)
    def navigate(self,force_search=False,selected=None):
        s=(self.address.text() if selected is None else selected).strip()
        if not s:return
        force_search=force_search or s in self.omnibox.remote
        self.omnibox.cancel()
        if force_search: url=ENGINES.get(self.state['engine'],self.state['custom']).replace('{query}',quote_plus(s))
        elif s.startswith(('https://','http://','about:')): url=s
        elif ' ' not in s and (s=='localhost' or s.startswith('localhost:') or s.startswith('localhost/')): url='http://'+s
        elif ' ' not in s and '.' in s: url='https://'+s
        else: url=ENGINES.get(self.state['engine'],self.state['custom']).replace('{query}',quote_plus(s))
        v=self.current() or self.new_tab(); self.keep_temporary_tab(v); v.setUrl(QUrl(url))
    def home_url(self):
        if self.state.get("home_dashboard",True): return render(self,ENGINES.get(self.state["engine"],self.state["custom"]))
        return self.search_home_url()
    def refresh_home(self):
        url=render(self,ENGINES.get(self.state["engine"],self.state["custom"]))
        for v in self.findChildren(View):
            if is_home(self,v.url()): v.reload()
    def search_home_url(self):
        if self.state['engine'] in HOMES: return HOMES[self.state['engine']]
        if self.state.get('custom_home'): return self.state['custom_home']
        u=urlsplit(self.state['custom']); return f'{u.scheme}://{u.netloc}/'
    def home(self):
        v=self.current() or self.new_tab(); self.keep_temporary_tab(v); v.setUrl(QUrl(self.home_url()))
    def record(self,v):
        if PRIVATE or self.retiring:return
        u=v.url().toString()
        if u.startswith(('http://','https://')):
            self.state['history'].insert(0,{'url':u,'title':v.title() or u,'time':time.time()}); self.state['history']=self.state['history'][:3000]; self.save()
    def close_tab(self,i,remember=True):
        if not 0<=i<self.tabs.count():return
        v=self.tabs.widget(i)
        if v is None:return
        if v in self.closing:return
        if remember:self.remember_closed(v,i)
        self.closing.add(v); self.pinned.discard(v)
        self.schedule_session_save()
        if self.state.get('animations',True):
            self.fluid.dying[id(v)]=time.monotonic(); self.fluid.wake(); QTimer.singleShot(310,lambda:self.finish_close(v))
        else:self.finish_close(v)
    def finish_close(self,v):
        if self.retiring:return
        getattr(self,"canvas_positions",{}).pop(v,None); self.closing.discard(v); self.fluid.pins.discard(id(v)); self.fluid.offsets.pop(id(v),None); self.fluid.dying.pop(id(v),None); self.fluid.birth.pop(id(v),None); self.fluid.widths.pop(id(v),None)
        i=self.tabs.indexOf(v)
        if i<0:return
        if self.tabs.count()==1: self.new_tab(self.home_url())
        elif v is self.current() and not any(self.fluid.isTabVisible(j) and self.tabs.widget(j) is not v and self.tabs.widget(j) not in self.closing for j in range(self.tabs.count())):
            other=next((j for j in range(self.tabs.count()) if self.tabs.widget(j) is not v and self.tabs.widget(j) not in self.closing),None)
            if other is not None:self.tabs.setCurrentIndex(other)
        if getattr(self,"dev_target",None) is v: self.detach_devtools(); self.dev_dock.hide()
        g=self.group_members.pop(id(v),None)
        self.tabs.removeTab(i); self.dispose_closed_view(v)
        if g and not self.group_views(g):self.group_defs.pop(g,None)
        self.refresh_groups(); self.save()
    def tick(self):
        for i in reversed(range(self.tabs.count())):
            v=self.tabs.widget(i)
            if not self.state.get('auto_archive',True):break
            if v is None or v.loading or v.page().recentlyAudible() or v.page().isAudioMuted() or v.url().scheme() not in ('http','https'):continue
            if self.state.get('protect_saved',True) and any(b.get('url')==v.url().toString() for b in self.state['bookmarks']):continue
            if v.page().hasSelection():continue
            if v not in self.closing and v not in self.pinned and v!=self.current() and time.time()-v.touched>=self.state['minutes']*60:
                u=v.url().toString()
                if u.startswith(('http://','https://')):
                    entry={'url':u,'title':v.title() or u}; g=self.group_for(v)
                    if g in self.group_defs:entry.update(group_id=g,group=dict(self.group_defs[g]))
                    self.state['drift'].insert(0,entry); self.close_tab(i,remember=False)
        for i in range(self.tabs.count()):
            v=self.tabs.widget(i); age=max(0,time.time()-v.touched); fraction=min(1,age/max(1,self.state['minutes']*60)); color=QColor(self.palette().color(__import__('PyQt6.QtGui',fromlist=['QPalette']).QPalette.ColorRole.WindowText)); color.setAlphaF(1 if v==self.current() else 1-.55*fraction); self.fluid.setTabTextColor(i,color)
        self.save()
    def bookmark(self):
        v=self.current()
        if not v:return
        u=v.url().toString()
        if u.startswith(('http://','https://')) and not any(x['url']==u for x in self.state['bookmarks']): self.state['bookmarks'].insert(0,{'url':u,'title':v.title() or u}); self.save(); self.statusBar().showMessage('Saved',2000); self.refresh_bookmarks()
    def shelf(self,key):
        if key=="bookmarks":return self.bookmark_folders()
        if key=="history":
            from history_ui import show_history
            return show_history(self)
        from polish import library
        return library(self,key)
    def reader(self):
        self.current().page().runJavaScript("(document.querySelector('article')||document.querySelector('main')||document.body).innerText",self.show_reader)
    def show_reader(self,text):
        from polish import reading
        reading(self,text,'Reader view','A quiet space for the page text.')
    def speak(self):
        try:
            from PyQt6.QtTextToSpeech import QTextToSpeech
            if not hasattr(self,'speech'): self.speech=QTextToSpeech(self)
            self.current().page().runJavaScript("window.getSelection().toString() || (document.querySelector('article')||document.body).innerText",lambda t:self.speech.say((t or '')[:15000]))
        except ImportError: QMessageBox.information(self,'Read aloud','Install python-pyqt6 and qt6-speech with a speech backend.')
    def download_folder(self):
        return Path(self.state.get('download_folder') or QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation) or str(Path.home()/'Downloads')).expanduser()
    def download(self,req):
        folder=self.download_folder()
        name=Path(req.downloadFileName()).name
        if name in ('', '.', '..'): name='download'
        try:
            folder.mkdir(parents=True,exist_ok=True)
        except OSError as exc:
            QMessageBox.warning(self,'Download folder unavailable',str(exc)); req.cancel(); return
        target=folder/name
        if self.state.get('ask_download_location',False):
            path,_=QFileDialog.getSaveFileName(self,'Save download',str(target))
            if not path: req.cancel(); return
        else:
            reserved={Path(p) for r,p in self.downloads if not r.isFinished()}
            n=1
            while target.exists() or target.is_symlink() or target in reserved:
                target=folder/f'{Path(name).stem} ({n}){Path(name).suffix}'; n+=1
            path=str(target)
        req.setDownloadDirectory(str(Path(path).parent)); req.setDownloadFileName(Path(path).name)
        self.downloads.append((req, path))
        req.stateChanged.connect(self.download_state_changed)
        req.stateChanged.connect(lambda state,r=req,p=path:self.remember_download(r,p))
        req.accept()
        self.download_started(req)
        self.cleanup_download_tab(req)
    def download_state_changed(self, state):
        if state == QWebEngineDownloadRequest.DownloadState.DownloadCompleted:
            QTimer.singleShot(0, self.show_completed_downloads)
    def show_completed_downloads(self):
        if self.retiring:return
        if self.download_popup is not None and self.download_popup.isVisible():
            return  # Existing popup refreshes its rows automatically.
        self.download_manager()
    def download_started(self,req):
        for signal in (req.receivedBytesChanged,req.totalBytesChanged,req.stateChanged):
            signal.connect(self.download_button.refresh)
        self.download_button.refresh()
        if self.download_popup and self.download_popup.isVisible(): self.download_manager()
        if not self.state.get('animations',True): return
        fly=QLabel('↓',self); fly.setAlignment(Qt.AlignmentFlag.AlignCenter); fly.setFixedSize(34,34); fly.setStyleSheet('background:#327e75;color:white;border-radius:17px;font-size:23px;'); fly.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        end=self.download_button.mapTo(self,QPoint(0,0)); start=QPoint(self.width()//2,self.height()//2); fly.move(start); fly.show(); fly.raise_()
        anim=QVariantAnimation(fly); anim.setDuration(520); anim.setStartValue(0.); anim.setEndValue(1.); anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.valueChanged.connect(lambda t:fly.move(QPoint(round(start.x()+(end.x()-start.x())*t),round(start.y()+(end.y()-start.y())*t))))
        anim.finished.connect(fly.deleteLater); fly._animation=anim; anim.start()
    def download_manager(self):
        if self.download_popup: self.download_popup.hide(); self.download_popup.deleteLater()
        d=RoundedMenu(self); self.download_popup=d; d.setFixedWidth(390); d.setStyleSheet(self.styleSheet()); layout=d.items
        title=QLabel('Recent downloads'); title.setStyleSheet('font-size:17px;font-weight:600;padding:8px;'); layout.addWidget(title)
        scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setFixedHeight(min(390,max(90,len(self.downloads)*125))); host=QWidget(); rows=QVBoxLayout(host); scroll.setWidget(host); layout.addWidget(scroll)
        if not self.downloads: rows.addWidget(QLabel('No downloads yet.'))
        updates=[]
        for req,path in reversed(self.downloads):
            card=QFrame(); card.setStyleSheet('QFrame {border:0;border-radius:12px;}'); box=QVBoxLayout(card); box.setContentsMargins(10,9,10,9)
            name=QLabel(Path(path).name); name.setTextFormat(Qt.TextFormat.PlainText); name.setWordWrap(True); name.setStyleSheet('font-weight:600;'); box.addWidget(name); progress=QProgressBar(); progress.setFixedHeight(7); progress.setTextVisible(False); progress.setStyleSheet('QProgressBar {border:0;background:#708080;border-radius:3px;} QProgressBar::chunk {background:#69d9c6;border-radius:3px;}'); box.addWidget(progress); status=QLabel(); box.addWidget(status); buttons=QHBoxLayout(); box.addLayout(buttons)
            cancel=MotionButton('Cancel',self); cancel.clicked.connect(req.cancel); buttons.addWidget(cancel)
            op=MotionButton('Open',self); op.clicked.connect(lambda checked=False,p=path:QDesktopServices.openUrl(QUrl.fromLocalFile(p))); buttons.addWidget(op)
            show=MotionButton('Folder',self); show.clicked.connect(lambda checked=False,p=path:QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(p).parent)))); buttons.addWidget(show)
            def refresh(r=req,b=progress,l=status,c=cancel,o=op,p=path):
                total=r.totalBytes(); received=r.receivedBytes(); state=r.state().name; done=state=='DownloadCompleted'; active=not r.isFinished(); b.setVisible(active); b.setRange(0,100 if total>0 else 0); b.setValue(int(100*received/total) if total>0 else 0); l.setText(('Completed' if done else 'Downloading' if active else state.replace('Download',''))+' · '+str(received//1024)+' KiB'); c.setVisible(active); o.setEnabled(done and Path(p).is_file())
            updates.append(refresh); rows.addWidget(card)
        rows.addStretch(); timer=QTimer(d)
        def refresh_rows():
            if not d.isVisible(): timer.stop(); return
            for f in updates: f()
            if all(req.isFinished() for req,_ in self.downloads): timer.stop()
        timer.timeout.connect(refresh_rows); d.open_at(self.download_button); refresh_rows()
        if any(not req.isFinished() for req,_ in self.downloads): timer.start(250)
    def split_screen(self):
        if getattr(self,"_fullscreen_saved",None) is not None:self.exit_fullscreen()
        if self.split_view is not None:
            if getattr(self,"dev_target",None) is not None and self.split_view.isAncestorOf(self.dev_target): self.detach_devtools(); self.dev_dock.hide()
            splitter=self.splitter; self.tabs.stack.setParent(self.tabs.content_host); self.tabs.content_layout.replaceWidget(splitter,self.tabs.stack); self.tabs.stack.show(); self.split_view.deleteLater(); splitter.deleteLater(); self.split_view=None; return
        url,ok=QInputDialog.getText(self,'Split screen','Second website or search:',text=self.home_url())
        if not ok or not url.strip(): return
        url=url.strip()
        if not url.startswith(('https://','http://')): url=ENGINES.get(self.state['engine'],self.state['custom']).replace('{query}',quote_plus(url))
        self.splitter=QSplitter(Qt.Orientation.Horizontal); self.tabs.content_layout.replaceWidget(self.tabs.stack,self.splitter); self.splitter.addWidget(self.tabs.stack)
        pane=QWidget(); layout=QVBoxLayout(pane); layout.setContentsMargins(0,0,0,0); address=QLineEdit(url); layout.addWidget(address); view=View(self); self.split_view=pane; layout.addWidget(view,1); self.splitter.addWidget(pane); self.splitter.setSizes([self.width()//2,self.width()//2]); self.style_page(view)
        def navigate_side():
            text=address.text().strip(); target=text if text.startswith(('https://','http://')) else ENGINES.get(self.state['engine'],self.state['custom']).replace('{query}',quote_plus(text)); view.setUrl(QUrl(target))
        address.returnPressed.connect(navigate_side); view.urlChanged.connect(lambda u:(address.setText(u.toString()),self.apply_site_zoom(view,u),self.style_page(view))); view.loadFinished.connect(lambda ok:self.record(view) if ok else None); view.setUrl(QUrl(url))
    def focus_mode(self):
        if getattr(self,"_fullscreen_saved",None) is not None: self.exit_fullscreen()
        self.focus_active=not self.focus_active
        self.tabs.strip_host.setVisible(not self.focus_active)
        self.bar.setVisible(not self.focus_active)
        self.wave.setVisible(not self.focus_active)
        self.refresh_bookmarks(); self.refresh_groups()
        self.statusBar().showMessage('Focus mode · Press F9 to exit' if self.focus_active else 'Focus mode off',5000)
        if self.current(): self.current().setFocus()
    def canvas(self):
        from living import canvas_dialog
        canvas_dialog(self)
    def set_pinned(self,v,pinned):
        i=self.tabs.indexOf(v)
        if i<0 or v in self.closing:return
        key=id(v)
        if pinned:
            if self.group_for(v):self.assign_group(v,None); i=self.tabs.indexOf(v)
            self.pinned.add(v); self.fluid.pins.add(key)
            target=len(self.pinned)-1
        else:
            self.pinned.discard(v); self.fluid.pins.discard(key)
            target=len(self.pinned)
        self.fluid.birth.pop(key,None); self.fluid.widths.pop(key,None)
        self.fluid.slide_move(i,target); self.fluid.refresh_sizes()
        self.title(v,v.title())
    def pin(self):
        v=self.current()
        if not v:return
        self.set_pinned(v,v not in self.pinned)
        self.save(); self.title(v,v.title()); self.statusBar().showMessage('Pinned — protected from drifting' if v in self.pinned else 'Unpinned',2500)
    def settings(self):
        d=QDialog(self); d.setWindowTitle('TideTab · Settings'); d.resize(860,580)
        outer=QVBoxLayout(d); outer.setContentsMargins(24,22,24,18); outer.setSpacing(16)
        heading=QLabel('Settings'); heading.setStyleSheet('font-size:28px;font-weight:600'); outer.addWidget(heading)
        subtitle=QLabel('Make the web flow your way.'); outer.addWidget(subtitle)
        body=QHBoxLayout(); outer.addLayout(body,1); nav=QListWidget(); nav.setMinimumWidth(145); nav.setMaximumWidth(185); nav.setObjectName("settingsNav"); nav.setMouseTracking(True); nav.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel); body.addWidget(nav); stack=QStackedWidget(); body.addWidget(stack,1)
        def section(name,description):
            nav.addItem(name); scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.Shape.NoFrame); scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); page=QWidget(); layout=QVBoxLayout(page); layout.setContentsMargins(20,12,20,12); title=QLabel(name); title.setStyleSheet('font-size:22px;font-weight:600'); layout.addWidget(title); note=QLabel(description); note.setWordWrap(True); layout.addWidget(note); form=QFormLayout(); form.setVerticalSpacing(16); form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows); form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow); layout.addSpacing(14); layout.addLayout(form); layout.addStretch(); scroll.setWidget(page); stack.addWidget(scroll); return form
        switches=[]
        def toggle(form,label,value):
            w=Switch(); w.motion=self.state.get('animations',True); w.setAccessibleName(label); w.setChecked(value); w.anim.stop(); w.step(float(value)); form.addRow(label,w); switches.append(w); return w
        f=section('Appearance','Choose a palette and how the browser moves.'); theme=QComboBox(); theme.addItems(['System','Light','Dark','Seafoam','Warm Sand','Dark Slate']); theme.setCurrentText(self.state['theme']); f.addRow('Theme',theme); motion=toggle(f,'Smooth animations',self.state.get('animations',True)); website=QComboBox(); website.addItems(['Follow browser','Always dark','Original website']); website.setCurrentText(self.state['website_theme']); f.addRow('Website appearance',website); website.setToolTip('Follow browser: native website themes, no forced recoloring. Always dark: experimental Chromium recoloring, may alter images. Original website: no forced recoloring.'); explore=toggle(f,'Explore · larger controls',self.state['explore'])
        f=section('Accessibility','Choose a specialized reading font. If none are installed, run python install-fonts.py in the TideTab folder, then restart. No silent system-font fallback.'); reading=toggle(f,'Dyslexia-friendly reading font',self.state['reading_font']); spacing=toggle(f,'Extra reading spacing',self.state['reading_spacing'])
        ui_font=QComboBox(); ui_font.addItem('System default')
        ui_font.addItems([name for name in ('Google Sans','Inter','Roboto','Lexend','Atkinson Hyperlegible','OpenDyslexic') if name in QFontDatabase.families()]); ui_font.setCurrentText(self.state.get('interface_font','System default')); f.addRow('Interface font',ui_font)
        ui_size=QSpinBox(); ui_size.setRange(11,20); ui_size.setValue(self.state.get('interface_size',13)); ui_size.setSuffix(' px'); f.addRow('Interface size',ui_size)
        ui_preview=QLabel('TideTab · Search the web · Aa 123'); ui_preview.setWordWrap(True); f.addRow('Interface preview',ui_preview)
        def preview_ui():
            font=QFont(self.original_font); font.setFamily(self.original_font.family() if ui_font.currentText()=='System default' else ui_font.currentText()); font.setPixelSize(ui_size.value()); ui_preview.setStyleSheet('font-size:'+str(ui_size.value())+'px'); ui_preview.setFont(font)
        ui_font.currentTextChanged.connect(preview_ui); ui_size.valueChanged.connect(preview_ui); preview_ui()
        reset_ui=QPushButton('Reset interface typography'); reset_ui.clicked.connect(lambda: (ui_font.setCurrentIndex(0),ui_size.setValue(13))); f.addRow(reset_ui)
        font_choice=QComboBox(); font_choice.addItems(self.reading_families()); font_choice.setCurrentText(self.reading_family() or ''); f.addRow('Reading font',font_choice)
        if not self.reading_families():
            reading.setChecked(False); reading.setEnabled(False); font_choice.addItem('No accessibility fonts installed'); font_choice.setEnabled(False)
        def spin(label,key,lo,hi):
            w=QSpinBox(); w.setRange(lo,hi); w.setValue(self.state[key]); w.setSuffix('%'); f.addRow(label,w); return w
        letters=spin('Letter spacing','letter_spacing',0,20); words=spin('Word spacing','word_spacing',0,40); lines=spin('Line height','line_spacing',100,250)
        reading_preview=QLabel('The quick brown fox jumps over the lazy dog.\nReading should feel comfortable.'); reading_preview.setWordWrap(True); f.addRow('Reading preview',reading_preview)
        def update_reading_preview():
            font=QFont(font_choice.currentText() if self.reading_families() else self.original_font.family()); font.setPointSize(15); font.setLetterSpacing(QFont.SpacingType.PercentageSpacing,100+letters.value() if spacing.isChecked() else 100); font.setWordSpacing(words.value()/100*20 if spacing.isChecked() else 0); reading_preview.setFont(font)
        font_choice.currentTextChanged.connect(update_reading_preview); letters.valueChanged.connect(update_reading_preview); words.valueChanged.connect(update_reading_preview); spacing.toggled.connect(update_reading_preview); update_reading_preview()
        f=section('Search & home','Choose where Home and new tabs take you.'); engine=QComboBox(); engine.addItems(list(ENGINES)+['Custom']); engine.setCurrentText(self.state['engine']); f.addRow('Search engine',engine); custom=QLineEdit(self.state['custom']); f.addRow('Search URL ({query})',custom); custom_home=QLineEdit(self.state.get('custom_home','')); custom_home.setPlaceholderText('Optional HTTPS homepage'); f.addRow('Custom homepage',custom_home); dashboard=toggle(f,'Use TideTab Home',self.state.get('home_dashboard',True))
        online=toggle(f,'Online search suggestions',self.state.get('online_suggestions',True) and not PRIVATE); online.setEnabled(not PRIVATE)
        note=QLabel('When enabled, partial search text is sent to your selected search engine. Disabled in private windows and for custom search engines.'); note.setWordWrap(True); f.addRow(note)
        def custom_fields():
            enabled=engine.currentText()=='Custom'; custom.setEnabled(enabled); custom_home.setEnabled(enabled)
        engine.currentTextChanged.connect(lambda _:custom_fields()); custom_fields()
        f=section('Accounts','Google website sign-in is separate from TideTab authentication. Website cookies stay in this browsing profile.'); google_link=toggle(f,'Show Google website sign-in shortcut',self.state.get('google_integration',True)); google_link.setEnabled(not PRIVATE)
        if not PRIVATE:
            from accounts import password_dialog
            set_password=MotionButton('Set / change TideTab password',self); set_password.clicked.connect(lambda:password_dialog(self)); f.addRow(set_password)
            from deletion import begin
            if self.root != data_root():
                remove=MotionButton('Remove profile from this device',self); remove.clicked.connect(lambda: (d.reject(), QTimer.singleShot(0,lambda:begin(self,False)))); f.addRow(remove)
            if self.account_meta:
                delete=MotionButton('Delete account permanently',self); delete.clicked.connect(lambda: (d.reject(), QTimer.singleShot(0,lambda:begin(self,True)))); f.addRow(delete)
        f=section('Living tabs','Inactive pages drift into your searchable shelf. Pinned, loading, audio and selected-text tabs are protected. Unsaved forms may still be archived.'); archive=toggle(f,'Automatically archive tabs',self.state.get('auto_archive',True)); protect=toggle(f,'Protect bookmarked pages',self.state.get('protect_saved',True)); minutes=QSpinBox(); minutes.setRange(1,10080); minutes.setValue(self.state['minutes']); minutes.setSuffix(' min'); f.addRow('Archive after',minutes); preview=MotionButton('Preview Tide wave',self); sample=TideWave(); sample.bg=self.wave.bg; f.addRow(sample); preview.clicked.connect(lambda: (sample.begin(), sample.set_progress(85), QTimer.singleShot(1200,sample.finish))); f.addRow(preview)
        f=section('Downloads','Choose where files are saved. Downloads can start without a save dialog.'); folder=QLineEdit(str(self.download_folder())); folder.setReadOnly(True); change=MotionButton('Change folder',self); reset=MotionButton('Use system Downloads folder',self); f.addRow('Location',folder); f.addRow(change); f.addRow(reset)
        def choose_folder():
            chosen=QFileDialog.getExistingDirectory(d,'Choose download folder',folder.text())
            if chosen: folder.setText(chosen)
        change.clicked.connect(choose_folder)
        reset.clicked.connect(lambda:folder.setText(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation) or str(Path.home()/'Downloads')))
        ask=toggle(f,'Ask where to save each file',self.state.get('ask_download_location',False))
        f=section('Privacy & data','Basic tracker blocking and local browsing data.'); block=toggle(f,'Tracker blocking',self.state['block']); clear=MotionButton('Clear browsing history',self); clear.clicked.connect(self.clear_history); f.addRow(clear)
        def update_switch_motion(enabled):
            for w in switches:
                w.motion=enabled
                if not enabled:
                    w.anim.stop(); w.step(float(w.isChecked()))
        motion.toggled.connect(update_switch_motion)
        f=section('About TideTab','Version 0.52.0-dev.12 · Fluid UI · Qt WebEngine'); f.addRow(QLabel('Ctrl+F  Find in page\nCtrl+Shift+T  Reopen closed tab\nCtrl+H  History\nCtrl+T  New tab'))
        def switch(i):
            if not 0 <= i < stack.count(): return
            for j in range(stack.count()):
                page=stack.widget(j); old=getattr(page,'_fade',None)
                if old is not None:
                    old.stop(); old.deleteLater(); page._fade=None
                if page.graphicsEffect() is not None: page.setGraphicsEffect(None)
            stack.setCurrentIndex(i)
            if not motion.isChecked(): return
            page=stack.currentWidget(); effect=QGraphicsOpacityEffect(page); effect.setOpacity(.65); page.setGraphicsEffect(effect)
            anim=QVariantAnimation(page); anim.setEasingCurve(QEasingCurve.Type.OutCubic); anim.setDuration(190); anim.setStartValue(.65); anim.setEndValue(1.); anim.valueChanged.connect(effect.setOpacity)
            def finish():
                if page.graphicsEffect() is effect: page.setGraphicsEffect(None)
                page._fade=None; anim.deleteLater()
            anim.finished.connect(finish); page._fade=anim; anim.start()
        nav.currentRowChanged.connect(switch); nav.setCurrentRow(0)
        footer=QHBoxLayout(); outer.addLayout(footer); footer.addStretch(); cancel=MotionButton('Cancel',self); save=MotionButton('Save changes',self); footer.addWidget(cancel); footer.addWidget(save); cancel.clicked.connect(d.reject)
        def commit():
            if engine.currentText()=='Custom':
                u=QUrl(custom.text().replace('{query}','test'))
                if '{query}' not in custom.text() or u.scheme()!='https' or not u.host(): QMessageBox.warning(d,'Invalid search URL','Use an HTTPS URL containing {query}.'); return
                h=QUrl(custom_home.text().strip())
                if custom_home.text().strip() and (h.scheme()!='https' or not h.host()): QMessageBox.warning(d,'Invalid homepage','Use a valid HTTPS homepage.'); return
            self.state.update(online_suggestions=online.isChecked(),interface_font=ui_font.currentText(),interface_size=ui_size.value(),home_dashboard=dashboard.isChecked(),google_integration=google_link.isChecked(),download_folder=folder.text(),ask_download_location=ask.isChecked(),animations=motion.isChecked(),website_theme=website.currentText(),reading_font=reading.isChecked(),reading_family=font_choice.currentText() if self.reading_families() else self.state['reading_family'],reading_spacing=spacing.isChecked(),letter_spacing=letters.value(),word_spacing=words.value(),line_spacing=lines.value(),custom_home=custom_home.text().strip(),theme=theme.currentText(),engine=engine.currentText(),custom=custom.text(),minutes=minutes.value(),auto_archive=archive.isChecked(),protect_saved=protect.isChecked(),block=block.isChecked(),explore=explore.isChecked()); self.omnibox.cancel(); self.apply_theme(); self.refresh_home(); self.save(); d.accept()
        save.setObjectName("primaryAction"); save.clicked.connect(commit); from polish import fade; fade(self,d); d.exec()
    def clear_history(self):
        if QMessageBox.question(self,'Clear history','Remove saved browsing history?')==QMessageBox.StandardButton.Yes: self.state['history']=[]; self.closed.clear(); self.save()
    def browser_dark(self):
        return self.system_dark if self.state.get("theme")=="System" else self.state.get("theme") in ("Dark","Dark Slate")
    def interface_family(self):
        name=self.state.get("interface_font","System default")
        return name if name in QFontDatabase.families() else self.original_font.family()
    def apply_theme(self):
        self.system_dark=SYSTEM_PALETTE.color(QPalette.ColorRole.Window).lightness()<128
        bg,panel,fg,muted,accent,line={'Light':('#e9edf2','#ffffff','#202124','#5f6368','#dce3ed','#d4d9e0'),'Dark':('#202124','#303134','#e8eaed','#aeb4bd','#41454c','#45474b'),'Seafoam':('#edf3f0','#ffffff','#203b36','#627c74','#d4e9df','#d5e1db'),'Warm Sand':('#f3eee5','#fffdf8','#463b30','#857363','#eddfc9','#e4d9c8'),'Dark Slate':('#202a31','#2c3942','#e6efed','#a0b5b8','#3c555b','#40515a')}.get(self.state['theme'],('#e9edf2','#ffffff','#202124','#5f6368','#dce3ed','#d4d9e0')); size=max(16,self.state.get("interface_size",13)) if self.state['explore'] else self.state.get("interface_size",13)
        if self.state['theme']=='System':
            from desktop_theme import browser_colors
            bg,panel,fg,muted,accent,line=browser_colors(SYSTEM_PALETTE)
        self.wave.bg=panel; self.wave.motion=self.state.get('animations',True); self.fluid.motion=self.wave.motion; self.fluid.wake(); self.wave.update(); self.fluid.colors=(bg,panel,fg,muted,accent); self.fluid.update()
        palette=QApplication.instance().palette()
        for role,color in [(QPalette.ColorRole.Window,bg),(QPalette.ColorRole.Base,panel),(QPalette.ColorRole.WindowText,fg),(QPalette.ColorRole.Text,fg),(QPalette.ColorRole.Button,panel),(QPalette.ColorRole.ButtonText,fg)]:palette.setColor(role,QColor(color))
        QApplication.instance().setPalette(palette)
        hints=QApplication.styleHints(); setter=getattr(hints,'setColorScheme',None)
        if setter and hasattr(Qt,'ColorScheme'):setter(Qt.ColorScheme.Dark if self.browser_dark() else Qt.ColorScheme.Light)
        self.sync_devtools_theme()
        font=QFont(self.original_font)
        font.setFamily(self.interface_family()); font.setPixelSize(size)
        QApplication.instance().setFont(font)
        for view in self.findChildren(View): self.style_page(view)
        self.setStyleSheet(f"""
        QMainWindow,QDialog {{background:{bg};color:{fg};}}
        QWidget {{font-size:{size}px;color:{fg};}}
        QToolBar {{background:{panel};border:0;padding:5px 8px;spacing:3px;}}
        QWidget#bookmarkStrip {{background:{panel};border:0;}}
        QWidget#bookmarkStrip QToolButton {{background:transparent;padding:1px 6px;min-height:0px;min-width:0px;border:0;border-radius:5px;}}
        QWidget#bookmarkStrip QToolButton:focus {{border:0;}}
        QWidget#bookmarkStrip QToolButton:hover {{background:{accent};}}
        QMenu#bookmarkMenu {{padding:4px;border-radius:7px;}}
        QMenu#bookmarkMenu::item {{padding:5px 25px 5px 25px;border-radius:4px;}}
        QDockWidget::title {{background:{panel};padding:8px;}}
        QMainWindow::separator {{background:{line};height:5px;width:5px;}}
        QToolButton#browserClose {{font-size:23px;padding:0;border-radius:6px;}}
        QToolButton#browserClose:hover {{background:transparent;}}
        QToolButton:disabled {{color:{muted};}}
        QToolButton {{background:transparent;border:0;border-radius:15px;padding:3px;min-width:24px;min-height:24px;}}
        QToolButton:hover,QPushButton:hover {{background:{accent};}}
        QToolButton:pressed,QPushButton:pressed {{background:{line};}}
        QScrollArea {{border:0;background:transparent;}}
        QLineEdit,QTextEdit,QPlainTextEdit,QListWidget,QComboBox,QSpinBox {{background:{panel};border:1px solid {line};border-radius:16px;padding:7px 12px;selection-background-color:{accent};selection-color:{fg};}}
        QToolBar QLineEdit {{background:{bg};border:1px solid transparent;padding:5px 12px;min-height:22px;}}
        QToolButton::menu-indicator {{image:none;width:0px;}}
        QLineEdit:focus {{border:1px solid {muted};}}
        QTabWidget::pane {{border:1px solid {line};background:{panel};}}
        QTabBar {{background:{bg};}}
        QTabBar::close-button {{subcontrol-position:right;}}
        QPushButton {{background:{panel};border:1px solid {line};border-radius:12px;padding:9px 14px;}}
        QMenu {{background:{panel};border:1px solid {line};menu-scrollable:1;padding:4px;border-radius:14px;}}
        QPushButton#popupItem {{background:transparent;border:0;border-radius:11px;text-align:left;padding:5px 12px;}}
        QPushButton#popupItem:hover {{background:{accent};}}
        QPushButton#popupItem:pressed {{background:{line};}}
        QPushButton:focus,QToolButton:focus,QComboBox:focus,QSpinBox:focus {{border:1px solid {muted};}}
        QToolButton:disabled:hover {{background:transparent;}}
        QMenu::item {{padding:5px 22px;border-radius:6px;}}
        QMenu::item:selected,QListWidget::item:selected {{background:{accent};color:{fg};}}
        QListWidget::item {{padding:10px;}}
        QScrollBar:vertical {{background:transparent;width:9px;margin:4px 0;}}
        QScrollBar:horizontal {{background:transparent;height:9px;margin:0 4px;}}
        QScrollBar::handle {{background:{muted};border-radius:4px;min-height:28px;min-width:28px;}}
        QScrollBar::handle:hover {{background:{accent};}}
        QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
        QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal {{width:0;}}
        QScrollBar::add-page,QScrollBar::sub-page {{background:transparent;}}
        QListWidget#fluidList,QListWidget#settingsNav {{border:0;padding:6px;outline:0;}}
        QListWidget#fluidList::item {{padding:0;border:0;}}
        QListWidget#settingsNav::item {{padding:12px;border-radius:10px;margin:2px;}}
        QListWidget#settingsNav::item:hover:!selected {{background:{line};}}
        QListWidget#settingsNav::item:selected {{background:{accent};color:{fg};}}
        QPushButton#primaryAction {{background:{accent};font-weight:600;}}
        QPushButton:disabled {{color:{muted};background:{bg};}}
        QStatusBar {{background:{bg};color:{muted};}}
        """)
        for menu in self.menus.values(): menu.setStyleSheet(self.styleSheet())
        paths={'TideLens':[[(12,2),(14.5,9.5),(22,12),(14.5,14.5),(12,22),(9.5,14.5),(2,12),(9.5,9.5),(12,2)]],'Back':[[(14,5),(7,12),(14,19)]],'Forward':[[(10,5),(17,12),(10,19)]],'Reload':[[(19,8),(19,3)],[(19,8),(14,8)],[(19,8),(15,4),(9,4),(5,8),(5,15),(9,19),(15,19),(19,15)]],'Home':[[(3,11),(12,3),(21,11)],[(6,9),(6,21),(18,21),(18,9)],[(10,21),(10,14),(14,14),(14,21)]],'New tab':[[(12,4),(12,20)],[(4,12),(20,12)]],'Save':[[(6,3),(18,3),(18,21),(12,16),(6,21),(6,3)]],'Library':[[(4,4),(8,4),(8,20),(4,20),(4,4)],[(11,4),(15,4),(15,20),(11,20),(11,4)],[(17,5),(20,4),(23,19),(20,20),(17,5)]],'Workspace':[[(3,4),(10,4),(10,10),(3,10),(3,4)],[(14,4),(21,4),(21,10),(14,10),(14,4)],[(3,14),(10,14),(10,20),(3,20),(3,14)],[(14,14),(21,14),(21,20),(14,20),(14,14)]],'Developer':[[(8,6),(3,12),(8,18)],[(16,6),(21,12),(16,18)],[(14,4),(10,20)]],'Menu':[[(5,6),(19,6)],[(5,12),(19,12)],[(5,18),(19,18)]]}
        for name,lines in paths.items():
            pix=QPixmap(48,48); pix.fill(Qt.GlobalColor.transparent); painter=QPainter(pix); painter.setRenderHint(QPainter.RenderHint.Antialiasing); painter.scale(2,2); pen=QPen(QColor(fg),1.7); pen.setCapStyle(Qt.PenCapStyle.RoundCap); pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin); painter.setPen(pen)
            for points in lines:
                for a,b in zip(points,points[1:]): painter.drawLine(QPointF(*a),QPointF(*b))
            painter.end(); pix.setDevicePixelRatio(2); icon=QIcon(pix)
            if name=='Menu': self.menu_buttons[name].update()
            elif name in self.menu_buttons: self.menu_buttons[name].setIcon(icon)
            else: self.nav_actions[name].setIcon(icon); self.nav_actions[name].setToolTip(name)
        self.refresh_bookmarks(); self.fluid.refresh_sizes()
    def focusInEvent(self,event):
        super().focusInEvent(event)
        if not PRIVATE: mark_used(self.root)
    def changeEvent(self,event):
        super().changeEvent(event)
        from PyQt6.QtCore import QEvent
        if event.type()==QEvent.Type.ActivationChange and self.isActiveWindow() and not PRIVATE: mark_used(self.root)
    def prepare_switch(self):
        if any(not req.isFinished() for req,_ in self.downloads):
            QMessageBox.information(self,'Switch profile','Finish or cancel active downloads before switching profiles.'); return False
        if self._account_lock.locked():
            QMessageBox.information(self,'Switch profile','Account refresh in progress. Please try again shortly.'); return False
        if not self.save():
            QMessageBox.warning(self,'Switch profile','Browsing data could not be saved. The current profile will stay open.'); return False
        return True
    def retire(self):
        self.close_lens()
        self.retiring=True; self.restoring=True; self._session_timer.stop(); self.home_suggestions.timer.stop(); self.timer.stop(); self.fluid.anim.stop(); self.wave.reset()
        if hasattr(self,'account_timer'):self.account_timer.stop()
        if hasattr(self,'sync_timer'):self.sync_timer.stop()
        self.detach_devtools(); self.tabs.blockSignals(True)
        # Destroy pages before their owning Chromium profile.
        for view in self.findChildren(QWebEngineView):
            if not sip.isdeleted(view):
                view.blockSignals(True); view.stop(); sip.delete(view)
        self.profile.setUrlRequestInterceptor(None)
        sip.delete(self.profile)
    def closeEvent(self,event): self.close_lens(); self.detach_devtools(); self.save(); super().closeEvent(event)

class BrowserWindow(QMainWindow):
    def __init__(self,root):
        super().__init__(); self.resize(1250,800); self.pending=None; self.pending_delete=None; self.browser=None
        self.pages=QStackedWidget(self); self.setCentralWidget(self.pages)
        self.base_font=QFont(QApplication.instance().font()); self.load(root)
    def load(self,root,restore_switch=False):
        QApplication.instance().setFont(self.base_font)
        browser=Browser(root,self,restore_switch); self.browser=browser
        self.pages.addWidget(browser); self.pages.setCurrentWidget(browser); self.setWindowTitle(browser.windowTitle()); self.setWindowIcon(browser.windowIcon())
        if hasattr(self,"updates"): browser.menus["Menu"].add_item("Check for updates",self.updates.start)
        if not PRIVATE:mark_used(root)
    def queue_switch(self,root):
        if PRIVATE or root==self.browser.root:return
        self.pending=root; QTimer.singleShot(0,self.switch_pending)
    def switch_pending(self):
        root=self.pending; self.pending=None
        if root is None or root==self.browser.root:return
        if QApplication.activeModalWidget() is not None:
            self.pending=root; QTimer.singleShot(100,self.switch_pending); return
        old=self.browser
        if not old.prepare_switch():return
        if old._fullscreen_saved is not None: old.exit_fullscreen()
        # Construct the target while the old profile is still recoverable.
        try:
            QApplication.instance().setFont(self.base_font)
            target=Browser(root,self,True); target.hide()
        except Exception as exc:
            old.apply_theme(); QMessageBox.warning(self,'Switch profile',str(exc)); return
        self.pages.addWidget(target); self.pages.setCurrentWidget(target)
        self.browser=target; self.setWindowTitle(target.windowTitle())
        if hasattr(self,"updates"): target.menus["Menu"].add_item("Check for updates",self.updates.start)
        if getattr(self,"welcome_sync_requested",False):
            self.welcome_sync_requested=False
            QTimer.singleShot(0,lambda:target.sync_dialog())
        old_root=old.root
        old.hide(); self.pages.removeWidget(old); old.retire(); sip.delete(old)
        if self.pending_delete == old_root:
            from shutil import rmtree
            doomed=self.pending_delete; self.pending_delete=None
            try: rmtree(doomed)
            except OSError as exc: QMessageBox.warning(self,"Profile cleanup incomplete",str(exc))
        mark_used(root)
    def closeEvent(self,event):
        if hasattr(self,"updates") and self.updates.pending and not self.browser.prepare_switch():
            event.ignore(); return
        self.pending=None
        if self.browser is not None:
            self.browser.close_lens(); self.browser.detach_devtools(); self.browser.save()
        super().closeEvent(event)

if __name__=='__main__':
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('TideTab.Browser')
    app=QApplication(sys.argv); app.setApplicationName('TideTab'); app.setDesktopFileName('tidetab'); app.setWindowIcon(QIcon(str(Path(__file__).resolve().parent/'assets'/'tidetab-app.png')))
    if sys.platform != 'darwin': app.setStyle('Fusion')
    if sys.platform in ('win32','darwin'):
        from platform_support import data_root
        for font_file in (data_root()/"fonts").rglob("*"):
            if font_file.suffix.lower() in (".ttf", ".otf") and "Google Sans Text" not in font_file.parts: QFontDatabase.addApplicationFont(str(font_file))
    from desktop_theme import picker_palette
    SYSTEM_PALETTE=picker_palette(app)
    if not PRIVATE and '--default' not in sys.argv and '--profile' not in sys.argv:
        from startup_picker import pick_profile
        candidates=remembered_profiles(ROOT)
        if len(candidates)>1:
            selected=pick_profile(ROOT,candidates)
            if selected is None: sys.exit(0)
            ROOT=selected
        elif candidates: ROOT=candidates[0]
        FILE=ROOT/'state.json'
    w=BrowserWindow(ROOT); w.show()
    if not PRIVATE:
        from update_ui import Updates
        w.updates=Updates(w); w.browser.menus["Menu"].add_item("Check for updates",w.updates.start)
    if not PRIVATE: mark_used(ROOT)
    if FIRST_RUN and not PRIVATE and ROOT==data_root():
        QTimer.singleShot(0,lambda:show_welcome(w.browser))
    code=app.exec()
    if not PRIVATE and hasattr(w,"updates"):
        try: w.updates.on_exit()
        except Exception as exc:
            print("Update scheduling failed:",exc,file=sys.stderr)
    sys.exit(code)
