import unittest
from chrome_tab_logic import navigation_target, FindRequests

class NavigationTests(unittest.TestCase):
    def test_forward_wrap(self): self.assertEqual(navigation_target([0,2,4],4),0)
    def test_backward_wrap(self): self.assertEqual(navigation_target([0,2,4],0,-1),4)
    def test_skip_hidden(self): self.assertEqual(navigation_target([0,2,4],0),2)
    def test_number(self): self.assertEqual(navigation_target([0,2,4],0,position=2),2)
    def test_last(self): self.assertEqual(navigation_target(list(range(12)),0,position=9),11)
    def test_missing_number(self): self.assertIsNone(navigation_target([0],0,position=2))
    def test_empty(self): self.assertIsNone(navigation_target([],0))
    def test_current_hidden(self): self.assertEqual(navigation_target([2,4],1,-1),4)

class FindTests(unittest.TestCase):
    def test_current_callback(self):
        r=FindRequests(); self.assertTrue(r.accepts(r.next()))
    def test_rapid_typing(self):
        r=FindRequests(); old=r.next(); new=r.next(); self.assertFalse(r.accepts(old)); self.assertTrue(r.accepts(new))
    def test_close_invalidates(self):
        r=FindRequests(); token=r.next(); r.next(); self.assertFalse(r.accepts(token))
    def test_tab_switch_invalidates(self):
        r=FindRequests(); first=r.next(); r.next(); second=r.next(); self.assertFalse(r.accepts(first)); self.assertTrue(r.accepts(second))
