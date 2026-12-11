import ast, types, unittest, weakref
from pathlib import Path
from unittest.mock import Mock
from desktop_logic import page_ranges,temporary_download,google_landing,google_session_cookie,restored_mode

# Exercise the actual mixin methods using a narrow Qt-free harness. Native Qt
# signals, rendering and platform windows still need real-device tests.
root=Path(__file__).resolve().parents[1]
module=ast.parse((root/'desktop_tools.py').read_text())
cls=next(n for n in module.body if isinstance(n,ast.ClassDef) and n.name=='DesktopTools')
ns=dict(weakref=weakref,sip=types.SimpleNamespace(isdeleted=lambda v:False),temporary_download=temporary_download,google_landing=google_landing,google_session_cookie=google_session_cookie,restored_mode=restored_mode)
exec(compile(ast.Module(body=[cls],type_ignores=[]),'desktop_tools.py','exec'),ns)
Tools=ns['DesktopTools']
class FakeView:
    def __init__(self): self._page=object(); self.loading=False; self.hide=Mock(); self.setParent=Mock(); self.stop=Mock(); self.deleteLater=Mock()
    def page(self):return self._page
class Tabs:
    def __init__(self,views): self.views=views; self.selection=len(views)-1
    def count(self):return len(self.views)
    def widget(self,i):return self.views[i]
    def indexOf(self,v):return self.views.index(v) if v in self.views else -1
    def setCurrentIndex(self,i):self.selection=i
class Signal:
    def __init__(self):self.fns=[]
    def connect(self,fn):self.fns.append(fn)
    def disconnect(self,fn):self.fns.remove(fn)
    def emit(self):
        for f in self.fns[:]:f()
class Request:
    def __init__(self,v):self.v=v; self.finished=False; self.stateChanged=Signal(); self.status='DownloadInProgress'
    def page(self):return self.v.page()
    def state(self):return types.SimpleNamespace(name=self.status)
    def isSavePageDownload(self):return False
    def isFinished(self):return self.finished
class TestDesktopLogic(unittest.TestCase):
    def test_all_pages(self):self.assertEqual(page_ranges('  '),[])
    def test_page_ranges(self):self.assertEqual(page_ranges('1-3, 5, 9-10'),[(1,3),(5,5),(9,10)])
    def test_bad_pages(self):
        for text in ['0','4-2','-2','1,,2','abc','1.5','999999','1-']:
            with self.subTest(text=text),self.assertRaises(ValueError):page_ranges(text)
    def test_active_download(self):self.assertTrue(temporary_download(True,False,False,False,False,'DownloadInProgress'))
    def test_completed_download(self):self.assertTrue(temporary_download(True,False,False,False,False,'DownloadCompleted'))
    def test_protected_tabs(self):
        for args in [(False,False,False,False,False),(True,True,False,False,False),(True,False,True,False,False),(True,False,False,True,False),(True,False,False,False,True)]:self.assertFalse(temporary_download(*args,'DownloadInProgress'))
    def test_failed_or_pending_downloads(self):
        for state in ('DownloadRequested','DownloadCancelled','DownloadInterrupted'):self.assertFalse(temporary_download(True,False,False,False,False,state))
    def test_google_landing(self):self.assertTrue(google_landing('https://www.google.com/?authuser=0'))
    def test_google_not_landing(self):
        for u in ('https://accounts.google.com/','https://www.google.com.evil.test/','http://www.google.com/','https://www.google.com/search?q=x','https://www.google.com:443/','https://www.google.com@evil.test/'):
            self.assertFalse(google_landing(u))
    def test_cookie_scope(self):
        self.assertTrue(google_session_cookie(b'SID','.google.com')); self.assertFalse(google_session_cookie(b'SID','google.com.evil.test')); self.assertFalse(google_session_cookie(b'OTHER','.google.com')); self.assertFalse(google_session_cookie(b'SID','.google.com',True))
    def test_nested_fullscreen(self):
        for a,b,result in [(False,False,False),(True,False,True),(True,True,True),(False,True,True)]:self.assertEqual(restored_mode(a,b),result)
class TestDesktopWiring(unittest.TestCase):
    def setUp(self):
        self.owner=Tools(); self.a=FakeView(); self.b=FakeView(); self.b._temporary_popup=True; self.b._temporary_opener=weakref.ref(self.a); self.b._temporary_committed=False
        o=self.owner; o.tabs=Tabs([self.a,self.b]); o.current=lambda:o.tabs.widget(o.tabs.selection); o.retiring=False; o.downloads=[]; o.closing=set(); o.pinned=set(); o.group_for=lambda v:None; o.close_tab=Mock()
    def test_download_restores_opener_and_retains_view(self):
        req=Request(self.b);self.owner.cleanup_download_tab(req);self.owner.close_tab.assert_called_once_with(1,remember=False);self.assertIs(self.owner.current(),self.a);self.assertIs(self.b._retained_download,req)
        self.owner.dispose_closed_view(self.b); self.b.stop.assert_not_called();self.b.deleteLater.assert_not_called(); req.finished=True;req.stateChanged.emit();self.b.deleteLater.assert_called_once();self.assertEqual(req.stateChanged.fns,[])
    def test_download_does_not_steal_background_focus(self):
        self.owner.tabs.selection=0;self.owner.cleanup_download_tab(Request(self.b));self.assertIs(self.owner.current(),self.a)
    def test_normal_tab_never_closed(self):self.owner.cleanup_download_tab(Request(self.a));self.owner.close_tab.assert_not_called()
    def test_loaded_popup_kept(self):self.b._temporary_committed=True; self.owner.cleanup_download_tab(Request(self.b));self.owner.close_tab.assert_not_called()
    def test_pinned_popup_kept(self):self.owner.pinned.add(self.b); self.owner.cleanup_download_tab(Request(self.b));self.owner.close_tab.assert_not_called()
    def test_manual_navigation_disarms(self):self.owner.keep_temporary_tab(self.b);self.owner.cleanup_download_tab(Request(self.b));self.owner.close_tab.assert_not_called()
    def test_self_closing_popup(self):self.owner._popup_self_close(self.b);self.owner.close_tab.assert_called_once_with(1,remember=False)
    def test_login_completion_requires_cookie(self):
        self.b._google_signin=True;self.b._google_landing_loaded=True;self.b._google_cookie=False; self.b.url=lambda:types.SimpleNamespace(toString=lambda:'https://www.google.com/'); self.owner._maybe_finish_google(self.b);self.owner.close_tab.assert_not_called(); self.b._google_cookie=True;self.owner._maybe_finish_google(self.b);self.owner.close_tab.assert_called_once()
    def test_login_still_loading(self):
        self.b._google_signin=True;self.b._google_cookie=True;self.b._google_landing_loaded=True; self.b.loading=True;self.b.url=lambda:types.SimpleNamespace(toString=lambda:'https://www.google.com/'); self.owner._maybe_finish_google(self.b);self.owner.close_tab.assert_not_called()
    def test_login_failed_load(self):
        self.b._google_signin=True;self.b._google_cookie=True;self.b._google_landing_loaded=False; self.b.url=lambda:types.SimpleNamespace(toString=lambda:"https://www.google.com/");self.owner._maybe_finish_google(self.b);self.owner.close_tab.assert_not_called()
    def test_self_close_preserves_active_download(self):
        req=Request(self.b); self.owner.downloads=[(req,"file")]; self.owner._popup_self_close(self.b);self.assertIs(self.b._retained_download,req)
    def test_fullscreen_toggle(self):
        o=self.owner;o._browser_full=False;o._site_full=None;o._apply_fullscreen=Mock();o.toggle_fullscreen();self.assertTrue(o._browser_full);o.toggle_fullscreen();self.assertFalse(o._browser_full);self.assertEqual(o._apply_fullscreen.call_count,2)
    def test_wiring_source(self):
        s=(root/'main.py').read_text();self.assertIn('self.init_desktop_tools()',s);self.assertIn('self.configure_desktop_view(v)',s);self.assertIn('self.cleanup_download_tab(req)',s);self.assertIn('self.dispose_closed_view(v)',s);self.assertIn('self.owner.new_popup_tab(self,kind)',s)
if __name__=='__main__': unittest.main()
