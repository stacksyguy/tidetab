"""Explicit deletion of the active named profile."""
import json, re, shutil
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from PyQt6.QtWidgets import QMessageBox, QInputDialog
from PyQt6.QtCore import QTimer
from accounts import URL, KEY, accounts_dialog
from platform_support import data_root, secret

def delete_remote(session):
    req=Request(URL+'/functions/v1/delete-account',data=b'{"confirmation":"DELETE"}',headers={'apikey':KEY,'Authorization':'Bearer '+session['access_token'],'Content-Type':'application/json'},method='POST')
    try:
        with urlopen(req,timeout=25) as response:
            if json.loads(response.read()).get('success') is not True: raise RuntimeError('Deletion was not confirmed.')
    except HTTPError as exc:
        raise RuntimeError('Account deletion rejected (HTTP %s). Sign in again and retry.' % exc.code) from None

def begin(owner, permanent):
    root=owner.root; base=data_root()/'profiles'
    if owner.account_private or root.parent!=base or root.is_symlink() or not re.fullmatch(r'[A-Za-z0-9_-]{1,40}',root.name):
        QMessageBox.warning(owner,'Delete profile','Only named profiles can be removed.'); return
    if not owner.prepare_switch(): return
    uid=owner.account_meta.get('uid') or (root.name.split('_',1)[1] if re.fullmatch(r'(google|email)_[a-f0-9]{32}',root.name) else None)
    if permanent and not owner.account_meta.get('uid'): return
    text,ok=QInputDialog.getText(owner,'Delete account' if permanent else 'Remove local profile','Permanently erase this profile and its browsing data'+(' and TideTab account' if permanent else ' from this device')+'? Downloaded files outside the profile and your Google account are unaffected. Type DELETE to confirm.')
    if not ok or text!='DELETE': return
    if not owner._account_lock.acquire(blocking=False):
        QMessageBox.warning(owner,"Delete profile","Account refresh in progress. Try again."); return
    try:
        if permanent:
            def authenticated(session):
                if session['user']['id'].replace('-','')!=uid: raise RuntimeError('Sign in with the account you are deleting.')
                delete_remote(session)
            if not accounts_dialog(owner, authenticated): return
        owner._account_generation+=1
        if hasattr(owner,'account_timer'): owner.account_timer.stop()
    finally:
        owner._account_lock.release()
    owner._account_generation+=1
    if hasattr(owner,'account_timer'): owner.account_timer.stop()
    if uid:
        try: secret('clear',uid)
        except Exception as exc: QMessageBox.warning(owner,'Credential cleanup','Could not clear keyring entry: '+str(exc))
    owner.account_session=None; owner.account_meta={}
    owner.host.pending_delete=root
    owner.host.queue_switch(data_root())
