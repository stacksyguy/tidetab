import unittest
from chrome_tab_logic import matching_tabs, bookmark_batch
class TabTests(unittest.TestCase):
    def setUp(self): self.rows=[(1,'Example','https://example.org','Work'),(2,'Example news','https://news.test','Personal'),(3,'New tab','','')]
    def test_empty(self): self.assertEqual(matching_tabs(self.rows,''),self.rows)
    def test_title(self): self.assertEqual([r[0] for r in matching_tabs(self.rows,'EXAMPLE')],[1,2])
    def test_url_group(self): self.assertEqual([r[0] for r in matching_tabs(self.rows,'work example.org')],[1])
    def test_no_match(self): self.assertEqual(matching_tabs(self.rows,'missing'),[])
    def test_bookmarks(self):
        name,items=bookmark_batch([('a','https://a.test'),('b','https://b.test'),('duplicate','https://a.test'),('local','file:///tmp/a'),('private','https://user:pass@a.test')],'My/tabs',[])
        self.assertEqual(name,'My／tabs'); self.assertEqual([x['title'] for x in items],['a','b']); self.assertTrue(all(x['folder']==name for x in items))
    def test_conflict(self):
        with self.assertRaises(ValueError): bookmark_batch([('a','https://a.test')],'Open tabs',['Open tabs'])
    def test_empty_batch(self):
        with self.assertRaises(ValueError): bookmark_batch([('local','file:///a')],'Open tabs',[])
    def test_invalid_name(self):
        with self.assertRaises(ValueError): bookmark_batch([('a','https://a.test')],'  ',[])
if __name__=='__main__': unittest.main()
