import unittest
from library_logic import indexed_origins,update_origin
from sync_core import prefs
class LibraryTests(unittest.TestCase):
 def test_add_remove(self):
  s={};update_origin(s,'https://example.com',True);update_origin(s,'https://example.com',True);self.assertEqual(indexed_origins(s),['https://example.com']);update_origin(s,'https://example.com',False);self.assertEqual(indexed_origins(s),[])
 def test_invalid(self):
  s={'password_origins':['http://bad','https://example.com','https://example.com/path',None]};self.assertEqual(indexed_origins(s),['https://example.com']);self.assertRaises(ValueError,update_origin,s,'http://bad',True)
 def test_not_synced(self):
  s={'password_origins':['https://example.com'],'lens_model':'foo','lens_provider':'Gemini'};self.assertNotIn('password_origins',prefs(s));self.assertNotIn('lens_model',prefs(s))
