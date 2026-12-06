"""Opt-in per-account sync controller and explicit conflict resolution UI."""
import copy,threading,uuid,sys,time,json,re
from PyQt6.QtCore import QObject,pyqtSignal,QTimer
from PyQt6.QtWidgets import *
from accounts import URL,KEY
from sync_core import API,exchange,shared_snapshot,digest,valid_url,SHARED
from bookmark_model import migrate
from tab_groups import clean_group
from polish import heading
LABELS={'bookmarks':'Bookmarks and folders','drift':'Drifted Shelf','preferences':'Themes, preferences and homepage shortcuts','history':'Browsing history','tabs':'Open tabs and tab groups (other devices)'}
class SyncSignals(QObject):
    finished=pyqtSignal(object); devices=pyqtSignal(object)
class CloudSync:
    def init_cloud(self):
        self._sync_busy=False; self._sync_forces={}; self._sync_conflicts={}; self._sync_status='Not enabled'; self._sync_pending=None; self._sync_devices_pending=None; self._sync_devices=[]
        self.sync_signals=SyncSignals(self); self.sync_signals.finished.connect(self.sync_finished); self.sync_signals.devices.connect(self.sync_devices_finished)
        self.sync_timer=QTimer(self); self.sync_timer.setInterval(30000); self.sync_timer.timeout.connect(self.sync_tick)
        if not self.account_private:
            self.menus['Menu'].add_item('Cloud sync',self.sync_dialog); self.menus['Library'].add_item('Tabs from other devices',self.remote_tabs_dialog); self.sync_timer.start(); QTimer.singleShot(3000,self.sync_tick)
    def sync_identity(self):
        if self.account_private or self.retiring:return None
        session=self.account_session or {}; uid=self.account_meta.get('uid',''); u=(session.get('user') or {}).get('id','')
        if not isinstance(u,str) or u.replace('-','')!=uid or not session.get('access_token'):return None
        try:return str(uuid.UUID(u)),session['access_token'],self._account_generation
        except ValueError:return None
    def sync_config(self):
        uid=self.account_meta.get('uid',''); cfg=self.state.get('cloud_sync',{})
        if not uid or not isinstance(cfg,dict) or cfg.get('uid')!=uid or not isinstance(cfg.get('device'),str) or not re.fullmatch('[a-f0-9]{32}',cfg['device']) or not isinstance(cfg.get('collections'),list) or not isinstance(cfg.get('baselines'),dict):return None
        return cfg
    def device_key(self,cfg):return 'device_'+cfg['device']
    def device_snapshot(self):
        rows=[]; groups={}
        for i in range(self.tabs.count()):
            v=self.tabs.widget(i); u=v.url().toString()
            if v in self.closing or not valid_url(u):continue
            g=self.group_for(v); meta=self.group_defs.get(g)
            if meta:groups[g]=dict(meta)
            rows.append({'url':u,'title':v.title()[:4096] or u,'group':g if meta else None,'pinned':v in self.pinned})
        return {'label':{'win32':'Windows','darwin':'macOS'}.get(sys.platform,'Linux')+' device','tabs':rows,'groups':groups}
    def sync_tick(self):
        if self.retiring or self.account_private:return
        if self._sync_pending is not None:
            if QApplication.activeModalWidget() is None:
                result=self._sync_pending; self._sync_pending=None; self.sync_finished(result)
            return
        if self._sync_busy or QApplication.activeModalWidget() is not None:return
        identity=self.sync_identity(); cfg=self.sync_config()
        if not cfg or not cfg.get('enabled'):return
        if not identity:self._sync_status='Offline / sign in to sync';return
        enabled=cfg.get('collections',[])
        try:
            snapshots={k:shared_snapshot(self.state,k) for k in SHARED if k in enabled}
            if 'tabs' in enabled:snapshots[self.device_key(cfg)]=self.device_snapshot()
        except (ValueError,TypeError,KeyError) as e:self._sync_status='Could not prepare sync: '+str(e);return
        if not snapshots:return
        uid,token,generation=identity; baselines=dict(cfg.get('baselines',{})); forces=copy.deepcopy(self._sync_forces); device=cfg['device']; self._sync_busy=True; self._sync_status='Syncing…'
        def work():
            try:result=exchange(API(URL,KEY,token,uid),snapshots,baselines,forces)
            except Exception as e:result={'_sync':{'action':'error','message':str(e)}}
            try:self.sync_signals.finished.emit((uid,generation,device,result))
            except RuntimeError:pass
        threading.Thread(target=work,daemon=True).start()
    def sync_finished(self,message):
        self._sync_busy=False
        if self.retiring:return
        if QApplication.activeModalWidget() is not None:self._sync_pending=message;return
        uid,generation,device,results=message; identity=self.sync_identity(); cfg=self.sync_config()
        if not identity or (identity[0],identity[2])!=(uid,generation) or not cfg or not cfg.get('enabled') or cfg['device']!=device:return
        errors=[]; conflicts={}; prefs_changed=False; bookmarks_changed=False
        for k,result in results.items():
            if k not in cfg.get('collections',[]) and k!=self.device_key(cfg) and k!='_sync':continue
            if k==self.device_key(cfg) and 'tabs' not in cfg.get('collections',[]):continue
            action=result['action']; self._sync_forces.pop(k,None)
            if action=='error':errors.append(LABELS.get(k,k)+': '+result['message']);continue
            if action=='conflict':conflicts[k]=result;continue
            if action=='pull':
                if digest(shared_snapshot(self.state,k))!=result['local']:continue
                # Preserve data not eligible for upload (e.g. local file bookmarks).
                data=result['data']
                # Retain a local recovery copy before applying any remote replacement.
                try:
                    path=self.root/('cloud-sync-backup-'+k+'.json'); tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(shared_snapshot(self.state,k),ensure_ascii=False,indent=2),encoding='utf-8'); tmp.replace(path)
                except OSError as e:errors.append('Could not back up '+k+': '+str(e));continue
                if k=='bookmarks':
                    local=[x for x in self.state['bookmarks'] if not valid_url(x.get('url'))]; self.state['bookmarks']=local+data['items'];self.state['bookmark_folders']=data['folders'];migrate(self.state);bookmarks_changed=True
                elif k=='preferences':self.state.update(data);prefs_changed=True
                else:self.state[k]=[x for x in self.state[k] if not valid_url(x.get('url'))]+data['items']
            if k in SHARED:cfg.setdefault('baselines',{})[k]=result['hash']
        self._sync_conflicts=conflicts
        if prefs_changed:self.apply_theme();self.refresh_home();self.refresh_bookmarks()
        elif bookmarks_changed:self.refresh_bookmarks()
        self.save()
        self._sync_status=('Conflicts require your choice: '+', '.join(LABELS.get(k,k) for k in conflicts) if conflicts else 'Last sync '+time.strftime('%H:%M:%S'))+ ('\n'+'; '.join(errors) if errors else '')
        if conflicts or errors:self.statusBar().showMessage('Cloud sync needs attention — open Menu → Cloud sync',5000)
    def sync_dialog(self):
        if not self.account_meta or self.account_private:QMessageBox.information(self,'Cloud sync','Sign in to TideTab in a normal profile first.');return
        if self._sync_busy or self._sync_pending is not None:QMessageBox.information(self,'Cloud sync','A sync is running or waiting for an open dialog to close. Try again shortly.');return
        cfg=self.sync_config() or {'uid':self.account_meta['uid'],'device':uuid.uuid4().hex,'enabled':False,'collections':['bookmarks','drift','preferences','tabs'],'baselines':{}}
        d=QDialog(self); d.setWindowTitle('Cloud sync'); d.resize(570,490); l=QVBoxLayout(d); heading(l,'Cloud sync','Opt in to share selected data with your TideTab account. Data is stored in Supabase, not end-to-end encrypted. URLs can contain private information. Passwords, cookies, wallpapers and local file paths are not synced.')
        enabled=QCheckBox('Enable cloud sync on this device'); enabled.setChecked(cfg.get('enabled',False));l.addWidget(enabled); checks={}
        for k,label in LABELS.items():
            b=QCheckBox(label);b.setChecked(k in cfg.get('collections',[]));l.addWidget(b);checks[k]=b
        status=QLabel(self._sync_status);status.setTextFormat(__import__('PyQt6.QtCore',fromlist=['Qt']).Qt.TextFormat.PlainText);status.setWordWrap(True);l.addWidget(status)
        choices={}
        for k,conflict in self._sync_conflicts.items():
            row=QHBoxLayout(); row.addWidget(QLabel(LABELS.get(k,k))); combo=QComboBox();combo.addItem('Do not resolve',None);combo.addItem('Replace cloud with this device','push')
            if conflict['remote'] is not None:combo.addItem('Replace this device with cloud','pull')
            row.addWidget(combo);l.addLayout(row);choices[k]=combo
        if choices:
            note=QLabel('Both copies differ. A resolution replaces the selected collection; export bookmarks first if needed.');note.setWordWrap(True);l.addWidget(note)
        l.addStretch();buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject);l.addWidget(buttons)
        if d.exec()!=QDialog.DialogCode.Accepted:return
        cfg['enabled']=enabled.isChecked();cfg['collections']=[k for k,b in checks.items() if b.isChecked()]; self.state['cloud_sync']=cfg
        for k,combo in choices.items():
            if combo.currentData() and k in cfg['collections']:self._sync_forces[k]={**self._sync_conflicts[k],'choice':combo.currentData()}
        if not cfg['enabled']:self._sync_forces.clear();self._sync_conflicts.clear();self._sync_status='Disabled (existing cloud data retained)'
        self.save();QTimer.singleShot(0,self.sync_tick)
    def remote_tabs_dialog(self):
        identity=self.sync_identity();cfg=self.sync_config()
        if not identity or not cfg or not cfg.get('enabled') or 'tabs' not in cfg.get('collections',[]):QMessageBox.information(self,'Other devices','Enable open-tab sync and sign in first.');return
        if getattr(self,'_devices_busy',False):return
        uid,token,generation=identity;device=cfg['device'];self._devices_busy=True;self.statusBar().showMessage('Fetching device sessions…',5000)
        def work():
            try:result=API(URL,KEY,token,uid).devices()
            except Exception as e:result=str(e)
            try:self.sync_signals.devices.emit((uid,generation,device,result))
            except RuntimeError:pass
        threading.Thread(target=work,daemon=True).start()
    def sync_devices_finished(self,message):
        self._devices_busy=False
        if self.retiring:return
        uid,generation,device,result=message;identity=self.sync_identity();cfg=self.sync_config()
        if not identity or (identity[0],identity[2])!=(uid,generation) or not cfg or not cfg.get('enabled') or cfg['device']!=device or 'tabs' not in cfg.get('collections',[]):return
        if QApplication.activeModalWidget() is not None:return
        if isinstance(result,str):QMessageBox.warning(self,'Other devices',result);return
        d=QDialog(self);d.setWindowTitle('Tabs from other devices');d.resize(650,450);l=QVBoxLayout(d);heading(l,'Other devices','Open a copy of a remote session, preserving its groups. Your current tabs stay open.');items=QListWidget();l.addWidget(items);sessions=[]
        for row in result:
            if row.get('collection')==self.device_key(cfg) or not isinstance(row.get('data'),dict):continue
            data=row['data'];tabs=data.get('tabs');
            if not isinstance(tabs,list):continue
            tabs=[x for x in tabs if isinstance(x,dict) and valid_url(x.get('url'))][:300]
            if not tabs:continue
            sessions.append((data,tabs));items.addItem(str(data.get('label','Device'))[:60]+' · '+str(len(tabs))+' tabs · '+str(row.get('updated_at',''))[:19])
        if not sessions:items.addItem('No other device sessions yet')
        b=QPushButton('Open selected session');b.setEnabled(bool(sessions));l.addWidget(b);b.clicked.connect(d.accept);done=QPushButton('Cancel');done.clicked.connect(d.reject);l.addWidget(done);items.setCurrentRow(0)
        if d.exec()!=QDialog.DialogCode.Accepted or not 0<=items.currentRow()<len(sessions):return
        data,tabs=sessions[items.currentRow()]; defs=data.get('groups',{});defs=defs if isinstance(defs,dict) else {};mapping={}
        for row in tabs:
            v=self.new_tab(row['url']);g=row.get('group');meta=clean_group(defs.get(g)) if isinstance(g,str) else None
            if meta and not row.get('pinned'):
                if g not in mapping:mapping[g]=uuid.uuid4().hex;self.group_defs[mapping[g]]={**meta,'collapsed':False}
                self.restore_group(v,mapping[g])
            elif row.get('pinned') is True:self.set_pinned(v,True)
        self.refresh_groups();self.save()
