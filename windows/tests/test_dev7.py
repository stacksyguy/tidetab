import unittest,ssl,sys,json
from pathlib import Path
from unittest.mock import patch, Mock
from password_logic import secure_origin,credential_id,read_credential,write_credential,fill_script
from secure_http import verified_context,urlopen
class PasswordTests(unittest.TestCase):
 def test_origin(self): self.assertEqual(secure_origin('https://EXAMPLE.com:443/a?b=c'),'https://example.com')
 def test_port(self): self.assertEqual(secure_origin('https://example.com:8443/a'),'https://example.com:8443')
 def test_reject(self):
  for url in ('http://example.com','file:///tmp/test','https://user@example.com','https://example.com:bad','https:///foo'): self.assertIsNone(secure_origin(url))
 def test_profile_scope(self): self.assertNotEqual(credential_id(Path('/a'),'https://example.com'),credential_id(Path('/b'),'https://example.com'))
 def test_site_scope(self): self.assertNotEqual(credential_id(Path('/a'),'https://example.com'),credential_id(Path('/a'),'https://other.example'))
 def test_roundtrip(self):
  vault=Mock(return_value=None);write_credential(vault,'id','user','  secret  ');vault.return_value=vault.call_args.args[2];self.assertEqual(read_credential(vault,'id')['password'],'  secret  ')
 def test_no_fallback(self):
  with self.assertRaises(RuntimeError):write_credential(Mock(side_effect=RuntimeError()),'id','u','p')
 def test_empty(self):
  vault=Mock()
  with self.assertRaises(ValueError):write_credential(vault,'id','u','')
  vault.assert_not_called()
 def test_script_data(self):
  script=fill_script('https://example.com','x','"\\\n');self.assertIn(json.dumps(['https://example.com','x','"\\\n']),script);self.assertIn('location.origin!==origin',script);self.assertNotIn('.submit(',script)
class TLSTests(unittest.TestCase):
 def test_default_verified(self):
  with patch.dict(sys.modules,{'truststore':None}):
   c=verified_context();self.assertEqual(c.verify_mode,ssl.CERT_REQUIRED);self.assertTrue(c.check_hostname)
 def test_native_context(self):
  fake=Mock();
  with patch.dict(sys.modules,{'truststore':fake}):self.assertIs(verified_context(),fake.SSLContext.return_value);fake.SSLContext.assert_called_once_with(ssl.PROTOCOL_TLS_CLIENT)
 def test_request_uses_context(self):
  with patch('secure_http.verified_context') as c,patch('secure_http._urlopen') as opener:
   urlopen('https://example.com',timeout=3);opener.assert_called_once_with('https://example.com',timeout=3,context=c.return_value)
if __name__=='__main__':unittest.main()
