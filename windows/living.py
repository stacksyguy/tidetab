from PyQt6.QtWidgets import *
from PyQt6.QtCore import Qt, QRectF, QPointF, QVariantAnimation, QEasingCurve
from PyQt6.QtGui import QColor, QPainter, QPen, QFont, QFontMetrics, QIcon


def canvas_dialog(owner):
    d=QDialog(owner); d.setWindowTitle('Canvas Stream · TideTab'); d.resize(960,650)
    bg,panel,fg,muted,accent=owner.fluid.colors
    layout=QVBoxLayout(d); layout.setContentsMargins(22,20,22,18); layout.setSpacing(12)
    heading=QLabel('Canvas Stream'); heading.setStyleSheet('font-size:26px;font-weight:600'); layout.addWidget(heading)
    note=QLabel('Your workspace, in flow. Drag to arrange · Double-click to open'); note.setStyleSheet(f'color:{muted}'); layout.addWidget(note)
    search=QLineEdit(); search.setPlaceholderText('Find a tab…'); layout.addWidget(search)
    scene=QGraphicsScene(d); view=QGraphicsView(scene); view.setRenderHint(QPainter.RenderHint.Antialiasing); view.setFrameShape(QFrame.Shape.NoFrame); view.setAlignment(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignTop); view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag); layout.addWidget(view,1)
    view.setBackgroundBrush(QColor(bg)); cards=[]; headings=[]
    class Card(QGraphicsObject):
        def __init__(self,tab):
            super().__init__(); self.tab=tab; self.hover=0.; self.anim=QVariantAnimation(self); self.anim.setDuration(150); self.anim.setEasingCurve(QEasingCurve.Type.OutCubic); self.anim.valueChanged.connect(self.step)
            self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable|QGraphicsItem.GraphicsItemFlag.ItemIsSelectable); self.setAcceptHoverEvents(True); self.setCursor(Qt.CursorShape.OpenHandCursor)
        def boundingRect(self): return QRectF(0,0,258,108)
        def step(self,value): self.hover=float(value); self.update()
        def fade(self,target):
            self.anim.stop()
            if not owner.state.get('animations',True): self.step(target); return
            self.anim.setStartValue(self.hover); self.anim.setEndValue(float(target)); self.anim.start()
        def hoverEnterEvent(self,e): self.fade(1); super().hoverEnterEvent(e)
        def hoverLeaveEvent(self,e): self.fade(0); super().hoverLeaveEvent(e)
        def mousePressEvent(self,e): self.setZValue(2); self.setCursor(Qt.CursorShape.ClosedHandCursor); super().mousePressEvent(e)
        def mouseReleaseEvent(self,e): self.setZValue(0); self.setCursor(Qt.CursorShape.OpenHandCursor); super().mouseReleaseEvent(e); bounds()
        def paint(self,p,option,widget=None):
            p.setRenderHint(QPainter.RenderHint.Antialiasing); a,b=QColor(panel),QColor(accent); t=self.hover*.65
            fill=QColor.fromRgbF(a.redF()*(1-t)+b.redF()*t,a.greenF()*(1-t)+b.greenF()*t,a.blueF()*(1-t)+b.blueF()*t)
            p.setBrush(fill); p.setPen(QPen(QColor(muted if self.isSelected() else accent),1)); p.drawRoundedRect(QRectF(1,1,256,106),15,15)
            icon=self.tab.icon(); p.setPen(QColor(fg)); p.setBrush(QColor(accent)); p.drawRoundedRect(QRectF(14,13,30,30),9,9)
            if not icon.isNull(): icon.paint(p,19,18,20,20)
            else: p.drawText(QRectF(14,13,30,30),int(Qt.AlignmentFlag.AlignCenter),'T')
            p.setPen(QColor(muted)); p.drawText(QRectF(190,14,53,28),int(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter),'Pinned' if self.tab in owner.pinned else '⋮⋮')
            f=QFont(d.font()); f.setBold(True); p.setFont(f); p.setPen(QColor(fg)); p.drawText(QRectF(14,51,230,24),int(Qt.AlignmentFlag.AlignVCenter),QFontMetrics(f).elidedText(self.tab.title() or 'New Tab',Qt.TextElideMode.ElideRight,230))
            f.setBold(False); p.setFont(f); p.setPen(QColor(muted)); p.drawText(QRectF(14,77,230,20),int(Qt.AlignmentFlag.AlignVCenter),QFontMetrics(f).elidedText(self.tab.url().host() or 'TideTab Home',Qt.TextElideMode.ElideRight,230))
        def mouseDoubleClickEvent(self,event):
            i=owner.tabs.indexOf(self.tab)
            if i>=0: owner.tabs.setCurrentIndex(i); d.accept()
    groups={}
    for i in range(owner.tabs.count()):
        tab=owner.tabs.widget(i); text=(tab.title()+' '+tab.url().host()).lower(); topic=next((n for n,words in [('Communication',['chat.google','gmail','discord','outlook']),('Learning',['wiki','school','learn','course','docs']),('Development',['github','stackoverflow','gitlab','python']),('Shopping',['shop','amazon','ebay']),('Media',['youtube','video','music','spotify']),('Search',['google','duckduckgo','bing','brave'])] if any(w in text for w in words)), 'Other'); groups.setdefault(topic,[]).append(tab)
    for topic,tabs in groups.items():
        f=QFont(d.font()); f.setBold(True); h=scene.addSimpleText(f'{topic}  ·  {len(tabs)}',f); h.setBrush(QColor(fg)); group=[]; headings.append((h,group))
        for tab in tabs:
            c=Card(tab); scene.addItem(c); cards.append((c,(tab.title()+' '+tab.url().toString()).lower())); group.append(c)
    def bounds():
        r=scene.itemsBoundingRect().adjusted(-12,-12,20,20); scene.setSceneRect(r.united(QRectF(0,0,max(1,view.viewport().width()-4),max(1,view.viewport().height()-4))))
    def arrange():
        y=12; cols=max(1,min(3,(view.viewport().width()-24)//274))
        for h,group in headings:
            h.setPos(12,y); y+=32
            for j,c in enumerate(group): c.setPos(12+(j%cols)*274,y+(j//cols)*122)
            y+=((len(group)+cols-1)//cols)*122+18
        bounds()
    row=QHBoxLayout(); layout.addLayout(row); count=QLabel(f'{len(cards)} open tabs'); count.setStyleSheet(f'color:{muted}'); row.addWidget(count); row.addStretch(); reset=QPushButton('Reset layout'); row.addWidget(reset); close=QPushButton('Done'); row.addWidget(close); close.clicked.connect(d.accept); reset.clicked.connect(arrange)
    def filter_cards(q):
        for c,t in cards: c.setVisible(q.lower() in t)
        for h,g in headings: h.setVisible(any(c.isVisible() for c in g))
        count.setText(f'{sum(c.isVisible() for c,_ in cards)} of {len(cards)} tabs')
    search.textChanged.connect(filter_cards)
    d.show(); arrange()
    for c,_ in cards:
        if c.tab in getattr(owner,'canvas_positions',{}): c.setPos(owner.canvas_positions[c.tab])
    bounds(); d.exec(); owner.canvas_positions={c.tab:c.pos() for c,_ in cards if owner.tabs.indexOf(c.tab)>=0}
