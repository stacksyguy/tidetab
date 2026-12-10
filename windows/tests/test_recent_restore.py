import ast, unittest
from pathlib import Path
from unittest.mock import Mock
ROOT=Path(__file__).resolve().parents[1]
class RestoreTests(unittest.TestCase):
    def setUp(self):
        tree=ast.parse((ROOT/'recent_tabs.py').read_text());klass=next(x for x in tree.body if isinstance(x,ast.ClassDef));method=next(x for x in klass.body if isinstance(x,ast.FunctionDef) and x.name=='restore_recent')
        groups=ast.parse((ROOT/'tab_groups.py').read_text());nodes=[n for n in groups.body if (isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='COLORS' for t in n.targets)) or (isinstance(n,ast.FunctionDef) and n.name=='clean_group')]
        ns={};exec(compile(ast.Module(body=nodes+[method],type_ignores=[]),'restore_test','exec'),ns);self.restore=ns['restore_recent']
        b=Mock();self.b=b;self.view=object();b.new_tab.return_value=self.view;b.tabs.indexOf.return_value=4;b.tabs.count.return_value=5;b.group_defs={};b.pinned=set();b.closed=[]
    def entry(self,**kwargs):
        e={'url':'https://example.org','title':'Example','index':1,'pinned':False,**kwargs};self.b.closed.append(e);return e
    def test_pinned(self):
        e=self.entry(pinned=True);self.restore(self.b,e);self.b.set_pinned.assert_called_once_with(self.view,True);self.b.save.assert_called_once();self.assertEqual(self.b.closed,[])
    def test_group_metadata(self):
        e=self.entry(group_id='g',group={'name':'Work','color':'#60a5fa','collapsed':True});self.restore(self.b,e);self.b.restore_group.assert_called_once_with(self.view,'g');self.assertFalse(self.b.group_defs['g']['collapsed']);self.b.tabs.setCurrentIndex.assert_called_once_with(4)
    def test_order(self):
        self.b.pinned={object(),object()};e=self.entry(index=0);self.restore(self.b,e);self.b.fluid.slide_move.assert_called_once_with(4,2)
    def test_duplicate_identity(self):
        a=self.entry();b=self.entry();self.restore(self.b,b);self.assertEqual(len(self.b.closed),1);self.assertIs(self.b.closed[0],a)
    def test_stale_entry(self):
        self.restore(self.b,{'url':'https://example.org'});self.b.new_tab.assert_not_called()
if __name__=='__main__':unittest.main()
