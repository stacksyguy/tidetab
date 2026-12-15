import hashlib, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch, Mock
from suggestion_logic import remote_eligible, parse_suggestions, local_suggestions, merge_suggestions, fetch_suggestions
from site_logic import origin_key, zoom_value, permission_decision
import update_core as updates

class Suggestions(unittest.TestCase):
    def test_google(self): self.assertEqual(parse_suggestions(b'["cat",["cat food","cat videos","cat food"]]'),['cat food','cat videos'])
    def test_duckduckgo(self): self.assertEqual(parse_suggestions(b'[{"phrase":"cat food"},{"phrase":"cat videos"}]'),['cat food','cat videos'])
    def test_private_and_disabled(self):
        self.assertFalse(remote_eligible('cats','Google',private=True)); self.assertFalse(remote_eligible('cats','Google',enabled=False))
    def test_custom_and_url(self):
        for query in ('https://example.org','example.org','user@example.org','localhost','password reset','a','a'*161): self.assertFalse(remote_eligible(query,'Google'),query)
        self.assertFalse(remote_eligible('cats','Custom')); self.assertTrue(remote_eligible('cat videos','DuckDuckGo'))
    def test_limit_and_unsafe(self):
        self.assertEqual(parse_suggestions(json.dumps(['q',['https://bad.test','javascript:bad','  a b  ','A B',None]+[str(i) for i in range(20)]])),['a b','0','1','2','3','4','5','6'])
    def test_local_and_merge(self):
        entries=[{'title':'Cat','url':'https://example.org'},{'title':'Cat','url':'https://example.org'},{'title':'Cat','url':'file:///private'}]
        self.assertEqual(merge_suggestions(['cat food'],local_suggestions('cat',entries)),['cat food','https://example.org'])
    def test_request_encoding(self):
        response=Mock(); response.__enter__=Mock(return_value=response); response.__exit__=Mock(return_value=False); response.read.return_value=b'["cat video",["cat videos"]]'
        with patch('suggestion_logic.build_opener') as opener:
            opener.return_value.open.return_value=response
            self.assertEqual(fetch_suggestions('Google','cat video'),['cat videos']); self.assertIn('cat+video',opener.return_value.open.call_args.args[0].full_url)
    def test_invalid_response(self): self.assertEqual(parse_suggestions(b'{"unexpected":true}'),[])

class Sites(unittest.TestCase):
    def test_origin(self): self.assertEqual(origin_key('https://EXAMPLE.org:443/path'),'https://example.org')
    def test_port(self): self.assertEqual(origin_key('https://example.org:8443/path'),'https://example.org:8443')
    def test_local(self): self.assertEqual(origin_key('file:///tmp/home.html'),'')
    def test_zoom(self):
        m={'example.org':1.25}; self.assertEqual(zoom_value(m,'https://example.org/other'),1.25); self.assertEqual(zoom_value(m,'https://other.org'),1.0)
    def test_invalid_zoom(self): self.assertEqual(zoom_value({'x.test':float('nan')},'https://x.test'),1.0)
    def test_permission_isolation(self):
        rules={'https://x.test':{'Geolocation':'Allow'}}
        self.assertEqual(permission_decision(rules,'https://x.test','Geolocation'),'Allow'); self.assertEqual(permission_decision(rules,'http://x.test','Geolocation'),'Ask')
    def test_combined(self):
        rules={'https://x.test':{'MediaAudioCapture':'Allow','MediaVideoCapture':'Block'}}
        self.assertEqual(permission_decision(rules,'https://x.test','MediaAudioVideoCapture'),'Block'); rules['https://x.test']['MediaVideoCapture']='Allow'; self.assertEqual(permission_decision(rules,'https://x.test','MediaAudioVideoCapture'),'Allow')
    def test_unsupported(self): self.assertEqual(permission_decision({'https://x.test':{'DesktopVideoCapture':'Allow'}},'https://x.test','DesktopVideoCapture'),'Ask')

class Update(unittest.TestCase):
    def asset(self,name,verified=True):
        return {'name':name,'browser_download_url':updates.PREFIX+'v0.52.0-dev.999/'+name,'digest':'sha256:'+('a'*64) if verified else None}
    def release(self,*assets): return {'tag_name':'v0.52.0-dev.999','prerelease':True,'assets':assets}
    def test_exe_preferred(self):
        r=self.release(self.asset('TideTab-Setup.exe'),self.asset('TideTab-v0.52.0-dev.999-Windows-Installer-Kit.zip'))
        self.assertEqual(updates.select([r],'win32')['kind'],'exe')
    def test_zip_fallback(self):
        r=self.release(self.asset('TideTab-Setup.exe',False),self.asset('TideTab-v0.52.0-dev.999-Windows-Installer-Kit.zip'))
        self.assertEqual(updates.select([r],'win32')['kind'],'zip')
    def test_no_exe_elsewhere(self): self.assertIsNone(updates.select([self.release(self.asset('TideTab-Setup.exe'))],'linux'))
    def test_manifest(self): self.assertEqual(updates.select([self.release(self.asset('TideTab-Setup.exe',False),self.asset('SHA256SUMS.txt'))],'win32')['kind'],'exe')
    def test_no_checksum(self): self.assertIsNone(updates.select([self.release(self.asset('TideTab-Setup.exe',False))],'win32'))
    def test_checksum_and_kind(self):
        data=b'example installer'; digest=hashlib.sha256(data).hexdigest()
        r=updates.select([self.release(self.asset('TideTab-Setup.exe'))],'win32'); r['digest']='sha256:'+digest
        with tempfile.TemporaryDirectory() as tmp, patch('update_core.request',return_value=data):
            record=updates.download(r,tmp); self.assertEqual(record['kind'],'exe'); self.assertEqual(Path(record['archive']).read_bytes(),data)
    def test_bad_checksum(self):
        r=updates.select([self.release(self.asset('TideTab-Setup.exe'))],'win32')
        with tempfile.TemporaryDirectory() as tmp, patch('update_core.request',return_value=b'bad'):
            with self.assertRaises(ValueError): updates.download(r,tmp)
            self.assertFalse((Path(tmp)/'TideTab-Setup.exe').exists())
    def test_windows_installer_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); app=root/'Programs'/'TideTab'; app.mkdir(parents=True); (app/'main.py').write_text('pass'); (app/'update_core.py').write_text("VERSION='0.52.0-dev.999'\n"); (app/'.venv'/'Scripts').mkdir(parents=True); (app/'.venv'/'Scripts'/'pythonw.exe').touch()
            exe=root/'TideTab-Setup.exe'; exe.write_bytes(b'fake installer'); rec={'archive':str(exe),'sha256':updates.hash_file(exe),'kind':'exe','tag':'v0.52.0-dev.999'}
            def run(args,**kwargs):
                (root/'installer-update.log').write_text('TideTab: installation verified'); return Mock(returncode=0)
            with patch('update_core.sys.platform','win32'),patch.dict('os.environ',{'LOCALAPPDATA':tmp}),patch('update_core.subprocess.run',side_effect=run) as proc:
                updates.apply_update(rec,app); self.assertEqual(proc.call_count,1)
            with patch('update_core.sys.platform','win32'),patch.dict('os.environ',{'LOCALAPPDATA':tmp}),patch('update_core.subprocess.run',return_value=Mock(returncode=0)):
                with self.assertRaises(RuntimeError): updates.apply_update(rec,app)
    def test_reject_bad_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'update_core.py').write_text("VERSION='0.52.0-dev.999'\n"); self.assertEqual(updates.installed_version(p),'0.52.0-dev.999')

if __name__=='__main__': unittest.main()
