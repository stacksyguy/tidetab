import unittest,json,base64
from unittest.mock import patch,Mock
from urllib.error import HTTPError
from lens_core import request_for,parse_answer,analyze,NoRedirect,DEFAULT_MODEL
PNG=b'\x89PNG\r\n\x1a\nselected pixels'
class LensTests(unittest.TestCase):
    def test_gemini_crop_only(self):
        r=request_for('Gemini',DEFAULT_MODEL,'test-key',PNG,'Explain')
        self.assertTrue(r.full_url.startswith('https://generativelanguage.googleapis.com/'));self.assertNotIn('test-key',r.full_url)
        self.assertEqual(r.get_header('X-goog-api-key'),'test-key')
        self.assertEqual(base64.b64decode(json.loads(r.data)['contents'][0]['parts'][1]['inlineData']['data']),PNG)
    def test_local(self):
        r=request_for('Ollama','qwen3-vl:2b','secret',PNG,'Explain');self.assertEqual(r.full_url,'http://127.0.0.1:11434/api/chat');self.assertNotIn('secret',str(r.headers));self.assertFalse(json.loads(r.data)['stream'])
    def test_bad_input(self):
        for model,key,img in [('../x','key',PNG),(DEFAULT_MODEL,'',PNG),(DEFAULT_MODEL,'key',b'bad')]:
            with self.assertRaises(ValueError):request_for('Gemini',model,key,img,'x')
    def test_answer(self):
        self.assertEqual(parse_answer('Gemini',{'candidates':[{'content':{'parts':[{'text':'hidden','thought':True},{'text':'answer'}]}}]}),'answer')
        self.assertEqual(parse_answer('Ollama',{'message':{'content':'answer'}}),'answer')
    def test_empty(self):
        with self.assertRaises(ValueError):parse_answer('Gemini',{})
    def test_no_redirect(self):self.assertIsNone(NoRedirect().redirect_request(None,None,302,'',{},'https://other.example'))
    def test_quota(self):
        with patch('lens_core.build_opener') as o,patch('lens_core.verified_context'):
            o.return_value.open.side_effect=HTTPError('https://example.com',429,'secret',{},None)
            with self.assertRaisesRegex(RuntimeError,'Quota reached'):analyze('Gemini',DEFAULT_MODEL,'key',PNG,'x')
    def test_mock_success(self):
        with patch('lens_core.build_opener') as o,patch('lens_core.verified_context'):
            o.return_value.open.return_value.__enter__.return_value.read.return_value=b'{"candidates":[{"content":{"parts":[{"text":"ok"}]}}]}'
            self.assertEqual(analyze('Gemini',DEFAULT_MODEL,'key',PNG,'x'),'ok')
