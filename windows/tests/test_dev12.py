import unittest,json
from password_logic import read_accounts,write_credential,delete_account
from lens_core import related_search_url
from urllib.parse import urlsplit,parse_qs
class Tests(unittest.TestCase):
 def test_migration(self):
  data={'id':json.dumps({'username':'old','password':'old-secret'})}
  def vault(action,key,value=None):
   if action=='lookup':return data.get(key)
   if action=='store':data[key]=value
   if action=='clear':data.pop(key,None)
  write_credential(vault,'id','new','new-secret')
  self.assertEqual({r['username'] for r in read_accounts(vault,'id')},{'old','new'})
  write_credential(vault,'id','old','changed')
  self.assertEqual(len(read_accounts(vault,'id')),2)
  self.assertTrue(delete_account(vault,'id','new'))
  self.assertEqual(read_accounts(vault,'id')[0]['password'],'changed')
  self.assertFalse(delete_account(vault,'id','old'))
  self.assertFalse(read_accounts(vault,'id'))
 def test_search(self):
  u=urlsplit(related_search_url('jellyfish & ocean'))
  self.assertEqual(u.hostname,'www.google.com')
  self.assertEqual(parse_qs(u.query)['q'],['jellyfish & ocean'])
 def test_invalid_query(self):
  for q in ('','x'*301):self.assertRaises(ValueError,related_search_url,q)
