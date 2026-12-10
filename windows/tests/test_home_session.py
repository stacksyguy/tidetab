import ast, importlib.util, shutil, subprocess, sys, types, unittest
from pathlib import Path
from unittest.mock import Mock, patch
from session_logic import active_view, closed_entry, push_closed, saved_url, suggestion_rows, valid_home_state

ROOT=Path(__file__).resolve().parents[1]
class SessionTests(unittest.TestCase):
    def test_saved_url(self):
        self.assertEqual(saved_url('https://a.test','https://b.test','https://c.test'),'https://a.test')
        self.assertEqual(saved_url('','https://b.test','https://c.test'),'https://b.test')
        self.assertEqual(saved_url('','','https://c.test'),'https://c.test')
        self.assertEqual(saved_url('','',''),'')
    def test_active_view_identity(self):
        first,second,third=object(),object(),object()
        views=[first,second,third]; selected=active_view(views,1)
        self.assertIs(selected,second); self.assertEqual([third,first,second].index(selected),2)
    def test_invalid_selection(self):
        self.assertEqual(active_view(['a','b'],999),'b'); self.assertEqual(active_view(['a','b'],-1),'a')
        self.assertEqual(active_view(['a','b'],'1'),'a'); self.assertIsNone(active_view([],0))
    def test_closed_metadata(self):
        group={'name':'Work','color':'#60a5fa','collapsed':True}
        entry=closed_entry('https://test.example','Example',3,False,'g',group)
        self.assertEqual(entry['group_id'],'g'); self.assertEqual(entry['index'],3); self.assertEqual(entry['group'],group)
        group['name']='Other'; self.assertEqual(entry['group']['name'],'Work')
    def test_pinned_does_not_restore_group(self):
        e=closed_entry('http://example.org','',-2,True,'g',{'name':'Work'})
        self.assertTrue(e['pinned']);self.assertNotIn('group',e);self.assertEqual(e['index'],0);self.assertEqual(e['title'],e['url'])
    def test_closed_only_http(self):
        for u in ('','file:///home.html','about:blank','javascript:alert(1)',None):self.assertIsNone(closed_entry(u,'x',0))
    def test_recent_limit(self):
        entries=[]
        for i in range(35):entries=push_closed(entries,closed_entry('https://example.org/'+str(i),str(i),i))
        self.assertEqual(len(entries),30); self.assertEqual(entries[0]['title'],'5'); self.assertEqual(entries[-1]['title'],'34');self.assertEqual(push_closed(entries,None),entries)

class HomeTests(unittest.TestCase):
    def setUp(self):
        # Only the QObject/Qt transport is mocked. Execute the real controller
        # and pure completion helpers, and capture its network requests.
        qt=types.ModuleType('PyQt6.QtCore'); qt.QObject=object;qt.QTimer=Mock;qt.pyqtSignal=lambda *a:Mock()
        spec=importlib.util.spec_from_file_location('home_test_impl',ROOT/'home_suggestions.py');self.impl=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{'PyQt6':types.ModuleType('PyQt6'),'PyQt6.QtCore':qt}):spec.loader.exec_module(self.impl)
        self.h=self.impl.HomeSuggestions.__new__(self.impl.HomeSuggestions)
        self.owner=Mock();self.owner.retiring=False;self.owner.state={'engine':'Google','online_suggestions':True,'bookmarks':[{'title':'cats','url':'https://cats.test'}],'history':[]};self.owner._chrome_private.return_value=False
        self.view=object(); self.h.owner=self.owner;self.h.view=self.view;self.h.key=None;self.h.state=None;self.h.since=0;self.h.requested=False;self.h.busy=False;self.h.polling=False;self.h.serial=1;self.h.current_home=Mock(return_value=self.view);self.h.show=Mock();self.h.ready=Mock()
        self.state={'id':'doc1','revision':1,'query':'cats','focused':True}
    def poll(self,state=None,t=10):
        with patch.object(self.impl.time,'monotonic',return_value=t):self.h.polled(self.view,1,state or self.state)
    def test_state_validation(self):
        self.assertTrue(valid_home_state(self.state)); self.assertFalse(valid_home_state({**self.state,'focused':False})); self.assertFalse(valid_home_state({**self.state,'query':' '*4}));self.assertFalse(valid_home_state({**self.state,'query':'x'*513}));self.assertFalse(valid_home_state(None))
    def test_merge_marks_search_and_url(self):
        self.assertEqual(suggestion_rows(['cats','cats food'],['https://cats.test']),[{'text':'cats','search':True},{'text':'cats food','search':True},{'text':'https://cats.test','search':False}])
    def test_local_fallback(self):
        self.poll();self.h.show.assert_called_once_with(self.view,self.state,[{'text':'https://cats.test','search':False}])
    def test_debounce_and_provider(self):
        with patch.object(self.impl.threading,'Thread') as thread,patch.object(self.impl,'fetch_suggestions',return_value=['cats food']) as fetch:
            self.poll(t=10);self.poll(t=10.2);thread.assert_not_called();self.poll(t=10.4)
            thread.assert_called_once();thread.call_args.kwargs['target']();fetch.assert_called_once_with('Google','cats');self.h.receive(self.h.ready.emit.call_args.args[0]);self.h.show.assert_called_with(self.view,self.state,[{'text':'cats food','search':True},{'text':'https://cats.test','search':False}])
    def test_private_and_opt_out(self):
        with patch.object(self.impl.threading,'Thread') as thread:
            self.owner._chrome_private.return_value=True;self.poll(t=10);self.poll(t=11);thread.assert_not_called()
            self.owner._chrome_private.return_value=False;self.owner.state['online_suggestions']=False;self.poll(t=12);self.poll(t=13);thread.assert_not_called()
    def test_stale_reply(self):
        self.poll();old=self.h.key;self.poll({**self.state,'revision':2,'query':'dogs'},t=11);self.h.show.reset_mock();self.h.receive((1,old,['cats food']));self.h.show.assert_not_called()
    def test_switched_view(self):
        self.poll();old=self.h.key;self.h.current_home.return_value=object();self.h.show.reset_mock();self.h.receive((1,old,['cats food']));self.h.show.assert_not_called()
    def test_provider_switch_and_optout_during_request(self):
        self.poll();old=self.h.key;self.h.show.reset_mock();self.owner.state['engine']='Bing';self.h.receive((1,old,['cats food']));self.h.show.assert_not_called()
        self.owner.state['engine']='Google';self.owner.state['online_suggestions']=False;self.h.receive((1,old,['cats food']));self.h.show.assert_not_called()
    @unittest.skipUnless(shutil.which('node'),'Node.js not installed')
    def test_embedded_js(self):
        tree=ast.parse((ROOT/'home_suggestions.py').read_text());script=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='HOME_JS' for t in n.targets));script=script.removeprefix('<script>') if script.startswith('<script>') else script
        script=script.strip().removeprefix('<script>').removesuffix('</script>')
        result=subprocess.run(['node',str(ROOT/'tests'/'test_home_ui.js')],input=script,text=True,capture_output=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

if __name__=='__main__':unittest.main()
