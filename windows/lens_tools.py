"""In-page region selection and docked TideLens results."""
import hashlib, math
from concurrent.futures import ThreadPoolExecutor
from PyQt6.QtCore import Qt, QRect, QBuffer, QIODevice, QTimer, QEvent, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPen, QPixmap, QTextDocument
from PyQt6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QLineEdit,QComboBox,QDialogButtonBox,QMessageBox,QPushButton,QToolButton,QTextBrowser,QWidget,QFrame,QInputDialog)
from platform_support import secret
from lens_core import analyze, DEFAULT_MODEL, related_search_url

class RegionSelector(QWidget):
    selected=pyqtSignal(object)
    def __init__(self, view):
        super().__init__(view)
        self.snapshot=view.grab(); self.start=None; self.end=None; self.done=False
        self.setGeometry(view.rect()); self.setCursor(Qt.CursorShape.CrossCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus); self.setMouseTracking(True)
        view.installEventFilter(self)
        self.show(); self.raise_(); self.setFocus()
    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.Resize,QEvent.Type.Hide): self.finish(None)
        return False
    def finish(self,image):
        if self.done:return
        self.done=True; self.parentWidget().removeEventFilter(self); self.hide(); self.selected.emit(image); self.deleteLater()
    def keyPressEvent(self,event):
        if event.key()==Qt.Key.Key_Escape:self.finish(None);event.accept()
        else:super().keyPressEvent(event)
    def paintEvent(self,event):
        p=QPainter(self); p.drawPixmap(self.rect(),self.snapshot); p.fillRect(self.rect(),QColor(0,0,0,100))
        if self.start is not None and self.end is not None:
            r=QRect(self.start,self.end).normalized().intersected(self.rect())
            p.save();p.setClipRect(r);p.drawPixmap(self.rect(),self.snapshot);p.restore()
            p.setPen(QPen(QColor('#a8c7fa'),2));p.drawRoundedRect(r,4,4)
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(30,32,36,235));p.drawRoundedRect(12,12,300,34,17,17)
        p.setPen(QColor('white'));p.drawText(24,34,'Select an area  ·  Esc to cancel')
    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:self.start=event.position().toPoint();self.end=self.start;self.update()
    def mouseMoveEvent(self,event):
        if self.start is not None:self.end=event.position().toPoint();self.update()
    def mouseReleaseEvent(self,event):
        if event.button()!=Qt.MouseButton.LeftButton or self.start is None:return
        r=QRect(self.start,event.position().toPoint()).normalized().intersected(self.rect())
        if r.width()<8 or r.height()<8:self.start=None;self.end=None;self.update();return
        sx=self.snapshot.width()/max(1,self.width());sy=self.snapshot.height()/max(1,self.height())
        x=math.ceil(r.x()*sx);y=math.ceil(r.y()*sy);right=math.floor((r.x()+r.width())*sx);bottom=math.floor((r.y()+r.height())*sy)
        self.finish(self.snapshot.toImage().copy(x,y,right-x,bottom-y))

class SafeAnswer(QTextBrowser):
    def loadResource(self,kind,url):
        # Model output cannot fetch remote images or read local resources.
        return None
    def show_answer(self,text):
        self.document().setMarkdown(text,QTextDocument.MarkdownFeature.MarkdownDialectGitHub | QTextDocument.MarkdownFeature.MarkdownNoHTML)
        self.verticalScrollBar().setValue(0)

class LensTools:
    def _lens_key_id(self):
        return 'tidelens-api:'+hashlib.sha256(str(self.root.resolve()).encode()).hexdigest()
    def configure_lens(self):
        if self._chrome_private():return
        try:
            d=QDialog(self);d.setWindowTitle('TideLens settings');f=QFormLayout(d)
            provider=QComboBox();provider.addItems(['Disabled','Gemini','Ollama']);provider.setCurrentText(self.state.get('lens_provider','Disabled'))
            model=QLineEdit(self.state.get('lens_model',DEFAULT_MODEL));key=QLineEdit();key.setEchoMode(QLineEdit.EchoMode.Password);key.setPlaceholderText('Leave blank to keep stored key')
            f.addRow('Provider',provider);f.addRow('Model',model);f.addRow('Gemini API key',key)
            note=QLabel('Gemini uses your own project quota and may charge if billing is enabled. Ollama requires a locally installed vision model. No key is stored in browser settings.');note.setWordWrap(True);f.addRow(note)
            clear=QPushButton('Forget stored Gemini key');f.addRow(clear)
            def forget():
                try:secret('clear',self._lens_key_id());key.clear();QMessageBox.information(d,'TideLens','Stored key removed.')
                except Exception:QMessageBox.warning(d,'TideLens','Could not remove key from secure storage.')
            clear.clicked.connect(forget)
            def changed(name):model.setText(DEFAULT_MODEL if name=='Gemini' else 'qwen3-vl:2b' if name=='Ollama' else '')
            provider.currentTextChanged.connect(changed)
            buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);f.addRow(buttons)
            def save():
                try:
                    if provider.currentText()=='Gemini' and key.text().strip():secret('store',self._lens_key_id(),key.text().strip())
                    if provider.currentText()=='Gemini' and not secret('lookup',self._lens_key_id()):raise ValueError('Missing key')
                    if provider.currentText()!='Disabled' and not model.text().strip():raise ValueError('Missing model')
                    self.state['lens_provider']=provider.currentText();self.state['lens_model']=model.text().strip();self.save();d.accept()
                except Exception:QMessageBox.warning(d,'TideLens','Could not save configuration. Check model and secure credential storage.')
            buttons.accepted.connect(save);buttons.rejected.connect(d.reject);d.exec()
        except Exception:QMessageBox.warning(self,'TideLens','Could not open TideLens settings.')
    def close_lens(self):
        selector=getattr(self,'_lens_selector',None)
        if selector is not None:selector.finish(None)
        panel=getattr(self,'_lens_panel',None)
        if panel is not None:
            self._lens_panel=None;panel.hide();panel.cleanup();panel.deleteLater()
    def open_lens(self):
        if self._chrome_private():QMessageBox.information(self,'TideLens','Unavailable in private windows.');return
        try:
            provider=self.state.get('lens_provider','Disabled')
            if provider=='Disabled':self.configure_lens();return
            self.close_lens()
            v=self.current()
            if v is None:return
            selector=RegionSelector(v);self._lens_selector=selector
            def selected(image):
                self._lens_selector=None
                if image is None or image.isNull():return
                try:
                    if max(image.width(),image.height())>1800:image=image.scaled(1800,1800,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
                    buffer=QBuffer();buffer.open(QIODevice.OpenModeFlag.WriteOnly)
                    if not image.save(buffer,'PNG'):raise ValueError('Image encoding failed')
                    data=bytes(buffer.data());buffer.close()
                    self._lens_results(provider,self.state.get('lens_model',DEFAULT_MODEL),image,data)
                except Exception:QMessageBox.warning(self,'TideLens','Could not capture the selected region.')
            selector.selected.connect(selected)
        except Exception:QMessageBox.warning(self,'TideLens','Could not capture the selected region.')
    def _lens_results(self,provider,model,image,data):
        panel=QFrame();panel.setObjectName('lensPanel');panel.setMinimumWidth(260);panel.setMaximumWidth(700)
        panel.setStyleSheet('QFrame#lensPanel {background:palette(window);border-left:1px solid palette(mid);} QTextBrowser#lensAnswer {background:transparent;border:0;padding:4px;} QLabel#lensTitle {font-size:18px;font-weight:600;}')
        layout=QVBoxLayout(panel);layout.setContentsMargins(14,10,14,12);layout.setSpacing(9)
        header=QHBoxLayout();title=QLabel('✦  TideLens');title.setObjectName('lensTitle');header.addWidget(title,1)
        for text,tip,fn in [('↻','Select another area',self.open_lens),('×','Close TideLens',self.close_lens)]:
            b=QToolButton();b.setText(text);b.setToolTip(tip);b.setAccessibleName(tip);b.clicked.connect(fn);header.addWidget(b)
        layout.addLayout(header)
        preview=QLabel();preview.setAlignment(Qt.AlignmentFlag.AlignCenter);preview.setPixmap(QPixmap.fromImage(image).scaled(240,120,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation));layout.addWidget(preview)
        note=QLabel('Selected area · '+provider);layout.addWidget(note)
        answer=SafeAnswer();answer.setObjectName('lensAnswer');answer.setOpenLinks(False);answer.setOpenExternalLinks(False);answer.setPlainText('Ask about the selected area.');layout.addWidget(answer,1)
        question=QLineEdit();question.setPlaceholderText('Ask about this selection…');layout.addWidget(question)
        send=QPushButton('Analyze selection');layout.addWidget(send)
        discover=QPushButton('Find related web results');layout.addWidget(discover)
        consent=QLabel('By sending, you share this crop and question'+(' with Google. Free-tier data may be used to improve its products; billing depends on your project.' if provider=='Gemini' else ' with local Ollama.')+' Follow-ups include the previous answer.');consent.setWordWrap(True);layout.addWidget(consent)
        executor=ThreadPoolExecutor(max_workers=1);timer=QTimer(panel);timer.setInterval(100);future=None;previous='';closed=False;discovery=False
        def cleanup():
            nonlocal closed
            if closed:return
            closed=True;timer.stop();executor.shutdown(wait=False,cancel_futures=True)
        panel.cleanup=cleanup
        panel.destroyed.connect(lambda:executor.shutdown(wait=False,cancel_futures=True))
        def start(related=False):
            nonlocal future,discovery
            if closed or future is not None:return
            try:key=secret('lookup',self._lens_key_id()) if provider=='Gemini' else ''
            except Exception:answer.setPlainText('Secure key storage unavailable.');return
            discovery=bool(related)
            prompt=('Give one concise search-engine query describing this image, at most 12 words. Return only the query, no explanation, no personal identifiers.' if discovery else question.text().strip() or 'Explain what is shown in this selection.')
            send.setEnabled(False);discover.setEnabled(False);question.setEnabled(False);answer.setPlainText('Analyzing…');future=executor.submit(analyze,provider,model,key,data,prompt,'' if discovery else previous);timer.start()
        def poll():
            nonlocal future,previous
            if closed or future is None or not future.done():return
            timer.stop()
            try:
                result=future.result()
                if discovery:
                    answer.setPlainText('Review the proposed search terms before opening web results.')
                    query,ok=QInputDialog.getText(panel,'Related web results','Review or edit the query sent to Google Search:',text=' '.join(result.split())[:300])
                    if ok and not closed and not self._chrome_private():self.new_tab(related_search_url(query))
                else:
                    previous=result;answer.show_answer(previous);question.clear();question.setPlaceholderText('Ask a follow-up question…');send.setText('Ask follow-up')
            except Exception as exc:answer.setPlainText(str(exc) if isinstance(exc,(RuntimeError,ValueError)) else 'AI request failed.')
            future=None;send.setEnabled(True);discover.setEnabled(True);question.setEnabled(True)
        timer.timeout.connect(poll);send.clicked.connect(lambda: start(False));discover.clicked.connect(lambda: start(True));question.returnPressed.connect(lambda: start(False))
        self._lens_panel=panel;self.tabs.content_splitter.addWidget(panel);self.tabs.content_splitter.setStretchFactor(0,1);self.tabs.content_splitter.setStretchFactor(1,0);panel.show();self.tabs.content_splitter.setSizes([max(300,self.width()-380),380]);question.setFocus()
