import json, re
from pathlib import Path
from PyQt6.QtWidgets import *
from PyQt6.QtCore import QUrl, QTimer
from PyQt6.QtWebEngineCore import QWebEnginePage
from PyQt6.QtWebEngineWidgets import QWebEngineView

class Extras:
    def explain(self):
        v=self.current()
        if v:v.page().runJavaScript("window.getSelection().toString()",self.explain_text)
    def explain_text(self,text):
        if not text or not text.strip():QMessageBox.information(self,'Explain Simply','Select some text on the page first.');return
        replacements={'utilize':'use','approximately':'about','subsequently':'later','commence':'start','terminate':'end','facilitate':'help','numerous':'many','sufficient':'enough','demonstrate':'show','prior to':'before','in order to':'to','consequently':'as a result'}
        simplified=text
        for a,b in replacements.items():simplified=re.sub(r'\b'+a+r'\b',b,simplified,flags=re.I)
        from polish import reading
        reading(self,simplified,'Explain Simply','Offline vocabulary simplification only. Not an AI explanation or fact check.')
    def explore_hub(self):
        d=QDialog(self); d.setWindowTitle('Explore · TideTab'); d.resize(720,520); l=QVBoxLayout(d); l.setContentsMargins(24,22,24,20); l.setSpacing(14)
        h=QLabel('Discover something new'); h.setStyleSheet('font-size:28px;font-weight:600'); l.addWidget(h)
        search=QLineEdit(); search.setPlaceholderText('What would you like to learn?'); l.addWidget(search)
        from urllib.parse import quote_plus
        def go():
            if search.text().strip():
                from urllib.parse import urlsplit
                ENGINES={"Google":"https://www.google.com/search?q={query}","DuckDuckGo":"https://duckduckgo.com/?q={query}","Brave":"https://search.brave.com/search?q={query}","Bing":"https://www.bing.com/search?q={query}"}
                url=ENGINES.get(self.state['engine'],self.state['custom']).replace('{query}',quote_plus(search.text().strip())); d.accept(); self.new_tab(url)
        search.returnPressed.connect(go); grid=QGridLayout(); l.addLayout(grid)
        for i,(label,url) in enumerate([('Learn · Khan Academy','https://www.khanacademy.org/'),('Discover · Wikipedia','https://www.wikipedia.org/'),('Science · NASA','https://science.nasa.gov/'),('Books · Gutenberg','https://www.gutenberg.org/'),('Art · Google Arts & Culture','https://artsandculture.google.com/'),('Maps · OpenStreetMap','https://www.openstreetmap.org/')]):
            b=QPushButton(label); b.setMinimumHeight(78); b.setStyleSheet('font-size:18px;border-radius:16px'); grid.addWidget(b,i//2,i%2); b.clicked.connect(lambda checked=False,u=url:(d.accept(),self.new_tab(u)))
        toggle=QCheckBox('Use larger browser controls'); toggle.setChecked(self.state['explore']); l.addWidget(toggle)
        def change(value): self.state['explore']=value; self.apply_theme(); self.save()
        toggle.toggled.connect(change); l.addWidget(QLabel('Explore is not a parental control or content filter.')); from polish import fade; fade(self,d); d.exec()
